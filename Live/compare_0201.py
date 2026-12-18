"""Render at the scale of the packed reference. Outputs front orthographic view only."""
import bpy,sys
from pathlib import Path
scene=bpy.context.scene
scene.frame_set(1)
guide=bpy.data.objects['改訂原画｜IMG_0201・正面に重ねる']
cam=bpy.data.objects['原画照合｜左下の正面・正投影']
scene.camera=cam
scene.render.resolution_percentage=100
scene.render.resolution_x=700
scene.render.resolution_y=740
scale=guide.empty_display_size/guide.data.size[1]
cam.location=(8,guide.location.y+(413-guide.data.size[0]/2)*scale,guide.location.z+(guide.data.size[1]/2-797)*scale)
cam.data.ortho_scale=740*scale
scene.eevee.taa_render_samples=32
scene.render.filepath=str(Path(sys.argv[-1]).absolute())
bpy.ops.render.render(write_still=True)
