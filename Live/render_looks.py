exec((ROOT/"Live"/"expressions.py").read_text())
rig.animation_data.action=None
scene.camera=camera("表情テスト",(8,0,1.05),(0,0,.868),1.47)
scene.render.resolution_x=504;scene.render.resolution_y=556
for k,(name,vals) in enumerate(PRESETS):
    for p in list(face_ctrl.keys()):
        face_ctrl[p]=float(vals.get(p,0))
    rig.update_tag()
    bpy.context.view_layer.update()
    scene.render.filepath=str(TEMP/f"look{k}.png")
    bpy.ops.render.render(write_still=True)
