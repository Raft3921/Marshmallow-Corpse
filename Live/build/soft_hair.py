"""Continuous crown and broad, curved locks. No polygonal sheet outlines."""
def hair_build():
    # The parent version keeps all old hair and materials intact.
    for o in list(s.objects):
        if o.name.startswith(('毛束｜','毛筋｜','地肌に沿う髪の土台')):
            bpy.data.objects.remove(o,do_unlink=True)
    hairmat=bpy.data.materials['髪｜白いベース'].copy()
    hairmat.name='白髪｜柔らかい根元と薄藤の毛先'
    nt=hairmat.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Specular IOR Level'].default_value=.25
    bs.inputs['Roughness'].default_value=.62
    bs.inputs['Anisotropic'].default_value=.0
    uv=nt.nodes.new('ShaderNodeUVMap');uv.uv_map='UV Map'
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation='B_SPLINE'
    el=ramp.color_ramp.elements
    el[0].color=(*linear('C6BBCA'),1);el[1].color=(*linear('BEB2C4'),1)
    for t,code in [(.13,'E4DDE7'),(.38,'FFF9FA'),(.63,'F7F2F6'),(.85,'DDD6E4')]:el.new(t).color=(*linear(code),1)
    nt.links.new(uv.outputs[0],sep.inputs[0]);nt.links.new(sep.outputs[0],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    nt.links.new(ramp.outputs[0],bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value=.066
    # Vary breadth with the crown's height; thin under the temples.
    dome=np.array([[.40,.29,.31,.33],[.59,.360,.399,.399],[.78,.435,.46,.443],[.91,.465,.476,.466],
       [1.055,.450,.478,.462],[1.196,.403,.421,.423],[1.315,.321,.354,.362],
       [1.39,.247,.276,.280],[1.448,.148,.172,.169],[1.477,.075,.090,.084],[1.488,.001,.001,.001]])
    def profile(z):
        vals=spline(np.clip(np.asarray(z),.40,1.488),dome)
        return np.moveaxis(vals,-1,0)
    def normal(v):
        return v/np.maximum(1e-8,np.linalg.norm(v,axis=-1,keepdims=True))
    def prop(key,channel,expr):
        drv=key.driver_add('value').driver
        var=drv.variables.new();var.name='v';var.type='SINGLE_PROP';var.targets[0].id=rig
        var.targets[0].data_path=rig.pose.bones['Hair controls'].path_from_id('["'+channel+'"]')
        drv.expression=expr
    def loft(name,folder,xyz,ns,ts,bone,amount,amp,phase):
        nr,nc=xyz.shape[:2]
        t=np.broadcast_to(ts[:,None],(nr,nc))
        m0=bpy.data.meshes.new(name)
        o=bpy.data.objects.new(name,m0)
        bpy.data.collections[folder].objects.link(o)
        coords=xyz.reshape(-1,3)
        polygons=arc_faces(nr,nc)
        # cross-sections run counterclockwise when viewed along the axis toward the root.
        if np.dot(np.cross(xyz[20,1]-xyz[20,0],xyz[21,0]-xyz[20,0]),ns[20,0])<0:
            polygons=[tuple(reversed(p)) for p in polygons]
        m0.from_pydata(coords.tolist(),[],polygons);m0.update()
        m0.polygons.foreach_set('use_smooth',np.ones(len(polygons),bool))
        m0.materials.append(hairmat)
        layer=m0.uv_layers.new(name='UV Map')
        ids=np.asarray(polygons).ravel()
        data=np.stack([t.ravel()[ids],(ids%nc)/nc],axis=1).astype(np.float32)
        layer.data.foreach_set('uv',data.ravel())
        m0.normals_split_custom_set_from_vertices(ns.reshape(-1,3).tolist())
        o.parent=rig
        root=o.vertex_groups.new(name='Head')
        sway=o.vertex_groups.new(name=bone)
        for j in range(nr):
            ids=list(range(j*nc,(j+1)*nc))
            w=float(smooth(.37,1,ts[j])*(.62 if amount>.2 else .34))
            root.add(ids,1-w,'REPLACE')
            if w:sway.add(ids,w,'REPLACE')
        mod=o.modifiers.new('操作リグ','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True
        if amount>0:
            o.shape_key_add(name='Basis',from_mix=False)
            k=o.shape_key_add(name='Length',from_mix=False)
            ext=smooth(.37,1,t.ravel())*amount
            moved=coords+np.stack([-.08*ext,ext*coords[:,1]*.26,-ext],axis=1)
            write(k.data,moved);prop(k,'Length','v')
            k=o.shape_key_add(name='Sway',from_mix=False);k.slider_min=-1
            delta=smooth(.34,1,t.ravel())*amp
            write(k.data,coords+np.stack([delta*.32,delta,-.10*delta],axis=1))
            prop(k,'Sway',f'v*sin(frame*.235+{phase:.4f})')
        return o
    # Underlayer. Its single unbroken surface carries the parting over the crown.
    ts=np.linspace(0,1,78)
    a=np.linspace(-pi,pi,160,endpoint=False)[None,:]
    limit=1.043-.565*smooth(.45,1.25,abs(a))+.056*smooth(1.39,2.6,abs(a))+.021*np.cos(a*17)*smooth(.75,1.45,abs(a))
    z=1.487-(1.487-limit)*ts[:,None]**1.42
    w,front,rear=profile(z)
    x=np.cos(a)*np.where(np.cos(a)>0,front,rear)
    y=np.sin(a)*w*(1-.107*smooth(1.444,.964,z))
    y*=1-.09*smooth(.73,.49,z)
    x*=1-.057*smooth(1.35,1.,z)
    x+=.087*smooth(.78,.52,z)*np.maximum(0,-np.cos(a))
    xyz=np.stack([x,y,z],axis=-1)
    unit=normal(xyz-[0.,0.,1.012])
    loft('白髪｜一続きの頭頂','髪',xyz,unit,ts,'Hair.Back',0,0,0)
    # Continuous cubic centre lines and oval sections with a vanishing root.
    def lock(label,folder,bone,guides,amount,amp,phase,frontal=True):
        g=np.asarray(guides,dtype=float)
        t=np.linspace(0,1,66)
        u=np.r_[0,np.cumsum(np.maximum(.045,np.linalg.norm(np.diff(g[:,:3],axis=0),axis=1)))]
        vals=spline(t,np.column_stack([u/u[-1],g]))
        p=vals[:,:3]
        width,depth=vals[:,3:].T
        tang=normal(np.gradient(p,axis=0))
        shell=normal(p-[0.,0.,1.012])
        shell[:,2]*=smooth(.86,1.21,p[:,2])
        shell=normal(shell)
        ext=normal(np.column_stack([np.ones(len(t)),.96*p[:,1],np.zeros(len(t))])) if frontal else shell
        side=normal(np.cross(tang,ext))
        forward=normal(np.cross(side,tang))
        phi=np.linspace(0,math.tau,22,endpoint=False)[None,:]
        si=np.sin(phi)[:,:,None];co=np.cos(phi)[:,:,None]
        xyz=p[:,None,:]+co*(width[:,None,None]*side[:,None,:])+si*(depth[:,None,None]*forward[:,None,:])
        nn=normal(co*side[:,None,:]*depth[:,None,None]+si*forward[:,None,:]*width[:,None,None])
        soft=(.085+.70*(1-smooth(.21,.71,t)))[:,None,None]
        guide=normal(xyz-np.array([0,0,1.012]))
        guide[:,:,2]*=smooth(.85,1.19,xyz[:,:,2])
        nn=normal(nn*(1-soft)+normal(guide)*soft)
        if not frontal:
            guide2=normal(xyz-np.array([0,0,.887]))
            guide2[:,:,2]*=.48
            nn=normal(.54*nn+.46*normal(guide2))
        if folder=='はね毛':nn=normal(nn*.38+np.array([.68,0,.20]))
        # Round the crown and bring each side into a single, egg-shaped envelope.
        x0,y0,z0=xyz.transpose(2,0,1)
        rho=np.sqrt((x0/.493)**2+(y0/.470)**2+((z0-.947)/.54)**2)
        amt=smooth(1.13,1.425,z0)*(1-smooth(1.465,1.506,z0))
        if folder!='はね毛':
            dz=np.maximum(0,rho-1.01)*.49*amt
            xyz-=normal(xyz-[0,0,.947])*dz[:,:,None]
        loft(label,folder,xyz,nn,t,bone,amount,amp,phase)
    # The back fans outward then tucks into the hood.
    for j,ang in enumerate(np.linspace(.77,2*pi-.77,23)):
        side=math.sin(ang);back=math.cos(ang)<-.48
        folder='後ろ髪・襟足' if back else ('左側の髪' if side>0 else '右側の髪')
        bone='Hair.Back' if back else ('Hair.L' if side>0 else 'Hair.R')
        end=.497+.049*math.sin(j*1.89)+.112*max(0,-math.cos(ang))
        if j in (0,22):end=.427
        guides=[]
        for z,dr,turn,wi,th in [(1.451,-.017,-.14,.009,.002),(1.32,-.006,-.10,.074,.021),
             (1.165,.000,-.058,.097,.026),(.968,.002,.0,.1,.028),
             (.799,.006,.035,.079,.024),(.692,.020,.040,.052,.020),
             (end+.064,.042,.001,.029,.012),(end,.032,-.069,.0004,.0003)]:
            w,front,rear=profile(z)
            f=ang+turn+.046*math.sin(j*2.34)*smooth(1.22,.57,z)
            x=(float(front if math.cos(f)>0 else rear)+dr)*math.cos(f)
            y=(float(w)+dr)*math.sin(f)
            if z<.7:
                x+=.067*smooth(.70,.53,z)*max(0,-math.cos(f))
                y+=.018*math.sin(j*3.82)*smooth(.75,.40,z)
            guides.append((x,y,z,wi,th))
        lock('後髪｜%02d'%j,folder,bone,guides,.39 if back else .30,.037,j*.42,False)
    # Broad offset fringe traced over the corrected sketch. Guides specify depth,
    # lateral position, height, half-width and thickness at each station.
    def bang(tag,path,suffix='R',length=.055):
        lock('白髪｜'+tag,'前髪','Hair.'+suffix,path,length,.013 if length<.1 else .022,len(tag))
    bang('中央の房',[(.014,-.054,1.473,.013,.004),(.227,-.041,1.410,.102,.020),(.387,-.041,1.294,.146,.036),
      (.467,-.040,1.12,.144,.041),(.491,-.024,.995,.123,.038),(.499,-.015,.915,.065,.027),(.496,-.005,.842,.0004,.0003)])
    bang('分け目の右',[(.045,.033,1.472,.008,.002),(.255,.076,1.388,.073,.022),(.401,.117,1.231,.092,.034),
      (.457,.142,1.092,.089,.031),(.458,.183,.980,.069,.023),(.427,.225,.932,.029,.014),(.392,.266,.858,.0004,.0003)],'L')
    bang('分け目の左',[(.022,-.064,1.472,.008,.002),(.225,-.140,1.393,.080,.024),(.354,-.190,1.235,.096,.029),
      (.414,-.204,1.069,.072,.033),(.427,-.214,.974,.052,.024),(.414,-.229,.914,.025,.015),(.409,-.259,.851,.0005,.0003)])
    bang('眉間の細い房',[(.293,-.075,1.326,.010,.003),(.470,-.097,1.171,.031,.015),(.511,-.086,1.02,.034,.019),(.525,-.058,.927,.022,.012),(.514,.002,.836,.0004,.0004)])
    bang('中央の重なり',[(.296,.03,1.361,.005,.002),(.471,.068,1.206,.044,.018),(.507,.077,1.054,.054,.022),
      (.521,.063,.945,.037,.015),(.505,.026,.852,.0003,.0003)],'L')
    for sign,side in [(-1,'R'),(1,'L')]:
        def mirror(path):return [(x,y*sign,z,w,b) for x,y,z,w,b in path]
        bang('こめかみ.'+side,mirror([(.105,.068,1.451,.014,.004),(.245,.204,1.335,.078,.023),(.329,.292,1.195,.103,.037),
             (.342,.345,.99,.081,.033),(.321,.365,.810,.068,.031),(.314,.348,.658,.044,.021),(.305,.301,.492 if sign>0 else .55,.0004,.0003)]),side,.16)
        bang('輪郭を包む房.'+side,mirror([(.234,.246,1.287,.025,.01),(.345,.288,1.126,.058,.024),
           (.384,.311,.944,.050,.026),(.378,.305,.829,.036,.021),
           (.382,.259 if sign<0 else .283,.755,.027,.017),(.403,.188 if sign<0 else .263,.674,.0003,.0003)]),side,.075)
        bang('頬の細い房.'+side,mirror([(.31,.270,1.064,.006,.005),(.398,.305,.912,.018,.009),(.382,.311,.767,.018,.009),(.354,.295,.65,.012,.006),(.348,.252,.565,.0004,.0002)]),side,.155)
        bang('外側の長い房.'+side,mirror([(.13,.274,1.302,.009,.003),(.240,.359,1.135,.055,.024),(.268,.403,.966,.056,.024),(.265,.409,.821,.052,.023),(.262,.398,.724,.037,.018),(.255,.352,.611,.0003,.0002)]),side, .119)
        bang('耳の後れ毛.'+side,mirror([(.105,.360,1.15,.005,.002),(.178,.433,.931,.036,.016),(.179,.439,.815,.030,.017),(.186,.428,.700,.014,.009),(.191,.401,.634,.0003,.0003)]),side,.13)
        bang('毛先の遊び.'+side,mirror([(.276,.235,1.154,.002,.002),(.38,.318,.994,.024,.011),(.361,.356,.858,.023,.012),(.346,.357,.749,.012,.007),(.367,.316,.677,.0003,.0002)]),side,.09)
        bang('薄房.'+side,mirror([(.263,.185,1.281,.013,.004),(.415,.230,1.087,.034,.019),(.415,.269,.952,.023,.014),(.392,.280,.817,.0004,.0003)]),side,.087)
    bang('細い重なり',[(.325,-.084,1.307,.003,.001),(.46,-.126,1.128,.035,.014),(.492,-.139,.984,.021,.012),(.477,-.102,.905,.008,.007),(.478,-.068,.867,.0002,.0001)])
    bang('右の細い房',[(.264,.148,1.337,.002,.002),(.435,.173,1.183,.037,.018),(.465,.193,1.02,.026,.014),(.455,.198,.961,.014,.007),(.430,.233,.894,.0003,.0002)],'L')
    # Folded ahoge underneath the prop halo.
    lock('白髪｜はね毛','はね毛','Hair.L',[(.022,-.024,1.462,.015,.008),(.038,-.119,1.547,.046,.023),(.042,-.152,1.609,.037,.020),
      (.061,-.072,1.658,.032,.022),(.091,.083,1.665,.030,.020),(.121,.184,1.631,.037,.020),(.120,.133,1.562,.024,.012),(.10,.056,1.512,.0004,.0002)],.016,.012,1.)
hair_build()
