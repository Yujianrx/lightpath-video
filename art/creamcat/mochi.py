"""奶糖. Face, beret and expression rig."""
from forms import *
def shell(z):
    v=max(-1,min(1,z/1.65))
    r=max(.0002,1-v*v)**(.417 if v<0 else .51)
    return r*2.34*(1-.18*v),r*1.87*(1-.09*v)
def skin(x,z):
    a,b=shell(z)
    return -b*math.sqrt(max(.0001,1-(x/a)**2))

def build(root):
    global head,ears,eyes,mouth,blinkers,shock,joy
    head=null("Head • nod",(0,0,4.08),root)
    fur=mat("Vanilla","#FFE7C6",.77)
    face=mat("Peach velvet","#FFE7C6",.75)
    petal=mat("Peony ear","#FF967B",.69)
    bean=mat("Espresso gloss","#371B1A",.24)
    cocoa=mat("Cocoa thread","#532B22",.55)
    jelly=mat("Berry jelly","#FF775C",.48)
    gold=mat("Apricot enamel","#FFB635",.3,.36)
    white=mat("Catchlight","#FFFDF5")
    white.node_tree.nodes.get("Principled BSDF").inputs["Emission Color"].default_value=rgb("#FFFDFA")
    white.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"].default_value=.8
    levels=[1.65*sin(-pi/2+.001+(pi-.002)*j/128) for j in range(129)]
    def point(z,a):
        rx,ry=shell(z)
        return rx*cos(a),ry*sin(a),z
    skull=rings("Mochi", (0,0,0),levels,point,face,head,240)
    colors=skull.data.color_attributes.new(name='Marmalade',type='FLOAT_COLOR',domain='POINT')
    vanilla,apricot,pink=map(rgb,["#FFE8C9","#E99947","#FF8376"])
    for v in skull.data.vertices:
        x,y,z=v.co
        blush=math.exp(-(((abs(x)-1.38)/.365)**2+((z+.48)/.25)**2))*.87 if y<0 else 0
        mark=0
        if z>.90 and y<0:
            for r in (-1,0,1):
                u=abs(x-r*(.46+.068*(z-1)))
                dz=min(0,z-1.13)
                mark=max(mark,sat((.15-math.hypot(u,dz))/.028))
        colors.data[v.index].color=tuple((b+i*(a-b))*(1-mark)+m*mark for b,i,a,m in zip(vanilla,[blush]*4,pink,apricot))
    attr=face.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name="Marmalade"
    face.node_tree.links.new(attr.outputs["Color"],face.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    ears=[]
    for side in (-1,1):
        ear=null("Ear pivot",(1.54*side,0,.76),head)
        ears.append(ear)
        def earshape(u,a):
            f=max(.0001,1-u*u)**.56
            return side*(.18*u+.044)+.72*f*(1-.51*u)*cos(a), .56*f*(1-.27*u)*sin(a),.32+1.25*u
        base=rings("Marshmallow ear",(0,0,0),[sin(j*pi/40) for j in range(-19,20)],earshape,fur,ear)
        inn=rings("Inner ear",(.057*side,-.174,.17),[sin(j*pi/40) for j in range(-19,20)],earshape,petal,ear)
        inn.scale=(.655,.80,.718)
    beret=null("Pistachio beret",(-.046,-.07,1.88),head)
    beret.rotation_euler[1]=math.radians(-10)
    cloth=mat("Pistachio","#206A62",.92)
    ball("Beret crown",(0,0,0),(.905,.82,.525),cloth,beret)
    ball("Beret button",(-.08,0,.51),(.163,.17,.158),cloth,beret)
    def four(u,a):
        r=(.128+.084*math.cos(2*a)**8)*math.sqrt(max(.0001,1-u*u))
        return r*cos(a),r*sin(a),u*.082
    pin=rings("Lightpath brooch",(.22,-.806,.04),[sin(j*pi/24) for j in range(-11,12)],four,gold,beret,64)
    pin.rotation_euler[0]=pi*.45
    eyes=[];blinkers=[]
    for side in (-1,1):
        x=.925*side
        h=.17
        eye=null("Coffee eye",(x,skin(x,h)+.04,h),head)
        eye.rotation_euler[2]=.27*side
        eyes.append(eye)
        ball("Amber glass",(0,0,0),(.394,.195,.403),bean,eye)
        ball("Window highlight",(.091,-.177,.167),(.105,.042,.105),white,eye)
        ball("Soft glint",(-.117,-.17,-.176),(.039,.023,.039),white,eye)
        lid=null('Happy eye',(x,skin(x,h),h),head)
        lid.rotation_euler[2]=.27*side
        arc("Smile eyelid",[(-.273,0,-.074),(0,-.026,.087),(.273,0,-.074)],.045,cocoa,lid)
        blinkers.append(lid)
        for j in range(2):
            pts=[]
            for u in (0,.53,1):
                x=side*(1.73+.3*u)
                z=-.112-j*.19+(.061 if not j else -.113)*u+.025*math.sin(pi*u)
                pts.append((x,skin(x,z)-.009,z))
            arc("Toffee whisker",pts,.032,cocoa,head)
        for x,z in ((1.20,-.456),(1.39,-.378),(1.51,-.51)):
            ball("Cream freckle",(side*x,skin(x,z),z),(.059,.052,.059),fur,head)
    n=ball("Pink button",(0,-1.893,.015),(.17,.10,.12),jelly,head)
    for v in n.data.vertices:
        v.co.x*=1+v.co.z*3.64
    mouth=null('Smile',(0,0,0),head)
    for s in (-1,1):
        pts=[]
        for a,b in [(0,-.10),(.115,-.235),(.292,-.241),(.397,-.128)]:
            pts.append((s*a,skin(a,b)-.049,b))
        arc("Mouth",pts,.041,cocoa,mouth)
    joy=null('Joy',(0,-1.875,-.22),mouth)
    tongue=ball("Smile pink",(0,0,-.185),(.27,.051,.263),jelly,joy)
    tongue.rotation_euler[0]=.11
    shock=null('Surprise',(0,-1.897,-.273),head)
    ball("Oh",(0,0,0),(.113,.06,.139),cocoa,shock)
def sat(u):return min(1,max(0,u))

def pose(yaw=0,tilt=0,twitch=0,blink=0,smile=1,oh=0,nod=0):
    head.rotation_euler=(nod,tilt,yaw)
    for s,e,op,lid in zip((-1,1),ears,eyes,blinkers):
        e.rotation_euler[1]=s*(.04+twitch*(.73+.19*s))
        op.scale=(1-.38*blink,1-.15*blink,max(.001,1-blink))
        lid.location.y=skin(lid.location.x,.17)-(.012 if blink>.75 else 0)
        lid.scale=(1,1,1) if blink>.75 else (.001,)*3
        op.location.y=skin(op.location.x,.17)+.04+(.33 if blink>.75 else 0)
    shock.location.y=-1.897 if oh>.5 else skin(0,-.273)
    mouth.scale=(.001,)*3 if oh>.5 else (1,)*3
    shock.scale=(1,)*3 if oh>.5 else (.001,)*3
    joy.scale=(.001,)*3 if smile<.16 else (smile,1,smile)
