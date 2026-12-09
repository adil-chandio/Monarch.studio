"""
Bombardier beetle — scene construction
=====================================
Units are millimetres: 1 Blender unit = 1 mm (`scale_length = 0.001`). A
*Pheropsophus jessoensis* worker is ~14 mm from head to abdomen tip, its two
gland reservoirs are ~1.2 mm across, and the exit channel is a fraction of that.

Everything is geometry and light. Motion lives in `blender_bombardier_engine.py`
(camera dolly on every shot, toad breathing, tongue snap, the pop glow) because a
locked camera on a still subject is a static hold and the frame gate measures
frames, not intentions.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

MM = 1.0
BODY_L, BODY_W, BODY_H = 8.4, 6.4, 5.2      # abdomen
HEAD_L, HEAD_W = 2.4, 2.6


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"
    return scene


def _srgb(r, g, b, a=1.0):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def _simple(name, base, rough=0.4, metallic=0.0, coat=0.0, emit=None,
            emit_strength=0.0, transmission=0.0, ior=1.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = _srgb(*base)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["IOR"].default_value = ior
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if emit:
        bsdf.inputs["Emission Color"].default_value = _srgb(*emit)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ------------------------------------------------------------------- materials
def chitin_material(name="Chitin", base=(0.075, 0.055, 0.045), rough=0.34, stripe=0.55):
    """Glossy black carabid cuticle with fine elytral striation."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = _srgb(*base)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.18
    bsdf.inputs["IOR"].default_value = 1.56
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    coord = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 1.2
    links.new(coord.outputs["Object"], wave.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = _srgb(0.045, 0.032, 0.026)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = _srgb(0.10, 0.072, 0.052)
    links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = stripe * 0.18
    bump.inputs["Distance"].default_value = 0.02
    links.new(wave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def toad_material(name="ToadSkin"):
    """Wet amphibian skin: dark olive, soft specular, faint warts by noise bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = _srgb(0.13, 0.135, 0.085)
    bsdf.inputs["Roughness"].default_value = 0.46
    bsdf.inputs["Subsurface Weight"].default_value = 0.22
    bsdf.inputs["Subsurface Radius"].default_value = (0.8, 0.55, 0.3)
    bsdf.inputs["Subsurface Scale"].default_value = 0.6
    bsdf.inputs["Coat Weight"].default_value = 0.4
    bsdf.inputs["Coat Roughness"].default_value = 0.22
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 6.0
    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.30
    bump.inputs["Distance"].default_value = 0.08
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def leaf_material(name="WetLeaf"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = _srgb(0.045, 0.058, 0.026)
    bsdf.inputs["Roughness"].default_value = 0.58
    bsdf.inputs["Coat Weight"].default_value = 0.08
    bsdf.inputs["Coat Roughness"].default_value = 0.35
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.5
    noise.inputs["Detail"].default_value = 8.0
    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.15
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def materials():
    return {
        "chitin": chitin_material(),
        "chitin_warm": chitin_material("ChitinRust", base=(0.20, 0.085, 0.035), rough=0.30),
        "toad": toad_material(),
        "leaf": leaf_material(),
        "tank": _simple("TankGlass", (0.72, 0.78, 0.80), rough=0.06, transmission=0.95,
                        ior=1.46, coat=0.4),
        "peroxide": _simple("Peroxide", (0.65, 0.80, 0.72), rough=0.10, transmission=0.70,
                            emit=(0.20, 0.42, 0.35), emit_strength=0.25),
        "enzyme": _simple("EnzymeFluid", (0.55, 0.30, 0.05), rough=0.15, transmission=0.55,
                          emit=(0.85, 0.34, 0.05), emit_strength=0.9),
        "quinone": _simple("Quinone", (0.95, 0.55, 0.10), rough=0.2, metallic=0.0,
                           emit=(1.0, 0.42, 0.05), emit_strength=6.0),
        "steel": _simple("ValveSteel", (0.42, 0.42, 0.45), rough=0.28, metallic=1.0),
        "ground": _simple("Litter", (0.032, 0.024, 0.014), rough=0.92),
        "mote": _simple("Mote", (0.9, 0.9, 0.85), rough=0.9,
                        emit=(0.85, 0.80, 0.62), emit_strength=2.6),
        "glow": _simple("PopGlow", (1.0, 0.55, 0.12), rough=0.9,
                        emit=(1.0, 0.45, 0.08), emit_strength=28.0),
    }


# --------------------------------------------------------------------- geometry
def _sphere(name, loc, scale, mat, segments=48, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                         radius=1.0, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def _cyl(name, loc, radius, depth, mat, rot=(0, 0, 0), verts=24, taper=None):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=radius,
                                    radius2=(radius if taper is None else taper),
                                    depth=depth, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def _between(name, p0, p1, r0, r1, mat, verts=16):
    """A tapered segment from p0 to p1 — legs are defined by where they touch."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    length = d.length
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r0, radius2=r1,
                                    depth=length, location=(p0 + p1) / 2)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def build_beetle(mats, show_weapon=False):
    """A stylised carabid: abdomen, pronotum, head, elytra, legs, antennae, turret."""
    parts = {"legs": [], "antennae": []}
    body = _sphere("Abdomen", (0, -2.2, 2.6), (BODY_W / 2, BODY_L / 2, BODY_H / 2),
                   mats["chitin"])
    parts["abdomen"] = body
    pron = _sphere("Pronotum", (0, 3.1, 2.8), (2.15, 1.9, 1.55), mats["chitin_warm"])
    parts["pronotum"] = pron
    head = _sphere("Head", (0, 5.6, 2.5), (1.55, 1.75, 1.45), mats["chitin"])
    parts["head"] = head

    # eyes
    for s in (-1, 1):
        _sphere(f"Eye{s}", (0.95 * s, 6.7, 2.9), (0.32, 0.36, 0.34), mats["steel"])
    # mandibles
    for s in (-1, 1):
        _cyl(f"Mandible{s}", (0.42 * s, 7.5, 2.45), 0.16, 1.5, mats["chitin"],
             rot=(math.radians(78), 0, math.radians(-14 * s)), taper=0.04)

    # elytra: two separate shells with a seam between them, so the beetle reads as a
    # beetle and not as one polished egg. The gap is the silhouette line.
    for s in (-1, 1):
        sh = _sphere(f"Elytron{s}", (1.45 * s, -2.6, 3.35), (1.85, 3.95, 1.95), mats["chitin"])
        sh.rotation_euler = (0, math.radians(7 * s), math.radians(1.5 * s))
        parts.setdefault("elytra", []).append(sh)
    seam = _cyl("ElytraSeam", (0, -2.4, 2.9), 0.10, 7.2,
                _simple("SeamDark", (0.008, 0.006, 0.005), rough=0.6),
                rot=(math.radians(90), 0, 0), taper=0.10)
    parts["seam"] = seam

    # legs: femur + tibia, six of them, angled out and down
    for s in (-1, 1):
        for i, (y, reach) in enumerate(((2.9, 6.4), (0.5, 7.2), (-2.1, 7.0))):
            hip = (2.35 * s, y, 2.35)
            knee = (reach * s, y - 0.35, 2.15)
            foot = (reach * s + 1.15 * s, y - 0.75, 0.06)
            parts["legs"].append(_between(f"Femur{s}{i}", hip, knee, 0.24, 0.16, mats["chitin"]))
            parts["legs"].append(_between(f"Tibia{s}{i}", knee, foot, 0.15, 0.055, mats["chitin"]))
            parts["legs"].append(_sphere(f"Foot{s}{i}", (foot[0], foot[1] + 0.12, 0.10),
                                         (0.16, 0.26, 0.08), mats["chitin"], 14, 8))

    # antennae: scape up and out, then the flagellum forward
    for s in (-1, 1):
        base = (0.85 * s, 6.5, 3.0)
        elbow = (2.5 * s, 8.4, 5.6)
        tip = (4.6 * s, 11.6, 5.0)
        parts["antennae"].append(_between(f"Scape{s}", base, elbow, 0.09, 0.06, mats["chitin"], 10))
        parts["antennae"].append(_between(f"Flagellum{s}", elbow, tip, 0.06, 0.02,
                                          mats["chitin"], 10))

    # the turret: a tapered exit at the abdomen tip, aimed by the last segment
    turret = _cyl("Turret", (0, -6.9, 2.3), 0.85, 1.9, mats["chitin_warm"],
                  rot=(math.radians(90), 0, 0), taper=0.42)
    parts["turret"] = turret
    nozzle = _cyl("Nozzle", (0, -7.9, 2.25), 0.30, 0.5, mats["quinone"],
                  rot=(math.radians(90), 0, 0), taper=0.22)
    parts["nozzle"] = nozzle
    nozzle.hide_render = not show_weapon

    return parts


def build_weapon_cross_section(mats, origin=(0, -2.0, 2.6)):
    """Two reservoirs, a valve, and the reaction chamber — the labelled diagram."""
    ox, oy, oz = origin
    out = {}
    out["tank_a"] = _sphere("TankA", (ox - 1.15, oy + 1.0, oz), (1.0, 1.5, 1.0), mats["tank"])
    out["fluid_a"] = _sphere("FluidA", (ox - 1.15, oy + 1.0, oz), (0.85, 1.32, 0.85),
                             mats["peroxide"])
    out["tank_b"] = _sphere("TankB", (ox + 1.15, oy + 1.0, oz), (1.0, 1.5, 1.0), mats["tank"])
    out["fluid_b"] = _sphere("FluidB", (ox + 1.15, oy + 1.0, oz), (0.85, 1.32, 0.85),
                             mats["peroxide"])
    out["valve"] = _cyl("Valve", (ox, oy - 0.9, oz), 0.34, 0.7, mats["steel"],
                        rot=(math.radians(90), 0, 0))
    out["chamber"] = _cyl("Chamber", (ox, oy - 2.4, oz), 0.95, 2.2, mats["tank"],
                          rot=(math.radians(90), 0, 0), taper=0.55)
    out["reaction"] = _cyl("Reaction", (ox, oy - 2.4, oz), 0.62, 1.7, mats["enzyme"],
                           rot=(math.radians(90), 0, 0), taper=0.34)
    out["jet"] = _cyl("Jet", (ox, oy - 4.6, oz), 0.18, 2.2, mats["quinone"],
                      rot=(math.radians(90), 0, 0), taper=0.55)
    for k, ob in out.items():
        ob.hide_render = not k.startswith(("tank", "fluid", "valve", "chamber", "reaction"))
    return out


def build_toad(mats, loc=(0, 0, 0), scale=1.0):
    """A stylised toad: body, head, mouth crease, eyes, and a tongue that can extend."""
    objs = {}
    body = _sphere("ToadBody", (loc[0], loc[1], loc[2] + 9 * scale),
                   (16 * scale, 21 * scale, 12 * scale), mats["toad"], segments=64, rings=32)
    objs["body"] = body
    head = _sphere("ToadHead", (loc[0], loc[1] + 17 * scale, loc[2] + 10.5 * scale),
                   (13 * scale, 12 * scale, 10 * scale), mats["toad"], segments=64, rings=32)
    objs["head"] = head
    # mouth line: a shallow dark wedge across the front of the head
    mouth = _sphere("ToadMouth", (loc[0], loc[1] + 24.0 * scale, loc[2] + 8.4 * scale),
                    (11.5 * scale, 2.2 * scale, 0.55 * scale),
                    _simple("MouthDark", (0.008, 0.006, 0.005), rough=0.75))
    objs["mouth"] = mouth
    for sx in (-1, 1):
        _sphere(f"Nostril{sx}", (2.4 * sx * scale, loc[1] + 27.5 * scale,
                                 loc[2] + 12.5 * scale),
                (0.55 * scale, 0.55 * scale, 0.4 * scale),
                _simple("NostrilDark", (0.01, 0.008, 0.006), rough=0.8))
    # eyelids: thin dark ridges over the eyes so the head reads as a face
    for sx in (-1, 1):
        _sphere(f"Lid{sx}", (6.5 * sx * scale, loc[1] + 20.6 * scale, loc[2] + 18.1 * scale),
                (3.95 * scale, 3.95 * scale, 0.35 * scale),
                _simple("LidDark", (0.018, 0.018, 0.010), rough=0.65))
    for s in (-1, 1):
        objs[f"eye{s}"] = _sphere(f"ToadEye{s}",
                                  (6.5 * s * scale, loc[1] + 20 * scale, loc[2] + 16.5 * scale),
                                  (3.4 * scale, 3.4 * scale, 3.0 * scale),
                                  _simple("EyeWet", (0.03, 0.026, 0.02), rough=0.12,
                                          coat=0.7))
    tongue = _cyl("Tongue", (loc[0], loc[1] + 25 * scale, loc[2] + 8.0 * scale),
                  1.1 * scale, 1.0, _simple("TongueMat", (0.55, 0.22, 0.26), rough=0.35),
                  rot=(math.radians(90), 0, 0), taper=0.9)
    tongue.scale.y = 1.0
    objs["tongue"] = tongue
    return objs


def build_ground(mats, size=260.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "Ground"
    g.data.materials.append(mats["ground"])
    # damp litter is not a flat plane: displace it before anything is lit
    tex = bpy.data.textures.new("LitterNoise", type="CLOUDS")
    tex.noise_scale = 12.0
    mod = g.modifiers.new("Displace", type="DISPLACE")
    mod.texture = tex
    mod.strength = 1.6
    mod.mid_level = 0.5
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    return g


def build_litter(mats, count=26, seed=7):
    import random
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        x = rnd.uniform(-80, 80)
        y = rnd.uniform(-80, 80)
        if abs(x) < 20 and abs(y) < 34:
            continue
        if i % 3 == 0:                      # a leaf shard, lying flat
            bpy.ops.mesh.primitive_plane_add(size=rnd.uniform(4, 9),
                                             location=(x, y, rnd.uniform(0.12, 0.5)))
            leaf = bpy.context.object
            leaf.rotation_euler = (math.radians(rnd.uniform(-6, 6)),
                                   math.radians(rnd.uniform(-6, 6)),
                                   math.radians(rnd.uniform(0, 360)))
            leaf.data.materials.append(mats["leaf"])
        else:                                # a wet pebble / clod of litter
            r = rnd.uniform(0.6, 2.6)
            leaf = _sphere(f"Litter{i}", (x, y, r * 0.35), (r, r * rnd.uniform(0.7, 1.3),
                                                            r * 0.45),
                           mats["ground"], segments=16, rings=8)
        leaf.name = f"Litter{i}"
        out.append(leaf)
    return out


def build_motes(mats, count=10, seed=3):
    """Emissive, non-refractive motes only — glass motes cost more than the subject."""
    import random
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        p = (rnd.uniform(-40, 40), rnd.uniform(-40, 40), rnd.uniform(3, 30))
        out.append(_sphere(f"Mote{i}", p, (0.10, 0.10, 0.10), mats["mote"], segments=12,
                           rings=8))
    return out


def build_lighting(scene, key_strength=4.5, rim_strength=2.2, fill_strength=0.8):
    """Night forest: a cool moon key, a warm rim off the litter, a soft fill.

    Sun lamps, not area lamps, and that is a scale decision: at 1 BU = 1 mm this
    subject sits 150-220 mm from the lens, so an area light's inverse-square
    falloff needs six-figure watts to register — the first lookdev frame of this
    film came back black for exactly that reason. Suns carry no distance term.
    """
    bpy.ops.object.light_add(type="SUN", location=(80, 110, 150))
    key = bpy.context.object
    key.name = "MoonKey"
    key.data.energy = key_strength
    key.data.angle = math.radians(2.5)
    key.data.color = (0.62, 0.74, 1.0)
    key.rotation_euler = (Vector((0, 0, 6)) - key.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="SUN", location=(-90, -70, 30))
    rim = bpy.context.object
    rim.name = "GroundRim"
    rim.data.energy = rim_strength
    rim.data.angle = math.radians(6.0)
    rim.data.color = (1.0, 0.58, 0.26)
    rim.rotation_euler = (Vector((0, 0, 8)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(0, 60, 40))
    fill = bpy.context.object
    fill.name = "Fill"
    fill.data.energy = 9000.0 * fill_strength
    fill.data.size = 40
    fill.data.color = (0.82, 0.88, 1.0)
    fill.rotation_euler = (Vector((0, 4, 8)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    return key, rim, fill


def build_camera(scene, loc, look, lens, fstop):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object
    cam.name = "Camera"
    cam.data.lens = lens
    cam.data.sensor_width = 36.0
    cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = (Vector(look) - Vector(loc)).length
        cam.data.dof.aperture_fstop = fstop
    scene.camera = cam
    return cam


def build_world(scene, strength=0.02, color=(0.02, 0.03, 0.05)):
    world = bpy.data.worlds.new("NightForest")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = _srgb(*color)
    bg.inputs["Strength"].default_value = strength
    scene.world = world
    return world
