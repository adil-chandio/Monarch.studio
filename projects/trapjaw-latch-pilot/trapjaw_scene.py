"""
Trap-jaw ant pilot — scene construction (season 'small-machines', episode 2)
============================================================================
Units are millimetres: 1 Blender unit = 1 mm (`scale_length = 0.001`). An
Odontomachus worker's head is ~2.4 mm wide, its mandibles ~1.6 mm long, and the
latch gap the film measures with a feeler gauge is tens of microns — which is why
every dimension below is written in millimetres with real numbers attached.

Everything here is geometry and light. The *motion* comes from
`trapjaw_physics.py`, which integrates the latch-spring release; nothing is
keyframed by eye.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import bpy
from mathutils import Vector


# ---------------------------------------------------------------- scale & look
MM = 1.0                     # one scene unit is one millimetre
HEAD_W, HEAD_D, HEAD_H = 2.3, 3.3, 1.85
MANDIBLE_LEN = 1.75
MANDIBLE_BASE_R = 0.145
LATCH_GAP_MM = 0.040         # 40 um — the number the feeler gauge proves


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"
    return scene


def _srgb(r, g, b, a=1.0):
    """Scene-linear from display values (Blender expects linear)."""
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


# ------------------------------------------------------------------- materials
def chitin_material(name="Chitin", base=(0.36, 0.17, 0.06), rough=0.34, sss=0.22):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.subsurface_method = "BURLEY"
    bsdf.inputs["Base Color"].default_value = _srgb(*base)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (0.9, 0.42, 0.16)
    bsdf.inputs["Subsurface Scale"].default_value = 0.08
    bsdf.inputs["IOR"].default_value = 1.54
    bsdf.inputs["Coat Weight"].default_value = 0.55
    bsdf.inputs["Coat Roughness"].default_value = 0.13
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # organic mottling + micro bump: ant cuticle is never a flat colour
    tex = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 34.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.62
    links.new(tex.outputs["Object"], noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = _srgb(0.16, 0.062, 0.022)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = _srgb(0.33, 0.145, 0.048)
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # two bump scales: fine cuticle pitting (~0.02 mm) over a slow undulation
    pit = nodes.new("ShaderNodeTexVoronoi")
    pit.inputs["Scale"].default_value = 150.0
    links.new(tex.outputs["Object"], pit.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.0012
    links.new(pit.outputs["Distance"], bump.inputs["Height"])
    bump2 = nodes.new("ShaderNodeBump")
    bump2.inputs["Strength"].default_value = 0.10
    bump2.inputs["Distance"].default_value = 0.006
    links.new(noise.outputs["Fac"], bump2.inputs["Height"])
    links.new(bump.outputs["Normal"], bump2.inputs["Normal"])
    links.new(bump2.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def amber_material(name="Amber_Resilin", emission=2.2):
    """The stored energy, made visible: venom-amber, glowing from inside (EV2)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _srgb(0.95, 0.55, 0.08)
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Transmission Weight"].default_value = 0.55
    bsdf.inputs["IOR"].default_value = 1.45
    bsdf.inputs["Emission Color"].default_value = _srgb(1.0, 0.58, 0.12)
    bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def mote_material(name="Mote_Dust"):
    """Emissive dust. Deliberately NOT refractive: 18 glass spheres cost more render time
    than the entire ant, and they are two pixels wide."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _srgb(1.0, 0.80, 0.55)
    bsdf.inputs["Roughness"].default_value = 0.6
    bsdf.inputs["Emission Color"].default_value = _srgb(1.0, 0.78, 0.5)
    bsdf.inputs["Emission Strength"].default_value = 2.5
    return mat


def brass_material(name="Brass_Bench"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _srgb(0.72, 0.52, 0.17)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.22
    return mat


def leaf_material(name="Leaf_Coral"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.2
    tex = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 4.0
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = _srgb(0.55, 0.10, 0.07)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = _srgb(0.80, 0.28, 0.16)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def velvet_material(name="Black_Velvet"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _srgb(0.008, 0.009, 0.012)
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Sheen Weight"].default_value = 0.6
    bsdf.inputs["Sheen Roughness"].default_value = 0.35
    return mat


# -------------------------------------------------------------------- geometry
def _shade_smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True


def build_mandible(name, side=1.0, curl=0.55, material=None, segments=26):
    """A tapering, curving ant mandible built from real cross-sections.

    The tip is 1.55 mm from the socket and curves inward; `curl` is how far it bends
    toward the midline. Built as a swept ribbon with an elliptical cross-section, so
    the silhouette is a jaw and not a cylinder.
    """
    import bmesh
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    rings = []
    for i in range(segments + 1):
        t = i / segments
        # arc: forward along +Y, inward on X, slight rise then drop
        y = MANDIBLE_LEN * t
        # curl INWARD (toward the midline): a trap-jaw's tips nearly meet
        x = -side * (MANDIBLE_LEN * curl * (t ** 2.15) * 0.55)
        z = 0.10 * math.sin(math.pi * t) - 0.16 * (t ** 2.6)
        taper = (1.0 - 0.94 * t) ** 0.85
        # a mandible is a blade: wide in the closing plane, thin vertically
        w = MANDIBLE_BASE_R * 1.35 * taper + 0.010
        h = (MANDIBLE_BASE_R * 0.62) * taper + 0.008
        ring = []
        for k in range(8):
            a = 2 * math.pi * k / 8
            # teeth: two subtle notches on the inner edge
            notch = (1.0 - 0.26 * math.exp(-((t - 0.38) / 0.045) ** 2)
                         - 0.22 * math.exp(-((t - 0.62) / 0.04) ** 2)
                         - 0.14 * math.exp(-((t - 0.82) / 0.035) ** 2))
            px = x + math.cos(a) * w * notch
            pz = z + math.sin(a) * h * notch
            ring.append(bm.verts.new((px, y, pz)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(8):
            bm.faces.new((r0[k], r0[(k + 1) % 8], r1[(k + 1) % 8], r1[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    _shade_smooth(obj)
    if material:
        obj.data.materials.append(material)
    return obj


def build_head(head_mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0)
    head = bpy.context.object
    head.name = "Head"
    head.scale = (HEAD_W / 2, HEAD_D / 2, HEAD_H / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _shade_smooth(head)
    # occipital taper: an ant head narrows at the back, it is not a beach ball
    dec = head.modifiers.new("Occipital", "SIMPLE_DEFORM")
    dec.deform_method = "TAPER"
    dec.factor = -0.42
    dec.deform_axis = "Y"
    head.data.materials.append(head_mat)

    # clypeus: the flat plate the mandibles socket into
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, HEAD_D / 2 - 0.08, -0.18))
    plate = bpy.context.object
    plate.name = "Clypeus"
    plate.scale = (HEAD_W * 0.46, 0.28, HEAD_H * 0.30)
    bpy.ops.object.transform_apply(scale=True)
    bev = plate.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.06
    bev.segments = 3
    plate.data.materials.append(head_mat)
    _shade_smooth(plate)

    # sockets + labrum: where the mandibles actually hinge
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.20, depth=0.16,
                                           location=(side * 0.30, HEAD_D / 2 - 0.02, -0.30),
                                           rotation=(math.pi / 2, 0, 0))
        sock = bpy.context.object
        sock.name = f"Socket_{'L' if side < 0 else 'R'}"
        sock.data.materials.append(head_mat)
        _shade_smooth(sock)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, HEAD_D / 2 + 0.02, -0.46))
    lab = bpy.context.object
    lab.name = "Labrum"
    lab.scale = (0.30, 0.16, 0.10)
    bpy.ops.object.transform_apply(scale=True)
    bev2 = lab.modifiers.new("Bevel", "BEVEL")
    bev2.width = 0.035
    bev2.segments = 3
    lab.data.materials.append(head_mat)
    _shade_smooth(lab)
    return head, plate


def build_eyes(head_mat):
    eyes = []
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.36,
                                            location=(side * HEAD_W * 0.40,
                                                      HEAD_D * 0.20, HEAD_H * 0.10))
        eye = bpy.context.object
        eye.name = f"Eye_{'L' if side < 0 else 'R'}"
        eye.scale = (1.0, 1.25, 0.9)
        bpy.ops.object.transform_apply(scale=True)
        _shade_smooth(eye)
        eye.data.materials.append(head_mat)
        eyes.append(eye)
    return eyes


def build_antenna(side, mat):
    curve = bpy.data.curves.new(f"Antenna_{side}", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.022
    curve.bevel_resolution = 3
    spline = curve.splines.new("BEZIER")
    pts = [(side * 0.35, 0.35, 0.75), (side * 0.62, 1.05, 1.15),
           (side * 0.95, 1.55, 1.55), (side * 1.25, 1.85, 1.95)]
    spline.bezier_points.add(len(pts) - 1)
    for bp, p in zip(spline.bezier_points, pts):
        bp.co = Vector(p)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(f"Antenna_{side}", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_trigger_hairs(mat, count=5):
    """The trigger hairs. One of these is the entire release mechanism."""
    hairs = []
    for i in range(count):
        t = 0.30 + 0.12 * i
        x = 0.10 + 0.055 * i
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.012, radius2=0.0015,
                                        depth=0.30 + 0.03 * i,
                                        location=(x, 1.05 + 0.05 * i, 0.16 + 0.25 * t))
        hair = bpy.context.object
        hair.name = f"Trigger_Hair_{i}"
        hair.rotation_euler = (math.radians(-52 + 6 * i), math.radians(8), 0)
        hair.data.materials.append(mat)
        hairs.append(hair)
    return hairs


def build_setae(mat, count=26, seed=3):
    """Short sensory hairs. Nothing sells millimetres like a few hairs catching the key."""
    import random
    rnd = random.Random(seed)
    hairs = []
    for i in range(count):
        u, v = rnd.uniform(-0.85, 0.85), rnd.uniform(-0.75, 0.95)
        x = u * HEAD_W / 2 * 0.92
        y = v * HEAD_D / 2 * 0.80
        z = HEAD_H / 2 * math.sqrt(max(0.02, 1 - (u ** 2) * 0.6 - (v ** 2) * 0.35))
        length = rnd.uniform(0.10, 0.26)
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.006, radius2=0.001,
                                        depth=length, location=(x, y, z + length * 0.4))
        h = bpy.context.object
        h.name = f"Setae_{i}"
        h.rotation_euler = (math.radians(rnd.uniform(-35, 35)),
                            math.radians(rnd.uniform(-35, 35)), math.radians(rnd.uniform(0, 360)))
        h.data.materials.append(mat)
        hairs.append(h)
    return hairs


def build_latch(mat, gap_mm=LATCH_GAP_MM):
    """The latch: a lip on the mandible base held by a notch on the clypeus."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.62, 0.30))
    lip = bpy.context.object
    lip.name = "Latch_Lip"
    lip.scale = (0.42, gap_mm * 2.2, 0.10)
    bpy.ops.object.transform_apply(scale=True)
    lip.data.materials.append(mat)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.62 + gap_mm, 0.42))
    notch = bpy.context.object
    notch.name = "Latch_Notch"
    notch.scale = (0.30, gap_mm * 1.2, 0.06)
    bpy.ops.object.transform_apply(scale=True)
    notch.data.materials.append(mat)
    return lip, notch


def build_spring(mat, turns=7, radius=0.16, length=0.85, location=(0, 0.15, -0.15)):
    """The apodeme coil — shown only in the cut-away (EV2)."""
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=0.012,
                                     major_segments=24, minor_segments=8,
                                     location=location)
    coil = bpy.context.object
    coil.name = "Spring_Coil"
    coil.data.materials.append(mat)
    for i in range(1, turns):
        dup = coil.copy()
        dup.data = coil.data.copy()
        dup.name = f"Spring_Coil_{i}"
        dup.location = (location[0], location[1] + length * i / turns, location[2])
        bpy.context.scene.collection.objects.link(dup)
    _shade_smooth(coil)
    return coil


def build_motes(mat, count=10, seed=11, spread=9.0):
    """Airborne dust in the key light. Cheap depth cue, and it sells a 2 mm subject."""
    import random
    rnd = random.Random(seed)
    motes = []
    for i in range(count):
        r = rnd.uniform(0.006, 0.020)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=r,
                                            location=(rnd.uniform(-spread, spread),
                                                      rnd.uniform(-spread, spread),
                                                      rnd.uniform(-2.0, 6.0)))
        m = bpy.context.object
        m.name = f"Mote_{i}"
        _shade_smooth(m)
        m.data.materials.append(mat)
        motes.append(m)
    return motes


def build_leaf(mat, size=26.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 4.0, -1.15))
    leaf = bpy.context.object
    leaf.name = "Leaf"
    tex = bpy.data.textures.new("LeafDisp", "CLOUDS")
    tex.noise_scale = 3.0
    disp = leaf.modifiers.new("Displace", "DISPLACE")
    disp.texture = tex
    disp.strength = 0.55
    disp.mid_level = 0.5
    sub = leaf.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 4
    sub.render_levels = 4
    leaf.data.materials.append(mat)
    _shade_smooth(leaf)
    return leaf


# ---------------------------------------------------------------------- lights
def _aim(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def build_lighting(scene, key_energy=1200.0, rim_color=(0.35, 0.75, 0.95),
                   target=(0.0, 0.6, 0.2)):
    world = bpy.data.worlds.new("Vacuum")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.004, 0.005, 0.008, 1.0)
    bg.inputs["Strength"].default_value = 1.0

    bpy.ops.object.light_add(type="AREA", location=(5.5, 6.5, 7.0))
    key = bpy.context.object
    key.name = "Key_Softbox"
    key.data.energy = key_energy
    key.data.size = 5.0
    key.data.color = (1.0, 0.88, 0.74)

    bpy.ops.object.light_add(type="AREA", location=(-6.0, -3.0, 4.5))
    rim = bpy.context.object
    rim.name = "Rim_Cyan"
    rim.data.energy = key_energy * 0.9
    rim.data.size = 3.0
    rim.data.color = rim_color

    bpy.ops.object.light_add(type="AREA", location=(0.0, -7.0, 1.0))
    fill = bpy.context.object
    fill.name = "Fill_Amber"
    fill.data.energy = key_energy * 0.18
    fill.data.size = 4.0
    fill.data.color = (1.0, 0.62, 0.25)
    # An area light emits along -Z; without aiming it the subject sits in shadow and the
    # frame looks "moody" when it is actually unlit. Aim every light at the bench.
    # Energy is measured, not guessed: at a ~11 mm throw over a 2.4 mm subject, 14 W
    # rendered at mean luminance 6/255 and 1400 W at 30/255. 1200 W is the working value.
    # (The inverse-square estimate is useless at these distances — a 5 mm softbox is not
    # a point source, so the number has to be found by rendering and measuring.)
    for l in (key, rim, fill):
        _aim(l, target)
    return key, rim, fill


# ---------------------------------------------------------------------- camera
def build_camera(scene, location, target, lens=85.0, fstop=0.55):
    cam_data = bpy.data.cameras.new("MacroProbe")
    cam = bpy.data.objects.new("MacroProbe", cam_data)
    scene.collection.objects.link(cam)
    cam.location = location
    direction = Vector(target) - Vector(location)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = direction.length
    cam_data.dof.aperture_fstop = fstop
    scene.camera = cam
    return cam


def build_ant(materials):
    """Head + mandibles + hairs, returned as named parts so the animation can drive them."""
    head, plate = build_head(materials["head"])
    eyes = build_eyes(materials["eye"])
    mandibles = {}
    for side, tag in ((-1, "L"), (1, "R")):
        m = build_mandible(f"Mandible_{tag}", side=side, material=materials["mandible"])
        m.location = (side * 0.30, HEAD_D / 2 - 0.10, -0.30)
        mandibles[tag] = m
    hairs = build_trigger_hairs(materials["hair"])
    setae = build_setae(materials["hair"])
    ants = [build_antenna(s, materials["antenna"]) for s in (-1, 1)]
    lip, notch = build_latch(materials["latch"])
    return {"head": head, "plate": plate, "eyes": eyes, "mandibles": mandibles,
            "hairs": hairs, "setae": setae, "antennae": ants, "latch": (lip, notch)}
