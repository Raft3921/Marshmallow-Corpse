import math
import random
import sys
import bpy
import bmesh
import numpy as np
from pathlib import Path
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi, sqrt, radians

ROOT = Path(sys.argv[sys.argv.index("--") + 1])
TEMP = Path(sys.argv[sys.argv.index("--") + 2])
scene = bpy.context.scene
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
source = max((o for o in scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
original_count = len(source.data.vertices)
existing_groups = tuple(g.name for g in source.vertex_groups)

def collection(name, parent=scene.collection):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c

def in_collection(obj, coll):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    coll.objects.link(obj)

character = collection("マシュマロ 死体")
geo = collection("素体", character)
hair_coll = collection("髪", character)
face_coll = collection("顔", character)
halo_coll = collection("天使の輪", character)
effects_coll = collection("浮遊マシュマロと黒い液体", character)
cloth_coll = collection("服｜パーカー", character)
hand_coll = collection("手｜指を動かせる左右の手", character)
sim_coll = collection("パーカーの紐｜クロス物理", cloth_coll)
control_coll = collection("リグ", character)
archive = collection("元の補助形状・参照")
stage = collection("プレビュー照明")
widgets = collection("コントローラー表示", control_coll)
widgets.hide_render = True
for o in list(scene.objects):
    if o != source:
        in_collection(o, archive)
        o.hide_set(True)
        o.hide_render = True
        if o.type == "EMPTY" and isinstance(o.data, bpy.types.Image):
            image = o.data
            if not image.packed_file:
                path = ROOT / "Blender参考画像" / image.name
                if path.is_file():
                    image.filepath = str(path)
                    image.pack()
in_collection(source, geo)
source.name = "素体・元メッシュ"
source.data.name = "素体｜頂点グループ"
world = source.matrix_world.copy()
source.data.transform(world)
source.matrix_world = Matrix.Identity(4)
for modifier in list(source.modifiers):
    if modifier.type == "NODES":
        source.modifiers.remove(modifier)

def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

def rgb(code):
    vals = [int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + .055) / 1.055) ** 2.4 for v in vals)

def surface(name, tint, rough=.5, metal=0, spec=.33):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb(tint), 1)
    bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = m.diffuse_color
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Specular IOR Level"].default_value = spec
    return m, bs

skin, skin_bs = surface("肌｜白と赤みの影", "FFF2F0", .60, spec=.25)
skin_bs.inputs["Subsurface Weight"].default_value = .048
skin_bs.inputs["Subsurface Radius"].default_value = (1.0, .43, .27)
skin_bs.inputs["Subsurface Scale"].default_value = .040
def stylized_surface(material, bsdf, stops, physical=.22):
    tree=material.node_tree
    nodes,links=tree.nodes,tree.links
    light=nodes.new("ShaderNodeNewGeometry");light.location=(-895,10)
    facing=nodes.new("ShaderNodeVectorMath");facing.operation="DOT_PRODUCT";facing.location=(-700,20)
    facing.inputs[1].default_value=(.64,-.28,.71)
    signal=nodes.new("ShaderNodeMapRange");signal.location=(-510,10)
    signal.inputs["From Min"].default_value=-.88
    signal.inputs["From Max"].default_value=1.0
    ramp=nodes.new("ShaderNodeValToRGB");ramp.location=(-295,0)
    ramp.color_ramp.interpolation="EASE"
    colors=ramp.color_ramp.elements
    for elem,(value,code) in zip(colors, [stops[0],stops[-1]]):
        elem.position=value;elem.color=(*rgb(code),1)
    for value,code in stops[1:-1]:
        colors.new(value).color=(*rgb(code),1)
    emission=nodes.new("ShaderNodeEmission");emission.location=(30,-30)
    mix=nodes.new("ShaderNodeMixShader");mix.location=(285,165);mix.inputs[0].default_value=physical
    out=next(n for n in nodes if n.type=="OUTPUT_MATERIAL");out.location=(510,165)
    for a,b in [(light.outputs["Normal"],facing.inputs[0]),(facing.outputs["Value"],signal.inputs[0]),(signal.outputs[0],ramp.inputs[0]),
                (ramp.outputs[0],emission.inputs[0]),(emission.outputs[0],mix.inputs[1]),
                (bsdf.outputs[0],mix.inputs[2]),(mix.outputs[0],out.inputs["Surface"])]:
        links.new(a,b)
stylized_surface(skin,skin_bs,[(.02,"B17D90"),(.31,"DDA9B3"),(.59,"F5D8DB"),(.80,"FFF2EE"),(.99,"FFF9F6")],.46)
cavity_mat, _ = surface("口腔｜内側", "301D2A", .54)
liquid_mat, liquid_bs = surface("口元｜流れる黒い液体", "09070B", .26, spec=.45)
tooth_mat, _ = surface("上の歯", "E6D1CD", .47)
source.data.materials.append(skin)
source.data.materials.append(cavity_mat)
black_cavity=bpy.data.materials.new("口腔｜光を返さない内側")
black_cavity.use_nodes=True
black_cavity.diffuse_color=(.0010,.0006,.0012,1)
nodes=black_cavity.node_tree.nodes;nodes.clear()
inside=nodes.new("ShaderNodeEmission");inside.inputs["Color"].default_value=black_cavity.diffuse_color
out=nodes.new("ShaderNodeOutputMaterial");black_cavity.node_tree.links.new(inside.outputs[0],out.inputs["Surface"])
lip_mat,lip_bs=surface("唇｜薄い赤みの縁","BE939E",.74,spec=.19)
source.data.materials.append(black_cavity)
source.data.materials.append(lip_mat)

topology = bmesh.new()
topology.from_mesh(source.data)
seam = [v for v in topology.verts if abs(v.co.y) < .02 and v.co.z < .41]
bmesh.ops.remove_doubles(topology, verts=seam, dist=.013)
bound = {e for e in topology.edges if e.is_boundary}
while bound:
    start = bound.pop()
    edges = [start]
    pending = list(start.verts)
    while pending:
        v = pending.pop()
        linked = [e for e in v.link_edges if e in bound]
        for e in linked:
            bound.remove(e)
            pending.append(e.other_vert(v))
            edges.append(e)
    counts = {}
    for e in edges:
        for v in e.verts:
            counts[v] = counts.get(v, 0) + 1
    if 3 <= len(edges) <= 12 and all(k == 2 for k in counts.values()):
        bmesh.ops.holes_fill(topology, edges=edges, sides=12)

inside = []
for f in topology.faces:
    vv = [v.co for v in f.verts]
    if max(abs(p.y) for p in vv) < .074 and min(p.z for p in vv) > .595 and max(p.z for p in vv) < .675 and min(p.x for p in vv) > .42:
        f.material_index = 1
        inside.append(f)
    elif max(abs(p.y) for p in vv) < .092 and min(p.z for p in vv) > .613 and max(p.z for p in vv) < .667 and min(p.x for p in vv) > .345:
        f.material_index = 1
if inside:
    inner = bmesh.ops.poke(topology, faces=inside, offset=0)
    for v in inner["verts"]:
        v.co.x -= .075
    for f in inner["faces"]:
        f.material_index = 1
bmesh.ops.recalc_face_normals(topology, faces=list(topology.faces))
topology.to_mesh(source.data)
topology.free()
for p in source.data.polygons:
    p.use_smooth = True

def fair_positions(points,edges,iterations,strength,step=.57,reverse=-.52):
    pos=np.array(points,dtype=np.float64)
    links=np.array(edges,dtype=np.int32)
    src=np.concatenate((links[:,0],links[:,1])); dst=np.concatenate((links[:,1],links[:,0]))
    count=np.maximum(1,np.bincount(src,minlength=len(pos)))
    rate=np.array(strength)[:,None]
    for _ in range(iterations):
        for eta in (step,reverse):
            avg=np.column_stack([np.bincount(src,weights=pos[dst,k],minlength=len(pos))/count for k in range(3)])
            pos+=(avg-pos)*rate*eta
    return [Vector(p) for p in pos]

def slim_shoulder(point):
    x,y,z=point
    inward=.122*smooth(.28,.66,abs(y))*(1-smooth(.85,1.92,abs(y)))
    inward*=smooth(-1.02,-.36,z)*(1-smooth(.25,.51,z))
    return Vector((x*(1-.33*inward),y-math.copysign(inward,y),z))

def sculpt_face(point):
    x,y,z=slim_shoulder(point)
    nose=smooth(.381,.475,x)*math.exp(-((z-.779)/.043)**2-(y/.056)**2)
    x+=.032*nose
    chin=smooth(.323,.408,x)*(1-smooth(.029,.138,abs(y)))*smooth(.410,.443,z)*(1-smooth(.458,.514,z))
    return Vector((x-.021*chin,y* (1+.06*chin),z+.019*chin))

def feature_strength(p):
    x,y,z=p
    nose=smooth(.38,.52,x)*smooth(.711,.762,z)*(1-smooth(.855,.971,z))*(1-smooth(.032,.126,abs(y)))
    lip=smooth(.33,.45,x)*(1-smooth(.067,.18,abs(y)))*smooth(.54,.603,z)*(1-smooth(.666,.727,z))
    return 1-.65*nose-.66*lip

def fair_mesh(obj, steps=5):
    """Sample smooth triangular patches into an editable mesh, preserving source weights and UVs."""
    mesh=obj.data
    mesh.calc_loop_triangles()
    preserved_points=[sculpt_face(v.co) for v in mesh.vertices]
    samples=[((i,1.0),) for i in range(len(preserved_points))]
    verts=fair_positions(preserved_points,[tuple(e.vertices) for e in mesh.edges],5,
                         [feature_strength(p) for p in preserved_points],.59,-.45)
    for v,p in zip(mesh.vertices,verts):
        v.co=p
    mesh.update()
    normals=[v.normal.copy() for v in mesh.vertices]
    groups=[[ (g.group,g.weight) for g in v.groups ] for v in mesh.vertices]
    known={g.index:g.name for g in obj.vertex_groups}
    native_uv=mesh.uv_layers.active.data if mesh.uv_layers.active else None
    faces, material_ids, islands=[],[],[]
    edge_points={}
    def handle(a,b,na):
        return (2*a+b-na*((b-a).dot(na)))/3
    for triangle in mesh.loop_triangles:
        indices=tuple(triangle.vertices)
        p,q,r=(verts[i] for i in indices)
        n,m,l=(normals[i] for i in indices)
        controls=(handle(p,q,n),handle(q,p,m),handle(q,r,m),handle(r,q,l),handle(r,p,l),handle(p,r,n))
        mean=sum(controls,Vector())/6
        diamond=mean+(mean-(p+q+r)/3)*.5
        uv=[native_uv[i].uv.copy() for i in triangle.loops] if native_uv else None
        local={}
        for a in range(steps+1):
            for b in range(steps+1-a):
                c=steps-a-b
                u,v,w=(a/steps,b/steps,c/steps)
                uv_point=uv[0]*u+uv[1]*v+uv[2]*w if uv else (0,0)
                key=tuple(sorted((ix,s) for ix,s in zip(indices,(a,b,c)) if s))
                if len(key)==1:
                    index=key[0][0]
                elif len(key)==2 and key in edge_points:
                    index=edge_points[key]
                else:
                    base=p*u+q*v+r*w
                    curved=p*u**3+q*v**3+r*w**3+3*(controls[0]*u*u*v+controls[1]*u*v*v+
                           controls[2]*v*v*w+controls[3]*v*w*w+controls[4]*w*w*u+controls[5]*w*u*u)+6*diamond*u*v*w
                    x,y,z=base
                    nose=smooth(.38,.49,x)*smooth(.708,.753,z)*(1-smooth(.87,.975,z))*(1-smooth(.035,.14,abs(y)))
                    mouth_zone=smooth(.34,.43,x)*(1-smooth(.075,.19,abs(y)))*smooth(.49,.56,z)*(1-smooth(.675,.74,z))
                    skin_blend=.91-.59*nose-.42*mouth_zone
                    linear=base+(curved-base)*skin_blend
                    weighted={}
                    for j,factor in zip(indices,(u,v,w)):
                        for group,val in groups[j]:
                            weighted[group]=weighted.get(group,0)+val*factor
                    index=len(verts)
                    verts.append(linear)
                    samples.append(tuple((n,t) for n,t in zip(indices,(u,v,w)) if t))
                    groups.append([(g,v) for g,v in weighted.items() if v>.001])
                    if len(key)==2:
                        edge_points[key]=index
                local[(a,b)]=(index,uv_point)
        def tri(k):
            vtx=[local[i] for i in k]
            faces.append(tuple(x[0] for x in vtx))
            islands.extend(x[1] for x in vtx)
            material_ids.append(triangle.material_index)
        for a in range(steps):
            for b in range(steps-a):
                tri(((a,b),(a+1,b),(a,b+1)))
                if a+b+2<=steps:
                    tri(((a+1,b),(a+1,b+1),(a,b+1)))
    materials=list(mesh.materials)
    unique_edges={tuple(sorted((a,b))) for t in faces for a,b in zip(t, t[1:]+t[:1])}
    verts=fair_positions(verts,list(unique_edges),21,[feature_strength(p) for p in verts],.60,-.45)
    output=bpy.data.meshes.new("素体｜滑らかな編集メッシュ")
    output.from_pydata(verts,[],faces)
    output.update()
    for m in materials:
        output.materials.append(m)
    for p,ix in zip(output.polygons,material_ids):
        p.use_smooth=True;p.material_index=ix
    coord=output.uv_layers.new(name="UV Map")
    for q,point in zip(coord.data,islands):
        q.uv=point
    obj.data=output
    target_groups={ix:obj.vertex_groups.new(name=name) for ix,name in known.items()}
    for vertex,weights in enumerate(groups):
        for group,value in weights:
            target_groups[group].add([vertex],value,"REPLACE")
    return preserved_points,samples


# Rebuild the lip opening as smooth rings of actual skin and a recessed, black mouth lining.
mouth_shapes = {
    "Basis":(.113,.007,.021,.635,0.000),
    "Jaw Open":(.105,.027,.040,.629,.000),
    "A":(.105,.026,.043,.630,.000),
    "I":(.120,.010,.016,.634,.000),
    "U":(.052,.013,.021,.635,.010),
    "E":(.113,.016,.025,.633,.000),
    "O":(.059,.030,.043,.632,.006),
    "M":(.104,.0015,.0015,.635,0.000),
}
lip_specs={}
old_indices={}
def mouth_rim(theta,name):
    w,top,low,z,push=mouth_shapes[name]
    c=cos(theta);s=sin(theta)
    vol=.019*(1-c*c)
    bow=.0042*math.exp(-((abs(c)-.31)/.21)**2)*max(0,s)
    return Vector((.442+vol+.004*max(0,s)+push,
                   w*c,
                   z+(top if s>=0 else low)*s+.010*c*c-.0035*c+bow))

def sculpted_jaw(point,name):
    x,y,z=point
    w,top,low,centre,protrude=mouth_shapes[name]
    openness=low-mouth_shapes["Basis"][2]
    fade=smooth(.274,.393,x)*(1-smooth(.073,.229,abs(y)))
    fade*=smooth(.400,.472,z)*(1-smooth(.557,.636,z))
    return Vector((-fade*openness*.15,0,-fade*openness*.63))

def lip_location(out,theta,phase,name):
    rim=mouth_rim(theta,name)
    c=cos(theta);s=sin(theta)
    if phase<=1:
        outside=out+sculpted_jaw(out,name)
        # Keep the end of each radial row in angular order during narrow vowels.
        arc=Vector((outside.x,.151*c,.633+.101*s))
        pos=outside.lerp(arc,smooth(.0,.48,phase)*.61).lerp(rim,phase)
        pos.y+=.0035*c*sin(phase*pi)
        pos.z+=.0025*s*sin(phase*pi)
        def curvature(p):
            y=p.y;z=p.z-.631
            return .460-.029*(y/.133)**2+.018*(z/.110)-.012*(z/.110)**2
        boundary_delta=outside.x-curvature(outside)
        lip_delta=rim.x-curvature(rim)
        pos.x=curvature(pos)+boundary_delta*(1-smooth(.0,.81,phase))+lip_delta*smooth(.48,1,phase)
        roll=math.exp(-((phase-.906)/.087)**2)*abs(s)**.78
        shape=.0068 if s>=0 else .0105
        pos.x+=shape*roll+.002*sin(pi*smooth(.53,1,phase))
        return pos
    w,top,low,z,push=mouth_shapes[name]
    t=phase-1.0
    return Vector((rim.x-.112*t,rim.y*(1-t*.78),
                   z+(rim.z-z)*(1-t*.71)+.004*t))

def replace_mouth(obj):
    m=obj.data
    bm=bmesh.new();bm.from_mesh(m)
    bm.verts.ensure_lookup_table();bm.faces.ensure_lookup_table()
    native=bm.verts.layers.int.new("前の頂点番号")
    patch=bm.verts.layers.int.new("唇の頂点番号")
    for v in bm.verts:v[native]=v.index+1
    selected=set()
    for f in bm.faces:
        p=f.calc_center_median()
        if p.x>.245 and (p.y/.158)**2+((p.z-.629)/.114)**2<1:
            selected.add(f)
    border={}
    for e in bm.edges:
        if any(f in selected for f in e.link_faces) and any(f not in selected for f in e.link_faces):
            a,b=e.verts
            border.setdefault(a,[]).append(b);border.setdefault(b,[]).append(a)
    assert border and all(len(v)==2 for v in border.values())
    remaining=set(border);loops=[]
    while remaining:
        start=min(remaining,key=lambda v:v[native])
        ring=[start];last=start;current=border[start][0]
        while current!=start:
            ring.append(current);last,current=current,next(n for n in border[current] if n!=last)
        loops.append(ring);remaining.difference_update(ring)
    loops.sort(key=lambda r:sum(v.co.x for v in r)/len(r),reverse=True)
    outside=loops[0]
    rays=[math.atan2((v.co.z-.629)/.114,v.co.y/.158) for v in outside]
    def turn(a,b):return math.atan2(sin(b-a),cos(b-a))
    changes=[turn(ray,rays[(i+1)%len(rays)]) for i,ray in enumerate(rays)]
    direction=1 if sum(changes)>0 else -1
    advances=[max(.014,direction*t) for t in changes]
    accum=0.0;adjusted=[]
    for i,t in enumerate(advances):
        uniform=rays[0]+direction*i*2*pi/len(rays)
        reference=rays[0]+direction*(accum*2*pi/sum(advances))
        adjusted.append(.88*reference+.12*uniform)
        accum+=t
    bmesh.ops.delete(bm,geom=list(selected),context="FACES")
    # Parameterise the original zigzag border as an ellipse and relax the
    # neighbouring cheek vertices, keeping the original UVs and weights.
    fringe=set(outside)
    active=set()
    for layer in range(4):
        fringe={e.other_vert(v) for v in fringe for e in v.link_edges}-active-set(outside)
        active.update(fringe)
    for v,theta in zip(outside,adjusted):
        v.co.y=.157*cos(theta)
        v.co.z=.629+.113*sin(theta)
    for _ in range(15):
        moved={}
        for v in active:
            avg=sum((e.other_vert(v).co for e in v.link_edges),Vector())/len(v.link_edges)
            moved[v]=v.co.lerp(avg,.46*(1-smooth(.739,.782,v.co.z)))
        for v,at in moved.items():v.co=at
    for v,theta in zip(outside,adjusted):
        near=[e.other_vert(v).co.x for e in v.link_edges if e.other_vert(v) in active]
        if near:v.co.x=.58*v.co.x+.42*sum(near)/len(near)
    for _ in range(4):
        depth=[.5*v.co.x+.25*(outside[i-1].co.x+outside[(i+1)%len(outside)].co.x) for i,v in enumerate(outside)]
        for v,x in zip(outside,depth):v.co.x=x
    face_uv=bm.loops.layers.uv.active
    deform_layer=bm.verts.layers.deform.verify()
    head_group=obj.vertex_groups["head"].index
    mouth_group=obj.vertex_groups["mouth"].index
    inner,lip_shadow=2,3
    previous=outside
    for phase in (.13,.27,.41,.55,.68,.80,.89,.95,1.0,1.035,1.11,1.25,1.49,1.72):
        row=[]
        for outside_v,theta in zip(outside,adjusted):
            origin=outside_v.co.copy()
            v=bm.verts.new(lip_location(origin,theta,phase,"Basis"))
            spec=len(lip_specs)+1
            lip_specs[spec]=(origin,theta,phase)
            v[patch]=spec
            v[deform_layer][head_group]=1.0
            if phase>.56:v[deform_layer][mouth_group]=1.0
            row.append(v)
        for i in range(len(row)):
            n=(i+1)%len(row)
            f=bm.faces.new([previous[i],previous[n],row[n],row[i]])
            f.material_index=inner if phase>1.034 else (lip_shadow if phase>.95 else 0)
            f.smooth=True
            if face_uv:
                for l in f.loops:
                    l[face_uv].uv=(.5+l.vert.co.y/.32,.5+(l.vert.co.z-.629)/.27)
        previous=row
    final=bm.verts.new((.344,0,.637))
    final[deform_layer][head_group]=1.0
    for i in range(len(previous)):
        f=bm.faces.new([previous[i],previous[(i+1)%len(previous)],final])
        f.material_index=inner;f.smooth=True
    for spatial in loops[1:]:
        middle=sum((v.co.copy() for v in spatial),Vector())/len(spatial)
        center=bm.verts.new(middle)
        center[deform_layer][head_group]=1.0
        for i in range(len(spatial)):
            f=bm.faces.new([spatial[i],spatial[(i+1)%len(spatial)],center])
            f.material_index=inner;f.smooth=True
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.verts.index_update()
    for v in bm.verts:
        old_indices[v.index]=(v[native]-1,v[patch])
    bm.to_mesh(m);bm.free();m.update()

def mouth_position(i,p,name):
    _,spec=old_indices.get(i,(-1,0))
    if spec:
        origin,theta,phase=lip_specs[spec]
        return lip_location(origin,theta,phase,name)
    return p+sculpted_jaw(p,name)

coarse_points,body_samples=fair_mesh(source)
replace_mouth(source)

def smooth_lower_face_normals(obj):
    m=obj.data
    initial=[p.vector.copy() for p in m.corner_normals]
    target=[]; softness=[]
    for v in m.vertices:
        x,y,z=v.co
        radius=((y/.18)**2+((z-.620)/.120)**2)**.5
        softness.append((1-smooth(.63,1.09,radius))*smooth(.315,.384,x))
    field=m.attributes.new("口元のソフトな陰影","FLOAT","POINT")
    field.data.foreach_set("value",softness)
    for loop,normal in zip(m.loops,initial):
        v=m.vertices[loop.vertex_index]
        x,y,z=v.co
        _,tag=old_indices.get(v.index,(-1,0))
        if tag and lip_specs[tag][2]<=1.0:
            phase=lip_specs[tag][2]
            influence=.995*(1-.03*smooth(.89,1.0,phase))
        elif not tag:
            radius=((y/.185)**2+((z-.624)/.150)**2)**.5
            influence=.98*(1-smooth(.77,1.21,radius))*smooth(.295,.357,x)
        else:influence=0.0
        shaped=Vector((1,2*.029*y/.133**2,-.018/.110+2*.012*(z-.631)/.110**2)).normalized()
        target.append(normal.lerp(shaped,influence).normalized())
    m.normals_split_custom_set(target)
    nt=skin.node_tree
    final=next(n for n in nt.nodes if n.type=="MIX_SHADER")
    attr=nt.nodes.new("ShaderNodeAttribute");attr.attribute_name=field.name;attr.location=(-120,-510)
    amount=nt.nodes.new("ShaderNodeMapRange");amount.location=(110,-453)
    amount.inputs["To Min"].default_value=.34;amount.inputs["To Max"].default_value=.31
    nt.links.new(attr.outputs["Fac"],amount.inputs[0]);nt.links.new(amount.outputs[0],final.inputs[0])
smooth_lower_face_normals(source)

def nose_shadow(obj):
    m=obj.data
    weights=[]
    for v in m.vertices:
        x,y,z=v.co
        side=math.exp(-((abs(y)-(.042+.020*(.90-z)/.14))/.032)**2)
        fade=smooth(.758,.797,z)*(1-smooth(.899,.949,z))*smooth(.338,.432,x)
        weights.append(side*fade*.78+.72*math.exp(-((z-.720)/.015)**2-((abs(y)-.013)/.017)**2)*smooth(.37,.45,x))
    attr=m.attributes.new("鼻筋の両脇の影","FLOAT","POINT")
    attr.data.foreach_set("value",weights)
    nt=skin.node_tree
    ramp=next(n for n in nt.nodes if n.type=="VALTORGB")
    emission=next(n for n in nt.nodes if n.type=="EMISSION")
    value=nt.nodes.new("ShaderNodeAttribute");value.attribute_name=attr.name;value.location=(-166,-342)
    mix=nt.nodes.new("ShaderNodeMixRGB");mix.label="鼻の両脇に薄い赤紫の影";mix.location=(52,-145)
    mix.inputs[2].default_value=(*rgb("9F6B80"),1)
    power=nt.nodes.new("ShaderNodeMath");power.operation="MULTIPLY";power.inputs[1].default_value=.72;power.location=(7,-340)
    nt.links.new(value.outputs["Fac"],power.inputs[0]);nt.links.new(power.outputs[0],mix.inputs[0]);nt.links.new(ramp.outputs[0],mix.inputs[1]);nt.links.new(mix.outputs[0],emission.inputs[0])
nose_shadow(source)

# A monotone face-height fit anchored to the crown, eye line, nose, smile and chin of the sketch.
face_knots=[(.39,.39),(.46,.465),(.535,.533),(.62,.615),(.66,.648),(.706,.675),
            (.77,.706),(.82,.750),(.921,.830),(1.044,.980),(1.245,1.222),(1.478,1.478),(1.62,1.62)]
def height_fit(z):
    if z<=face_knots[0][0] or z>=face_knots[-1][0]:return z
    i=next(i for i in range(len(face_knots)-1) if z<=face_knots[i+1][0])
    a,b=face_knots[i:i+2];d=b[0]-a[0];t=(z-a[0])/d
    grad=lambda k:(face_knots[k+1][1]-face_knots[k][1])/(face_knots[k+1][0]-face_knots[k][0])
    slope=grad(i)
    p=grad(max(0,i-1));q=grad(min(len(face_knots)-2,i+1))
    m0=2*p*slope/(p+slope);m1=2*q*slope/(q+slope)
    return (2*t**3-3*t*t+1)*a[1]+(t**3-2*t*t+t)*d*m0+(-2*t**3+3*t*t)*b[1]+(t**3-t*t)*d*m1

def fit_face(p):
    x,y,z=p
    cheek=smooth(.442,.715,z)*(1-.11*smooth(1.19,1.52,z))
    outer=smooth(.04,.238,abs(y))
    y*=1-(.066+.072*outer)*cheek
    zone=smooth(.24,.33,x)*(1-smooth(.076,.188,abs(y)))
    x+=zone*(.024*math.exp(-((z-.503)/.050)**2)-.010*math.exp(-((z-.570)/.034)**2))
    if x>.48 and abs(y)<.05:
        x-=(1-smooth(.0,.038,abs(y)))*.006*math.exp(-((z-.789)/.018)**2)
    return Vector((x,y,height_fit(z)))

original_working_face=[v.co.copy() for v in source.data.vertices]
for v,p in zip(source.data.vertices,original_working_face):
    v.co=fit_face(p)
source.data.update()

lip_mask=source.data.attributes.new("唇の色のなじみ","FLOAT","POINT")
lip_strength=[]
for v in source.data.vertices:
    _,tag=old_indices.get(v.index,(-1,0))
    if not tag:
        lip_strength.append(0.0)
        continue
    _,theta,phase=lip_specs[tag]
    value=(.84 if sin(theta)<0 else .73)*math.exp(-((phase-.934)/.090)**2)*abs(sin(theta))**.40
    lip_strength.append(value)
lip_mask.data.foreach_set("value",lip_strength)
def tint_lip_skin(mat):
    nt=mat.node_tree;bs=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
    emission=next(n for n in nt.nodes if n.type=="EMISSION")
    lip=nt.nodes.new("ShaderNodeAttribute");lip.attribute_name=lip_mask.name;lip.location=(-100,-730)
    for ix,(target,code) in enumerate(((bs.inputs["Base Color"],"B97F8E"),(emission.inputs["Color"],"C58F9A"))):
        previous=target.links[0].from_socket if target.is_linked else None
        mix=nt.nodes.new("ShaderNodeMixRGB");mix.location=(250+ix*18,-260-ix*240);mix.label="上下の唇の淡い赤み"
        mix.inputs[2].default_value=(*rgb(code),1)
        if previous:nt.links.new(previous,mix.inputs[1])
        else:mix.inputs[1].default_value=target.default_value[:]
        nt.links.new(lip.outputs["Fac"],mix.inputs[0]);nt.links.new(mix.outputs[0],target)
tint_lip_skin(skin)

bpy.context.view_layer.update()

original = {g.name: {v.index for v in source.data.vertices if any(k.group == g.index and k.weight > .1 for k in v.groups)}
            for g in source.vertex_groups}
scalp = source.evaluated_get(bpy.context.evaluated_depsgraph_get())
body_tree = BVHTree.FromObject(source, bpy.context.evaluated_depsgraph_get())
scalp_mask_points = [source.data.vertices[i].co.copy() for i in original["hair_mask"]]
assert len(scalp_mask_points) >= 100

def front_depth(y, z):
    hit, _, _, _ = body_tree.ray_cast(Vector((2.5, y, z)), Vector((-1, 0, 0)), 4)
    return hit.x if hit else .23

def from_front(y, z, offset):
    return Vector((front_depth(y, z) + offset, y, z))

def create_mesh(name, verts, faces, coll, materials=(), face_materials=None, uv_coords=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    for m in materials:
        mesh.materials.append(m)
    for p in mesh.polygons:
        p.use_smooth = True
        if face_materials is not None:
            p.material_index = face_materials[p.index]
    if uv_coords is not None:
        uv = mesh.uv_layers.new(name="UV Map")
        for loop in mesh.loops:
            uv.data[loop.index].uv = uv_coords[loop.vertex_index]
    return obj

rig_data = bpy.data.armatures.new("マシュマロ｜変形と表情")
rig = bpy.data.objects.new("マシュマロ｜操作リグ", rig_data)
control_coll.objects.link(rig)
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
rig.show_in_front = True
rig_data.display_type = "STICK"
bpy.ops.object.mode_set(mode="EDIT")
chains = {}

def make_bone(name, a, b, parent=None, deform=True, connect=False, roll_axis=None):
    e = rig_data.edit_bones.new(name)
    e.head = a
    e.tail = b
    e.use_deform = deform
    if parent:
        e.parent = rig_data.edit_bones[parent]
        e.use_connect = connect
    if roll_axis is not None:
        e.align_roll(Vector(roll_axis))
    chains[name] = deform
    return e

finger_routes={
    "Thumb":[(-.167,2.531,-.040),(-.143,2.597,.035),(-.103,2.679,.059),(-.087,2.735,.066)],
    "Index":[(-.157,2.699,-.058),(-.137,2.812,-.056),(-.111,2.880,-.068),(-.092,2.923,-.083)],
    "Middle":[(-.160,2.715,-.121),(-.141,2.831,-.124),(-.113,2.908,-.133),(-.092,2.954,-.146)],
    "Ring":[(-.163,2.708,-.184),(-.148,2.808,-.192),(-.119,2.875,-.208),(-.100,2.913,-.225)],
    "Little":[(-.177,2.682,-.233),(-.160,2.759,-.252),(-.134,2.817,-.269),(-.117,2.850,-.283)],
}

make_bone("Root", (0,0,-2.04), (0,0,-1.78), deform=False)
make_bone("Torso", (0,0,-1.77), (-.035,0,-.85), "Root")
make_bone("Chest", (-.035,0,-.85), (-.085,0,.24), "Torso", connect=True)
make_bone("Neck", (-.085,0,.24), (-.025,0,.53), "Chest", connect=True)
make_bone("Head", (-.025,0,.53), (.025,0,1.28), "Neck", connect=True)
for side, name in [(1, "L"),(-1, "R")]:
    def a(x,y,z): return slim_shoulder((x,side*y,z))
    make_bone(f"UpperArm.{name}", a(-.072,.67,-.065), a(-.111,1.48,-.096), "Chest", roll_axis=(1,0,0))
    make_bone(f"Forearm.{name}", a(-.111,1.48,-.096), a(-.144,2.37,-.132), f"UpperArm.{name}", connect=True, roll_axis=(1,0,0))
    make_bone(f"Hand.{name}", a(-.144,2.37,-.132), a(-.191,2.69,-.17), f"Forearm.{name}", connect=True, roll_axis=(1,0,0))
    for finger,route in finger_routes.items():
        first=f"{finger}.01.{name}"
        last=f"{finger}.02.{name}"
        make_bone(first,a(*route[0]),a(*route[1]),f"Hand.{name}",roll_axis=(1,0,0))
        make_bone(last,a(*route[1]),a(*route[-1]),first,connect=True,roll_axis=(1,0,0))
    make_bone(f"Eye.{name}", a(.4,.164,.822), a(.57,.164,.822), "Head")
    make_bone(f"Brow.{name}", a(.405,.164,.932), a(.55,.164,.932), "Head")
    make_bone(f"Hair.{name}", a(.00,.24,1.19), a(.012,.46,.72), "Head")
make_bone("Hair.Back", (-.15,0,1.20), (-.38,0,.71), "Head")
make_bone("Halo", (-.045,.075,1.47), (-.07,.09,1.79), "Head")
make_bone("Marshmallows", (.04,.52,1.92), (.04,.52,2.115), "Head", deform=False)
make_bone("Face controls", (.12,.74,1.18), (.12,.74,1.38), "Head", deform=False)
make_bone("Hair controls", (.12,-.74,1.18), (.12,-.74,1.38), "Head", deform=False)
bpy.ops.object.mode_set(mode="OBJECT")

collections = {name: rig_data.collections.new(name) for name in ("身体", "顔", "髪", "アクセサリー","指")}
for bone in rig_data.bones:
    name = bone.name
    if name.startswith(("Eye.", "Brow.")) or name == "Face controls":
        cat = "顔"
    elif name.startswith("Hair"):
        cat = "髪"
    elif name in ("Halo","Marshmallows"):
        cat = "アクセサリー"
    elif name.split(".")[0] in finger_routes:
        cat="指"
    else:
        cat = "身体"
    collections[cat].assign(bone)
    bone.color.palette = {"身体": "THEME04", "顔": "THEME02", "髪": "THEME03", "アクセサリー": "THEME09","指":"THEME05"}[cat]

def custom_control(bone_name, prop, default, minimum=0.0, maximum=1.0, description=""):
    p = rig.pose.bones[bone_name]
    p[prop] = float(default)
    p.id_properties_ui(prop).update(min=minimum, max=maximum, soft_min=minimum, soft_max=maximum,
                                  default=float(default), description=description)

for k, note in (
    ("Jaw Open","唇を開け、下顎を下げる"), ("A","あ"), ("I","い"), ("U","う"),
    ("E","え"), ("O","お"), ("M","唇を閉じる"), ("Blink L","左まぶた"), ("Blink R","右まぶた")
):
    custom_control("Face controls", k, 0, description=note)
custom_control("Hair controls", "Length", .10, description="根元を固定して毛先を伸ばす")
custom_control("Hair controls", "Sway", .0, description="髪束ごとの揺れの強さ")
custom_control("Face controls", "Gaze X", .0, -1, 1, description="左右の瞳を水平に動かす")
custom_control("Face controls", "Gaze Y", .0, -1, 1, description="左右の瞳を上下に動かす")
custom_control("Halo", "Visible", 1, description="0で天使の輪を隠す")
custom_control("Marshmallows","Visible",1,description="浮遊するマシュマロと飛ぶ黒い液体の表示")
custom_control("Marshmallows","Float Motion",1,description="浮遊と周回の強さ")
custom_control("Chest", "Cloth Sway", .0, description="フード・袖・裾・ひもの揺れの強さ")

for feature in ["Smile","Frown","Squint","Wide","Brow Up","Brow Sad","Brow In"]:
    for side in ("L","R"):
        custom_control("Face controls",feature+" "+side,0)
custom_control("Face controls","Blush",0)
def prop_path(bone, prop):
    return rig.pose.bones[bone].path_from_id(f'["{prop}"]')

def set_driver(owner, path, controller, prop, expression="value", index=None):
    fc = owner.driver_add(path) if index is None else owner.driver_add(path, index)
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "value"
    var.type = "SINGLE_PROP"
    var.targets[0].id = rig
    var.targets[0].data_path = prop_path(controller, prop)
    drv.expression = expression

def deform(obj, assignments):
    pools = {}
    if isinstance(assignments, str):
        assignments = [{assignments: 1}] * len(obj.data.vertices)
    for i, weights in enumerate(assignments):
        total = sum(weights.values())
        for name, weight in weights.items():
            if weight < 1e-5:
                continue
            if name not in pools:
                pools[name] = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
            pools[name].add([i], weight / total, "REPLACE")
    obj.parent = rig
    m = obj.modifiers.new("操作リグ", "ARMATURE")
    m.object = rig
    m.use_deform_preserve_volume = True
    return m

weights = []
for vert in source.data.vertices:
    i = vert.index
    x, y, z = vert.co
    a = abs(y)
    side = "L" if y >= 0 else "R"
    arm = smooth(.55,.99,a) if i in original["arm"] or a > .49 else 0
    upper_body = smooth(-1.12,-.48,z)
    neck = smooth(.10,.39,z)
    head = smooth(.34,.57,z)
    if i in original["head"]:
        head = max(head, smooth(.41,.52,z))
    wt = {"Torso": (1-arm)*(1-neck)*(1-upper_body), "Chest": (1-arm)*(1-neck)*upper_body,
          "Neck": (1-arm)*neck*(1-head), "Head": (1-arm)*head}
    if arm:
        elbow = smooth(1.27,1.83,a) if i in original["down_arm"] else smooth(1.32,1.79,a)
        wrist = smooth(2.21,2.59,a) if i in original["hand"] else smooth(2.28,2.62,a)
        wt.update({f"UpperArm.{side}":arm*(1-elbow),
                   f"Forearm.{side}":arm*elbow*(1-wrist),
                   f"Hand.{side}":arm*wrist})
    weights.append(wt)
deform(source, weights)

shapes = ["Jaw Open", "A", "I", "U", "E", "O", "M"]
def closed_driver(key):
    driver=key.driver_add("value").driver
    for ident, prop in [("m","M"),("jaw","Jaw Open"),("a","A"),("i","I"),("u","U"),("e","E"),("o","O")]:
        var=driver.variables.new(); var.name=ident; var.type="SINGLE_PROP"
        var.targets[0].id=rig; var.targets[0].data_path=prop_path("Face controls",prop)
    driver.expression="m"

def driven_keys(obj, names, point_fn, bone_name, prop_fn=lambda k:k):
    obj.shape_key_add(name="Basis", from_mix=False)
    for name in names:
        key = obj.shape_key_add(name=name, from_mix=False)
        key.slider_min = 0
        key.slider_max = 1
        for i,v in enumerate(obj.data.vertices):
            key.data[i].co = point_fn(i, v.co, name)
        if name=="M":
            closed_driver(key)
        else:
            set_driver(key, "value", bone_name, prop_fn(name))
    return obj.data.shape_keys

def sway(obj, offsets, controller, prop, period, phase):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis",from_mix=False)
    key=obj.shape_key_add(name="Sway",from_mix=False)
    key.slider_min=-1;key.slider_max=1
    for i,offset in enumerate(offsets):
        key.data[i].co=obj.data.vertices[i].co+offset
    set_driver(key,"value",controller,prop,f"value * sin(frame * {period:.4f} + {phase:.4f})")

def lined_mouth(i,p,name):
    return fit_face(mouth_position(i,original_working_face[i],name))
mouth_group=source.vertex_groups["mouth"]
for v in source.data.vertices:
    amount=max((lined_mouth(v.index,v.co,k)-v.co).length for k in shapes)
    if amount>.003:
        mouth_group.add([v.index],min(1,amount/.066),"REPLACE")
driven_keys(source,shapes,lined_mouth,"Face controls")

def aa(a, b, values):
    t = np.clip((values-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def ell(x, y, cx, cy, rx, ry):
    return 1-aa(.85,1.07,((x-cx)/rx)**2+((y-cy)/ry)**2)

def texture(name, brow=False, closed=False, component="base"):
    n = 384
    x,y = np.meshgrid(np.linspace(-1,1,n,dtype=np.float32), np.linspace(-1,1,n,dtype=np.float32))
    acc = np.zeros((n,n,4), dtype=np.float32)
    def paint(color, mask):
        mask = np.clip(mask,0,1).astype(np.float32)
        c = np.array(rgb(color) if isinstance(color,str) else color,dtype=np.float32)
        acc[:,:,:3] = acc[:,:,:3]*(1-mask[...,None]) + c*mask[...,None]
        acc[:,:,3] = acc[:,:,3]*(1-mask) + mask
    if component=="iris":
        ix=x+.018
        iris=(abs(ix/.423)**2.32+abs((y-.005)/.535)**2.45)**(1/2.39)
        rim=1-aa(.95,1.01,iris)
        paint("534954",rim)
        rays=.028*np.sin(31*np.arctan2(y+.035,ix)+7*iris)+.027*np.sin(47*np.arctan2(y+.08,ix))
        veil=.16*np.sin(13*x+7*y)*np.cos(10*y-8*x)+.09*np.sin(19*x-17*y)
        glow=np.clip(.83*(1-aa(-.42,.65,y))+rays+veil,0,1)
        black,light=np.array(rgb("726675")),np.array(rgb("CDC4CC"))
        paint(black+(light-black)*glow[...,None],rim*(1-aa(.77,.96,iris)))
        paint("504751",rim*ell(x,y,-.012,.072,.175,.278)*.57)
        paint("CBC3CA",rim*ell(x,y,-.16,.255,.22,.131)*.43)
        paint("DBCED9",rim*ell(x,y,.15,-.278,.16,.085)*.52)
        paint("FFFAF4",rim*ell(x,y,-.176,.203,.069,.068)*.92)
        paint("FFF6EC",rim*ell(x,y,.193,-.219,.030,.039)*.84)
    elif component=="aperture":
        q=np.clip((x-.025)/.85,-1,1)
        bow=np.sqrt(np.maximum(0,1-q*q))
        top=.58*bow+.046*x-.068
        low=-.49*bow+.040*x+.050
        paint("FFFFFF",aa(-.027,.012,y-low)*aa(-.024,.015,top-y)*aa(0,.065,1-abs(q)))
    elif closed:
        top=-.085+.47*(1-np.clip(x*x,0,1))+.074*x
        line=(1-aa(.16,.26,abs(y-top)))*aa(-.90,-.70,x)*(1-aa(.78,.95,x))
        paint("251C2C",line)
    elif brow:
        q = np.clip((x+.85)/1.67,0,1)
        middle = -.17 + .37*np.sin(q*pi*.89) - .09*q
        thick = .064 + .16*np.maximum(0,np.sin(pi*q))**.72
        a = (1-aa(thick*.8, thick, abs(y-middle)))*aa(-.89,-.65,x)*(1-aa(.67,.91,x))
        paint("90798F",a*.94)
        paint("F8ECE9",a*(.54+.42*aa(-.28,.13,y)))
    else:
        q = np.clip((x-.025)/.87,-1,1)
        bow = np.sqrt(np.maximum(0,1-q*q))
        top = .58*bow+.046*x-.015
        low = -.49*bow+.040*x+.023
        shape = aa(-.022,.020,y-low)*aa(-.020,.018,top-y)*aa(0,.04,1-abs(q))
        pocket=(1-aa(.40,1.05,((x-.09)/.80)**2+((y-(low-.145))/.175)**2))*(1-aa(.018,.17,y-low))
        paint("846C86",pocket*.19)
        paint("AD8898",pocket*.10)
        paint("FFF1E8",shape)
        paint("A78592",shape*(aa(.07,.51,y)*.78 + (1-aa(.0,.11,y-low))*.23))
        top_width = .075+.086*aa(.03,.83,x)+.025*bow
        lash = (1-aa(top_width*.75,top_width,abs(y-top+.012)))*aa(-.89,-.74,x)*(1-aa(.82,.94,x))
        paint("251C2C",lash)
        wing_top = .255+.36*np.clip((x-.62)/.37,0,1)
        wing_width = np.maximum(0,.182*(1-(x-.66)/.36))
        wing = (1-aa(wing_width*.72,wing_width+.006,abs(y-wing_top)))*aa(.59,.71,x)*(1-aa(.955,1,x))
        paint("251C2C",wing)
        secondary=(1-aa(.025,.048,abs(y-(.105+.38*(x-.74)))))*aa(.70,.82,x)*(1-aa(.91,1.,x))
        paint("302536",secondary)
        crease=(1-aa(.012,.027,abs(y-(low-.161+.066*x))))*aa(-.28,-.15,x)*(1-aa(.46,.74,x))
        paint("915F79",crease*.32)
        under = (1-aa(.042,.066,abs(y-low+.012)))*aa(-.55,-.39,x)*(1-aa(.74,.87,x))
        paint("675060",under*.36)
    a = acc[:,:,3]
    np.divide(acc[:,:,:3],a[...,None],out=acc[:,:,:3],where=a[...,None]>1e-6)
    image = bpy.data.images.new(name,n,n,alpha=True,float_buffer=False)
    image.alpha_mode="STRAIGHT"
    image.colorspace_settings.name="sRGB"
    image.pixels.foreach_set(acc.ravel())
    image.update()
    image.pack()
    return image

def decal_material(name, image):
    m, bs = surface(name, "736276", .5, spec=.13)
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.label = "差し替え用 ｜ " + image.name
    tex.extension = "CLIP"
    tex.location = (-350,140)
    m.node_tree.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
    m.node_tree.links.new(tex.outputs["Color"],bs.inputs["Emission Color"])
    m.node_tree.links.new(tex.outputs["Alpha"],bs.inputs["Alpha"])
    bs.inputs["Emission Strength"].default_value = .11
    m.surface_render_method = "DITHERED"
    return m

eye_material = decal_material("目｜白目と上下のまつげ", texture("白目とまつげ RGBA"))
brow_material = decal_material("眉｜手描き風テクスチャ", texture("まゆげ RGBA",brow=True))
closed_eye=texture("閉じたまぶた RGBA",closed=True)
iris_image=texture("仮の瞳 RGBA",component="iris")
aperture_image=texture("目の開口マスク RGBA",component="aperture")
for side,suffix in [(1,"L"),(-1,"R")]:
    side_eye=eye_material.copy()
    side_eye.name=f"目のテクスチャ・まばたき.{suffix}"
    side_eye.surface_render_method="BLENDED"
    nt=side_eye.node_tree
    installed=next(n for n in nt.nodes if n.type=="TEX_IMAGE")
    bs=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
    closed=nt.nodes.new("ShaderNodeTexImage");closed.image=closed_eye;closed.extension="CLIP";closed.label="差し替え用 ｜閉じまぶた";closed.location=(-355,-392)
    uv_node=nt.nodes.new("ShaderNodeUVMap");uv_node.uv_map="UV Map";uv_node.location=(-1190,190)
    vector=nt.nodes.new("ShaderNodeCombineXYZ");vector.location=(-1190,-20)
    set_driver(vector.inputs["X"],"default_value","Face controls","Gaze X",f"value * {side*.127}")
    set_driver(vector.inputs["Y"],"default_value","Face controls","Gaze Y","value * 0.083")
    shift=nt.nodes.new("ShaderNodeVectorMath");shift.operation="SUBTRACT";shift.location=(-970,160)
    nt.links.new(uv_node.outputs[0],shift.inputs[0]);nt.links.new(vector.outputs[0],shift.inputs[1])
    iris_node=nt.nodes.new("ShaderNodeTexImage");iris_node.image=iris_image;iris_node.extension="CLIP";iris_node.label="差し替え用 ｜仮の瞳";iris_node.location=(-740,150)
    nt.links.new(shift.outputs[0],iris_node.inputs["Vector"])
    aperture=nt.nodes.new("ShaderNodeTexImage");aperture.image=aperture_image;aperture.extension="CLIP";aperture.label="瞳を白目の範囲内に収める";aperture.location=(-740,-100)
    clip=nt.nodes.new("ShaderNodeMath");clip.operation="MULTIPLY";clip.location=(-505,-82)
    nt.links.new(iris_node.outputs["Alpha"],clip.inputs[0]);nt.links.new(aperture.outputs["Alpha"],clip.inputs[1])
    layer=nt.nodes.new("ShaderNodeMixRGB");layer.location=(-275,179)
    installed.location=(-740,415)
    nt.links.new(clip.outputs[0],layer.inputs[0]);nt.links.new(installed.outputs["Color"],layer.inputs[1]);nt.links.new(iris_node.outputs["Color"],layer.inputs[2])
    value=nt.nodes.new("ShaderNodeValue");value.label="まばたき";value.location=(-555,-163)
    set_driver(value.outputs[0],"default_value","Face controls",f"Blink {suffix}","min(1,max(0,(value-.70)*3.334))")
    color_mix=nt.nodes.new("ShaderNodeMixRGB");color_mix.location=(-80,160)
    for out,inp in [(value.outputs[0],color_mix.inputs[0]),(layer.outputs[0],color_mix.inputs[1]),(closed.outputs["Color"],color_mix.inputs[2])]:
        nt.links.new(out,inp)
    mask_mix=nt.nodes.new("ShaderNodeMix");mask_mix.data_type="FLOAT";mask_mix.location=(-80,-150)
    for out,inp in [(value.outputs[0],mask_mix.inputs[0]),(installed.outputs["Alpha"],mask_mix.inputs[2]),(closed.outputs["Alpha"],mask_mix.inputs[3])]:
        nt.links.new(out,inp)
    nt.links.new(color_mix.outputs[0],bs.inputs["Base Color"])
    nt.links.new(color_mix.outputs[0],bs.inputs["Emission Color"])
    nt.links.new(mask_mix.outputs[0],bs.inputs["Alpha"])
    def patch(z0, width, height, mat, label, bone, is_eye):
        verts, uv, quads = [], [], []
        nx=36; ny=28
        for j in range(ny+1):
            t=j/ny
            for i in range(nx+1):
                s=i/nx
                y=side*(.164+width*(s-.5))
                z=z0+height*(t-.5)
                verts.append(from_front(y,z,.011 if is_eye else .012))
                uv.append((s,t))
                if i and j:
                    vi=len(verts)-1
                    quad=(vi-nx-2,vi-nx-1,vi,vi-1)
                    quads.append(quad if side>0 else quad[::-1])
        obj=create_mesh(f"{label}.{suffix}",verts,quads,face_coll,[mat],uv_coords=uv)
        if is_eye:
            def closed(i,p,name):
                f=(abs(p.y)-.164)/.11
                if name.startswith("Blink"):z=z0+(p.z-z0)*.32-.011+.016*(1-f*f)
                elif name.startswith("Wide"):z=z0+(p.z-z0)*1.25+.008
                else:z=z0+(p.z-z0)*.50-.003+.012*f
                return from_front(p.y,z,.012)
            driven_keys(obj,[f"{s} {suffix}" for s in ("Blink","Wide","Squint")],closed,"Face controls")
        else:
            def eyebrow(i,p,name):
                u=(abs(p.y)-.164)/.108
                dz=.044 if "Up" in name else (.033-.051*u if "Sad" in name else -.014+.055*u)
                return from_front(p.y,p.z+dz,.014)
            driven_keys(obj,[f"Brow {s} {suffix}" for s in ("Up","Sad","In")],eyebrow,"Face controls")
        deform(obj, bone)
        return obj
    patch(.822,.220,.227,side_eye,"目のメッシュ",f"Eye.{suffix}",True)
    patch(.911,.207,.084,brow_material,"眉のメッシュ",f"Brow.{suffix}",False)

# The black trail follows the moving right corner, and stops at the chin.
liquid_verts=[];liquid_faces=[];liquid_uv=[];liquid_ts=[]
corner=fit_face(mouth_rim(-.08,"Basis"))
for j in range(25):
    t=j/24
    z=corner.z-.130*t
    y=corner.y-.020+.003*sin(t*pi)-.008*smooth(.63,1,t)
    half=.0087*(1-.56*t)+.0010*math.exp(-((t-.81)/.26)**2)
    for q in np.linspace(-1,1,5):
        p=from_front(y+q*half,z,.008+.0035*(1-q*q))
        if j<=3:p.x=max(p.x,corner.x+.011)
        liquid_verts.append(p)
        liquid_uv.append(((q+1)/2,1-t));liquid_ts.append(t)
    if j:
        for i in range(4):
            o=j*5+i
            liquid_faces.append((o-5,o,o+1,o-4))
liquid=create_mesh("口から連続して流れる黒い液体",liquid_verts,liquid_faces,face_coll,[liquid_mat],uv_coords=liquid_uv)
def trail_position(i,p,name):
    t=liquid_ts[i]
    follow=1-.32*smooth(.16,.88,t)
    delta=fit_face(mouth_rim(-.08,name))-corner
    y=p.y+delta.y*follow
    z=p.z+delta.z*(1-t)+sculpted_jaw(p,name).z*t
    depth=front_depth(y,z)
    return Vector((max(p.x+delta.x*(1-t),depth+.008) if t>.18 else max(p.x+delta.x,fit_face(mouth_rim(-.08,name)).x+.009),y,z))
driven_keys(liquid,shapes,trail_position,"Face controls")
deform(liquid,"Head")
for side,label in [(1,"L"),(-1,"R")]:
    for feature,vertical in (("Smile",.019),("Frown",-.025)):
        for target in (source,liquid):
            key=target.shape_key_add(name=feature+" "+label,from_mix=False)
            for i,v in enumerate(target.data.vertices):
                x,y,z=v.co
                if target==source:
                    amp=smooth(.000,.114,side*y)*(1-smooth(.111,.185,side*y))*smooth(.28,.372,x)
                    _,tag=old_indices.get(i,(-1,0))
                    if tag:
                        _,th,ph=lip_specs[tag]
                        amp=amp*(1-smooth(.22,.86,ph))+max(0,side*cos(th))**2*smooth(.22,.86,ph)
                    amp*=1-smooth(.030,.091,abs(z-.630))
                else:
                    amp=(1-smooth(.14,.91,liquid_ts[i])) if side==1 else 0
                if amp:
                    key.data[i].co+=Vector((-.001,side*(.006 if vertical>0 else -.004),vertical))*amp
            set_driver(key,"value","Face controls",key.name)
nt=skin.node_tree
cheeks=source.data.attributes.new("頬の血色","FLOAT","POINT")
cheeks.data.foreach_set("value",[float(math.exp(-((abs(v.co.y)-.202)/.074)**2-((v.co.z-.707)/.041)**2)*smooth(.20,.30,v.co.x)) for v in source.data.vertices])
mask=nt.nodes.new("ShaderNodeAttribute");mask.attribute_name=cheeks.name
factor=nt.nodes.new("ShaderNodeMath");factor.operation="MULTIPLY"
nt.links.new(mask.outputs["Fac"],factor.inputs[0])
set_driver(factor.inputs[1],"default_value","Face controls","Blush",".12+.61*value")
for node in list(nt.nodes):
    if node.type not in ("EMISSION","BSDF_PRINCIPLED"):continue
    base=node.inputs["Color" if node.type=="EMISSION" else "Base Color"]
    tint=nt.nodes.new("ShaderNodeMixRGB")
    tint.inputs[2].default_value=(*rgb("ED8A99"),1)
    nt.links.new(base.links[0].from_socket,tint.inputs[1])
    nt.links.new(factor.outputs[0],tint.inputs[0]);nt.links.new(tint.outputs[0],base)
# Re-project the trail onto each actual posed lip, including the narrow U/O shapes.
m=source.data
tris=[tuple(t.vertices) for t in m.loop_triangles]
for key in liquid.data.shape_keys.key_blocks:
    sk=m.shape_keys.key_blocks[key.name]
    tree=BVHTree.FromPolygons([v.co for v in sk.data],tris,all_triangles=True)
    for i,v in enumerate(key.data):
        p=v.co
        h=tree.ray_cast((1,p.y,p.z),(-1,0,0))[0]
        if h:
            p.x=max(h.x+.011+.002*(1-(i%5-2)**2/4),p.x)
        if i<5:p.z+=.002
        if i//5<=9:
            p.x=max(p.x,.468-.024*(p.y/.121)**2+.009-.016*(i//5)/9)
nt=liquid_mat.node_tree
uv=nt.nodes.new("ShaderNodeUVMap");uv.uv_map="UV Map";uv.location=(-930,30)
travel=nt.nodes.new("ShaderNodeCombineXYZ");travel.location=(-920,-133)
travel.inputs["Y"].driver_add("default_value").driver.expression="frame * 0.031"
shift=nt.nodes.new("ShaderNodeVectorMath");shift.operation="ADD";shift.location=(-710,30)
axis=nt.nodes.new("ShaderNodeVectorMath");axis.operation="MULTIPLY";axis.inputs[1].default_value=(10,2.3,1);axis.location=(-510,30)
noise=nt.nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=1.6;noise.location=(-310,30)
trail=nt.nodes.new("ShaderNodeMapRange");trail.location=(-80,30)
trail.inputs["To Min"].default_value=.18;trail.inputs["To Max"].default_value=.33
for a,b in [(uv.outputs[0],shift.inputs[0]),(travel.outputs[0],shift.inputs[1]),(shift.outputs[0],axis.inputs[0]),
            (axis.outputs[0],noise.inputs["Vector"]),(noise.outputs["Fac"],trail.inputs[0]),(trail.outputs[0],liquid_bs.inputs["Roughness"])]:
    nt.links.new(a,b)

rng=random.Random(814)
center=Vector((.006,0,1.064))

def radial(phi,theta):
    return Vector((cos(phi)*sin(theta),sin(phi)*sin(theta),cos(theta)))

def on_scalp(phi,theta,offset=0):
    vec=radial(phi,theta)
    hit,_,_,_=body_tree.ray_cast(center,vec,.94)
    pos=hit if hit else center+vec*.39
    return pos+vec*offset

def root_on_mask(phi,theta,offset):
    p=on_scalp(phi,theta,offset)
    nearest=min(scalp_mask_points,key=lambda k:(k-p).length_squared)
    if (nearest-p).length>.205:
        toward=(nearest-center).normalized()
        hit,_,_,_=body_tree.ray_cast(center,toward,.94)
        if hit:
            p=hit+toward*offset
    return p

def hair_shader(name, palette, rough):
    m, bs=surface(name,palette[1],rough,spec=.34)
    n=m.node_tree.nodes; links=m.node_tree.links
    uv=n.new("ShaderNodeUVMap"); uv.uv_map="UV Map"; uv.location=(-700,100)
    mul=n.new("ShaderNodeVectorMath"); mul.operation="MULTIPLY"; mul.inputs[1].default_value=(6,114,1); mul.location=(-494,100)
    noise=n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value=1.0; noise.inputs["Detail"].default_value=2.3
    noise.location=(-287,100)
    ramp=n.new("ShaderNodeValToRGB"); ramp.location=(-64,192)
    elements=ramp.color_ramp.elements
    elements[0].position=.15; elements[0].color=(*rgb(palette[0]),1)
    elements[1].position=.85; elements[1].color=(*rgb(palette[2]),1)
    elements.new(.52).color=(*rgb(palette[1]),1)
    links.new(uv.outputs["UV"],mul.inputs[0]); links.new(mul.outputs[0],noise.inputs["Vector"])
    links.new(noise.outputs["Fac"],ramp.inputs["Fac"])
    separate=n.new("ShaderNodeSeparateXYZ");separate.location=(-499,-145)
    length=n.new("ShaderNodeValToRGB");length.label="白い毛髪｜根元と毛先だけを少し濃く";length.location=(-276,-161)
    length.color_ramp.interpolation="B_SPLINE"
    parts=length.color_ramp.elements
    parts[0].color=(*rgb("BBB1BE"),1);parts[1].color=(*rgb("C3B6C0"),1)
    for at,color in [(.15,"D7CDD6"),(.34,"F5EFF0"),(.69,"EEE5E9"),(.89,"DACFD7")]:
        parts.new(at).color=(*rgb(color),1)
    mix=n.new("ShaderNodeMixRGB");mix.blend_type="MULTIPLY";mix.inputs[0].default_value=.30;mix.location=(162,258)
    links.new(uv.outputs["UV"],separate.inputs[0]);links.new(separate.outputs[0],length.inputs["Fac"])
    links.new(length.outputs["Color"],mix.inputs[1]);links.new(ramp.outputs["Color"],mix.inputs[2]);links.new(mix.outputs[0],bs.inputs["Base Color"])
    bs.inputs["Anisotropic"].default_value=.44
    bs.inputs["Sheen Weight"].default_value=.12
    tangent=n.new("ShaderNodeTangent"); tangent.direction_type="UV_MAP"; tangent.uv_map="UV Map"; tangent.location=(-45,-123)
    links.new(tangent.outputs[0],bs.inputs["Tangent"])
    return m

hair_mats=[
  hair_shader("髪｜白いベース",["C1B7C3","F0E8EB","FFFFFF"],.54),
  hair_shader("髪束｜白灰の細い影",["CAC0CA","E8E0E7","F8F0F2"],.52),
  hair_shader("髪束｜白に近い毛先",["D5C9D2","F4EDF1","FFFFFF"],.55)
]
cap_mat=hair_shader("分け目｜髪の根元",["BCB1BE","D5CBD6","EDE1E9"],.66)
fiber_mats=[surface("毛筋｜白灰", "BDAFBA", .57)[0],
            surface("毛筋｜白い毛", "D3C6CF", .56)[0],
            surface("毛筋｜光が当たる側", "E7DCE2", .56)[0]]
cv=[]; cf=[]; cuv=[]
rows=20; cols=64
for j in range(rows+1):
    t=j/rows
    for i in range(cols+1):
        phi=-pi+2*pi*i/cols
        side=smooth(.26,1.68,abs(phi))
        limit=1.22+.95*side+.045*sin(5*phi)
        theta=.018+t*limit
        cv.append(on_scalp(phi,theta,.008+.016*sin(t*pi)**.52))
        cuv.append((t,i/cols))
        if i and j:
            a=len(cv)-1
            cf.append((a-cols-2,a-cols-1,a,a-1))
cap=create_mesh("地肌に沿う髪の土台",cv,cf,hair_coll,[cap_mat],uv_coords=cuv)
deform(cap,"Head")

def catmull(points,t):
    k=min(len(points)-2,int(t*(len(points)-1)))
    u=t*(len(points)-1)-k
    a,b,c,d=points[max(k-1,0)],points[k],points[k+1],points[min(k+2,len(points)-1)]
    return .5*((2*b)+(-a+c)*u+(2*a-5*b+4*c-d)*u*u+(-a+3*b-3*c+d)*u*u*u)

locks=[]
for j in range(26):
    phi=radians(49+j*(262/25))
    jitter=rng.uniform(-.044,.044)
    root=root_on_mask(phi-.21,.22+.22*rng.random(),.022)
    mid=on_scalp(phi-.14,.95+rng.random()*.12,.059+jitter*.1)
    temple=on_scalp(phi-.045,1.50,.074+jitter*.24)
    low=on_scalp(phi+.023,1.93,.073)
    is_temporal=abs(sin(phi))>.87
    tip=Vector((low.x+.015*cos(phi)+(.020 if is_temporal else -.029),
                low.y+(.021 if is_temporal else .015)*sin(phi), .578+jitter+(.036 if j%2 else -.015)))
    if 4<=j<=21:
        tip+=Vector((.035,-.13*tip.y,-.142))
    bone="Hair.Back" if cos(phi)<-.54 else ("Hair.L" if sin(phi)>0 else "Hair.R")
    locks.append(([root,mid,temple,low,tip],(.114 if j%2==0 else .099)+rng.random()*.024,
                  .026,bone,.59+rng.random()*.23,j%3,False))

# Front silhouette traced from the lower-left face: a long central sweep over the bridge and two offset flanks.
def front_lock(idx,root_y,root_theta,guides,width,depth):
    phi=math.atan2(root_y,.31)
    root=root_on_mask(phi,root_theta*.64,.027)
    path=[root,*[from_front(y,z,xoff) for y,z,xoff in guides]]
    bone="Hair.L" if guides[-1][0]>=0 else "Hair.R"
    locks.append((path,width,depth,bone,.09 if abs(guides[-1][0])<.26 else .23,idx%3,True))
front_lock(0,-.210,.42,[(-.248,1.285,.066),(-.302,1.095,.061),(-.328,.889,.044),(-.365,.715,.035)],.064,.024)
front_lock(1,-.149,.36,[(-.180,1.273,.061),(-.216,1.085,.048),(-.247,.930,.049),(-.262,.822,.046)],.065,.025)
front_lock(2,-.104,.29,[(-.134,1.270,.085),(-.170,1.071,.065),(-.197,1.005,.048),(-.198,.949,.050)],.048,.022)
front_lock(3,-.018,.22,[(-.068,1.298,.085),(-.090,1.095,.094),(-.041,.928,.083),(.050,.791,.061)],.104,.032)
front_lock(4,.051,.30,[(.101,1.285,.081),(.084,1.119,.095),(.068,.942,.074),(.034,.817,.064)],.086,.026)
front_lock(5,.120,.38,[(.193,1.286,.072),(.235,1.102,.072),(.282,.938,.062),(.278,.773,.054)],.082,.029)
front_lock(6,.209,.44,[(.275,1.262,.071),(.315,1.099,.060),(.345,.909,.051),(.370,.699,.040)],.066,.025)
front_lock(7,-.018,.37,[(-.111,1.056,.097),(-.051,.902,.097),(.042,.813,.069)],.024,.010)

for j in range(11):
    phi=radians(72+j*215/10+rng.uniform(-4,4))
    root=root_on_mask(phi-.21,.67+rng.random()*.29,.028)
    mid=on_scalp(phi-.08,1.31,.076)
    bend=on_scalp(phi,1.83,.087)
    radius=Vector((cos(phi),sin(phi),0))
    kick=rng.uniform(.011,.034)
    terminal=bend+radius*kick+Vector((-.006,.024*sin(j),-.331-rng.uniform(-.053,.075)))
    bone="Hair.Back" if cos(phi)<-.55 else ("Hair.L" if sin(phi)>0 else "Hair.R")
    near=terminal.lerp(bend,.25)+radius*.021
    locks.append(([root,mid,bend,near,terminal],rng.uniform(.045,.068),rng.uniform(.014,.024),bone,.49,j%3,False))
# Feathered nape under the top layer, with right and left locks curving inward.
for j in range(15):
    phi=radians(109+10.2*j)
    root=on_scalp(phi,.83,.012)
    arch=on_scalp(phi,1.57,.021)
    bottom=on_scalp(phi,1.92,.024)
    tip=Vector((bottom.x+.076,bottom.y*.89,.36+.043*sin(j*2.27)))
    mid=bottom.lerp(tip,.60)
    mid.y*=1.05
    locks.append(([root,arch,bottom,mid,tip],.097,.018,"Hair.Back",.28,j%3,False))
ahoge=[root_on_mask(-.55,.20,.036),Vector((.063,-.125,1.515)),
       Vector((.048,-.198,1.555)),Vector((.091,-.149,1.592)),
       Vector((.166,-.025,1.612)),Vector((.244,.123,1.589)),
       Vector((.290,.196,1.558)),Vector((.265,.139,1.535))]
locks.append((ahoge,.047,.018,"Hair.L",.065,1,True))

def profile(t,width):
    return width*(.19+.87*sin(pi*t**.84)**.65)*(1-smooth(.68,1,t)*.954)

def section(spec,t):
    path,width,depth,bone,length,mat,front=spec
    p=catmull(path,t)
    if not front:
        nape=(1-smooth(-.265,.023,p.x))*(1-smooth(.40,.78,p.z))
        p.x+=.086*nape
        p.y*=1-.067*nape
        p.z+=.116*nape
    tangent=(catmull(path,min(1,t+.009))-catmull(path,max(0,t-.009))).normalized()
    outward=Vector((.95,.58*p.y,0)) if front else Vector((p.x-center.x,p.y,.08))
    side=tangent.cross(outward).normalized()
    normal=side.cross(tangent).normalized()
    narrow=profile(t,width)
    lift=depth*(.27+.73*sin(pi*t)**.63)*(1-smooth(.79,1,t)*.88)
    delta=Vector((-.20*length if not front else .05*length, .31*p.y*length,-length))*smooth(.30,1.0,t)
    return p,side,normal,narrow,lift,delta

lock_meshes=[];fiber_meshes=[]
sections={n:collection(n,hair_coll) for n in ("前髪","左側の髪","右側の髪","後ろ髪・襟足","はね毛")}
def bundle_names(index,spec):
    if index==len(locks)-1:part="はね毛"
    elif spec[6] and abs(spec[0][-1].y)<.329:part="前髪"
    elif spec[3]=="Hair.Back":part="後ろ髪・襟足"
    else:part="左側の髪" if spec[3]=="Hair.L" else "右側の髪"
    return part, f"{part} {index+1:02d}"

for spec_index,spec in enumerate(locks):
    lv=[]; lf=[]; lu=[]; lm=[]; lg=[]; ld=[]; ls=[]
    segments=32; ring=14
    for j in range(segments+1):
        t=j/segments
        p,s,n,w,h,d=section(spec,t)
        for i in range(ring+1):
            angle=i/ring*2*pi
            lv.append(p+s*w*cos(angle)+n*h*sin(angle))
            lu.append((t,i/ring))
            lg.append({"Head":1-smooth(.15,.88,t)*.72,spec[3]:smooth(.15,.88,t)*.72})
            ld.append(d)
            ls.append(s*.026*smooth(.21,1,t)+n*.014*smooth(.26,1,t))
            if j and i:
                a=len(lv)-1
                lf.append((a-ring-2,a-ring-1,a,a-1));lm.append(spec[5])
    section_name,bundle=bundle_names(spec_index,spec)
    lock_obj=create_mesh("毛束｜"+bundle,lv,lf,sections[section_name],hair_mats,lm,lu)
    deform(lock_obj,lg)
    driven_keys(lock_obj,["Length"],lambda i,p,k:p+ld[i],"Hair controls")
    sway(lock_obj,ls,"Hair controls","Sway",.29,(spec_index%7)*.18)
    lock_meshes.append(lock_obj)

for spec_index,spec in enumerate(locks):
    fv=[]; ff=[]; fm=[]; fg=[]; fd=[]; fs=[]
    for j in range(16 if spec[6] else 20):
        az=rng.uniform(.13,pi-.15)
        arc=rng.uniform(-.21,.21)
        t_start=rng.uniform(.02,.25)
        t_end=rng.uniform(.71,.999)
        seed=rng.random()
        offset=rng.uniform(.002,.010)
        thickness=rng.uniform(.00055,.00153)
        mat=2 if j%12==0 else (1 if j%4==0 else 0)
        for k in range(17):
            factor=k/16
            t=t_start+(t_end-t_start)*factor
            p,s,n,w,h,d=section(spec,t)
            a=az+arc*t+.053*sin(factor*pi*2+seed*2*pi)
            root=p+s*(w+.002)*cos(a)+n*((h+offset)*sin(a))
            root+=s*.004*sin(t*pi*1.8+seed*2*pi)*sin(pi*factor)
            width=thickness*(.26+.74*sin(pi*factor)**.55)
            start=len(fv)
            for l in range(4):
                theta=l*pi/2
                fv.append(root+width*(s*cos(theta)+n*sin(theta)))
                amt=smooth(.15,.88,t)*.72
                fg.append({"Head":1-amt,spec[3]:amt})
                fd.append(d)
                fs.append(s*.026*smooth(.21,1,t)+n*.014*smooth(.26,1,t))
            if k:
                for l in range(4):
                    nidx=(l+1)%4
                    ff.append((start+l-4,start+nidx-4,start+nidx,start+l))
                    fm.append(mat)
    section_name,bundle=bundle_names(spec_index,spec)
    fibers=create_mesh("毛筋｜"+bundle,fv,ff,sections[section_name],fiber_mats,face_materials=fm)
    deform(fibers,fg)
    driven_keys(fibers,["Length"],lambda i,p,k:p+fd[i],"Hair controls")
    sway(fibers,fs,"Hair controls","Sway",.29,(spec_index%7)*.18)
    fiber_meshes.append(fibers)


ring_top,_=surface("天使の輪｜手作りの淡い金", "F1D5A1", .38,.16)
ring_edge,_=surface("天使の輪｜厚紙の小口", "BE8C56", .46,.07)
stem_material,_=surface("天使の輪｜支柱", "806045", .49,.08)
origin_ring=Vector((-.045,.045,1.803))
rotation=Matrix.Rotation(radians(18),3,"Y") @ Matrix.Rotation(radians(-8),3,"X")
tv=[]; tf=[]; tm=[]
profile_cross=[(-.033,-.012),(-.036,-.005),(-.036,.007),(-.029,.015),
               (.025,.015),(.034,.010),(.036,.002),(.034,-.008),(.025,-.013)]
segments=96
for i in range(segments):
    a=i/segments*2*pi
    for spread,z in profile_cross:
        pos=Vector(((.244+spread)*cos(a),(.292+spread)*sin(a),z))
        tv.append(origin_ring+rotation@pos)
for i in range(segments):
    for j in range(len(profile_cross)):
        start=i*len(profile_cross)
        nxt=((i+1)%segments)*len(profile_cross)
        k=(j+1)%len(profile_cross)
        tf.append((start+j,nxt+j,nxt+k,start+k))
        tm.append(0 if 2<=j<=5 else 1)
ring=create_mesh("天使の輪｜平たい造形",tv,tf,halo_coll,[ring_top,ring_edge],face_materials=tm)
deform(ring,"Halo")
def tube(name, path, widths, coll, mat):
    v=[]; f=[]
    for i,p in enumerate(path):
        t=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        outward=t.cross(Vector((0,1,0))).normalized()
        lateral=outward.cross(t).normalized()
        for j in range(12):
            a=j*pi/6
            v.append(p+widths[i]*(cos(a)*outward+sin(a)*lateral))
            if i:
                k=(j+1)%12
                u=i*12
                f.append((u+j-12,u+k-12,u+k,u+j))
    f.extend([tuple(range(11,-1,-1)),tuple(range(len(v)-12,len(v)))])
    return create_mesh(name,v,f,coll,[mat])
tip=origin_ring+rotation@Vector((-.175,-.236,-.015))
pts=[Vector((-.093,-.069,1.444)),Vector((-.133,-.092,1.55)),
     Vector((-.153,-.122,1.637)),tip]
stem=tube("輪の支柱｜髪に固定",pts,[.021,.020,.017,.015],halo_coll,stem_material)
deform(stem,"Halo")

# Form the palm and each tapered digit as one watertight surface, with independently posed fingers.
nails_mat,_=surface("手｜薄い爪の色","DCC6C9",.55,spec=.27)
hand_meshes=[]
for sign,label in ((1,"L"),(-1,"R")):
    points=[];polys=[]
    def mirrored(p):
        return Vector((p[0],sign*p[1],p[2]))
    def add_loft(path,radiuses,cross_count=32):
        offset=len(points)
        for k,(p,(rx,rz)) in enumerate(zip(path,radiuses)):
            tangent=(path[min(k+1,len(path)-1)]-path[max(k-1,0)]).normalized()
            across=tangent.cross(Vector((0,0,1))).normalized()
            above=across.cross(tangent).normalized()
            for j in range(cross_count):
                a=2*pi*j/cross_count
                points.append(p+rx*across*cos(a)+rz*above*sin(a))
                if k:
                    nxt=(j+1)%cross_count
                    at=offset+k*cross_count
                    polys.append((at+j-cross_count,at+nxt-cross_count,at+nxt,at+j))
        final=offset+(len(path)-1)*cross_count
        polys.append(tuple(range(offset+cross_count-1,offset-1,-1)))
        polys.append(tuple(range(final,final+cross_count)))
    palm_info=[(-.172,2.371,-.126,.063,.085),(-.169,2.412,-.128,.070,.094),
               (-.162,2.479,-.130,.081,.108),(-.155,2.550,-.130,.086,.126),
               (-.153,2.607,-.134,.082,.137),(-.152,2.660,-.137,.068,.134),
               (-.151,2.713,-.140,.052,.114),(-.150,2.747,-.141,.024,.096)]
    path=[Vector(x[:3]) for x in palm_info]
    radiuses=[Vector((x[3],x[4],0)) for x in palm_info]
    add_loft([catmull(path,k/32) for k in range(33)],
             [tuple(catmull(radiuses,k/32))[:2] for k in range(33)])
    finger_path={}
    for name,route in finger_routes.items():
        route=[Vector(q) for q in route]
        start=route[0]-.036*(route[1]-route[0]).normalized()
        track=[start,*route]
        thickness={"Thumb":.050,"Index":.035,"Middle":.037,"Ring":.033,"Little":.027}[name]
        path=[];radii=[]
        for k in range(34):
            t=k/33
            path.append(catmull(track,t))
            taper=(.96-.32*t)*(1-.987*smooth(.78,1,t))
            pad=.005*sin(pi*t)**2
            radii.append((thickness*taper+pad,thickness*1.04*taper))
        add_loft(path,radii)
        finger_path[name]=route
    verts=[mirrored(p) for p in points]
    if sign<0:polys=[f[::-1] for f in polys]
    hand=create_mesh("手のメッシュ."+label,verts,polys,hand_coll,[skin])
    bpy.ops.object.select_all(action="DESELECT")
    hand.select_set(True);bpy.context.view_layer.objects.active=hand
    hand.data.remesh_voxel_size=.0078
    hand.data.use_remesh_fix_poles=True
    bpy.ops.object.voxel_remesh()
    m=hand.data
    positions=fair_positions([v.co for v in m.vertices],[tuple(e.vertices) for e in m.edges],8,[1]*len(m.vertices),.59,-.45)
    for v,p in zip(m.vertices,positions):
        v.co=p
    for poly in m.polygons:poly.use_smooth=True
    if not m.materials:m.materials.append(skin)
    m.update()
    def digit_distance(p,route):
        best=(float("inf"),0.0)
        for j,(a,b) in enumerate(zip(route,route[1:])):
            d=b-a
            u=min(1,max(0,(p-a).dot(d)/max(1e-8,d.length_squared)))
            q=a+u*d
            best=min(best,((q-p).length_squared,j+u))
        return best
    hand_weights=[]
    for p in positions:
        reflection=Vector((p.x,sign*p.y,p.z))
        near,name=min((digit_distance(reflection,route),name) for name,route in finger_path.items())
        distance,progress=near
        root_point=finger_path[name][0]
        ahead=(reflection-root_point).dot((finger_path[name][1]-root_point).normalized())
        influence=smooth(-.027,.076,ahead)*(1-smooth(.027,.072,sqrt(distance)))
        middle=smooth(.72,1.38,progress)
        wrist=smooth(2.367,2.515,reflection.y)
        hand_weights.append({
            f"Forearm.{label}":1-wrist,
            f"Hand.{label}":wrist*(1-influence),
            f"{name}.01.{label}":wrist*influence*(1-middle),
            f"{name}.02.{label}":wrist*influence*middle
        })
    deform(hand,hand_weights)
    hand_meshes.append(hand)
    hv=BVHTree.FromPolygons(positions,[tuple(p.vertices) for p in m.polygons])
    for name,route in finger_path.items():
        tip,lower=route[-1],route[-2]
        middle=tip.lerp(lower,.70)
        # Short, subtly colored dorsal nails stay flush with the back of the fingertips.
        length={"Thumb":.046,"Index":.043,"Middle":.043,"Ring":.041,"Little":.034}[name]
        width={"Thumb":.045,"Index":.035,"Middle":.037,"Ring":.032,"Little":.026}[name]
        drift=(tip-lower).normalized()
        nv=[];nf=[]
        for rr in range(8):
            u=rr/7
            for j in range(24):
                angle=j*pi/12
                plane=middle+drift*length*.52*u*cos(angle)+Vector((0,0,width*.52*u*sin(angle)))
                y,z=sign*plane.y,plane.z
                hit,_,_,_=hv.ray_cast(Vector((-.90,y,z)),Vector((1,0,0)),1.2)
                nv.append(Vector(((hit.x-.0014) if hit else plane.x-.014,y,z)))
                if rr:
                    p=rr*24;nxt=(j+1)%24
                    face=(p-24+j,p-24+nxt,p+nxt,p+j)
                    nf.append(face if sign>0 else face[::-1])
        nail=create_mesh(f"爪｜{name}.{label}",nv,nf,hand_coll,[nails_mat])
        deform(nail,f"{name}.02.{label}")


cloth_mat,cloth_bs=surface("パーカー｜くすんだ黒紫", "514959", .82, spec=.24)
stylized_surface(cloth_mat,cloth_bs,[(.025,"211C2B"),(.16,"3F354A"),(.41,"65556C"),(.83,"8F7D90")],.35)
lining_mat,lining_bs=surface("フード裏｜グレープグレー","766475",.82,spec=.20)
stylized_surface(lining_mat,lining_bs,[(.01,"3C3041"),(.22,"796779"),(.62,"AD95A2"),(.95,"C6B1BD")],.36)
rib_mat,_=surface("リブ・縫い目","38313F",.85,spec=.20)
cord_mat,_=surface("パーカーのひも","C4ADB9",.72,spec=.22)
aglet_mat,_=surface("ひも先の金具","A8877D",.41,.23)
pocket_mat,_=surface("ポケット｜黒紫","63546D",.80,spec=.22)

def fabric_texture(mat,rough,detail,ink=False):
    nt=mat.node_tree
    bs=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
    uv=nt.nodes.new("ShaderNodeTexCoord");uv.location=(-1300,-250)
    weave=nt.nodes.new("ShaderNodeTexNoise");weave.location=(-1060,-225)
    weave.inputs["Scale"].default_value=142 if ink else 184
    weave.inputs["Detail"].default_value=2.1
    weave.inputs["Roughness"].default_value=.70
    nt.links.new(uv.outputs["Object"],weave.inputs["Vector"])
    grains=nt.nodes.new("ShaderNodeTexWave");grains.wave_type="BANDS";grains.bands_direction="Z";grains.location=(-1060,-505)
    grains.inputs["Scale"].default_value=151
    grains.inputs["Distortion"].default_value=2.2
    grains.inputs["Detail Scale"].default_value=2.5
    nt.links.new(uv.outputs["Object"],grains.inputs["Vector"])
    mx=nt.nodes.new("ShaderNodeMixRGB");mx.inputs[0].default_value=.46;mx.location=(-842,-405)
    nt.links.new(weave.outputs["Fac"],mx.inputs[1]);nt.links.new(grains.outputs["Fac"],mx.inputs[2])
    bump=nt.nodes.new("ShaderNodeBump");bump.location=(-597,-410)
    bump.inputs["Strength"].default_value=detail;bump.inputs["Distance"].default_value=.008 if ink else .012
    nt.links.new(mx.outputs[0],bump.inputs["Height"]);nt.links.new(bump.outputs["Normal"],bs.inputs["Normal"])
    shade_normal=next((q for q in nt.nodes if q.type=="VECT_MATH" and q.operation=="DOT_PRODUCT"),None)
    if shade_normal:nt.links.new(bump.outputs[0],shade_normal.inputs[0])
    r=nt.nodes.new("ShaderNodeMapRange");r.location=(-810,-620)
    r.inputs["To Min"].default_value=rough-.075;r.inputs["To Max"].default_value=rough+.069
    nt.links.new(weave.outputs["Fac"],r.inputs[0]);nt.links.new(r.outputs[0],bs.inputs["Roughness"])

for material,rough,detail in [(cloth_mat,.83,.26),(lining_mat,.90,.23),(rib_mat,.87,.29),(pocket_mat,.82,.23),(cord_mat,.78,.19)]:
    fabric_texture(material,rough,detail)



# The floating decorations are parented to the head and have separate, reusable faces.
float_root=bpy.data.objects.new("浮遊装飾｜操作リグ追従",None)
effects_coll.objects.link(float_root)
float_root.parent=rig
float_root.parent_type="BONE"
float_root.parent_bone="Marshmallows"
bpy.context.view_layer.update()
float_root.matrix_world=Matrix.Identity(4)
float_root.empty_display_size=.045
float_root.hide_render=False
bpy.context.view_layer.update()

def glow_marshmallow():
    m,bs=surface("マシュマロ｜白い柔らかな表面","FFF1E8",.66,spec=.20)
    bs.inputs["Subsurface Weight"].default_value=.19
    bs.inputs["Subsurface Radius"].default_value=(1.0,.63,.42)
    bs.inputs["Subsurface Scale"].default_value=.050
    bs.inputs["Sheen Weight"].default_value=.17
    nt=m.node_tree
    coord=nt.nodes.new("ShaderNodeTexCoord");coord.location=(-755,10)
    noise=nt.nodes.new("ShaderNodeTexNoise");noise.location=(-545,10)
    noise.inputs["Scale"].default_value=112;noise.inputs["Detail"].default_value=2.3
    bump=nt.nodes.new("ShaderNodeBump");bump.location=(-266,10)
    bump.inputs["Strength"].default_value=.14;bump.inputs["Distance"].default_value=.003
    nt.links.new(coord.outputs["Object"],noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"],bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"],bs.inputs["Normal"])
    return m

candy_mat=glow_marshmallow()
orbit_mat,orbit_bs=surface("飛び交う黒い液体","100C15",.18,spec=.52)
orbit_bs.inputs["Coat Weight"].default_value=.27
orbit_bs.inputs["Coat Roughness"].default_value=.19

def candy_image(label,sad):
    res=320
    ys,xs=np.mgrid[-1:1:complex(0,res),-1:1:complex(0,res)]
    xs*=.79;ys*=.78
    data=np.zeros((res,res,4),dtype=np.float32)
    def over(code,mask):
        alpha=np.clip(mask,0,1)
        data[:,:,:3]=data[:,:,:3]*(1-alpha[...,None])+np.array(rgb(code))[None,None,:]*alpha[...,None]
        data[:,:,3]=data[:,:,3]*(1-alpha)+alpha
    for i in (-1,1):
        over("C98A99",ell(xs,ys,i*.48,-.18,.164,.087)*.53)
        if sad:
            over("61404E",ell(xs,ys,i*.273,.127,.068,.126))
            brow_y=.340-.31*(abs(xs)-.273)
            brow=(1-aa(.024,.042,abs(ys-brow_y)))*(1-aa(.047,.127,abs(xs-i*.268)))
            over("735565",brow)
        else:
            over("503643",ell(xs,ys,i*.269,.11,.092,.109))
    mouth_shape=(-.254 + .91*xs*xs) if not sad else (-.141 - .82*xs*xs)
    width=.039 if sad else .045
    mouth=(1-aa(width*.6,width,abs(ys-mouth_shape)))*(1-aa(.205,.288,abs(xs)))
    over("503643",mouth)
    div=data[:,:,3]
    np.divide(data[:,:,:3],div[...,None],out=data[:,:,:3],where=div[...,None]>1e-6)
    im=bpy.data.images.new(label,res,res,alpha=True)
    im.pixels.foreach_set(data.ravel());im.update();im.pack()
    return im

def mobile(label, expressions):
    anchor=bpy.data.objects.new(label,None)
    effects_coll.objects.link(anchor)
    anchor.parent=float_root
    anchor.rotation_mode="XYZ"
    anchor.empty_display_size=.025
    anchor.hide_render=False
    for channel,slots in expressions:
        for i,expr in enumerate(slots):
            if expr is not None:
                set_driver(anchor,channel,"Marshmallows","Float Motion",expr,i)
    return anchor

def show_effect(obj,anchor):
    obj.parent=anchor
    for attr in ("hide_render","hide_viewport"):
        set_driver(obj,attr,"Marshmallows","Visible","value<0.5")

for index,(label,sad,base) in enumerate([
    ("マシュマロ｜笑顔",False,(.036,-.205,2.125)),
    ("マシュマロ｜悲しい顔",True,(.115,.213,2.020)),
]):
    x,y,z=base
    phase=index*1.92
    anchor=mobile(label+"の浮遊",[
        ("location",(f"{x} + value * .041*sin(frame*.103+{phase})",
                     f"{y} + value * .055*cos(frame*.089+{phase})",
                     f"{z} + value * .054*sin(frame*.132+{phase})")),
        ("rotation_euler",(f"{(-.27,.32)[index]} + value*.21*sin(frame*.115+{phase})",
                           f"{(.16,-.23)[index]} + value*.23*cos(frame*.102+{phase})",
                           f"{(.06,-.20)[index]} + value*.22*sin(frame*.098+{phase})"))
    ])
    vv=[];ff=[];n=64
    profile=[(-.108,.0),(-.106,.036),(-.101,.062),(-.088,.077),(-.072,.085),
             (-.044,.089),(.000,.090),(.045,.088),(.069,.084),(.085,.076),(.097,.060),(.105,.034),(.107,0)]
    for row,(hh,r) in enumerate(profile):
        for j in range(n):
            a=2*pi*j/n
            puff=1+.029*sin(3*a+.3)+.019*cos(5*a+hh*6)
            vv.append((r*puff*cos(a),r*puff*sin(a),hh+.007*cos(a)*sin(pi*row/(len(profile)-1))))
            if row:
                k=row*n;nxt=(j+1)%n
                ff.append((k-n+j,k-n+nxt,k+nxt,k+j))
    candy=create_mesh(label,vv,ff,effects_coll,[candy_mat])
    show_effect(candy,anchor)
    face_tree=BVHTree.FromPolygons(vv,ff)
    face_tex=candy_image("浮遊マシュマロ "+("悲しみ" if sad else "笑顔")+" RGBA",sad)
    fm=decal_material(label+"｜顔テクスチャ",face_tex)
    face_verts=[];face_faces=[];face_uv=[]
    for j in range(29):
        t=j/28
        for i in range(29):
            u=i/28
            y0=.125*(u-.5);z0=.150*(t-.50)+.015
            p,_,_,_=face_tree.ray_cast(Vector((.6,y0,z0)),Vector((-1,0,0)),1.3)
            face_verts.append((p.x+.0015 if p else .075,y0,z0))
            face_uv.append((u,t))
            k=len(face_verts)-1
            if i and j:face_faces.append((k-30,k-29,k,k-1))
    candy_face=create_mesh(label+"の表情面",face_verts,face_faces,effects_coll,[fm],uv_coords=face_uv)
    show_effect(candy_face,anchor)

for i in range(8):
    p=i*2*pi/8
    rate=.099 if i%2 else .116
    base_x=.06+.152*cos(p)
    base_y=.38*sin(p)
    base_z=2.035+.103*sin(2*p+.16)
    anchor=mobile(f"黒い液体 {i+1}｜周回",[
        ("location",(f"{base_x:.6f}+value*.115*(cos(frame*{rate}+{p:.6f})-cos({p:.6f}))",
                     f"{base_y:.6f}+value*.192*(sin(frame*{rate}+{p:.6f})-sin({p:.6f}))",
                     f"{base_z:.6f}+value*.065*sin(frame*.187+{p:.6f})")),
        ("rotation_euler",(f"{p:.6f} + value*frame*.062",f".56+value*.38*cos(frame*.139+{p:.6f})",None))
    ])
    volume=.026*(1.0 if i%2 else .75)*(1.3 if i in (1,6) else 1.0)
    arc=.727 if i in (1,2,5) else .14
    pts=[];rr=[]
    for k in range(23):
        t=k/22
        pts.append(Vector((.002*sin(t*pi),volume*arc*(.52-t)**2,
                          (t-.50)*volume*(3.6 if i in (1,2,5) else 2.1))))
        rr.append(max(.0003,volume*sin(pi*t)**.84*(.25+.82*t)))
    droplet=tube(f"黒い液体 {i+1}｜細長いしぶき" if i in (1,2,5) else f"黒い液体 {i+1}｜浮遊滴",
                 pts,rr,effects_coll,orbit_mat)
    show_effect(droplet,anchor)

# The garment is tailored over the armature with separate, continuous surfaces.
torso_profile=[(-.949,.439,.638),(-.911,.451,.645),(-.82,.462,.672),(-.59,.466,.714),
               (-.31,.454,.746),(-.072,.411,.737),(.098,.354,.675),
               (.195,.270,.467),(.275,.209,.295),(.303,.175,.209)]
cv=[];cf=[];cw=[];cs=[];cu=[]
rows=80;around=110
for j in range(rows+1):
    t=j/rows
    z,rx,ry=catmull([Vector(x) for x in torso_profile],t)
    for i in range(around):
        angle=2*pi*i/around
        front=max(0,cos(angle))
        hem=1-smooth(-.949,-.715,z)
        center_x=-.018-.024*(1-front)+.039*smooth(-.68,.07,z)
        forms=.008*sin(7*angle+3*z)+.007*sin(5*angle-9*z)*hem
        forms+=.005*sin(2*pi*t*4.5+2*angle)*abs(sin(angle))
        x=center_x+(rx+forms)*cos(angle)
        y=(ry+forms)*sin(angle)
        zz=z+.013*sin(3*angle)*hem
        cv.append(slim_shoulder((x,y,zz)));cu.append((i/around,t))
        up=smooth(-1.14,-.48,z)
        cw.append({"Torso":1-up,"Chest":up})
        cs.append(Vector((.014*cos(angle),.026,.019*sin(angle)))*hem)
        if j:
            p=j*around;i_next=(i+1)%around
            cf.append((p-around+i,p-around+i_next,p+i_next,p+i))
shell=create_mesh("パーカー本体｜身頃",cv,cf,cloth_coll,[cloth_mat],uv_coords=cu)
deform(shell,cw)
s=shell.modifiers.new("布の厚み","SOLIDIFY");s.thickness=.019;s.offset=0
sway(shell,cs,"Chest","Cloth Sway",.28,.0)
garment_tree=BVHTree.FromPolygons(cv,cf)

def chest_depth(y,z):
    depth,_,_,_=garment_tree.ray_cast(Vector((2.4,y,z)),Vector((-1,0,0)),3.6)
    return depth.x if depth else .38

for side,label in ((1,"L"),(-1,"R")):
    vv=[];ff=[];uv=[];ww=[];ss=[]
    sr=68;sc=72
    runs=[Vector(v) for v in [(.330,.141,.187),(.505,.205,.224),(.68,.229,.238),(.88,.221,.242),(1.17,.206,.228),
                               (1.48,.205,.229),(1.79,.207,.220),(2.08,.191,.203),(2.34,.177,.187),(2.47,.166,.183)]]
    for j in range(sr+1):
        t=j/sr
        distance,rx,rz=catmull(runs,t)
        for i in range(sc):
            angle=2*pi*i/sc
            envelope=sin(pi*t)**.7
            fold=.007*envelope*sin(distance*13.2+4*angle)+.006*sin(angle*3+2*t)
            mid_x=-.055-.050*distance
            mid_z=-.052-.029*distance
            x=mid_x+(rx+fold)*cos(angle)
            z=mid_z+(rz+fold)*sin(angle)
            vv.append(slim_shoulder((x,side*distance,z)));uv.append((i/sc,t))
            joint=smooth(.51,.88,distance)
            elbow=smooth(1.30,1.80,distance)
            wrist=smooth(2.22,2.58,distance)
            ww.append({"Chest":1-joint,f"UpperArm.{label}":joint*(1-elbow),
                       f"Forearm.{label}":joint*elbow*(1-wrist),f"Hand.{label}":joint*wrist})
            ss.append(Vector((.018*cos(angle),.010*side,.024*sin(angle)))*smooth(.96,2.44,distance))
            if j:
                p=j*sc;nxt=(i+1)%sc
                quad=(p-sc+i,p-sc+nxt,p+nxt,p+i)
                ff.append(quad if side>0 else quad[::-1])
    sleeve=create_mesh("パーカーの袖."+label,vv,ff,cloth_coll,[cloth_mat],uv_coords=uv)
    deform(sleeve,ww)
    sleeve.modifiers.new("袖の厚み","SOLIDIFY").thickness=.016
    sway(sleeve,ss,"Chest","Cloth Sway",.27,.85 if side>0 else 1.4)

# The outer folds sit on the shoulders, with a larger sweep behind the neck.
hv=[];hf=[];hm=[];hs=[];hu=[]
hood_shape=[(.193,.211,-.042,.233),(.216,.254,-.061,.298),(.288,.386,-.093,.360),
            (.345,.510,-.122,.389),(.383,.543,-.136,.321),(.422,.522,-.137,.245),
            (.388,.434,-.099,.178),(.270,.308,-.064,.182)]
hood_rings=[]
for j in range(32):
    t=j/31
    dim=catmull([Vector(x[:3]) for x in hood_shape],t)
    height=catmull([Vector((x[3],0,0)) for x in hood_shape],t).x
    hood_rings.append((*dim,height))
hood_count=80
for row,(rx,ry,center_x,height) in enumerate(hood_rings):
    for j in range(hood_count):
        a=2*pi*j/hood_count
        back=(1-cos(a))/2
        y=ry*sin(a)
        x=center_x+rx*cos(a)
        z=height+.182*back-.038*cos(a)-.125*max(0,cos(a))**2+.024*sin(2*a)
        z+=.016*sin(3*a+row*.10)*smooth(.07,.4,ry)
        hv.append(Vector((x,y,z)))
        hu.append((j/hood_count,row/(len(hood_rings)-1)))
        hs.append(Vector((-.016*back, .026*back, .027*back))*smooth(.17,.49,ry))
        if row:
            i=row*hood_count;nxt=(j+1)%hood_count
            hf.append((i-hood_count+j,i-hood_count+nxt,i+nxt,i+j))
            hm.append(1 if row<=11 else 0)
hood=create_mesh("フード｜重ねた布と裏地",hv,hf,cloth_coll,[cloth_mat,lining_mat],hm,hu)
deform(hood,"Chest")
s=hood.modifiers.new("フード裏の厚み","SOLIDIFY");s.thickness=.024;s.offset=0
sway(hood,hs,"Chest","Cloth Sway",.23,.70)


# Woven ribbon drawstrings. Only the stitched ends are pinned to the garment.
ribbon_sim=[]
colliders=collection("衝突｜パーカー身頃")
contact_v=[];contact_f=[];contact_weights=[]
for j in range(34):
    z=-.88+1.127*j/33
    for i in range(31):
        y=.98*(i/30-.5)
        contact_v.append((chest_depth(y,z)+.009,y,z))
        f=smooth(-1.14,-.48,z)
        contact_weights.append({"Torso":1-f,"Chest":f})
        k=len(contact_v)-1
        if j and i:contact_f.append((k-32,k-31,k,k-1))
contact=create_mesh("紐の衝突面｜パーカーの表",contact_v,contact_f,colliders)
contact.hide_set(True);contact.hide_render=True;contact.display_type="WIRE";contact.hide_select=True
deform(contact,contact_weights)
collision=contact.modifiers.new("紐との衝突","COLLISION")
contact.collision.thickness_outer=.005
contact.collision.cloth_friction=4.5
for side,label in ((1,"L"),(-1,"R")):
    rv=[];rf=[];ru=[];rows=33;cols=9
    for j in range(rows):
        t=j/(rows-1)
        y0=side*(.183+.059*t+.026*sin(t*pi)*(.6 if side<0 else 1))
        z0=.193-.638*t+(.042 if side<0 else 0)*smooth(.3,1,t)
        twist=.27*t+(.13 if side<0 else -.14)*sin(t*pi)
        width=(.059 if side>0 else .058)*(.86+.14*sin(t*pi))
        for i in range(cols):
            u=i/(cols-1);p=2*u-1
            y=y0+p*width*.5*cos(twist)
            x=chest_depth(y,z0)+.033+.009*sin(t*pi)+p*width*.5*sin(twist)+.003*(1-p*p)
            rv.append((x,y,z0+.006*p*sin(t*pi)));ru.append((u,t))
            k=len(rv)-1
            if j and i:rf.append((k-1,k,k-cols,k-cols-1))
    ribbon=create_mesh(f"平たいフードの紐.{label}",rv,rf,sim_coll,[cord_mat,rib_mat],uv_coords=ru)
    deform(ribbon,"Chest")
    ribbon.shape_key_add(name="Basis",from_mix=False)
    key=ribbon.shape_key_add(name="Live Sway",from_mix=False)
    key.slider_min=-1
    for i,v in enumerate(key.data):
        drop=(i//cols)/(rows-1)
        v.co.y+=.088*drop**1.75
        v.co.x-=.019*side*drop**1.9
    pin=ribbon.vertex_groups.new(name="縫い留めた根元")
    pin.add(list(range(cols*2)),1.0,"REPLACE")
    pin.add(list(range(cols*2,cols*3)),.58,"REPLACE")
    mod=ribbon.modifiers.new("クロス｜平紐の重さと曲がり","CLOTH")
    c=mod.settings
    c.vertex_group_mass=pin.name
    c.pin_stiffness=1.0
    c.quality=11;c.mass=.065;c.air_damping=2.3
    c.tension_stiffness=43;c.compression_stiffness=40;c.shear_stiffness=29
    c.bending_stiffness=.58;c.bending_damping=.84
    c.tension_damping=6;c.compression_damping=5;c.shear_damping=5
    c.effector_weights.gravity=.44
    cs=mod.collision_settings
    cs.collection=colliders;cs.collision_quality=5;cs.distance_min=.0048;cs.friction=4.6
    cs.use_collision=True;cs.use_self_collision=False;cs.self_distance_min=.0028;cs.self_friction=4
    p=mod.point_cache
    p.frame_start=1;p.frame_end=92;p.use_disk_cache=False
    solid=ribbon.modifiers.new("紐の布厚","SOLIDIFY");solid.thickness=.007;solid.offset=0;solid.material_offset_rim=1
    ribbon_sim.append((ribbon,mod))
    eyelet_center=Vector((chest_depth(side*.183,.193)+.024,side*.183,.193))
    around=[eyelet_center+Vector((0,.035*cos(j*pi/24),.025*sin(j*pi/24))) for j in range(49)]
    eyelet=tube(f"紐の入口の縫い輪.{label}",around,[.0062]*len(around),cloth_coll,rib_mat)
    deform(eyelet,"Chest")

def cuff(name,at,front_axes,radii,bone):
    x0,y0,z0=at
    ra,rb,depth=radii
    v=[];f=[];uv=[]
    for row in range(7):
        t=row/6
        for i in range(64):
            a=2*pi*i/64
            lip=1+.036*sin(pi*t)+.010*cos(50*a)
            dx=ra*lip*cos(a); dz=rb*lip*sin(a)
            if front_axes:v.append((x0+dx,y0+(t-.5)*depth,z0+dz))
            else:v.append((x0+dx,y0+dz,z0+(t-.5)*depth))
            uv.append((i/64,t))
            if row:
                q=row*64;nxt=(i+1)%64
                f.append((q-64+i,q-64+nxt,q+nxt,q+i))
    obj=create_mesh(name,v,f,cloth_coll,[rib_mat],uv_coords=uv)
    if front_axes:
        label=bone[-1]
        w=[smooth(2.22,2.58,abs(p[1])) for p in v]
        deform(obj,[{f"Forearm.{label}":1-x,bone:x} for x in w])
    else:
        deform(obj,bone)
    obj.modifiers.new("リブの厚み","SOLIDIFY").thickness=.014
    return obj
for side,label in ((1,"L"),(-1,"R")):
    cuff("袖口のリブ."+label,(-.175,side*2.418,-.122),True,(.185,.198,.115),f"Hand.{label}")

# A UV print panel can take the artist's own RGBA emblem.
label_mat,label_bs=surface("胸プリント｜差し替え用 RGBA","FFEEE8",.73,spec=.2)
label_image=bpy.data.images.new("胸プリント RGBA",512,384,alpha=True)
label_pixels=np.zeros((384,512,4),dtype=np.float32)
gx,gy=np.meshgrid(np.linspace(0,1,512),np.linspace(0,1,384))

def athletic_g(x0,bias):
    y=(gy-.15)/.72
    x=(gx-x0)*3.39-.105*(y-.48)
    silhouette=[(.152,.10),(.064,.208),(.064,.742),(.198,.884),(.770,.884),
                (.914,.737),(.748,.577),(.677,.689),(.314,.689),
                (.261,.632),(.261,.323),(.322,.269),(.662,.269),(.707,.323),
                (.707,.400),(.483,.400),(.483,.545),(.897,.545),(.897,.222),
                (.751,.098)]
    inside=np.zeros(y.shape,dtype=bool)
    dist=np.full(y.shape,10.0)
    for i,(ax,ay) in enumerate(silhouette):
        bx,by=silhouette[(i+1)%len(silhouette)]
        if abs(by-ay)>1e-7:
            crossing=(ay>y)!=(by>y)
            inside^=crossing&(x<((bx-ax)*(y-ay)/(by-ay)+ax))
        dx,dy=bx-ax,by-ay
        t=np.clip(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy),0,1)
        dist=np.minimum(dist,np.hypot(x-ax-dx*t,y-ay-dy*t))
    signed=np.where(inside,-dist,dist)
    return 1-aa(-.004,.012,signed),1-aa(.026,.040,signed+bias)
types=[athletic_g(.019,0),athletic_g(.347,.001),athletic_g(.675,.001)]
main=np.maximum.reduce([a for a,b in types])
edge=np.maximum.reduce([b for a,b in types])
color1=np.array(rgb("D9CBCE"));color2=np.array(rgb("60485B"))
label_pixels[:,:,:3]=color2[None,None,:]+(color1-color2)[None,None,:]*main[...,None]
fibers=.947+.040*np.sin(4100*gx)*np.sin(2600*gy)+.021*np.cos(1460*gx+1210*gy)
label_pixels[:,:,3]=edge*np.clip(fibers,0,1)

label_image.pixels.foreach_set(label_pixels.ravel())
label_image.update();label_image.pack()

# Print directly into the garment material so neither bending nor movement can split the letters.
print_mat=cloth_mat.copy()
print_mat.name="パーカー前面｜GGGの布地プリント"
shell.data.materials.append(print_mat)
print_uv=shell.data.uv_layers.new(name="GGG 胸のプリント")
for loop in shell.data.loops:
    p=shell.data.vertices[loop.vertex_index].co
    print_uv.data[loop.index].uv=(.5+p.y/.925,(p.z+.366)/.347)
for poly in shell.data.polygons:
    if poly.center.x>.107:
        poly.material_index=1
shell.data.uv_layers.active=shell.data.uv_layers["UV Map"]
nt=print_mat.node_tree
uv=nt.nodes.new("ShaderNodeUVMap");uv.uv_map=print_uv.name;uv.location=(-780,600)
dec=nt.nodes.new("ShaderNodeTexImage");dec.image=label_image;dec.extension="CLIP";dec.label="差し替え用 ｜ GGG 胸プリント";dec.location=(-550,600)
nt.links.new(uv.outputs[0],dec.inputs["Vector"])
bs=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
ramp=next(n for n in nt.nodes if n.type=="VALTORGB")
emission=next(n for n in nt.nodes if n.type=="EMISSION")
signal=ramp.inputs[0].links[0].from_socket
dye=nt.nodes.new("ShaderNodeMapRange");dye.location=(-229,350)
dye.inputs["From Min"].default_value=.20;dye.inputs["From Max"].default_value=.91
dye.inputs["To Min"].default_value=.52;dye.inputs["To Max"].default_value=.98
nt.links.new(signal,dye.inputs[0])
ink_tone=nt.nodes.new("ShaderNodeMixRGB");ink_tone.blend_type="MULTIPLY";ink_tone.inputs[0].default_value=1
ink_tone.location=(-6,507);nt.links.new(dec.outputs["Color"],ink_tone.inputs[1]);nt.links.new(dye.outputs[0],ink_tone.inputs[2])
for base,target,color,loc in [(ramp.outputs[0],emission.inputs["Color"],ink_tone.outputs[0],(226,423)),
                              (None,bs.inputs["Base Color"],dec.outputs["Color"],(226,644))]:
    mixer=nt.nodes.new("ShaderNodeMixRGB");mixer.location=loc
    if base:nt.links.new(base,mixer.inputs[1])
    else:mixer.inputs[1].default_value=cloth_mat.diffuse_color
    nt.links.new(dec.outputs["Alpha"],mixer.inputs[0]);nt.links.new(color,mixer.inputs[2]);nt.links.new(mixer.outputs[0],target)

for o in (ring,stem):
    set_driver(o,"hide_render","Halo","Visible","value < 0.5")
    set_driver(o,"hide_viewport","Halo","Visible","value < 0.5")

custom_control("Chest","Hoodie",1.0,description="0で服を隠し、元の素体を表示")
visible_skin=source.vertex_groups.new(name="服を着たとき見える肌")
for v in source.data.vertices:
    x,y,z=v.co
    back_cut=.096*smooth(.096,.263,-x)
    neck=smooth(.231+back_cut,.300+back_cut,z)*(1-smooth(.192,.349,abs(y)))
    w=max(neck,smooth(.406,.465,z),smooth(2.35,2.51,abs(y)))
    if w>.01:visible_skin.add([v.index],w,"REPLACE")
cover=source.modifiers.new("服の中の肌を隠す","MASK")
cover.vertex_group=visible_skin.name
cover.threshold=.5
cover.use_smooth=True
set_driver(cover,"show_render","Chest","Hoodie","value >= 0.5")
set_driver(cover,"show_viewport","Chest","Hoodie","value >= 0.5")
for o in cloth_coll.objects:
    set_driver(o,"hide_render","Chest","Hoodie","value < 0.5")
    set_driver(o,"hide_viewport","Chest","Hoodie","value < 0.5")
for o,_ in ribbon_sim:
    set_driver(o,"hide_render","Chest","Hoodie","value < 0.5")
    set_driver(o,"hide_viewport","Chest","Hoodie","value < 0.5")
upper=source.vertex_groups.new(name="バストアップ｜表示範囲")
for v in source.data.vertices:
    x,y,z=v.co
    w=smooth(-.978,-.930,z)*(1-smooth(2.299,2.399,abs(y)))
    if w>.01:upper.add([v.index],w,"REPLACE")
trim=source.modifiers.new("バストアップの表示範囲","MASK")
trim.vertex_group=upper.name;trim.threshold=.50;trim.use_smooth=True

def widget(name, verts, edges):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,edges,[])
    obj=bpy.data.objects.new(name,mesh)
    widgets.objects.link(obj)
    obj.hide_set(True)
    return obj
def shape_circle(name, bones, factor):
    out=widget(name,[(cos(i*2*pi/40),0,sin(i*2*pi/40)) for i in range(40)],
               [(i,(i+1)%40) for i in range(40)])
    for ident in bones:
        p=rig.pose.bones[ident]
        p.custom_shape=out
        p.custom_shape_scale_xyz=(factor,factor,factor)
        p.use_custom_shape_bone_size=False
shape_circle("表示｜ルート", ["Root"], .42)
shape_circle("表示｜頭", ["Head"], .46)
shape_circle("表示｜輪・浮遊装飾", ["Halo","Marshmallows"], .10)

for ident, wname, pts in [
    ("Face controls","表示｜顔",[(0,0,1),(.78,0,0),(0,0,-1),(-.78,0,0)]),
    ("Hair controls","表示｜髪",[(0,0,1),(.78,0,.4),(.58,0,-.8),(-.58,0,-.8),(-.78,0,.4)]),
]:
    w=widget(wname,pts,[(i,(i+1)%len(pts)) for i in range(len(pts))])
    p=rig.pose.bones[ident]
    p.custom_shape=w; p.custom_shape_scale_xyz=(.112,.112,.112); p.use_custom_shape_bone_size=False
    p.lock_location=(True,True,True); p.lock_rotation=(True,True,True); p.lock_scale=(True,True,True)

for bone_name in ("Eye.L","Eye.R","Brow.L","Brow.R"):
    pb=rig.pose.bones[bone_name]
    pb.lock_location=(False,True,False)
    pb.lock_rotation=(True,True,True)
    pb.lock_scale=(True,True,True)

def spin(bone, axis, deg):
    pb=rig.pose.bones[bone]
    pb.rotation_mode="QUATERNION"
    local_axis=pb.bone.matrix_local.to_3x3().inverted() @ Vector(axis)
    pb.rotation_quaternion=Quaternion(local_axis,radians(deg))

def pose(lower=47, turn=0, wave=0):
    for s, b in [(1,"L"),(-1,"R")]:
        spin(f"UpperArm.{b}",(1,0,0),-s*lower+(wave*.63 if s==1 else 0))
        spin(f"Forearm.{b}",(1,0,0),s*7+(wave*.73 if s==1 else 0))
        spin(f"Hand.{b}",(0,0,1),s*4)
    spin("Head",(0,0,1),turn)
    pb=rig.pose.bones["Chest"]
    pb.rotation_mode="QUATERNION"
    axes=pb.bone.matrix_local.to_3x3().inverted()
    pb.rotation_quaternion=Quaternion(axes@Vector((0,1,0)),radians(.25*wave)) @ Quaternion(axes@Vector((0,0,1)),radians(-.54*turn))
pose()
face_ctrl=rig.pose.bones["Face controls"]; hair_ctrl=rig.pose.bones["Hair controls"]; halo_ctrl=rig.pose.bones["Halo"]
frames=[
    (1, None, 0, .10, 0, 0, 1),
    (9,"A",.79,.10,-8,25,1),
    (15,"I",.92,.10,-10,37,1),
    (21,"U",.93,.10,-8,48,1),
    (27,"E",.84,.10,-4,37,1),
    (33,"O",.89,.10,0,42,1),
    (39,"M",.73,.10,4,20,1),
    (42,"M",.86,.10,6,8,1),
    (48,None,0,.11,8,0,1),
    (60,None,0,.94,10,0,1),
    (68,None,0,.94,5,0,0),
    (76,None,0,.59,0,0,1),
    (92,None,0,.10,0,0,1)
]
animated_bones=["Head","Chest",*[f"{part}.{side}" for part in ("UpperArm","Forearm","Hand") for side in ("L","R")]]
for frame,vowel,amount,length,turn,wave,halo_show in frames:
    pose(turn=turn,wave=wave)
    for name in animated_bones:
        rig.pose.bones[name].keyframe_insert(data_path="rotation_quaternion",frame=frame,group=name)
    for prop in shapes:
        face_ctrl[prop]=amount if prop==vowel else 0.0
        face_ctrl.keyframe_insert(data_path=f'["{prop}"]',frame=frame,group="Face controls")
    for prop in ("Blink L","Blink R"):
        face_ctrl[prop]=1.0 if frame==42 else 0.0
        face_ctrl.keyframe_insert(data_path=f'["{prop}"]',frame=frame,group="Face controls")
    for prop,val in [("Gaze X",0 if frame in (1,42,92) else .76*sin(frame*.19)),
                     ("Gaze Y",0 if frame in (1,42,92) else .31*sin(frame*.12))]:
        face_ctrl[prop]=val
        face_ctrl.keyframe_insert(data_path=f'["{prop}"]',frame=frame,group="Face controls")
    hair_ctrl["Length"]=length
    hair_ctrl.keyframe_insert(data_path='["Length"]',frame=frame,group="Hair controls")
    hair_ctrl["Sway"]=0.0 if frame in (1,92) else .36
    hair_ctrl.keyframe_insert(data_path='["Sway"]',frame=frame,group="Hair controls")
    chest_ctrl=rig.pose.bones["Chest"]
    chest_ctrl["Cloth Sway"]=0.0 if frame in (1,92) else .82
    chest_ctrl.keyframe_insert(data_path='["Cloth Sway"]',frame=frame,group="Chest")
    halo_ctrl["Visible"]=float(halo_show)
    halo_ctrl.keyframe_insert(data_path='["Visible"]',frame=frame,group="Halo")

demo=rig.animation_data.action
demo.name="動作サンプル｜手振り・あいうえお・髪・輪"
demo.use_fake_user=True
demo_slot=rig.animation_data.action_slot
rig.animation_data.action=None
for n,k in [("あ",9),("い",15),("う",21),("え",27),("お",33),
            ("まばたき",42),("髪が伸びる",60),("輪を隠す",68)]:
    scene.timeline_markers.new(n,frame=k)
scene.frame_start=1; scene.frame_end=92; scene.render.fps=24
scene.frame_set(1)
pose()
for prop in (*shapes,"Blink L","Blink R","Gaze X","Gaze Y"):face_ctrl[prop]=0.0
hair_ctrl["Length"]=.10;hair_ctrl["Sway"]=0.0;halo_ctrl["Visible"]=1.0
rig.pose.bones["Chest"]["Cloth Sway"]=0.0

text=bpy.data.texts.new("使い方")
text.write("""マシュマロ 死体｜配信用 v3
左右それぞれの Smile / Frown は口角、Wide / Squint は目の開き、
Brow Up / In / Sad は眉の高さと傾き、Blush は頬の色です。
配信用の起動方法はプロジェクトの Live フォルダを参照してください。

ポーズモードで Head、腕、手を回転します。部位の元頂点グループは素体のデータにあります。
Face controls を選び、Nキー → アイテム → カスタムプロパティで表情を操作します。
Jaw Open で顎を開けます。A / I / U / E / O が「あ・い・う・え・お」、M は口閉じです。
Blink L / Blink R は左右のまばたきです。Eye / Brow の各ボーンで個別に微調整できます。
Gaze X / Y は仮の瞳だけを動かします。白目、まつげ、眉はそれぞれの位置を保ちます。
Hair controls の Length は根元を残して毛先を伸ばします。Hair.L / R / Back は毛束の調整です。
Sway は髪束別の揺れ、Chest の Cloth Sway は袖・裾・フードの揺れです。
平紐だけはクロス物理です。根元を縫い留め、身頃に衝突しながら動きます。
Chest の Hoodie を0にすると服が消え、元の素体が表示されます。
タイムラインを再生すると、指定した強さで部位ごとに違うリズムで動きます。
Halo の Visible を0にすると輪と支柱を隠します。Halo ボーンで位置や角度を変えられます。
Marshmallows の Visible は浮遊装飾の表示、Float Motion は浮遊と黒い液体の動きの強さです。

フレーム1から再生すると、セットした動作サンプルとベイク済みの紐の物理が見られます。
手で操作するにはアクションのリンクを外します。紐を新しいポーズでシミュレートするときは、物理プロパティのキャッシュを削除してフレーム1から再生してください。
各指は「指」ボーンコレクションから曲げられます。ボーン姿勢のリセットはポーズモードで Alt + R です。
目、眉、胸のプリントはファイル内にパックしたRGBA画像です。
シェーダーエディターの「差し替え用」画像ノードで、自作のPNGを指定できます。
白目とまつげ、瞳、閉じまぶた、眉、胸プリント、マシュマロ2種の表情を個別に差し替えられます。
瞳素材は透明地に中央に配置してください。移動とまばたきのマスクは用意済みです。
肌の赤みを含んだ影はEevee用です。マテリアルプレビューかレンダービューで表示できます。
素体は曲面を直接メッシュ化しており、サブディビジョンサーフェイスは使用していません。
元ファイルの仮箱と画像参照は「元の補助形状・参照」コレクションに入っています。
""")

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def light(name, at, target, energy, size, color):
    d=bpy.data.lights.new(name,"AREA")
    d.energy=energy;d.shape="DISK";d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);stage.objects.link(o)
    o.location=at;aim(o,target)
    o.hide_set(False)

def camera(name, at, target, scale):
    d=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,d);stage.objects.link(o)
    d.type="ORTHO";d.ortho_scale=scale;o.location=at;aim(o,target)
    return o

portrait=camera("正面のプレビュー",(8,0,1.32),(.0,0,.87),2.35)
angle_cam=camera("斜めのプレビュー",(7,-4.5,2.20),(.0,0,.86),2.36)
decor_camera=camera("装飾を含む正面プレビュー",(8,0,1.45),(.0,0,.96),2.72)
decor_angle=camera("装飾を含む斜めプレビュー",(7,-4.5,2.29),(.0,0,.95),2.76)
side_camera=camera("横顔のプレビュー",(.40,-8,1.45),(.0,0,.96),2.69)
arms_camera=camera("上半身のプレビュー",(8,-2,1.27),(.0,0,.47),6.88)
scene.camera=decor_camera

px=.001650
reference_y=(398+610/2-720)*px
reference_z=1.482-(1368+668/2-1395)*px
match_camera=camera("原画照合｜左下の正面・正投影",(8,reference_y,reference_z),(.0,reference_y,reference_z),668*px)
comparison=collection("原画の透かし｜正面照合カメラ用")
sheet=bpy.data.objects.new("原画の左下｜不透明度30%",None)
comparison.objects.link(sheet)
sheet.empty_display_type="IMAGE"
sheet.data=bpy.data.images.load(str(ROOT/"Live"/"build"/"left_lower_reference.png"))
sheet.data.pack();sheet.empty_display_size=668*px
sheet.color=(1,1,1,.30);sheet.use_empty_image_alpha=True
sheet.empty_image_depth="FRONT"
sheet.rotation_euler=match_camera.rotation_euler
sheet.location=(.81,reference_y,reference_z);sheet.hide_render=True
sheet.hide_set(True)
light("主光",(3.6,-3.0,4.8),(0,0,.75),455,3.7,(1.0,.79,.73))
light("補助光",(3.2,3.8,2.6),(0,0,.9),280,3.4,(.76,.81,1.0))
light("後ろ髪の光",(-3.0,-1.2,4.1),(0,0,1.13),500,2.4,(.79,.73,1.0))
if not scene.world:
    scene.world=bpy.data.worlds.new("淡い紫の背景")
scene.world.use_nodes=True
world_bs=next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
world_bs.inputs["Color"].default_value=(.067,.055,.086,1)
world_bs.inputs["Strength"].default_value=.55
scene.render.engine="BLENDER_EEVEE"
scene.eevee.taa_samples=8
scene.eevee.taa_render_samples=48
scene.render.resolution_x=960;scene.render.resolution_y=1120
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.view_settings.view_transform="AgX"
scene.view_settings.look="AgX - Medium High Contrast"

bpy.ops.object.select_all(action="DESELECT")
rig.hide_set(False);rig.select_set(True);bpy.context.view_layer.objects.active=rig
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        space=area.spaces.active
        space.shading.type="MATERIAL"
        space.shading.studiolight_rotate_z=.68
        space.overlay.show_floor=False;space.overlay.show_overlays=False
        space.overlay.show_axis_x=False;space.overlay.show_axis_y=False
        space.overlay.show_extras=False
        space.region_3d.view_rotation=portrait.rotation_euler.to_quaternion()
        space.region_3d.view_location=Vector((0,0,.46))
        space.region_3d.view_distance=4.0
        space.region_3d.view_perspective="ORTHO"
    if area.type=="PROPERTIES":
        area.spaces.active.context="DATA"

assert len(source.data.vertices)>=original_count-20
assert set(existing_groups).issubset({g.name for g in source.vertex_groups})
assert all(o.modifiers.get("操作リグ") for o in (source,cap,*lock_meshes,*fiber_meshes,ring,stem,shell,hood))
assert all(m.type!="SUBSURF" for o in scene.objects for m in o.modifiers)
bpy.context.preferences.filepaths.save_version=0
final_file=TEMP/"マシュマロ死体_配信用_v3.blend"
rig.animation_data.action=demo
rig.animation_data.action_slot=demo_slot
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(final_file))
if "--draft" not in sys.argv:
    for ribbon,mod in ribbon_sim:
        cache=mod.point_cache
        bpy.context.view_layer.objects.active=ribbon
        with bpy.context.temp_override(object=ribbon,active_object=ribbon,point_cache=cache):
            bpy.ops.ptcache.bake(bake=True)
        assert cache.is_baked, ribbon.name
        print("BAKED",ribbon.name,cache.info,flush=True)
    scene.frame_set(1)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.wm.save_as_mainfile(filepath=str(final_file))

for name, cam, frame in [
    ("front",decor_camera,1),("angle",decor_angle,1),("open",decor_camera,9),
    ("blink",decor_camera,42),("long",decor_angle,60),("arms",arms_camera,29),("hide-halo",decor_camera,68),
    ("side",side_camera,9)
]:
    if frame!=1 and rig.animation_data.action is None:
        rig.animation_data.action=demo
        rig.animation_data.action_slot=demo_slot
    scene.frame_set(frame)
    scene.camera=cam
    scene.render.filepath=str(TEMP/(name+".png"))
    scene.render.resolution_percentage=73
    bpy.ops.render.render(write_still=True)

scene.frame_set(1)
scene.camera=match_camera
scene.render.resolution_x=610;scene.render.resolution_y=668;scene.render.resolution_percentage=100
scene.render.filepath=str(TEMP/"reference_camera_v3.png")
bpy.ops.render.render(write_still=True)


exec((ROOT/"Live"/"render_looks.py").read_text())
