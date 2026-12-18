"""Blender background render of deterministic control inputs for visual QA."""
import bpy, runpy, sys, math
from pathlib import Path
d=Path(sys.argv[-1])
studio=runpy.run_path(str(Path(__file__).with_name('studio.py')))
studio['begin']()
s=bpy.context.scene
s.render.resolution_x=600
s.render.resolution_y=720
s.render.resolution_percentage=100
s.render.use_persistent_data=True
s.eevee.taa_render_samples=12
s.camera.data.ortho_scale=3.05
# Initial pose, turn, surprised, smile, wink, serious, smile and rest.
cues=[(0,0,0,0,0,0),(10,0,.06,.01,-.05,0),(19,5,.28,.05,-.02,.02),(25,5,.32,.03,.01,.03),
      (38,1,.09,-.09,-.02,-.01),(49,2,-.19,-.19,.03,-.04),(57,2,-.21,-.18,.04,-.04),
      (68,0,-.05,-.02,-.01,.01),(81,3,-.42,.03,.06,0),(91,3,-.39,.03,.06,0),
      (102,7,-.08,.13,.01,-.015),(110,7,.03,.12,.03,-.008),(120,0,0,0,0,0)]
class Clock:
    def monotonic(self):return 20+i/24
studio['drive'].__globals__['time']=Clock()
for i in range(120):
    a,b=next((a,b) for a,b in zip(cues,cues[1:]) if a[0]<=i<b[0])
    t=(i-a[0])/(b[0]-a[0])
    t=t*t*(3-2*t)
    mix=lambda x,y:x*(1-t)+y*t
    one,two=[studio['PRESETS'][c[1]][1] for c in (a,b)]
    vals={k:mix(one.get(k,0),two.get(k,0)) for k in set(one)|set(two)}
    yaw,roll,pitch,z=[mix(a[k],b[k]) for k in range(2,6)]
    vals.update(yaw=yaw,roll=roll,pitch=pitch,twist=yaw*.43,tilt=roll*.35,z=z,x=-yaw*.055,
                y=.008*math.sin(i*math.pi/30))
    vals['Gaze X']=yaw*.83
    if 4<=i<=8:
        vals['Blink L']=vals['Blink R']=math.sin((i-4)*math.pi/4)
    s.frame_set(i+1)
    studio['drive'](vals)
    bpy.context.view_layer.update()
    s.render.filepath=str(d/f'{i:03}.png')
    bpy.ops.render.render(write_still=True)
