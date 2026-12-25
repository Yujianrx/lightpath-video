"""Five independent 44-frame performances. Each returns to the same rest pose."""
from math import exp, pi, sin

import bpy
import body
import mochi


def smooth(x):
    x=min(1,max(0,x))
    return x*x*(3-2*x)
def act(i, root):
    k,j=divmod(i,44)
    u=j/44
    bump=sin(u*pi)**2
    lift=smooth((j-3)/13)*smooth((43-j)/12)
    bodywave=sin(2*pi*u)
    wag=.73*bodywave+.23*sin(4*pi*u)
    nod=-.03*bodywave
    yaw=tilt=wave=oh=blink=0
    side=1
    grin=.86
    twitch=.07*bodywave
    breath=.014*bodywave
    if k==0:
        yaw=.085*bump
        blink=smooth(1-abs(j-26)/3.2)
        twitch+=.17*exp(-((j-15)/2.5)**2)
    if k in (1,2):
        side=1 if k==1 else -1
        wave=lift
        yaw=.24*side*sin(min(1,j/38)*pi)**2
        tilt=.12*side*lift
        nod=.083*lift
        grin+=.14*lift
        twitch-=.18*lift
        breath+=.043*lift
    if k==3:
        oh=lift
        grin*=1-lift
        twitch+=.51*lift
        tilt=-.155*lift
        yaw=-.15*bump
        nod=.113*lift
        breath-=.034*bump
    if k==4:
        wave=lift
        side=-1
        blink=smooth((j-11)/3)*smooth((34-j)/4)
        grin+=.19*lift
        twitch-=.158*lift
        tilt=-.11*bump
        nod=.065*sin(6*pi*u)*bump
        breath+=.059*bump
    mochi.pose(yaw,tilt,twitch,blink,grin,oh,nod)
    body.pose(j/30,wave,side,wag)
    root.scale=(1-breath*.19,1-breath*.19,1+breath)
    root.location.z=.13*lift*sin(4*pi*u) if k==4 else 0
    bpy.context.view_layer.update()
def record(s, root):
    s.frame_start=1
    s.frame_end=220
    for name,f in zip(('Breathe','Show right','Show left','Surprised','Delighted'),range(1,221,44)):
        s.timeline_markers.new(name,frame=f)
    evolving=[root,mochi.head,*mochi.eyes,*mochi.ears,*mochi.blinkers,mochi.joy,mochi.shock,mochi.mouth,body._tail]
    for pair in body._arms.values():evolving.extend(pair)
    for i in range(220):
        act(i, root)
        for ob in evolving:
            for prop in ('location','scale','rotation_euler'):
                ob.keyframe_insert(data_path=prop,frame=i+1)
    s.frame_set(1)
