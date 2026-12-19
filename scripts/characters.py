"""Lightpath stage. Perspective, articulated 3-D meshes, vertex lighting and actor cues.

Coordinate system for the models: +X screen right, +Y up, +Z toward the viewer.
The renderer is CPU-only, deterministic and requires no asset downloads.
"""
from functools import lru_cache
import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys
import numpy as np
import skia
import ink

POSES = ("idle", "wave", "point", "open", "think", "nod")
EXPRESSIONS = ("smile", "neutral", "surprise", "focus")
BONES = {"root", "chest", "head"}
for side in ("L", "R"):
    BONES.update(k+side for k in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle"))
COLORS = {"skin", "hair", "shirt", "pants", "shoes", "accent"}
RANGES = {"yaw": (-180, 180), "pitch": (-60, 60), "light": (-180, 180), "zoom": (.55, 1.3)}
MOVES = set(RANGES) | {"pose", "expression", "bones"}
BASE = dict(model="host", skin="#FFC69F", hair="#412E43", shirt="#6856E7", pants="#30315C",
            shoes="#FFF8E5", accent="#FFD463", glasses=True, haircut="crop", pose="idle",
            expression="smile", yaw=-12, pitch=2, light=-38, zoom=1, position="stage",
            keyframes=[], parts=[], bones={})
ZERO = (0, 0, 0)


def _number(x, low, high, name):
    if type(x) not in (int, float) or not low <= x <= high:
        raise ValueError(f"character.{name} 需要 {low} 至 {high} 的数字")


def _vector(v, low, high):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise ValueError("角色参数需要三维向量 [x,y,z]")
    for angle in v:
        _number(angle, low, high, "xyz")


def _color(v):
    if not isinstance(v, str) or not re.fullmatch("#[A-Fa-f0-9]{6}", v):
        raise ValueError("角色颜色需要 #RRGGBB")


def _motion(c):
    if c.get("pose", "idle") not in POSES or c.get("expression", "neutral") not in EXPRESSIONS:
        raise ValueError("角色动作或表情不存在")
    for k in RANGES.keys() & c.keys():
        _number(c[k], *RANGES[k], k)
    bones = c.get("bones", {})
    if not isinstance(bones, dict) or set(bones) - BONES:
        raise ValueError("未找到对应骨骼")
    for v in bones.values():
        _vector(v, -180, 180)


def load(data, directory="."):
    """Expand a built-in rig or a character file scoped to the project."""
    if isinstance(data, str):
        directory = Path(directory).resolve()
        path = (directory/data).resolve()
        if Path(data).anchor or path.suffix.lower() != ".json" or not path.is_relative_to(directory):
            raise ValueError("角色需要工程内的 JSON 文件")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or set(data) - (set(BASE) | {"speaker"}):
        raise ValueError("角色字段错误，请参考 docs/characters.md")
    c = {**BASE, **data}
    if c["model"] not in ("host", "robot") or c["haircut"] not in ("crop", "bun", "none"):
        raise ValueError("请选择 host 或 robot，发型可选 crop、bun、none")
    if c["position"] not in ("stage", "badge", "left", "right") or type(c["glasses"]) is not bool:
        raise ValueError("请检查 position 和 glasses")
    if "speaker" in c and (not isinstance(c["speaker"], str) or not c["speaker"]):
        raise ValueError("character.speaker 需要角色名")
    for k in COLORS:
        _color(c[k])
    _motion(c)
    if not isinstance(c["keyframes"], list) or not isinstance(c["parts"], list):
        raise ValueError("keyframes 和 parts 需要数组")
    last = -1
    for key in c["keyframes"]:
        if not isinstance(key, dict) or set(key) - (MOVES | {"time"}):
            raise ValueError("未知关键帧字段")
        _number(key.get("time"), 0, 86400, "time")
        if key["time"] <= last:
            raise ValueError("关键帧时间应严格递增")
        last = key["time"]
        _motion(key)
    if len(c["parts"]) > 48:
        raise ValueError("角色附加组件上限 48 个")
    for part in c["parts"]:
        if not isinstance(part, dict) or set(part)-{"shape","color","bone","offset","scale","rotation"}:
            raise ValueError("零件字段错误")
        if part.get("bone") not in BONES or part.get("shape", "ball") not in ("ball","box","ring"):
            raise ValueError("请提供零件绑定的骨骼和形状")
        _color(part.get("color"))
        _vector(part.get("offset"), -4, 4)
        _vector(part.get("rotation", ZERO), -180, 180)
        _vector(part.get("scale"), .003, 3)
    return c


def save(data, path):
    """Save an expanded, standalone recipe; do not overwrite an existing design."""
    data = load(data)
    with Path(path).open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _rot(angles):
    a, b, c = (math.radians(v) for v in angles)
    x, y, z = math.cos(a), math.cos(b), math.cos(c)
    i, j, k = math.sin(a), math.sin(b), math.sin(c)
    return np.array(((z*y, z*j*i-k*x, z*j*x+k*i), (k*y, k*j*i+z*x, k*j*x-z*i),
                     (-j, y*i, y*x)), dtype=np.float32)


@lru_cache(maxsize=32)
def _mesh(shape, slices):
    """Parametric sphere, superellipsoid or torus, with analytic vertex normals."""
    steps = 8 if shape == "ring" else slices//2+1
    lat, lon = np.meshgrid(np.linspace(-np.pi/2, np.pi/2, steps),
                           np.linspace(0, 2*np.pi, slices, endpoint=False), indexing="ij")
    if shape == "ring":
        lat = 2*lat
        radius = 1+.067*np.cos(lat)
        pos = np.stack([radius*np.cos(lon), radius*np.sin(lon), .067*np.sin(lat)], axis=-1)
        norm = np.stack([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)], axis=-1)
    else:
        pos = np.stack([np.sin(lon)*np.cos(lat), np.sin(lat), np.cos(lon)*np.cos(lat)], axis=-1)
        norm = pos
        if shape == "box":
            norm = np.sign(pos) * np.abs(pos)**1.48
            pos = np.sign(pos) * np.abs(pos)**.52
    a = np.arange((steps-1)*slices).reshape(-1, slices)
    b = np.roll(a, -1, axis=1)
    faces = np.stack([a,b,a+slices, a+slices,b,b+slices], axis=-1)
    return (pos.reshape(-1,3).astype("f"), norm.reshape(-1,3).astype("f"), faces.reshape(-1,3))


class _Sculpt:
    """Local meshes are built once. Every vertex belongs to one rigid bone."""
    def __init__(self):
        self.xyz = []
        self.normals = []
        self.tint = []
        self.faces = []
        self.indices = []
        self.names = []
        self.count = 0

    def add(self, bone, center, radii, color, rotation=ZERO, shape="ball", n=12):
        p, normal, triangles = _mesh(shape, n)
        k = np.asarray(radii, "f")
        r = _rot(rotation)
        self.xyz.append((p*k) @ r.T + np.asarray(center, "f"))
        self.normals.append((normal/k) @ r.T)
        rgb = [int(color[i:i+2], 16) for i in (1,3,5)]
        self.tint.append(np.broadcast_to(np.asarray(rgb, "f"), p.shape))
        self.faces.append(triangles + self.count)
        self.count += len(p)
        if bone not in self.names:
            self.names.append(bone)
        self.indices.append(np.full(len(p), self.names.index(bone), dtype=np.int16))

    def finish(self):
        xyz, n, tint, faces, index = (np.concatenate(x) for x in
                                       [self.xyz, self.normals, self.tint, self.faces, self.indices])
        n /= np.maximum(1.e-8, np.linalg.norm(n, axis=1, keepdims=True))
        return xyz, n, tint, faces, index, self.names


@lru_cache(maxsize=12)
def _build(description):
    c = json.loads(description)
    g = _Sculpt()
    add = g.add
    robot = c["model"] == "robot"
    skin = c["shoes"] if robot else c["skin"]
    shirt, pants, hair, accent, shoes = (c[k] for k in ("shirt", "pants", "hair", "accent", "shoes"))
    dark = "#25203B"
    # Torso, jacket placket, collar and small enamel pin.
    add("root", (0,-.76,0), (.49,.26,.32), pants, shape="box")
    add("chest", (0,.44,0), (.535,.52,.365), shirt, shape="box", n=20)
    add("chest", (0,.95,0), (.22,.245,.2), skin)
    add("chest", (0,.872,0), (.294,.128,.33), shoes, n=16)
    add("chest", (0,.399,.366), (.021,.396,.02), dark)
    add("chest", (.281,.54,.365), (.106,.106,.026), accent)
    add("chest", (.281,.54,.392), (.029,.052,.015), shoes, (0,0,-28))
    for side, sign in [("L",-1), ("R",1)]:
        # Arms point down in the local rest pose. Elbows and wrists hinge independently.
        add("shoulder"+side, (0,-.218,0), (.188,.352,.198), shirt)
        add("elbow"+side, (0,-.215,0), (.153,.305,.168), shirt)
        add("elbow"+side, (0,-.386,0), (.152,.071,.16), accent, shape="box")
        add("wrist"+side, (0,-.116,0), (.165,.21,.133), skin)
        add("wrist"+side, (-.13*sign,-.063,.095), (.077,.11,.085), skin, (20,0,-sign*29))
        add("index"+side, ZERO, (.06,.1,.074), skin, n=10)
        for j in (1,2):
            add("wrist"+side, (.081*(j-1),-.236,.04), (.058,.097,.074), skin, n=8)
        add("hip"+side, (0,-.222,0), (.222,.336,.232), pants)
        add("knee"+side, (0,-.176,0), (.19,.306,.199), pants)
        add("ankle"+side, (0,.022,.111), (.224,.168,.341), shoes, shape="box")
        add("ankle"+side, (0,-.079,.109), (.23,.067,.35), accent, shape="box")
        for z in (.18,.28):
            add("ankle"+side, (0,.17,z), (.131,.023,.025), shirt, n=8)
    if robot:
        add("head", ZERO, (.895,.726,.71), shoes, shape="box", n=24)
        add("head", (0,-.045,.476), (.79,.543,.301), dark, shape="box", n=24)
        add("head", (0,.785,0), (.047,.159,.046), dark)
        add("head", (0,.981,0), (.119,.119,.119), accent)
    else:
        add("head", ZERO, (.92,.88,.8), skin, n=32)
        add("head", (0,-.127,.786), (.079,.069,.087), skin)
        if c["haircut"] != "none":
            add("head", (0,.32,-.154), (.984,.713,.836), hair, n=24)
            add("head", (0,.02,-.355), (.922,.815,.607), hair, n=20)
            add("head", (-.265,.617,.499), (.626,.262,.236), hair, (0,0,24), n=22)
            add("head", (.497,.527,.457), (.391,.21,.201), hair, (0,0,-40), n=18)
            if c["haircut"] == "bun":
                add("head", (.456,.851,-.373), (.42,.407,.419), hair, n=18)
                add("head", (.44,.756,-.239), (.315,.091,.382), accent, (0,0,-33))
        if c["glasses"]:
            add("head", (0,.015,.847), (.083,.025,.026), dark)
    for sign, side in [(-1, "L"), (1, "R")]:
        add("head", (sign*.906,-.052,0), (.129,.195,.156), shirt if robot else skin)
        if not robot:
            add("head", (.965*sign,-.04,.057), (.06,.11,.098), "#E48774")
            add("head", (.468*sign,-.213,.662), (.123,.055,.021), "#F79D88", (0,sign*34,0))
            if c["glasses"]:
                add("head", (.317*sign,-.012,.795), (.295,.252,.34), dark, (0,sign*15,0), "ring", 24)
                add("head", (.786*sign,.062,.401), (.033,.031,.421), dark, (0,-sign*25,0))
        shade = accent if robot else dark
        add("eye"+side, ZERO, (.079,.129,.054), shade, n=14)
        add("eye"+side, (-.023,.052,.049), (.026,.031,.016), "#FFFFFF", n=8)
        add("brow"+side, ZERO, (.132,.036,.03), shade if robot else hair)
    add("mouth", ZERO, (.148,.085,.045), accent if robot else "#661E32", n=16)
    g.xyz[-1][:,1] += .051*(g.xyz[-1][:,0]/.148)**2
    if not robot:
        add("mouth", (0,-.028,.03), (.08,.033,.019), "#F16B78")
    for part in c["parts"]:
        add(part["bone"],part["offset"],part["scale"],part["color"],part.get("rotation",ZERO),
            part.get("shape","ball"), 16)
    return g.finish()



def _state(c, t):
    """Absolute shot time; numeric controls and custom bones interpolate between keys."""
    a = dict(c, time=0)
    for key in c["keyframes"]:
        b = {**a, **key, "bones": {**a["bones"], **key.get("bones", {})}}
        if t < key["time"]:
            q = ink.ease((t-a["time"])/(key["time"]-a["time"]))
            for name in RANGES:
                a[name] += (b[name]-a[name])*q
            a["bones"] = {k: [(1-q)*i + q*j for i,j in zip(a["bones"].get(k,ZERO),v)]
                          for k,v in b["bones"].items()}
            break
        a = b
    return a


def _bones(c, t, mouth, gesture, age, expression):
    # Joint rotations in degrees. Actions return to the keyed rest pose.
    sin = math.sin
    swing = sin(2.45*t)
    key = c["pose"]
    if gesture in POSES and 0 <= age <= 1.6:
        phase = age
        weight = ink.ease(age/.21)*ink.ease((1.6-age)/.32)
    else:
        phase, gesture, weight = t, None, 0

    def action(name):
        return int(key == name)*(1-weight)+weight*int(gesture == name)

    point, wave, opened, thought = (action(k) for k in ("point","wave","open","think"))
    nod = action("nod")*(.5-.5*math.cos(10*phase))
    expression = expression if expression and 0 <= age <= 1.6 else c["expression"]
    robot = c["model"] == "robot"
    blink = (t+1.1)%3.65
    closed = min(1, max(math.exp(-((blink-.13)/.073)**2),
                        math.exp(-((age-.11)/.069)**2) if gesture == "blink" else 0))
    world = {}

    def joint(name, parent, offset, rotation=ZERO, scale=None):
        r, p = world[parent] if parent else (np.eye(3, dtype="f"), np.zeros(3, "f"))
        xyz = p + r @ np.asarray(offset, "f")
        if name in c["bones"]:
            rotation = [u+v for u,v in zip(rotation, c["bones"][name])]
        frame = r @ _rot(rotation)
        if scale is not None:
            frame *= np.asarray(scale, "f")
        world[name] = frame, xyz

    joint("root", None, (.018*swing,0,0))
    joint("chest", "root", (0,-.7+.012*sin(t*3),0), (2*thought,-6*point, -.95*swing+4*point))
    down = point if c.get("_portrait") else 0
    joint("head", "chest", (0,1.812,.016), (1.4*swing+12*nod+7*thought+15*down,
          3*sin(1.6*t)-14*point+8*down+5*thought, -2.2*sin(1.9*t)-8*thought))
    for side, sign in (("L",-1), ("R",1)):
        left = side == "L"
        p, w, h = (point,wave,thought) if left else (0,0,0)
        joint("shoulder"+side, "chest", (sign*.489,.735,0),
              (-9-12*opened-30*h-18*w,0,sign*(15+2*swing+59*p-44*down*left+48*w+31*opened+5*h)))
        joint("elbow"+side, "shoulder"+side, (0,-.493,0),
              (-13-20*opened-107*h,0,sign*(12*p+(75+11*sin(11*phase))*w+23*opened)))
        joint("wrist"+side, "elbow"+side, (0,-.473,0),
              (-4-26*opened,0,sign*(3*p+15*w*sin(11*phase)+17*opened)))
        joint("index"+side,"wrist"+side,(-.081,-.236-.089*p,.04), (0,0,-6*p), (1,1+1.05*p,1))
        joint("hip"+side, "root", (sign*.251,-.805,0), (-5,0,sign*4))
        joint("knee"+side, "hip"+side, (0,-.474,0), (9,0,-sign*3))
        joint("ankle"+side, "knee"+side, (0,-.461,0), (-4,sign*7,-sign))
        eyes = .76 if expression == "focus" else 1.18 if expression == "surprise" else 1
        joint("eye"+side, "head", (sign*.31-.024*point,0,.774 if robot else .759),
              (0,sign*(3 if robot else 15),0), (1,eyes*(1-.93*closed),1))
        height = .353 if expression == "surprise" else .268
        joint("brow"+side, "head", (sign*.314,height,.756 if robot else .698),
              (0,sign*13,sign*(17 if expression == "focus" else -8)))
    smile = expression == "smile"
    shock = expression == "surprise"
    joint("mouth", "head", (0,-.25 if robot else -.336,.764 if robot else .745), (17,0,0),
          (.61 if shock else 1 if smile else .76, (.97 if shock else .42 if smile else .2)+mouth*1.1, 1))
    return world


class _DepthBuffer:
    """Windows software OpenGL, offscreen only. No visible window or GPU required."""
    def __init__(self, width):
        from ctypes import WinDLL, c_void_p, c_int, c_uint8, byref
        gl, gdi = WinDLL("opengl32"), WinDLL("gdi32")
        P, I = c_void_p, c_int

        def bind(lib, name, result, *args):
            f = getattr(lib,name)
            f.argtypes, f.restype = list(args), result
            return f

        self.gl, self.gdi = gl, gdi
        self.width = width
        self.dc = self.bitmap = self.old = self.ctx = None
        bind(gdi, "DeleteDC", I, P)
        bind(gdi, "DeleteObject", I, P)
        bind(gdi, "SelectObject", P, P, P)
        bind(gl, "wglDeleteContext", I, P)
        bind(gl, "wglMakeCurrent", I, P, P)
        bind(gl, "wglGetCurrentDC", P)
        bind(gl, "wglGetCurrentContext", P)
        bind(gl, "glClear", None, I)
        bind(gl, "glEnable", None, I)
        bind(gl, "glEnableClientState", None, I)
        bind(gl, "glVertexPointer", None, I,I,I,P)
        bind(gl, "glColorPointer", None, I,I,I,P)
        bind(gl, "glDrawElements", None, I,I,I,P)
        bind(gl, "glReadPixels", None, I,I,I,I,I,I,P)
        bind(gl, "glGetIntegerv", None, I,P)
        self.dc = bind(gdi,"CreateCompatibleDC",P,P)(None)
        if not self.dc:
            raise OSError("offscreen device unavailable")
        # BITMAPINFOHEADER for a 32-bit, bottom-up device-independent bitmap.
        header = (I*10)(40,width,width,1+(32<<16))
        bits = P()
        self.bitmap = bind(gdi,"CreateDIBSection",P,P,P,I,P,P,I)(self.dc,header,0,byref(bits),None,0)
        if not self.bitmap:
            raise OSError("offscreen surface unavailable")
        self.old = gdi.SelectObject(self.dc,self.bitmap)
        # PIXELFORMATDESCRIPTOR: draw to bitmap, generic format, OpenGL, RGBA + Z.
        fmt = (c_uint8*40)(40,0,1,0,28)
        fmt[9], fmt[16], fmt[23] = 32,8,24
        idx = bind(gdi,"ChoosePixelFormat",I,P,P)(self.dc,fmt)
        if not idx or not bind(gdi,"SetPixelFormat",I,P,I,P)(self.dc,idx,fmt):
            raise OSError("pixel format unavailable")
        self.ctx = bind(gl,"wglCreateContext",P,P)(self.dc)
        if not self.ctx:
            raise OSError("OpenGL unavailable")
        before = gl.wglGetCurrentDC(), gl.wglGetCurrentContext()
        if not gl.wglMakeCurrent(self.dc,self.ctx):
            raise OSError("offscreen context unavailable")
        try:
            for flag in (0x0D55,0x0D56):
                n = I()
                gl.glGetIntegerv(flag,byref(n))
                if n.value < 8:
                    raise OSError("missing alpha or depth buffer")
        finally:
            gl.wglMakeCurrent(*before)

    def __del__(self):
        if getattr(self,"ctx", None):
            self.gl.wglDeleteContext(self.ctx)
        if getattr(self,"old", None):
            self.gdi.SelectObject(self.dc,self.old)
        if getattr(self,"bitmap", None):
            self.gdi.DeleteObject(self.bitmap)
        if getattr(self,"dc", None):
            self.gdi.DeleteDC(self.dc)

    def draw(self, u, v, depth, rgb, triangles):
        w, gl = self.width, self.gl
        points = np.column_stack((u*(2/w)-1, v*(2/w)-1, (depth-11)/8)).astype("f")
        colors = np.ascontiguousarray(np.clip(rgb,0,255), "uint8")
        faces = np.ascontiguousarray(triangles,"uint32")
        pixels = np.empty((w,w,4), "uint8")
        before = gl.wglGetCurrentDC(), gl.wglGetCurrentContext()
        if not gl.wglMakeCurrent(self.dc,self.ctx):
            raise RuntimeError("无法启用离屏渲染器")
        try:
            gl.glEnable(0x0B71)                 # GL_DEPTH_TEST
            gl.glClear(0x4100)                 # color and depth
            gl.glEnableClientState(0x8074)     # vertex array
            gl.glEnableClientState(0x8076)     # color array
            gl.glVertexPointer(3,0x1406,0,points.ctypes.data)
            gl.glColorPointer(3,0x1401,0,colors.ctypes.data)
            gl.glDrawElements(4,faces.size,0x1405,faces.ctypes.data)
            gl.glReadPixels(0,0,w,w,0x1908,0x1401,pixels.ctypes.data)
        finally:
            gl.wglMakeCurrent(*before)
        return skia.Image.fromarray(pixels,colorType=skia.kRGBA_8888_ColorType,
                                    alphaType=skia.kPremul_AlphaType)


@lru_cache(maxsize=2)
def _depth(width):
    if sys.platform == "win32":
        try:
            return _DepthBuffer(width)
        except (OSError, AttributeError):
            pass
    return None


def _render(width, state, rig, world):
    x = y = width/2
    size = width/1.32
    xyz, normals, tint, faces, index, names = rig
    camera = _rot((state["pitch"],state["yaw"],0))
    rot = np.stack([camera @ world[k][0] for k in names])
    pos = (np.stack([world[k][1] for k in names]) - np.array([0,.16,0],"f")) @ camera.T
    vertices = np.einsum("nij,nj->ni",rot[index],xyz)+pos[index]
    # Inverse transpose for non-uniform facial deformations.
    normal = np.einsum("nij,nj->ni", (rot/np.sum(rot**2, axis=1, keepdims=True))[index], normals)
    normal /= np.maximum(1.e-6, np.linalg.norm(normal,axis=1,keepdims=True))
    depth = 11 - vertices[:,2]
    scale = size*state["zoom"]*2.34/depth
    u, v = x+vertices[:,0]*scale, y-vertices[:,1]*scale
    a,b,c = faces.T
    front = (u[b]-u[a])*(v[c]-v[a]) < (v[b]-v[a])*(u[c]-u[a])
    triangles = faces[front]
    azimuth = math.radians(state["light"])
    light = np.array([math.sin(azimuth)*.8,.6,math.cos(azimuth)*.8], "f")
    half = light + (0.,0.,1.)
    half /= np.linalg.norm(half)
    key = np.maximum(0, normal @ light)
    specular = np.maximum(0, normal @ half.astype("f"))**24
    rim = np.maximum(0,normal @ np.array([.67,.33,-.66],"f"))**3
    # Cool ambient bounce below, warm key and soft specular highlights.
    shade = .64 + .39*key + .09*normal[:,1]
    rgb = tint*shade[:,None] + (23*specular + 64*rim)[:,None] + np.array([1,2,7],"f")
    buffer = _depth(width)
    if buffer:
        return buffer.draw(u,v,depth,rgb,triangles)
    # Portable fallback with the same vertices and far-to-near triangle ordering.
    surface = skia.Surface(width, width)
    canvas = surface.getCanvas()
    canvas.clear(0)
    z = depth[triangles].sum(axis=1)
    indices = triangles[np.argsort(-z, kind="stable")].ravel()
    r,g,b = np.clip(rgb,0,255).astype("uint32").T
    colors = 0xff000000 | (r<<16) | (g<<8) | b
    points = list(zip(u.tolist(), v.tolist()))
    mesh = skia.Vertices.MakeCopy(skia.Vertices.kTriangles_VertexMode, points, None,
                                  colors.tolist(), indices.tolist())
    canvas.drawVertices(mesh, skia.Paint(Color=skia.ColorWHITE))
    return surface.makeImageSnapshot()


def render(d, cfg, x, y, size, t=0, mouth=0, gesture=None, age=-1, expression=None):
    description = json.dumps({k: cfg[k] for k in COLORS | {"model","parts","haircut","glasses"}},
                             sort_keys=True)
    rig = _build(description)
    state = _state(cfg, t)
    world = _bones(state, t, mouth, gesture, age, expression)
    # Offscreen supersampling removes the hard outer edges of Skia triangle batches.
    scale = abs(d.c.getTotalMatrix().getScaleX())
    width = min(1152, max(160, 32*math.ceil(size*min(1,scale)*2/32)))
    image = _render(width, state, rig, world)
    a = size*1.32
    d.c.drawImageRect(image, skia.Rect.MakeXYWH(x-a/2,y-a/2,a,a),
                      skia.SamplingOptions(skia.FilterMode.kLinear), skia.Paint(Alphaf=d.op))



def draw(d, st, spec):
    cfg = spec["_character"]
    vertical = spec.get("aspect") == "9:16"
    place = cfg["position"]
    stage = place in ("left", "right") or (place == "stage" and st.part["view"] in ("host", "training"))
    if stage:
        if vertical:
            cfg = dict(cfg, _portrait=True)
            x,y,size = (756,382,407) if st.part["view"]=="training" else (540,549,672)
        else:
            x,y,size = (428 if place=="left" else 1494,488,756)
        peak = max([cfg["zoom"]] + [kf.get("zoom", 0) for kf in cfg["keyframes"]])
        safe = (432 if st.part["view"]=="training" else 855) if vertical else 797
        size = min(size,safe/peak)
        right = 1014 if vertical else 1830
    else:
        x,y,size = (944,104,184) if vertical else (1796,76,143)
        right = x - size*.65
    if not spec.get("_silent_stage"):
        d.txt(right,106 if vertical else 77,spec.get("note",""),31 if vertical else 29,
              ink.SOFT,"right",limit=right-(634 if vertical else 956))
    cue = st.lines[st.beat]
    raw = spec["scenes"][st.i]["lines"][st.beat]
    raw = raw if isinstance(raw,dict) else {}
    age = (st.n - cue.get("hit",cue["start"]))/30
    envelope = spec["_identity"].get("_mouth", ())
    speaking = cue["start"] <= st.n < cue["end"] and cfg.get("speaker",cue.get("speaker")) == cue.get("speaker")
    mouth = envelope[st.n] if speaking and st.n < len(envelope) else 0
    t = st.n/30
    if stage:
        ground = y + size*.448*_state(cfg,t)["zoom"]
        d.glow(x,y,size*.6,d.key,.21)
        d.oval(x,ground,size*.205,size*.037,"#000000",.23)
        d.oval(x,ground,size*.149,size*.018,"#000000",.29)
    with d.pose(x,y):
        if place == "left" and not vertical:
            d.c.scale(-1,1)
        render(d,cfg,0,0,size,t,mouth,raw.get("gesture"),age,raw.get("expression"))


def emblem(d, spec, x, y, size, t=0):
    cfg = spec.get("_character", BASE)
    render(d, cfg, x, y, size*.95, t, .08, "wave", .55)


def _caption(d,st,v,vertical=False):
    side = v.get("_host_side", "stage")
    x,y,limit = (540,1063,938) if vertical else ((1260 if side=="left" else 635), 342,1050)
    if side == "badge":
        x,y = (540,699) if vertical else (960,365)
    d.txt(x,y,v["headline"],77,ink.PAPER,"center",limit=limit)
    p = st.hit(len(st.lines)-1,.46)
    if "before" in v:
        with d.pose(x,y+177-40*p,1-.18*p,opacity=ink.ease(1-p*2)):
            d.txt(0,0,v["before"],149,ink.LILAC,"center",limit=limit)
    with d.pose(x,y+177+38*(1-p),1+.07*math.sin(math.pi*p),opacity=ink.ease(p*1.9-.75)):
        d.txt(0,0,v.get("detail",""),149,ink.SEA,"center",limit=limit)


VIEWS = {"host": _caption}
PORTRAIT_VIEWS = {"host": lambda d,st,v: _caption(d,st,v,True)}


def export_glb(cfg, path, time=0):
    """Portable glTF 2.0 snapshot. Each rigid joint is an editable scene node."""
    cfg = load(cfg)
    _number(time,0,86400,"time")
    desc = {k:cfg[k] for k in COLORS | {"model","parts","haircut","glasses"}}
    xyz, normal, tint, faces, owners, names = _build(json.dumps(desc,sort_keys=True))
    pose = _bones(_state(cfg,time),time,0,None,-1,None)
    parents = {"chest":"root","head":"chest","mouth":"head"}
    for side in ("L","R"):
        for a,b in (("chest","shoulder"),("shoulder","elbow"),("elbow","wrist"),
                    ("wrist","index"),("root","hip"),("hip","knee"),("knee","ankle"),
                    ("head","eye"),("head","brow")):
            parents[b+side] = a if a in ("root","chest","head") else a+side
    data = bytearray()
    doc = {"asset":{"version":"2.0","generator":"Lightpath Video"},
           "scene":0,"scenes":[{"nodes":[names.index("root")]}],
           "nodes":[],"meshes":[],"accessors":[],"bufferViews":[],
           "materials":[{"pbrMetallicRoughness":{"metallicFactor":0,"roughnessFactor":.62}}]}

    def append(a, indices=False, bounds=False):
        values = np.asarray(a,dtype="<u2" if indices else "<f4")
        view = len(doc["bufferViews"])
        doc["bufferViews"].append(dict(buffer=0,byteOffset=len(data),byteLength=values.nbytes,
                                       target=34963 if indices else 34962))
        data.extend(values.tobytes())
        data.extend(bytes(-len(data)%4))
        accessor = dict(bufferView=view,count=len(values),componentType=5123 if indices else 5126,
                        type="SCALAR" if indices else "VEC3")
        if bounds:
            accessor.update(min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist())
        doc["accessors"].append(accessor)
        return len(doc["accessors"])-1

    def matrix(bone):
        m = np.eye(4)
        m[:3,:3], m[:3,3] = pose[bone]
        return m

    for j,name in enumerate(names):
        sel = owners == j
        remap = np.cumsum(sel)-1
        tri = remap[faces[sel[faces[:,0]]]]
        # Remove coincident polar vertices at the tips of the parametric shapes.
        a,b,c = xyz[sel][tri].transpose(1,0,2)
        tri = tri[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-10]
        color = tint[sel]/255
        linear = np.where(color <= .04045,color/12.92,((color+.055)/1.055)**2.4)
        attrs = {"POSITION":append(xyz[sel],bounds=True),"NORMAL":append(normal[sel]),
                 "COLOR_0":append(linear)}
        primitive = dict(attributes=attrs,indices=append(tri.ravel(),indices=True),material=0)
        doc["meshes"].append(dict(name=name,primitives=[primitive]))
        local = matrix(name)
        if name in parents:
            local = np.linalg.solve(matrix(parents[name]),local)
        else:
            local[1,3] += 1.89
        node = dict(name=name,mesh=j,matrix=local.T.ravel().tolist())
        children = [i for i,k in enumerate(names) if parents.get(k) == name]
        if children:
            node["children"] = children
        doc["nodes"].append(node)
    doc["buffers"] = [{"byteLength":len(data)}]
    manifest = json.dumps(doc,separators=(",",":")).encode("utf8")
    manifest += b" "*(-len(manifest)%4)
    with Path(path).open("xb") as f:
        f.write(struct.pack("<4sII",b"glTF",2,28+len(manifest)+len(data)))
        f.write(struct.pack("<I4s",len(manifest),b"JSON")+manifest)
        f.write(struct.pack("<I4s",len(data),b"BIN\0"))
        f.write(data)


def main():
    parser = argparse.ArgumentParser(description="光迹角色造型与导出")
    parser.add_argument("action", choices=("new","export","preview","glb"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--model",choices=("host","robot"))
    parser.add_argument("--time",type=float,default=0)
    args = parser.parse_args()
    data = load(args.source.name,args.source.parent) if args.source else load({})
    if args.model:
        data["model"] = args.model
    if args.action == "glb":
        if args.path.suffix.lower() != ".glb":
            parser.error("请为三维模型指定 .glb 文件")
        export_glb(data,args.path,args.time)
    elif args.action == "preview":
        if args.path.exists() or args.path.suffix.lower() != ".png":
            parser.error("预览请指定新的 .png 文件")
        surface = skia.Surface(1440,960)
        brush = ink.Brush(surface.getCanvas())
        brush.c.clear(0xff131527)
        for i,name in enumerate(POSES):
            x,y = (i%3)*480+240, (i//3)*480+221
            render(brush,dict(data,pose=name,keyframes=[]),x,y,443,.58)
            brush.txt(x,y+218,name,28,ink.SOFT,"center")
        surface.makeImageSnapshot().save(str(args.path),skia.kPNG)
    else:
        save(data,args.path)


if __name__ == "__main__":
    main()
