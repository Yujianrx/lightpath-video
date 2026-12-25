"""Morning light over a small patisserie. Two independently movable planes."""
from functools import lru_cache
import math
import random

import skia
from ink import Brush, color


def _ball(d, x, y, rx, ry, light, shade, alpha=1):
    with d.pose(x, y):
        d.c.scale(rx, ry)
        paint = d.pen('#FFFFFF', alpha)
        paint.setShader(skia.GradientShader.MakeRadial(
            (-.42, -.53), 1.47, [color(light), color(shade)]))
        d.c.drawCircle(0, 0, 1, paint)


def _garden(d):
    d.grad(-282, 242, 641, 670, '#FFFFEF', '#99C5AD', 288)
    pane = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-245, 271, 571, 621), 251, 251)
    d.c.save()
    d.c.clipRRect(pane, doAntiAlias=True)
    d.grad(-250, 265, 580, 640, '#75C6E6', '#FCFFF1', vertical=True)
    for x,y in ((47,445),(245,576)):
        d.oval(x,y,128,28,'#FFFFF3',.89)
        d.disc(x+12,y-31,50,'#FFFFF3',.91)
        d.disc(x-38,y-17,33,'#FFFFF3')
    for x,y,r,h in ((51,808,222,'#A7D9BC'), (272,847,224,'#8CCBAD'),
                    (-38,843,197,'#8DBF92'), (214,926,216,'#BBDA87')):
        _ball(d,x,y,r,r,'#E2F597',h)
    for x,y,r in ((37,633,9),(70,653,6),(11,599,17),(177,614,28),(255,678,19)):
        d.disc(x,y,r,'#FFFEC1',.64)
    d.rect(163,253,22,650,'#FFE3AE')
    d.rect(163,253,13,650,'#FFFFEA')
    d.rect(-204,532,566,24,'#F5DBAB')
    d.rect(-204,532,566,15,'#FFFFEA')
    d.glow(135,461,258,'#FFFAB6',.63)
    d.c.restore()
    d.poly([(-190,447),(216,363),(930,920),(287,920)],'#FFFFD5',a=.17)
    d.poly([(240,397),(299,406),(974,860),(895,848)],'#FFFEDF',a=.18)


def _plant(d):
    with d.pose(72,795):
        d.oval(10,86,119,17,'#846547',.24)
        for x,y,r,angle in ((-7,-245,1,2),(-93,-152,.84,-43),(86,-169,.9,50),
                            (-56,-79,.88,-56),(29,-74,.69,24),(93,-54,.66,66)):
            d.curve([(0,17),(x*.08,y*.6),(x*.6,y*.82),(x,y)],'#579D6E',8)
            with d.pose(x,y,r,angle):
                _ball(d,0,-15,52,89,'#D1E989','#428E64')
                d.curve([(0,70),(6,31),(3,-33),(-6,-65)],'#EBFAAD',4,.62)
                d.oval(-28,-38,8,21,'#FFFFCB',.37)
        _ball(d,0,8,98,79,'#FFE1AE','#D97B51')
        d.grad(-96,-59,192,41,'#FFEDC7','#E79267',21)
        d.oval(0,-53,85,9,'#AF6543',.67)
        for x in (-58,-22,12,43):
            d.line(x,-70,x*.86,-52,'#609862',7)
        d.oval(-9,24,20,16,'#FFF4CF')
        for x,y in ((-31,8),(-19,0),(-4,0),(10,9)):
            d.disc(x,y,6,'#FFF4CF')


def _cake(d):
    with d.pose(1009,801):
        d.oval(14,59,144,18,'#8C6751',.22)
        d.grad(-28,0,56,49,'#FFFEDE','#C3D8C8',17)
        _ball(d,0,48,78,13,'#FFFFEE','#B1CEC0')
        d.grad(-107,-158,214,170,'#F7FFEE','#A9E0DD',84,.34)
        d.grad(-107,-62,214,65,'#F7FFEE','#B4E8DA',3,.4)
        for y,hue in ((-36,'#ED995E'),(-60,'#FFF9D9'),(-81,'#ECAB65')):
            d.grad(-76,y,152,31,hue,'#B16F5D' if hue!='#FFF9D9' else '#F5C597',10)
            d.oval(0,y,76,14,hue)
        d.rect(-77,-86,154,19,'#FFF7DF',9)
        for i in range(7):
            d.disc(i*22-66,-71,11,'#FFF6E1')
        for x,y in ((-36,-96),(35,-99),(0,-101)):
            _ball(d,x,y,18,24,'#FFAA82','#D45C54')
            d.oval(x-5,y-10,4,6,'#FFFDD5',.8)
        d.grad(-130,-8,260,25,'#FFFCE2','#C6E2D7',12)
        d.oval(0,-8,128,10,'#FFF9E7')
        d.arc(0,-52,107,180,180,'#FFFEF4',4,.88)
        for x in (-107,107):
            d.line(x,-52,x,-12,'#FFFFF3',4,.87)
        d.arc(0,-52,91,210,33,'#FFFFFF',10,.86)
        _ball(d,0,-170,17,17,'#FFFFFF','#A3D3CD')


def _back(d):
    d.grad(-200,-120,1480,1120,'#D9F6EA','#75B8AA',vertical=True)
    d.glow(886,549,552,'#FFEEA9',.43)
    for x in range(342,1281,94):
        d.rect(x,260,3,740,'#418E88',0,.17)
        d.rect(x+3,260,6,740,'#F7FADE',0,.34)
    _garden(d)
    d.grad(-200,852,1480,148,'#FFF5CB','#D7A078',vertical=True)
    d.rect(-200,886,1480,9,'#FFEBC3')
    _plant(d)
    _cake(d)
    # Enamel pendant, with a warm reflected lip.
    d.line(969,22,969,377,'#9B8962',6)
    d.rect(946,343,46,68,'#C28553',19)
    _ball(d,969,455,107,85,'#FFF2AF','#DB9859')
    d.grad(851,440,238,82,'#FFEBA4','#E49B55',32)
    d.oval(970,516,118,20,'#FFFCD5')
    _ball(d,970,519,31,26,'#FFFFFF','#FFEC97')
    d.glow(970,521,143,'#FFF5A7',.46)
    d.grad(-200,-120,1480,381,'#CDF0E8','#E0F6E9',vertical=True)
    p=d.pen('#FFFFFF')
    p.setShader(skia.GradientShader.MakeLinear(
        [(0,260),(0,423)],[color('#E0F6E9'),color('#E0F6E9',0)]))
    d.c.drawRect(skia.Rect.MakeXYWH(-200,260,1480,170),p)


def _table(d):
    rng=random.Random(111)
    d.grad(-200,930,1480,1120,'#F1B978','#FFEACA',vertical=True)
    for y in (1001,1129,1288,1491):
        d.rect(-200,y,1480,3,'#B76A4A',0,.24)
        d.rect(-200,y+3,1480,3,'#FFFCDE',0,.63)
    for i in range(125):
        x,y=rng.randrange(-485,1250),rng.randrange(949,1500)
        w=rng.uniform(55,320)
        dr=rng.uniform(-10,10)
        d.curve([(x,y),(x+w*.34,y+dr),(x+w*.75,y-dr),(x+w,y)],
                '#BD7452' if i%2 else '#FFF5C6',rng.randrange(2,6),.13)
    d.poly([(-200,930),(118,930),(998,1612),(324,1612)],'#FFF8B7',a=.35)
    d.poly([(205,930),(295,930),(1342,1612),(1160,1612)],'#FFFFCD',a=.27)
    # Soft shadows from the leaves extending over the windowsill.
    shadow=d.pen('#B68458',.17)
    shadow.setMaskFilter(skia.MaskFilter.MakeBlur(skia.BlurStyle.kNormal_BlurStyle,9))
    for x,y,r in ((-44,1003,34),(34,1047,3),(-8,1109,-20),(93,981,18)):
        with d.pose(x,y,angle=r):
            d.c.drawOval(skia.Rect.MakeXYWH(-77,-29,154,58),shadow)
    d.glow(166,1064,454,'#FFFBCA',.51)
    d.rect(-200,930,1480,11,'#FFF1AF')
    p=d.pen('#FFFFFF')
    p.setShader(skia.GradientShader.MakeLinear(
        [(0,1160),(0,1572)],[color('#FFEDD5',0),color('#FFEDD5')]))
    d.c.drawRect(skia.Rect.MakeXYWH(-200,1160,1480,890),p)


@lru_cache(maxsize=2)
def _plane(front):
    y=930 if front else -120
    s=skia.Surface(740,560)
    c=s.getCanvas()
    c.scale(.5,.5)
    c.translate(200,-y)
    (_table if front else _back)(Brush(c))
    return s.makeImageSnapshot(),skia.Rect.MakeXYWH(-200,y,1480,1120)


_LINEAR=skia.SamplingOptions(skia.FilterMode.kLinear)


def room(d,t):
    d.c.drawImageRect(*_plane(False),_LINEAR,d.pen('#FFFFFF'))
    d.rect(-200,1000,1480,1050,'#FFEDD5')
    for i in range(9):
        u=(t*.11+i*.382)%1
        d.disc(16+i*31+13*math.sin(i+u*3),810-u*411,4+i%3,'#FFFECC',.83*math.sin(math.pi*u)**2)


def counter(d,t):
    d.c.drawImageRect(*_plane(True),_LINEAR,d.pen('#FFFFFF'))
