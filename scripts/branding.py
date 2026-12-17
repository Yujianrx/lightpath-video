"""Optional Lightpath title sequence with a synthesized three-note signature."""
from math import sin, cos, pi
import numpy as np
from ink import ease, badge, PAPER, LILAC, SEA

IN_FRAMES = 54
OUT_FRAMES = 57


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
