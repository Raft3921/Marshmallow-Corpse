"""Build a portable avatar from the editable model. Run once in background Blender."""
import json
import random
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from face_tools import bake_cages, revise_profile

out = Path(sys.argv[-1]).resolve()
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
rig = bpy.data.objects['マシュマロ｜操作リグ']
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
scene.frame_set(1)
bpy.context.view_layer.update()
editable=bool(scene.get('studio_face_editor'))
if editable:
    bake_cages()
    for o in scene.objects:
        if o.get('studio_export_object'):
            o.hide_set(False)
    bpy.context.view_layer.update()
# Preserve the prop transforms before unlinking their animated Empty parents.
prop_world = {o.name:o.matrix_world.copy() for o in scene.objects
              if o.type == 'MESH' and o.name.startswith(('マシュマロ｜','黒い液体 '))}
rig.animation_data.action = None
for name in ['Face controls', 'Hair controls']:
    bone = rig.pose.bones[name]
    for key in bone.keys():
        bone[key] = 0.
rig.update_tag()
bpy.context.view_layer.update()
# Keep the bust, hands and decorations. Remove collision meshes and auxiliary guides.
objects = [o for o in scene.objects if o.type == 'MESH' and not o.hide_render and o.visible_get()]
for o in list(scene.objects):
    if o != rig and o not in objects:
        bpy.data.objects.remove(o, do_unlink=True)

images = {
    'lash': '上まつげと目の下の影 RGBA',
    'iris': '曇り瞳・光点なし RGBA', 'aperture': '目の開口 RGBA'
}
for file, name in images.items():
    (out / (file + '.png')).write_bytes(bpy.data.images[name].packed_file.data)

def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)

def shape_ahoge(coords):
    # An open single sweep with a compact root and a trailing pointed end.
    guides=np.array([
        [.061,-.036,1.455,.020,.011],
        [.042,-.088,1.538,.029,.015],
        [.041,-.087,1.602,.028,.014],
        [.061,-.023,1.635,.026,.013],
        [.101,.069,1.631,.022,.011],
        [.150,.128,1.595,.016,.008],
        [.179,.162,1.559,.009,.005],
        [.207,.205,1.549,.0004,.0004]
    ])
    spans=np.linalg.norm(np.diff(guides[:,:3],axis=0),axis=1)
    knots=np.r_[0,np.cumsum(spans)]
    slopes=np.gradient(guides,knots,axis=0)
    result=[]
    for param in np.linspace(0,knots[-1],66):
        i=min(len(knots)-2,np.searchsorted(knots,param,side='right')-1)
        span=knots[i+1]-knots[i]
        t=(param-knots[i])/span
        result.append((2*t**3-3*t**2+1)*guides[i]+(t**3-2*t**2+t)*span*slopes[i]+
                      (-2*t**3+3*t**2)*guides[i+1]+(t**3-t**2)*span*slopes[i+1])
    axis=np.array(result)
    axis[:,1]=-.036+(axis[:,1]+.036)*.86
    axis[:,2]=1.455+(axis[:,2]-1.455)*.88
    axis[:,3]*=.38
    axis[:,4]*=.52
    centers=axis[:,:3]
    along=np.gradient(centers,axis=0)
    along/=np.linalg.norm(along,axis=1,keepdims=True)
    breadth=np.cross(np.array([1.,0.,0.]),along)
    breadth/=np.linalg.norm(breadth,axis=1,keepdims=True)
    depth=np.cross(along,breadth)
    angles=np.linspace(0,2*np.pi,22,endpoint=False)[None,:,None]
    xyz=centers[:,None,:]+np.cos(angles)*breadth[:,None,:]*np.maximum(.0004,axis[:,3,None,None])
    xyz+=np.sin(angles)*depth[:,None,:]*np.maximum(.0004,axis[:,4,None,None])
    coords[:]=xyz.reshape(-1,3)

def trim(coords, detail, name):
    if name.endswith('はね毛'):
        shape_ahoge(coords)
        return
    is_lock = len(coords)==66*22
    if is_lock:
        # Ease the tangent between successive guides while keeping the tapered ends.
        rings=coords.reshape(66,22,3)
        centers=rings.mean(axis=1)
        curved=centers.copy()
        kernel=np.array([1,2,3,4,5,4,3,2,1],dtype=float)/25
        for axis in range(3):
            curved[4:-4,axis]=np.convolve(centers[:,axis],kernel,'valid')
        ease=smooth(0,.16,np.linspace(0,1,66))*smooth(1,.85,np.linspace(0,1,66))
        rings+=(curved-centers)[:,None,:]*ease[:,None,None]
        rings[:]+= (rings-rings.mean(axis=1)[:,None,:])*.06*ease[:,None,None]
    x,y,z = coords.T.copy()
    # Round the silhouette at the temples and tuck the back tips inwards.
    temple = smooth(.337,.484,abs(y))*smooth(.48,.76,z)*smooth(1.32,1.015,z)
    nape = smooth(-.12,-.43,x)*smooth(.85,.50,z)
    crown = smooth(1.24,1.43,z)*smooth(1.51,1.45,z)
    coords[:,1] -= np.sign(y) * (.034 * temple + .008 * crown)
    if name=='白髪｜一続きの頭頂':
        angle=np.arctan2(y,x)
        radial=np.sqrt((x/.44)**2+(y/.40)**2)
        edge=smooth(.62,.95,radial)
        coords[:,2]+=(.005*np.sin(3*angle+z*2.8)+.0025*np.sin(5*angle-z*3.3))*edge
    coords[:,0] += .032*nape
    if name.startswith('後髪｜'):
        length=smooth(.94,.44,z)*smooth(.19,-.28,x)
        coords[:,2] -= .138*length
        coords[:,0] += .075*length
        coords[:,1] *= 1.-.041*length
    if detail:
        coords[:,1] *= 1.-.035*smooth(.30,.47,abs(y))
        coords[:,0] -= np.sign(x)*.017*smooth(.24,.43,abs(x))*smooth(1.42,1.23,z)

def ruffle_flyaways(obj):
    if not any(part in obj.name for part in ('毛先の遊び','耳の後れ毛','薄房')):
        return
    mesh=obj.data
    coords=np.empty(len(mesh.vertices)*3,np.float32)
    mesh.vertices.foreach_get('co',coords)
    positions=coords.reshape(-1,3)
    neighbors=[[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a,b=edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    visited=np.zeros(len(positions),dtype=bool)
    component_ids=np.full(len(positions),-1,np.int32)
    name_seed=sum((i+1)*ord(char) for i,char in enumerate(obj.name))
    selected=set()
    component_number=0
    for start in range(len(positions)):
        if visited[start]:
            continue
        visited[start]=True
        pending=[start]
        component=[]
        while pending:
            vertex=pending.pop()
            component.append(vertex)
            for neighbor in neighbors[vertex]:
                if not visited[neighbor]:
                    visited[neighbor]=True
                    pending.append(neighbor)
        current=component_number
        component_number+=1
        component_ids[component]=current
        if len(component)<60:
            continue
        points=positions[component].copy()
        height=points[:,2].max()-points[:,2].min()
        if height<.18:
            continue
        center=points.mean(axis=0)
        if abs(center[1])<.20 and center[0]>-.04 and center[2]<1.40:
            continue
        seed=name_seed+current*101
        variation_rng=random.Random(seed)
        if variation_rng.random()>.50:
            continue
        selected.add(current)
        vertical=(points[:,2]-points[:,2].min())/height
        t=np.clip(1.-vertical,0.,1.)
        bins=np.minimum(np.rint(t*10).astype(int),10)
        bin_centers=np.array([points[bins==i].mean(axis=0) for i in range(11) if np.any(bins==i)])
        bin_positions=np.array([i for i in range(11) if np.any(bins==i)])/10.
        centerline=np.column_stack([
            np.interp(t,bin_positions,bin_centers[:,axis]) for axis in range(3)
        ])
        outward=np.array([center[0]/.48,center[1]/.48,(center[2]-1.08)/.58])
        outward/=max(1e-5,np.linalg.norm(outward))
        side=np.cross(np.array([0.,0.,1.]),outward)
        side_length=np.linalg.norm(side)
        if side_length<1e-5:
            side=np.array([1.,0.,0.])
        else:
            side/=side_length
        variation=variation_rng.random()
        ease=smooth(.55,.98,t)
        wind=variation_rng.uniform(-.75,.75)
        lift=variation_rng.uniform(-.18,.24)
        direction=outward+side*wind+np.array([0.,0.,lift])
        direction/=max(1e-5,np.linalg.norm(direction))
        extension=.06+.06*variation
        displacement=direction[None,:]*(extension*ease)[:,None]
        displacement+=side[None,:]*variation_rng.uniform(.02,.04)*ease[:,None]
        positions[component]=centerline+(points-centerline)*.5+displacement
    mesh.vertices.foreach_set('co',coords)
    mesh.update()
    if not selected:
        return
    material=bpy.data.materials.get('HairDetailFlyaway')
    if material is None:
        material=bpy.data.materials.new('HairDetailFlyaway')
        material.diffuse_color=(.94,.93,1.,1.)
        material.use_nodes=True
        shader=next(node for node in material.node_tree.nodes if node.type=='BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value=(.94,.93,1.,1.)
        shader.inputs['Roughness'].default_value=.92
    material_index=mesh.materials.find(material.name)
    if material_index<0:
        mesh.materials.append(material)
        material_index=len(mesh.materials)-1
    for polygon in mesh.polygons:
        if component_ids[polygon.vertices[0]] in selected:
            polygon.material_index=material_index

def dress(coords,name):
    x,y,z=coords.T.copy()
    if name.startswith('パーカーの袖'):
        distance=abs(y)
        section=np.clip(np.floor((distance-.48)*22).astype(int),0,40)
        weights=np.bincount(section,minlength=41)
        valid=np.flatnonzero(weights)
        center_x=np.interp(section,valid,np.bincount(section,x,minlength=41)[valid]/weights[valid])
        center_z=np.interp(section,valid,np.bincount(section,z,minlength=41)[valid]/weights[valid])
        loose=smooth(.48,.73,distance)*smooth(2.02,1.72,distance)
        coords[:,0]+=(x-center_x)*.25*loose
        coords[:,2]+=(z-center_z)*.28*loose
    elif name.startswith('パーカー本体'):
        fullness=smooth(.25,-.15,z)
        coords[:,1]*=1.+.113*fullness
        coords[:,0]+=np.sign(x)*.037*fullness
    elif name.startswith(('フード｜','紐の入口','平たいフード')):
        # Leave the opening at the neck and eyelets together as the outer fall widens.
        coords[:,1]*=1.+.055*smooth(.20,.51,abs(y))*smooth(.46,.19,z)

def tailor_collar(obj):
    name=obj.name
    if name=='白シャツ｜身頃と前立て':
        positions=np.empty(len(obj.data.vertices)*3,np.float32)
        obj.data.vertices.foreach_get('co',positions)
        xyz=positions.reshape(-1,3)
        x,y,z=xyz.T.copy()
        front=smooth(.16,.26,x)*smooth(.106,.018,abs(y))*smooth(-.08,.18,z)
        xyz[:,2]-=.027*front
        obj.data.vertices.foreach_set('co',positions)
        obj.data.update()
        return

    if not name.startswith('白シャツ｜折り襟.'):
        return
    side=1 if name.endswith('.L') else -1
    angles=np.linspace(.39,np.pi,54)
    depth,across=np.cos(angles),np.sin(angles)
    positive=np.maximum(0,depth)
    # Join the collar to the top of the existing shirt. The back stays wrapped.
    root=np.stack([.191*depth-.011+.062*positive**9-.039*np.maximum(0,-depth)**2,
                   .173*across,.339-.149*positive**12],axis=1)
    front=np.exp(-((angles-.39)/.82)**2)
    top=root.copy()
    top[:,0]+=-.018*depth+.014*front
    top[:,1]-=.015*across
    top[:,2]+=.044-.008*front
    tip=top.copy()
    tip[:,0]+=.041*depth+.101*front
    tip[:,1]+=.048*across+.030*front
    tip[:,2]-=.065+.104*front
    rows=[]
    # A round fold connects the collar stand to the face of the pointed flap.
    for t in np.linspace(0,1,12,endpoint=False):
        q=root*(1-t)+top*t
        q[:,:2]+=.004*np.sin(np.pi*t)*np.stack((depth,across),axis=1)
        rows.append(q)
    for t in np.linspace(0,1,22):
        q=top*(1-t)+tip*t
        q[:,2]+=.014*np.sin(np.pi*t)*(1-front*.42)
        rows.append(q)
    grid=np.asarray(rows)
    grid[:,:,1]*=side
    nr,nc=grid.shape[:2]
    faces=[(j*nc+i,(j+1)*nc+i,(j+1)*nc+i+1,j*nc+i+1)
           for j in range(nr-1) for i in range(nc-1)]
    if side<0:faces=[tuple(reversed(f)) for f in faces]
    original=obj.data.materials[0]
    fabric=bpy.data.materials.get('白シャツ｜襟の綿生地')
    if fabric is None:
        fabric=original.copy()
        fabric.name='白シャツ｜襟の綿生地'
        fabric_bs=next(n for n in fabric.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        fabric_bs.inputs['Base Color'].default_value=(.80,.842,.903,1)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(grid.reshape(-1,3).tolist(),[],faces)
    mesh.materials.append(fabric)
    uv=mesh.uv_layers.new(name='UV Map')
    for p in mesh.polygons:
        p.use_smooth=True
        for loop in p.loop_indices:
            row,column=divmod(mesh.loops[loop].vertex_index,nc)
            uv.data[loop].uv=(column/(nc-1),row/(nr-1))
    mesh.update()
    obj.data=mesh
    obj.vertex_groups.clear()
    obj.vertex_groups.new(name='Chest').add(list(range(len(mesh.vertices))),1.,'REPLACE')
    # Give the thin collar an edge visible on a profile.
    bpy.context.view_layer.objects.active=obj
    thickness=obj.modifiers.new('襟の布の厚さ','SOLIDIFY')
    thickness.thickness=.0045
    thickness.offset=0
    bpy.ops.object.modifier_move_to_index(modifier=thickness.name,index=0)
    bpy.ops.object.modifier_apply(modifier=thickness.name)

def raise_eye_corners(obj):
    """Lift the outer corner and preserve the decal's distance from the edited face."""
    head=bpy.data.objects['頭部｜原画0201'].data
    surface=BVHTree.FromPolygons([v.co for v in head.vertices],[p.vertices[:] for p in head.polygons])
    blocks=obj.data.shape_keys.key_blocks
    coords=np.empty(len(obj.data.vertices)*3,dtype=np.float32)
    blocks[0].data.foreach_get('co',coords)
    side=np.abs(coords.reshape(-1,3)[:,1])
    ratio=(side-side.min())/max(1e-5,side.max()-side.min())
    rise=.020*smooth(.44,.98,ratio)
    for key in blocks:
        key.data.foreach_get('co',coords)
        for i,vertex in enumerate(coords.reshape(-1,3)):
            x,y,z=vertex
            old=surface.ray_cast((1.1,y,z),(-1,0,0))[0]
            new=surface.ray_cast((1.1,y,z+rise[i]),(-1,0,0))[0]
            vertex[2]+=rise[i]
            if old is not None and new is not None:
                vertex[0]+=new.x-old.x
        key.data.foreach_set('co',coords)
    blocks[0].data.foreach_get('co',coords)
    obj.data.vertices.foreach_set('co',coords)
    obj.data.update()

def collision_field():
    # x is depth, z is height and -y is lateral in glTF space.
    colliders=['パーカー本体｜身頃','フード｜重ねた布と裏地']
    trees=[]
    for name in colliders:
        mesh=bpy.data.objects[name].data
        trees.append(BVHTree.FromPolygons([v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons]))
    levels=np.linspace(-.945,.528,112)
    lateral=np.linspace(-.59,.59,81)
    depths=[]
    for level in levels:
        for side in lateral:
            hits=[tree.ray_cast((1.4,-side,level),(-1,0,0),1.72)[0] for tree in trees]
            depths.append(round(max([hit.x for hit in hits if hit is not None]+[-.33]),5))
    return {'rows':len(levels),'cols':len(lateral),'bottom':levels[0],'top':levels[-1],
            'left':lateral[0],'right':lateral[-1],'depths':depths}

hair_guides=[]
def rebuild_lock(obj,xyz):
    original=xyz.reshape(66,22,3).astype(float)
    # Preserve the flow of the loft while removing compression dents along its axis.
    relaxed=original.copy()
    relaxed[2:-2]=(original[:-4]+4*original[1:-3]+6*original[2:-2]+4*original[3:-1]+original[4:])/16.
    # Reduce the swollen radial section of the large locks and retain their flow.
    is_ahoge=obj.name.endswith('はね毛')
    strand_index=len(hair_guides)
    if not is_ahoge:
        t=np.linspace(0,1,66)
        bend=smooth(.12,.48,t)*smooth(1.,.80,t)
        phase=strand_index*2.39996323
        relaxed[:,:,0]+=(.0045*np.sin(t*2*np.pi*1.1+phase)*bend)[:,None]
        relaxed[:,:,1]+=(.003*np.cos(t*2*np.pi*.8+phase)*bend)[:,None]
    centers=relaxed.mean(axis=1)
    shells=centers-np.array([0.,0.,1.04])
    shells[:,2]*=.63
    shells/=np.maximum(1e-5,np.linalg.norm(shells,axis=1,keepdims=True))
    if not is_ahoge:
        offset=relaxed-centers[:,None,:]
        radial=(offset*shells[:,None,:]).sum(axis=2)
        t=np.linspace(0,1,66)
        relief=(.26+.10*((strand_index*3)%7)/6)*smooth(.07,.34,t)*smooth(1.,.75,t)
        relaxed-=radial[:,:,None]*shells[:,None,:]*relief[:,None,None]
        taper=1.-(.21+.11*((strand_index*5)%9)/8)*smooth(.59,.98,t)
        relaxed[:]=centers[:,None,:]+(relaxed-centers[:,None,:])*taper[:,None,None]
    samples=np.linspace(0,65,50).round().astype(int)
    sections=np.linspace(0,22,17)[:-1].round().astype(int)
    grid=relaxed[samples][:,sections]
    count=len(sections)
    faces=[(j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i)
           for j in range(len(samples)-1) for i in range(count)]
    center=grid[21].mean(axis=0)
    test=np.dot(np.cross(grid[21,1]-grid[21,0],grid[22,0]-grid[21,0]),grid[21,0]-center)
    if test<0:faces=[tuple(reversed(f)) for f in faces]
    vertices=grid.reshape(-1,3).tolist()
    uv_coords=[(source/65,phi/22) for source in samples for phi in sections]
    vertex_rows=[list(range(row*count,(row+1)*count)) for row in range(len(samples))]
    material=obj.data.materials[0]
    mesh=bpy.data.meshes.new(obj.name)
    mesh.from_pydata(vertices,[],faces)
    mesh.materials.append(material)
    uv=mesh.uv_layers.new(name='UV Map')
    for poly in mesh.polygons:
        poly.use_smooth=True
        poly.material_index=0
        for loop in poly.loop_indices:
            uv.data[loop].uv=uv_coords[mesh.loops[loop].vertex_index]
    mesh.update()
    obj.data=mesh
    obj.vertex_groups.clear()
    curve=relaxed.mean(axis=1)
    root=obj.vertex_groups.new(name='Head')
    knots=[0,18,34,50,65]
    names=['Head']
    anchor_list=[]
    for k in knots[1:]:
        name='SoftHair_%02d_%d' % (len(hair_guides),len(anchor_list))
        names.append(name)
        anchor_list.append((name,curve[k].tolist()))
    hair_guides.append({'root':[curve[0,0],curve[0,2],-curve[0,1]],'joints':[n for n,_ in anchor_list],
                        'anchors':anchor_list,'flexibility':.27 if is_ahoge else .84+(strand_index%5)*.045})
    groups=[root]+[obj.vertex_groups.new(name=name) for name in names[1:]]
    for row,source in enumerate(samples):
        segment=min(len(knots)-2,np.searchsorted(knots,source,side='right')-1)
        blend=float(smooth(knots[segment],knots[segment+1],source))
        ids=vertex_rows[row]
        if blend<1.:groups[segment].add(ids,1.-blend,'REPLACE')
        if blend>0.:groups[segment+1].add(ids,blend,'REPLACE')

def add_hair_joints():
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    head=rig.data.edit_bones['Head']
    for guide in hair_guides:
        for name,location in guide['anchors']:
            bone=rig.data.edit_bones.new(name)
            bone.head=location
            bone.tail=Vector(location)+Vector((0,0,.09))
            bone.parent=head
            bone.use_deform=True
    bpy.ops.object.mode_set(mode='OBJECT')
    # Embed rig data in the GLB so geometry and joints always match.
    rig['softHair'] = json.dumps([{k:v for k,v in guide.items() if k!='anchors'} for guide in hair_guides],separators=(',',':'))


def root_liquid_in_mouth(obj):
    """Seat the top of the black stream into the mouth opening."""
    keys=obj.data.shape_keys
    sets=[key.data for key in keys.key_blocks] if keys else [obj.data.vertices]
    for values in sets:
        coords=np.empty(len(values)*3,np.float32)
        values.foreach_get('co',coords)
        xyz=coords.reshape(-1,3)
        # Ease the emerging strand forward through the inner edge of the lips.
        weight=smooth(.535,.563,xyz[:,2])
        xyz[:,0]+=.038*weight
        xyz[:,2]+=.006*weight
        values.foreach_set('co',coords)
    if keys:
        keys.key_blocks[0].data.foreach_get('co',coords)
        obj.data.vertices.foreach_set('co',coords)
    obj.data.update()


def reduce(o, ratio):
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new('Portable mesh', 'DECIMATE')
    m.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=m.name)

material_names = {
    '肌｜白と淡い灰紫の影': 'Skin', '首｜顎下の柔らかな影':'NeckSkin',
    '白髪｜柔らかい根元と薄藤の毛先': 'HairSurface',
    'パーカー前面｜GGGの布地プリント': 'Print',
    '細い髪｜薄い影':'HairDetailShadow',
    '細い髪｜白銀':'HairDetailSilver',
    '細い髪｜絹':'HairDetailSilk'
}
for o in list(objects):
    name = o.name
    if name == '細い毛束と浮き毛｜白髪｜はね毛':
        # This duplicate flyaway aliases into a dotted arc beside the main ahoge.
        bpy.data.objects.remove(o,do_unlink=True)
        objects.remove(o)
        continue
    detail = name.startswith('細い毛束と浮き毛｜')
    hair = detail or name.startswith(('白髪｜','後髪｜'))
    accessory = name.startswith(('マシュマロ｜','黒い液体 '))
    if name in ('顎から落ちる雫','白シャツ｜台襟'):
        bpy.data.objects.remove(o,do_unlink=True)
        objects.remove(o)
        continue
    if not editable and name in ['頭部｜原画0201','口から連続して流れる黒い液体']:
        revise_profile(o)
    if name=='口から連続して流れる黒い液体':
        o['motion']='mouthFlow'
        if not editable:
            root_liquid_in_mouth(o)
    o.animation_data_clear()
    if accessory:
        o.parent = None
        o.matrix_world = prop_world[name]
    for modifier in list(o.modifiers):
        if modifier.type == 'MASK' and not o.data.shape_keys:
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_move_to_index(modifier=modifier.name,index=0)
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        elif modifier.type != 'ARMATURE':
            o.modifiers.remove(modifier)
    if hair:
        if detail:
            ruffle_flyaways(o)
            continue
        if o.data.shape_keys:
            o.shape_key_clear()
        xyz = np.empty(len(o.data.vertices)*3,np.float32)
        o.data.vertices.foreach_get('co', xyz)
        trim(xyz.reshape(-1,3),detail,name)
        if len(xyz)==66*22*3:
            rebuild_lock(o,xyz)
        else:
            o.data.vertices.foreach_set('co',xyz)
            o.data.update()
    if name.startswith(('パーカー','フード｜','紐の入口','平たいフード')):
        keys=o.data.shape_keys
        sets=[key.data for key in keys.key_blocks] if keys else [o.data.vertices]
        for values in sets:
            xyz=np.empty(len(values)*3,np.float32)
            values.foreach_get('co',xyz)
            dress(xyz.reshape(-1,3),name)
            values.foreach_set('co',xyz)
        if keys:
            xyz=np.empty(len(o.data.vertices)*3,np.float32)
            keys.key_blocks[0].data.foreach_get('co',xyz)
            o.data.vertices.foreach_set('co',xyz)
        o.data.update()
    if name.startswith('白シャツ｜'):
        tailor_collar(o)
    if name.startswith(('パーカー','白シャツ｜身頃','手のメッシュ','フード｜')) and not o.data.shape_keys:
        reduce(o,.42 if not name.startswith('手の') else .28)
    if accessory:
        role = ('MallowHappy' if '笑顔' in name else 'MallowSad' if '悲しい' in name else 'MallowSleep') if name.startswith('マシュマロ') else 'OrbitInk'+re.match(r'黒い液体 (\d+)',name)[1]
        o['motion'] = role
    for label,role in [('目のメッシュ.','eye'),('眉のメッシュ.','brow'),('平たいフードの紐.','ribbon')]:
        if name.startswith(label):
            o['motion'] = role+name[-1]
    if o.data.shape_keys:
        o.data.shape_keys.animation_data_clear()
        for key in list(o.data.shape_keys.key_blocks)[1:]:
            key.value = 0.
    if name.startswith('目のメッシュ.'):
        raise_eye_corners(o)
        # Compose the lash, iris and blink maps inside the standalone app.
        o.data.materials[0] = bpy.data.materials.new('Eye'+name[-1])

add_hair_joints()

# Consolidate the main locks into a single skinned draw call.
hair_meshes = [o for o in objects if o.name.startswith(('白髪｜','後髪｜'))]
if hair_meshes:
    bpy.ops.object.select_all(action='DESELECT')
    for o in hair_meshes:o.select_set(True)
    merged = hair_meshes[0]
    bpy.context.view_layer.objects.active = merged
    objects = [o for o in objects if o not in hair_meshes] + [merged]
    bpy.ops.object.join()
    merged.name = '白髪｜配信用'

fine_hairs=[o for o in objects if o.name.startswith('細い毛束と浮き毛｜')]
if fine_hairs:
    for o in fine_hairs:
        if o.data.shape_keys:
            for key in reversed(list(o.data.shape_keys.key_blocks)):
                o.shape_key_remove(key)
        reduce(o,.75)
    bpy.ops.object.select_all(action='DESELECT')
    for o in fine_hairs:
        o.select_set(True)
    merged=fine_hairs[0]
    bpy.context.view_layer.objects.active=merged
    objects=[o for o in objects if o not in fine_hairs]+[merged]
    bpy.ops.object.join()
    merged.name='細い毛束と浮き毛｜配信用'

# Simplify procedural surfaces to exportable PBR, preserving packed art and print.
for m in {m for o in objects for m in o.data.materials if m is not None}:
    name = m.name
    m.name = material_names.get(name,name)
    if m.name.startswith('Eye') or not m.use_nodes:
        continue
    nt = m.node_tree
    bs = next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if not bs: continue
    output = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    nt.links.new(bs.outputs['BSDF'],output.inputs['Surface'])
    tex = next((n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image),None)
    if m.name=='Print':
        tex = next((n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image.name.startswith('胸プリント')),None)
    if m.name=='Print' and tex:
        src = tex.image
        pixels = np.empty(src.size[0] * src.size[1] * 4, np.float32)
        src.pixels.foreach_get(pixels)
        rgba = pixels.reshape(-1,4)
        cloth = np.array([.202,.265,.318],np.float32)
        rgba[:,:3] *= np.array([.49,.66,.91],np.float32)
        rgba[:,:3] = cloth*(1.-rgba[:,3:4])+rgba[:,:3]*rgba[:,3:4]
        rgba[:,3] = 1.
        composite = bpy.data.images.new('パーカーのプリントと布地', *src.size, alpha=False)
        composite.pixels.foreach_set(pixels)
        composite.pack()
        tex.image = composite
        nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    elif tex and ('顔テクスチャ' in name or 'おやすみ顔' in name or '眉｜' in name):
        nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        nt.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
    elif bs.inputs['Base Color'].is_linked:
        nt.links.remove(bs.inputs['Base Color'].links[0])
    if m.name not in ['HairSurface'] and ('顔' not in name or name.startswith('肌')):
        bs.inputs['Emission Strength'].default_value=0.
    if m.name=='Skin':
        bs.inputs['Base Color'].default_value=(.86,.81,.83,1)
        bs.inputs['Emission Color'].default_value=(.46,.37,.43,1)
        if bs.inputs['Emission Color'].is_linked:nt.links.remove(bs.inputs['Emission Color'].links[0])
        bs.inputs['Emission Strength'].default_value=.23
    if name.startswith(('パーカー','フード','リブ')):
        color=(.044,.074,.100,1)
        if '起毛' in name:color=(.021,.042,.068,1)
        elif '折り返し' in name:color=(.064,.096,.120,1)
        elif 'ステッチ' in name:color=(.090,.128,.152,1)
        elif '落ち影' in name or 'リブ' in name:color=(.015,.027,.042,1)
        bs.inputs['Base Color'].default_value=color
    if name.startswith(('パーカー','フード','白シャツ')) or m.name=='Print':
        bs.inputs['Specular IOR Level'].default_value=.12
        bs.inputs['Roughness'].default_value=.86
        if 'Sheen Weight' in bs.inputs:
            bs.inputs['Sheen Weight'].default_value=.16 if m.name.startswith(('パーカー','フード')) else .08
        if 'Sheen Roughness' in bs.inputs:
            bs.inputs['Sheen Roughness'].default_value=.82
    if m.name=='NeckSkin': bs.inputs['Base Color'].default_value=(.75,.69,.74,1)
    if m.name=='HairSurface': bs.inputs['Base Color'].default_value=(.92,.90,.97,1)
    if m.name=='HairDetailShadow': bs.inputs['Base Color'].default_value=(.78,.76,.84,1)
    if m.name=='HairDetailSilver': bs.inputs['Base Color'].default_value=(.90,.89,.96,1)
    if m.name=='HairDetailSilk': bs.inputs['Base Color'].default_value=(.96,.95,1,1)
    for channel in ['Normal','Roughness','Metallic']:
        if bs.inputs[channel].is_linked:nt.links.remove(bs.inputs[channel].links[0])
    # The black mouth uses strong absorption under any lighting.
    if name.startswith(('口腔','口元｜','飛び交う')):
        bs.inputs['Base Color'].default_value=(.003,.002,.004,1)
    bs.inputs['Metallic'].default_value = min(.12,bs.inputs['Metallic'].default_value)

(out/'garment.json').write_text(json.dumps(collision_field(),separators=(',',':')),encoding='utf-8')

bpy.ops.object.select_all(action='DESELECT')
for o in [rig,*objects]:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.gltf(
    filepath=str(out/'avatar.glb'),use_selection=True,export_format='GLB',
    export_animations=False,export_extras=True,export_morph_normal=False,
    export_morph_tangent=False,export_optimize_animation_size=False)
