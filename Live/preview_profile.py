"""Moving camera and simulated studio controls. Does not activate an input device."""
import bpy,runpy,sys,math
from pathlib import Path
from mathutils import Vector
d=Path(sys.argv[-1]);d.mkdir(exist_ok=True)
studio=runpy.run_path(str(Path(__file__).with_name('studio.py')))
studio['begin']()
s=bpy.context.scene
cam=s.camera
s.render.resolution_x=624;s.render.resolution_y=600
s.render.resolution_percentage=100;s.render.use_persistent_data=True
s.eevee.taa_render_samples=12
cam.data.ortho_scale=1.86
class Clock:
    def monotonic(self):return 20+i/24
studio['drive'].__globals__['time']=Clock()
for i in range(96):
    t=i/95
    a=-1.83*math.sin(math.pi*t)**2
    target=Vector((.05,0,.486))
    cam.location=target+Vector((8*math.cos(a),-8*math.sin(a),-.83*math.sin(t*math.tau)))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    blink=math.exp(-((i-12)/1.40)**2)+math.exp(-((i-83)/1.52)**2)
    smile=math.exp(-((i-79)/8)**2)
    controls={'yaw':.26*math.sin(2*math.pi*t),'roll':-.08*math.sin(4*math.pi*t),
        'pitch':.064*math.sin(math.tau*t),'twist':.17*math.sin(math.tau*t),
        'tilt':.092*math.sin(math.tau*2*t),'lean':.024*math.sin(2*math.tau*t),
        'Blink L':blink,'Blink R':blink,'Smile L':smile*.71,'Smile R':smile*.72,
        'A':.85*math.exp(-((i-35)/7)**2)+.5*math.exp(-((i-62)/6)**2),
        'M':.94*math.exp(-((i-47)/4)**2)+.88*math.exp(-((i-17)/6)**2),
        'I':smile*.62}
    s.frame_set(i+1);studio['drive'](controls);bpy.context.view_layer.update()
    s.render.filepath=str(d/f'{i:03}.png')
    bpy.ops.render.render(write_still=True)
studio['restore']()
