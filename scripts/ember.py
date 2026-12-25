"""流光 · deterministic, cue-bound light paths and a two-operand proof shot."""
from decimal import Decimal
from functools import lru_cache
from math import cos, isfinite, pi, sin
from operator import add, mul, sub

import skia
from ink import INK, LILAC, PAPER, SEA, SOFT, WARM, ease, font, mix, sat


OPS = {"+": add, "-": sub, "*": mul}


def _short(text, name, limit, empty=False):
    if (not isinstance(text, str) or (not empty and not text.strip()) or
            len(text) > limit or len(text.splitlines()) > 1 or
            any(ord(char) < 32 for char in text) or 0 in font(50).textToGlyphs(text)):
        raise ValueError(f"trace 的 {name} 请用字体支持的单行文字，最多 {limit} 字")


def _decimal(value):
    if (type(value) not in (int, float) or abs(value) > 99999999 or not isfinite(value)
            or Decimal(str(value)).as_tuple().exponent < -6):
        raise ValueError("trace 操作数限八位整数部分和六位小数，请先换算单位")
    return Decimal(str(value))


def _string(n):
    return format(n.normalize(), "f") if n else "0"


@lru_cache(256)
def _numbers(a, b, operation, signed):
    # The same two exact decimal strings are used for both display and calculation.
    first, second = Decimal(a), Decimal(b)
    result = OPS[operation](first, second)
    label = ("+" if result > 0 and signed else "") + _string(result)
    return _string(first), _string(second), label


def numbers(scene):
    return _numbers(str(scene["rows"][0][1]), str(scene["rows"][1][1]),
                    scene["op"], scene.get("signed", False))


def validate(scene):
    if not isinstance(scene.get("op"), str) or scene["op"] not in OPS:
        raise ValueError("trace 的 op 请选 +、- 或 *")
    if scene.get("motif", "orbit") not in ("orbit", "latte"):
        raise ValueError("trace 的 motif 可选 orbit、latte")
    if type(scene.get("signed", False)) is not bool:
        raise ValueError("trace 的 signed 必须是布尔值")
    if ("count_unit" in scene or "result_unit" in scene) and scene["op"] != "*":
        raise ValueError("count_unit 和 result_unit 只能用于乘法")
    if "result" in scene:
        raise ValueError("trace 根据 rows 计算结果，请删除手填的 result")
    _short(scene.get("headline"), "headline", 18)
    _short(scene.get("result_label"), "result_label", 9)
    for key in ("unit", "count_unit", "result_unit"):
        _short(scene.get(key, ""), key, 3, True)
    rows = scene.get("rows")
    if not isinstance(rows, list) or len(rows) != 2:
        raise ValueError("trace 的 rows 需要两组 [名称, 数值]")
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("请按 [名称, 数值] 填写 trace 的每一行")
        _short(row[0], "名称", 7)
        _decimal(row[1])
    if any(len(s) > 10 for s in numbers(scene)):
        raise ValueError("trace 的结果或操作数过长，请先换算单位")
    cues = []
    for line in scene.get("lines", []):
        if isinstance(line, dict) and isinstance(line.get("beats"), dict):
            cues.extend(k for k in line["beats"] if k in ("factor", "answer"))
    if len(cues) != len(set(cues)):
        raise ValueError("每镜的 factor、answer 动作各限一次")


def light(d, start, end, progress, colour, bend=0):
    """One stroke with a short, tapered tail. Position is a function of time only."""
    ax, ay = start
    dx, dy = end[0] - ax, end[1] - ay
    length = max(1, (dx * dx + dy * dy) ** .5)
    q = sat(progress)

    def at(t):
        offset = 4 * bend * t * (1 - t) / length
        return ax + dx * t - dy * offset, ay + dy * t + dx * offset

    # A quadratic arc rendered exactly as a cubic.
    def segment(u, alpha):
        ex, ey = at(u)
        px, py = at(u * .5)
        bx, by = 2 * px - .5 * (ax + ex), 2 * py - .5 * (ay + ey)
        d.curve([start, (mix(ax, bx, 2/3), mix(ay, by, 2/3)),
                 (mix(ex, bx, 2/3), mix(ey, by, 2/3)), (ex, ey)], colour, 3, alpha)
    segment(1, .14)
    if q <= 0:
        return
    segment(q, .48)
    opacity = 1 - ease((q - .80) / .20)
    if opacity <= 0:
        return
    for i in range(8):
        a = max(0., q - min(.42, 110 / length) * (8 - i) / 8)
        b = max(0., q - min(.42, 110 / length) * (7 - i) / 8)
        if b > a:
            d.line(*at(a), *at(b), colour, 2 + i * .72, opacity * (i + 1) / 8)
    d.signal(*at(q), 10, colour, opacity)


def _latte(d, x, y, k, time):
    """Draw an iced latte directly from paths, including the sealed lip and ice."""
    with d.pose(x, y, k):
        d.oval(4, 132, 110, 15, "#010813", .62)
        d.oval(0, 130, 80, 11, "#714832", .53)
        # Tapered glass. Keep the contours crisp even on a small phone.
        outline = skia.Path()
        outline.moveTo(-102, -122)
        outline.lineTo(-79, 111)
        outline.cubicTo(-75, 142, 75, 142, 79, 111)
        outline.lineTo(102, -122)
        outline.close()
        d.c.save()
        d.c.clipPath(outline, doAntiAlias=True)
        d.grad(-103, -122, 206, 255, "#F4AC5B", "#FFF0CB", vertical=True)
        d.oval(-13, -68, 144, 81, "#AC552D")
        d.curve([(-120,-66), (-74,1), (-35,-23), (-22,34),
                 (-13,72), (45,71), (72,98)], "#E6A263", 29, .7)
        d.curve([(-120,-44), (-50,12), (-42,-18), (-38,35),
                 (-32,74), (42,79), (68,98)], "#FFE2AF", 14, .78)
        d.oval(30, -125, 150, 92, "#6B301D")
        d.oval(50, -68, 40, 90, "#9D4B27", .60)
        d.oval(0, -104, 108, 24, "#421D15")
        for i, (ix, iy, a) in enumerate(((-63,-84,-16), (-11,-97,23), (48,-76,-26), (0,-49,12))):
            with d.pose(ix, iy + sin(time * 2.5 + i) * 1.5, angle=a):
                d.grad(-22, -22, 44, 44, "#FFF8DF", "#DB9D67", 9, .54, True)
                d.rect(-22, -22, 44, 44, "#FFF7DF", 9, .54, 2)
                d.line(-16, -15, 7, -15, PAPER, 3, .70)
        d.grad(-100, -124, 86, 266, "#673323", "#E2B77A", 0, .22)
        d.grad(58, -124, 46, 266, "#ECB887", "#80391B", 0, .36)
        d.line(-82, -102, -61, 112, "#FFF4DB", 12, .48)
        d.line(90, -100, 68, 94, "#FFF4DB", 5, .68)
        for i in range(17):
            dx, dy = -73 + (29*i)%145, -94 + (57*i)%185
            d.oval(dx, dy + 2, 2+i%3, 3+i%3, "#49220E", .23)
            d.disc(dx, dy, 1.5+i%3, "#FFFAE9", .65)
        d.c.restore()
        d.c.drawPath(outline, d.pen("#FFEBD0", .65, 2))
        d.rect(-109, -127, 218, 16, "#E6D3B8", 8)
        d.oval(0, -126, 109, 17, "#E5C7A3")
        d.oval(0, -126, 97, 11, "#703321")
        d.oval(0, -126, 106, 15, "#FFFFE6", .94, 4)
        d.rect(-98, -119, 177, 3, "#FFFFE6", 2, .97)
        d.disc(0, 30, 39, "#162837", .93)
        d.oval(0, 30, 31, 30, "#EABF85", .97, 2)
        d.star(0, 30, 22, LILAC)
        d.disc(15, 16, 3, SEA)


def _timing(st):
    """Anchor the second operand and the outcome to action words, sync or speech."""
    first, last = st.lines[0], st.lines[-1]
    span = st.part["end"] - st.part["start"]
    points = {}
    for i, line in enumerate(st.lines):
        for key in ("factor", "answer"):
            if key in line.get("beats", {}):
                points[key] = st.n - 30 * st.beat_time(i, key)
    second = points.get("factor", first.get("hit", mix(first["start"], first["end"], .25)))
    fallback = last.get("hit") if len(st.lines) > 1 else None
    answer = points.get("answer", fallback if fallback is not None else mix(last["start"], last["end"], .62))
    # Leave time to read the answer even in quick cuts.
    end = st.part["end"] - min(13, span * .14)
    answer = min(answer, end - min(8, span * .14))
    second = min(second, answer - min(10, span * .2))
    first_frame = st.part["start"]
    second = max(first_frame, second)
    answer = max(second + min(2, span * .15), answer)
    return [(st.n - k) / 30 for k in (second, answer)]


def _amount(d, x, y, value, unit, size, limit, colour):
    d.txt(x, y, value + unit, size, colour, "center", limit=limit)


def _ring(d, x, y, r, colour, q):
    d.glow(x, y, r * 1.56, colour, .17 * q)
    d.disc(x, y, r, d.palette.shade, .8)
    d.disc(x, y, r, colour, .23, 2)
    d.arc(x, y, r, -116, 359.9*q, colour, 4, .91)
    d.arc(x, y, r+10, -116, 119*q, colour, 2, .53)
    if 0 < q < 1:
        a = (-116 + 359.9*q) * pi/180
        d.signal(x+r*cos(a), y+r*sin(a), 8, colour, sin(pi*q))


def _draw(d, st, v, vertical):
    a, b, answer = numbers(v)
    unit = v.get("unit", "")
    unit_b = v.get("count_unit", "") if v["op"] == "*" else unit
    signed = v.get("signed", False)
    colour = WARM if answer.startswith("-") else SEA if signed and answer.startswith("+") else LILAC
    latte = v.get("motif") == "latte"
    width = 1080 if vertical else 1920
    cx = width / 2
    ytitle = 263 if vertical else 175
    d.txt(cx, ytitle, v["headline"], 85 if vertical else 76, PAPER, "center", limit=width-190)

    # Do not wait for the cue to start the motion. The impact marks the spoken word.
    second, result = _timing(st)
    p = ease((second+.16)/.38)
    q = ease((result+.16)/.38)
    line_a = ease((second+.41)/.50)
    line_b = ease((result+.45)/.52)
    if vertical:
        left, right, y = 282, 798, 624
        rx, ry, radius = 540, 1192, 210
        light(d, (right, y+(286 if latte else 230)), (rx+105, ry-radius+28), line_b, colour, -18)
    else:
        left, right, y = 337, 940, 477
        rx, ry, radius = 1551, 536, 220
        light(d, (right+146, y), (rx-radius+6, y), line_b, colour, -52)
        d.txt((right+146+rx-radius+6)/2, y, "=", 80, LILAC, "center", .22+.78*q)
    mid = (left+right)/2
    light(d, (left+143, y), (right-143, y), line_a, d.key, -57)
    symbol = {"+":"+", "-":"−", "*":"×"}[v["op"]]
    d.txt(mid, y, symbol, 83, LILAC, "center", .54+.46*p)

    for i, (x, number, suffix) in enumerate(((left, a, unit), (right, b, unit_b))):
        show = p if i else 1
        dy = (1-show)*-44
        if i and second > 0:
            dy += 6 * sin(pi * ease((second-.17)/.23))
        with d.pose(x, y+dy, opacity=.14+.86*show):
            if latte:
                _latte(d, 0, -35, 1.14, st.t + i)
            else:
                d.glow(0, 0, 160, d.key if i else SEA, .16)
                d.disc(0, 0, 129, d.palette.shade, .57)
                d.disc(0, 0, 129, LILAC if i else SOFT, .62, 2)
                phase = -132 + 36*ease(st.u)
                d.arc(0, 0, 137, phase, 72, d.key, 4)
                theta = (phase + 72) * pi/180
                d.disc(137*cos(theta), 137*sin(theta), 4.5, LILAC)
        with d.pose(x, y, opacity=show):
            _amount(d, 0, 165 if latte else 0, number, suffix,
                    66 if latte else 70, 315 if latte else 228, LILAC if i else PAPER)
        d.txt(x, y+(243 if latte else 185), v["rows"][i][0], 42, SOFT, "center", limit=372)
    _ring(d, rx, ry, radius, colour, ease((result+.06)/.68))
    if q < 1:
        d.txt(rx, ry+26, "?", 102, SOFT, "center", .63*(1-q))
    with d.pose(rx, ry+33 + 21*(1-q), k=.94+.06*q, opacity=q):
        _amount(d, 0, 0, answer, v.get("result_unit", unit), 99, 350, colour)
    d.txt(rx, ry-69, v["result_label"], 42, PAPER, "center", limit=335)


def landscape(d, st, scene):
    _draw(d, st, scene, False)


def portrait(d, st, scene):
    _draw(d, st, scene, True)


VIEWS = {"trace":landscape}
PORTRAIT_VIEWS = {"trace":portrait}
