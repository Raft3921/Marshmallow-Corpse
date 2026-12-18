"""One folded hood from the inner neck seam to the hanging rear panel."""
def build_hood():
    hood=O['フード｜重ねた布と裏地']
    O.remove(O['フード｜前に返る襟'],do_unlink=True)
    cloth,lining=list(hood.data.materials)[:2]
    def dyed(mat,name,gain):
        new=mat.copy();new.name=name
        for n in new.node_tree.nodes:
            if n.type=='VALTORGB':
                for el in n.color_ramp.elements:
                    el.color=(*[v*gain for v in el.color[:3]],1.)
            if n.type=='BSDF_PRINCIPLED':
                n.inputs['Sheen Weight'].default_value=.25
                n.inputs['Sheen Roughness'].default_value=.76
                v=n.inputs['Base Color'];v.default_value=(*[x*gain for x in v.default_value[:3]],1.)
            if n.type=='BUMP':n.inputs['Strength'].default_value=.28
            if n.type=='MIX_SHADER':n.inputs[0].default_value=.48
        return new
    shell=dyed(cloth,'フード｜裏毛ニット',1.0)
    inside=dyed(lining,'フード｜内側の起毛',.45)
    edge=dyed(cloth,'フード｜折り返し',1.12)
    thread=dyed(cloth,'フード｜ステッチ',1.45)
    groove=dyed(cloth,'フード｜縫い目の落ち影',.53)
    # Sections sampled at the crossing, eyelet, shoulder, nape, centre back.
    # Coordinates run from the neck facing, over the drawstring channel, down
    # the loose fabric and back to the shoulder seam.
    front=[(.190,0,.200),(.246,0,.202),(.300,0,.209),(.346,0,.206),(.382,0,.210),(.407,0,.202),(.419,0,.187),(.421,0,.160),(.420,0,.143),(.427,0,.118),(.421,0,.093),(.406,0,.082),(.385,0,.085),(.340,0,.118),(.295,0,.167),(.243,0,.233)]
    cord=[(.152,.132,.275),(.201,.151,.256),(.259,.171,.236),(.306,.176,.242),(.338,.177,.257),(.363,.179,.256),(.388,.180,.227),(.404,.181,.190),(.411,.183,.165),(.407,.186,.141),(.391,.186,.119),(.367,.18,.108),(.341,.173,.121),(.309,.164,.148),(.252,.144,.199),(.187,.13,.246)]
    chest=[(.085,.212,.261),(.111,.253,.266),(.154,.296,.298),(.178,.333,.318),(.211,.347,.353),(.246,.352,.361),(.274,.362,.331),(.282,.379,.293),(.273,.397,.253),(.291,.408,.223),(.277,.419,.204),(.274,.424,.174),(.243,.420,.141),(.179,.375,.153),(.146,.312,.186),(.108,.245,.238)]
    shoulder=[(-.042,.252,.246),(-.064,.295,.278),(-.066,.368,.339),(-.079,.420,.368),(-.088,.472,.417),(-.075,.513,.427),(-.059,.552,.393),(-.038,.572,.344),(-.035,.562,.303),(-.061,.593,.270),(-.060,.610,.224),(-.045,.586,.186),(-.048,.535,.142),(-.037,.451,.150),(-.030,.375,.179),(-.043,.306,.213)]
    back=[(-.174,.207,.244),(-.214,.262,.272),(-.252,.334,.355),(-.288,.373,.396),(-.324,.413,.439),(-.369,.432,.439),(-.408,.447,.399),(-.431,.457,.331),(-.451,.451,.244),(-.452,.488,.173),(-.448,.491,.099),(-.428,.445,.051),(-.395,.379,.044),(-.315,.324,.105),(-.269,.265,.155),(-.209,.23,.224)]
    fold=[(-.218,.109,.243),(-.262,.137,.269),(-.315,.182,.348),(-.376,.204,.375),(-.427,.216,.411),(-.463,.229,.405),(-.501,.242,.353),(-.539,.265,.249),(-.544,.299,.128),(-.568,.323,.061),(-.580,.309,-.048),(-.545,.238,-.133),(-.490,.186,-.152),(-.424,.143,-.067),(-.352,.133,.063),(-.274,.117,.183)]
    center=[(-.221,0,.243),(-.274,0,.253),(-.345,0,.325),(-.406,0,.350),(-.455,0,.396),(-.495,0,.374),(-.545,0,.31),(-.579,0,.188),(-.587,0,.066),(-.607,0,-.017),(-.611,0,-.132),(-.565,0,-.229),(-.514,0,-.251),(-.454,0,-.12),(-.347,0,.043),(-.262,0,.184)]
    control=np.array([front,cord,chest,shoulder,back,fold,center])
    control=np.concatenate((control,control[-2:0:-1]*[1,-1,1]))
    def cubic(a,steps):
        f=np.arange(len(a)*steps)/steps
        i=f.astype(int);t=(f-i)[:,None,None]
        p,q,r,s=(a[(i+j)%len(a)] for j in [-1,0,1,2])
        return q+.5*t*((r-p)+t*((2*p-5*q+4*r-s)+t*(3*(q-r)+s-p)))
    ring=16;cross=6
    grid=cubic(cubic(control,ring).transpose(1,0,2),cross)
    nr,nc=grid.shape[:2]
    u,v=np.meshgrid(np.arange(nc)*2*np.pi/nc,np.arange(nr)/cross)
    c=np.cos(u);si=np.sin(u)
    out=smooth(3,5,v)*smooth(14,11,v)
    hang=smooth(.94,.3,c)*smooth(0,4,v)*smooth(15.8,12,v)
    # Fold bunching near the shoulders, a diagonally tensioned inside edge,
    # and a centre seam controlling the fall of the back panel.
    wave=.017*np.sin(5*u+.46*v)+.009*np.sin(8*u-.34*v+.35)
    pinch=gauss((v-8.5-.65*np.sin(4*u+.31))/.55)
    dr=hang*(wave-.029*pinch+.011*np.sin(12*u+.31*v)*gauss((v-4)/2.0))
    dr+=.009*np.sin(3*u+v*.55)*out*smooth(.99,.70,c)
    dr-=.011*gauss((u-np.pi)/.034)*out
    fluting=gauss((v-6.5-.95*np.sin(3*u))/.62)*gauss((c-.31)/.41)
    dr-=.017*fluting
    grid[:,:,0]+=c*dr
    grid[:,:,1]+=si*dr
    grid[:,:,2]-=.018*fluting
    grid[:,:,2]+=hang*(.018*np.sin(3*u+.24*v)-.011*np.sin(5*u+.41*v))
    grid[:,:,2]+=.016*np.sin(u*5.)*smooth(.4,.96,c)*out*gauss((v-5.)/2.4)
    # Move the top of the garment down into the neckline so no cut edge is exposed.
    torso=O['パーカー本体｜身頃']
    def set_all(obj,offset):
        m=obj.data
        if m.shape_keys:
            for k in m.shape_keys.key_blocks:write(k.data,read(k.data)+offset)
        write(m.vertices,read(m.vertices)+offset);m.update()
    p=read(torso.data.vertices);off=np.zeros_like(p)
    off[:,2]=-.059*smooth(.204,.303,p[:,2])*smooth(.00,.17,p[:,0])
    set_all(torso,off)
    # Integral welt and twin lines of topstitching. All are part of the same
    # rigged garment and share exactly the same deformation coordinates.
    def normal(a):
        return unit(np.cross(np.roll(a,-1,0)-np.roll(a,1,0),np.roll(a,-1,1)-np.roll(a,1,1)))
    n=normal(grid)
    for y in [4.32,6.48,8.88]:
        grid-=n*(.0039*gauss((v-y)/.163))[:,:,None]
    n=normal(grid)
    P=[grid.reshape(-1,3)];UV=[np.stack([u.ravel()/(2*np.pi),v.ravel()/16],axis=1)]
    ff=[];mi=[]
    for j in range(nr):
        pos=j/cross
        for k in range(nc):
            a=j*nc+k;b=j*nc+(k+1)%nc
            ff.append((a,(a+nc)%(nr*nc),(b+nc)%(nr*nc),b))
            mi.append(1 if pos<4.33 else (2 if pos<6.5 else 0))
    def seam(points,normals,uv,r,slot):
        start=sum(len(a) for a in P)
        tang=unit(np.roll(points,-1,0)-np.roll(points,1,0))
        b=unit(np.cross(tang,normals));a=unit(np.cross(b,tang))
        step=7;phi=np.arange(step)*math.tau/step
        ring=points[:,None,:]+r*(a[:,None,:]*np.cos(phi)[None,:,None]+b[:,None,:]*np.sin(phi)[None,:,None])
        P.append(ring.reshape(-1,3));UV.append(np.repeat(uv,step,axis=0))
        for j in range(len(points)):
            for k in range(step):
                v0=start+step*j;v1=start+step*((j+1)%len(points))
                ff.append((v0+k,v0+(k+1)%step,v1+(k+1)%step,v1+k));mi.append(slot)
    coords=UV[0].reshape(nr,nc,2)
    for j,rad,slot in [(26,.0026,4),(28,.00165,3),(38,.0016,3),(39,.0027,4),(53,.0021,4)]:
        seam(grid[j]+.0004*n[j],n[j],coords[j],rad,slot)
    for k in [nc//2-1,nc//2+1]:seam(grid[:,k],n[:,k],coords[:,k],.0019,3)
    P=np.concatenate(P);uv=np.concatenate(UV)
    for mod in list(hood.modifiers):
        if mod.type!='ARMATURE':hood.modifiers.remove(mod)
    mesh=bpy.data.meshes.new('フード｜肩の返しと背面の落ち込み')
    hood.data=mesh;mesh.from_pydata(P.tolist(),[],ff);mesh.update()
    for mat in [shell,inside,edge,thread,groove]:mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',np.array(mi,np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(ff),bool))
    luv=mesh.uv_layers.new(name='UV Map')
    luv.data.foreach_set('uv',uv[np.array(ff).ravel()].astype(np.float32).ravel())
    hood.vertex_groups.clear()
    hood.vertex_groups.new(name='Chest').add(list(range(len(P))),1.,'REPLACE')
    # Free fabric is weighted away from the fixed neckline and eyelets.
    ua,va=uv.T;cos=np.cos(ua*math.tau);sin=np.sin(ua*math.tau)
    free=smooth(.94,.08,cos)*smooth(.005,.32,va)*smooth(.995,.76,va)
    low=free*smooth(.29,-.21,P[:,2])*smooth(-.28,-.51,P[:,0])
    pin=hood.vertex_groups.new(name='首回りとハトメの縫い留め')
    for w in np.unique(np.round(1-free,2)):
        if w>0:pin.add(np.flatnonzero(np.round(1-free,2)==w).tolist(),w,'REPLACE')
    hood.shape_key_add(name='Basis',from_mix=False)
    for name,delta in [
        ('布の横揺れ',np.stack([-.014*sin*free,.026*free+.046*low,.018*sin*free],axis=1)),
        ('背面のたわみ',np.stack([-.025*free-.034*low,.014*free*sin,-.012*free-.025*low],axis=1))]:
        k=hood.shape_key_add(name=name,from_mix=False);k.slider_min=-1;k.value=0.
        write(k.data,P+delta)
    # Locate both metal eyelets on the sloping fabric and bring the woven
    # drawstring ends forward through them, above the original simulation pins.
    for label,sign in [('L',1),('R',-1)]:
        eye=O['紐の入口の縫い輪.'+label]
        p=read(eye.data.vertices);center=p.mean(0)
        origin=np.array([.417,sign*.184,.163])
        q=p-center
        q[:,0]-=.26*sign*q[:,1]+.07*q[:,2]
        write(eye.data.vertices,origin+q);eye.data.update()
        cord=O['平たいフードの紐.'+label]
        mod=next(m for m in cord.modifiers if m.type=='CLOTH')
        cache=mod.point_cache
        if cache.is_baked:
            bpy.context.view_layer.objects.active=cord
            with bpy.context.temp_override(object=cord,active_object=cord,point_cache=cache):
                bpy.ops.ptcache.free_bake()
        p=read(cord.data.vertices);j=np.arange(len(p))//9
        d=p[:,1]-p[:,1].reshape(-1,9)[j,4]
        q=p.copy()
        q[:,2]-=.030*smooth(12,0,j)
        fac=smooth(8,1,j)
        q[:,0]+=fac*(.421+.012*np.sin(np.minimum(1,j/6)*math.pi)-.23*sign*d-p[:,0])
        q[:,0]-=.0075*(j==0)
        set_all(cord,q-p)
        bakes.append((cord,mod))
    # Close the neck-facing with a ribbed seam following the actual neck contour.
    vv=[];ff=[];ids=[]
    for j,(rx,ry,z) in enumerate([(.157,.174,.293),(.187,.212,.304),(.198,.233,.306),(.210,.253,.295),(.224,.276,.277),(.246,.307,.251),(.26,.331,.219)]):
        for i in range(nc):
            a=math.tau*i/nc;c,s=math.cos(a),math.sin(a)
            rib=.0013*math.cos(72*a)
            vv.append((-.014+(rx+rib)*c-.042*max(0,-c), (ry+rib)*s, z-.075*max(0,c)**5+.042*max(0,-c)+.005*math.sin(3*a)))
            if j:
                k=nc*j+i;kn=nc*j+(i+1)%nc
                ff.append((k-nc,k,kn,kn-nc));ids.append(0 if j<=3 else 1)
    m=bpy.data.meshes.new('首ぐりのリブ')
    m.from_pydata(vv,[],ff);m.update();m.materials.append(inside);m.materials.append(cloth)
    for f,k in zip(m.polygons,ids):f.use_smooth=True;f.material_index=k
    band=eye.copy();band.data=m;band.name='首ぐり｜リブと見返し'
    eye.users_collection[0].objects.link(band)
    band.vertex_groups.clear();band.vertex_groups.new(name='Chest').add(list(range(len(vv))),1.,'REPLACE')
    band.modifiers.new('折り厚','SOLIDIFY').thickness=.006
    # The garment is driven by a native low resolution cloth proxy.
    # The front eyelet channel, inner neckline and shoulder contact are pinned.
    proxygrid=grid[::4,::4]
    nrow,ncol=proxygrid.shape[:2]
    proxyfaces=[]
    for j in range(nrow):
        for i in range(ncol):
            ix=j*ncol+i;nx=j*ncol+(i+1)%ncol
            proxyfaces.append((ix,(ix+ncol)%(nrow*ncol),(nx+ncol)%(nrow*ncol),nx))
    m=bpy.data.meshes.new('フードの布シミュレーション')
    m.from_pydata(proxygrid.reshape(-1,3).tolist(),[],proxyfaces);m.update()
    sim=O.new('クロス｜フードの内側',m)
    hood.users_collection[0].objects.link(sim);sim.parent=rig;sim.hide_render=True;sim.display_type='WIRE'
    sim.vertex_groups.new(name='Chest').add(list(range(nrow*ncol)),1.,'REPLACE')
    anchor=sim.vertex_groups.new(name='縫い目と肩の支持')
    weights=(1.-free[:nr*nc].reshape(nr,nc)[::4,::4]*(.47+.50*smooth(-.29,-.58,proxygrid[:,:,0]))).ravel()
    for i,w in enumerate(weights):anchor.add([i],float(w),'REPLACE')
    arm=sim.modifiers.new('操作リグ','ARMATURE');arm.object=rig
    cl=sim.modifiers.new('肩にかかるフードの重さ','CLOTH')
    c=cl.settings;c.quality=7;c.mass=.035;c.air_damping=3.0;c.bending_stiffness=1.55;c.bending_damping=.65
    c.tension_stiffness=46;c.compression_stiffness=43;c.shear_stiffness=30
    c.vertex_group_mass=anchor.name;c.pin_stiffness=1.0;c.effector_weights.gravity=.28
    cl.collision_settings.use_collision=False
    cl.point_cache.frame_start=1;cl.point_cache.frame_end=92;cl.point_cache.use_disk_cache=False
    # Bilinear sampling also works on tightly folded sections where closest
    # surface binding would assign topstitches to the opposite side of a fold.
    rest=sim.copy();rest.name='クロス｜フードの基準'
    hood.users_collection[0].objects.link(rest)
    rest.modifiers.remove(next(m for m in rest.modifiers if m.type=='CLOTH'))
    rest.hide_set(True)
    group=bpy.data.node_groups.new('フード｜布の変位を裏地と縫い目へ','GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):group.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n=group.nodes.new(kind);n.location=(x,y);return n
    link=group.links.new
    src=node('NodeGroupInput',180,300)
    dest=node('NodeGroupOutput',860,300)
    put=node('GeometryNodeSetPosition',635,300)
    link(src.outputs[0],put.inputs['Geometry']);link(put.outputs[0],dest.inputs[0])
    pos=node('GeometryNodeInputPosition',-1330,285).outputs[0]
    geos=[]
    for n,o in enumerate([sim,rest]):
        obj=node('GeometryNodeObjectInfo',-1560,-n*330)
        obj.inputs['Object'].default_value=o
        obj.transform_space='RELATIVE'
        geos.append(obj.outputs['Geometry'])
    def named(title,t,x,y,values):
        a=mesh.attributes.new(title,t,'POINT')
        a.data.foreach_set('value',np.ascontiguousarray(values,dtype=np.int32 if t=='INT' else np.float32))
        n=node('GeometryNodeInputNamedAttribute',x,y);n.data_type=t;n.inputs['Name'].default_value=title
        return n.outputs['Attribute']
    U=ua*ncol;V=va*nrow
    fu=U%1;fv=V%1
    prev=None
    for k,(du,dv,w) in enumerate([(0,0,(1-fu)*(1-fv)),(1,0,fu*(1-fv)),(1,1,fu*fv),(0,1,(1-fu)*fv)]):
        y=-k*585
        index=named('格子'+str(k),'INT',-1050,y,(np.floor(V)+dv)%nrow*ncol+(np.floor(U)+du)%ncol)
        gain=named('影響'+str(k),'FLOAT',-620,y-314,w*free)
        diff=node('ShaderNodeVectorMath',-605,y);diff.operation='SUBTRACT'
        for n,geometry in enumerate(geos):
            sample=node('GeometryNodeSampleIndex',-833,y-n*267)
            sample.data_type='FLOAT_VECTOR';sample.domain='POINT'
            link(geometry,sample.inputs['Geometry']);link(pos,sample.inputs['Value']);link(index,sample.inputs['Index'])
            link(sample.outputs[0],diff.inputs[n])
        product=node('ShaderNodeVectorMath',-395,y);product.operation='SCALE'
        link(diff.outputs[0],product.inputs[0]);link(gain,product.inputs['Scale'])
        if prev is None:prev=product.outputs[0]
        else:
            add=node('ShaderNodeVectorMath',-162+185*(k-1),y*.28)
            add.operation='ADD';link(prev,add.inputs[0]);link(product.outputs[0],add.inputs[1]);prev=add.outputs[0]
    link(prev,put.inputs['Offset'])
    deform=hood.modifiers.new('クロス｜縫い目と裏地へ転送','NODES')
    deform.node_group=group
    bakes.insert(0,(sim,cl))
    bpy.context.view_layer.objects.active=rig
build_hood()
