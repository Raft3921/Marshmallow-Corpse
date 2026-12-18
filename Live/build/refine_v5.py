"""Run on the saved v4 scene. Retain primary locks, rig, phonemes and packed artwork."""
import bpy, numpy as np, math, sys
from pathlib import Path
out=Path(sys.argv[-1]).resolve()
assert out!=Path(bpy.data.filepath).resolve() and out.suffix=='.blend'
s=bpy.context.scene
s.frame_set(1)
O=bpy.data.objects
rig=O['マシュマロ｜操作リグ']
def points(data):
    a=np.empty(3*len(data),np.float32)
    data.foreach_get('co',a)
    return a.reshape(-1,3).astype(float)
def write(data,p): data.foreach_set('co',np.ascontiguousarray(p,dtype=np.float32).ravel())
def fade(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def unit(a):return a/np.maximum(1e-9,np.linalg.norm(a,axis=-1,keepdims=True))
def apply(o,fn):
    mesh=o.data
    ref=points(mesh.vertices)
    delta=fn(ref.copy())-ref
    if mesh.shape_keys:
        for k in mesh.shape_keys.key_blocks:write(k.data,points(k.data)+delta)
    write(mesh.vertices,ref+delta)
    mesh.update()
def jaw(p):
    x,y,z=p.copy().T
    # Make the jaw line straighter between the ear and chin, leaving the lip loops intact.
    u=np.abs(y)
    p[:,1]*=1-.225*fade(.646,.451,z)**2-.024*fade(.738,.545,z)*fade(.115,.207,u)
    p[:,2]+=.006*fade(.567,.46,z)*fade(.00,.081,u)*fade(.015,.315,x)
    return p
head=O['頭部｜原画0201']
apply(head,jaw)
for name in ['口から連続して流れる黒い液体','顎から落ちる雫']:
    apply(O[name],jaw)
# Disable the old dynamic tint including its baseline in the skin shader.
skin=head.data.materials[0]
tree=skin.node_tree
for fc in list(tree.animation_data.drivers):
    if any('Blush' in v.targets[0].data_path for v in fc.driver.variables):
        tree.path_resolve(fc.data_path.rsplit('.',1)[0]).default_value=0.
        tree.animation_data.drivers.remove(fc)
for o in [head,O['上半身｜肩と首']]:
    attr=o.data.attributes.get('頬の血色')
    if attr:attr.data.foreach_set('value',np.zeros(len(attr.data),np.float32))
def color(code):
    c=np.array(list(bytes.fromhex(code)))/255
    return (*np.where(c>.04045,((c+.055)/1.055)**2.4,c/12.92),1)
for n in tree.nodes:
    if n.type=='VALTORGB':
        for el,code in zip(n.color_ramp.elements,['968999','C1B6C6','E6DFE7','FAF5F4','FFF9F6']):el.color=color(code)
skin.name='肌｜白と淡い灰紫の影'
# Orthographic comparison at 561.4 pixels/unit. The drawing narrows below
# the cheek and has a short kick above the temples, not a circular profile.
def trim(p):
    x,y,z=p.copy().T
    u=abs(y)
    side=fade(.205,.393,u)
    tuck=fade(.815,.475,z)
    taper=.027+.066*fade(.95,.69,z)+.088*tuck
    taper+=.045*np.exp(-((z-1.075)/.13)**2)+.046*fade(1.24,1.46,z)
    p[:,1]*=1-taper*side
    p[:,0]*=1-.054*fade(.89,.53,z)*fade(.03,-.29,x)
    p[:,2]+=(.086+.034*fade(.38,.20,x))*fade(.793,.408,z)*fade(.14,.285,u)
    p[:,2]-=.011*fade(.14,.41,u)*fade(1.20,1.40,z)
    return p
locks=[o for o in s.objects if o.name.startswith(('白髪｜','後髪｜')) and len(o.data.vertices)==66*22]
assert len(locks)>38
for o in [*locks,O['白髪｜一続きの頭頂']]:
    if 'はね毛' not in o.name:apply(o,trim)
    if o.name in ('後髪｜22','後髪｜00'):
        # Ease the two long sideburns into the jaw with a tapered point.
        def taper_end(p):
            a=p.reshape(66,22,3)
            t=fade(49,65,np.arange(66))[:,None]
            center=a.mean(axis=1,keepdims=True)
            a[:]=center+(a-center)*(1-.46*t[:,:,None])
            a[:,:,1]+=t**2*(.042 if o.name.endswith('22') else -.012)
            a[:,:,0]+=.064*t**2
            a[:,:,2]+=.019*t
            return p
        apply(o,taper_end)
    if o.name.startswith('後髪｜'):
        # Offset the side layers so the ends don't all follow a single arc.
        idx=int(o.name.split('｜')[1])
        def stagger(p):
            a=p.reshape(66,22,3)
            t=fade(29,65,np.arange(66))[:,None]
            strength=math.sin(2.13*idx+.38)
            if idx not in (0,22):
                a[:,:,2]+=.039*t*strength
                a[:,:,1]+=.026*t*np.sign(a[:,:,1])*math.cos(idx*2.73)
            return p
        apply(o,stagger)
# Narrow tonal variations follow each mesh's own UV flow. Avoid drawn dark strokes.
main=locks[0].data.materials[0]
nt=main.node_tree
bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
uv=bs.inputs['Base Color'].links[0].from_node.inputs[0].links[0].from_node.inputs[0].links[0].from_node
def node(kind,x,y):
    n=nt.nodes.new(kind);n.location=(x,y);return n
def link(a,b):nt.links.new(a,b)
raw=bs.inputs['Base Color'].links[0].from_socket
scale=node('ShaderNodeVectorMath',-900,500);scale.operation='MULTIPLY';scale.inputs[1].default_value=(3.2,81.,1)
link(uv.outputs[0],scale.inputs[0])
noise=node('ShaderNodeTexNoise',-690,500);noise.inputs['Scale'].default_value=1.;noise.inputs['Detail'].default_value=2.4
noise.inputs['Roughness'].default_value=.52
link(scale.outputs[0],noise.inputs[0])
amount=node('ShaderNodeMapRange',-480,500)
for key,num in [('From Min',.26),('From Max',.72),('To Min',.82),('To Max',1.085)]:amount.inputs[key].default_value=num
link(noise.outputs[0],amount.inputs[0])
mod=node('ShaderNodeVectorMath',-250,510);mod.operation='SCALE'
link(raw,mod.inputs[0]);link(amount.outputs[0],mod.inputs['Scale'])
for name in ['Base Color','Emission Color']:link(mod.outputs[0],bs.inputs[name])
# Secondary ribbons and loose hairs use the same root-to-tip material.
details=[]
for name,gain in [('薄い影',.865),('白銀',1.075),('絹',.975)]:
    mat=main.copy();mat.name='細い髪｜'+name
    n=mat.node_tree.nodes[amount.name]
    n.inputs['To Min'].default_value=.94*gain;n.inputs['To Max'].default_value=1.04*gain
    details.append(mat)
rng=np.random.default_rng(201)
rand=rng.uniform
def sample(a,t,phi):
    u=np.clip(t*65,0,64.99999)
    v=(phi*22/(math.pi*2))%22
    i=u.astype(int);j=v.astype(int);k=(j+1)%22
    f=(u-i)[:,None];g=(v-j)[:,None]
    return (1-f)*((1-g)*a[i,j]+g*a[i,k])+f*((1-g)*a[i+1,j]+g*a[i+1,k])
def layer(parent):
    keys=parent.data.shape_keys.key_blocks
    data=points(keys[0].data).reshape(66,22,3)
    normals=np.empty(data.size,np.float32)
    parent.data.vertices.foreach_get('normal',normals)
    normals=normals.reshape(data.shape)
    wide=np.max(np.linalg.norm(data-data.mean(axis=1,keepdims=True),axis=2))
    front=parent.name.startswith('白髪')
    major=wide>.066
    plume='はね毛' in parent.name
    # The oval's positive sine points out of the scalp. Fan thin locks over
    # only the exposed arc, then gradually split them toward their free ends.
    bunches=5 if major and front else (3 if major else 2)
    flies=7 if major and front else (4 if major else 2)
    if plume:bunches,flies=0,1
    verts=[];faces=[];ns=[];uvs=[];offsets={k.name:[] for k in list(keys)[1:]}
    weights=[];material=[]
    # Paired, shorter wisps reach the silhouette at different heights.
    tufts={'後髪｜03':(.23,.51),'後髪｜19':(.18,.427),'後髪｜04':(.43,.72),
           '後髪｜18':(.30,.657),'後髪｜05':(.56,.87),'後髪｜17':(.54,.82),
           '後髪｜11':(.34,.61),'白髪｜中央の房':(.49,.97),'白髪｜分け目の左':(.51,.99),
           '白髪｜分け目の右':(.53,.97),'白髪｜こめかみ.R':(.46,.90),'白髪｜こめかみ.L':(.53,.88)}
    extra=3 if parent.name in tufts else 0
    independent=np.random.default_rng(414+sum(map(ord,parent.name)))
    for j in range(bunches+flies+extra):
        strand=j-bunches-flies
        rand=independent.uniform if strand>=0 else rng.uniform
        fine=j>=bunches
        t0=rand(.06,.53) if fine else rand(.04,.34)
        split=rand(0,1)<(.58 if fine else .46)
        t1=rand(.935,.997) if split else rand(max(t0+.25,.66),.953)
        if strand>=0:
            t0,t1=tufts[parent.name]
            t1+=[.0,.029,-.018][strand]
            split=True
            fine=strand!=0
        count=54 if fine else 50
        nc=5 if fine else 8
        r=np.linspace(0.,1.,count)
        t=t0+(t1-t0)*r
        base=rand(-1.28,1.28) if fine else -1.07+(j+rand(.14,.86))*2.14/bunches
        freq=rand(2.1,5.2);phase=rand(0,6.28)
        a=1.571+base+rand(-.26,.26)*(r-.4)+rand(.05,.24)*np.sin(freq*r+phase)
        if strand>=0:
            a=1.57+(.19 if front else -.1)+strand*.058+.24*np.cos(3.4*r)
        center=sample(data,t,a)
        N=unit(sample(normals,t,a))
        tangent=unit(np.gradient(center,axis=0))
        W=unit(np.cross(tangent,N))
        N=unit(np.cross(W,tangent))
        end=fade(.49,1,r)
        height=rand(.004,.020) if fine else rand(.002,.007)
        if not major:height*=.60
        lift=height*np.sin(math.pi*r)**1.35
        lift-=.008*(1-fade(0,.28,r))
        if split:
            lift+=end*rand(.002,.020)
            center+=end[:,None]*(W*rand(-.042,.042)+tangent*rand(-.004,.048))
        else:lift-=.009*end**3
        if strand>=0:
            kick=(.018 if front else .032)+[.0,.007,-.004][strand]
            lift=-.010*(1-fade(0,.28,r))+kick*(.47*r+.53*r**3+.09*np.sin(6.3*r))
            center=sample(data,t,a)+W*end[:,None]*(.0053*strand)
            center+=tangent*end[:,None]*.011
        if plume:lift*=.34
        center+=N*lift[:,None]+W*(rand(.001,.009)*np.sin(phase+freq*r)*np.sin(math.pi*r))[:,None]
        radius=rand(.00068,.00182) if fine else rand(.004,.011)*min(1,wide/.075)
        if plume:radius=.001
        if strand>=0:radius=[.0095,.0019,.00094][strand]
        radius*=np.maximum(.005,np.sin(math.pi*r)**(.52 if fine else .75))*(1.14-.35*r)
        a2=np.arange(nc)[None,:,None]*math.tau/nc
        A=np.cos(a2)*W[:,None,:];B=np.sin(a2)*N[:,None,:]
        thin=.83 if fine else .41
        xyz=center[:,None,:]+radius[:,None,None]*(A+B*thin)
        normal=unit((A*thin+B)*(.37 if fine else .45)+N[:,None,:]*.86)
        ns.append(normal.reshape(-1,3))
        base_id=sum(len(v) for v in verts)
        verts.append(xyz.reshape(-1,3))
        idx=np.arange(count*nc).reshape(count,nc)+base_id
        it=np.roll(idx,-1,axis=1)
        faces.append(np.stack([idx[:-1],it[:-1],it[1:],idx[1:]],axis=-1).reshape(-1,4))
        material.extend([int((independent if strand>=0 else rng).choice(3,p=[.29,.37,.34]))]*((count-1)*nc))
        uvs.append(np.stack([np.repeat(t,nc),np.tile(np.arange(nc)/nc,count)],axis=1))
        for k in list(keys)[1:]:
            delta=sample(points(k.data).reshape(data.shape)-data,t,a)
            if k.name=='Sway':delta+=W*(end*rand(-.006,.006))[:,None]
            offsets[k.name].append(np.repeat(delta,nc,axis=0))
        weights.append(np.repeat(np.interp(t,np.linspace(0,1,66),bone_weights[parent.name]),nc))
    verts=np.concatenate(verts);faces=np.concatenate(faces)[:,::-1]
    mesh=bpy.data.meshes.new('細い毛束と浮き毛｜'+parent.name)
    mesh.from_pydata(verts.tolist(),[],faces.tolist());mesh.update()
    for mat in details:mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',np.array(material,np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    mesh.normals_split_custom_set_from_vertices(np.concatenate(ns).tolist())
    uv=mesh.uv_layers.new(name='UV Map')
    uv.data.foreach_set('uv',np.concatenate(uvs)[faces.ravel()].astype(np.float32).ravel())
    o=O.new(mesh.name,mesh)
    parent.users_collection[0].objects.link(o)
    if extra:bunches+=1;flies+=2
    o['親の毛束']=parent.name;o['細束']=bunches;o['浮き毛']=flies
    o.parent=rig
    weights=np.round(np.concatenate(weights),3)
    root=o.vertex_groups.new(name='Head')
    side=o.vertex_groups.new(name=parent.vertex_groups[1].name)
    for w in np.unique(weights):
        ids=np.flatnonzero(weights==w).tolist()
        root.add(ids,1-w,'REPLACE')
        if w:side.add(ids,w,'REPLACE')
    m=o.modifiers.new('操作リグ','ARMATURE');m.object=rig;m.use_deform_preserve_volume=True
    o.shape_key_add(name='Basis',from_mix=False)
    for name,offset in offsets.items():
        k=o.shape_key_add(name=name,from_mix=False);k.slider_min=keys[name].slider_min
        write(k.data,verts+np.concatenate(offset))
        driver=k.driver_add('value').driver
        driver.type='AVERAGE'
        var=driver.variables.new();var.type='SINGLE_PROP';target=var.targets[0]
        target.id_type='KEY';target.id=parent.data.shape_keys;target.data_path=keys[name].path_from_id('value')
    return bunches,flies,len(verts)
bone_weights={o.name:[next((g.weight for g in v.groups if g.group==1),0.) for v in list(o.data.vertices)[::22]] for o in locks}
print('locks, loose strands, vertices',np.sum([layer(o) for o in locks],axis=0))
for doc in bpy.data.texts:
    if doc.name=='使い方':
        doc.from_string(doc.as_string().replace('配信用 v4','配信用 v5').replace('Blush は頬の色です。','Blush は互換用で発色しません。').replace('肌の赤みを含んだ影','肌の淡い影'))
s.frame_set(1);bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out))
