"""Build the Cream Cat stage from scratch inside Blender."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import action
import body
import forms as F
import mochi

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if len(args) != 1 or args[0] not in ('rig', 'demo', 'film'):
    raise ValueError('Pass -- rig, -- demo or -- film')
mode = args[0]
base = here / 'build'
base.mkdir(exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
root = F.null('Cream • master', (0, 0, 0))
mochi.build(root)
body.build(root, F)
mochi.pose()
bpy.context.view_layer.update()
def aim(o,p):
    o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def key(name,loc,energy,size,tint):
    l=bpy.data.lights.new(name,'AREA')
    l.energy=energy;l.shape='DISK';l.size=size;l.color=tint
    o=F.obj(name,loc,None,l)
    aim(o,(0,0,3.65))
key('Warm box',(-4.5,-5.8,9.5),790,5.4,(1,.90,.79))
key('Sky',(4,-6,4.8),414,5.1,(.79,.92,1))
key('Edge',(3.7,3.2,8.7),972,4,(1,.91,.74))
key('Soft bounce',(-4,-2,1),110,4,(1,.77,.65))
world=bpy.data.worlds.new("Milk")
s.world=world; world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(.6,.57,.52,1)
world.node_tree.nodes["Background"].inputs[1].default_value=.54
cam=F.obj("Portrait",(0,-24,3.35),None,bpy.data.cameras.new("Portrait"))
s.camera=cam;cam.data.type="ORTHO";cam.data.ortho_scale=7.75
s.render.engine='CYCLES'
s.cycles.use_denoising=True
s.cycles.max_bounces=2
s.render.film_transparent=True
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGBA'
s.render.resolution_percentage=100
s.render.fps=30
s.render.use_persistent_data=True
s.view_settings.view_transform="AgX"
s.view_settings.exposure=.33
s.view_settings.look='AgX - Medium High Contrast'
s.render.image_settings.compression=16

cam.location = (0, -24, 3.35 + 24 * math.tan(.02))
aim(cam, (0, 0, 3.35))

if mode == "rig":
    action.record(s, root)
    cam.location = (0, -24, 3.83)
    aim(cam, (0, 0, 3.35))
    s.render.filepath = '//frames/cat_'
    s.cycles.samples = 20
    s.render.resolution_x = s.render.resolution_y = 900
    s.render.use_persistent_data = False
    bpy.ops.wm.save_as_mainfile(filepath=str(base / 'cream.blend'), compress=True)
else:
    poses = base / 'poses'
    poses.mkdir(exist_ok=True)
    s.render.resolution_x = s.render.resolution_y = 488
    s.cycles.samples = 6
    s.cycles.use_animated_seed = False
    for i in ([0, 64, 108, 152, 196] if mode == 'demo' else range(220)):
        path = poses / f'{i:03}.png'
        if mode == 'film' and path.exists():
            continue
        action.act(i, root)
        tmp = path.with_suffix('.tmp.png')
        s.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        tmp.replace(path)
