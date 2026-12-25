"""Soft-serve latte for the cream cat café. All poses are sampled in seconds."""
from functools import lru_cache
from math import sin

import skia
from ink import Brush, color, sat


COCOA = "#733923"
MILK = "#FFF9DD"
WHITE = "#FFFFFF"


def _shape(d, points, start, end, tones, stroke=None, weight=3, alpha=1):
    path = skia.Path().moveTo(*points[0])
    for p in points[1:]:
        if len(p)==2:
            path.lineTo(*p)
        else:
            path.cubicTo(*p)
    path.close()
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([start,end],[color(h,alpha) for h in tones]))
    d.c.drawPath(path,p)
    if stroke:
        d.c.drawPath(path,d.pen(stroke,1,weight))


def _paw(d):
    d.disc(0,3,56,"#FFDA98")
    d.disc(0,0,56,COCOA)
    d.disc(0,0,52,"#8C4121")
    d.disc(0,0,51,"#FFE49C",1,2)
    d.glow(-11,13,46,"#F78A35",.62)
    for x,y,r,angle in [(-30,-9,7.5,-26),(-11,-23,9,-9),(11,-23,9,9),(30,-9,7.5,26)]:
        with d.pose(x,y,angle=angle):
            d.oval(0,1,r,r*1.32,"#D9822A")
            d.oval(0,-1,r,r*1.26,"#FFD86C")
            d.oval(-2,-5,r*.39,r*.44,"#FFF6CC")
    _shape(d,[(0,-6),(-14,-6,-15,6,-23,12),(-35,24,-24,37,-12,33),
              (-3,30,3,30,12,33),(24,37,35,24,23,12),(15,6,14,-6,0,-6)],
           (-2,-6),(5,33),["#FFF4AB","#FFC247","#FFE786"],"#F8AE3F",1.5)
    d.curve([(-19,23),(-20,20),(-18,18),(-14,15)],MILK,4)
    d.arc(0,0,48,60,65,WHITE,2,.87)


def _glass(d):
    _shape(d,[(-128,-218),(-137,-175,-133,-67,-109,-32),
              (-79,9,79,9,109,-32),(133,-67,137,-175,128,-218)],
           (-129,-85),(135,-85),["#FFDB9C","#FFF4DC","#FFD694","#FFA853","#BD5D29"],COCOA,4)
    _shape(d,[(-118,-217),(-128,-154,-120,-62,-95,-39),
              (-69,-12,71,-12,95,-39),(120,-62,128,-154,118,-217)],
           (0,-200),(24,-18),["#AD491D","#EF7627","#FFAB40","#FFD780","#FFE7B7"])
    _shape(d,[(-120,-109),(-83,-42,-38,-138,9,-90),(48,-51,69,-87,117,-95),
              (113,-47,100,-18,1,-18),(-102,-18,-112,-51,-120,-109)],
           (15,-105),(16,-19),["#FFDB85","#FFF1C5","#FFCE76"],alpha=.86)
    d.glow(-58,-104,106,"#FFCE4E",.68)
    d.curve([(-95,-43),(-62,-12),(64,-12),(95,-43)],"#FFFEDE",6,.78)
    d.curve([(-102,-48),(-88,-31),(-69,-29),(-45,-26)],WHITE,4)
    d.curve([(113,-162),(115,-128),(112,-98),(106,-79)],MILK,6,.65)
    d.curve([(-106,-175),(-110,-154),(-108,-130),(-105,-116)],WHITE,14,.78)
    d.oval(-100,-94,6,8,WHITE,.86)
    with d.pose(0,-112):
        _paw(d)
    _shape(d,[(-133,-229),(-83,-205,83,-205,133,-229),
              (144,-227,142,-205,132,-201),(94,-180,-94,-180,-132,-201),
              (-142,-205,-144,-227,-133,-229)],
           (-135,-206),(141,-206),["#FFDC9B",WHITE,"#FFEBB6","#FFD38C","#E89A51"],COCOA,3.6)
    d.curve([(-116,-213),(-104,-210),(-83,-206),(-65,-205)],WHITE,6)
    d.disc(-51,-204,3,WHITE)


def _cream(d):
    # Three asymmetric coils. Their shared base is hidden behind the glass lip.
    _shape(d,[(-128,-208),(-149,-241,-106,-263,-73,-266),
              (-10,-277,32,-286,66,-275),(103,-263,146,-261,128,-209)],
           (0,-268),(0,-213),["#FFCB86","#FFF2C7",WHITE,"#FFE6A6"],COCOA,4)
    _shape(d,[(-91,-246),(-119,-249,-113,-280,-84,-289),
              (-46,-300,12,-296,45,-310),(75,-316,107,-287,97,-266),
              (84,-239,13,-254,-32,-234),(-57,-224,-67,-223,-88,-224),
              (-67,-232,-59,-239,-56,-249),(-66,-246,-79,-245,-91,-246)],
           (-8,-303),(0,-238),["#FFDC97","#FFFAE1",WHITE,"#FFF2C8","#FFD180"],"#A4592C",3)
    _shape(d,[(-58,-276),(-84,-282,-70,-311,-40,-317),
              (-21,-321,-15,-326,-21,-339),(1,-346,60,-312,39,-292),
              (23,-276,-39,-283,-56,-267),(-55,-271,-54,-274,-58,-276)],
           (-13,-332),(1,-273),["#FFF8DC",WHITE,"#FFF4CC","#FFCB7F"],"#9E5026",3.3)
    d.curve([(-93,-263),(-82,-272),(-76,-272),(-68,-272)],WHITE,6)
    d.curve([(-115,-232),(-111,-238),(-107,-241),(-102,-242)],WHITE,5)
    d.curve([(73,-252),(108,-254),(117,-239),(117,-225)],"#F4BA68",7,.53)


def _cherry(d):
    d.curve([(0,-19),(1,-42),(9,-53),(21,-60)],"#603518",5)
    _shape(d,[(8,-46),(20,-67,45,-58,53,-52),(43,-34,25,-35,8,-46)],
           (30,-57),(30,-37),["#CBF566","#66A43F"],"#53692D",2.6)
    d.curve([(12,-45),(20,-48),(26,-48),(37,-49)],"#598329",2)
    _shape(d,[(0,-24),(-23,-34,-40,-9,-23,14),(-12,29,9,31,22,16),
              (42,-9,25,-33,0,-24)],
           (-14,-21),(15,24),["#FF8D69","#FF4742","#D51525","#AF1425"],"#892A24",3.4)
    d.oval(-13,-11,6,5,WHITE,.92)
    d.disc(-20,-2,2.5,MILK)
    d.curve([(8,19),(16,17),(19,12),(21,7)],"#FF9065",3,.77)


_FILTER = skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kNearest)


@lru_cache(maxsize=3)
def _layer(draw_layer):
    x,y,w,h = {_glass:(-144,-235,288,239),_cream:(-142,-349,284,151),
               _cherry:(-35,-66,92,100)}[draw_layer]
    surface = skia.Surface(w*2,h*2)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    canvas.scale(2,2)
    canvas.translate(-x,-y)
    draw_layer(Brush(canvas))
    image = surface.makeImageSnapshot().withDefaultMipmaps()
    return image, skia.Rect.MakeXYWH(x,y,w,h)


def draw(d,x,y,scale,t,*,impact=0.,variant=0):
    """Anchor the glass at its foot. The cream and cherry follow with a lag."""
    if d.op < .002 or scale <= 0:
        return
    phase = 3.9*t + int(variant)%2*1.4
    contact = sat(impact)
    bounce = contact*sin(20*t)
    with d.pose(x,y,scale):
        if d.op < .999:
            d.c.saveLayer(skia.Rect.MakeLTRB(-162,-437,162,3),skia.Paint(Alphaf=d.op))
        d.c.scale(1-.033*bounce,1+.042*bounce)
        with d.pose(0,-222):
            d.c.scale(1,1+.011*sin(phase)+.068*bounce)
            d.c.translate(0,222)
            if int(variant)%2:
                d.c.scale(-1,1)
            d.c.drawImageRect(*_layer(_cream),_FILTER)
            with d.pose(43,-317+1.7*sin(phase-.5)+contact*5*sin(20*t-.72),
                        angle=3*sin(phase)+contact*9*sin(20*t-.8)):
                d.c.drawImageRect(*_layer(_cherry),_FILTER)
        d.c.drawImageRect(*_layer(_glass),_FILTER)
        Brush(d.c).star(38,-145,5.5+2.7*sin(phase),MILK)
        if d.op < .999:
            d.c.restore()
