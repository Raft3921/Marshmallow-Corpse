"""Shared geometry edits for the editable face and the live export."""
import bpy
import numpy as np

def smooth(lo, hi, x):
    t=np.clip((x-lo)/(hi-lo),0,1)
    return t*t*(3-2*t)

def revise_profile(o):
    """Change depth only. Keep the front projection of the facial features."""
    keys=o.data.shape_keys.key_blocks
    for key in keys:
        coords=np.empty(len(key.data)*3,np.float32)
        key.data.foreach_get('co',coords)
        xyz=coords.reshape(-1,3)
        x,y,z=xyz.T.copy()
        center=np.exp(-(y/.115)**4)*smooth(.235,.370,x)
        # Take the lower bulge out of the nose and soften the pinched philtrum.
        nose=-.017*np.exp(-((z-.731)/.039)**2)
        philtrum=.010*np.exp(-((z-.651)/.032)**2)
        lips=-.016*np.exp(-((z-.586)/.037)**2)
        chin=-.013*np.exp(-((z-.506)/.048)**2)
        xyz[:,0]+=center*(nose+philtrum+lips+chin)
        key.data.foreach_set('co',coords)
    keys[0].data.foreach_get('co',coords)
    o.data.vertices.foreach_set('co',coords)
    o.data.update()

HEAD='頭部｜原画0201'
FLOW='口から連続して流れる黒い液体'
PARTS=(HEAD,FLOW,'顎から落ちる雫','眉のメッシュ.L','眉のメッシュ.R','目のメッシュ.L','目のメッシュ.R')

def bake_cages():
    """Evaluate the same cages for every facial key, including the liquid path."""
    for name in PARTS:
        obj=bpy.data.objects.get(name)
        if obj is None:
            raise RuntimeError(f'顔のパーツが見つかりません。{name}')
        mods=[m for m in obj.modifiers if m.type=='LATTICE' and m.name.startswith('配信編集｜')]
        if not mods:
            raise RuntimeError(f'顔の編集用ケージが見つかりません。{name}')
        if any(m.object is None for m in mods):
            raise RuntimeError(f'顔の編集用ケージが外れています。{name}')
        # Use a geometry-only probe. Expression drivers and bone deformation stay untouched.
        sample=bpy.data.meshes.new('face cage samples')
        points=obj.data.vertices
        sample.vertices.add(len(points))
        probe=bpy.data.objects.new('face cage probe',sample)
        bpy.context.scene.collection.objects.link(probe)
        probe.matrix_world=obj.matrix_world.copy()
        for group in obj.vertex_groups:
            probe.vertex_groups.new(name=group.name)
        corresponding=[list() for _ in obj.vertex_groups]
        for vertex in points:
            for g in vertex.groups:
                corresponding[g.group].append((vertex.index,g.weight))
        for index,weights in enumerate(corresponding):
            if not any(m.vertex_group==probe.vertex_groups[index].name for m in mods):
                continue
            buckets={}
            for vertex,weight in weights:
                buckets.setdefault(weight,[]).append(vertex)
            for weight,vertices in buckets.items():
                probe.vertex_groups[index].add(vertices,weight,'REPLACE')
        for modifier in mods:
            copy=probe.modifiers.new(modifier.name,'LATTICE')
            copy.object=modifier.object
            copy.vertex_group=modifier.vertex_group
            copy.strength=modifier.strength
        keys=obj.data.shape_keys
        basis=np.empty(len(points)*3,np.float32)
        stages=[k.data for k in keys.key_blocks] if keys else [points]
        for stage in stages:
            stage.foreach_get('co',basis)
            sample.vertices.foreach_set('co',basis)
            sample.update()
            probe.update_tag(refresh={'DATA'})
            bpy.context.view_layer.update()
            evaluated=probe.evaluated_get(bpy.context.evaluated_depsgraph_get())
            evaluated.data.vertices.foreach_get('co',basis)
            stage.foreach_set('co',basis)
        if keys:
            keys.key_blocks[0].data.foreach_get('co',basis)
            points.foreach_set('co',basis)
        obj.data.update()
        bpy.data.objects.remove(probe,do_unlink=True)
        bpy.data.meshes.remove(sample)
        for modifier in mods:
            obj.modifiers.remove(modifier)
