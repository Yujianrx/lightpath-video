"""Check the saved animation without rendering."""
import bpy

s=bpy.context.scene
assert s.frame_end==220 and len(s.timeline_markers)==5
assert s.render.fps==30
ctrl=[o for o in s.objects if o.animation_data and o.animation_data.action]
print('KEYFRAMES',len(ctrl),[m.name for m in s.timeline_markers])
assert len(ctrl)>=14
for name in ['Head • nod','Waving paw','Cinnamon curl','Ear pivot']:
    ob=s.objects[name]
    def position(f):
        s.frame_set(f)
        return [x for row in ob.matrix_world for x in row]
    a=position(1)
    assert max(abs(p-q) for f in [13,64,108,152,198] for p,q in zip(position(f),a))>.01
    assert position(1)==a
    print(name,'moves and returns')
