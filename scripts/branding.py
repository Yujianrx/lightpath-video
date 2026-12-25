"""Optional Lightpath title sequence with a synthesized three-note signature."""
from math import sin, cos, pi
import numpy as np
from ink import ease, badge, font, PAPER, LILAC, SEA

IN_FRAMES = 54
OUT_FRAMES = 57
FOLLOW_FRAMES = 66
FOLLOW_DEFAULT = "关注我，看更多动画讲解"


def follow_text(spec):
    """A visual invitation only. Never add narration or a second title sequence."""
    value = spec.get("follow", True)
    if value is False or spec.get("_silent_stage"):
        return None
    if value is True:
        brand = options(spec)
        value = brand["closing"] if brand and "关注" in brand["closing"] else FOLLOW_DEFAULT
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= 20
            or len(value.splitlines()) != 1 or any(ord(ch) < 32 or ch in "\u2028\u2029" for ch in value)
            or 0 in font(50).textToGlyphs(value)):
        raise ValueError("follow 请用布尔值或 1–20 字、字体支持的单行文案")
    return value.strip()


def draw_follow(d, spec, track, portrait, n):
    """Animate a small plus on the existing avatar. Reserve one clean line for the invitation."""
    import identity
    f = n - track["panels"][-1]["end"]
    label = track["follow"]
    if spec.get("scenes") and spec["scenes"][-1].get("view")=="cafe" and not spec.get("brand"):
        import cafestory
        return cafestory.farewell(d,f,portrait,label)
    closing = track.get("brand", {}).get("closing", "").strip()
    if "关注" in closing or closing == label:
        closing = ""
    x, y = (540, 753) if portrait else (960, 390)
    if closing:
        y -= 58
    limit = 898 if portrait else 1580
    p, q = ease(f/10), ease((f-5)/9)
    pulse = sin(pi*ease((f-14)/12))
    t = f / 30
    with d.pose(x, y+26*(1-p), opacity=.38+.62*p):
        d.glow(0, 0, 474, d.key, .38+.08*pulse)
        with d.pose(k=.84+.16*p+.052*sin(pi*p)):
            if not identity.logo(d, spec, 0, 0, 268, t):
                d.disc(0, 0, 121, d.palette.shade)
                d.disc(0, 0, 121, d.key, 1, 6)
                d.disc(0, -35, 37, d.palette.highlight)
                d.curve([(-69,59),(-54,-7),(54,-7),(69,59)], d.palette.highlight, 17)
        with d.pose(99, 90, .47+.53*q+.18*pulse, angle=-45*(1-q), opacity=q):
            d.disc(0, 0, 58, d.palette.background)
            d.disc(0, 0, 49, SEA)
            d.line(-21, 0, 21, 0, d.palette.background, 11)
            d.line(0, -21, 0, 21, d.palette.background, 11)
            ring = ease((f-16)/17)
            d.disc(0, 0, 52+58*ring, SEA, .7*(1-ring)*q, 4)
        for i, (a, b, size) in enumerate(((-214,-59,17),(197,-125,23),(-175,98,12),(262,23,10))):
            v = ease((f-4-2*i)/9)
            with d.pose(a*(.7+.3*v), b+7*sin(3*t+i), angle=23*sin(t*2+i)):
                d.star(0, 0, size*(1+.26*pulse), (LILAC,PAPER,SEA)[i%3], v)
        if closing:
            d.txt(0, 221, closing, 69, LILAC, "center", p, limit=limit)
        reveal = ease((f-2)/10)
        d.txt(0, (335 if closing else 253)+28*(1-reveal), label,
              86 if portrait else 89, PAPER, "center", reveal, limit=limit)


def options(spec):
    cfg = spec.get("brand", False)
    if cfg is False:
        return None
    if cfg is True:
        cfg = {}
    if not isinstance(cfg, dict) or set(cfg)-{"name", "closing", "sound"}:
        raise ValueError("brand 允许布尔值或含 name、closing、sound 的对象")
    result = {"name":spec.get("series") or "光迹科普", "closing":"光迹科普", "sound":True, **cfg}
    for key in ("name","closing"):
        s = result[key]
        if not isinstance(s,str) or not s.strip() or len(s)>20 or "\n" in s:
            raise ValueError("片头与片尾文案须为 1–20 字单行文字")
    if type(result["sound"]) is not bool:
        raise ValueError("brand.sound 须为布尔值")
    return result


def signature(mix, rate, stride):
    for start, notes in ((0, (392, 493.88, 659.26)),
                         (len(mix)-OUT_FRAMES*stride, (659.26, 493.88, 392))):
        for i, freq in enumerate(notes):
            pos = start+int(rate*(.12+i*.19))
            t = np.arange(int(.88*rate))/rate
            phase = 2*pi*freq*t
            envelope = (1-np.exp(-120*t))*np.exp(-5*t)*np.minimum(1,(.88-t)/.06)
            mix[pos:pos+len(t)] += .107*envelope*(np.sin(phase)+.16*np.sin(phase*2))


def draw(d, cfg, portrait, n, total):
    opening = n < IN_FRAMES
    length = IN_FRAMES if opening else OUT_FRAMES
    elapsed = n if opening else n-total+length
    x,y = (540,865) if portrait else (960,465)
    label = cfg["name"] if opening else cfg["closing"]
    u=elapsed/length
    alpha=ease(elapsed/7)*ease((length-elapsed)/8)
    with d.pose(x,y,opacity=alpha):
        d.glow(0,-70,460,d.key,.26)
        for i in range(3):
            p=ease((elapsed-3-i*5.7)/16)
            angle=u*64+i*120
            col=(LILAC,SEA,PAPER)[i]
            d.arc(0,-70,164,angle,100*p,col,3,.64*p)
            a=(angle+100*p)*pi/180
            d.signal(164*cos(a),-70+164*sin(a),7,col,p)
        badge(d,0,-70,2.25+.63*ease(u*3),u*2*pi)
        p=ease((elapsed-8)/12)
        d.txt(0,219+25*(1-p),label,94,PAPER,"center",p,limit=936 if portrait else 1560)
