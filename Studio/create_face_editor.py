"""Create the editable Blender master without changing the current live avatar."""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from face_tools import HEAD,FLOW,PARTS,revise_profile,smooth

scene=bpy.context.scene
objects=bpy.data.objects
out=Path(sys.argv[-1]).resolve()
if out.exists():
    raise FileExistsError(f'編集用ファイルはすでに存在します。 {out}')
scene.frame_set(1)
scene.transform_orientation_slots[0].type='GLOBAL'
for obj in scene.objects:
    if obj.type=='MESH' and not obj.hide_render and obj.visible_get():
        obj['studio_export_object']=True
scene['studio_face_editor']=1
for name in [HEAD,FLOW]:
    revise_profile(objects[name])

collection=bpy.data.collections.new('顔編集｜鼻・輪郭')
scene.collection.children.link(collection)
def add_cage(name,center,dimensions,resolution):
    lattice=bpy.data.lattices.new(name)
    lattice.points_u,lattice.points_v,lattice.points_w=resolution
    lattice.interpolation_type_u='KEY_BSPLINE'
    lattice.interpolation_type_v='KEY_BSPLINE'
    lattice.interpolation_type_w='KEY_BSPLINE'
    obj=objects.new(name,lattice)
    collection.objects.link(obj)
    obj.location=center
    obj.scale=tuple(length/(count-1) for length,count in zip(dimensions,resolution))
    obj.show_in_front=True
    obj.hide_render=True
    return obj

nose=add_cage('鼻｜編集ケージ',(.436,0,.744),(.233,.266,.278),(3,5,5))
outline=add_cage('輪郭｜編集ケージ',(.044,0,.666),(.951,.730,.550),(3,7,6))
for name in PARTS:
    obj=objects[name]
    basis=obj.data.shape_keys.key_blocks[0].data if obj.data.shape_keys else obj.data.vertices
    coords=np.empty(len(basis)*3,np.float32)
    basis.foreach_get('co',coords)
    x,y,z=coords.reshape(-1,3).T
    nose_mask=smooth(.29,.385,x)*smooth(.131,.064,abs(y))*smooth(.615,.68,z)*smooth(.88,.798,z)
    if name!=HEAD:nose_mask*=0.
    outline_mask=smooth(.282,.529,z)*smooth(.974,.824,z)
    # Keep the nose independent of cheek and chin movements.
    outline_mask*=1.-.92*nose_mask
    for cage,weights in [(nose,nose_mask),(outline,outline_mask)]:
        group=obj.vertex_groups.new(name=cage.name)
        for weight in np.unique(np.round(weights,3)):
            if weight>0:
                ids=np.flatnonzero(np.round(weights,3)==weight).tolist()
                group.add(ids,float(weight),'REPLACE')
        mod=obj.modifiers.new('配信編集｜'+cage.name,'LATTICE')
        mod.object=cage
        mod.vertex_group=group.name
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)

# Reveal the face in the editor. The export restores the saved visual selection.
for obj in scene.objects:
    if obj.type=='MESH' and obj.name.startswith(('白髪｜','後髪｜','細い毛束と浮き毛｜')):
        obj.hide_set(True)
outline.hide_set(True)
bpy.ops.object.select_all(action='DESELECT')
nose.select_set(True)
bpy.context.view_layer.objects.active=nose
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=True
            view.shading.type='SOLID'
            view.shading.light='STUDIO'
            view.shading.color_type='MATERIAL'
            view.region_3d.view_perspective='ORTHO'
            view.region_3d.view_location=(.12,0,.80)
            view.region_3d.view_distance=2.15
            view.region_3d.view_rotation=Vector((1,-.23,.035)).to_track_quat('Z','Y')
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.lattice.select_all(action='DESELECT')
doc=bpy.data.texts.new('顔編集の使い方')
doc.write('''鼻と輪郭の編集用マスター

最初は「鼻｜編集ケージ」の編集モードです。
点を選んで G で動かします。G → X は前後、G → Y は横、G → Z は上下です。
テンキー1で横顔、テンキー3で正面を確認できます。

輪郭を変えるときは Tab でオブジェクトモードに戻ります。
アウトライナーの「顔編集｜鼻・輪郭」で鼻の目アイコンを閉じ、輪郭の目アイコンを開きます。
「輪郭｜編集ケージ」を選び Tab で編集します。
髪は顔を見やすくするため、編集画面で一時的に隠しています。

保存は Command + S です。このファイルを上書き保存してください。
保存したと伝えるか「顔の修正を反映.command」を開くと、配信用モデルに書き出せます。
メッシュと表情を保つため、ケージの点を移動してください。ケージ自体の削除や適用は不要です。
''')
bpy.context.preferences.filepaths.save_version=1
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
