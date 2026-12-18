"""Align the v5 performance mesh to the corrected frontal drawing, in scene units."""
import sys,json,bpy,bmesh,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
root=Path(__file__).parent
output=Path(sys.argv[-1]).resolve()
assert output.suffix=='.blend' and output!=Path(bpy.data.filepath).resolve()
scene=bpy.context.scene
scene.frame_set(1)
objects=bpy.data.objects
head=objects['頭部｜原画0201']
assert '照合｜したい・正面' not in objects
landmarks=json.loads((root/'shitai_landmarks.json').read_text())
pixel=(1.486-.46)/(693-347)
# V5 control frame. Measure only the visible iris mask and recessed mouth lining.
inward=(54.6415-landmarks['halfSpan'])*pixel
eye_drop=(landmarks['eyeY']-567.533)*pixel
lip_drop=(landmarks['lipY']-644.103)*pixel
def read(points):
    xyz=np.empty((len(points),3),np.float32)
    points.foreach_get('co',xyz.ravel())
    return xyz.astype(float)
def write(points,xyz):points.foreach_set('co',np.ascontiguousarray(xyz,dtype=np.float32).ravel())
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def shift_lips(obj):
    mesh=obj.data
    keys=mesh.shape_keys.key_blocks
    x,y,z=read(keys[0].data).T
    # Carry the lining, both lip rims and the start of the stream together.
    # Fade out at the base of the nose, across the cheeks and at the chin.
    weight=(smooth(.472,.574,z)*smooth(.694,.635,z)*smooth(.178,.102,np.abs(y))*smooth(.225,.299,x))
    delta=np.stack([-.152*lip_drop*weight,np.zeros_like(y),-lip_drop*weight],axis=1)
    for k in keys:write(k.data,read(k.data)+delta)
    write(mesh.vertices,read(keys[0].data))
    mesh.update()
shift_lips(head)
shift_lips(objects['口から連続して流れる黒い液体'])
# Reproject every eyelid and brow key onto the facial surface.
mesh=head.data
tree=BVHTree.FromPolygons(read(mesh.vertices),[tuple(f.vertices) for f in mesh.polygons])
for suffix,sign in [('L',1),('R',-1)]:
    for name in ['目のメッシュ','眉のメッシュ']:
        o=objects[name+'.'+suffix]
        keys=o.data.shape_keys.key_blocks
        for k in keys:
            arr=read(k.data)
            arr[:,1]-=sign*inward
            arr[:,2]-=eye_drop
            for p in arr:
                hit=tree.ray_cast((1,p[1],p[2]),(-1,0,0))[0]
                assert hit is not None,(name,k.name,p)
                p[0]=hit.x+.005
            write(k.data,arr)
        write(o.data.vertices,read(keys[0].data));o.data.update()
for name,z in [('eye',.822),('eyebrows',.925)]:
    group=head.vertex_groups[name]
    group.remove(list(range(len(mesh.vertices))))
    x,y,h=read(mesh.vertices).T
    ids=np.flatnonzero((x>.24)&(abs(abs(y)-(.16-inward))<.111)&(abs(h-(z-eye_drop))<.062))
    group.add(ids.tolist(),1.,'REPLACE')
# Dedicated guide, registered to the new image. Keep the old guides and main camera.
collection=objects['原画の左下｜不透明度30%'].users_collection[0]
guide=objects.new('したい｜歪み補正・正面ガイド 45%',None)
collection.objects.link(guide)
img=bpy.data.images.load(str(root/'shitai_guide.png'))
img.name='したい｜目線と顔の中心を補正'
img.pack()
cam=objects['原画照合｜左下の正面・正投影'].copy()
cam.data=cam.data.copy();cam.name='照合｜したい・正面'
collection.objects.link(cam)
cam.location=(8,0,1.486-(507-347)*pixel)
cam.data.ortho_scale=440*pixel
cam.data.sensor_fit='VERTICAL'
guide.empty_display_type='IMAGE';guide.data=img;guide.empty_display_size=440*pixel
guide.rotation_euler=cam.rotation_euler
guide.location=(.89,0,cam.location.z)
guide.use_empty_image_alpha=True;guide.color=(1.,1.,1.,.45)
guide.empty_image_depth='FRONT';guide.hide_render=True;guide.hide_set(True)
guide['補正基準']='頭頂 347、顎先 693。両瞳を水平にし、口と顎の中心を補正。'
guide['入力画像']='したい.png'
for doc in bpy.data.texts:
    if doc.name=='使い方':
        doc.from_string(doc.as_string().replace('配信用 v5','配信用 v6')+'\n照合用カメラ「照合｜したい・正面」で「したい｜歪み補正・正面ガイド 45%」を表示できます。\n')
bm=bmesh.new();bm.from_mesh(mesh)
assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
bm.free()
scene.frame_set(1);bpy.context.view_layer.update()
print('Pixel shifts',inward/pixel,eye_drop/pixel,lip_drop/pixel)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(output))
