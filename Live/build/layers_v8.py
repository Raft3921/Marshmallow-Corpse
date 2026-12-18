"""Fit the v7 head and dress the neckline from the inside out."""
import bpy, numpy as np, sys, math
from pathlib import Path
from mathutils.bvhtree import BVHTree
root=Path(__file__).parent
out=Path(sys.argv[-1]).resolve()
assert out!=Path(bpy.data.filepath).resolve() and out.suffix=='.blend'
O=bpy.data.objects
s=bpy.context.scene;s.frame_set(1)
rig=O['マシュマロ｜操作リグ']
def read(d):
    a=np.empty(len(d)*3,np.float32);d.foreach_get('co',a);return a.reshape(-1,3).astype(float)
def write(d,p):d.foreach_set('co',np.ascontiguousarray(p,np.float32).ravel())
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def g(x):return np.exp(-x*x)
def move(o,fn):
    m=o.data
    if m.shape_keys:
        for k in m.shape_keys.key_blocks:write(k.data,fn(read(k.data)))
        write(m.vertices,read(m.shape_keys.key_blocks[0].data))
    else:write(m.vertices,fn(read(m.vertices)))
    m.update()
def face(p):
    x,y,z=p.copy().T
    # Take back the entire muzzle, including the inner rims and ink.
    p[:,0]-=.025*smooth(.25,.37,x)*g((y/.128)**2)*smooth(.474,.552,z)*smooth(.703,.62,z)
    # A flatter orbital plane rolls toward the temples at the outer canthus.
    p[:,0]+=.018*smooth(.085,.238,abs(y))*smooth(.312,.252,abs(y))*smooth(.12,.24,x)*g((z-.827)/.088)
    return p
head=O['頭部｜原画0201']
for name in [head.name,'口から連続して流れる黒い液体','顎から落ちる雫']:move(O[name],face)
tree=BVHTree.FromPolygons(read(head.data.vertices),[tuple(f.vertices) for f in head.data.polygons])
for sign,side in [(1,'L'),(-1,'R')]:
    def conform(p):
        for v in p:
            hit=tree.ray_cast((1,v[1],v[2]),(-1,0,0))[0]
            if hit:v[0]=hit.x+.0022
        return p
    for label in ['目のメッシュ.','眉のメッシュ.']:move(O[label+side],conform)
    # Let the bridge occlude the far eye at grazing angles.
    mat=O['目のメッシュ.'+side].data.materials[0];nt=mat.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    link=nt.links.new
    geom=nt.nodes.new('ShaderNodeNewGeometry')
    dot=nt.nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
    link(geom.outputs['Incoming'],dot.inputs[0]);link(geom.outputs['Normal'],dot.inputs[1])
    r=nt.nodes.new('ShaderNodeMapRange');r.interpolation_type='SMOOTHSTEP'
    r.inputs[1].default_value=.14;r.inputs[2].default_value=.43
    link(dot.outputs['Value'],r.inputs[0])
    mult=nt.nodes.new('ShaderNodeMath');mult.operation='MULTIPLY'
    link(bs.inputs['Alpha'].links[0].from_socket,mult.inputs[0]);link(r.outputs[0],mult.inputs[1])
    link(mult.outputs[0],bs.inputs['Alpha'])
# A longer nape tucked inside the hood. Detail meshes follow the same field.
def nape(p):
    x,y,z=p.copy().T
    w=smooth(.904,.458,z)*smooth(.352,.085,x)
    p[:,2]-=w*(.186+.038*np.cos(20*y+7*x))
    p[:,0]+=w*(.114*smooth(.02,-.38,x)-.024)
    p[:,1]*=1.-.117*w
    return p
for o in list(s.objects):
    name=o.get('親の毛束',o.name)
    if name.startswith('後髪｜') or name=='白髪｜一続きの頭頂':move(o,nape)
hood=O['フード｜重ねた布と裏地']
O.remove(O['首ぐり｜リブと見返し'],do_unlink=True)
cloth=hood.data.materials[0]
def cotton(name,tint):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    nt=mat.node_tree;bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(*tint,1);bs.inputs['Roughness'].default_value=.84
    bs.inputs['Sheen Weight'].default_value=.23;bs.inputs['Specular IOR Level'].default_value=.23
    tex=nt.nodes.new('ShaderNodeTexCoord');noise=nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=360;noise.inputs['Detail'].default_value=1.8
    bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.16;bump.inputs['Distance'].default_value=.0018
    nt.links.new(tex.outputs['Object'],noise.inputs[0]);nt.links.new(noise.outputs[0],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    return mat
white=cotton('白シャツ｜綿ポプリン',(.91,.925,.954))
shadow=cotton('白シャツ｜台襟',(.67,.69,.75))
def garment(name,grid,mat,closed=False,thick=.005):
    nr,nc=grid.shape[:2];faces=[]
    for j in range(nr-1):
        for i in range(nc if closed else nc-1):
            a=j*nc+i;b=j*nc+(i+1)%nc
            faces.append((a,a+nc,b+nc,b))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(grid.reshape(-1,3).tolist(),[],faces);mesh.update()
    mesh.materials.append(mat);mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    o=O['紐の入口の縫い輪.L'].copy();o.name=name;o.data=mesh;hood.users_collection[0].objects.link(o)
    o.vertex_groups.clear();o.vertex_groups.new(name='Chest').add(list(range(nc*nr)),1.,'REPLACE')
    o.modifiers.new('生地の厚み','SOLIDIFY').thickness=thick
    be=o.modifiers.new('折り目の丸み','BEVEL');be.width=.0022;be.segments=3;be.limit_method='ANGLE'
    return o
# Sewn shirt body, curved neckline with open front, placket and turned-down collar.
a,t=np.meshgrid(np.linspace(0,math.tau,144,endpoint=False),np.linspace(0,1,55))
c=np.cos(a);sn=np.sin(a);front=np.maximum(0,c)
x=(.191+.217*t**.78)*c-.011+.016*t
y=(.173+.354*t**.74)*sn
z=.339-.49*t**1.52-.149*front**12*(1-t)**2
x+=front*(.062*front**8*(1-t)**2+.012*np.sin(np.pi*t)+.009*np.sin(23*y+6*t)*np.sin(np.pi*t))
x+=.007*g(y/.022)*front
x-=.039*(np.maximum(0,-c))**2*(1-t)
x-=.044*t*front
# Continue skin under the open placket and keep it masked below the shirt.
body=O['上半身｜肩と首']
bp=read(body.data.vertices)
body.vertex_groups['服を着たとき見える肌'].add(np.flatnonzero((bp[:,2]>.119)&(abs(bp[:,1])<.235)&(bp[:,0]>-.18)).tolist(),1.,'REPLACE')
garment('白シャツ｜身頃と前立て',np.stack([x,y,z],2),white,True)
a,t=np.meshgrid(np.linspace(.25,math.tau-.25,144),np.linspace(0,1,12))
c=np.cos(a);sn=np.sin(a)
garment('白シャツ｜台襟',np.stack([(.174+.065*t)*c-.01-.04*np.maximum(0,-c),(.152+.086*t)*sn,.366-.100*t-.083*np.maximum(0,c)**6],2),shadow)
def bez(q,t):
    a,b,c,d=np.array(q);return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
for sign,side in [(1,'L'),(-1,'R')]:
    t,u=np.meshgrid(np.linspace(0,1,37),np.linspace(0,1,66))
    u=u[:,:,None];t=t[:,:,None]
    top=bez([[.207,.046,.276],[.208,.181,.334],[.027,.217,.373],[-.154,.135,.357]],u)
    hem=bez([[.363,.084,.123],[.346,.263,.219],[.018,.334,.241],[-.209,.205,.245]],u)
    p=(1-t)*top+t*hem
    roll=np.sin(np.pi*t[:,:,0]);p[:,:,0]+=.032*roll*(1-u[:,:,0]);p[:,:,1]+=.013*roll
    p[:,:,2]+=.024*roll-.005*sign*u[:,:,0];p[:,:,1]*=sign
    if sign<0:p=p[:,::-1]
    garment('白シャツ｜折り襟.'+side,p,white,thick=.007)
# Lower the front throat while lifting and widening the loose rear hood.
def drape(p):
    x,y,z=p.copy().T
    front=smooth(.06,.325,x)
    f=front*smooth(.30,.0,abs(y))
    p[:,2]-=.115*f
    p[:,0]+=.050*f
    rise=smooth(.16,-.29,x)*smooth(.125,.395,z)
    p[:,2]+=.134*rise+.047*smooth(.30,.53,abs(y))*smooth(.17,.4,z)
    p[:,1]*=1+.138*smooth(.19,.50,abs(y))
    p[:,0]-=.048*rise
    return p
def shell(p):
    x,y,z=p.copy().T
    p[:,2]-=.144*smooth(.049,.266,z)*smooth(.0,.18,x)*smooth(.38,.04,abs(y))
    return p
move(O['パーカー本体｜身頃'],shell)
sim=O['クロス｜フードの内側'];sim.hide_set(False)
jobs=[sim,O['平たいフードの紐.L'],O['平たいフードの紐.R']]
def cache(o,bake):
    m=next(m for m in o.modifiers if m.type=='CLOTH')
    bpy.context.view_layer.objects.active=o
    with bpy.context.temp_override(object=o,active_object=o,point_cache=m.point_cache):
        if bake:bpy.ops.ptcache.bake(bake=True)
        elif m.point_cache.is_baked:bpy.ops.ptcache.free_bake()
    assert m.point_cache.is_baked==bake
for o in jobs:cache(o,False)
move(hood,drape);move(sim,drape)
rest=O['クロス｜フードの基準']
if rest.data!=sim.data:move(rest,drape)
for side in 'LR':
    move(O['紐の入口の縫い輪.'+side],drape)
    def ribbon(p):
        f=smooth(.018,.155,p[:,2])
        d=drape(p.copy())-p
        return p+f[:,None]*d
    move(O['平たいフードの紐.'+side],ribbon)
cam=O['照合｜したい・正面'].copy();cam.data=cam.data.copy();cam.name='照合｜白シャツとフード'
guide=O['したい｜歪み補正・正面ガイド 45%'].copy()
coll=O['原画の左下｜不透明度30%'].users_collection[0]
coll.objects.link(cam);coll.objects.link(guide)
img=bpy.data.images.load(str(root/'shitai_clothes.png'));img.pack();guide.data=img;guide.name='したい｜服の重ね合わせ 45%'
scale=1.026/346
cam.location.z=guide.location.z=1.486-(785-347)*scale
cam.data.ortho_scale=410*scale;guide.empty_display_size=660*scale
guide.hide_set(True)
if '--draft' not in sys.argv:
    for o in jobs:cache(o,True)
sim.hide_set(True)
bpy.context.view_layer.objects.active=rig
s.frame_set(1);bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out))
