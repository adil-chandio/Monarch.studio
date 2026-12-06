"""
Macro kit — the reusable look system
====================================
Every macro film in this studio used to start from a black frame and a guess. This
module is the answer: one place where the things that make a millimetre-scale scene
read as photoreal live, parameterised by palette, so a new film starts at "looks like
something" instead of "looks like a bug".

Hard-won rules encoded here (each one cost a session, see benchmarks/PRODUCTION_LEDGER.md):

* **Light with SUN lamps, not AREA lamps.** At 1 BU = 1 mm the subject sits 150-220 mm
  from the lens; an area lamp needs six-figure watts at that distance and the first
  frame renders black. Suns carry no distance term.
* **Emissive motes only.** Refractive dust costs more than the subject (25 s vs 7 s
  per frame on the trap-jaw build).
* **Chitin is never a flat colour.** A wave texture down the elytra plus a bump is the
  difference between "insect" and "polished egg".
* **The ground is geometry, not a plane.** A flat plane reads as a table at every
  exposure; displaced litter with scatter reads as a forest floor.
* **Haze is a cheap depth cue.** A volume with low density separates foreground from
  background and hides geometry you have not modelled yet — used honestly, not as fog
  to cover a bad model.
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector


# --------------------------------------------------------------------- colour
def srgb(r, g, b, a=1.0):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), a)


def principled(name, base=(0.3, 0.3, 0.3), rough=0.45, metallic=0.0, coat=0.0,
               transmission=0.0, ior=1.45, emit=None, emit_strength=0.0, sss=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = srgb(*base)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["IOR"].default_value = ior
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if sss:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (0.8, 0.45, 0.25)
        bsdf.inputs["Subsurface Scale"].default_value = 0.10
    if emit:
        bsdf.inputs["Emission Color"].default_value = srgb(*emit)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def chitin(name="Chitin", base=(0.075, 0.055, 0.045), light=(0.10, 0.072, 0.052),
           rough=0.34, striation_scale=26.0, bump=0.18, coat=0.35, axis="Y"):
    """Glossy carabid cuticle: wave striation drives both colour and micro-bump."""
    mat = principled(name, base=base, rough=rough, coat=coat, ior=1.56)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    coord = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = axis
    wave.inputs["Scale"].default_value = striation_scale
    wave.inputs["Distortion"].default_value = 1.2
    links.new(coord.outputs["Object"], wave.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = srgb(*base)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = srgb(*light)
    links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bmp = nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    bmp.inputs["Distance"].default_value = 0.02
    links.new(wave.outputs["Fac"], bmp.inputs["Height"])
    links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ------------------------------------------------------------------ lighting
def night_rig(key=2.4, rim=3.2, fill=0.10, key_color=(0.62, 0.74, 1.0),
              rim_color=(1.0, 0.58, 0.26), focus=(0, 0, 6)):
    """Three suns: a cool key, a warm rim from the litter, and almost no fill."""
    focus_v = Vector(focus)

    def sun(name, loc, energy, angle_deg, color):
        bpy.ops.object.light_add(type="SUN", location=loc)
        ob = bpy.context.object
        ob.name = name
        ob.data.energy = energy
        ob.data.angle = math.radians(angle_deg)
        ob.data.color = color
        ob.rotation_euler = (focus_v - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return ob

    key_ob = sun("MoonKey", (80, 110, 150), key, 2.5, key_color)
    rim_ob = sun("GroundRim", (-90, -70, 30), rim, 6.0, rim_color)
    fill_ob = sun("Fill", (-30, 140, 90), fill, 25.0, (0.82, 0.88, 1.0))
    return key_ob, rim_ob, fill_ob


def haze(density=0.004, color=(0.55, 0.68, 0.85), scene=None):
    """A thin volume: depth separation, not a fog machine."""
    mat = bpy.data.materials.new("Haze")
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = density
    vol.inputs["Color"].default_value = srgb(*color)
    vol.inputs["Anisotropy"].default_value = 0.35
    links.new(vol.outputs["Volume"], out.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 40))
    box = bpy.context.object
    box.name = "Haze"
    box.scale = (260, 260, 130)    # wide enough that its edge never enters frame
    box.data.materials.append(mat)
    box.visible_shadow = False
    return box


# ------------------------------------------------------------------- geometry
def ground(mat, size=260.0, relief=1.6, noise_scale=12.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "Ground"
    g.data.materials.append(mat)
    tex = bpy.data.textures.new("GroundNoise", type="CLOUDS")
    tex.noise_scale = noise_scale
    mod = g.modifiers.new("Displace", type="DISPLACE")
    mod.texture = tex
    mod.strength = relief
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    return g


def scatter(mat, count=26, radius=80.0, avoid=(20, 34), pebble_frac=0.66,
            leaf_mat=None, seed=7):
    """Wet litter: pebbles and leaf shards. A flat plane reads as a table."""
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        x, y = rnd.uniform(-radius, radius), rnd.uniform(-radius, radius)
        if abs(x) < avoid[0] and abs(y) < avoid[1]:
            continue
        if rnd.random() < pebble_frac or leaf_mat is None:
            r = rnd.uniform(0.6, 2.6)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1.0,
                                                 location=(x, y, r * 0.35))
            ob = bpy.context.object
            ob.scale = (r, r * rnd.uniform(0.7, 1.3), r * 0.45)
            ob.data.materials.append(mat)
        else:
            bpy.ops.mesh.primitive_plane_add(size=rnd.uniform(4, 9),
                                             location=(x, y, rnd.uniform(0.12, 0.5)))
            ob = bpy.context.object
            ob.rotation_euler = (math.radians(rnd.uniform(-6, 6)),
                                 math.radians(rnd.uniform(-6, 6)),
                                 math.radians(rnd.uniform(0, 360)))
            ob.data.materials.append(leaf_mat)
        ob.name = f"Scatter{i}"
        out.append(ob)
    return out


def setae(parent, mat, count=60, length=0.55, seed=11):
    """Hairs on a surface: instanced cones, cheap and readable in silhouette."""
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        theta = rnd.uniform(0, 2 * math.pi)
        phi = rnd.uniform(0.15, 1.25)
        r = 1.0
        x = r * math.sin(phi) * math.cos(theta)
        y = r * math.sin(phi) * math.sin(theta)
        z = r * math.cos(phi)
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.012, radius2=0.0,
                                        depth=length * rnd.uniform(0.6, 1.2),
                                        location=(x, y, z))
        hair = bpy.context.object
        hair.name = f"Seta{i}"
        hair.data.materials.append(mat)
        out.append(hair)
    return out


def emissive_motes(mat, count=10, seed=3, spread=40.0, z=(3, 30)):
    """Emissive motes only — refractive dust costs more than the subject."""
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0,
                                             location=(rnd.uniform(-spread, spread),
                                                       rnd.uniform(-spread, spread),
                                                       rnd.uniform(*z)))
        ob = bpy.context.object
        ob.scale = (0.10, 0.10, 0.10)
        ob.data.materials.append(mat)
        ob.name = f"Mote{i}"
        out.append(ob)
    return out


def camera(loc, look, lens, fstop=None, sensor=36.0):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object
    cam.name = "Camera"
    cam.data.lens = lens
    cam.data.sensor_width = sensor
    cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = (Vector(look) - Vector(loc)).length
        cam.data.dof.aperture_fstop = fstop
    bpy.context.scene.camera = cam
    return cam


def night_world(strength=0.02, color=(0.02, 0.03, 0.05)):
    world = bpy.data.worlds.new("Night")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = srgb(*color)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = world
    return world

def xray(name="XRay", base=(0.02, 0.02, 0.025), rim=(0.55, 0.80, 1.0),
         rim_power=2.2, rim_strength=7.0, rough=0.55):
    """Silhouette with a lit edge — the instrument's own imaging language.

    Photoreal glass on a black bench kept reading as coloured plastic balls: the
    only cue was a specular highlight. This gives every part a dark body and a
    bright Fresnel edge, which is what an X-ray plate of the same parts looks
    like, and it costs no refraction at all.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = srgb(*base)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Emission Color"].default_value = srgb(*rim)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35

    fres = nodes.new("ShaderNodeFresnel")
    fres.inputs["IOR"].default_value = 1.45
    power = nodes.new("ShaderNodeMath")
    power.operation = "POWER"
    power.inputs[1].default_value = rim_power
    mul = nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = rim_strength
    links.new(fres.outputs["Fac"], power.inputs[0])
    links.new(power.outputs["Value"], mul.inputs[0])
    links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat

def fluid_vessel(name="Vessel", fluid=(0.2, 0.9, 0.65), level=0.55,
                 rim=(0.62, 0.86, 1.0), rim_strength=6.0, glow=1.25):
    """A tank whose fill line is visible and animatable.

    Returns (material, level_socket). Keyframe level_socket.default_value to show
    the vessel emptying into the chamber — that number is the beat, not decoration.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = srgb(0.012, 0.014, 0.018)
    bsdf.inputs["Roughness"].default_value = 0.45
    bsdf.inputs["Emission Color"].default_value = srgb(*fluid)

    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Generated"], sep.inputs["Vector"])

    less = nodes.new("ShaderNodeMath")
    less.operation = "LESS_THAN"
    less.inputs[1].default_value = level
    links.new(sep.outputs["Z"], less.inputs[0])

    fill = nodes.new("ShaderNodeMath")
    fill.operation = "MULTIPLY"
    fill.inputs[1].default_value = glow
    links.new(less.outputs["Value"], fill.inputs[0])

    fres = nodes.new("ShaderNodeFresnel")
    fres.inputs["IOR"].default_value = 1.45
    rim_pow = nodes.new("ShaderNodeMath")
    rim_pow.operation = "POWER"
    rim_pow.inputs[1].default_value = 2.2
    rim_mul = nodes.new("ShaderNodeMath")
    rim_mul.operation = "MULTIPLY"
    rim_mul.inputs[1].default_value = rim_strength
    links.new(fres.outputs["Fac"], rim_pow.inputs[0])
    links.new(rim_pow.outputs["Value"], rim_mul.inputs[0])

    total = nodes.new("ShaderNodeMath")
    total.operation = "ADD"
    links.new(fill.outputs["Value"], total.inputs[0])
    links.new(rim_mul.outputs["Value"], total.inputs[1])
    links.new(total.outputs["Value"], bsdf.inputs["Emission Strength"])

    # the rim keeps its own colour by tinting the emission through a ramp
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = srgb(*fluid)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = srgb(*rim)
    mix_fac = nodes.new("ShaderNodeMath")
    mix_fac.operation = "DIVIDE"
    mix_fac.inputs[1].default_value = max(rim_strength + glow, 1.0)
    links.new(total.outputs["Value"], mix_fac.inputs[0])
    links.new(mix_fac.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    return mat, less.inputs[1]
