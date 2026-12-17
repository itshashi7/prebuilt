"""Finish (A/B) and light (day/night) set-up shared by the render scripts.
Same rules as render_panos.py, so every render of the flat matches the panoramas."""
import bpy


def use_gpu(scene):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type; prefs.get_devices()
            if any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices: d.use = d.type == dev_type
                scene.cycles.device = "GPU"; print("DEVICE", dev_type); return
        except Exception:
            pass


def apply(scene, finish="A", night=False):
    other = "B" if finish == "A" else "A"
    for ob in bpy.data.objects:
        for s in ob.material_slots:
            m = s.material
            if m and m.name.endswith("_" + other):
                tgt = bpy.data.materials.get(m.name[:-1] + finish)
                if tgt: s.material = tgt
        if ob.get("only") in ("A", "B"):
            show = ob["only"] == finish
            ob.hide_render = not show; ob.hide_viewport = not show
    if not night:
        return
    # dusk outside (HDRI dimmed and pushed blue), every interior light up
    wn = scene.world.node_tree; bg = wn.nodes["Background"]
    src = bg.inputs["Color"].links[0].from_socket
    tint = wn.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0; tint.inputs[7].default_value = (0.22, 0.32, 0.75, 1)
    wn.links.new(src, tint.inputs[6]); wn.links.new(tint.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35
    for m in bpy.data.materials:
        if m.name in ("LED", "LED_SOFT"):
            for n in m.node_tree.nodes:
                if n.type == "EMISSION": n.inputs["Strength"].default_value *= 1.6
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            d = ob.data
            if d.type == "AREA" and d.cycles.is_portal: continue
            d.energy *= {"SPOT": 1.7, "POINT": 2.2, "AREA": 1.6}.get(d.type, 1.5)
    scene.view_settings.exposure = 0.75
    try:
        scene.view_settings.use_white_balance = True
        scene.view_settings.white_balance_temperature = 4100
    except Exception as ex:
        print("white balance unavailable", ex)
