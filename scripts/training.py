"""A reusable minimum-spend demonstration with a physical receipt and voucher."""
import math
import ink
import identity

PAPER = "#FFF6D9"
DARK = "#6D1A2D"
RED = "#C42136"
GOLD = "#FFC955"
GREEN = "#076854"


def validate(spec):
    for v in spec["scenes"]:
        if v["view"] != "training":
            continue
        values = v.get("values")
        if not isinstance(values,dict) or len(v["lines"]) < 2:
            raise ValueError("training 至少要两句旁白，并提供 values")
        m, d, a = values.get("minimum"), values.get("discount"), v.get("amount")
        if not all(type(k) in (int,float) and math.isfinite(k) for k in (m,d,a)) or not 0 < d < m or a < 0:
            raise ValueError("请核对 training 镜头的 minimum、discount 和 amount")


def _ticket(d,x,y,scale,angle,label):
    with d.pose(x,y,scale,angle):
        d.rect(-254,-76,508,174,"#330B25",28,.34)
        d.grad(-254,-87,508,174,"#FFF3A9",GOLD,28,vertical=True)
        d.rect(-244,-77,488,154,RED,20,w=3)
        for k in [-1,1]:
            d.disc(k*255,0,17,DARK)
        for i in range(-3,4):
            d.line(-131,i*18-4,-131,i*18+4,RED,3)
        d.txt(-188,0,"券",63,RED,"center")
        d.txt(53,-1,label,72,DARK,"center",limit=337)


def emblem(d, kind, x, y, size, t=0):
    with d.pose(x, y, size/650):
        with d.pose(25,-45,5.35,8):
            identity.spark(d,.45,False,.77)
        _ticket(d,-18,175,.98,-9,"满减")


def _money(a):
    return f"{a:.2f}".rstrip("0").rstrip(".")


def _view(d,st,v,vertical=False):
    m, off, price = v["values"]["minimum"], v["values"]["discount"], v["amount"]
    valid = price >= m
    enter = st.hit(0,.47)
    approach = -(196 if vertical else 325)*(1-enter)
    approve = st.hit(1,.41)
    x, y, size = (546,943,1.04) if vertical else (653,478,1)
    with d.pose(x,y,size):
        d.glow(0,0,570,"#FF7124",.42)
        d.rect(-354,-308,708,643,"#38091D",26,.43)
        d.rect(-354,-324,708,638,PAPER,23)
        for i in range(23):
            a = i*29-319
            d.poly([(a-16,310),(a+16,310),(a,329)],PAPER)
        d.txt(0,-238,"可用券商品合计",47,DARK,"center")
        for i in range(-13,14):
            d.line(i*22-5,-187,i*22+5,-187,"#DDA284",3)
        d.txt(0,-96,"¥ "+_money(price),121,DARK,"center",limit=565)
        if valid:
            p = approve
            with d.pose(0,162+40*(1-p),opacity=p):
                d.line(-287,-60,285,-60,"#DDA284",3)
                d.txt(-280,42,"实付",59,GREEN)
                d.txt(273,34,"¥ "+_money(price-off),116,GREEN,"right",limit=397)
            ticket_x, ticket_y = approach-164*p, 181-114*enter-28*p
            angle = -10*(1-enter)
            k = .99-.45*p
        else:
            recoil = math.sin(approve*math.pi)
            ticket_x, ticket_y = approach-192*approve, 181-100*enter+92*approve-33*recoil
            angle = -10*(1-enter)-9*approve-8*recoil
            k = .99
        _ticket(d,ticket_x,ticket_y,k,angle,"满"+_money(m)+"减"+_money(off))
        if approve > 0:
            with d.pose(198,27 if valid else 135,approve,-8 if valid else 9):
                col = GREEN if valid else RED
                d.disc(0,0,54,col)
                if valid:
                    d.line(-26,1,-7,19,PAPER,12)
                    d.line(-7,19,27,-20,PAPER,12)
                else:
                    d.line(-20,-20,20,20,PAPER,12)
                    d.line(-20,20,20,-20,PAPER,12)


VIEWS = {"training": _view}
PORTRAIT_VIEWS = {"training": lambda d,st,v: _view(d,st,v,True)}
