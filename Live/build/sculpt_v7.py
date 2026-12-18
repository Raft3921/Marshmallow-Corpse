"""Sculpt the existing v6 mouth, cheek and neck loops; keep the new reference alignment."""
from pathlib import Path
import bpy,bmesh,sys,math
from mathutils.bvhtree import BVHTree
import numpy as np
root=Path(__file__).parent
output=Path(sys.argv[-1]).resolve()
assert output.suffix=='.blend' and output!=Path(bpy.data.filepath).resolve()
scene=bpy.context.scene
scene.frame_set(1)
O=bpy.data.objects
rig=O['マシュマロ｜操作リグ']
head=O['頭部｜原画0201']
def read(data):
    a=np.empty((len(data),3),np.float32);data.foreach_get('co',a.ravel())
    return a.astype(float)
def write(data,a):data.foreach_set('co',np.ascontiguousarray(a,dtype=np.float32).ravel())
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def unit(v):return v/np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
def gauss(x):return np.exp(-x*x)
def field(mesh,name,data):
    a=mesh.attributes.get(name) or mesh.attributes.new(name,'FLOAT','POINT')
    a.data.foreach_set('value',np.ascontiguousarray(data,dtype=np.float32))
def computed_normals(mesh):
    mesh.calc_loop_triangles()
    t=np.array([f.vertices[:] for f in mesh.loop_triangles])
    p=read(mesh.vertices)
    v=np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]])
    a=np.zeros_like(p)
    for i in range(3):np.add.at(a,t[:,i],v)
    return unit(a)
def sculpt():
    m=head.data
    keys=m.shape_keys.key_blocks
    base=read(keys[0].data)
    x,y,z=base.T
    # Original undistorted latitude is encoded in UV V, even on the open rims.
    h=np.zeros(len(base))
    uv=m.uv_layers['UV Map'].data
    for lp in m.loops:h[lp.vertex_index]=.460+.99*uv[lp.index].uv.y
    # First inner loop follows each of the outer rim vertices one for one.
    inner=next(f.vertices[3] for f in m.polygons if f.material_index==2)
    span=(len(base)-inner-3)//5
    rim=np.zeros(span,dtype=int)
    for f in m.polygons:
        if f.material_index==2 and f.vertices[0]<inner:rim[f.vertices[3]-inner]=f.vertices[0]
    assert len(set(rim))==span
    print('lip ring',inner,span)
    u=abs(y);front=smooth(.117,.317,x)
    upper=(h>.6050001)|((abs(h-.605)<.000001)&(z>.585))
    d=abs(h-.605)
    # Retract the mental pad into the mandibular arc, then turn the lower lip
    # outward. Jaw opening also rotates back around the hinge.
    chin=smooth(.570,.511,z)*front
    inset=.023*chin+.004*gauss((z-.526)/.020)*gauss(u/.087)*front
    v=gauss((u/.094)**2)*front
    crest=gauss((u-.026)/.017)
    corner=smooth(.083,.046,u)
    height=np.where(upper,.020+.003*crest,.024)
    roll=gauss((d-np.where(upper,.008,.011))/height)
    delta=np.zeros_like(base)
    delta[:,0]=-inset+v*(np.where(upper,.007+.002*crest,.007)*roll-.001*gauss((d-.034)/.017))
    delta[:,0]+=.006*v*gauss((z-.532)/.014)-.004*v*gauss((z-.549)/.011)
    delta[:,0]+=.006*gauss((u-.138)/.073)*gauss((z-.671)/.056)*front
    delta[:,0]+=.0028*(gauss((u-.018)/.012)-.52*gauss(u/.012))*gauss((z-.644)/.026)*front
    delta[:,2]=(.0014*crest-.0007*gauss(u/.017))*corner*gauss(d/.020)*front*upper
    delta[:,2]+=.0019*gauss((z-.482)/.032)*smooth(.075,.189,u)*front
    delta[-2]=[-.023,0,0]
    delta[-1]=0
    # Relax the cheek and jaw in both directions without blurring the nose or lip loops.
    edges=np.array([e.vertices[:] for e in m.edges])
    i,j=edges.T
    den=np.maximum(1,np.bincount(edges.ravel(),minlength=len(base)))[:,None]
    weight=smooth(.09,.197,u)*smooth(.855,.745,z)*smooth(.462,.531,z)*smooth(-.13,.04,x)
    weight[inner:]=0.
    tmp=base+delta
    for n in range(12):
        avg=np.stack([(np.bincount(i,weights=a[j],minlength=len(base))+np.bincount(j,weights=a[i],minlength=len(base))) for a in tmp.T],axis=1)/den
        tmp+=(avg-tmp)*weight[:,None]*.53
    delta=tmp-base
    # Preserve the dark mouth bag, including the turns just inside both lips.
    for q in range(5):delta[inner+span*q:inner+span*(q+1)]=delta[rim]*(1-.13*q)
    delta[-3]=0
    field(m,'唇の色のなじみ',np.clip(v*corner**.36*(.64*gauss(d/.014)+.14*roll),0,.89))
    # Project one stream ring at a time onto the new lips and chin. Use the
    # same barycentric landmarks across the vowel and smile targets.
    m.calc_loop_triangles()
    tris=np.array([t.vertices[:] for t in m.loop_triangles if t.material_index==0])
    tree=BVHTree.FromPolygons(base,tris,all_triangles=True)
    trail=O['口から連続して流れる黒い液体'];bead=O['顎から落ちる雫']
    centers=read(trail.data.vertices).reshape(-1,16,3).mean(axis=1)
    indices=[];bary=[]
    for p in centers[:-20]:
        hit,normal,q,dist=tree.find_nearest(p)
        ids=tris[q];aa,bb,cc=base[ids]
        w1,w2=np.linalg.lstsq(np.array([bb-aa,cc-aa]).T,np.array(hit)-aa,rcond=None)[0]
        indices.append(ids);bary.append([1-w1-w2,w1,w2])
    shifts={}
    for k in keys:
        p=read(k.data)
        diff=delta.copy()
        opening=max(0.,base[-2,2]-p[-2,2])
        diff[:,0]-=opening*(.37*smooth(.619,.501,z)*front+.085*smooth(.605,.542,z)*v)
        diff[-2,0]=-.023-opening*.37
        for q in range(5):diff[inner+span*q:inner+span*(q+1)]=diff[rim]*(1-.13*q)
        # The black mouth corners meet the lip from behind.
        write(k.data,p+diff)
        shifts[k.name]=np.sum(diff[np.asarray(indices)]*np.array(bary)[:,:,None],axis=1)
    for ob in (head,trail,bead):
        if ob!=head:
            for k in ob.data.shape_keys.key_blocks:
                shift=shifts.get(k.name,shifts['Basis'])
                if ob==bead:offset=shift[-1]
                else:offset=np.repeat(np.r_[shift,np.tile(shift[-1],(20,1))],16,axis=0)
                write(k.data,read(k.data)+offset)
        write(ob.data.vertices,read(ob.data.shape_keys.key_blocks[0].data))
        ob.data.update()
    # A continuous cheek normal field removes the old vertical plane across the jaw.
    raw=computed_normals(m)
    guide=unit(np.stack([np.ones(len(x)),y*(3.48+1.9*smooth(.755,.505,z)),(z-.78)*1.52],axis=1))
    blend=smooth(.008,.279,x)*smooth(.861,.766,z)*smooth(.458,.506,z)
    local=.51*v*gauss(d/.032)+.33*gauss(y/.051)*gauss((z-.716)/.055)
    blend*=np.clip(.69-local,.05,.94)
    blend[inner:]=0
    normals=unit(raw*(1-blend[:,None])+guide*blend[:,None])
    for step in range(10):
        avg=np.stack([(np.bincount(i,weights=a[j],minlength=len(base))+np.bincount(j,weights=a[i],minlength=len(base))) for a in normals.T],axis=1)/den
        normals=unit(normals+(avg-normals)*weight[:,None]*.6)
    m.normals_split_custom_set_from_vertices(normals.tolist())
    bm=bmesh.new();bm.from_mesh(m);assert all(e.is_manifold and e.is_contiguous for e in bm.edges);bm.free()
def neck():
    body=O['上半身｜肩と首'];mesh=body.data
    xyz=read(mesh.vertices);x,y,z=xyz.copy().T
    a=np.arctan2(y,x-.014);q=abs(a)
    strength=smooth(.22,.347,z)*smooth(.64,.562,z)
    # Narrow upper throat, stronger nape and a subtle diagonal tendon on each side.
    tendon=.49+.82*smooth(.244,.574,z)
    radius=.010*gauss((q-tendon)/.242)-.006*gauss((q-tendon-.32)/.25)
    radius+=.005*gauss(q/.24)*gauss((z-.37)/.043)
    radius+=.009*gauss((q-2.45)/.41)*smooth(.475,.27,z)
    xyz[:,0]+=strength*(radius*np.cos(a)-.018*gauss((z-.41)/.116)+.009*smooth(.41,.53,z))
    xyz[:,1]+=strength*(radius*np.sin(a)-y*(.132*gauss((z-.394)/.124)+.038))
    xyz[:,1]*=1-.13*smooth(.467,.589,z)
    xyz[:,2]+=.010*gauss((z-.286)/.052)*gauss((abs(y)-.135)/.081)
    # Keep the nape and trapezius inside the shoulder opening during rotation.
    blend=smooth(.411,.267,z)*smooth(.179,.246,z)
    xyz[:,0]+=.050*blend*smooth(-.024,-.20,x)
    xyz[:,1]*=1-.14*blend*smooth(.18,.008,x)
    write(mesh.vertices,xyz);mesh.update()
    cover=body.vertex_groups['服を着たとき見える肌']
    cover.add(np.flatnonzero((z>.208)&(abs(y)<.283)&(x>-.287)).tolist(),1.,'REPLACE')
    cap=O['白髪｜一続きの頭頂'].data
    capverts=read(cap.vertices)
    capverts[:,2]+=.146*smooth(.82,.48,capverts[:,2])*smooth(.28,-.09,capverts[:,0])
    capverts[:,1]*=1.-.14*smooth(.77,.52,capverts[:,2])
    write(cap.vertices,capverts);cap.update()
    field(mesh,'鼻筋の両脇の影',np.zeros(len(x)))
    field(mesh,'顎下と胸鎖乳突筋',np.clip(.57*smooth(.339,.49,z)+.20*gauss((q-tendon-.31)/.21)*strength+.15*gauss((z-.262)/.037),0,.68))
    raw=computed_normals(mesh)
    approx=unit(np.stack([np.cos(a),np.sin(a)*1.04,.16-.4*smooth(.322,.489,z)],axis=1))
    f=(.55*smooth(.21,.30,z))[:,None]
    mesh.normals_split_custom_set_from_vertices(unit(raw*(1-f)+approx*f).tolist())
    mat=mesh.materials[0].copy();mat.name='首｜顎下の柔らかな影'
    mesh.materials[0]=mat
    nt=mat.node_tree
    attr=nt.nodes.new('ShaderNodeAttribute');attr.attribute_name='顎下と胸鎖乳突筋'
    for n in list(nt.nodes):
        if n.type not in ('EMISSION','BSDF_PRINCIPLED'):continue
        socket=n.inputs['Color' if n.type=='EMISSION' else 'Base Color']
        mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY'
        mix.inputs[2].default_value=(.43,.363,.46,1)
        nt.links.new(attr.outputs['Fac'],mix.inputs[0])
        nt.links.new(socket.links[0].from_socket,mix.inputs[1])
        nt.links.new(mix.outputs[0],socket)
sculpt();neck()
bakes=[]
exec((root/'hood_v7.py').read_text(),globals())
if '--draft' not in sys.argv:
    for obj,mod in bakes:
        cache=mod.point_cache
        bpy.context.view_layer.objects.active=obj
        with bpy.context.temp_override(object=obj,active_object=obj,point_cache=cache):
            bpy.ops.ptcache.bake(bake=True)
        assert cache.is_baked
        print('Baked',obj.name,cache.info,flush=True)
    bpy.context.view_layer.objects.active=rig
    O['クロス｜フードの内側'].hide_set(True)
for doc in bpy.data.texts:
    if doc.name=='使い方':
        doc.from_string(doc.as_string().replace('配信用 v6','配信用 v7')+'\nフードと平紐のクロスは1〜92フレームに保存済みです。配信時は姿勢に応じて揺れます。\n')
scene.frame_set(1);bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(output))
