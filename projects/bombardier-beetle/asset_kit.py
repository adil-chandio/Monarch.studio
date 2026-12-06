"""The asset layer the long film never had.

`asset_kit` is the difference between "a render" and "a photograph": sculpted
meshes, an HDRI world, textures on surfaces, and a compositor pass. It is a port
of what the v17 planthopper pilot used, pointed at the bombardier beetle.

Everything here is a plain function that builds and returns Blender objects, so
the shot engines can stay shot engines.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

REPO = Path(__file__).resolve().parents[2]
MESHES = Path(__file__).resolve().parent / "assets_meshes"
HDR = REPO / "assets" / "hdr"
TEX = REPO / "assets" / "tex"


# --------------------------------------------------------------------- import
def import_ply(path, name, smooth=True):
    bpy.ops.wm.ply_import(filepath=str(path))
    ob = bpy.context.selected_objects[0]
    ob.name = name
    if smooth:
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


# ------------------------------------------------------------------ materials
def chitin(name="Chitin", dark=(0.030, 0.018, 0.008), light=(0.42, 0.27, 0.070),
           sss=0.30, coat=0.88, thin_film=385.0, margin=None, striae=0.0):
    """Layered cuticle: subsurface, thin-film interference, pointiness darkening.

    This is the v17 planthopper shader. A flat principled material cannot make a
    beetle look like a beetle because a beetle's colour is not a colour — it is
    interference plus wear on the ridges.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links

    bsdf = nodes["Principled BSDF"]
    bsdf.subsurface_method = "BURLEY"
    bsdf.inputs["IOR"].default_value = 1.55
    bsdf.inputs["Subsurface Weight"].default_value = 0.0
    bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.42, 0.08)
    bsdf.inputs["Subsurface Scale"].default_value = 0.014
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.11
    bsdf.inputs["Coat IOR"].default_value = 1.54
    if "Thin Film Thickness" in bsdf.inputs:
        bsdf.inputs["Thin Film Thickness"].default_value = thin_film
        bsdf.inputs["Thin Film IOR"].default_value = 1.46

    coord = nodes.new("ShaderNodeTexCoord")
    geom = nodes.new("ShaderNodeNewGeometry")

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.65
    noise.inputs["Distortion"].default_value = 0.45
    links.new(coord.outputs["Object"], noise.inputs["Vector"])

    m = nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    m.inputs[1].default_value = 0.36
    links.new(noise.outputs["Fac"], m.inputs[0])

    add = nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    links.new(geom.outputs["Pointiness"], add.inputs[0])
    links.new(m.outputs["Value"], add.inputs[1])

    ramp = nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.45, (*dark, 1.0)
    e[1].position, e[1].color = 0.88, (*light, 1.0)
    mid = ramp.color_ramp.elements.new(0.65)
    mid.color = (*[c * 0.62 for c in light], 1.0)
    links.new(add.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # micro speckle in the roughness: real cuticle is not optically uniform
    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 22.0
    links.new(coord.outputs["Object"], vor.inputs["Vector"])
    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.10
    rp.color_ramp.elements[0].color = (0.30, 0.30, 0.30, 1.0)
    rp.color_ramp.elements[1].position = 0.34
    rp.color_ramp.elements[1].color = (0.62, 0.62, 0.62, 1.0)
    links.new(vor.outputs["Distance"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.34
    bump.inputs["Distance"].default_value = 0.004
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if striae > 0.0:
        # Elytra are not smooth: they carry longitudinal striae, and those lines
        # are what catch a raking light and tell the eye "carapace", not "resin".
        sepy = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coord.outputs["Object"], sepy.inputs["Vector"])
        sy = nodes.new("ShaderNodeMath")
        sy.operation = "MULTIPLY"
        sy.inputs[1].default_value = 46.0
        links.new(sepy.outputs["Y"], sy.inputs[0])
        sw = nodes.new("ShaderNodeMath")
        sw.operation = "SINE"
        links.new(sy.outputs[0], sw.inputs[0])
        sabs = nodes.new("ShaderNodeMath")
        sabs.operation = "ABSOLUTE"
        links.new(sw.outputs[0], sabs.inputs[0])
        spos = nodes.new("ShaderNodeMath")
        spos.operation = "POWER"
        spos.inputs[1].default_value = 26.0
        links.new(sabs.outputs[0], spos.inputs[0])
        sscale = nodes.new("ShaderNodeMath")
        sscale.operation = "MULTIPLY"
        sscale.inputs[1].default_value = striae
        links.new(spos.outputs[0], sscale.inputs[0])
        sb = nodes.new("ShaderNodeBump")
        sb.inputs["Strength"].default_value = 0.22
        sb.inputs["Distance"].default_value = 0.012
        links.new(sscale.outputs[0], sb.inputs["Height"])
        links.new(bump.outputs["Normal"], sb.inputs["Normal"])
        links.new(sb.outputs["Normal"], bsdf.inputs["Normal"])

    if margin is not None:
        # The marginal line is not decoration: on a bombardier it is the one warm
        # colour on a near-black animal, and it is what the eye locks onto. It is
        # painted from a per-vertex mask (see margin_attribute) so it follows the
        # real silhouette instead of a guessed gradient.
        vc = nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "margin"
        rim = nodes.new("ShaderNodeValToRGB")
        rim.color_ramp.elements[0].position = 0.30
        rim.color_ramp.elements[0].color = (0, 0, 0, 1)
        rim.color_ramp.elements[1].position = 0.58
        rim.color_ramp.elements[1].color = (1, 1, 1, 1)
        links.new(vc.outputs["Color"], rim.inputs["Fac"])

        mixc = nodes.new("ShaderNodeMix")
        mixc.data_type = "RGBA"
        mixc.inputs["Factor"].default_value = 1.0
        links.new(rim.outputs["Color"], mixc.inputs["Factor"])
        links.new(ramp.outputs["Color"], mixc.inputs[6])
        mixc.inputs[7].default_value = (*margin, 1.0)
        links.new(mixc.outputs[2], bsdf.inputs["Base Color"])

        # the line is smoother and glossier than the ridged elytra around it
        rmix = nodes.new("ShaderNodeMix")
        rmix.data_type = "FLOAT"
        links.new(rim.outputs["Color"], rmix.inputs["Factor"])
        links.new(rp.outputs["Color"], rmix.inputs[2])
        rmix.inputs[3].default_value = 0.14
        links.new(rmix.outputs[0], bsdf.inputs["Roughness"])

        cmix = nodes.new("ShaderNodeMix")
        cmix.data_type = "FLOAT"
        links.new(rim.outputs["Color"], cmix.inputs["Factor"])
        cmix.inputs[2].default_value = coat
        cmix.inputs[3].default_value = 1.0
        links.new(cmix.outputs[0], bsdf.inputs["Coat Weight"])
    return mat


def margin_attribute(ob, name="margin", rx=(2.78, 3.02), y_range=(-7.4, 0.30)):
    """Per-vertex mask for the orange marginal line, from the mesh itself.

    A rim is where the surface turns away from the camera, so the test is
    geometric: lateral-facing normal (|n.z| small), far enough out in X, inside
    the elytra's Y span, on the upper half. Slight noise keeps it from reading as
    a decal.
    """
    me = ob.data
    if me.color_attributes.get(name):
        me.color_attributes.remove(me.color_attributes[name])
    layer = me.color_attributes.new(name=name, type="FLOAT_COLOR", domain="POINT")
    for i, v in enumerate(me.vertices):
        n = v.normal
        laterality = 1.0 - abs(n.z)                    # 1 = facing sideways
        ax = abs(v.co.x)
        t = (ax - rx[0]) / max(rx[1] - rx[0], 1e-6)
        t = min(max(t, 0.0), 1.0)
        inside_y = 1.0 if y_range[0] <= v.co.y <= y_range[1] else 0.0
        upper = 1.0 if v.co.z > -0.35 else 0.0
        wobble = 0.92 + 0.08 * math.sin(v.co.y * 3.1 + v.co.z * 4.7)
        m = max(0.0, min(1.0, (laterality - 0.72) / 0.16)) * (t ** 1.6) * inside_y * upper * wobble
        layer.data[i].color = (m, m, m, 1.0)
    return layer


def compound_eye(name="Eye"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.035, 0.020, 0.012, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.06
    bsdf.inputs["Coat IOR"].default_value = 1.62
    return mat


def wet_leaf(name="WetLeaf", tint=(0.052, 0.088, 0.034), veins=True, variation=0.40):
    """A leaf surface with a vein network, not a green card.

    Three things sell a leaf at macro distance: the midrib as a raised spine, the
    secondary vein lattice at a shallow angle to it, and per-leaf colour
    variation so a pile is not one hue. Then the water normal on top.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*tint, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Subsurface Weight"].default_value = 0.10
    bsdf.inputs["Subsurface Radius"].default_value = (0.20, 0.45, 0.12)
    bsdf.inputs["Specular IOR Level"].default_value = 0.55

    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], sep.inputs["Vector"])

    base = nodes.new("ShaderNodeRGB")
    base.outputs[0].default_value = (*tint, 1.0)

    # per-leaf colour: nothing in a litter shares a hue
    info = nodes.new("ShaderNodeObjectInfo")
    var = nodes.new("ShaderNodeMapRange")
    var.inputs["To Min"].default_value = 1.0 - variation
    var.inputs["To Max"].default_value = 1.0 + variation * 0.6
    links.new(info.outputs["Random"], var.inputs["Value"])
    tint_mul = nodes.new("ShaderNodeMix")
    tint_mul.data_type = "RGBA"
    tint_mul.blend_type = "MULTIPLY"
    tint_mul.inputs["Factor"].default_value = 1.0
    links.new(base.outputs[0], tint_mul.inputs[6])
    comb = nodes.new("ShaderNodeCombineColor")
    for i in range(3):
        links.new(var.outputs["Result"], comb.inputs[i])
    links.new(comb.outputs[0], tint_mul.inputs[7])

    if veins:
        # -- midrib: a ridge along the blade's long axis -----------------------
        ax = nodes.new("ShaderNodeMath")
        ax.operation = "ABSOLUTE"
        links.new(sep.outputs["X"], ax.inputs[0])
        mid = nodes.new("ShaderNodeMapRange")
        mid.inputs["From Min"].default_value = 0.035
        mid.inputs["From Max"].default_value = 0.14
        mid.inputs["To Min"].default_value = 1.0
        mid.inputs["To Max"].default_value = 0.0
        mid.clamp = True
        links.new(ax.outputs[0], mid.inputs["Value"])

        # -- secondary veins: a lattice, angled off the midrib ----------------
        ang = nodes.new("ShaderNodeMath")
        ang.operation = "MULTIPLY"
        ang.inputs[1].default_value = 1.35
        links.new(sep.outputs["Y"], ang.inputs[0])
        wav = nodes.new("ShaderNodeMath")
        wav.operation = "SINE"
        links.new(ang.outputs[0], wav.inputs[0])
        bend = nodes.new("ShaderNodeMath")
        bend.operation = "MULTIPLY_ADD"
        bend.inputs[1].default_value = 0.55
        bend.inputs[2].default_value = 0.0
        links.new(wav.outputs[0], bend.inputs[0])

        lat = nodes.new("ShaderNodeMath")
        lat.operation = "MULTIPLY"
        lat.inputs[1].default_value = 2.1
        links.new(sep.outputs["X"], lat.inputs[0])

        lat2 = nodes.new("ShaderNodeMath")
        lat2.operation = "MULTIPLY"
        lat2.inputs[1].default_value = 9.0
        links.new(bend.outputs[0], lat2.inputs[0])

        add = nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        links.new(lat.outputs[0], add.inputs[0])
        links.new(lat2.outputs[0], add.inputs[1])

        sw = nodes.new("ShaderNodeMath")
        sw.operation = "SINE"
        links.new(add.outputs[0], sw.inputs[0])

        sharp = nodes.new("ShaderNodeMath")
        sharp.operation = "POWER"
        sharp.inputs[1].default_value = 18.0
        absn = nodes.new("ShaderNodeMath")
        absn.operation = "ABSOLUTE"
        links.new(sw.outputs[0], absn.inputs[0])
        links.new(absn.outputs[0], sharp.inputs[0])

        # fade the lattice out near the very edge so it does not look tiled
        edgefade = nodes.new("ShaderNodeMapRange")
        edgefade.inputs["From Min"].default_value = 0.90
        edgefade.inputs["From Max"].default_value = 1.30
        edgefade.inputs["To Min"].default_value = 1.0
        edgefade.inputs["To Max"].default_value = 0.15
        edgefade.clamp = True
        links.new(ax.outputs[0], edgefade.inputs["Value"])
        veil = nodes.new("ShaderNodeMath")
        veil.operation = "MULTIPLY"
        links.new(sharp.outputs[0], veil.inputs[0])
        links.new(edgefade.outputs["Result"], veil.inputs[1])

        net = nodes.new("ShaderNodeMath")
        net.operation = "MAXIMUM"
        links.new(mid.outputs["Result"], net.inputs[0])
        links.new(veil.outputs[0], net.inputs[1])

        # veins are paler and slightly translucent against the dark blade
        vmix = nodes.new("ShaderNodeMix")
        vmix.data_type = "RGBA"
        vmix.inputs[7].default_value = (tint[0] * 2.5, tint[1] * 2.2, tint[2] * 2.0, 1.0)
        netscale = nodes.new("ShaderNodeMath")
        netscale.operation = "MULTIPLY"
        netscale.inputs[1].default_value = 0.55
        links.new(net.outputs[0], netscale.inputs[0])
        links.new(netscale.outputs[0], vmix.inputs["Factor"])
        links.new(tint_mul.outputs[2], vmix.inputs[6])
        links.new(vmix.outputs[2], bsdf.inputs["Base Color"])

        # the lattice is recessed: negative height into the bump
        inv = nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        links.new(net.outputs[0], inv.inputs[1])

    # water film
    tex = nodes.new("ShaderNodeTexImage")
    img = TEX / "waternormals.jpg"
    if img.exists():
        tex.image = bpy.data.images.load(str(img), check_existing=True)
    links.new(coord.outputs["Object"], tex.inputs["Vector"])

    if veins:
        height = nodes.new("ShaderNodeMix")
        height.data_type = "FLOAT"
        height.inputs["Factor"].default_value = 0.45
        links.new(tex.outputs["Color"], height.inputs[2])
        links.new(inv.outputs[0], height.inputs[3])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.30
        bump.inputs["Distance"].default_value = 0.045
        links.new(height.outputs[0], bump.inputs["Height"])
    else:
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.18
        bump.inputs["Distance"].default_value = 0.05
        links.new(tex.outputs["Color"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# --------------------------------------------------------------------- world
def hdri_world(strength=0.55, rot_z=1.85, name="hdr/spruit_sunrise_1k.hdr", visible=True,
               bg_dark=(0.004, 0.005, 0.007)):
    """An HDRI is not a background — it is the only light that gives an object a
    believable range of reflections. The long film had no HDRI at all."""
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    path = HDR / name.split("/")[-1]
    if path.exists():
        img = bpy.data.images.load(str(path), check_existing=True)
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = img
        mapn = nt.nodes.new("ShaderNodeMapping")
        mapn.inputs["Rotation"].default_value = (0.0, 0.0, rot_z)
        coord = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(coord.outputs["Generated"], mapn.inputs["Vector"])
        nt.links.new(mapn.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        raise FileNotFoundError(f"HDRI missing: {path}")

    if not visible and path.exists():
        # the HDRI is the light, not the backdrop: camera rays see a dark void
        lp = nt.nodes.new("ShaderNodeLightPath")
        dark = nt.nodes.new("ShaderNodeBackground")
        dark.inputs["Color"].default_value = (*bg_dark, 1.0)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg.outputs["Background"], mix.inputs[1])
        nt.links.new(dark.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return world


# -------------------------------------------------------------------- creature
def beetle_rig(scale=1.0, light=(0.055, 0.030, 0.010), dark=(0.006, 0.004, 0.002),
               margin=(0.78, 0.22, 0.012)):
    """Body + six legs + two antennae, parented to one empty so a shot can pose it."""
    mat_body = chitin("BeetleCuticle", dark=dark, light=light, margin=margin, striae=1.0)
    mat_leg = chitin("BeetleLeg", dark=dark, light=(light[0] * 0.6, light[1] * 0.6, light[2] * 0.6),
                     sss=0.18, coat=0.70)
    mat_eye = compound_eye()

    rig = bpy.data.objects.new("Beetle_Rig", None)
    bpy.context.collection.objects.link(rig)

    body = import_ply(MESHES / "beetle_body.ply", "Beetle_Body")
    # A beetle is a low wedge, not a loaf. Flattening the dome in Z costs nothing
    # and does more for the silhouette than any amount of shader work.
    body.scale = (1.0, 1.0, 0.86)
    margin_attribute(body)
    body.data.materials.append(mat_body)

    parts = [body]
    for mesh in sorted(MESHES.glob("leg_*.ply")):
        ob = import_ply(mesh, mesh.stem)
        ob.data.materials.append(mat_leg)
        parts.append(ob)
    for mesh in sorted(MESHES.glob("antenna_*.ply")):
        ob = import_ply(mesh, mesh.stem)
        ob.data.materials.append(mat_leg)
        # an antenna is a jointed whip, not a wire: shorter, drooped, and tapered
        # by scale so it reads as an organ rather than a hair
        ob.scale = (0.72, 0.62, 0.72)
        ob.rotation_euler = (math.radians(16.0), 0.0, 0.0)
        parts.append(ob)

    # eyes as their own objects: the body SDF carries the socket, these carry the
    # optical surface. A compound eye is the only part of a beetle that is a
    # perfect black mirror, and it is where the audience looks for intent.
    for sx, tag in ((-1, "l"), (1, "r")):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=0.52,
                                             location=(sx * 1.34, 5.34, 0.52))
        eye = bpy.context.object
        eye.name = f"eye_{tag}"
        eye.scale = (0.94, 1.04, 0.92)
        eye.data.materials.append(mat_eye)
        for poly in eye.data.polygons:
            poly.use_smooth = True
        parts.append(eye)

    for ob in parts:
        ob.parent = rig
    rig.scale = (scale, scale, scale)

    # surface setae: short hairs catch the rim light and break the plastic sheen
    mod = body.modifiers.new("Setae", "PARTICLE_SYSTEM")
    psys = body.particle_systems[0]
    ps = psys.settings
    ps.type = "HAIR"
    ps.count = 900
    ps.hair_length = 0.16
    ps.hair_step = 3
    ps.child_type = "INTERPOLATED"
    ps.child_percent = 0
    ps.root_radius = 0.35
    ps.tip_radius = 0.0
    ps.material_slot = "BeetleCuticle"
    psys.seed = 3

    return {"rig": rig, "body": body, "parts": parts}


def pose_legs(rig_dict, phase=0.0, amp=1.0):
    """Alternating tripod gait on the legs that exist, plus antenna sway.

    A beetle that is perfectly still in a macro shot reads as a model. Six frames
    of leg motion per cycle is enough at 24 fps.
    """
    import math as _m
    for ob in rig_dict["parts"]:
        n = ob.name
        if n.startswith("leg_"):
            side = -1.0 if n.endswith("_l") else 1.0
            fore = "fore" in n
            swing = _m.sin(phase + (0.0 if fore else _m.pi))
            ob.rotation_euler = (0.0, side * _m.radians(4.0 * amp) * swing, 0.0)
        elif n.startswith("antenna_"):
            side = -1.0 if n.endswith("_l") else 1.0
            ob.rotation_euler = (side * _m.radians(3.0) * _m.sin(phase * 0.7 + side), 0.0,
                                 side * _m.radians(2.0) * _m.sin(phase * 0.5))


# ---------------------------------------------------------------------- set
def litter_ground(material, size=90.0, relief=0.55, seed=7):
    """Wet forest floor: a displaced plane, not a flat card."""
    rnd = random.Random(seed)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=90, y_subdivisions=90, size=size,
                                    location=(0, 0, -0.15))
    ground = bpy.context.object
    ground.name = "Litter"
    ground.data.materials.append(material)
    for v in ground.data.vertices:
        d = math.hypot(v.co.x, v.co.y)
        v.co.z += relief * (0.5 * math.sin(v.co.x * 0.7) * math.cos(v.co.y * 0.55)
                            + 0.3 * math.sin(v.co.x * 2.3 + v.co.y * 1.7))
        if d > size * 0.35:
            v.co.z -= (d - size * 0.35) * 0.25
    for p in ground.data.polygons:
        p.use_smooth = True
    return ground


def leaf_cards(material, count=26, radius=26.0, seed=11):
    """Scattered leaf cards around the subject: the thing that makes a frame feel
    like a place instead of a stage."""
    rnd = random.Random(seed)
    leaves = []
    for i in range(count):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(2.5, radius)
        bpy.ops.mesh.primitive_plane_add(size=rnd.uniform(3.0, 7.5),
                                         location=(r * math.cos(a), r * math.sin(a),
                                                   rnd.uniform(-0.2, 0.9)))
        ob = bpy.context.object
        ob.name = f"Leaf{i}"
        ob.rotation_euler = (rnd.uniform(-0.35, 0.35), rnd.uniform(-0.35, 0.35),
                             rnd.uniform(0, 2 * math.pi))
        ob.data.materials.append(material)
        leaves.append(ob)
    return leaves


def dew_drops(material, count=40, radius=14.0, seed=5):
    rnd = random.Random(seed)
    drops = []
    for i in range(count):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(1.0, radius)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10,
                                             radius=rnd.uniform(0.05, 0.22),
                                             location=(r * math.cos(a), r * math.sin(a),
                                                       rnd.uniform(0.0, 0.35)))
        ob = bpy.context.object
        ob.name = f"Dew{i}"
        ob.data.materials.append(material)
        ob.scale.z = 0.72
        drops.append(ob)
    return drops


# --------------------------------------------------------------------- optics
def optics(glare=0.30, threshold=1.05, dispersion=0.008):
    """Halation + lens dispersion. Without this every render looks like a preview."""
    scene = bpy.context.scene
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    gl = nt.nodes.new("CompositorNodeGlare")
    gl.glare_type = "FOG_GLOW"
    gl.quality = "MEDIUM"
    gl.inputs["Threshold"].default_value = threshold
    gl.inputs["Strength"].default_value = glare
    gl.inputs["Size"].default_value = 0.55
    ld = nt.nodes.new("CompositorNodeLensdist")
    ld.inputs["Distortion"].default_value = -0.006
    ld.inputs["Dispersion"].default_value = dispersion
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
    nt.links.new(gl.outputs["Image"], ld.inputs["Image"])
    nt.links.new(ld.outputs["Image"], comp.inputs["Image"])

def leaf_blade(material, length=7.0, width=3.2, curl=0.55, seed=0, loc=(0, 0, 0),
               rot=(0, 0, 0), stem=True):
    """A leaf that is a leaf: tapered blade, midrib crease, longitudinal curl.

    The first pass scattered flat planes and they read as green paper. A blade
    with a taper and a curl catches light unevenly, which is the whole point.
    """
    import random as _rnd
    rnd = _rnd.Random(seed)
    nx, ny = 13, 25
    verts, faces = [], []
    for j in range(ny):
        v = j / (ny - 1)
        # pointed at the tip, broad near the base
        half = 0.5 * width * math.sin(math.pi * (v ** 0.72)) ** 0.85
        # serrated margin: the sawtooth is what stops a leaf reading as a lozenge
        half *= 1.0 + 0.055 * math.sin(v * 46.0 + rnd.uniform(0, 6.28))
        for i in range(nx):
            u = i / (nx - 1)
            x = (u - 0.5) * 2.0 * half
            y = v * length
            # midrib crease + longitudinal curl + a small random warp per leaf
            z = (curl * (v ** 1.6) * length * 0.12
                 + 0.16 * abs(u - 0.5) * half
                 + 0.05 * rnd.uniform(-1, 1))
            verts.append((x, y, z))
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    me = bpy.data.meshes.new("LeafBlade")
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new("LeafBlade", me)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    ob.data.materials.append(material)
    solid = ob.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness = 0.03
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def leaf_litter(material, count=22, radius=22.0, seed=11):
    """Blades scattered around the subject, tips pointing in every direction."""
    import random as _rnd
    rnd = _rnd.Random(seed)
    out = []
    for i in range(count):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(1.6, radius)
        out.append(leaf_blade(
            material,
            length=rnd.uniform(4.0, 9.5),
            width=rnd.uniform(1.8, 4.0),
            curl=rnd.uniform(-0.9, 0.9),
            seed=seed + i,
            loc=(r * math.cos(a), r * math.sin(a), rnd.uniform(-0.05, 0.35)),
            rot=(rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25),
                 rnd.uniform(0, 2 * math.pi)),
        ))
    return out


def world_shell(radius=55.0, color=(0.010, 0.013, 0.010)):
    """A dark inside-out sphere that closes the world.

    Any set at this scale will eventually show its own edge, and a straight
    horizon line in a macro frame is fatal. The shell guarantees the frame ends
    in darkness instead of in geometry.
    """
    mat = bpy.data.materials.new("WorldShell")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=radius,
                                         location=(0, 0, 0))
    ob = bpy.context.object
    ob.name = "WorldShell"
    ob.data.materials.append(mat)
    ob.scale = (-1.0, 1.0, 1.0)          # normals face inward
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.visible_shadow = False
    return ob
