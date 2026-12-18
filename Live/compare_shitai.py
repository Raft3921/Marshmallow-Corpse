"""Render registered front views and projected feature masks in a disposable Blender process."""
import bpy,sys,math
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[-2])
version=sys.argv[-1]
s=bpy.context.scene
s.frame_set(1)
# Same scale and centre as the corrected frontal guide. Origin of the crop is (316,287).
camera=bpy.data.objects['原画照合｜左下の正面・正投影']
s.camera=camera
s.render.resolution_percentage=100
s.render.resolution_x=840
s.render.resolution_y=880
scale=(1.486-.460)/(693-347)
camera.location=(8,0,1.486-(507-347)*scale)
camera.data.ortho_scale=440*scale
s.eevee.taa_render_samples=32
s.render.use_persistent_data=True
def render(tag):
    s.render.filepath=str(out/(tag+version+'.png'))
    bpy.ops.render.render(write_still=True)
render('portrait')
# Extract the visible iris, including lid occlusion, and the actual inner mouth.
for suffix in ('L','R'):
    tree=bpy.data.objects['目のメッシュ.'+suffix].data.materials[0].node_tree
    mask=next(n for n in tree.nodes if n.type=='MATH' and n.operation=='MULTIPLY')
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    for socket in ('Base Color','Emission Color'):
        tree.links.new(mask.outputs[0],bs.inputs[socket])
    bs.inputs['Emission Strength'].default_value=1.
head=bpy.data.objects['頭部｜原画0201']
def solid(rgb):
    mat=bpy.data.materials.new('Marker')
    mat.use_nodes=True
    nt=mat.node_tree
    col=nt.nodes.new('ShaderNodeEmission');col.inputs[0].default_value=(*rgb,1)
    nt.links.new(col.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    return mat
head.data.materials[0]=solid((0,0,0));head.data.materials[2]=solid((1,0,0))
for o in s.objects:
    if o.type=='MESH' and o!=head and not o.name.startswith('目のメッシュ.'):o.hide_render=True
s.eevee.taa_render_samples=8
render('features')
