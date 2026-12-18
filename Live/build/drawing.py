"""Accessories and neckline of the revised notebook sketch."""
from mathutils import Matrix
def draw_props():
    ring=O['天使の輪｜平たい造形']
    stem=O['輪の支柱｜髪に固定']
    rot=Matrix.Rotation(math.radians(18),3,'Y')@Matrix.Rotation(math.radians(-8),3,'X')
    for p in ring.data.vertices:
        local=rot.inverted()@(p.co-Vector((-.045,.045,1.803)))
        local.x*=1.39;local.y*=1.414;local.z*=1.32
        p.co=Vector((-.026,-.028,1.809))+Matrix.Rotation(math.radians(13),3,'Y')@local
    for i,v in enumerate(stem.data.vertices):
        u=i//12/3
        angle=i%12*pi/6
        v.co=(-.037-.329*u+.018*math.cos(angle),-.048+.024*math.sin(angle),1.457+.428*u+.012*math.cos(angle))
    stem.data.materials[0]=ring.data.materials[1]
    c=O['マシュマロ｜笑顔の浮遊']
    top=c.copy();top.name='マシュマロ｜おやすみの浮遊'
    c.users_collection[0].objects.link(top)
    for child in list(c.children):
        other=child.copy()
        child.users_collection[0].objects.link(other)
        other.parent=top
        other.name=child.name.replace('笑顔','おやすみ')
        if '表情面' in child.name:
            other.data=other.data.copy()
            mat=child.data.materials[0].copy()
            mat.name='マシュマロ｜おやすみ顔'
            im=bpy.data.images.new('おやすみ顔 RGBA',256,256,alpha=True)
            yy,xx=np.mgrid[-1:1:256j,-1:1:256j]
            pixels=np.zeros((256,256,4),np.float32)
            pixels[:,:,:3]=linear('684659')
            u=(abs(xx)-.34)/.193
            eyes=(1-smooth(.037,.082,abs(yy-.17-.105*u*u)))*(1-smooth(.8,1,abs(u)))
            lips=1-smooth(.84,1.04,((yy+.24)/.1)**2+(xx/.14)**2)
            pixels[:,:,3]=np.maximum(eyes,lips)
            im.pixels.foreach_set(pixels.ravel());im.update();im.pack()
            next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE').image=im
            other.data.materials[0]=mat
    for n,(o,y,z,tilt) in enumerate([(c,-.262,2.145,.39),(top,.042,2.218,.04),(O['マシュマロ｜悲しい顔の浮遊'],.211,2.056,-.27)]):
        o.scale=(.71,.71,.81)
        for fc in o.animation_data.drivers:
            i=fc.array_index
            if fc.data_path=='location':
                fc.driver.expression=f'{(.021+n*.065,y,z)[i]}+value*{(.04,.048,.039)[i]}*sin(frame*{(.066,.067,.112)[i]}+{n*2.8+i*.55})'
            elif fc.data_path=='rotation_euler':
                fc.driver.expression=f'{(tilt,.03,.04)[i]}+value*.155*sin(frame*.082+{i+n})'
    for i in range(8):
        anchor=O[f'黒い液体 {i+1}｜周回']
        for fc in anchor.animation_data.drivers:
            if fc.data_path=='location' and fc.array_index==2:fc.driver.expression+='+.061'
        anchor.scale=(1.12,1.14,1.20)
    # The revised print uses a single, rounded G. Keep the old UV layout for swapping.
    fabric=O['パーカー本体｜身頃']
    mat=fabric.data.materials[1]
    dec=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and n.image.name=='胸プリント RGBA')
    dec.label='差し替え用 ｜ G 胸プリント'
    im=bpy.data.images.new('胸プリント｜G RGBA',1024,512,alpha=True)
    yy,xx=np.mgrid[0:1:512j,0:1:1024j]
    xx=(xx-.50)*.925/.151; yy=(yy-.49)*.347/.144
    rad=(abs(xx)**2.44+abs(yy)**2.44)**(1/2.44)
    band=(1-smooth(.976,1.,rad))*smooth(.414,.44,rad)
    band*=1-smooth(.038,.064,yy)*(1-smooth(.266,.29,yy))*smooth(.0,.025,xx)
    band=np.maximum(band,(1-smooth(.95,.98,xx))*smooth(.02,.05,xx)*smooth(-.25,-.22,yy)*(1-smooth(.127,.154,yy)))
    band=np.maximum(band,smooth(.560,.58,xx)*(1-smooth(.95,.98,xx))*smooth(-1,-.975,yy)*(1-smooth(-.1,-.08,yy)))
    pix=np.ones((512,1024,4),np.float32)
    pix[:,:,:3]=linear('514058')
    pix[:,:,3]=band*(.965+.029*np.cos(4.9*xx+324*yy)*np.sin(585*xx))
    im.pixels.foreach_set(pix.ravel());im.update();im.pack();dec.image=im
    for label in 'LR':
        ribbon=O['平たいフードの紐.'+label]
        ribbon.data.materials[0]=bpy.data.materials['リブ・縫い目']
    hood=O['フード｜重ねた布と裏地']
    for key in hood.data.shape_keys.key_blocks:
        for i,p in enumerate(key.data):
            theta=(i%80)*math.tau/80
            front=max(0,math.cos(theta))
            amount=math.sin(pi*(i//80)/31)
            p.co.y*=1+.118*amount
            p.co.x+=front**2*.095*amount
            p.co.z+=.024*amount-.146*front**4*amount+.019*math.sin(5*theta)*amount
    write(hood.data.vertices,read(hood.data.shape_keys.key_blocks[0].data))
    # Roll the front lip of the hood around the neckline into a folded V.
    vv=[];ff=[];uv0=[]
    for i in range(109):
        q=2*i/108-1;u=abs(q)
        for k in range(18):
            a=k*math.tau/18
            rad=(1-smooth(.73,1,u)*.94)*(.075+.010*math.cos(5*q))
            y=.554*q
            z=.160+.232*(math.sqrt(q*q+.03)-.173)+.007*q+.008*math.sin(9*q)
            x=.365-.508*q*q+.016*math.sin(6*q)
            vv.append((x+rad*math.cos(a),y,z+rad*math.sin(a)))
            uv0.append((i/108,k/18))
    ff=arc_faces(109,18)
    fold=O.new('フード｜前に返る襟',bpy.data.meshes.new('返し'))
    hood.users_collection[0].objects.link(fold)
    mesh_with_uv(fold,vv,[tuple(reversed(f)) for f in ff],uv0,hood.data.materials[0])
    fold.vertex_groups['Head'].name='Chest'
    for path in ('hide_render','hide_viewport'):
        drv=fold.driver_add(path).driver
        var=drv.variables.new();var.name='v';var.type='SINGLE_PROP';var.targets[0].id=rig
        var.targets[0].data_path=rig.pose.bones['Chest'].path_from_id('["Hoodie"]')
        drv.expression='v<.5'
    for label,sign in [('L',1),('R',-1)]:
        eyelet=O['紐の入口の縫い輪.'+label]
        for v in eyelet.data.vertices:
            v.co.x+=.128
            v.co.z-=.036
    s.camera.data.ortho_scale=2.94
    s.camera.location.z+=.023
draw_props()
# Register the new guide by its crown and chin. The source photo is packed in
# the project so orthographic alignment can be checked offline.
guide=Path(__file__).with_name('0201_reference.png')
if guide.exists():
    refart=bpy.data.images.load(str(guide))
    refart.pack()
    scale=(1.486-.46)/(1128-552)
    trace=O.new('改訂原画｜IMG_0201・正面に重ねる',None)
    O['原画の左下｜不透明度30%'].users_collection[0].objects.link(trace)
    trace.empty_display_type='IMAGE';trace.data=refart
    trace.empty_display_size=1800*scale
    trace.use_empty_image_alpha=True;trace.color=(1,1,1,.32)
    trace.empty_image_depth='FRONT'
    trace.rotation_euler=O['原画照合｜左下の正面・正投影'].rotation_euler
    trace.location=(.86,(refart.size[0]/2-413)*scale,1.486-(900-552)*scale)
    trace.hide_render=True;trace.hide_set(True)
for doc in bpy.data.texts:
    if doc.name=='使い方':
        doc.from_string(doc.as_string().replace('配信用 v3','配信用 v4').replace('マシュマロ2種','マシュマロ3種').replace('素体のデータ','頭部と上半身のデータ'))
head.name='頭部｜原画0201'
