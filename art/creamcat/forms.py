"""Centimetre-like modeling units, front camera at -Y, +Z up."""
import math,bpy, bmesh
from math import sin,cos,pi
from mathutils import Vector
def rgb(css):
    def to_linear(s):
        f=int(s,16)/255
        return f/12.92 if f<.04045 else ((f+.055)/1.055)**2.4
    return tuple(to_linear(css[i:i+2]) for i in (1,3,5))+(1.,)
def mat(name,hexcolor,rough=.52,metal=0):
    m=bpy.data.materials.get(name)
    if m:return m
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=rgb(hexcolor)
    n=m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value=m.diffuse_color
    n.inputs["Roughness"].default_value=rough
    n.inputs["Metallic"].default_value=metal
    return m
def obj(name,loc,parent,data):
    o=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(o)
    o.parent=parent
    o.location=loc
    return o
def null(name,loc,parent=None):
    o=obj(name,loc,parent,None)
    o.empty_display_type='PLAIN_AXES'
    o.empty_display_size=.18
    return o
def finish(o,m):
    if m:o.data.materials.append(m)
    for p in o.data.polygons:p.use_smooth=True
    return o
def ball(name,loc,xyz_radii,material,parent=None):
    m=bpy.data.meshes.new(name)
    bm=bmesh.new()
    seg=48 if max(xyz_radii)>.4 else 32
    bmesh.ops.create_uvsphere(bm,u_segments=seg,v_segments=seg//2,radius=1)
    for v in bm.verts:
        v.co=Vector([a*b for a,b in zip(v.co,xyz_radii)])
    bm.to_mesh(m)
    bm.free()
    return finish(obj(name,loc,parent,m),material)
def rings(name,loc,levels,fn,material,parent,segments=48):
    verts=[fn(u,i*2*pi/segments) for u in levels for i in range(segments)]
    faces=[]
    for j in range(len(levels)-1):
        for i in range(segments):
            a=j*segments+i
            b=j*segments+(i+1)%segments
            faces.append((a,b,b+segments,a+segments))
    faces.append(tuple(reversed(range(segments))))
    faces.append(tuple(range(len(verts)-segments,len(verts))))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    return finish(obj(name,loc,parent,mesh),material)
def arc(name,points,thick,material,parent):
    cu=bpy.data.curves.new(name,'CURVE')
    cu.dimensions='3D'
    cu.resolution_u=12
    cu.bevel_resolution=4
    cu.bevel_depth=thick
    cu.use_fill_caps=True
    spline=cu.splines.new("BEZIER")
    spline.bezier_points.add(len(points)-1)
    for q,p in zip(spline.bezier_points,points):
        q.co=p
        q.handle_left_type=q.handle_right_type='AUTO'
    cu.materials.append(material)
    for p in (points[0],points[-1]):
        ball(name+' tip',p,(thick,)*3,material,parent)
    return obj(name,(0,0,0),parent,cu)
