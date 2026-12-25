"""Frame-addressable action primitives. Times are seconds from the cue."""
import math
from ink import ease, sat, mix


def contact(t, lead=.48):
    """Height above the desk and residual energy, both normalized."""
    if lead <= 0:
        raise ValueError("落下时间须为正")
    if t < 0:
        return 1-sat(1+t/lead)**2, 0.
    # A heavy glass rebounds only a few millimetres. Ice continues moving.
    return .018*math.sin(math.pi*sat(t/.115)), math.exp(-5*t)


def stamp(t, duration=.22):
    """Scale/opacity from approach through compression to rest."""
    if duration <= 0:
        raise ValueError("落印时间须为正")
    p = sat(1+t/duration)
    return 1+.46*(1-p*p)-.075*math.sin(math.pi*sat(t/.12)), ease(p)


def travel(d, start, end, u, h, lift=70):
    """A curved moving highlight that connects a source with a result."""
    if not 0 < u < 1:
        return
    def point(v):
        return mix(start[0],end[0],v), mix(start[1],end[1],v)-4*lift*v*(1-v)
    x,y=point(u)
    a=min(1,u*7,(1-u)*7)
    for i in range(1,10):
        d.line(*point(max(0,u-i*.026)),*point(max(0,u-(i-1)*.026)),h,7-.55*i,(1-i/10)*a)
    d.glow(x,y,72,h,a*.7)
    d.star(x,y,19,"#FFF2C8",a)


def cue(st, line, name=None):
    if name:
        return st.beat_time(line,name)
    v=st.lines[line]
    return (st.n-v.get("hit",v["start"]))/30
