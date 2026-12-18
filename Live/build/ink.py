"""Surface-following stream, with a small meniscus, stretched tip and free droplet."""
def face_link(key,shape):
    drv=key.driver_add("value").driver
    var=drv.variables.new();var.name='amount';var.type='SINGLE_PROP'
    var.targets[0].id=rig;var.targets[0].data_path=rig.pose.bones['Face controls'].path_from_id('["'+shape+'"]')
    drv.expression='amount'
def mesh_with_uv(obj,positions,faces,uvcoords,mat):
    new=bpy.data.meshes.new(obj.name)
    obj.data=new
    new.from_pydata(positions,[],faces);new.update()
    new.materials.append(mat)
    new.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    layer=new.uv_layers.new(name="UV Map")
    for l in new.loops:layer.data[l.index].uv=uvcoords[l.vertex_index]
    obj.vertex_groups.clear()
    obj.vertex_groups.new(name='Head').add(list(range(len(positions))),1.,'REPLACE')
    obj.parent=rig
    mod=obj.modifiers.get('操作リグ') or obj.modifiers.new('操作リグ','ARMATURE')
    mod.object=rig
def arc_faces(count,sides):
    return [(j*sides+i,j*sides+(i+1)%sides,(j+1)*sides+(i+1)%sides,(j+1)*sides+i)
      for j in range(count-1) for i in range(sides)]
def stream():
    liquid=O['口から連続して流れる黒い液体']
    mat=liquid.data.materials[0]
    sides=16
    a=np.arange(sides)*math.tau/sides
    frames={}
    # Use identical surface coordinates in every phoneme. The last samples curl
    # under the chin before the stream detaches under gravity.
    trace=[]
    for j in range(j0,-1,-1):
        t=(z0-levels[j])/(z0-.472)
        if t>1.0:break
        ty=.067+.0013*math.sin(5*t)-.010*smooth(.52,1,t)
        yline=base_y[j,c0:c0+N//4]
        col=np.interp(ty,yline,np.arange(len(yline)))
        i=int(col)
        trace.append((idx[j,c0+i],idx[j,c0+i+1],col-i,t))
    for name in shapes:
        xyz=read(head.data.shape_keys.key_blocks[name].data)
        points=[]
        for i0,i1,f,t in trace:
            pt=(1-f)*xyz[i0]+f*xyz[i1]
            points.append(pt)
        points=np.array(points)
        points[0,2]+=.003
        axis=np.gradient(points,axis=0)
        axis/=np.maximum(1e-9,np.linalg.norm(axis,axis=1))[:,None]
        rings=[]
        for j,(pt,tangent) in enumerate(zip(points,axis)):
            t=trace[j][3]
            normal=np.cross(tangent,[0,1,0])
            normal/=np.linalg.norm(normal)
            lat=np.cross(tangent,normal)
            width=.0100-.0039*smooth(.0,.66,t)+.0006*math.sin(t*8)
            depth=.0037+.0017*smooth(.73,1.,t)
            center=pt+normal*.001
            rings.append(center+normal[None,:]*np.cos(a)[:,None]*depth+lat[None,:]*np.sin(a)[:,None]*width)
        tip=points[-1].copy()
        for step in range(1,21):
            t=step/20
            pt=tip+np.array([-.0047*(1-math.exp(-8*t)),.0015*t,-.057*t])
            radius=(.0054-.0023*math.sin(t*pi)+.0079*math.exp(-((t-.81)/.21)**2))*math.sqrt(max(.0002,1-smooth(.83,1,t)))
            rings.append(pt+np.column_stack([np.cos(a),-np.sin(a),np.zeros_like(a)])*radius)
        frames[name]=np.array(rings)
    n=len(frames['Basis'])
    quads=arc_faces(n,sides)
    quads.extend([tuple(range(sides-1,-1,-1)),tuple(range((n-1)*sides,n*sides))])
    mesh_with_uv(liquid,frames['Basis'].reshape(-1,3).tolist(),quads,[(i/sides,1-j/(n-1)) for j in range(n) for i in range(sides)],mat)
    for name,arr in frames.items():
        key=liquid.shape_key_add(name=name,from_mix=False)
        write(key.data,arr)
        if name!='Basis':face_link(key,name)
    # During a 2 second cycle the end gathers, elongates and pinches off.
    cycle='((frame+10)%48/48)'
    base=frames['Basis']
    short=base.copy()
    pivot=base[-21].mean(axis=0)
    for i in range(1,21):
        t=i/20
        short[i-21,:,2]+=.034*t
        short[i-21,:,:2]=pivot[:2]+(short[i-21,:,:2]-pivot[:2])*(1-.67*t)
    k=liquid.shape_key_add(name="雫の伸縮",from_mix=False)
    write(k.data,short)
    k.driver_add('value').driver.expression='min(1,max(0,(1-'+cycle+'*1.32)))'
    # Detached bead has a short downward arc after each release.
    bead=O.new('顎から落ちる雫',bpy.data.meshes.new('雫'))
    liquid.users_collection[0].objects.link(bead)
    b=[]
    for j in range(21):
        phi=.002+(math.pi-.004)*j/20
        radius=.0093*math.sin(phi)*(1-.24*math.cos(phi))
        b.extend([tuple(pivot+np.array([-.005+radius*math.cos(u),.0015-radius*math.sin(u),-.049+.013*math.cos(phi)])) for u in a])
    mesh_with_uv(bead,b,arc_faces(21,sides)+[tuple(range(sides-1,-1,-1)),tuple(range(20*sides,21*sides))],[(i/sides,1-j/20) for j in range(21) for i in range(sides)],mat)
    for name,arr in frames.items():
        k=bead.shape_key_add(name=name,from_mix=False)
        write(k.data,np.array(b)+arr[-21].mean(axis=0)-pivot)
        if name!='Basis':face_link(k,name)
    k=bead.shape_key_add(name="落下",from_mix=False)
    write(k.data,np.array(b)-[.0,0,.212])
    k.driver_add('value').driver.expression='min(1,('+cycle+'/.18)**2)'
    k=bead.shape_key_add(name="雫を隠す",from_mix=False)
    write(k.data,np.tile(np.mean(b,axis=0),(len(b),1)))
    k.driver_add('value').driver.expression='max(0,min(1,('+cycle+'-.105)/.075))'
stream()
