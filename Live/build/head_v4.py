"""Build a new quad head on the v3 performance rig. Input and output must differ."""
import bpy,bmesh,sys,math
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import pi
out=Path(sys.argv[-1]).absolute()
assert out!=Path(bpy.data.filepath).absolute() and out.suffix=='.blend'
s=bpy.context.scene
s.frame_set(1)
O=bpy.data.objects
rig=O['マシュマロ｜操作リグ']
old=O['素体・元メッシュ']
old.name='上半身｜肩と首'
mats=list(old.data.materials)
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3-2*t)
def gauss(x):return np.exp(-x*x)
# Retain the neck and torso of the performer. Extend the cut neck into the skull.
old.shape_key_clear()
bm=bmesh.new()
bm.from_mesh(old.data)
cut=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.000001,plane_co=(0,0,.423),plane_no=(0,0,1),clear_outer=True)
border=[e for e in bm.edges if e.is_boundary and all(abs(v.co.z-.423)<1e-5 for v in e.verts)]
assert len(border)>10
weights=bm.verts.layers.deform.active
for z,width,head in [(.440,.997,.32),(.46,1.006,.43),(.48,1.011,.52),(.50,1.01,.65),(.52,1.005,.75),(.55,1.005,.86),(.59,.99,.94),(.63,1.,1.)]:
    ext=bmesh.ops.extrude_edge_only(bm,edges=border)['geom']
    vs={v for v in ext if isinstance(v,bmesh.types.BMVert)}
    border=[e for e in ext if isinstance(e,bmesh.types.BMEdge) and all(v in vs for v in e.verts)]
    for v in vs:
        v.co.z=z
        v.co.x*=width;v.co.y*=width
        v.co.x+=.009*smooth(.43,.56,z)
        for g in ['Head','Neck','服を着たとき見える肌','バストアップ｜表示範囲']:
            v[weights][old.vertex_groups[g].index]={'Head':head,'Neck':1-head}.get(g,1.)
    for f in ext:
        if isinstance(f,bmesh.types.BMFace):f.smooth=True
bmesh.ops.holes_fill(bm,edges=border)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(old.data);bm.free()
old.data.update()
# Cubic Hermite cross sections. Columns give height, front, rear and half breadth.
# Front numbers describe the tissue under the nose/lips, not their projection.
curves=np.array([
[.460,.343,.343,.0],[.461,.355,.322,.019],[.465,.369,.288,.044],
[.475,.385,.239,.072],[.494,.401,.156,.108],[.518,.411,.060,.144],
[.545,.417,-.031,.175],[.577,.421,-.113,.204],[.612,.427,-.166,.232],
[.650,.434,-.211,.259],[.690,.438,-.271,.282],[.732,.440,-.317,.302],
[.780,.438,-.349,.318],[.830,.436,-.365,.326],[.920,.438,-.375,.329],
[1.005,.430,-.377,.325],[1.08,.413,-.376,.315],[1.16,.388,-.355,.289],
[1.24,.353,-.318,.257],[1.305,.317,-.268,.222],[1.362,.263,-.212,.176],
[1.404,.198,-.173,.128],[1.432,.112,-.132,.081],[1.444,.042,-.098,.045],[1.45,-.047,-.047,.0]])
def spline(at,table):
    u=table[:,0]
    a=table[:,1:]
    delta=np.diff(a,axis=0)/np.diff(u)[:,None]
    slopes=np.zeros_like(a)
    slopes[0],slopes[-1]=delta[0],delta[-1]
    left,right=delta[:-1],delta[1:]
    slopes[1:-1]=np.where(left*right<=0,0,2*left*right/np.where(abs(left+right)<1e-10,1,left+right))
    i=np.clip(np.searchsorted(u,at)-1,0,len(u)-2)
    w=u[i+1]-u[i]
    t=(at-u[i])/w
    return ((1-3*t*t+2*t**3)[...,None]*a[i]+(3*t*t-2*t**3)[...,None]*a[i+1]+
            (w*t*(1-t)**2)[...,None]*slopes[i]-(w*t*t*(1-t))[...,None]*slopes[i+1])
# The lip corners share a vertex. The rest of the mouth has two borders and a recessed lining.
N=224
z0=.605
levels=np.unique(np.r_[.460+np.array([.00016,.0006,.0014,.0026,.004,.006,.0085,.011,.014]),
    np.linspace(.478,.544,21),np.linspace(.547,.592,17),np.linspace(.594,z0,9),
    np.linspace(.6065,.649,26),np.linspace(.652,.793,40),np.linspace(.799,1.34,60),
    np.linspace(1.346,1.43,14),1.435,1.439,1.442,1.445,1.447,1.4485,1.4494,1.44988])
j0=np.searchsorted(levels,z0)
levels=np.insert(levels,j0,z0)
ii=np.arange(-N//2,N//2)
# Denser at the lips, maintaining identical edge counts to the back of the head.
phi=ii*2*pi/N
phi=phi-.376*np.sin(phi)
h,theta=np.meshgrid(levels,phi,indexing='ij')
front,back,rad=spline(h,curves).transpose(2,0,1)
ct=np.cos(theta)
base_y=rad*np.sin(theta)
base_x=(front+back)*.5+(front-back)*.5*ct
front_mask=smooth(.05,.76,ct)
u0=np.argmin(abs(base_y[j0,N//2:N//2+56]-.099))
c0=N//2
U=base_y[j0,c0+u0]
J=np.arange(len(levels))[:,None]
upper=J>j0
half=abs(ii)<=u0
inside=abs(ii)<u0
ts=np.clip(base_y/U,-1,1)
mid=(np.abs(ii)<N//4)
# A vertical split maps to the same corner on both rims.
keep=np.ones_like(h,dtype=bool)
keep[j0+1,~inside]=False
idx=np.cumsum(keep.ravel()).reshape(h.shape)-1
idx[j0+1,~inside]=idx[j0,~inside]
rim=np.r_[idx[j0+1,c0+u0:c0-u0:-1],idx[j0,c0-u0:c0+u0]]
mouth_n=len(rim)
def face_point(x,y,z):return np.stack((x,y,z),axis=-1)
shapes={
  'Basis':(.082,.027,.029,.0,.0),'Jaw Open':(.092,.020,.054,.0,.026),
  'A':(.095,.019,.044,.001,.025),'I':(.114,.007,.016,0,.001),
  'U':(.052,.010,.021,.009,.003),'E':(.106,.015,.034,.0,.010),
  'O':(.058,.020,.043,.007,.023),'M':(.095,.0007,.0009,.0,0),
  'Smile L':(.082,.027,.029,0,0),'Smile R':(.082,.027,.029,0,0),
  'Frown L':(.082,.027,.029,0,0),'Frown R':(.082,.027,.029,0,0)}
def surface(key):
    width,top,bottom,pout,drop=shapes[key]
    ay=abs(base_y)
    # Differential stretch in the centre, falling off before the cheekbones.
    v=h-z0
    side=np.sign(base_y)
    side_mask=(np.minimum(1,ay/U)**1.85)*(1-smooth(.11,.213,ay))*front_mask
    active=side_mask*(((side==1) if key.endswith(' L') else side==-1) if ' ' in key else 0)
    vertical=(.019 if key.startswith('Smile') else -.010)*active
    lift=vertical*gauss(v/.077)
    fall=1-smooth(.0,.104,abs(v))
    stretch=(width-U)*ts*(1-smooth(U,.202,ay))*front_mask*fall
    y=base_y+stretch+(.004 if key.startswith('Smile') else -.003)*side*active*gauss(v/.069)
    z=h.copy()
    jaw=smooth(.09,.356,base_x)*(1-smooth(.478,z0,h))*(1-smooth(.066,.224,ay))
    z-=drop*jaw
    edge=(-.0019*ts**2+.0027*ts)*(1-smooth(U,.202,ay))*front_mask
    lip_curve=(.0008*gauss((abs(ts)-.34)/.28)-.0006*gauss(ts/.22))*(1-ts**2)
    opening=np.maximum(0,1-abs(ts)**2.46)**.54*front_mask
    rim_z=np.where(upper,top*opening+lip_curve*front_mask,-bottom*opening)
    rim_z+=.002*ts*opening+(.0045 if key!="M" else 0.)*opening*gauss(ts/.59)*(~upper)
    z+=edge*fall+lift+rim_z*(1-smooth(.0,np.where(upper,.062,.098),abs(v)))
    # The eyelids follow the socket, while the cheek flows uninterrupted around the lips.
    x=base_x.copy()
    flatten=(.23*gauss((h-.770)/.202)+.045)*ct*(1-ct)*(front-back)/2
    x+=flatten*front_mask
    socket=-.009*gauss((ay-.164)/.082)*gauss((h-.836)/.065)
    cheek=.008*gauss((ay-.181)/.089)*gauss((h-.724)/.07)
    nose=.051*gauss((h-.723)/np.where(h>.723,.055,.033))*gauss(y/.036)
    nose+=.014*gauss((h-.786)/.093)*gauss(y/.037)+.008*gauss((h-.701)/.022)*gauss((ay-.034)/.016)
    x+=front_mask*(socket+cheek+nose)
    # Keep the curvature continuous when a rounded vowel narrows.
    radius=(front-back)/2
    x+=front_mask*(base_y**2-y**2)*radius/(2*np.maximum(rad,.13)**2)*.88
    roll=np.where(upper,.007,.003)*gauss((abs(v)-.009)/.017)
    mound=.005*gauss(v/.049)+roll-.001*gauss((v+.043)/.025)-.008*gauss(v/.009)
    x+=(mound+pout*gauss(v/.043))*gauss((y/.102)**2)*front_mask
    x-=.20*drop*jaw
    p=face_point(x,y,z)[keep]
    rows=[p]
    for t in [.035,.12,.32,.62,1.]:
        inside_row=p[rim].copy()
        inside_row[:,0]-=.089*t
        inside_row[:,1]*=1-.45*t
        inside_row[:,2]=z0+(inside_row[:,2]-z0)*(1-.52*t)
        rows.append(inside_row)
    rows.append([[.322,0,z0],[.343-.2*drop,0,.460-drop],[-.047,0,1.45]])
    return np.concatenate(rows)
P=surface('Basis')
faces=[];materials=[]
def add(poly,mat=0):
    faces.append(tuple(map(int,poly)))
    materials.append(mat)
for j in range(len(levels)-1):
    if j==j0:continue
    for i in range(N):
        b=(i+1)%N
        add((idx[j,i],idx[j,b],idx[j+1,b],idx[j+1,i]))
for i in range(N):
    add((len(P)-2,idx[0,(i+1)%N],idx[0,i]))
    add((len(P)-1,idx[-1,i],idx[-1,(i+1)%N]))
prev=rim
for j in range(5):
    row=keep.sum()+j*mouth_n+np.arange(mouth_n)
    for i in range(mouth_n):
        b=(i+1)%mouth_n
        add((prev[i],prev[b],row[b],row[i]),2)
    prev=row
for i in range(mouth_n):add((prev[i],prev[(i+1)%mouth_n],len(P)-3),2)
m=bpy.data.meshes.new('新規造形｜頭部・口腔')
m.from_pydata(P.tolist(),[],faces);m.update()
for mat in mats:m.materials.append(mat)
m.polygons.foreach_set('material_index',np.array(materials,np.int32))
m.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
head=bpy.data.objects.new('素体・元メッシュ',m)
old.users_collection[0].objects.link(head)
head['部位']='原画から新規造形した頭部'
head.parent=rig
mod=head.modifiers.new('操作リグ','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True
def group(name,indices):
    g=head.vertex_groups.new(name=name)
    g.add(list(map(int,indices)),1,'REPLACE')
group('Head',range(len(P)));group('head',range(len(P)))
group('mouth',np.flatnonzero((P[:,0]>.30)&(abs(P[:,1])<.15)&(abs(P[:,2]-z0)<.091)))
group('hair_mask',np.flatnonzero(P[:,2]>1.02+.16*np.tanh(5*P[:,0])))
for name,z in [('eye',.822),('eyebrows',.925)]:
    group(name,np.flatnonzero((P[:,0]>.24)&(abs(abs(P[:,1])-.16)<.111)&(abs(P[:,2]-z)<.062)))
# Face UVs are continuous across the front meridian; back seam is split in loop space.
uv=m.uv_layers.new(name='UV Map')
uvs=np.zeros((len(P),2));uvs[:keep.sum(),0]=((theta[keep]+pi)/(2*pi))
uvs[:keep.sum(),1]=(h[keep]-.46)/.99
uvs[keep.sum():]=[.5,.175]
uvs[-1]=[.5,1];uvs[-2]=[.5,0]
for f in m.polygons:
    seam=0 in uvs[list(f.vertices),0] and np.max(uvs[list(f.vertices),0])>.8
    for loop,i in zip(f.loop_indices,f.vertices):
        u,v=uvs[i]
        uv.data[loop].uv=(u+int(seam and u==0),v)
def field(name,values):
    a=m.attributes.new(name,'FLOAT','POINT')
    full=np.zeros(len(P),np.float32);full[:keep.sum()]=values[keep]
    a.data.foreach_set('value',full)
field('口元のソフトな陰影',gauss((h-z0)/.100)*gauss(base_y/.144)*front_mask)
field('鼻筋の両脇の影',(.48*gauss((abs(base_y)-.034)/.017)*gauss((h-.753)/.055)+.63*gauss((h-.691)/.005)*gauss(base_y/.015))*front_mask)
field('唇の色のなじみ',.50*gauss((abs(h-z0)-.004)/.009)*gauss((base_y/.105)**2)*front_mask)
field('頬の血色',gauss((abs(base_y)-.193)/.075)*gauss((h-.711)/.040)*front_mask)
def write(coords,arr):
    coords.foreach_set("co",np.ascontiguousarray(arr,dtype=np.float32).ravel())
def read(coords):
    arr=np.empty(3*len(coords),np.float32)
    coords.foreach_get('co',arr)
    return arr.reshape(-1,3)
# Project eye and eyebrow maps, including every expression, onto the sculpt.
tree=BVHTree.FromPolygons(P,faces)
for name in ['目のメッシュ','眉のメッシュ']:
    for side in ['L','R']:
        obj=O[name+'.'+side]
        for key in obj.data.shape_keys.key_blocks:
            for p in key.data:
                loc=p.co
                hit=tree.ray_cast((1,loc.y,loc.z),(-1,0,0))[0]
                if hit:loc.x=hit.x+.005
        write(obj.data.vertices,read(obj.data.shape_keys.key_blocks[0].data))
        obj.data.update()
# Same parameter-space stroke follows the jaw for every phoneme and expression.
liquid=O['口から連続して流れる黒い液体']
for name in shapes:
    values=surface(name)
    key=head.shape_key_add(name=name,from_mix=False)
    write(key.data,values)
    if name!='Basis':
        drv=key.driver_add('value').driver
        var=drv.variables.new();var.name='amount';var.type='SINGLE_PROP'
        var.targets[0].id=rig;var.targets[0].data_path=rig.pose.bones['Face controls'].path_from_id('["'+name+'"]')
        drv.expression='amount'
exec(Path(__file__).with_name("ink.py").read_text(),globals())
m.update()
# Shade the small planes of the face with a broader normal field. The silhouette
# and actual lip volumes remain fully geometric.
normal=np.array([v.normal[:] for v in m.vertices])
count=int(keep.sum())
smoothn=normal[:count].copy()
x,y,z=P[:count].T
front_w=smooth(.29,.39,x)
mix=front_w*(.91*gauss((z-.604)/.067)*gauss((y/.132)**4)+.55*gauss((z-.714)/.055)*gauss((y/.061)**2))
mix=np.clip(mix,0,.97)
guide=np.column_stack((np.ones(count),y*(5.1-1.5*smooth(.622,.800,z)),-.144+.87*(z-.680)))
guide/=np.linalg.norm(guide,axis=1)[:,None]
normal[:count]=smoothn*(1-mix[:,None])+guide*mix[:,None]
normal/=np.maximum(1e-7,np.linalg.norm(normal,axis=1)[:,None])
m.normals_split_custom_set_from_vertices(normal.tolist())
# Use the neck profile as the reference for the soft shadow cast by the jaw.
neck=old.data
attr=neck.attributes.get('鼻筋の両脇の影')
for vertex in neck.vertices:
    x,y,z=vertex.co
    if z>.29:attr.data[vertex.index].value=float(.70*smooth(.32,.516,z))
neck.update()
extra=Path(__file__).with_name("frame_face.py")
if extra.exists():exec(extra.read_text(),globals())
exec(Path(__file__).with_name('soft_hair.py').read_text(),globals())
ref=Path(__file__).with_name('drawing.py')
if ref.exists():exec(ref.read_text(),globals())
test=bmesh.new();test.from_mesh(m)
print('head:',len(P),'vertices;',sum(not e.is_manifold for e in test.edges),'non-manifold;',sum(not e.is_contiguous for e in test.edges),'winding errors')
assert all(e.is_manifold and e.is_contiguous for e in test.edges)
test.free()
s.frame_set(1)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out))
