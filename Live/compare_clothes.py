"""Render registered front views and projected feature masks in a disposable Blender process."""
import bpy,sys,math
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[-2])
version=sys.argv[-1]
s=bpy.context.scene
s.frame_set(1)
# Same scale and centre as the corrected frontal guide. Origin of the crop is (196,580).
camera=bpy.data.objects['原画照合｜左下の正面・正投影']
s.camera=camera
s.render.resolution_percentage=100
s.render.resolution_x=1320
s.render.resolution_y=820
scale=(1.486-.460)/(693-347)
camera.location=(8,0,1.486-(785-347)*scale)
camera.data.sensor_fit="VERTICAL"
camera.data.ortho_scale=410*scale
s.eevee.taa_render_samples=32
s.render.use_persistent_data=True
def render(tag):
    s.render.filepath=str(out/(tag+version+'.png'))
    bpy.ops.render.render(write_still=True)
render('outfit')
