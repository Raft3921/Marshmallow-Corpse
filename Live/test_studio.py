"""Run via Blender -b <v7.blend> --python-exit-code 1 -P Live/test_studio.py"""
import runpy,time,sys,bpy
from pathlib import Path
here=Path(__file__).resolve().parent
studio=runpy.run_path(str(here/'studio.py'))
state=studio['tick'].__globals__
s=bpy.context.scene
r=state['rig']
assert bpy.data.objects['原画の左下｜不透明度30%'].data.packed_file
assert bpy.data.objects['原画照合｜左下の正面・正投影'].data.type=='ORTHO'
guide=bpy.data.objects['改訂原画｜IMG_0201・正面に重ねる']
assert guide.data.packed_file and guide.hide_render
if '照合｜したい・正面' in bpy.data.objects:
    target=bpy.data.objects['したい｜歪み補正・正面ガイド 45%']
    assert target.data.packed_file and target.hide_render and target.hide_get()
    assert tuple(target.data.size)==(840,880)
    assert bpy.data.objects['照合｜したい・正面'].data.type=='ORTHO'
    assert s.camera.name!='照合｜したい・正面'
    print('PASS registered reference and camera')
assert bpy.data.images['曇り瞳・光点なし RGBA'].packed_file
assert '白髪｜一続きの頭頂' in s.objects
assert not any(m.type=='SUBSURF' for obj in s.objects for m in obj.modifiers)
bead=bpy.data.objects['顎から落ちる雫'].data.shape_keys.key_blocks
original_frame=s.frame_current
for frame,hidden in [(37,1),(38,0),(47,1),(86,0)]:
    s.frame_set(frame)
    assert abs(bead['雫を隠す'].value-hidden)<1e-5
s.frame_set(original_frame)
# Check the v5 mesh detailing without disturbing the current pose.
head=bpy.data.objects['頭部｜原画0201']
if head.data.materials[0].name=='肌｜白と淡い灰紫の影':
    import numpy as np
    cheeks=head.data.attributes['頬の血色']
    values=np.empty(len(cheeks.data),np.float32)
    cheeks.data.foreach_get('value',values)
    assert not values.any()
    tree=head.data.materials[0].node_tree
    assert not any('Blush' in v.targets[0].data_path for fc in tree.animation_data.drivers for v in fc.driver.variables)
    layers=[o for o in s.objects if '親の毛束' in o]
    assert sum(o['細束'] for o in layers)==138
    assert sum(o['浮き毛'] for o in layers)==184
    for frame in [1,19,41,67]:
        s.frame_set(frame)
        for obj in layers:
            keys=obj.data.shape_keys
            base=bpy.data.objects[obj['親の毛束']].data.shape_keys
            assert obj.parent==r
            for key in ('Sway','Length'):
                assert abs(keys.key_blocks[key].value-base.key_blocks[key].value)<1e-5
            assert all(d.driver.is_valid for d in keys.animation_data.drivers)
    s.frame_set(original_frame)
    print('PASS no blush, secondary hair groups and linked shape keys')
hood_sim=bpy.data.objects.get('クロス｜フードの内側')
if hood_sim:
    assert next(m for m in hood_sim.modifiers if m.type=='CLOTH').point_cache.is_baked
    assert state['hood_transfer'].show_viewport
    assert all(k.value==0 for k in state['hood_keys'])
state['start'](True)
deadline=time.monotonic()+22
seen=False
while state['proc'] is not None and time.monotonic()<deadline:
    state['tick']()
    if state['data'] and state['status']=='顔 ＋ 肩':
        seen=True
        print('camera pipe sample',state['status'],state['data']['M'])
        break
    time.sleep(.024)
state['close_worker']()
assert seen
state['restore']()
for k in range(8):
    assert bpy.ops.marsh.control(mode=k)=={'FINISHED'}
    bpy.context.view_layer.update()
    if k==2:assert bpy.data.objects['目のメッシュ.L'].data.shape_keys.key_blocks['Blink L'].value>.99
    if k==5:assert bpy.data.objects['頭部｜原画0201'].data.shape_keys.key_blocks['O'].value>.99
assert bpy.ops.marsh.control(mode=-2)=={'FINISHED'}
state['begin']()
packet={'yaw':.58,'roll':.24,'pitch':-.09,'twist':.23,'tilt':.08,'lean':-.08,'x':.027,'y':-.01,'z':-.06,'Smile L':.64,'Smile R':.71,'A':.55,'Gaze X':-.42,'Blush':.36}
if hood_sim:
    assert not state['hood_transfer'].show_viewport
    state['drive']({})
state['drive'](packet)
if hood_sim:
    assert all(0<abs(k.value)<=1 for k in state['hood_keys'])
bpy.context.view_layer.update()
b=r.pose.bones['Head']
actual=(b.matrix@b.bone.matrix_local.inverted()).to_quaternion()
expected=state['qcv'](packet['pitch'],packet['yaw'],packet['roll'])
assert abs(actual.dot(expected))>.9999, (actual,expected)
assert r.pose.bones['Root'].scale.x>1
assert r.pose.bones['Neck'].rotation_quaternion.angle>.05
assert r.pose.bones['Chest'].rotation_quaternion.angle>.05
assert abs(bpy.data.objects['頭部｜原画0201'].data.shape_keys.key_blocks['A'].value-.55)<1e-4
if '--' in sys.argv:
    s.render.resolution_percentage=70
    s.render.filepath=sys.argv[-1]
    bpy.ops.render.render(write_still=True)
state['restore']()
assert '動作サンプル' in r.animation_data.action.name
if hood_sim:
    assert state['hood_transfer'].show_viewport and state['hood_transfer'].show_render
    assert all(k.value==0 for k in state['hood_keys'])
    print('PASS baked hood, live damping and reset')
for side in ('L','R'):
    mod=next(m for m in bpy.data.objects['平たいフードの紐.'+side].modifiers if m.type=='CLOTH')
    assert mod.show_viewport and mod.point_cache.is_baked
print('PASS studio, presets, face/shoulder worker, calibrated hierarchy and restore')
