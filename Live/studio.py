"""Loaded explicitly with Blender -P. No embedded code or network listener."""
import bpy, os, sys, json, time, math, subprocess, atexit
from pathlib import Path
from mathutils import Vector, Quaternion
from bpy.app.handlers import persistent
DIR=Path(__file__).resolve().parent
exec((DIR/'expressions.py').read_text())
RIG="マシュマロ｜操作リグ"
rig=bpy.data.objects[RIG]
bones=rig.pose.bones
face=bones['Face controls']
scene=bpy.context.scene
proc=None
buffer=b''
status="待機中"
last_seen=0
data={}
active=False
manual=0
last_frame=-1
old_action=None
old_slot=None
origin=0
def clip(x,m):return max(-m,min(m,float(x)))
def qcv(rx,ry,rz):
    vector=Vector((-rz,rx,-ry))
    return Quaternion(vector.normalized(),vector.length) if vector.length>1e-6 else Quaternion()
def local(name,q):
    pb=bones[name]
    rest=pb.bone.matrix_local.to_quaternion()
    pb.rotation_mode='QUATERNION'
    pb.rotation_quaternion=rest.inverted()@q@rest

# Small damped pendulums. The loose ribbon ends lag behind the pinned ends.
spring={}
hood=bpy.data.objects.get('フード｜重ねた布と裏地')
hood_transfer=hood.modifiers.get('クロス｜縫い目と裏地へ転送') if hood else None
hood_keys=[hood.data.shape_keys.key_blocks[name] for name in ('布の横揺れ','背面のたわみ')] if hood_transfer else []
saved_hood=None
def secondary(packet):
    global spring
    now=time.monotonic()
    dt=min(.09,max(.005,now-spring.get('time',now-.033)))
    spring['time']=now
    def step(name,anchor,rate,damping):
        a,v,last=spring.get(name,(0.,0.,anchor))
        v-=clip((anchor-last)/dt,5.)*.86
        n=max(1,math.ceil(dt/.009))
        for _ in range(n):
            v-=(rate*rate*a+2*rate*damping*v)*dt/n
            a+=v*dt/n
        spring[name]=(a,v,anchor)
        return a
    lean=packet.get('tilt',0)
    offset=packet.get('x',0)*2+packet.get('twist',0)*.29
    for side,rate,sign in [('L',10,1),('R',11,-1)]:
        key=bpy.data.objects['平たいフードの紐.'+side].data.shape_keys.key_blocks['Live Sway']
        key.value=clip(4.7*step(side,offset+lean*.54,rate,.48)-lean*2.5+.018*math.sin(now*2+sign),1.)
    yaw=packet.get('yaw',0)
    if hood_keys:
        # Loose back panel lags torso acceleration, then settles under gravity.
        sideways=step('hood-side',offset+lean*.72,12,.64)
        depth=step('hood-depth',packet.get('z',0)+packet.get('lean',0)*.84,14,.71)
        hood_keys[0].value=clip(2.4*sideways-1.2*lean,1.)
        hood_keys[1].value=clip(2.8*depth+packet.get('lean',0)*.8,1.)
    flutter=clip(step('hair',yaw+.35*packet.get('roll',0),17,.65),.098)
    for name,k in [('Hair.L',.69),('Hair.R',.72),('Hair.Back',1)]:
        local(name,qcv(0,k*flutter,0))

def drive(packet,mode=0):
    v=packet.get
    chest=qcv(clip(v('lean',0),.20)*.72,clip(v('twist',0),.54)*.72,clip(v('tilt',0),.32)*.8)
    head=qcv(clip(v('pitch',0),.47),clip(v('yaw',0),.92),clip(v('roll',0),.57))
    # Exact rotation split. The chest contribution is removed before solving the neck.
    rel=chest.inverted()@head
    neck=Quaternion().slerp(rel,.29)
    local('Chest',chest)
    local('Neck',neck)
    local('Head',neck.inverted()@rel)
    # The orthographic portrait uses relative head scale for approach and retreat.
    depth=clip(v('z',0),.28)
    root=bones['Root']
    root.location=root.bone.matrix_local.to_3x3().inverted()@Vector((-1.8*depth,clip(v('x',0)*2.45,.49),-clip(v('y',0)*2,.30)))
    scale=1/(1+.66*depth)
    root.scale=(scale,)*3
    root.location+=root.bone.matrix_local.to_3x3().inverted()@Vector((0,0,(1-scale)*2.87))
    preset=PRESETS[mode][1]
    for key in list(face.keys()):
        val=v(key,0.)
        if mode:
            if key in ('A','I','U','E','O','M','Jaw Open'):
                talk=max(v(k,0) for k in ('A','I','U','E','O','Jaw Open'))
                weight=1-min(1,2*talk)
                val=val*(1-weight)+weight*preset.get(key,0.)
            elif key.startswith('Gaze'):
                val=clip(val+preset.get(key,0),1)
            elif key.startswith('Blink'):
                val=max(val,preset.get(key,0))
            else:val=preset.get(key,0)
        face[key]=float(val)
    for side in ('L','R'):
        blink=face['Blink '+side]
        for f in ('Wide ','Squint '):
            face[f+side]*=1-blink
    secondary(packet)
    rig.update_tag()

def begin():
    global active,old_action,old_slot,origin,old_frame,original,cloth,saved_hood,last_frame
    if active:return
    old_frame=scene.frame_current
    old_action=rig.animation_data.action
    old_slot=rig.animation_data.action_slot
    scene.frame_set(1)
    original=[(b.name,b.matrix_basis.copy(),dict(b.items())) for b in bones]
    rig.animation_data.action=None
    # The cached ribbon simulation follows the demo only. Use the skinned ribbon in live mode.
    cloth=[]
    if hood_keys:
        saved_hood=(hood_transfer.show_viewport,hood_transfer.show_render,[k.value for k in hood_keys])
        hood_transfer.show_viewport=hood_transfer.show_render=False
    for side in ('L','R'):
        obj=bpy.data.objects['平たいフードの紐.'+side]
        mod=next(m for m in obj.modifiers if m.type=='CLOTH')
        cloth.append((mod,mod.show_viewport,mod.show_render))
        mod.show_viewport=mod.show_render=False
        key=obj.data.shape_keys.key_blocks['Live Sway']
        cloth[-1]+=(key,key.value)
    bones['Hair controls']['Sway']=.24
    bones['Chest']['Cloth Sway']=.13
    active=True
    origin=time.monotonic()
    last_frame=-1
def restore():
    global active,manual,data
    if not active:return
    for name,mat,props in original:
        pb=bones[name]
        pb.matrix_basis=mat
        for k,x in props.items():pb[k]=x
    spring.clear()
    if saved_hood and hood_keys:
        hood_transfer.show_viewport,hood_transfer.show_render,values=saved_hood
        for key,value in zip(hood_keys,values):
            key.value=value
    for mod,view,render,key,value in cloth:
        key.value=value
        mod.show_viewport=view
        mod.show_render=render
    if old_action:
        rig.animation_data.action=old_action
        rig.animation_data.action_slot=old_slot
    scene.frame_set(old_frame)
    rig.update_tag()
    active=False
    manual=0
    data={}
def close_worker():
    global proc
    if proc is not None:
        p,proc=proc,None
        if p.poll() is None:
            try:
                p.stdin.close()
                p.wait(timeout=.45)
            except (OSError,subprocess.TimeoutExpired):
                p.terminate()
                try:p.wait(timeout=.5)
                except subprocess.TimeoutExpired:p.kill()
        p.stdout.close()
atexit.register(close_worker)
@persistent
def on_load(dummy):
    global active
    close_worker()
    active=False
    if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
    unregister()
def start(test=False):
    global proc,status,buffer,last_seen
    close_worker()
    begin()
    wm=bpy.context.window_manager
    cmd=[str(DIR/'.venv/bin/python'),str(DIR/'camera.py'),'--device',str(wm.marsh_device),'--fov',str(wm.marsh_fov)]
    if test:cmd.append('--test')
    env=os.environ.copy()
    for key in ('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV','__PYVENV_LAUNCHER__'):env.pop(key,None)
    proc=subprocess.Popen(cmd,cwd=DIR,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
    os.set_blocking(proc.stdout.fileno(),False)
    buffer=b''
    last_seen=0
    status="準備中"
def read_worker():
    global buffer,data,status,last_seen
    try:
        chunk=os.read(proc.stdout.fileno(),65536)
    except BlockingIOError:return
    if not chunk:
        if status!='カメラに接続できません':status='停止しました' if proc.poll()==0 else '接続終了・ターミナルを確認'
        close_worker()
        restore()
        return
    *lines,buffer=(buffer+chunk).split(b'\n')
    for line in lines:
        try:m=json.loads(line)
        except (ValueError,UnicodeError):continue
        state=m.get('state')
        if state=='live':
            data=m['data']
            last_seen=time.monotonic()
            status='顔 ＋ 肩' if m['body'] else '顔のみ'
        elif state=='camera_error':status='カメラに接続できません'
        elif state=='lost':status='顔を探しています'
        elif state=='calibrate':status='正面を向いてください  %d / 18'%m['n']
def tick():
    global last_frame,status
    try:
        if proc is not None:read_worker()
        if active:
            now=time.monotonic()
            f=int((now-origin)*24)
            if f!=last_frame:
                stale=now-last_seen
                if stale>.23 and data:
                    for key in data:data[key]*=.69
                    if stale>1.2:data.clear()
                last_frame=f
                drive(data,manual)
                # Evaluate pose and time-dependent drivers in the same dependency graph pass.
                scene.frame_set(1+f%2400)
                for a in bpy.context.screen.areas if bpy.context.screen else ():
                    if a.type=='VIEW_3D':a.tag_redraw()
    except Exception:
        import traceback
        traceback.print_exc()
        close_worker()
        status="追従停止・ターミナルを確認"
        restore()
    return 1/48 if active else .15

class MARSH_OT_control(bpy.types.Operator):
    bl_idname='marsh.control'
    bl_label='顔と上半身の操作'
    mode:bpy.props.IntProperty(default=0)
    def execute(self,context):
        global status,manual,last_seen
        if self.mode==-1:
            start()
        elif self.mode==-2:
            close_worker()
            restore()
            status='待機中'
        elif self.mode==-3 and proc:
            if proc.poll() is None:
                proc.stdin.write(b'reset\n')
                last_seen=0
        elif self.mode>=0:
            begin()
            manual=self.mode
            drive(data,manual)
            if not proc:status='表情確認'
        return {'FINISHED'}
def controls(layout):
    row=layout.row(align=True)
    if proc is None:row.operator('marsh.control',text='カメラ開始',icon='CAMERA_DATA').mode=-1
    else:row.operator('marsh.control',text='正面を再設定',icon='ORIENTATION_GIMBAL').mode=-3
    if active:row.operator('marsh.control',text='停止',icon='PAUSE').mode=-2
    row.label(text=status)
def presets(layout):
    grid=layout.grid_flow(columns=2,even_columns=True,align=True)
    for index,(name,_) in enumerate(PRESETS):
        grid.operator('marsh.control',text=name,depress=index==manual).mode=index
class MARSH_PT_live(bpy.types.Panel):
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='配信'
    bl_label='マシュマロ 死体'
    def draw(self,context):
        layout=self.layout
        controls(layout)
        if not proc:
            layout.prop(context.window_manager,'marsh_device')
            layout.prop(context.window_manager,'marsh_fov')
        presets(layout)
        if data and proc:
            layout.label(text='正面からの変化')
            layout.label(text='左右 %+.0f°   上下 %+.0f°' % (math.degrees(data['yaw']),math.degrees(data['pitch'])))
            layout.label(text='相対距離  %.2f 倍' % (1+data['z']))
class MARSH_MT_looks(bpy.types.Menu):
    bl_idname='MARSH_MT_looks'
    bl_label='表情'
    def draw(self,context):
        presets(self.layout)
def header(self,context):
    row=self.layout.row(align=True)
    controls(row)
    row.menu('MARSH_MT_looks',text='表情 ・ '+PRESETS[manual][0])
classes=(MARSH_OT_control,MARSH_PT_live,MARSH_MT_looks)
def unregister():
    bpy.types.VIEW3D_HT_header.remove(header)
    bpy.app.handlers.load_pre.remove(on_load)
    for cls in reversed(classes):bpy.utils.unregister_class(cls)
    del bpy.types.WindowManager.marsh_device,bpy.types.WindowManager.marsh_fov
def register():
    for cls in classes:bpy.utils.register_class(cls)
    bpy.types.WindowManager.marsh_device=bpy.props.IntProperty(name='カメラ番号',min=0,max=12,default=0)
    bpy.types.WindowManager.marsh_fov=bpy.props.FloatProperty(name='水平画角（度）',min=35,max=108,default=65)
    bpy.types.VIEW3D_HT_header.prepend(header)
    bpy.app.handlers.load_pre.append(on_load)
    bpy.app.timers.register(tick)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.overlay.show_overlays=False
            space.show_gizmo=False
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=11
            space.shading.type='RENDERED'
    scene.eevee.taa_samples=4
    scene.camera.data.ortho_scale=3.06
    scene.camera.data.passepartout_alpha=1.
register()
