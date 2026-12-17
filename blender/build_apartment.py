"""Build the modern-contemporary demo apartment from layout.json.

Run headless:
  blender -b --factory-startup --disable-autoexec --python blender/build_apartment.py -- <project_root>

Writes blender/apartment.blend. Finish materials come in *_A / *_B pairs; the scene is saved
on Option A, and render_panos.py swaps the pairs for Option B.
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix

ROOT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.getcwd()
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
PH = os.path.join(ROOT, "assets", "polyhaven")
OUT = os.path.join(ROOT, "blender", "apartment.blend")
H = L["wall_height"]

# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"

def coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in (parent or scene.collection).children:
        (parent or scene.collection).children.link(c)
    return c

C_ARCH, C_JOIN, C_FURN, C_LIGHT, C_DECOR, C_CAM = (coll(n) for n in
    ("Architecture", "Joinery", "Furniture", "Lighting", "Decor", "Cameras"))

# ---------------------------------------------------------------- materials
def lin(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        v = int(h[i:i + 2], 16) / 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)

def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree

def principled(name, color="#ffffff", rough=0.5, metal=0.0, **inputs):
    m, nt = new_mat(name)
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in inputs.items():
        b.inputs[k].default_value = v
    return m

def add_bump(m, scale=40.0, strength=0.04):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def emission(name, strength=10.0, kelvin=3000):
    m, nt = new_mat(name)
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission"); bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs["Temperature"].default_value = kelvin
    e.inputs["Strength"].default_value = strength
    nt.links.new(bb.outputs["Color"], e.inputs["Color"])
    nt.links.new(e.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    return m

def window_glass(name="GLASS_WINDOW"):
    """Real glass for camera rays, transparent for light/shadow rays so daylight gets in."""
    m, nt = new_mat(name)
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    g = nt.nodes.new("ShaderNodeBsdfGlass"); g.inputs["Roughness"].default_value = 0.0
    g.inputs["IOR"].default_value = 1.45
    t = nt.nodes.new("ShaderNodeBsdfTransparent")
    lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
    nt.links.new(t.outputs[0], mx.inputs[1]); nt.links.new(g.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m

def ph_material(aid, size_m, name=None, normal_strength=0.6):
    """Append a Poly Haven texture material and switch it to box projection in metres."""
    path = os.path.join(PH, aid, f"{aid}_2k.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.materials = [aid]
    m = dst.materials[0]
    m.name = name or aid
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    s = 1.0 / size_m
    mp.inputs["Scale"].default_value = (s, s, s)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            n.projection = "BOX"; n.projection_blend = 0.2
            nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = normal_strength
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for l in list(out.inputs["Displacement"].links):
        nt.links.remove(l)
    return m

def bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

def retint(m, color, lo=0.55, hi=1.25, sheen=0.0):
    """Keep a texture's pattern but recolour it: diffuse -> greyscale -> x tint."""
    nt = m.node_tree; b = bsdf_of(m)
    links = b.inputs["Base Color"].links
    if links:
        src = links[0].from_socket
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = lo; mr.inputs["To Max"].default_value = hi
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = lin(color)            # B (colour)
        nt.links.new(src, bw.inputs["Color"])
        nt.links.new(bw.outputs["Val"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], mix.inputs[6])  # A (colour)
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = lin(color)
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    return m

def huesat(m, sat=1.0, val=1.0):
    nt = m.node_tree; b = bsdf_of(m); links = b.inputs["Base Color"].links
    if links:
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = sat; hs.inputs["Value"].default_value = val
        nt.links.new(links[0].from_socket, hs.inputs["Color"]); nt.links.new(hs.outputs["Color"], b.inputs["Base Color"])
    return m

def copy_mat(m, name):
    c = m.copy(); c.name = name; return c

def art_material(name, palette, seed):
    m, nt = new_mat(name); b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    w = nt.nodes.new("ShaderNodeTexWave"); w.wave_type = "BANDS"; w.bands_direction = "DIAGONAL"
    w.inputs["Scale"].default_value = 0.9 + seed * 0.3
    w.inputs["Distortion"].default_value = 6.0 + seed
    w.inputs["Detail"].default_value = 1.5
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = 1.2; nz.inputs["W"].default_value = seed
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    cr = nt.nodes.new("ShaderNodeValToRGB")
    els = cr.color_ramp.elements
    for i, c in enumerate(palette):
        e = els[i] if i < len(els) else els.new(i / (len(palette) - 1))
        e.position = i / (len(palette) - 1); e.color = lin(c)
    cr.color_ramp.interpolation = "CONSTANT"
    nt.links.new(tc.outputs["UV"], w.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], nz.inputs["Vector"])
    nt.links.new(w.outputs["Fac"], add.inputs[0]); nt.links.new(nz.outputs["Fac"], add.inputs[1])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Max"].default_value = 2.0
    nt.links.new(add.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    return m

def stone_material(name, base="#EEEBE6", vein="#9E978D", scale=0.7):
    m, nt = new_mat(name); b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.16; b.inputs["Coat Weight"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale * 0.6, scale)
    mp.inputs["Rotation"].default_value = (0.3, 0.2, 0.6)
    wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = "BANDS"
    wv.inputs["Scale"].default_value = 1.6; wv.inputs["Distortion"].default_value = 14.0
    wv.inputs["Detail"].default_value = 6.0; wv.inputs["Detail Roughness"].default_value = 0.65
    cr = nt.nodes.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = lin(vein)
    e[1].position = 0.09; e[1].color = lin(base)
    e2 = e.new(1.0); e2.color = lin("#F4F2EE")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    nt.links.new(wv.outputs["Fac"], cr.inputs["Fac"]); nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    return m

M = {}
# constants (same in both options)
M["PLASTER"] = add_bump(principled("PLASTER", "#E9E5DE", rough=0.92), 60, 0.025)
M["CEILING"] = principled("CEILING", "#F3F1ED", rough=0.95)
M["PARQUET"] = huesat(ph_material("herringbone_parquet", 3.4, "PARQUET"), sat=0.58, val=1.12)
M["TERRAZZO"] = retint(ph_material("terrazzo_tiles", 2.0, "TERRAZZO"), "#DDD7CD", 0.82, 1.12)
M["MARBLE"] = ph_material("marble_01", 1.5, "MARBLE")
bsdf_of(M["MARBLE"]).inputs["Coat Weight"].default_value = 0.3
M["STONE"] = stone_material("STONE")
M["TILES"] = ph_material("long_white_tiles", 2.8, "TILES")
M["GLASS"] = principled("GLASS", "#ffffff", rough=0.0, **{"Transmission Weight": 1.0, "IOR": 1.5})
M["GLASS_WINDOW"] = window_glass()
M["MIRROR"] = principled("MIRROR", "#f4f4f4", rough=0.02, metal=1.0)
M["CERAMIC"] = principled("CERAMIC", "#F6F5F2", rough=0.12, **{"Coat Weight": 0.6})
M["CERAMIC_MATTE"] = principled("CERAMIC_MATTE", "#E7E3DC", rough=0.55)
M["STONE_POT"] = add_bump(principled("STONE_POT", "#BDB5A9", rough=0.8), 30, 0.08)
M["BLACK_GLASS"] = principled("BLACK_GLASS", "#0b0b0c", rough=0.06, **{"Coat Weight": 1.0})
M["SCREEN"] = principled("SCREEN", "#050506", rough=0.04, **{"Coat Weight": 1.0})
M["STEEL"] = principled("STEEL", "#c9c9c9", rough=0.28, metal=1.0, **{"Anisotropic": 0.5})
M["FRAME"] = principled("FRAME", "#34312E", rough=0.45, metal=0.6)
M["SHADOW"] = principled("SHADOW", "#151413", rough=0.9)
M["SHEET"] = retint(ph_material("rough_linen", 0.27, "SHEET"), "#F2EFEA", 0.8, 1.1, sheen=0.4)
M["DUVET"] = retint(ph_material("rough_linen", 0.27, "DUVET"), "#E8E2D8", 0.8, 1.1, sheen=0.4)
M["SHADE"] = principled("SHADE", "#EFE8DC", rough=0.9, **{"Transmission Weight": 0.35})
M["LED"] = emission("LED", 14.0)
M["LED_SOFT"] = emission("LED_SOFT", 4.0)
M["CABLE"] = principled("CABLE", "#111111", rough=0.6)
M["ART_1"] = art_material("ART_1", ["#E8DFD1", "#C9A27E", "#8E5B3E", "#2F2B28", "#D9CBB6"], 1)
M["ART_2"] = art_material("ART_2", ["#EDE7DD", "#A9B1A8", "#6F7A72", "#2C2E2D", "#D8D2C6"], 3)
M["ART_3"] = art_material("ART_3", ["#F0EBE3", "#B8875F", "#E0C9A6", "#3A3330", "#9E9A93"], 5)

# option pairs  ->  NAME_A / NAME_B
walnut = ph_material("american_walnut_veneer", 1.0, "WOOD_A")
oak = ph_material("white_oak_veneer", 0.5, "WOOD_B")
M["WOOD_A"], M["WOOD_B"] = walnut, oak
for w in (walnut, oak):
    bsdf_of(w).inputs["Coat Weight"].default_value = 0.15
huesat(walnut, sat=1.5, val=0.82); huesat(oak, sat=1.12, val=1.02)
M["METAL_A"] = principled("METAL_A", "#C9A46A", rough=0.32, metal=1.0, **{"Anisotropic": 0.6})
M["METAL_B"] = principled("METAL_B", "#151515", rough=0.55, metal=0.0)
M["LACQ_A"] = principled("LACQ_A", "#CFC6B8", rough=0.45)
M["LACQ_B"] = principled("LACQ_B", "#ECEAE6", rough=0.45)
M["SOFA_A"] = retint(ph_material("wool_boucle", 0.16, "SOFA_A"), "#EEE6D8", 0.88, 1.06, sheen=0.6)
M["SOFA_B"] = retint(ph_material("rough_linen", 0.27, "SOFA_B"), "#C9C7C2", 0.75, 1.15, sheen=0.5)
M["UPH_A"] = retint(ph_material("rough_linen", 0.27, "UPH_A"), "#B89F84", 0.75, 1.15, sheen=0.5)
M["UPH_B"] = retint(ph_material("rough_linen", 0.27, "UPH_B"), "#8E8D89", 0.75, 1.15, sheen=0.5)
M["RUG_A"] = retint(ph_material("caban", 0.27, "RUG_A"), "#D8C7AE", 0.8, 1.1, sheen=0.5)
M["RUG_B"] = retint(ph_material("caban", 0.27, "RUG_B"), "#B9B7B2", 0.8, 1.1, sheen=0.5)
M["ACCENT_A"] = retint(ph_material("wool_boucle", 0.18, "ACCENT_A"), "#B36A3E", 0.85, 1.08, sheen=0.5)
M["ACCENT_B"] = retint(ph_material("wool_boucle", 0.18, "ACCENT_B"), "#3B3B3A", 0.85, 1.08, sheen=0.5)

# ---------------------------------------------------------------- mesh helpers
def mesh_obj(name, verts, faces, mat, c, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    if mat: me.materials.append(mat)
    return ob

def prism(name, pts, z0, z1, mat, c, **kw):
    n = len(pts)
    v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    f = [list(range(n))[::-1], list(range(n, 2 * n))] + [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]
    ob = mesh_obj(name, v, f, mat, c, smooth=kw.get("smooth", False))
    if kw.get("bevel"): bev(ob, kw["bevel"], kw.get("seg", 3))
    return ob

def box(name, x0, y0, z0, x1, y1, z1, mat, c, **kw):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
    return prism(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat, c, **kw)

def obox(name, cx, cy, sx, sy, z0, z1, rot_deg, mat, c, **kw):
    r = math.radians(rot_deg); cs, sn = math.cos(r), math.sin(r)
    pts = []
    for px, py in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
        pts.append((cx + px * cs - py * sn, cy + px * sn + py * cs))
    return prism(name, pts, z0, z1, mat, c, **kw)

def seg_box(name, a, u, n, s0, s1, q0, q1, z0, z1, mat, c, **kw):
    a = Vector(a)
    pts = [a + u * s0 + n * q0, a + u * s1 + n * q0, a + u * s1 + n * q1, a + u * s0 + n * q1]
    return prism(name, [(p.x, p.y) for p in pts], z0, z1, mat, c, **kw)

def cyl(name, x, y, z0, z1, r, mat, c, seg=48, r2=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, (z0 + z1) / 2))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = len(p.vertices) == 4
    ob = bpy.data.objects.new(name, me); c.objects.link(ob); me.materials.append(mat)
    return ob

def hcyl(name, p0, p1, r, mat, c, seg=24):
    """Cylinder between two points."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    ob = cyl(name, 0, 0, 0, d.length, r, mat, c, seg)
    ob.matrix_world = Matrix.Translation(p0) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    return ob

def bev(ob, w, seg=3):
    m = ob.modifiers.new("bevel", "BEVEL"); m.width = w; m.segments = seg
    m.limit_method = "ANGLE"; m.harden_normals = True
    for p in ob.data.polygons: p.use_smooth = True
    return m

def array_y(ob, count, pitch):
    m = ob.modifiers.new("array", "ARRAY"); m.count = count
    m.use_relative_offset = False; m.use_constant_offset = True
    m.constant_offset_displace = (0, pitch, 0)
    return m

def array_x(ob, count, pitch):
    m = array_y(ob, count, 0); m.constant_offset_displace = (pitch, 0, 0); return m

def tag(ob, only):
    ob["only"] = only; return ob

# ---------------------------------------------------------------- walls
wall_lines = {}

def _collinear_continues(w, pt, walls):
    """True if another wall carries on in a straight line from this end point.
    Extending into it would make coplanar overlapping faces, which Cycles renders black."""
    a, b = Vector(w["a"]), Vector(w["b"]); u = (b - a).normalized()
    for o in walls:
        if o is w: continue
        oa, ob = Vector(o["a"]), Vector(o["b"])
        if (oa - pt).length < 1e-6 or (ob - pt).length < 1e-6:
            ou = (ob - oa).normalized()
            if abs(u.x * ou.y - u.y * ou.x) < 1e-6:
                return True
    return False

def _end_ext(w, pt, walls, default):
    """How far to extend a wall past an end point: 0 if a wall carries straight on,
    just short of the far face of a perpendicular wall it runs into (so no faces coincide),
    otherwise its own half thickness."""
    if _collinear_continues(w, pt, walls):
        return 0.0
    a, b = Vector(w["a"]), Vector(w["b"]); u = (b - a).normalized()
    for o in walls:
        if o is w: continue
        oa, ob = Vector(o["a"]), Vector(o["b"]); seg = ob - oa
        tpar = max(0.0, min(1.0, (pt - oa).dot(seg) / seg.length_squared))
        if (oa + seg * tpar - pt).length < 1e-6 and abs(u.dot(seg.normalized())) < 1e-6:
            return o["t"] / 2 - 0.003
    return default

def build_wall(w, mat, c, name_prefix="wall", walls=None):
    a, b = Vector(w["a"]), Vector(w["b"]); d = b - a; Lw = d.length; u = d / Lw
    n = Vector((-u.y, u.x)); t = w["t"]; h = w["h"]; e = t / 2
    e0 = _end_ext(w, a, walls, e) if walls else e
    e1 = _end_ext(w, b, walls, e) if walls else e
    ops = sorted(w.get("openings", []), key=lambda o: o["at"])
    cur = -e0; k = 0
    def piece(s0, s1, z0, z1):
        nonlocal k
        if s1 - s0 > 1e-4 and z1 - z0 > 1e-4:
            seg_box(f"{name_prefix}_{w['id']}_{k}", a, u, n, s0, s1, -t / 2, t / 2, z0, z1, mat, c); k += 1
    for o in ops:
        piece(cur, o["at"], 0, h)
        piece(o["at"], o["at"] + o["w"], 0, o["sill"])
        piece(o["at"], o["at"] + o["w"], o["head"], h)
        cur = o["at"] + o["w"]
    piece(cur, Lw + e1, 0, h)
    wall_lines[w["id"]] = (a, u, n, t, ops)

for w in L["walls"]:
    build_wall(w, M["PLASTER"], C_ARCH, walls=L["walls"])

# bathroom: full-height tile lining on the inside faces
bath_lining = [
    {"id": "bl_w", "a": [10.566, 6.06], "b": [10.566, 9.875], "t": 0.012, "h": H, "openings": []},
    {"id": "bl_s", "a": [10.56, 6.066], "b": [13.875, 6.066], "t": 0.012, "h": H,
     "openings": [{"at": 0.84, "w": 0.9, "sill": 0, "head": 2.4}]},
    {"id": "bl_e", "a": [13.869, 6.06], "b": [13.869, 9.875], "t": 0.012, "h": H,
     "openings": [{"at": 1.14, "w": 1.6, "sill": 1.6, "head": 2.4}]},
    {"id": "bl_n", "a": [10.56, 9.869], "b": [13.875, 9.869], "t": 0.012, "h": H, "openings": []},
]
for w in bath_lining:
    build_wall(w, M["TILES"], C_ARCH, "tile")

# ---------------------------------------------------------------- floors & ceilings
for rid, r in L["rooms"].items():
    x0, y0, x1, y1 = r["rect"]
    box(f"floor_{rid}", x0, y0, -0.05, x1, y1, 0.0, M[r["floor"].upper()], C_ARCH)
    ch = r["ceiling"]
    box(f"ceiling_{rid}", x0, y0, ch, x1, y1, ch + 0.05, M["CEILING"], C_ARCH)

# floating drop panel + LED cove (not in the double-height foyer)
INSET = 0.24
for rid in ("hall", "kitchen", "bedroom", "bathroom"):
    x0, y0, x1, y1 = L["rooms"][rid]["rect"]
    x0 += INSET + 0.06; y0 += INSET + 0.06; x1 -= INSET + 0.06; y1 -= INSET + 0.06
    if rid == "hall": y0 = 0.125 + INSET
    box(f"droppanel_{rid}", x0, y0, H - 0.16, x1, y1, H - 0.07, M["CEILING"], C_ARCH)
    k = 0.03
    for i, (a0, b0, a1, b1) in enumerate(((x0 + k, y0 + k, x1 - k, y0 + k + 0.012), (x0 + k, y1 - k - 0.012, x1 - k, y1 - k),
                                          (x0 + k, y0 + k, x0 + k + 0.012, y1 - k), (x1 - k - 0.012, y0 + k, x1 - k, y1 - k))):
        box(f"cove_{rid}_{i}", a0, b0, H - 0.07, a1, b1, H - 0.062, M["LED"], C_LIGHT)

# ---------------------------------------------------------------- windows
def build_window(wall_id, o):
    a, u, n, t, _ = wall_lines[wall_id]
    s0, s1, z0, z1 = o["at"], o["at"] + o["w"], o["sill"], o["head"]
    p = 0.05; q0, q1 = -0.03, 0.03
    nm = f"win_{o['id']}"
    seg_box(nm + "_bot", a, u, n, s0, s1, q0, q1, z0, z0 + p, M["FRAME"], C_ARCH)
    seg_box(nm + "_top", a, u, n, s0, s1, q0, q1, z1 - p, z1, M["FRAME"], C_ARCH)
    seg_box(nm + "_l", a, u, n, s0, s0 + p, q0, q1, z0, z1, M["FRAME"], C_ARCH)
    seg_box(nm + "_r", a, u, n, s1 - p, s1, q0, q1, z0, z1, M["FRAME"], C_ARCH)
    panes = max(1, round((s1 - s0) / 1.3))
    for i in range(1, panes):
        s = s0 + (s1 - s0) * i / panes
        seg_box(f"{nm}_m{i}", a, u, n, s - p / 2, s + p / 2, q0, q1, z0, z1, M["FRAME"], C_ARCH)
    seg_box(nm + "_glass", a, u, n, s0 + p, s1 - p, -0.004, 0.004, z0 + p, z1 - p, M["GLASS_WINDOW"], C_ARCH)
    if z0 > 0.3:  # interior sill ledge across the full wall depth
        seg_box(nm + "_ledge", a, u, n, s0, s1, -t / 2 - 0.02, t / 2 + 0.02, z0 - 0.03, z0, M["STONE"], C_ARCH)
    # daylight portal facing into the room (area lights emit along local -Z)
    mid = Vector(a) + u * ((s0 + s1) / 2)
    ld = bpy.data.lights.new(nm + "_portal", "AREA"); ld.shape = "RECTANGLE"; ld.cycles.is_portal = True
    ob = bpy.data.objects.new(nm + "_portal", ld); C_LIGHT.objects.link(ob)
    centre = Vector((0.5 * (L["footprint"][0] + L["footprint"][2]), 0.5 * (L["footprint"][1] + L["footprint"][3])))
    inward = n if (centre - mid).dot(n) > 0 else -n
    ob.location = (mid.x + inward.x * 0.15, mid.y + inward.y * 0.15, (z0 + z1) / 2)
    if abs(inward.y) > 0.5:      # south / north walls: rotate about X, width stays along world X
        ob.rotation_euler = (math.radians(90 if inward.y > 0 else -90), 0, 0)
        ld.size, ld.size_y = s1 - s0, z1 - z0
    else:                        # east / west walls: rotate about Y, local X becomes vertical
        ob.rotation_euler = (0, math.radians(90 if inward.x < 0 else -90), 0)
        ld.size, ld.size_y = z1 - z0, s1 - s0

for w in L["walls"]:
    for o in w.get("openings", []):
        if o["type"] == "window":
            build_window(w["id"], o)

# ---------------------------------------------------------------- doors
def build_door(wall_id, o):
    a, u, n, t, _ = wall_lines[wall_id]
    s0, s1, z0, z1 = o["at"], o["at"] + o["w"], o["sill"], o["head"]
    nm = f"door_{o['id']}"
    th = 0.045; wd = s1 - s0 - 0.01
    if o["type"] == "door_closed":
        seg_box(nm, a, u, n, s0 + 0.005, s1 - 0.005, -th / 2, th / 2, z0 + 0.005, z1 - 0.005, M["WOOD_A"], C_JOIN)
        side = -1 if wall_id.startswith("ext") else 1
        # vertical pull bar on the inside face (west-wall doors open into the foyer: +x side)
        hp = Vector(a) + u * (s1 - 0.12)
        inward = Vector((1, 0))
        hcyl(nm + "_pull", (hp.x + inward.x * 0.07, hp.y + inward.y * 0.07, z0 + 0.6),
             (hp.x + inward.x * 0.07, hp.y + inward.y * 0.07, z0 + 1.8), 0.012, M["METAL_A"], C_JOIN)
        for zz in (z0 + 0.7, z0 + 1.7):
            hcyl(nm + "_pullpost", (hp.x + inward.x * 0.02, hp.y + inward.y * 0.02, zz),
                 (hp.x + inward.x * 0.07, hp.y + inward.y * 0.07, zz), 0.008, M["METAL_A"], C_JOIN)
    elif o.get("open", 90) == 180:  # swung right round, resting flat on the wall beside the opening (on a door stop)
        hinge_s = s0 if o.get("hinge", "a") == "a" else s1
        sgn = o.get("swing", 1)
        dirv = n * sgn
        along = u if o.get("hinge", "a") == "a" else -u
        gap = 0.012
        hp = Vector(a) + u * hinge_s + n * (sgn * t / 2) + dirv * gap
        far = hp - along * wd
        pts = [hp, far, far + dirv * th, hp + dirv * th]
        prism(nm, [(p.x, p.y) for p in pts], z0 + 0.005, z1 - 0.005, M["WOOD_A"], C_JOIN)
        q = far + along * 0.07 + dirv * (th + 0.035)          # room-side lever, pointing back toward the hinge
        hcyl(nm + "_lever", (q.x, q.y, 1.05), (q.x + along.x * 0.13, q.y + along.y * 0.13, 1.05), 0.009, M["METAL_A"], C_JOIN)
        r = far + along * 0.07 + dirv * th
        hcyl(nm + "_rose", (r.x, r.y, 1.05), (q.x, q.y, 1.05), 0.008, M["METAL_A"], C_JOIN)
    else:  # open 90 degrees against the wall
        hinge_s = s0 if o.get("hinge", "a") == "a" else s1
        sgn = o.get("swing", 1)
        hp = Vector(a) + u * hinge_s + n * (sgn * t / 2)
        dirv = n * sgn
        along = u if o.get("hinge", "a") == "a" else -u
        p0 = hp; p1 = hp + dirv * wd
        pts = [p0 + along * 0.0, p1, p1 + along * th, p0 + along * th]
        prism(nm, [(p.x, p.y) for p in pts], z0 + 0.005, z1 - 0.005, M["WOOD_A"], C_JOIN)
        lever = p1 - dirv * 0.07
        for sd in (-1, 1):
            q = lever + along * (th / 2 + sd * (th / 2 + 0.035))
            hcyl(nm + f"_lever{sd}", (q.x, q.y, 1.05), (q.x + dirv.x * -0.13, q.y + dirv.y * -0.13, 1.05), 0.009, M["METAL_A"], C_JOIN)

for w in L["walls"]:
    for o in w.get("openings", []):
        if o["type"].startswith("door"):
            build_door(w["id"], o)

# ---------------------------------------------------------------- assets (Poly Haven models as collection instances)
_asset_cache = {}

def asset(aid, variant=None):
    key = f"{aid}:{variant}"
    if key in _asset_cache: return _asset_cache[key]
    if variant:
        base = asset(aid)
        col = bpy.data.collections.new(f"{aid}_{variant}")
        for ob in base.all_objects:
            if ob.name.split(".")[0].endswith("_" + variant):
                col.objects.link(ob)
    else:
        path = os.path.join(PH, aid, f"{aid}_2k.blend")
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.collections = [aid]
        col = dst.collections[0]
    mins = Vector((1e9, 1e9, 1e9)); maxs = Vector((-1e9, -1e9, -1e9))
    for ob in col.all_objects:
        if ob.type != "MESH": continue
        for corner in ob.bound_box:
            wv = ob.matrix_world @ Vector(corner)
            mins = Vector(map(min, mins, wv)); maxs = Vector(map(max, maxs, wv))
    col.instance_offset = ((mins.x + maxs.x) / 2, (mins.y + maxs.y) / 2, mins.z)
    col["size"] = list(maxs - mins)
    _asset_cache[key] = col
    return col

def place(aid, x, y, z=0.0, rot=0.0, name=None, only=None, scale=1.0, c=None, variant=None):
    col = asset(aid, variant)
    e = bpy.data.objects.new(name or aid, None)
    e.instance_type = "COLLECTION"; e.instance_collection = col
    e.location = (x, y, z); e.rotation_euler = (0, 0, math.radians(rot)); e.scale = (scale,) * 3
    (c or C_DECOR).objects.link(e)
    if only: tag(e, only)
    return e

def books(nm, x, y, z, rot=0, n=3, c=None):
    cols = ["#E9E3D8", "#2E2C2A", "#B9A58C", "#D7D2CA", "#6E6A64"]
    zz = z
    for i in range(n):
        w, d, h = 0.30 - i * 0.03, 0.22 - i * 0.015, 0.028 + (i % 2) * 0.012
        mat = bpy.data.materials.get(f"BOOK_{i}") or principled(f"BOOK_{i}", cols[i % len(cols)], rough=0.7)
        obox(f"{nm}_{i}", x, y, w, d, zz, zz + h, rot + i * 7, mat, c or C_DECOR, bevel=0.002, seg=1)
        zz += h
    return zz

def swap_material(col, old_name, new_mat):
    for ob in col.all_objects:
        for s in ob.material_slots:
            if s.material and s.material.name.startswith(old_name):
                s.material = new_mat

# ---------------------------------------------------------------- soft goods (cloth simulation)
SOFT = []   # (object, frames) waiting for simulation

def _bake_to_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data; ob.modifiers.clear(); ob.data = me
    bpy.data.meshes.remove(old)

def simulate(objs, frames):
    scene.frame_start, scene.frame_end = 1, frames
    for ob in objs:
        for m in ob.modifiers:
            if m.type == "CLOTH":
                m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    for f in range(1, frames + 1):
        scene.frame_set(f)
    for ob in objs:
        _bake_to_mesh(ob)
    scene.frame_set(1)

def collider(ob, thick=0.006):
    m = ob.modifiers.new("collision", "COLLISION")
    m.settings.thickness_outer = thick; m.settings.cloth_friction = 8.0
    return m

def cloth_sheet(name, x0, y0, x1, y1, z, mat, c, cuts=44):
    """A flat sheet dropped onto whatever has a collision modifier below it."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=cuts, y_segments=cuts, size=0.5)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, 1), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, z), verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for poly in me.polygons: poly.use_smooth = True
    ob = bpy.data.objects.new(name, me); c.objects.link(ob); me.materials.append(mat)
    m = ob.modifiers.new("cloth", "CLOTH"); s = m.settings
    s.quality = 8; s.mass = 0.6; s.air_damping = 2.0
    s.tension_stiffness = 12; s.compression_stiffness = 12; s.shear_stiffness = 6; s.bending_stiffness = 0.4
    m.collision_settings.distance_min = 0.006
    m.collision_settings.use_self_collision = True; m.collision_settings.self_distance_min = 0.006
    return ob

def puffy(name, size, loc, rot_deg, mat, c, pressure=None, seed=0):
    """A pillow shaped like a real one: two fabric faces sewn together at a seam.
    size = (thickness, width, height). Full in the middle, pinched to the seam at the edges,
    corners slightly pointed, with a little irregularity so it does not look machine-made."""
    th, wd, ht = size
    nu, nv = 28, 22
    bm = bmesh.new()
    rnd = math.sin
    def prof(a, b):
        return max(0.0, (1 - abs(a) ** 3.2) * (1 - abs(b) ** 3.2)) ** 0.55
    grid = {}
    for side in (1, -1):
        for i in range(nu + 1):
            for j in range(nv + 1):
                a = -1 + 2 * i / nu; b = -1 + 2 * j / nv
                edge = i in (0, nu) or j in (0, nv)
                key = (i, j) if edge else (i, j, side)
                if key in grid: continue
                wob = 0.06 * rnd(3.1 * a + seed) * rnd(2.3 * b + 1.7 * seed) + 0.03 * rnd(7.0 * a * b + seed)
                x = 0.0 if edge else side * th / 2 * prof(a, b) * (1 + wob)
                # the seam line sags a touch between the corners
                y = a * wd / 2 * (1 - 0.04 * (1 - b * b))
                z = b * ht / 2 * (1 - 0.05 * (1 - a * a))
                grid[key] = bm.verts.new((x, y, z))
    for side in (1, -1):
        for i in range(nu):
            for j in range(nv):
                def v(ii, jj):
                    edge = ii in (0, nu) or jj in (0, nv)
                    return grid[(ii, jj) if edge else (ii, jj, side)]
                quad = [v(i, j), v(i + 1, j), v(i + 1, j + 1), v(i, j + 1)]
                if side < 0: quad.reverse()
                try: bm.faces.new(quad)
                except ValueError: pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for poly in me.polygons: poly.use_smooth = True
    ob = bpy.data.objects.new(name, me); c.objects.link(ob); me.materials.append(mat)
    ob.location = loc; ob.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return ob

def finish_soft(ob, thickness=0.0, subdiv=1):
    if thickness:
        so = ob.modifiers.new("solid", "SOLIDIFY"); so.thickness = thickness; so.offset = 1.0
    if subdiv:
        sd = ob.modifiers.new("smooth", "SUBSURF"); sd.levels = sd.render_levels = subdiv

# ---------------------------------------------------------------- HALL: living
J, F, D = C_JOIN, C_FURN, C_DECOR
# fluted TV feature wall
fl = box("tv_flute", 0.125, 1.0, 0.0, 0.155, 1.028, 2.84, M["WOOD_A"], J, bevel=0.006, seg=2)
array_y(fl, 105, 0.038)
box("tv_flute_back", 0.125, 1.0, 0.0, 0.13, 1.0 + 105 * 0.038, 2.84, M["SHADOW"], J)
box("tv_console", 0.155, 1.55, 0.26, 0.60, 4.45, 0.58, M["STONE"], J, bevel=0.004, seg=2)
box("tv_body", 0.16, 2.27, 1.0, 0.19, 3.73, 1.83, M["BLACK_GLASS"], F, bevel=0.003, seg=1)
box("tv_screen", 0.19, 2.28, 1.01, 0.191, 3.72, 1.82, M["SCREEN"], F)
# sofa (seat faces west, x 3.3..4.3, y 1.6..4.4)
SX0, SX1, SY0, SY1 = 3.30, 4.30, 1.60, 4.40
box("sofa_plinth", SX0 + 0.08, SY0 + 0.08, 0.0, SX1 - 0.08, SY1 - 0.08, 0.12, M["SHADOW"], F)
box("sofa_base", SX0, SY0, 0.12, SX1, SY1, 0.30, M["SOFA_A"], F, bevel=0.03, seg=3)
for i in range(3):
    y0 = SY0 + 0.20 + i * (SY1 - SY0 - 0.40) / 3
    y1 = y0 + (SY1 - SY0 - 0.40) / 3 - 0.01
    box(f"sofa_seat{i}", SX0 + 0.02, y0, 0.30, SX1 - 0.20, y1, 0.44, M["SOFA_A"], F, bevel=0.045, seg=4)
    obox(f"sofa_back{i}", SX1 - 0.13, (y0 + y1) / 2, 0.22, y1 - y0, 0.44, 0.84, 0, M["SOFA_A"], F, bevel=0.06, seg=4)
for nm, y0, y1 in (("sofa_armL", SY0, SY0 + 0.20), ("sofa_armR", SY1 - 0.20, SY1)):
    box(nm, SX0, y0, 0.30, SX1, y1, 0.62, M["SOFA_A"], F, bevel=0.05, seg=4)
box("sofa_backbase", SX1 - 0.20, SY0, 0.30, SX1, SY1, 0.50, M["SOFA_A"], F, bevel=0.04, seg=3)
# rug, coffee tables, side table
box("rug_living", 0.95, 1.25, 0.0, 3.95, 4.75, 0.012, M["RUG_A"], F, bevel=0.005, seg=2)
cyl("coffee_big", 2.25, 2.70, 0.012, 0.37, 0.48, M["STONE"], F, seg=64)
cyl("coffee_small", 2.62, 3.55, 0.012, 0.44, 0.30, M["WOOD_A"], F, seg=64)
cyl("side_top", 3.72, 4.72, 0.52, 0.55, 0.22, M["STONE"], F)
cyl("side_stem", 3.72, 4.72, 0.0, 0.52, 0.025, M["METAL_A"], F)
cyl("side_foot", 3.72, 4.72, 0.0, 0.015, 0.16, M["METAL_A"], F)
# floor lamp by the sofa
cyl("flamp_base", 3.85, 1.25, 0.0, 0.02, 0.15, M["METAL_A"], F)
cyl("flamp_pole", 3.85, 1.25, 0.02, 1.45, 0.012, M["METAL_A"], F)
cyl("flamp_shade", 3.85, 1.25, 1.30, 1.62, 0.21, M["SHADE"], F, seg=48)
_fl = bpy.data.lights.new("flamp_light", "POINT"); _fl.energy = 18; _fl.shadow_soft_size = 0.1
_fl.use_temperature = True; _fl.temperature = 2700
_flo = bpy.data.objects.new("flamp_light", _fl); _flo.location = (3.85, 1.25, 1.45); C_LIGHT.objects.link(_flo)
# armchairs (A / B) and cushions
place("mid_century_lounge_chair", 1.45, 1.30, rot=-135, name="armchair_A", only="A", c=F)
place("modern_arm_chair_01", 1.45, 1.30, rot=-135, name="armchair_B", only="B", c=F)
pillows = asset("throw_pillows_01")
pa = copy_mat(next(s.material for o in pillows.all_objects for s in o.material_slots if s.material and s.material.name.startswith("throw_pillows_01")), "PILLOW_A")
pb = copy_mat(pa, "PILLOW_B")
retint(pa, "#B36A3E", 0.75, 1.15); retint(pb, "#3B3B3A", 0.75, 1.15)
M["PILLOW_A"], M["PILLOW_B"] = pa, pb
swap_material(pillows, "throw_pillows_01", pa)
sofa_cushions = [
    puffy("cushion_L1", (0.13, 0.46, 0.46), (3.98, 1.98, 0.66), (0, 16, 0), M["ACCENT_A"], F, seed=5.2),
    puffy("cushion_L2", (0.12, 0.40, 0.40), (3.90, 2.30, 0.62), (0, 14, 8), M["SOFA_A"], F, seed=6.0),
    puffy("cushion_R1", (0.13, 0.46, 0.46), (3.98, 4.02, 0.66), (0, 16, 0), M["ACCENT_A"], F, seed=7.3),
]
for ob in sofa_cushions: finish_soft(ob, subdiv=1)
zb = books("books_coffee", 2.38, 2.80, 0.37, rot=20, n=2)
place("ceramic_vase_01", 2.05, 2.55, z=0.37, name="vase_coffee")
books("books_console", 0.38, 3.85, 0.58, rot=90)
pot1 = asset("potted_plant_02"); swap_material(pot1, "potted_plant_02_pot", M["STONE_POT"])
place("potted_plant_02", 0.55, 0.55, name="plant_living")

# ---------------------------------------------------------------- HALL: dining
box("dtable_top", 6.00, 2.10, 0.72, 8.20, 3.10, 0.76, M["WOOD_A"], F, bevel=0.008, seg=2)
for nm, xx in (("dtable_legL", 6.35), ("dtable_legR", 7.85)):
    box(nm, xx - 0.04, 2.30, 0.0, xx + 0.04, 2.90, 0.72, M["WOOD_A"], F, bevel=0.004, seg=1)

def dining_chair(nm, x, y, facing):
    """Plain upholstered chair. facing = yaw in degrees the sitter looks toward."""
    r = math.radians(facing); fwd = Vector((math.cos(r), math.sin(r))); side = Vector((-fwd.y, fwd.x))
    def at(f, s): p = Vector((x, y)) + fwd * f + side * s; return p
    c0 = at(0, 0)
    obox(nm + "_seat", c0.x, c0.y, 0.46, 0.46, 0.42, 0.49, facing, M["UPH_A"], F, bevel=0.03, seg=3)
    b = at(-0.21, 0)
    obox(nm + "_back", b.x, b.y, 0.06, 0.44, 0.49, 0.88, facing, M["UPH_A"], F, bevel=0.025, seg=3)
    for f, s in ((0.19, 0.19), (0.19, -0.19), (-0.19, 0.19), (-0.19, -0.19)):
        p = at(f, s)
        cyl(nm + "_leg", p.x, p.y, 0.0, 0.42, 0.012, M["METAL_A"], F, seg=16)

for i, xx in enumerate((6.45, 7.10, 7.75)):
    dining_chair(f"dchair_s{i}", xx, 1.72, 90)
    dining_chair(f"dchair_n{i}", xx, 3.48, -90)
# linear pendant
box("dpend_bar", 6.35, 2.575, 1.52, 7.85, 2.625, 1.575, M["METAL_A"], F, bevel=0.004, seg=1)
box("dpend_led", 6.37, 2.585, 1.518, 7.83, 2.615, 1.521, M["LED"], C_LIGHT)
for xx in (6.5, 7.7):
    cyl("dpend_cable", xx, 2.6, 1.575, H - 0.16, 0.0015, M["CABLE"], F, seg=8)
ld = bpy.data.lights.new("dpend_light", "AREA"); ld.shape = "RECTANGLE"; ld.size = 1.4; ld.size_y = 0.04
ld.energy = 40; ld.use_temperature = True; ld.temperature = 3000
lo = bpy.data.objects.new("dpend_light", ld); lo.location = (7.1, 2.6, 1.50); C_LIGHT.objects.link(lo)
# sideboard on the east wall + art
SBX0, SBX1 = 8.49, 8.94
box("sideboard", SBX0, 1.20, 0.25, SBX1, 3.60, 0.82, M["WOOD_A"], J, bevel=0.003, seg=1)
for k in range(1, 4):
    yy = 1.20 + k * 0.6
    box(f"sideboard_gap{k}", SBX0 - 0.001, yy - 0.002, 0.26, SBX0 + 0.004, yy + 0.002, 0.81, M["SHADOW"], J)
place("ceramic_vase_03", 8.72, 1.55, z=0.82, name="vase_sideboard")
books("books_sideboard", 8.72, 2.95, 0.82, rot=90, n=2)

def art(nm, wall_x=None, wall_y=None, c=(0, 0), w=1.0, h=1.0, zc=1.6, mat="ART_1", face=1):
    """Thin metal frame + canvas on a wall plane. face = +1/-1 direction the art faces."""
    d = 0.03
    if wall_x is not None:
        x0 = wall_x; x1 = wall_x + face * d
        box(nm + "_frame", x0, c - w / 2, zc - h / 2, x1, c + w / 2, zc + h / 2, M["METAL_A"], D)
        box(nm + "_canvas", x1, c - w / 2 + 0.015, zc - h / 2 + 0.015, x1 + face * 0.002, c + w / 2 - 0.015, zc + h / 2 - 0.015, M[mat], D)
        ob = bpy.data.objects[nm + "_canvas"]
    else:
        y0 = wall_y; y1 = wall_y + face * d
        box(nm + "_frame", c - w / 2, y0, zc - h / 2, c + w / 2, y1, zc + h / 2, M["METAL_A"], D)
        box(nm + "_canvas", c - w / 2 + 0.015, y1, zc - h / 2 + 0.015, c + w / 2 - 0.015, y1 + face * 0.002, zc + h / 2 - 0.015, M[mat], D)
        ob = bpy.data.objects[nm + "_canvas"]
    # simple planar UVs for the procedural art
    me = ob.data; uv = me.uv_layers.new()
    vs = [v.co for v in me.vertices]
    ax = 1 if wall_x is not None else 0
    mn = [min(v[ax] for v in vs), min(v[2] for v in vs)]; mx = [max(v[ax] for v in vs), max(v[2] for v in vs)]
    for loop in me.loops:
        v = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((v[ax] - mn[0]) / (mx[0] - mn[0] + 1e-9) * w, (v[2] - mn[1]) / (mx[1] - mn[1] + 1e-9) * h)

art("art_dining", wall_x=SBX1, c=2.40, w=1.30, h=0.95, zc=1.55, mat="ART_1", face=-1)

# ---------------------------------------------------------------- KITCHEN
KY0, KY1 = 9.275, 9.875          # base run depth along the north wall
box("k_plinth", 5.06, KY0 + 0.06, 0.0, 8.34, KY1, 0.10, M["SHADOW"], J)
box("k_base", 5.06, KY0, 0.10, 8.34, KY1, 0.88, M["LACQ_A"], J)
for k in range(1, 6):
    xx = 5.06 + k * (8.34 - 5.06) / 6
    box(f"k_base_gap{k}", xx - 0.002, KY0 - 0.001, 0.10, xx + 0.002, KY0 + 0.004, 0.88, M["SHADOW"], J)
box("k_base_gap_h", 5.06, KY0 - 0.001, 0.68, 8.34, KY0 + 0.004, 0.684, M["SHADOW"], J)
top = box("k_counter", 5.06, KY0 - 0.025, 0.88, 8.34, KY1, 0.92, M["STONE"], J)
cut = box("k_sink_cut", 7.20, 9.36, 0.70, 7.90, 9.78, 1.0, None, J); cut.hide_render = True; cut.display_type = "WIRE"
bm_ = top.modifiers.new("sink", "BOOLEAN"); bm_.object = cut; bm_.operation = "DIFFERENCE"; bm_.solver = "EXACT"
# sink bowl (open-top box)
sx0, sy0, sx1, sy1, sz0, sz1 = 7.20, 9.36, 7.90, 9.78, 0.70, 0.92
v = [(sx0, sy0, sz0), (sx1, sy0, sz0), (sx1, sy1, sz0), (sx0, sy1, sz0), (sx0, sy0, sz1), (sx1, sy0, sz1), (sx1, sy1, sz1), (sx0, sy1, sz1)]
mesh_obj("k_sink", v, [[0, 1, 2, 3], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], M["STEEL"], J)
# mixer
cyl("k_mixer_body", 7.55, 9.72, 0.92, 1.24, 0.022, M["METAL_A"], J)
hcyl("k_mixer_spout", (7.55, 9.72, 1.22), (7.55, 9.50, 1.22), 0.014, M["METAL_A"], J)
hcyl("k_mixer_lever", (7.55, 9.72, 1.08), (7.62, 9.72, 1.10), 0.007, M["METAL_A"], J)
# hob + chimney
box("k_hob", 5.48, 9.36, 0.92, 6.22, 9.82, 0.926, M["BLACK_GLASS"], J)
box("k_hood", 5.40, 9.37, 1.58, 6.30, 9.875, 1.72, M["LACQ_A"], J, bevel=0.004, seg=1)
box("k_hood_stack", 5.70, 9.62, 1.72, 6.00, 9.875, H - 0.16, M["LACQ_A"], J)
# marble backsplash left of the window, slab under it
box("k_splash_L", 5.06, 9.862, 0.92, 6.80, 9.875, 1.58, M["STONE"], J)
box("k_splash_win", 6.80, 9.862, 0.92, 8.30, 9.875, 1.05, M["STONE"], J)
box("k_splash_R", 8.30, 9.862, 0.92, 8.34, 9.875, 1.58, M["STONE"], J)
# tall units on the east wall: fridge | oven tower | pantry
TX0, TX1 = 8.34, 8.94
box("k_tall", TX0, 7.40, 0.10, TX1, 9.875, 2.50, M["WOOD_A"], J)
box("k_tall_plinth", TX0 + 0.05, 7.40, 0.0, TX1, 9.875, 0.10, M["SHADOW"], J)
for yy in (8.225, 9.05):
    box("k_tall_gap", TX0 - 0.001, yy - 0.002, 0.10, TX0 + 0.004, yy + 0.002, 2.50, M["SHADOW"], J)
box("k_tall_gap_f", TX0 - 0.001, 7.40, 1.60, TX0 + 0.004, 8.225, 1.604, M["SHADOW"], J)
box("k_oven", TX0 - 0.004, 8.27, 0.85, TX0 + 0.002, 9.005, 1.45, M["BLACK_GLASS"], J)
box("k_micro", TX0 - 0.004, 8.27, 1.50, TX0 + 0.002, 9.005, 1.88, M["BLACK_GLASS"], J)
for yy, z0, z1 in ((8.18, 0.25, 1.50), (8.18, 1.70, 2.35), (9.10, 0.6, 1.9)):
    box("k_pull", TX0 - 0.03, yy - 0.006, z0, TX0 - 0.005, yy + 0.006, z1, M["METAL_A"], J)
box("k_tall_bulk", TX0, 7.40, 2.50, TX1, 9.875, H - 0.16, M["PLASTER"], J)
# island with fluted wood front and marble top
IX0, IX1, IY0, IY1 = 6.10, 7.90, 7.475, 8.325
box("k_island_core", IX0, IY0, 0.0, IX1, IY1, 0.88, M["WOOD_A"], J)
fl2 = box("k_island_flute", IX0 + 0.01, IY0 - 0.02, 0.06, IX0 + 0.038, IY0, 0.86, M["WOOD_A"], J, bevel=0.006, seg=2)
array_x(fl2, 47, 0.038)
box("k_island_kick", IX0 + 0.04, IY0, 0.0, IX1 - 0.04, IY1 - 0.04, 0.06, M["SHADOW"], J)
box("k_island_top", IX0 - 0.03, IY0 - 0.28, 0.88, IX1 + 0.03, IY1 + 0.03, 0.92, M["STONE"], J, bevel=0.003, seg=1)
for i, xx in enumerate((6.45, 7.0, 7.55)):
    cyl(f"stool{i}_seat", xx, 7.02, 0.62, 0.68, 0.19, M["UPH_A"], F)
    cyl(f"stool{i}_stem", xx, 7.02, 0.0, 0.62, 0.02, M["METAL_A"], F, seg=16)
    cyl(f"stool{i}_foot", xx, 7.02, 0.0, 0.012, 0.2, M["METAL_A"], F)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.007, location=(xx, 7.02, 0.25))
    t_ = bpy.context.active_object; t_.name = f"stool{i}_ring"; t_.data.materials.append(M["METAL_A"])
    for cc in t_.users_collection: cc.objects.unlink(t_)
    F.objects.link(t_)
lamp = asset("modern_ceiling_lamp_01")
lamp_h = lamp["size"][2]
for xx in (6.55, 7.45):
    place("modern_ceiling_lamp_01", xx, 7.90, z=H - 0.16 - lamp_h, name="k_pendant", c=C_LIGHT)
    pl = bpy.data.lights.new("k_pendant_light", "POINT"); pl.energy = 12; pl.shadow_soft_size = 0.08
    pl.use_temperature = True; pl.temperature = 2900
    po = bpy.data.objects.new("k_pendant_light", pl); po.location = (xx, 7.90, H - 0.16 - lamp_h + 0.12); C_LIGHT.objects.link(po)
place("wooden_cutting_board", 6.55, 9.58, z=0.92, rot=8, name="board")
place("lemon", 6.48, 9.56, z=0.92 + 0.02, name="lemon1")
place("lemon", 6.62, 9.62, z=0.92 + 0.02, rot=60, name="lemon2")
# ceramic fruit bowl on the island
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=0.16)
bmesh.ops.delete(bm, geom=[v_ for v_ in bm.verts if v_.co.z > 0.0001], context="VERTS")
bmesh.ops.scale(bm, vec=(1, 1, 0.55), verts=bm.verts)
bmesh.ops.translate(bm, vec=(7.25, 7.85, 0.92 + 0.088), verts=bm.verts)
me = bpy.data.meshes.new("fruit_bowl"); bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
bowl = bpy.data.objects.new("fruit_bowl", me); D.objects.link(bowl); me.materials.append(M["CERAMIC_MATTE"])
sol = bowl.modifiers.new("solid", "SOLIDIFY"); sol.thickness = 0.006
for i, (dx, dy) in enumerate(((0.0, 0.0), (0.07, 0.03), (-0.05, 0.05))):
    place("food_apple_01", 7.25 + dx, 7.85 + dy, z=0.94 + (0.03 if i else 0.0), rot=40 * i, name=f"apple{i}")
place("ceramic_vase_01", 6.35, 7.95, z=0.92, name="vase_island", scale=0.8)
for k, zz in enumerate((1.20, 1.62, 2.04)):
    box(f"k_shelf{k}", 5.06, 6.75, zz, 5.32, 8.75, zz + 0.035, M["WOOD_A"], J, bevel=0.002, seg=1)
place("ceramic_vase_03", 5.19, 7.05, z=1.235, name="shelf_vase1", scale=0.6)
place("ceramic_vase_01", 5.19, 8.40, z=1.655, name="shelf_vase2", scale=0.7)
books("books_shelf", 5.20, 7.70, 1.235, rot=90, n=3)
books("books_shelf2", 5.20, 7.40, 2.075, rot=90, n=2)
place("lemon", 5.19, 7.95, z=2.075, name="shelf_lemon")
place("wall_clock", 5.085, 7.75, z=2.30, rot=90, name="clock")

# ---------------------------------------------------------------- FOYER + STAIR
st = L["stair"]
R_ = st["rise"]; BZ = st["base_z"]; TOP = BZ + R_ * st["risers"]      # 0.8 quarter landing, 3.2 upper floor
# lower flight: faces into the foyer, entered from the south, cantilevered off the kitchen wall
lo = st["lower"]; lx0, lx1 = lo["x"]; ly0, ly1 = lo["y"]
n_lo = lo["risers"] - 1; go_lo = (ly1 - ly0) / n_lo
for k in range(n_lo):
    y0 = ly0 + go_lo * k; zt_ = R_ * (k + 1)
    box(f"tread_lo{k}", lx0, y0, zt_ - 0.06, lx1, y0 + go_lo + 0.02, zt_, M["WOOD_A"], J, bevel=0.004, seg=1)
qx0, qy0, qx1, qy1 = st["quarter"]
box("quarter_landing", qx0, qy0, BZ - 0.08, qx1, qy1, BZ, M["WOOD_A"], J, bevel=0.004, seg=1)
# main flight: floating treads along the north wall, rising west to the upper landing
n_tr = st["risers"] - 1; run = (st["x_bottom"] - st["x_top"]) / n_tr
SY0_, SY1_ = st["y"]
for i in range(n_tr):
    xb = st["x_bottom"] - run * i; xa = xb - run - 0.02
    zt_ = BZ + R_ * (i + 1)
    box(f"tread{i:02d}", xa, SY0_, zt_ - 0.06, xb, SY1_, zt_, M["WOOD_A"], J, bevel=0.004, seg=1)
LX0, LY0, LX1, LY1 = st["landing"]
box("landing_slab", LX0, LY0, H, LX1, LY1, TOP - 0.02, M["CEILING"], C_ARCH)
box("landing_floor", LX0, LY0, TOP - 0.02, LX1, LY1, TOP, M["WOOD_A"], C_ARCH)
# frameless glass on every open side, one continuous handrail
def rail_glass(name="GLASS_RAIL"):
    """Balustrade glass as you see it in life: thin and clear, no bending of the view behind,
    only a faint reflection that grows at grazing angles, and a hint of green at the edges."""
    m, nt = new_mat(name)
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.96, 0.985, 0.975, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.02
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.08
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.35
    nt.links.new(lw.outputs["Fresnel"], mul.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs[0], mx.inputs["Fac"]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m
M["GLASS_RAIL"] = rail_glass()
gy = SY0_ - 0.02; gx = lx0 - 0.02; top_off = 1.0
def glass_panel(nm, p0, p1, zb0, zb1, h):
    """vertical glass between two plan points, bottom edge from zb0 to zb1, height h"""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0; ln = math.hypot(dx, dy); nx, ny = -dy / ln * 0.006, dx / ln * 0.006
    v = [(x0 - nx, y0 - ny, zb0), (x1 - nx, y1 - ny, zb1), (x1 - nx, y1 - ny, zb1 + h), (x0 - nx, y0 - ny, zb0 + h),
         (x0 + nx, y0 + ny, zb0), (x1 + nx, y1 + ny, zb1), (x1 + nx, y1 + ny, zb1 + h), (x0 + nx, y0 + ny, zb0 + h)]
    mesh_obj(nm, v, [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], M["GLASS_RAIL"], J)
glass_panel("stair_glass_lo", (gx, ly0), (gx, gy), 0.0, BZ - 0.10, top_off + 0.1)
glass_panel("stair_glass", (gx, gy), (st["x_top"], gy), BZ - 0.10, TOP - 0.10, top_off + 0.1)
glass_panel("landing_glass", (LX1 + 0.006, LY0), (LX1 + 0.006, gy), TOP, TOP, top_off)
for i in range(1, n_tr, 3):
    xx = st["x_bottom"] - run * (i + 0.5)
    cyl(f"glass_clamp{i}", 0, 0, 0, 0.03, 0.022, M["METAL_A"], J)
    bpy.data.objects[f"glass_clamp{i}"].matrix_world = Matrix.Translation((xx, gy - 0.02, BZ + R_ * (i + 1) - 0.03)) @ Matrix.Rotation(math.radians(90), 4, "X")
hr = top_off + 0.12
hcyl("stair_rail_lo", (gx, ly0 + 0.05, hr - 0.1), (gx, gy, BZ - 0.1 + hr), 0.02, M["METAL_A"], J)
hcyl("stair_rail", (gx, gy, BZ - 0.1 + hr), (st["x_top"], gy, TOP - 0.1 + hr), 0.02, M["METAL_A"], J)
hcyl("landing_rail", (LX1, LY0, TOP + top_off + 0.02), (LX1, gy, TOP + top_off + 0.02), 0.02, M["METAL_A"], J)
# ring pendant in the double-height void
bpy.ops.mesh.primitive_torus_add(major_radius=0.65, minor_radius=0.025, major_segments=96, location=(2.7, 7.7, 4.4))
ring = bpy.context.active_object; ring.name = "foyer_ring"; ring.data.materials.append(M["METAL_A"])
for cc in ring.users_collection: cc.objects.unlink(ring)
C_LIGHT.objects.link(ring)
bpy.ops.mesh.primitive_torus_add(major_radius=0.65, minor_radius=0.012, major_segments=96, location=(2.7, 7.7, 4.37))
rl = bpy.context.active_object; rl.name = "foyer_ring_led"; rl.data.materials.append(M["LED"])
for cc in rl.users_collection: cc.objects.unlink(rl)
C_LIGHT.objects.link(rl)
for ang in (0, 120, 240):
    a_ = math.radians(ang)
    cyl("foyer_cable", 2.7 + 0.65 * math.cos(a_), 7.7 + 0.65 * math.sin(a_), 4.42, L["double_height"], 0.0015, M["CABLE"], C_LIGHT, seg=8)
art("art_foyer", wall_x=4.94, c=6.95, w=1.05, h=1.55, zc=1.70, mat="ART_3", face=-1)
box("foyer_console", 4.60, 6.30, 0.78, 4.94, 7.55, 0.86, M["WOOD_A"], J, bevel=0.003, seg=1)
place("potted_plant_04", 4.75, 6.52, z=0.86, name="succulent_foyer")
place("ceramic_vase_03", 4.75, 7.30, z=0.86, name="vase_foyer", scale=0.8)
place("pachira_aquatica_01", 0.70, 8.55, name="money_tree", variant="a")   # under the upper landing
pot2 = asset("potted_plant_01"); swap_material(pot2, "potted_plant_01_pot", M["STONE_POT"])

# ---------------------------------------------------------------- BEDROOM
# headboard wall: upholstered channels + wood above + hidden LED
for i in range(13):
    y0 = 1.0 + i * 0.3077
    box(f"hb_panel{i}", 13.795, y0 + 0.004, 0.0, 13.875, y0 + 0.3037, 1.25, M["UPH_A"], J, bevel=0.02, seg=3)
box("hb_wood", 13.835, 1.0, 1.25, 13.875, 5.0, H - 0.16, M["WOOD_A"], J)
box("hb_led", 13.79, 1.0, 1.245, 13.80, 5.0, 1.252, M["LED_SOFT"], C_LIGHT)
# bed
# bed: soft upholstered low base, deep mattress, duvet and throw draped by cloth simulation,
# pillows inflated by cloth pressure so they read as plush rather than boxes
box("bed_plinth", 11.90, 2.15, 0.0, 13.65, 3.85, 0.07, M["SHADOW"], F)
base = box("bed_base", 11.66, 1.97, 0.07, 13.795, 4.03, 0.32, M["UPH_A"], F, bevel=0.05, seg=5)
matt = box("bed_mattress", 11.74, 2.05, 0.32, 13.78, 3.95, 0.56, M["SHEET"], F, bevel=0.07, seg=6)
collider(base); collider(matt)
pillows_bed = [
    # sleeping pillows lying flat on the mattress at the head of the bed (rot y -90 = flat)
    puffy("pillow_back0", (0.16, 0.76, 0.52), (13.50, 2.52, 0.635), (0, -90, 2), M["SHEET"], F, seed=0.4),
    puffy("pillow_back1", (0.16, 0.76, 0.52), (13.50, 3.48, 0.635), (0, -90, -2), M["SHEET"], F, seed=1.9),
    # decorative pillows: bottom edge on the mattress, leaning back onto the sleeping pillows
    puffy("pillow_front0", (0.14, 0.60, 0.44), (13.17, 2.60, 0.74), (0, 36, 4), M["DUVET"], F, seed=2.7),
    puffy("pillow_front1", (0.14, 0.60, 0.44), (13.17, 3.40, 0.74), (0, 36, -4), M["DUVET"], F, seed=3.3),
    puffy("pillow_accent", (0.11, 0.46, 0.28), (13.03, 3.0, 0.685), (0, 30, 0), M["ACCENT_A"], F, seed=4.1),
]
duvet = cloth_sheet("bed_duvet", 11.45, 1.72, 13.02, 4.28, 0.66, M["DUVET"], F)
simulate([duvet], 34)
for ob in pillows_bed: finish_soft(ob, subdiv=1)
finish_soft(duvet, thickness=0.035, subdiv=1)
collider(duvet, thick=0.004)
throw = cloth_sheet("bed_throw", 11.70, 1.62, 12.28, 4.38, 0.82, M["ACCENT_A"], F, cuts=40)
simulate([throw], 30)
finish_soft(throw, thickness=0.012, subdiv=1)
for ob in (base, matt, duvet):
    for m in list(ob.modifiers):
        if m.type == "COLLISION": ob.modifiers.remove(m)
for nm, y0, y1 in (("bedside_L", 1.38, 1.93), ("bedside_R", 4.07, 4.62)):
    box(nm, 13.30, y0, 0.36, 13.795, y1, 0.56, M["WOOD_A"], F, bevel=0.003, seg=1)
    box(nm + "_gap", 13.299, y0, 0.455, 13.304, y1, 0.459, M["SHADOW"], F)
    yy = (y0 + y1) / 2
    place("modern_ceiling_lamp_01", 13.55, yy, z=H - 0.16 - lamp_h, name="bed_pendant", c=C_LIGHT)
    pl = bpy.data.lights.new("bed_pendant_light", "POINT"); pl.energy = 10; pl.shadow_soft_size = 0.08
    pl.use_temperature = True; pl.temperature = 2800
    po = bpy.data.objects.new("bed_pendant_light", pl); po.location = (13.55, yy, H - 0.16 - lamp_h + 0.12); C_LIGHT.objects.link(po)
place("ceramic_vase_01", 13.52, 4.45, z=0.56, name="vase_bedside", scale=0.7)
box("rug_bed", 10.95, 1.15, 0.0, 13.72, 4.85, 0.012, M["RUG_A"], F, bevel=0.005, seg=2)
# north wall: the doorway into the walk-in wardrobe (layout.json open_dressing) replaces the old built-in wardrobe
# floating desk + chair on the west wall
box("desk_top", 9.06, 0.95, 0.74, 9.62, 2.45, 0.78, M["WOOD_A"], F, bevel=0.003, seg=1)
box("desk_drawer", 9.06, 1.30, 0.62, 9.58, 2.10, 0.74, M["WOOD_A"], F, bevel=0.002, seg=1)
dining_chair("desk_chair", 9.92, 1.70, 180)
art("art_desk", wall_x=9.06, c=1.70, w=0.90, h=0.65, zc=1.45, mat="ART_2", face=1)
books("books_desk", 9.30, 2.10, 0.78, rot=95, n=2)
place("standing_picture_frame_02", 9.25, 1.20, z=0.78, rot=-70, name="photo_desk")
bpy.data.objects["photo_desk"].hide_render = True  # classic frame: dropped from the brief
place("mid_century_lounge_chair", 12.45, 0.95, rot=-30, name="bed_chair_A", only="A", c=F)
place("modern_arm_chair_01", 12.45, 0.95, rot=-30, name="bed_chair_B", only="B", c=F)
cyl("calathea_pot", 13.45, 0.50, 0.0, 0.30, 0.17, M["STONE_POT"], D, r2=0.15)
place("calathea_orbifolia_01", 13.45, 0.50, z=0.28, name="calathea_bed", variant="a")
place("potted_plant_01", 10.0, 0.50, name="tree_bed")

# ---------------------------------------------------------------- BATHROOM
BW = 10.572                        # west tile face
box("vanity", BW, 7.00, 0.45, BW + 0.50, 8.60, 0.85, M["WOOD_A"], J, bevel=0.003, seg=1)
box("vanity_gap", BW + 0.499, 7.79, 0.46, BW + 0.504, 7.81, 0.84, M["SHADOW"], J)
box("vanity_top", BW, 6.98, 0.85, BW + 0.52, 8.62, 0.88, M["STONE"], J)
basin = cyl("basin_outer", BW + 0.27, 7.80, 0.88, 1.02, 0.20, M["CERAMIC"], J, seg=64)
inner = cyl("basin_inner", BW + 0.27, 7.80, 0.90, 1.10, 0.185, M["CERAMIC"], J, seg=64)
inner.hide_render = True; inner.display_type = "WIRE"
bmod = basin.modifiers.new("hollow", "BOOLEAN"); bmod.object = inner; bmod.operation = "DIFFERENCE"; bmod.solver = "EXACT"
cyl("basin_mixer_plate", 0, 0, 0, 0.01, 0.035, M["METAL_A"], J)
bpy.data.objects["basin_mixer_plate"].matrix_world = Matrix.Translation((BW + 0.005, 7.80, 1.12)) @ Matrix.Rotation(math.radians(90), 4, "Y")
hcyl("basin_spout", (BW, 7.80, 1.12), (BW + 0.20, 7.80, 1.12), 0.012, M["METAL_A"], J)
hcyl("basin_handle", (BW, 7.95, 1.12), (BW + 0.06, 7.95, 1.12), 0.012, M["METAL_A"], J)
box("mirror_glow", BW, 7.12, 1.08, BW + 0.012, 8.48, 2.12, M["LED_SOFT"], C_LIGHT)
box("mirror", BW + 0.012, 7.15, 1.11, BW + 0.03, 8.45, 2.09, M["MIRROR"], J, bevel=0.004, seg=1)
place("potted_plant_04", BW + 0.30, 8.38, z=0.88, name="succulent_bath", scale=0.8)
# wall-hung WC on the north wall
WN = 9.863
box("wc_bowl", 11.52, WN - 0.56, 0.24, 11.90, WN, 0.42, M["CERAMIC"], J, bevel=0.07, seg=6)
box("wc_seat", 11.53, WN - 0.55, 0.42, 11.89, WN - 0.04, 0.44, M["CERAMIC"], J, bevel=0.012, seg=3)
box("wc_plate", 11.59, WN - 0.006, 1.00, 11.83, WN, 1.16, M["METAL_A"], J, bevel=0.003, seg=1)
hcyl("health_faucet", (12.05, WN, 0.62), (12.05, WN - 0.08, 0.62), 0.014, M["METAL_A"], J)
hcyl("roll_holder", (BW, 9.30, 0.72), (BW + 0.14, 9.30, 0.72), 0.008, M["METAL_A"], J)
# walk-in shower: glass screen, rain head, valve, linear drain
box("shower_glass", 12.395, 8.55, 0.0, 12.405, WN, 2.10, M["GLASS"], J)
box("shower_glass_profile", 12.39, 8.55, 2.10, 12.41, WN, 2.12, M["METAL_A"], J)
hcyl("shower_arm", (13.10, WN, 2.28), (13.10, 9.45, 2.28), 0.012, M["METAL_A"], J)
box("shower_head", 12.95, 9.30, 2.255, 13.25, 9.60, 2.27, M["METAL_A"], J, bevel=0.004, seg=1)
cyl("shower_valve", 0, 0, 0, 0.012, 0.075, M["METAL_A"], J)
bpy.data.objects["shower_valve"].matrix_world = Matrix.Translation((13.10, WN - 0.006, 1.10)) @ Matrix.Rotation(math.radians(90), 4, "X")
hcyl("shower_knob", (13.10, WN, 1.10), (13.10, WN - 0.06, 1.10), 0.02, M["METAL_A"], J)
box("shower_drain", 12.50, 9.74, 0.0, 13.80, 9.80, 0.002, M["METAL_A"], J)
# towel rail + robe hook
for zz in (1.05, 1.35):
    hcyl("towel_bar", (13.869, 6.45, zz), (13.869, 7.05, zz), 0.01, M["METAL_A"], J)
    hcyl("towel_bar_post", (13.869, 6.45, zz), (13.80, 6.45, zz), 0.008, M["METAL_A"], J)
    hcyl("towel_bar_post", (13.869, 7.05, zz), (13.80, 7.05, zz), 0.008, M["METAL_A"], J)
box("towel", 13.75, 6.50, 0.75, 13.80, 7.00, 1.36, M["DUVET"], D, bevel=0.015, seg=3)

# ---------------------------------------------------------------- DRESSING (walk-in wardrobe, entered from the bedroom)
import random as _random
_rng = _random.Random(11)
DX0, DX1, DY0, DY1 = 9.06, 10.44, 6.06, 9.875       # inner wall faces
for i, hx in enumerate(("#2F2D2B", "#ECE7DF", "#B8A288", "#6D7884", "#8A6650", "#D6CFC3", "#4B5046")):
    M[f"CLOTH_{i}"] = principled(f"CLOTH_{i}", hx, rough=0.85, **{"Sheen Weight": 0.4})
def garment(nm, cx, cy, top, length, width, thick, rot_deg, mat):
    """A hanging garment: sloped shoulders, soft rounded sides, a slight flare and loose folds toward
    the hem, on a wooden hanger with a metal hook. Width runs across the rail (world x)."""
    nx, nz = 10, 14
    ph = _rng.uniform(0, 6.28)
    def ring(side):
        rows = []
        for r in range(nz + 1):
            t = r / nz; z = top - t * length
            drop = top - z
            hw = 0.045 + (width / 2 - 0.045) * min(1.0, drop / 0.075) if drop < 0.075 else width / 2 * (1 + 0.06 * t)
            row = []
            for c in range(nx + 1):
                s = -1 + 2 * c / nx
                bulge = (max(0.0, 1 - s ** 4)) ** 0.5 * (0.35 + 0.65 * min(1.0, drop / 0.12))
                fold = 0.006 * math.sin(s * 7.0 + ph) * t
                row.append((s * hw, side * thick / 2 * bulge + fold, z))
            rows.append(row)
        return rows
    bm = bmesh.new()
    F_ = [[bm.verts.new(p) for p in row] for row in ring(1)]
    B_ = [[bm.verts.new(p) for p in row] for row in ring(-1)]
    for r in range(nz):
        for c in range(nx):
            bm.faces.new((F_[r][c], F_[r][c + 1], F_[r + 1][c + 1], F_[r + 1][c]))
            bm.faces.new((B_[r][c + 1], B_[r][c], B_[r + 1][c], B_[r + 1][c + 1]))
    for c in range(nx):                              # close the shoulders and the hem
        bm.faces.new((F_[0][c + 1], F_[0][c], B_[0][c], B_[0][c + 1]))
        bm.faces.new((F_[nz][c], F_[nz][c + 1], B_[nz][c + 1], B_[nz][c]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)   # side seams meet at zero thickness
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rot = Matrix.Rotation(math.radians(rot_deg), 4, "Z")
    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, 0)) @ rot, verts=bm.verts)
    me = bpy.data.meshes.new(nm); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(nm, me); D.objects.link(ob); me.materials.append(mat)
    # hanger: two arms along the shoulders, and the hook up to the rail
    for sd in (-1, 1):
        e = rot @ Vector((sd * (width / 2 - 0.02), 0, 0))
        hcyl(nm + f"_hanger{sd}", (cx, cy, top + 0.012), (cx + e.x, cy + e.y, top - 0.062), 0.006, M["WOOD_A"], J)
    cyl(nm + "_hook", cx, cy, top + 0.012, 1.955, 0.0025, M["METAL_A"], J, seg=8)
    return ob

HD = 0.50                                            # hanging depth on the west wall
BAYS = 4; BL = (DY1 - DY0) / BAYS
for k in range(BAYS + 1):                            # wood fins between bays
    yy = min(max(DY0 + k * BL, DY0 + 0.0125), DY1 - 0.0125)
    box(f"dr_fin{k}", DX0, yy - 0.0125, 0.0, DX0 + HD, yy + 0.0125, 2.40, M["WOOD_A"], J, bevel=0.003, seg=1)
box("dr_topshelf", DX0, DY0, 2.10, DX0 + 0.22, DY1, 2.13, M["WOOD_A"], J, bevel=0.002, seg=1)
box("dr_led", DX0 + 0.21, DY0 + 0.03, 2.094, DX0 + 0.22, DY1 - 0.03, 2.10, M["LED_SOFT"], C_LIGHT)
for k in range(BAYS):
    b0, b1 = DY0 + k * BL + 0.0125, DY0 + (k + 1) * BL - 0.0125
    if k in (0, 2):                                  # a storage box on the top shelf, every other bay
        cy_ = (b0 + b1) / 2
        box(f"dr_box{k}", DX0 + 0.02, cy_ - 0.16, 2.13, DX0 + 0.20, cy_ + 0.16, 2.32, M["LACQ_A"], D, bevel=0.006, seg=2)
    if k == BAYS - 1:                                # last bay: shelves with folded stacks
        for s, zz in enumerate((0.30, 0.70, 1.10, 1.50)):
            box(f"dr_shelf{s}", DX0, b0, zz - 0.025, DX0 + HD, b1, zz, M["WOOD_A"], J, bevel=0.002, seg=1)
            for q in range(3):
                cy_ = b0 + (q + 0.5) * (b1 - b0) / 3
                h = 0.08 + 0.05 * _rng.random()
                box(f"dr_fold{s}{q}", DX0 + 0.08, cy_ - 0.12, zz, DX0 + 0.40, cy_ + 0.12, zz + h,
                    M[f"CLOTH_{_rng.randrange(7)}"], D, bevel=0.012, seg=2)
        continue
    hcyl(f"dr_rail{k}", (DX0 + 0.27, b0, 1.95), (DX0 + 0.27, b1, 1.95), 0.012, M["METAL_A"], J)
    yy = b0 + 0.06
    while yy < b1 - 0.05:                            # hanging garments on wooden hangers
        ln = _rng.choice((0.72, 0.80, 0.92, 1.10)) if k != 0 else _rng.choice((1.05, 1.20))   # first bay: coats and dresses
        garment(f"dr_garment{k}_{int(yy * 1000)}", DX0 + 0.27, yy, 1.89, ln, _rng.uniform(0.38, 0.46),
                _rng.uniform(0.022, 0.05), _rng.uniform(-6, 6), M[f"CLOTH_{_rng.randrange(7)}"])
        yy += _rng.uniform(0.06, 0.09)
    box(f"dr_shoeshelf{k}", DX0, b0, 0.18, DX0 + 0.40, b1, 0.20, M["WOOD_A"], J, bevel=0.002, seg=1)
# east wall: low chest of drawers with a stone top, full-length mirror by the entrance end
CD = 0.36
box("dr_chest", DX1 - CD, 7.20, 0.08, DX1, DY1, 0.90, M["WOOD_A"], J, bevel=0.003, seg=1)
box("dr_chest_plinth", DX1 - CD + 0.03, 7.20, 0.0, DX1, DY1, 0.08, M["SHADOW"], J)
for zz in (0.36, 0.63):
    box(f"dr_chest_gap{zz}", DX1 - CD - 0.001, 7.20, zz - 0.002, DX1 - CD + 0.004, DY1, zz + 0.002, M["SHADOW"], J)
box("dr_chest_top", DX1 - CD - 0.01, 7.19, 0.90, DX1, DY1, 0.93, M["STONE"], J)
box("dr_tray", DX1 - 0.30, 8.20, 0.93, DX1 - 0.08, 8.55, 0.95, M["METAL_A"], D, bevel=0.004, seg=1)
place("potted_plant_04", DX1 - 0.18, 9.45, z=0.93, name="succulent_dress", scale=0.7)
box("dr_mirror", DX1 - 0.02, 6.25, 0.10, DX1, 7.00, 2.10, M["MIRROR"], J, bevel=0.004, seg=1)
box("dr_mirror_frame", DX1 - 0.012, 6.23, 0.08, DX1 - 0.002, 7.02, 2.12, M["METAL_A"], J)
box("rug_dress", 9.64, 6.30, 0.0, 10.02, 9.60, 0.012, M["RUG_A"], F, bevel=0.005, seg=2)
for j, yy in enumerate((6.75, 7.95, 9.15)):
    cyl(f"dl_dress_{j}", 9.80, yy, H - 0.004, H, 0.035, M["LED_SOFT"], C_LIGHT, seg=24)
    ld = bpy.data.lights.new("spot_dress", "SPOT"); ld.energy = 20.0; ld.spot_size = math.radians(110)
    ld.spot_blend = 0.7; ld.shadow_soft_size = 0.03; ld.use_temperature = True; ld.temperature = 4000   # neutral white in the wardrobe so clothes show their true colours
    ob = bpy.data.objects.new(f"spot_dress_{j}", ld); ob.location = (9.80, yy, H - 0.01); C_LIGHT.objects.link(ob)

# ---------------------------------------------------------------- sheer curtains (stacked at window ends)
def curtain(nm, x0, x1, y, z0=0.02, z1=H - 0.17, folds=10):
    pts = []
    for i in range(folds * 2 + 1):
        xx = x0 + (x1 - x0) * i / (folds * 2)
        pts.append((xx, y + (0.035 if i % 2 else 0.0)))
    v = [(x, yy, z0) for x, yy in pts] + [(x, yy, z1) for x, yy in pts]
    n = len(pts)
    f = [[i, i + 1, i + 1 + n, i + n] for i in range(n - 1)]
    ob = mesh_obj(nm, v, f, M["SHADE"], D, smooth=True)
    ob.modifiers.new("sub", "SUBSURF").levels = 2
    return ob

curtain("curtain_l1", 0.20, 0.75, 0.30)
curtain("curtain_l2", 4.45, 5.15, 0.30)
curtain("curtain_d1", 8.65, 8.90, 0.30, folds=4)
curtain("curtain_b1", 9.50, 9.95, 0.30)
curtain("curtain_b2", 13.05, 13.50, 0.30)
box("curtain_track_h", 0.15, 0.24, H - 0.17, 8.90, 0.27, H - 0.16, M["FRAME"], D)
box("curtain_track_b", 9.10, 0.24, H - 0.17, 13.80, 0.27, H - 0.16, M["FRAME"], D)

# ---------------------------------------------------------------- downlights (grid under each drop panel)
def downlights(rid, nx, ny, energy=7.0, spot=math.radians(110)):
    x0, y0, x1, y1 = L["rooms"][rid]["rect"]
    x0 += 0.9; y0 += 0.9; x1 -= 0.9; y1 -= 0.9
    for i in range(nx):
        for j in range(ny):
            x = x0 + (x1 - x0) * (i / (nx - 1) if nx > 1 else 0.5)
            y = y0 + (y1 - y0) * (j / (ny - 1) if ny > 1 else 0.5)
            cyl(f"dl_{rid}_{i}{j}", x, y, H - 0.163, H - 0.16, 0.035, M["LED_SOFT"], C_LIGHT, seg=24)
            ld = bpy.data.lights.new(f"spot_{rid}", "SPOT"); ld.energy = energy; ld.spot_size = spot
            ld.spot_blend = 0.7; ld.shadow_soft_size = 0.03; ld.use_temperature = True; ld.temperature = 3000
            ob = bpy.data.objects.new(f"spot_{rid}_{i}{j}", ld); ob.location = (x, y, H - 0.17); C_LIGHT.objects.link(ob)

downlights("hall", 5, 3)
downlights("kitchen", 2, 2)
downlights("bedroom", 3, 2)
downlights("bathroom", 2, 2, energy=6.0)

# ---------------------------------------------------------------- world, cameras, render settings
world = bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
wn = world.node_tree
env = wn.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(os.path.join(PH, "hotel_rooftop_balcony", "hotel_rooftop_balcony_4k.hdr"))
wtc = wn.nodes.new("ShaderNodeTexCoord"); wmp = wn.nodes.new("ShaderNodeMapping")
wmp.inputs["Rotation"].default_value = (0, 0, math.radians(200))
wn.links.new(wtc.outputs["Generated"], wmp.inputs["Vector"]); wn.links.new(wmp.outputs["Vector"], env.inputs["Vector"])
bg = wn.nodes["Background"]; bg.inputs["Strength"].default_value = 5.0
wn.links.new(env.outputs["Color"], bg.inputs["Color"])

for cid, cam in L["cameras"].items():
    cd = bpy.data.cameras.new(f"cam_{cid}"); cd.type = "PANO"; cd.panorama_type = "EQUIRECTANGULAR"
    cd.clip_start = 0.05
    co = bpy.data.objects.new(f"cam_{cid}", cd); co.location = cam["pos"]
    co.rotation_euler = (math.radians(90), 0, 0)   # level horizon; yaw 0 = looking +Y (north)
    C_CAM.objects.link(co)
scene.camera = bpy.data.objects["cam_living"]

scene.render.engine = "CYCLES"
cy = scene.cycles
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for d in prefs.devices: d.use = d.type == "OPTIX"
    cy.device = "GPU"
except Exception as ex:
    print("GPU setup failed:", ex)
cy.samples = 64; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces = 8; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.blur_glossy = 1.0; cy.use_light_tree = True
scene.render.resolution_x = 2048; scene.render.resolution_y = 1024
scene.view_settings.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"):
    try:
        scene.view_settings.look = look; break
    except Exception:
        pass
scene.view_settings.exposure = 1.2

# keep the unused Option B materials when saving (Blender drops zero-user data)
for m in bpy.data.materials:
    if m.name.endswith(("_A", "_B")):
        m.use_fake_user = True

# hide the Option B variants on the saved (Option A) scene
for ob in bpy.data.objects:
    if ob.get("only") == "B": ob.hide_render = True; ob.hide_viewport = True

# ---------------------------------------------------------------- texture check + save
missing = []
for img in bpy.data.images:
    if img.source == "FILE":
        p = bpy.path.abspath(img.filepath)
        if not os.path.exists(p): missing.append((img.name, img.filepath))
print("IMAGES", len(bpy.data.images), "MISSING", missing[:10])
bpy.ops.wm.save_as_mainfile(filepath=OUT)
bpy.ops.file.make_paths_absolute()
bpy.ops.wm.save_mainfile()
print("SAVED", OUT, "objects:", len(bpy.data.objects))
