"""Stylized eye maps with a circular, low-contrast iris and a drooping outer lid."""
def linear(code):
    return np.array([(int(code[i:i+2],16)/255)**2.2 for i in (0,2,4)],np.float32)
def eye_map(kind):
    size=640
    x,y=np.meshgrid(*[np.linspace(-1,1,size,dtype=np.float32)]*2)
    image=np.zeros((size,size,4),np.float32)
    def paint(color,alpha):
        opacity=np.clip(alpha,0,1)
        c=linear(color) if isinstance(color,str) else color
        image[:,:,:3]+=opacity[:,:,None]*(c-image[:,:,:3])
        image[:,:,3]+=opacity*(1-image[:,:,3])
    def line(a,b,c,w0,w1,color,weight=1):
        dist=np.full(x.shape,100.)
        for t in np.linspace(0,1,105):
            p=[(1-t)**2*a[i]+2*t*(1-t)*b[i]+t*t*c[i] for i in [0,1]]
            r=w0*(1-t)+t*w1
            dist=np.minimum(dist,(x-p[0])**2+(y-p[1])**2-r*r)
        paint(color,(1-smooth(-.0006,.001,dist))*weight)
    # x runs from the bridge toward the ear on both UV islands.
    q=(x-.002)/.792
    top=.055+.502*np.maximum(0,1-q*q)**.66-.115*q-.11*np.maximum(q,0)**3
    lower=-.393+.200*q*q-.116*q
    outline=smooth(-.025,.024,top-y)*smooth(-.024,.027,y-lower)*(1-smooth(.903,1.02,abs(q)))
    if kind=='iris':
        dx=x+.008
        dy=y-.142
        rad=np.sqrt((dx/.463)**2+(dy/.484)**2)
        # Haze over a round pupil. No white points, vertical slit or specular lobes.
        rim=1-smooth(.965,1.015,rad)
        veil=.075*np.sin(16*dx-3*y)*np.sin(14*y+2*dx)+.036*np.sin(33*dx+16*y)*np.cos(25*y-8*dx)
        fibers=.031*np.sin(41*np.arctan2(dy,dx)+rad*6)*smooth(.38,.8,rad)
        tone=np.clip(.87*(1-smooth(-.45,.48,y))+.10*rad+veil+fibers,0,1)
        tint=linear("868092")+(linear("D1C9D1")-linear("868092"))*tone[:,:,None]
        paint("767181",rim)
        paint(tint,rim*(1-smooth(.73,1.,rad)))
        paint("8B8397",.35*(1-smooth(.30,.72,rad)))
    elif kind=='aperture':
        paint("FFFFFF",outline*smooth(.067,.106,top-y)*smooth(-.005,.035,y-lower))
    else:
        shadow=gauss((x-.03)/.64)*gauss((y+.524-.09*x*x)/.159)
        paint("856883",shadow*.34)
        paint("BD8791",shadow*.105)
        paint("FBF1EE",outline)
        paint("987684",outline*(1-smooth(.07,.42,top-y))*.73)
        paint("7B5665",.30*(1-smooth(.01,.039,abs(y-lower)))*smooth(-.63,-.30,x)*(1-smooth(.6,.78,x)))
        for start,finish,dy,curv in [(-.51,.35,-.469,.112),(-.29,.52,-.517,.086),(-.49,.26,-.556,.145),(-.19,.48,-.586,.134),(-.16,.26,-.631,.081),(-.03,.37,-.675,.077)]:
            t2=np.clip((x-start)/(finish-start),0,1)
            y2=dy-curv*2.8*t2*(1-t2)-.15*t2+.073
            mask=(1-smooth(.003,.012,abs(y-y2)))*np.sin(np.pi*t2)**2
            paint("8A6273",mask*.52)
        # A single weighted stroke replaces the angular swept wing.
        line((-.733,.172),(-.58,.513),(-.16,.555),.018,.089,"29232F")
        line((-.16,.555),(.548,.609),(.773,-.137),.089,.064,"29232F")
        line((.773,-.137),(.815,-.231),(.818,-.31),.064,.004,"29232F")
        line((.516,.335),(.689,.311),(.849,.256),.059,.003,"29232F")
        line((.685,.074),(.803,.036),(.892,-.04),.028,.002,"302936")
    a=image[:,:,3]
    np.divide(image[:,:,:3],a[:,:,None],out=image[:,:,:3],where=a[:,:,None]>1.e-6)
    label={'iris':'曇り瞳・光点なし','base':'上まつげと目の下の影','aperture':'目の開口'}[kind]
    art=bpy.data.images.new(label+' RGBA',size,size,alpha=True)
    art.alpha_mode='STRAIGHT';art.colorspace_settings.name='sRGB'
    art.pixels.foreach_set(image.ravel());art.update();art.pack()
    return art
for src,kind in [('仮の瞳 RGBA','iris'),('白目とまつげ RGBA','base'),('目の開口マスク RGBA','aperture')]:
    prior=bpy.data.images[src]
    prior.user_remap(eye_map(kind))
    bpy.data.images.remove(prior)
for suffix in ('L','R'):
    eye=O['目のメッシュ.'+suffix]
    shader=next(node for node in eye.data.materials[0].node_tree.nodes if node.type=='BSDF_PRINCIPLED')
    shader.inputs["Specular IOR Level"].default_value=0
    shader.inputs["Roughness"].default_value=1.
    shader.inputs["Emission Strength"].default_value=.20
# Keep the irises round through squints. Translate the UV about its centre
# before the cropped, unlit iris is mixed with the lash map.
def lid_pose():
    for suffix,sign in [('L',1),('R',-1)]:
        eye=O['目のメッシュ.'+suffix]
        keys=eye.data.shape_keys.key_blocks
        basis=read(keys[0].data)
        for prop in ('Brow In','Brow Sad'):
            k=eye.shape_key_add(name=prop+' '+suffix,from_mix=False)
            for v,b in zip(k.data,basis):
                x,y,z=b
                u=(sign*y-.164)/.11
                f=smooth(.774,.889,z)
                z+=(.030*u-.009 if prop=='Brow In' else -.025*u-.004)*f
                hit=tree.ray_cast((1,y,z),(-1,0,0))[0]
                v.co=(hit.x+.005 if hit else x,y,z)
            face_link(k,prop+' '+suffix)
        nt=eye.data.materials[0].node_tree
        iris=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image and n.image.name.startswith('曇り瞳'))
        src=iris.inputs[0].links[0].from_socket
        scale=nt.nodes.new('ShaderNodeVectorMath');scale.operation='MULTIPLY'
        scale.inputs[1].default_value=(1,1,1)
        offset=nt.nodes.new('ShaderNodeVectorMath');offset.operation='ADD'
        nt.links.new(src,scale.inputs[0]);nt.links.new(scale.outputs[0],offset.inputs[0]);nt.links.new(offset.outputs[0],iris.inputs[0])
        for socket,expr in [(scale.inputs[1],'1-.50*a+.25*b-.70*c'),(offset.inputs[1],'.235*a-.09*b+.31*c')]:
            d=socket.driver_add('default_value',1).driver
            for var,prop in zip('abc',('Squint','Wide','Blink')):
                v=d.variables.new();v.name=var;v.type='SINGLE_PROP'
                v.targets[0].id=rig;v.targets[0].data_path=rig.pose.bones['Face controls'].path_from_id('["'+prop+' '+suffix+'"]')
            d.expression=expr
lid_pose()
