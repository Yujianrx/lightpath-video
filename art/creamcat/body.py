"""Cream cat body. All controls are local to the character root."""
import bpy
from math import sin, cos, sqrt, pi
from mathutils import Vector

_arms={}
_profile=[(.37,.37),(.41,.83),(.50,1.03),(.68,1.19),(.93,1.30),
          (1.17,1.32),(1.44,1.29),(1.78,1.23),(2.08,1.12),(2.42,.95),
          (2.64,.80),(2.83,.48),(2.86,.18)]


def _radius(z):
    for (a,r),(b,s) in zip(_profile,_profile[1:]):
        if a<=z<=b:
            return r+(s-r)*(z-a)/(b-a)
    return .18


def _fabric(name,rows,material,parent,thickness=.058):
    n=len(rows[0])
    faces=[(a,a+1,a+n+1,a+n) for j in range(len(rows)-1)
           for a in range(j*n,j*n+n-1)]
    data=bpy.data.meshes.new(name)
    data.from_pydata([v for row in rows for v in row],[],faces)
    data.update()
    for p in data.polygons:
        p.use_smooth=True
    o=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(o)
    o.parent=parent
    data.materials.append(material)
    mod=o.modifiers.new('Woven edge','SOLIDIFY')
    mod.thickness=thickness
    mod.offset=0
    mod=o.modifiers.new('Rolled hem','BEVEL')
    mod.width=thickness*.46
    mod.segments=4
    return o


def _front(x,z):
    return -.87*sqrt((_radius(max(1.19,z))+.08)**2-x*x)-.025


def _bib(root,cloth,leather,api,gold):
    for pocket in (False,True):
        rows=[]
        for i in range(41):
            u=i/40
            z=.92+.74*u if pocket else .58+1.48*u
            width=.73-.03*u if pocket else 1.19-.39*u*u
            r=.134
            edge=max(0,r-min(u,1-u)*(.74 if pocket else 1.48))
            width-=r-sqrt(r*r-edge*edge)
            row=[]
            for j in range(41):
                x=(j/20-1)*width
                zz=z+.052*x*x*(1-u)
                row.append((x,_front(x,zz)-(.078 if pocket else 0),zz))
            rows.append(row)
        _fabric('Patch pocket' if pocket else 'Apron',rows,cloth,root,.08)
    api.rings('Apron sash',(0,0,0),
              [(1.245,.01),(1.256,.045),(1.28,.07),(1.475,.07),(1.51,.05),(1.52,.015)],
              lambda v,a:((_radius(v[0])+v[1])*cos(a),(.87*_radius(v[0])+v[1])*sin(a),v[0]),cloth,root)
    for s in (-1,1):
        for back in (True,False):
            rows=[]
            for i in range(26):
                u=i/25
                z=(1.37+1.32*u) if back else (1.89+.8*u)
                row=[]
                for j in range(7):
                    x=s*((-.82+1.37*u) if back else .634-.084*u)+(j-3)*.044
                    r=_radius(z)+.025
                    y=.87*sqrt(max(.005,r*r-x*x))
                    row.append((x,(y+.027+(s*.031)) if back else -y-.025,z))
                rows.append(row[::-1] if back else row)
            _fabric('Crossback strap' if back else 'Buckle tab',rows,leather,root)
        x=s*.63
        y=_front(x,1.915)-.05
        for j,rad in enumerate((.139,.107)):
            api.ball('Gilt button',(x,y-.043*j,1.915),(rad,.055,rad),gold,root).rotation_euler.z=.46*s


def _emblem(api,parent,xyz,k,mat):
    center=api.null('Paw embroidery',xyz,parent)
    center.scale=(k,)*3
    for i in (-1,1):
        api.ball('Bean',(i*.07,0,-.06),(.14,.057,.113),mat,center).rotation_euler.y=i*.43
        for x,y,z,r in ((.091,.004,.217,.073),(.231,.021,.114,.069)):
            api.ball('Toe',(i*x,y,z),(r,.053,.093),mat,center).rotation_euler.y=i*x*2.4
    api.ball('Pad',(0,-.005,-.021),(.144,.059,.131),mat,center)


def _curl(api,root,cream,ginger):
    # A continuous tube with a hemispherical tip and two cinnamon rings.
    def path(v,a):
        b,r,h=v
        x=1.35+1.02*sin(b)
        z=1.02*(1-cos(b))
        return (x+h*cos(b)-r*sin(a)*sin(b),r*cos(a),z+h*sin(b)+r*sin(a)*cos(b))
    levels=[(-.025,.268,-1.61),(-.025,.304,-.83),(-.025,.32,-.29)]
    levels.extend((j*.04,.34+.0011*j,0) for j in range(61))
    levels.extend((2.4,.406*cos(j*.155),.406*sin(j*.155)) for j in range(1,11))
    o=api.rings('Cinnamon curl',(.65,.815,1.04),levels,path,cream,root,48)
    o.data.materials.append(ginger)
    for p in o.data.polygons[:-2]:
        b=levels[p.index//48][0]
        p.material_index=int(.58<=b<.96 or 1.34<=b<1.77)
    return o


def build(root,api):
    global _tail
    _arms.clear()
    cream=api.mat('Vanilla','#FFE7C6',.77)
    cloth=api.mat('Pine linen','#24716A',.85)
    gold=api.mat('Butter brass','#FFC760',.29,.37)
    pink=api.mat('Rose pads','#FC9989',.51)
    leather=api.mat('Biscuit','#D68D43',.65)
    ginger=api.mat('Ginger fur','#E99947',.74)
    belly=api.rings('Pear',(0,0,0),_profile,
                    lambda v,a:(v[1]*cos(a),.87*v[1]*sin(a),v[0]),cream,root)
    sub=belly.modifiers.new('Soft fur','SUBSURF')
    sub.levels=sub.render_levels=2
    _bib(root,cloth,leather,api,gold)
    _emblem(api,root,(0,-1.354,1.25),.94,api.mat('Honey thread','#FFC566',.65))
    for s in (-1,1):
        api.ball('Hock',(s*.609,-.022,.402),(.456,.594,.40),cream,root)
        for j in (-1,0,1):
            api.ball('Kitten toe',(s*.609+j*.231,-.35+.07*abs(j),.222),
                     (.241,.47,.222),cream,root)
        arm=api.ball('Forearm',(0,0,0),(.349,.35,1),cream,root)
        paw=api.null('Waving paw',(0,0,0),root)
        api.ball('Mittens',(0,0,0),(.401,.346,.422),cream,paw)
        _emblem(api,paw,(0,-.325,-.074),1.04,pink)
        _arms[s]=(arm,paw)
    _tail=_curl(api,root,cream,ginger)
    pose(0,0,1,0)
    return pose


def pose(t,wave,side,wag):
    _tail.rotation_euler=(.115*wag,-.084*wag,.088*wag)
    for s,(arm,paw) in _arms.items():
        u=wave if s==side else 0.
        a=-1.01+u*(1.68+.108*sin(t*9))
        radius=.824+.972*u
        origin=Vector((s*.99,-.218,2.257))
        end=Vector((s*(.99+radius*cos(a)),-.694-.90*u,2.257+radius*sin(a)))
        axis=end-origin
        arm.location=(origin+end)*.5
        arm.rotation_euler=axis.to_track_quat('Z','Y').to_euler()
        arm.scale.z=axis.length*.5+.305
        paw.location=end
        paw.rotation_euler=(pi*(1-u),s*u*(.26+.264*sin(t*9)),.09*s*u)
        paw.scale=(1+.236*u,)*3
