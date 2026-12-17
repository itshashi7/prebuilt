import bpy
m = bpy.data.materials.new("t"); 
nt = m.node_tree if m.node_tree else None
if nt is None:
    m.use_nodes = True; nt = m.node_tree
b = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")
print("BSDF_IN", [i.name for i in b.inputs])
cam = bpy.data.cameras.new("c")
print("CAM_TYPES", [e.identifier for e in cam.bl_rna.properties['type'].enum_items])
print("PANO", [p for p in dir(cam) if 'pano' in p.lower() or 'fisheye' in p.lower()])
print("LOOKS", [e.identifier for e in bpy.context.scene.view_settings.bl_rna.properties['look'].enum_items][:30])
print("VIEWS", [e.identifier for e in bpy.context.scene.view_settings.bl_rna.properties['view_transform'].enum_items])
l = bpy.data.lights.new("a", "AREA"); print("AREA_PORTAL", [p for p in dir(l) if 'portal' in p.lower()], [p for p in dir(l.cycles) if 'portal' in p.lower()] if hasattr(l,'cycles') else None)
print("LIGHT_ATTRS", [p for p in dir(l) if p in ('energy','color','temperature','use_temperature','shape','size','size_y','spread')])
print("CYCLES", [p for p in dir(bpy.context.scene.cycles) if p in ('samples','use_denoising','denoiser','device','use_adaptive_sampling','adaptive_threshold','max_bounces','transparent_max_bounces','caustics_reflective','caustics_refractive','blur_glossy','use_light_tree')])
print("NODE_BB", hasattr(bpy.types,'ShaderNodeBlackbody'))
print("VERSION", bpy.app.version_string)
