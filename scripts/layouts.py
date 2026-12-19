"""36 motion compositions. Presets describe geometry, not colour variations."""
import math
from ink import PAPER, SOFT, LILAC, INK, WARM, SEA, sat, ease, mix
from diagrams import arrow

CATALOG={}
def family(group, rows):
    for slug,title,labels,vals,unit in rows:
        CATALOG[slug]=dict(group=group,title=title,view="layout",layout=slug,headline=title,
                           labels=labels.split(),numbers=vals,unit=unit)
family("比较",[
    ("race","两店销量","东店 西店",[84,63],"份"),
    ("slope","月度升降","上月 本月",[45,72],"单"),
    ("bridge","目标差距","现有 目标",[65,100],"人"),
    ("columns","时段比较","早市 午市 晚市",[40,85,65],"桌"),
    ("mirror","收支对照","收入 支出",[820,550],"元"),
    ("orbit","双环进度","计划 实际",[80,60],"%")])
family("构成",[
    ("donut","销售构成","堂食 外带 外卖",[50,20,30],"单"),
    ("blocks","货架占比","主食 小吃 饮品",[34,14,12],"份"),
    ("split","一笔钱的去向","食材 人工 结余",[45,30,25],"元"),
    ("stack","分层库存","在库 在途 预留",[72,38,21],"件"),
    ("bubbles","客群规模","新客 熟客 沉睡",[80,45,20],"人"),
    ("waffle","回头客占比","复购 未复购",[32,68],"人")])
family("变化",[
    ("curve","订单走势","周一 周二 周三 周四 周五",[40,70,56,92,80],"单"),
    ("area","客流波动","上午 中午 下午 晚上",[34,76,45,90],"人"),
    ("steps","分阶段提效","第一周 第二周 第三周",[16,23,34],"件"),
    ("calendar","七天节奏","一 二 三 四 五 六 日",[35,42,60,30,75,82,64],"单"),
    ("pulse","高峰时段","早 午 晚",[42,98,67],"人"),
    ("balance","增减抵消","期初 新增 流失",[80,35,25],"人")])
family("过程",[
    ("stations","服务路径","取号 下单 取餐",[2,3,5],"分"),
    ("sieve","逐级转化","曝光 进店 下单",[100,68,30],"人"),
    ("branch","渠道分流","门店 自提 配送",[50,30,40],"单"),
    ("queue","排队积压","每分钟到店 每分钟接待 经过",[5,4,10],"人"),
    ("delay","延迟生效","培训 练习 独立",[2,3,5],"天"),
    ("cycle","反馈循环","复购 口碑 转介",[20,14,8],"人")])
family("决策",[
    ("meter","完成目标","已完成 目标",[72,100],"单"),
    ("threshold","追平时刻","当前 追平 预计",[150,200,220],"杯"),
    ("cross","两条路径","方案甲 方案乙",[40,75,86,42],"元"),
    ("scale","两端权衡","新增贡献 额外成本",[90,65],"元"),
    ("matrix","门店优先级","东店 南店 西店",[25,72,87,64,58,23],"%"),
    ("cohort","同期对照","首批 次批 三批",[70,60,40],"%")])
family("叙事",[
    ("number","本月新增","新会员",[260],"人"),
    ("receipt","今日小票","主餐 饮品 甜点",[28,8,12],"元"),
    ("timer","出餐倒计时","还需等待",[30],"秒"),
    ("question","猜猜看","原价 折后",[20,16],"元"),
    ("formula","每杯贡献","售价 成本",[16,12],"元"),
    ("route","四周上新计划","发布 试吃 提醒 复盘",[1,2,3,4],"周")])

def validate(v):
    if v["view"]!="layout":return
    k=v.get("layout")
    if not isinstance(k,str) or k not in CATALOG:raise ValueError("未知模板 "+str(k))
    base=CATALOG[k]
    for field in ("labels","numbers"):
        r=v.get(field,base[field])
        if not isinstance(r,list) or len(r)!=len(base[field]):raise ValueError(f"{k} 的 {field} 需要 {len(base[field])} 项")
    nums=v.get("numbers",base["numbers"])
    if any(type(a) not in (int,float) or not math.isfinite(a) or not 0<=a<=10**10 for a in nums):
        raise ValueError("模板需要非负有限数字")
    for s in v.get("labels",base["labels"])+[v.get("headline",base["headline"]),v.get("x","x"),v.get("y","y"),v.get("result","贡献")]:
        if not isinstance(s,str) or not s.strip() or any(c in s for c in "\r\n\0"):
            raise ValueError("模板文字请用单行非空字符串")
    unit=v.get("unit",base["unit"])
    if not isinstance(unit,str) or any(c in unit for c in "\r\n\0"):raise ValueError("单位须为单行字符串")
    if k in ("cohort","matrix","orbit") and max(nums)>100:raise ValueError("比例超出 100%")
    if k in ("waffle","donut","blocks","split","stack","branch","delay") and not sum(nums):raise ValueError("合计需要大于零")
    if k=="sieve" and nums!=sorted(nums,reverse=True):raise ValueError("漏斗人数应递减")
    if k=="meter" and not nums[1]:raise ValueError("目标需要大于零")
    if k=="balance" and nums[0]+nums[1]<nums[2]:raise ValueError("流失超过总人数")

def draw(d,st,v,vertical=False):
    k=v["layout"]
    cfg={**CATALOG[k],**v}
    lab,a,unit=cfg["labels"],cfg["numbers"],cfg["unit"]
    n=len(a)
    mx=max(a) or 1
    total=sum(a) or 1
    c=[LILAC,SEA,"#FFCE69" if d.palette.accent not in ("#F7B541","#E99C48") else "#9FCFFF",WARM,"#82CBFF","#FFA5BD","#ACDD7B"]
    p=ease(st.u/.76)
    def at(i):
        return st.hit(i,.52) if i<len(st.lines) and len(st.lines)==n else ease((st.u-.07*i)/.37)
    def T(x,y,text,s=40,h=PAPER,w=300,op=1):
        d.txt(x,y,text,s,h,"center",op,limit=w)
    def amt(x):
        if abs(x)<.005:x=0
        return f"{x:,.2f}".rstrip("0").rstrip(".")+unit
    def count(x):
        return amt(round(x,0 if all(float(z).is_integer() for z in a) else 2))
    def node(x,y,i,r=46):
        d.glow(x,y,r*2,c[i],.25)
        d.disc(x,y,r,INK)
        d.arc(x,y,r,-90,360*at(i),c[i],6)
    def mark(x,y,txt,col,w=270):
        T(x,y,txt,56,col,w)
    h=400 if vertical else 220
    b=415 if vertical else 620
    def render():
        if vertical:
            T(540,291,cfg["headline"],80,PAPER,896)
            with d.pose(540,915):
                _geometry()
        else:
            T(960,174,cfg["headline"],62,PAPER,1420)
            with d.pose(960,550,1.07):
                _geometry()

    def _geometry():
        if k in ("race","mirror"):
            if k=="race":
                for i in range(2):
                    y=(2*i-1)*(174 if vertical else 115)
                    if vertical:
                        d.txt(-b,y-80,lab[i],58,limit=335)
                        d.txt(b,y-80,amt(a[i]),74,c[i],"right",limit=420)
                    else:
                        T(-530,y,lab[i],46,w=225)
                        mark(519,y,amt(a[i]),c[i])
                    start,w=(-b,2*b) if vertical else (-380,740)
                    d.rect(start,y-24,w,48,d.palette.track,24)
                    x=w*a[i]/mx*at(i)
                    d.grad(start,y-24,x,48,d.key,c[i],24)
                    d.signal(start+x,y,15,c[i])
            else:
                d.line(0,-h*.83,0,h*.83,SOFT,3)
                for i in range(2):
                    x=b*.94*a[i]/mx*at(i)
                    j=2*i-1
                    d.rect(-x if i==0 else 0,-h*.23,x,h*.46,c[i],10)
                    T(j*b/2,-h*.64,lab[i],52);mark(j*b/2,h*.64,amt(a[i]),c[i],345)
        elif k in ("slope","curve","area","steps","cross"):
            for y in [-h*.65,0,h*.65]:d.line(-b*.95,y,b*.95,y,SOFT,2,.2)
            extent=(240 if vertical else 375) if k=="cross" else (349 if vertical else 495)
            for row in range(2 if k=="cross" else 1):
                series=a[2*row:2*row+2] if k=="cross" else a
                pts=[(-extent+i*2*extent/(len(series)-1),h*(.63-1.30*v/mx*p)) for i,v in enumerate(series)]
                if k=="area":d.poly([(-extent,.63*h),*pts,(extent,.63*h)],c[1],a=.17)
                col=c[row] if k=="cross" else c[1]
                for i,(x,y) in enumerate(pts):
                    if i:
                        u,z=pts[i-1]
                        if k=="steps":d.line(u,z,x,z,col,8);u=x
                        d.line(u,z,x,y,col,8)
                for i,(x,y) in enumerate(pts):
                    d.signal(x,y,12,col)
                    if k=="cross":
                        sign=-1 if (a[row*2+i],row)>(a[2-row*2+i],1-row) else 1
                        tx=x+(1 if i else -1)*(109 if vertical else 146)
                        T(tx,y+sign*53,lab[row],37,col,187)
                        T(tx,y+sign*109,amt(series[i]),43,col,197)
                    else:
                        w=min(271,2*extent/(len(series)-1)-15)
                        if k in ("curve","area"):
                            d.rect(x-w*.45,y-82,w*.9,50,INK,12,.92)
                        T(x,y-58,amt(series[i]),44,col,w*.9);T(x,h,lab[i],40,w=w)
        elif k in ("bridge","threshold"):
            w=324 if vertical else 525
            pos=[-w+2*w*z/mx for z in a]
            d.line(-w,0,w,0,SOFT,7,.4)
            d.line(-w,0,mix(-w,pos[0],ease(st.u/.26)),0,LILAC,21)
            goal=pos[1]
            d.line(goal,-109,goal,74,SEA,4)
            d.poly([(goal,-97),(goal+58,-78),(goal,-55)],SEA)
            T(goal,-h*.69,lab[1]+" "+amt(a[1]),42,SEA,250 if vertical else 302)
            slide=ease((st.u-.26)/.5)
            x=mix(pos[0],pos[-1],slide)
            d.line(pos[0],0,x,0,c[2],9)
            d.signal(x,0,17,"#FFCE69")
            T(0,h*.47,count(mix(a[0],a[-1],slide)),74,c[2],488)
            T(-b*.63,h,lab[0]+" "+amt(a[0]),40,LILAC,358)
            T(b*.63,h,lab[2]+" "+amt(a[2]) if n==3 else "相差 "+amt(abs(a[1]-a[0])),40,SEA,358)
        elif k in ("columns","calendar","pulse"):
            for i,x in enumerate(a):
                w=2*b/n;cx=-b+w*(i+.5);z=x/mx*at(i)
                if k=="calendar":
                    if vertical:
                        y=128*(i-3)
                        T(-387,y,lab[i],43,w=109)
                        d.rect(-282,y-23,465,46,d.palette.track,17)
                        d.rect(-282,y-23,465*z,46,c[i],17)
                        T(322,y,amt(x),46,c[i],211)
                    else:
                        d.rect(cx-69,-144,138,275,d.palette.track,18)
                        d.rect(cx-69,131-275*z,138,275*z,c[i],18)
                        T(cx,208,amt(x),42,c[i],158)
                        T(cx,-205,lab[i],43,w=138)
                elif k=="pulse":
                    for j in range(10):
                        height=4+h*.72*z*(.1+.9*math.sin((j+1)*math.pi/11)**2)
                        xx=cx+(j-4.5)*w*.074
                        d.line(xx,-height,xx,height,c[i],w*.046)
                    T(cx,-h,amt(x),48,c[i],w-20);T(cx,h,lab[i],44,w=w-20)
                else:
                    top=h*(.6-1.4*z)
                    d.grad(cx-w*.24,top,w*.48,h*1.4*z,c[i],d.palette.shade,16,vertical=True)
                    T(cx,top-56,amt(x),52,c[i],w-16);T(cx,h,lab[i],44,w=w-16)
        elif k in ("donut","blocks","stack","waffle","bubbles","orbit","split"):
            for i,z in enumerate(a):
                if vertical:
                    x=(i-(n-1)/2)*301
                    d.disc(x,203,13,c[i]);T(x,280,lab[i],49,w=260)
                    T(x,379,amt(z),63,c[i],257)
                else:
                    y=(i-(n-1)/2)*133
                    d.disc(110,y,11,c[i]);T(257,y,lab[i],41,w=230)
                    T(536,y,amt(z),48,c[i],257)
            with d.pose(*( (0,-152,1.28) if vertical else (-284,0,1) )):
                if k in ("donut","orbit"):
                    angle=-90
                    for i,z in enumerate(a):
                        r=189 if k=="donut" else 192-i*70
                        span=360*z/(total if k=="donut" else 100)
                        if k=="orbit":d.arc(0,0,r,0,360,SOFT,34,.15)
                        if span:d.arc(0,0,r,angle,span*p,c[i],42 if k=="donut" else 34)
                        if k=="donut":angle+=span*p
                    if k=="donut":mark(0,0,amt(total),PAPER)
                elif k=="bubbles":
                    for i,(x,y) in enumerate([(-136,-102),(136,-102),(0,125)]):
                        r=126*math.sqrt(a[i]/mx)*at(i)
                        d.disc(x,y,r,c[i],.9)
                        if r>26:T(x,y,lab[i],39,INK,r*1.7)
                elif k=="waffle":
                    for i in range(100):
                        d.disc(-194+43*(i%10),-194+43*(i//10),15,c[0 if i<round(a[0]/total*100) else 1],ease(st.u*4-i*.021))
                else:
                    z=0
                    for i,val in enumerate(a):
                        share=val/total*p
                        if k=="stack":d.rect(-183,226-(z+share)*452,366,452*share-3,c[i],9)
                        elif k=="blocks":d.rect(-267+z*535,-194,535*share-3,388,c[i],11)
                        else:
                            y=149*(i-1)
                            d.rect(-278,y-39,393,78,d.palette.track,11)
                            d.rect(-278,y-39,share*393,78,c[i],11)
                            T(221,y,f"{val/total:.0%}",44,c[i],156)
                        z+=share
        elif k=="balance":
            z=[a[0],a[0]+a[1],a[0]+a[1]-a[2]]
            for i,(v0,v1) in enumerate([(0,z[0]),(z[0],z[1]),(z[1],z[2]),(0,z[2])]):
                step=b*.53
                x=(i-1.5)*step;scale=h*1.42/(z[1] or 1);col=[LILAC,SEA,WARM,PAPER][i]
                y0=h*.66-scale*v0;y1=h*.66-scale*v1
                q=at(i) if i<3 else ease((st.u-.48)/.3)
                d.rect(x-step*.26,min(y0,mix(y0,y1,q)),step*.52,abs(y0-y1)*q,col,9)
                if i<3:d.line(x+step*.26,y1,x+step*.74,y1,SOFT,2)
                T(x,min(y0,y1)-51,amt(v1-v0),44,col,step-14)
                T(x,h,lab[i] if i<n else "期末",42,w=step-14)
        elif k in ("stations","route","delay"):
            width=2*b*.93
            cursor=-width/2
            y0=0
            for i,val in enumerate(a):
                w=width/n
                x=(i-(n-1)/2)*w
                y=(102 if i%2 else -102) if k=="route" else 0
                if vertical:
                    x=(-89 if i%2 else 89) if k=="route" else 0
                    y=(i-(n-1)/2)*873/n
                    if k=="delay":
                        begin=sum(a[:i])/total
                        d.rect(-28,-395+790*begin,56,790*val/total-4,c[i],11)
                        y1=-395+790*(begin+val/total/2)
                        for sign in (-1,1):
                            d.line(37*sign,y1,143*sign,y,c[i],3,.65)
                    else:
                        if i:arrow(d,(-x,y0+72),(x,y-72),c[i],6,at(i),st.u*2)
                        node(x,y,i,61);T(x,y,str(i+1),49,c[i])
                    T(-295,y,lab[i],49,w=247);T(295,y,amt(val),52,c[i],247)
                    y0=y
                elif k=="delay":
                    length=width*val/total
                    d.rect(cursor,-27,length-5,54,c[i],12)
                    for sign in (-1,1):
                        d.line(cursor+length/2,sign*35,x,sign*79,c[i],3,.65)
                    cursor+=length
                else:
                    if i:arrow(d,(cursor-w/2+68,-y),(x-68,y),c[i],5,at(i),st.u*2)
                    node(x,y,i,62);T(x,y,str(i+1),49,c[i])
                    cursor+=w
                if not vertical:
                    T(x,y-112,lab[i],42,w=w-20);T(x,y+112,amt(val),41,c[i],w-20)
            if k=="delay":
                if vertical:d.signal(0,-395+790*p,15,PAPER)
                else:d.signal(-width/2+width*p,0,14,PAPER)
        elif k in ("sieve","branch","cycle"):
            for i,z in enumerate(a):
                if k=="sieve":
                    y=(i-1)*h*.8;w=b*.54*z/mx*at(i)
                    T(-b*.83,y,lab[i],42,w=b*.41);mark(b*.83,y,amt(z),c[i],b*.43)
                    d.poly([(-w,y-h*.23),(w,y-h*.23),(.88*w,y+h*.23),(-.88*w,y+h*.23)],c[i])
                elif k=="branch":
                    if vertical:
                        x=(i-1)*303
                        if z:d.curve([(0,-245),(0,-93),(x,-118),(x,98)],c[i],z/total*143*max(.01,at(i)),.92)
                        d.signal(x,98,12,c[i]);T(x,213,lab[i],48,w=262);T(x,313,amt(z),55,c[i],262)
                        if not i:T(0,-371,amt(total),72,PAPER,651)
                    else:
                        y=(i-1)*176
                        if z:d.curve([(-336,0),(-121,0),(-193,y),(175,y)],c[i],z/total*125*max(.01,at(i)),.9)
                        d.signal(175,y,12,c[i]);T(334,y,lab[i],39,w=186);T(552,y,amt(z),44,c[i],208)
                        if not i:mark(-526,0,amt(total),PAPER,227)
                else:
                    r=264 if vertical else 189
                    angle=i*120-90
                    q=math.radians(angle)
                    x=r*math.cos(q);y=r*math.sin(q)
                    d.arc(0,0,r,angle+33,54*p,c[i],9)
                    end=math.radians(angle+33+54*p)
                    with d.pose(r*math.cos(end),r*math.sin(end),1,math.degrees(end),p):
                        d.poly([(-15,-4),(15,-4),(0,22)],c[i])
                    T(x,y-33,lab[i],43,c[i],243)
                    T(x,y+35,amt(z),47,PAPER,243)
        elif k=="queue":
            inc,out,m=a
            elapsed=round(m*p) if float(m).is_integer() else round(m*p,2)
            left=max(0,inc-out)*elapsed
            for x,text,vv,col in [(-b*.66,lab[0],inc,LILAC),(b*.66,lab[1],out,SEA)]:
                T(x,-h*.87,text,42,col,b*.74);mark(x,-h*.47,amt(vv),col)
            floor=h*.62
            d.line(-b*.89,floor,b*.89,floor,SOFT,3)
            for i in range(min(16 if vertical else 22,round(left))):
                x=b*.83-i*46
                d.disc(x,floor-74,13,"#FFCE69")
                d.rect(x-14,floor-54,28,44,"#FFCE69",11)
            T(0,-48 if vertical else -92,amt(left),94 if vertical else 78,c[2],545 if vertical else 304)
            T(0,h,lab[2]+f" {elapsed:g} 分钟",41,w=699)
        elif k=="meter":
            r=367 if vertical else 272
            d.arc(0,52,r,180,180,d.palette.track,29)
            d.arc(0,52,r,180,180*p*min(1,a[0]/a[1]),SEA,29)
            done=round(a[0]*p,0 if float(a[0]).is_integer() else 2)
            T(0,-39,f"{done/a[1]*100:.1f}%",102 if vertical else 84,w=r*1.46)
            for i in range(2):
                x=(i*2-1)*(208 if vertical else 316)
                T(x,h*.62,lab[i],41,SOFT,296)
                T(x,h,amt(a[1] if i else done),53,c[i],317)
        elif k=="scale":
            rise=(a[1]-a[0])/mx*h*.49*p
            d.poly([(-77,h*.93),(0,0),(77,h*.93)],d.key)
            d.line(-b*.67,-rise,b*.67,rise,PAPER,11)
            for i,sign in enumerate([-1,1]):
                x=sign*b*.67;y=rise*sign
                d.rect(x-157,y-5,314,19,c[i],9)
                T(x,y-127,lab[i]);mark(x,y-58,amt(a[i]),c[i])
            d.signal(0,0,19)
        elif k=="matrix":
            wide,tall=(339,312) if vertical else (492,188)
            for x in (-wide,0,wide):d.line(x,-tall,x,tall,SOFT,3,.35)
            for y in (-tall,0,tall):d.line(-wide,y,wide,y,SOFT,3,.35)
            labels=[]
            points=[(wide*(a[2*i]/50-1),tall*(1-a[2*i+1]/50)) for i in range(3)]
            for i,s in enumerate(lab):
                x,y=points[i]
                tx=min(wide-60,max(-wide+60,x))
                slots=[y+sign*dist for dist in (62,121,180,239,298,357) for sign in (-1,1)]
                ty=next((yy for yy in slots if abs(yy)<=tall+9
                         and all(abs(tx-xx)>196 or abs(yy-zz)>54 for xx,zz in labels)
                         and all(abs(tx-xx)>127 or abs(yy-zz)>49 for xx,zz in points)),0)
                labels.append((tx,ty))
                if abs(y-ty)>79:d.line(x,y,tx,ty+(26 if y>ty else -26),c[i],2,.65)
                d.signal(x,y,19*at(i),c[i]);T(tx,ty,s,38,c[i],181)
            T(0,h+25,v.get("x","增长率"),36)
            if vertical:
                with d.pose(-425,0,1,-90):T(0,0,v.get("y","复购率"),36,w=242)
            else:T(-617,0,v.get("y","复购率"),33,w=157)
        elif k=="cohort":
            for i,z in enumerate(a):
                y=(i-1)*h*.75
                if vertical:
                    d.txt(-404,y-86,lab[i],52,limit=361)
                    d.txt(404,y-86,amt(z),64,c[i],"right",limit=362)
                else:T(-553,y,lab[i],40,w=185)
                for j in range(10):
                    x=(-404 if vertical else -424)+82*j
                    d.rect(x,y-38,71,76,d.palette.track,9)
                    d.rect(x,y-38,71*sat(z*at(i)/10-j),76,c[i],9)
                if not vertical:mark(530,y,amt(z),c[i],232)
        elif k in ("number","question","timer"):
            if k=="number":
                T(0,-64,count(a[0]*p),212,SEA,884 if vertical else 1034)
                T(0,h*.73,lab[0],58,LILAC,822)
            elif k=="timer":
                r=326 if vertical else 230
                remaining=sat(1-st.u/.9)
                d.arc(0,0,r,-90,360,d.palette.track,17)
                d.arc(0,0,r,-90,360*remaining,WARM,17)
                T(0,-r*.31,lab[0],44,SOFT,r*1.59)
                T(0,r*.21,amt(math.ceil(a[0]*remaining) if float(a[0]).is_integer() else a[0]*remaining),r*.44,w=r*1.59)
            else:
                for i in range(2):
                    x=0 if vertical else (2*i-1)*388
                    y=(2*i-1)*236 if vertical else 0
                    val="？" if i and st.u<=.61 else amt(a[i])
                    T(x,y,val,123,c[i],695 if vertical else 425)
                    T(x,y+146,lab[i],49)
                if vertical:arrow(d,(0,0),(0,104),PAPER,8,p)
                else:arrow(d,(-120,0),(125,0),PAPER,8,p)
        elif k=="receipt":
            with d.pose(0,0,1.21 if vertical else 1):
                d.rect(-354,-253,708,500,PAPER,14)
                for i in range(3):
                    d.txt(-298,-174+i*88,lab[i],45,INK,limit=245)
                    d.txt(298,-174+i*88,amt(a[i]),45,INK,"right",at(i),limit=286)
                d.line(-320,75,320,75,INK,2)
                d.txt(-298,160,"合计",49,INK)
                d.txt(298,160,amt(sum(a)),67,"#542AC8","right",ease((st.u-.51)/.21),limit=377)
        elif k=="formula":
            for i,(x,val,name) in enumerate(zip([-452,0,452],[*a,a[0]-a[1]],[*lab,v.get("result","贡献")])):
                q=at(i) if i<2 else ease((st.u-.52)/.2)
                if vertical:
                    y=(i-1)*296
                    T(-205,y,name,57,w=336);T(186,y,amt(val),94,c[i],435,q)
                    if i:T(0,y-148,"−" if i==1 else "=",69)
                else:
                    T(x,-35,amt(val),94,c[i],320,q);T(x,112,name,47,w=321)
            if not vertical:T(-226,-36,"−",79);T(226,-36,"=",79)
    render()

def overlay(d,st,cfg):
    """Per-scene text and shapes with local seconds, easing and optional keyframes."""
    for item in cfg.get("layers",[]):
        start,end=item.get("start",0),item.get("end",st.len)
        if st.t<start or st.t>end:continue
        def val(key,default):
            anchors=[(start,item.get(key,default))]
            anchors.extend((q["time"],q[key]) for q in item.get("keys",[]) if key in q)
            for (a,x),(b,y) in zip(anchors,anchors[1:]):
                if st.t<=b:return mix(x,y,ease((st.t-a)/max(.001,b-a)))
            return anchors[-1][1]
        fade=max(.001,item.get("fade",.14))
        alpha=min(ease((st.t-start)/fade),ease((end-st.t)/fade))*item.get("opacity",1)
        w,h=(1080,1920) if cfg.get("_vertical") else (1920,1080)
        with d.pose(w*val("x",.5),h*val("y",.5),val("scale",1),val("angle",0),alpha):
            col=item.get("color",PAPER)
            size=item.get("size",64)
            if item.get("type")=="circle":d.disc(0,0,size,col,1,6)
            elif item.get("type")=="arrow":arrow(d,(-size,0),(size,0),col,7)
            elif item.get("type")=="box":d.rect(-size*1.4,-size,size*2.8,size*2,col,18,1,6)
            else:d.txt(0,0,item.get("text",""),size,col,"center",limit=w*.85)
VIEWS={"layout":draw}
PORTRAIT_VIEWS={"layout":lambda d,st,v:draw(d,st,v,True)}
