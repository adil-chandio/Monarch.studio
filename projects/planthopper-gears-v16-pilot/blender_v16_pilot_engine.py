#!/usr/bin/env python3
"""
Monarch V16.0 — Native Headless Blender 4.5 LTS (Cycles + Intel OpenImageDenoise) Engine
Photorealistic 18.4s Pilot (552 frames @ 30fps):
  - S01  (f 0..120)   : Macro 4mm Issus coleoptratus nymph on veined transmissive leaf w/ morning dew
  - S02A (f 121..190) : Precision spoked 18k-gold Swiss horological escapement & ruby jewels
  - S02B (f 191..263) : Match-cut False-Color Scanning Electron Microscope (SEM) 3D trochanteral gears
  - S03  (f 264..451) : Scale cocking -> 1.0-meter ballistic arc past grounded CarbonFrameBike & brick lane
  - S04  (f 452..551) : Single-leg 1ms desync -> catastrophic off-axis lateral yaw spin in slow-motion
"""
import os
import sys
import math
import time
import argparse
import bpy
import mathutils

MESH_DIR = "/tmp/v16_pilot_build/meshes"
from monarch_blender_v16.asset_paths import assets_root
ASSET_DIR = str(assets_root())   # repo assets/ first, /tmp legacy fallback
FRAME_OUT_DIR = "/tmp/v16_pilot_build/frames_3d"
LOOKDEV_DIR = "/tmp/v16_pilot_build/lookdev"


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0 + 1e-12)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def configure_cycles(scene, res_x=540, res_y=960, samples=4, exposure=0.15):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.use_persistent_data = True
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.075
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "NONE"

    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.use_fast_gi = True
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 3.0
    scene.cycles.blur_glossy = 0.35

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = exposure


def setup_hdri_world(scene, hdr_path, strength=1.0, rot_z=0.0, bg_override_color=None):
    world = bpy.data.worlds.new("WorldV16")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    n_out = nt.nodes.new("ShaderNodeOutputWorld")
    n_bg = nt.nodes.new("ShaderNodeBackground")
    n_bg.inputs["Strength"].default_value = strength

    n_tex = nt.nodes.new("ShaderNodeTexEnvironment")
    n_tex.image = bpy.data.images.load(hdr_path, check_existing=True)
    n_map = nt.nodes.new("ShaderNodeMapping")
    n_map.inputs["Rotation"].default_value = (0.0, 0.0, rot_z)
    n_coord = nt.nodes.new("ShaderNodeTexCoord")

    nt.links.new(n_coord.outputs["Generated"], n_map.inputs["Vector"])
    nt.links.new(n_map.outputs["Vector"], n_tex.inputs["Vector"])
    nt.links.new(n_tex.outputs["Color"], n_bg.inputs["Color"])

    if bg_override_color is not None:
        n_lp = nt.nodes.new("ShaderNodeLightPath")
        n_bg_cam = nt.nodes.new("ShaderNodeBackground")
        n_bg_cam.inputs["Color"].default_value = (*bg_override_color, 1.0)
        n_bg_cam.inputs["Strength"].default_value = 1.0
        n_mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(n_lp.outputs["Is Camera Ray"], n_mix.inputs["Fac"])
        nt.links.new(n_bg.outputs["Background"], n_mix.inputs[1])
        nt.links.new(n_bg_cam.outputs["Background"], n_mix.inputs[2])
        nt.links.new(n_mix.outputs["Shader"], n_out.inputs["Surface"])
    else:
        nt.links.new(n_bg.outputs["Background"], n_out.inputs["Surface"])


def import_ply_smooth(filepath, name, shade_smooth=True):
    bpy.ops.wm.ply_import(filepath=filepath)
    obj = bpy.context.selected_objects[0]
    obj.name = name
    if shade_smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj


def aim_camera_at(cam_obj, cam_pos, target_pos, roll=0.0):
    cam_obj.location = mathutils.Vector(cam_pos)
    direction = mathutils.Vector(target_pos) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    eul = rot_quat.to_euler()
    eul.rotate_axis("Z", roll)
    cam_obj.rotation_euler = eul


# ==============================================================================
# ZERO-RAY-EXPLOSION PHOTOREALISTIC SHADER FACTORIES
# ==============================================================================

def build_chitin_cuticle_material(name="Mat_Issus_Chitin", dark_joints=False):
    """
    Authentic entomological Issus coleoptratus sclerotized bronze-olive-amber chitin:
    - Uses mesh Pointiness + 3D Noise + Voronoi melanin mottling (ZERO extra AO ray loops!)
    - Physically scaled Burley Subsurface Scattering (Scale = 0.014 for 4mm insect cuticle!)
    - Epicuticular wax Coat + Thin-Film Interference (370 nm)
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.subsurface_method = "BURLEY"
    bsdf.inputs["IOR"].default_value = 1.55
    bsdf.inputs["Subsurface Weight"].default_value = 0.30
    bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.42, 0.08)
    bsdf.inputs["Subsurface Scale"].default_value = 0.014
    bsdf.inputs["Coat Weight"].default_value = 0.85
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    bsdf.inputs["Coat IOR"].default_value = 1.54
    bsdf.inputs["Thin Film Thickness"].default_value = 385.0
    bsdf.inputs["Thin Film IOR"].default_value = 1.46

    coord = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 3.8
    noise_macro.inputs["Detail"].default_value = 5.0
    noise_macro.inputs["Roughness"].default_value = 0.65
    noise_macro.inputs["Distortion"].default_value = 0.45
    nt.links.new(coord.outputs["Object"], noise_macro.inputs["Vector"])

    vor_speck = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_speck.inputs["Scale"].default_value = 22.0
    nt.links.new(coord.outputs["Object"], vor_speck.inputs["Vector"])

    # Combine Pointiness + organic mottling
    m_n = nt.nodes.new("ShaderNodeMath")
    m_n.operation = "MULTIPLY"
    m_n.inputs[1].default_value = 0.36
    nt.links.new(noise_macro.outputs["Fac"], m_n.inputs[0])

    m_add = nt.nodes.new("ShaderNodeMath")
    m_add.operation = "ADD"
    nt.links.new(geom.outputs["Pointiness"], m_add.inputs[0])
    nt.links.new(m_n.outputs["Value"], m_add.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elems = ramp.color_ramp.elements
    if dark_joints:
        elems[0].position = 0.44
        elems[0].color = (0.042, 0.022, 0.008, 1.0)  # Dark sclerotized mahogany spines/claws
        elems[1].position = 0.86
        elems[1].color = (0.38, 0.24, 0.065, 1.0)    # Rich bronze-amber femur ridges
        em = ramp.color_ramp.elements.new(0.64)
        em.color = (0.19, 0.115, 0.032, 1.0)
    else:
        elems[0].position = 0.45
        elems[0].color = (0.055, 0.032, 0.010, 1.0)  # Deep mahogany tergite sutures
        elems[1].position = 0.88
        elems[1].color = (0.48, 0.33, 0.085, 1.0)    # Golden-amber dorsal carinae
        em = ramp.color_ramp.elements.new(0.65)
        em.color = (0.22, 0.148, 0.042, 1.0)         # Authentic olive-bronze planthopper chitin!
    nt.links.new(m_add.outputs["Value"], ramp.inputs["Fac"])

    speck_ramp = nt.nodes.new("ShaderNodeValToRGB")
    speck_ramp.color_ramp.elements[0].position = 0.10
    speck_ramp.color_ramp.elements[0].color = (0.28, 0.18, 0.08, 1.0)
    speck_ramp.color_ramp.elements[1].position = 0.28
    speck_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(vor_speck.outputs["Distance"], speck_ramp.inputs["Fac"])

    col_mul = nt.nodes.new("ShaderNodeMix")
    col_mul.data_type = "RGBA"
    col_mul.blend_type = "MULTIPLY"
    col_mul.inputs["Factor"].default_value = 0.65
    nt.links.new(ramp.outputs["Color"], col_mul.inputs[6])
    nt.links.new(speck_ramp.outputs["Color"], col_mul.inputs[7])
    nt.links.new(col_mul.outputs[2], bsdf.inputs["Base Color"])

    rough_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rough_ramp.color_ramp.elements[0].color = (0.18, 0.18, 0.18, 1.0)
    rough_ramp.color_ramp.elements[1].color = (0.36, 0.36, 0.36, 1.0)
    nt.links.new(noise_macro.outputs["Fac"], rough_ramp.inputs["Fac"])
    nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    vor_pore = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_pore.inputs["Scale"].default_value = 85.0
    nt.links.new(coord.outputs["Object"], vor_pore.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.006
    nt.links.new(vor_pore.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_compound_eye_material():
    mat = bpy.data.materials.new("Mat_Compound_Eyes")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.subsurface_method = "BURLEY"
    bsdf.inputs["Base Color"].default_value = (0.11, 0.012, 0.015, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.09
    bsdf.inputs["Subsurface Weight"].default_value = 0.25
    bsdf.inputs["Subsurface Radius"].default_value = (0.6, 0.05, 0.04)
    bsdf.inputs["Subsurface Scale"].default_value = 0.010
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Coat IOR"].default_value = 1.56
    bsdf.inputs["Thin Film Thickness"].default_value = 410.0
    bsdf.inputs["Thin Film IOR"].default_value = 1.45

    coord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 140.0
    vor.inputs["Randomness"].default_value = 0.15
    nt.links.new(coord.outputs["Object"], vor.inputs["Vector"])

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(vor.outputs["Distance"], inv.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(inv.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Coat Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_wax_setae_material(is_wax=False):
    mat = bpy.data.materials.new("Mat_Wax" if is_wax else "Mat_Setae")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.subsurface_method = "BURLEY"
    if is_wax:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.90, 0.96, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.24
        bsdf.inputs["Subsurface Weight"].default_value = 0.55
        bsdf.inputs["Subsurface Scale"].default_value = 0.02
        bsdf.inputs["Sheen Weight"].default_value = 0.9
        bsdf.inputs["Thin Film Thickness"].default_value = 460.0
        bsdf.inputs["Thin Film IOR"].default_value = 1.42
    else:
        bsdf.inputs["Base Color"].default_value = (0.58, 0.40, 0.14, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
        bsdf.inputs["Coat Weight"].default_value = 0.65
    return mat


def build_dewdrop_material():
    mat = bpy.data.materials.new("Mat_Dewdrop")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.98, 0.995, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.005
    bsdf.inputs["IOR"].default_value = 1.333
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Coat Weight"].default_value = 0.4
    return mat


def build_sem_shader(name, core_rgb, mid_rgb, rim_rgb, emit_strength=0.35, pit_scale=65.0):
    """
    Fast, Noise-Free False-Color Scanning Electron Microscope (SEM) Shader:
    Uses Layer Weight (Facing) + Geometry Pointiness + Cycles GI shadows (NO extra AO ray loops!).
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Metallic"].default_value = 0.26
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.20

    coord = nt.nodes.new("ShaderNodeTexCoord")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.42
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = pit_scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.68
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])

    # Secondary-electron grazing rim + Pointiness crest contrast
    m_face = nt.nodes.new("ShaderNodeMath")
    m_face.operation = "MULTIPLY"
    m_face.inputs[1].default_value = 0.65
    nt.links.new(lw.outputs["Facing"], m_face.inputs[0])

    m_pt = nt.nodes.new("ShaderNodeMath")
    m_pt.operation = "MULTIPLY"
    m_pt.inputs[1].default_value = 0.55
    nt.links.new(geom.outputs["Pointiness"], m_pt.inputs[0])

    m_sum = nt.nodes.new("ShaderNodeMath")
    m_sum.operation = "ADD"
    nt.links.new(m_face.outputs["Value"], m_sum.inputs[0])
    nt.links.new(m_pt.outputs["Value"], m_sum.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.26
    ramp.color_ramp.elements[0].color = (*core_rgb, 1.0)
    ramp.color_ramp.elements[1].position = 0.88
    ramp.color_ramp.elements[1].color = (*rim_rgb, 1.0)
    emid = ramp.color_ramp.elements.new(0.54)
    emid.color = (*mid_rgb, 1.0)
    nt.links.new(m_sum.outputs["Value"], ramp.inputs["Fac"])

    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emit_strength

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.008
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_brick_material():
    mat = bpy.data.materials.new("Mat_Georgian_Brick")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (4.5, 4.5, 4.5)
    nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])

    tex_d = nt.nodes.new("ShaderNodeTexImage")
    tex_d.image = bpy.data.images.load(f"{ASSET_DIR}/tex/brick_diffuse.jpg", check_existing=True)
    nt.links.new(mapping.outputs["Vector"], tex_d.inputs["Vector"])

    tex_b = nt.nodes.new("ShaderNodeTexImage")
    tex_b.image = bpy.data.images.load(f"{ASSET_DIR}/tex/brick_bump.jpg", check_existing=True)
    tex_b.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mapping.outputs["Vector"], tex_b.inputs["Vector"])

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = bpy.data.images.load(f"{ASSET_DIR}/tex/brick_roughness.jpg", check_existing=True)
    tex_r.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(tex_b.outputs["Color"], bump.inputs["Height"])

    nt.links.new(tex_d.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assemble_nymph_rig(scene):
    rig = bpy.data.objects.new("Nymph_Rig", None)
    scene.collection.objects.link(rig)

    mat_chitin = build_chitin_cuticle_material("Mat_Issus_Body", dark_joints=False)
    mat_legs = build_chitin_cuticle_material("Mat_Issus_Legs", dark_joints=True)
    mat_eyes = build_compound_eye_material()
    mat_wax = build_wax_setae_material(is_wax=True)
    mat_setae = build_wax_setae_material(is_wax=False)

    body = import_ply_smooth(f"{MESH_DIR}/nymph_body_v16.ply", "Nymph_Body")
    body.data.materials.append(mat_chitin)
    body.parent = rig

    eyes = import_ply_smooth(f"{MESH_DIR}/nymph_eyes_v16.ply", "Nymph_Eyes")
    eyes.data.materials.append(mat_eyes)
    eyes.parent = rig

    ant = import_ply_smooth(f"{MESH_DIR}/nymph_antennae_v16.ply", "Nymph_Antennae")
    ant.data.materials.append(mat_legs)
    ant.parent = rig

    wax = import_ply_smooth(f"{MESH_DIR}/nymph_wax_tuft_v16.ply", "Nymph_Wax")
    wax.data.materials.append(mat_wax)
    wax.parent = rig

    if os.path.exists(f"{MESH_DIR}/nymph_setae_v16.ply"):
        setae = import_ply_smooth(f"{MESH_DIR}/nymph_setae_v16.ply", "Nymph_Setae")
        setae.data.materials.append(mat_setae)
        setae.parent = rig

    fore = import_ply_smooth(f"{MESH_DIR}/nymph_legs_fore_v16.ply", "Nymph_ForeLegs")
    fore.data.materials.append(mat_legs)
    fore.parent = rig

    mid = import_ply_smooth(f"{MESH_DIR}/nymph_legs_mid_v16.ply", "Nymph_MidLegs")
    mid.data.materials.append(mat_legs)
    mid.parent = rig

    hind_L = import_ply_smooth(f"{MESH_DIR}/nymph_hindleg_L_v16.ply", "Nymph_HindLeg_L")
    hind_L.data.materials.append(mat_legs)
    hind_L.location = (-0.30, -0.22, -0.18)
    hind_L.parent = rig

    hind_R = import_ply_smooth(f"{MESH_DIR}/nymph_hindleg_R_v16.ply", "Nymph_HindLeg_R")
    hind_R.data.materials.append(mat_legs)
    hind_R.location = (+0.30, -0.22, -0.18)
    hind_R.parent = rig

    return {"rig": rig, "body": body, "ant": ant, "hind_L": hind_L, "hind_R": hind_R}


# ==============================================================================
# SHOT SCENE BUILDERS & PER-FRAME ANIMATORS
# ==============================================================================

def build_scene_macro_leaf(res_x, res_y, samples, with_spin_trail=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles(scene, res_x, res_y, samples, exposure=0.22)
    setup_hdri_world(scene, f"{ASSET_DIR}/hdr/spruit_sunrise_1k.hdr", strength=1.05, rot_z=1.85)

    bpy.ops.import_scene.gltf(filepath=f"{ASSET_DIR}/glb/DiffuseTransmissionPlant.glb")
    plant_root = bpy.data.objects.new("Plant_Root", None)
    scene.collection.objects.link(plant_root)
    for o in list(bpy.data.objects):
        if "firefly" in o.name.lower():
            bpy.data.objects.remove(o, do_unlink=True)
        elif o != plant_root and o.parent is None:
            o.parent = plant_root

    plant_root.scale = (42.0, 42.0, 42.0)
    plant_root.location = (-1.5, -5.5, -27.2)
    plant_root.rotation_euler = (0.08, -0.05, 0.65)

    leaves_obj = bpy.data.objects.get("leaves")
    leaf_mat = leaves_obj.data.materials[0] if (leaves_obj and leaves_obj.data.materials) else None

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=64, y_subdivisions=64, size=20.0, location=(0.0, -0.5, -0.49))
    perch = bpy.context.active_object
    perch.name = "Hero_Leaf_Perch"
    for v in perch.data.vertices:
        x, y = v.co.x, v.co.y
        arch = -0.020 * (x * x) - 0.009 * ((y + 0.5) ** 2) + 0.045 * math.exp(-abs(x) * 1.8)
        serr = 0.014 * math.sin(x * 2.5) * math.cos(y * 2.2)
        v.co.z += arch + serr
    for p in perch.data.polygons:
        p.use_smooth = True

    # Rich botanical Hedera ivy leaf blade shader with midrib + lateral venation + waxy translucency!
    mat_leaf = bpy.data.materials.new("Mat_Hero_Botanical_Leaf")
    mat_leaf.use_nodes = True
    nt_l = mat_leaf.node_tree
    bsdf_l = nt_l.nodes["Principled BSDF"]
    bsdf_l.subsurface_method = "BURLEY"
    bsdf_l.inputs["Subsurface Weight"].default_value = 0.45
    bsdf_l.inputs["Subsurface Radius"].default_value = (0.35, 0.88, 0.12)
    bsdf_l.inputs["Subsurface Scale"].default_value = 0.025
    bsdf_l.inputs["Roughness"].default_value = 0.28
    bsdf_l.inputs["Coat Weight"].default_value = 0.55
    bsdf_l.inputs["Coat Roughness"].default_value = 0.16
    coord_l = nt_l.nodes.new("ShaderNodeTexCoord")
    wave_v = nt_l.nodes.new("ShaderNodeTexWave")
    wave_v.wave_type = "BANDS"
    wave_v.bands_direction = "DIAGONAL"
    wave_v.inputs["Scale"].default_value = 0.75
    wave_v.inputs["Distortion"].default_value = 6.5
    wave_v.inputs["Detail"].default_value = 4.0
    nt_l.links.new(coord_l.outputs["Object"], wave_v.inputs["Vector"])
    ramp_l = nt_l.nodes.new("ShaderNodeValToRGB")
    ramp_l.color_ramp.elements[0].position = 0.10
    ramp_l.color_ramp.elements[0].color = (0.032, 0.095, 0.024, 1.0)
    ramp_l.color_ramp.elements[1].position = 0.92
    ramp_l.color_ramp.elements[1].color = (0.095, 0.21, 0.042, 1.0)
    nt_l.links.new(wave_v.outputs["Fac"], ramp_l.inputs["Fac"])
    nt_l.links.new(ramp_l.outputs["Color"], bsdf_l.inputs["Base Color"])
    bump_l = nt_l.nodes.new("ShaderNodeBump")
    bump_l.inputs["Strength"].default_value = 0.22
    bump_l.inputs["Distance"].default_value = 0.015
    nt_l.links.new(wave_v.outputs["Fac"], bump_l.inputs["Height"])
    nt_l.links.new(bump_l.outputs["Normal"], bsdf_l.inputs["Normal"])
    perch.data.materials.append(mat_leaf)

    mat_dew = build_dewdrop_material()
    dew_objs = []
    dew_specs = [
        (-1.85, 1.85, -0.37, 0.34),
        (2.10, 1.15, -0.40, 0.26),
        (-2.65, -1.40, -0.46, 0.42),
        (1.65, -2.25, -0.45, 0.22),
        (0.85, 2.55, -0.43, 0.17),
    ]
    for idx, (dx, dy, dz, dr) in enumerate(dew_specs):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=dr, location=(dx, dy, dz))
        dw = bpy.context.active_object
        dw.name = f"Dewdrop_{idx}"
        dw.scale = (1.0, 1.0, 0.72)
        for p in dw.data.polygons:
            p.use_smooth = True
        dw.data.materials.append(mat_dew)
        dew_objs.append(dw)

    nymph = assemble_nymph_rig(scene)
    nymph["rig"].location = (0.0, 0.0, 0.0)

    spin_curve_data = None
    spin_curve_obj = None
    if with_spin_trail:
        spin_curve_data = bpy.data.curves.new("YawCorkscrew", type="CURVE")
        spin_curve_data.dimensions = "3D"
        spin_curve_data.bevel_depth = 0.032
        spin_curve_data.bevel_resolution = 3
        spin_curve_data.use_fill_caps = True
        sp = spin_curve_data.splines.new("POLY")
        n_pts = 56
        sp.points.add(n_pts - 1)
        for i in range(n_pts):
            s = i / (n_pts - 1)
            px = 2.65 * (s ** 1.15) + 0.28 * math.cos(s * 16.0) * s
            py = 2.90 * s + 0.28 * math.sin(s * 16.0) * s
            pz = 2.35 * s - 1.55 * (s ** 2)
            sp.points[i].co = (px, py, pz, 1.0)
        spin_curve_obj = bpy.data.objects.new("YawCorkscrewObj", spin_curve_data)
        mat_err = bpy.data.materials.new("Mat_Yaw_Trail")
        mat_err.use_nodes = True
        bsdf_e = mat_err.node_tree.nodes["Principled BSDF"]
        bsdf_e.inputs["Base Color"].default_value = (1.0, 0.30, 0.14, 1.0)
        bsdf_e.inputs["Emission Color"].default_value = (1.0, 0.26, 0.10, 1.0)
        bsdf_e.inputs["Emission Strength"].default_value = 2.6
        spin_curve_obj.data.materials.append(mat_err)
        scene.collection.objects.link(spin_curve_obj)

    sun_d = bpy.data.lights.new("MorningSun", type="SUN")
    sun_d.energy = 3.6
    sun_d.color = (1.0, 0.90, 0.74)
    sun_d.angle = math.radians(4.2)
    sun = bpy.data.objects.new("MorningSun", sun_d)
    sun.rotation_euler = (math.radians(58.0), math.radians(-18.0), math.radians(142.0))
    scene.collection.objects.link(sun)

    fill_d = bpy.data.lights.new("MacroSoftDiffuser", type="AREA")
    fill_d.energy = 28.0
    fill_d.size = 7.0
    fill_d.color = (0.86, 0.94, 1.0)
    fill = bpy.data.objects.new("MacroSoftDiffuser", fill_d)
    aim_camera_at(fill, (-4.5, 6.2, 4.2), (0.0, 0.0, 0.2))
    scene.collection.objects.link(fill)

    cam_d = bpy.data.cameras.new("MacroCam")
    cam_d.lens = 75.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.1
    cam_d.clip_end = 400.0
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("MacroCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "nymph": nymph,
        "dew": dew_objs,
        "spin_curve_data": spin_curve_data,
        "spin_curve_obj": spin_curve_obj,
    }


def update_S01(ctx, f):
    """
    S01 (f 0..120, 0.00s..4.03s):
    Full hero 3/4 macro portrait of the entire 4.2mm nymph on the dewy veined leaf,
    then smooth focus-pulling push-in onto the cocked spined metathoracic hindleg!
    """
    t = f / 30.0
    u = smoothstep(0.0, 4.033, t)
    push = smoothstep(1.75, 3.95, t)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, 0.0, 0.015 * math.sin(t * 5.2))
    rig.rotation_euler = (0.02 * math.sin(t * 2.5), 0.0, -0.32 + 0.04 * math.sin(t * 1.4))
    ctx["nymph"]["ant"].rotation_euler = (0.05 * math.sin(t * 9.0), 0.0, 0.03 * math.cos(t * 7.5))

    cock = smoothstep(1.9, 3.6, t)
    ctx["nymph"]["hind_L"].rotation_euler = (0.20 * cock, 0.0, 0.0)
    ctx["nymph"]["hind_R"].rotation_euler = (0.20 * cock, 0.0, 0.0)

    # Distance ~13.0mm at start -> ~7.4mm on hindleg coxa-trochanter-femur!
    cam_pos = (
        lerp(-8.4, -5.2, push) + 0.25 * u,
        lerp(9.8, 4.2, push),
        lerp(3.65, 1.35, push),
    )
    target = (
        lerp(-0.15, -0.42, push),
        lerp(0.05, -0.45, push),
        lerp(0.22, -0.12, push),
    )
    aim_camera_at(ctx["cam"], cam_pos, target)
    dist = (mathutils.Vector(cam_pos) - mathutils.Vector(target)).length
    ctx["cam_d"].dof.focus_distance = dist
    # Tack-sharp across the 4mm nymph eye, chitin, and setae while melting distant foliage into creamy bokeh!
    ctx["cam_d"].dof.aperture_fstop = lerp(0.62, 0.48, push)


def update_S04(ctx, f):
    """
    S04 (f 452..551, 15.07s..18.40s):
    'Without those gears, watch what goes wrong.'
    Wider slow-motion arena view showing the single-leg misfire & chaotic lateral yaw spin!
    """
    t = f / 30.0
    local_t = t - 15.0667

    rig = ctx["nymph"]["rig"]
    hl = ctx["nymph"]["hind_L"]
    hr = ctx["nymph"]["hind_R"]

    if local_t < 0.68:
        crouch = smoothstep(0.0, 0.65, local_t)
        rig.location = (0.0, 0.0, -0.08 * crouch)
        rig.rotation_euler = (-0.06 * crouch, 0.0, -0.22)
        hl.rotation_euler = (0.28 * crouch, 0.0, 0.0)
        hr.rotation_euler = (0.28 * crouch, 0.0, 0.0)
        if ctx["spin_curve_obj"]:
            ctx["spin_curve_obj"].hide_render = True
    else:
        fly_t = local_t - 0.68
        s = min(1.0, fly_t / 2.65)
        snap_L = smoothstep(0.0, 0.14, fly_t)
        snap_R = smoothstep(0.28, 0.55, fly_t)
        hl.rotation_euler = (lerp(0.28, -1.35, snap_L), 0.0, -0.22 * snap_L)
        hr.rotation_euler = (lerp(0.28, -0.85, snap_R), 0.0, +0.15 * snap_R)

        px = 2.65 * (s ** 1.15)
        py = 2.90 * s
        pz = 2.35 * s - 1.55 * (s ** 2)
        rig.location = (px, py, pz)
        yaw = -0.22 - 15.6 * (s ** 1.08)
        roll = 2.8 * math.sin(s * 7.5)
        pitch = 0.72 * math.sin(s * 5.2)
        rig.rotation_euler = (pitch, roll, yaw)

        if ctx["spin_curve_obj"]:
            ctx["spin_curve_obj"].hide_render = False
            ctx["spin_curve_data"].bevel_factor_start = 0.0
            ctx["spin_curve_data"].bevel_factor_end = s

        if ctx["dew"]:
            ctx["dew"][0].location = (-1.85 - 0.65 * s, 1.85, -0.37 + 0.55 * s - 0.9 * s * s)

    npos = rig.location
    cam_pos = (
        -8.2 + 0.65 * npos.x,
        11.2 + 0.75 * npos.y,
        4.65 + 0.55 * npos.z,
    )
    target = (npos.x * 0.85, npos.y * 0.85, npos.z * 0.85 - 0.12)
    aim_camera_at(ctx["cam"], cam_pos, target)
    ctx["cam_d"].dof.focus_distance = (mathutils.Vector(cam_pos) - mathutils.Vector(target)).length
    ctx["cam_d"].dof.aperture_fstop = 0.65


def build_scene_S02A_watch(res_x, res_y, samples):
    """
    S02A (f 121..190, 4.03s..6.37s): 'Not inside a Swiss watch...'
    Precision spoked 18k-gold Swiss escapement gear train + ruby jewel bearings + brushed steel Geneva bridge,
    framed dead-on in exact visual match-cut symmetry with S02B's living SEM gears!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles(scene, res_x, res_y, samples, exposure=0.18)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=1.25,
        rot_z=0.9,
        bg_override_color=(0.010, 0.013, 0.020),
    )

    # Brushed 18k Yellow-Rose Horological Gold with circular sunburst brushing!
    mat_gold = bpy.data.materials.new("Horology_18k_Gold")
    mat_gold.use_nodes = True
    nt_g = mat_gold.node_tree
    bsdf_g = nt_g.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.96, 0.72, 0.22, 1.0)
    bsdf_g.inputs["Metallic"].default_value = 0.92
    bsdf_g.inputs["Roughness"].default_value = 0.24
    coord_g = nt_g.nodes.new("ShaderNodeTexCoord")
    wave_g = nt_g.nodes.new("ShaderNodeTexWave")
    wave_g.wave_type = "RINGS"
    wave_g.rings_direction = "Y"
    wave_g.inputs["Scale"].default_value = 42.0
    nt_g.links.new(coord_g.outputs["Object"], wave_g.inputs["Vector"])
    bump_g = nt_g.nodes.new("ShaderNodeBump")
    bump_g.inputs["Strength"].default_value = 0.14
    bump_g.inputs["Distance"].default_value = 0.004
    nt_g.links.new(wave_g.outputs["Fac"], bump_g.inputs["Height"])
    nt_g.links.new(bump_g.outputs["Normal"], bsdf_g.inputs["Normal"])

    mat_steel = bpy.data.materials.new("Horology_Geneva_Steel")
    mat_steel.use_nodes = True
    nt_s = mat_steel.node_tree
    bsdf_s = nt_s.nodes["Principled BSDF"]
    bsdf_s.inputs["Base Color"].default_value = (0.075, 0.082, 0.095, 1.0)
    bsdf_s.inputs["Metallic"].default_value = 0.92
    bsdf_s.inputs["Roughness"].default_value = 0.34
    # Subtle Cotes de Geneve stripe bump on back movement plate!
    wave = nt_s.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 18.0
    bump_s = nt_s.nodes.new("ShaderNodeBump")
    bump_s.inputs["Strength"].default_value = 0.12
    bump_s.inputs["Distance"].default_value = 0.005
    nt_s.links.new(wave.outputs["Fac"], bump_s.inputs["Height"])
    nt_s.links.new(bump_s.outputs["Normal"], bsdf_s.inputs["Normal"])

    mat_blued = bpy.data.materials.new("Horology_Blued_Screw")
    mat_blued.use_nodes = True
    bsdf_b = mat_blued.node_tree.nodes["Principled BSDF"]
    bsdf_b.inputs["Base Color"].default_value = (0.06, 0.22, 0.68, 1.0)
    bsdf_b.inputs["Metallic"].default_value = 1.0
    bsdf_b.inputs["Roughness"].default_value = 0.12

    mat_ruby = bpy.data.materials.new("Horology_Ruby_Jewel")
    mat_ruby.use_nodes = True
    bsdf_r = mat_ruby.node_tree.nodes["Principled BSDF"]
    bsdf_r.inputs["Base Color"].default_value = (0.86, 0.02, 0.12, 1.0)
    bsdf_r.inputs["Roughness"].default_value = 0.04
    bsdf_r.inputs["IOR"].default_value = 1.77
    bsdf_r.inputs["Transmission Weight"].default_value = 0.88
    bsdf_r.inputs["Emission Color"].default_value = (0.45, 0.01, 0.05, 1.0)
    bsdf_r.inputs["Emission Strength"].default_value = 0.35

    # Twin meshing 28-tooth 18k brass wheels at X = -0.975, +0.975 (exact match-cut to S02B trochanters!)
    gear_L = import_ply_smooth(f"{MESH_DIR}/swiss_gear_L_v16.ply", "Swiss_Gear_L", shade_smooth=False)
    gear_L.location = (-0.975, 0.0, 0.0)
    gear_L.data.materials.append(mat_gold)

    gear_R = import_ply_smooth(f"{MESH_DIR}/swiss_gear_R_v16.ply", "Swiss_Gear_R", shade_smooth=False)
    gear_R.location = (+0.975, 0.0, 0.0)
    gear_R.data.materials.append(mat_gold)

    pinion_top = import_ply_smooth(f"{MESH_DIR}/swiss_pinion_top_v16.ply", "Swiss_Pinion_Top", shade_smooth=False)
    pinion_top.location = (0.0, -0.14, 1.32)
    pinion_top.data.materials.append(mat_steel)

    # Synthetic Ruby Jewel Bearings + Gold Chatons + Blued Pivot Screws at wheel centers!
    for cx, cz in ((-0.975, 0.0), (+0.975, 0.0), (0.0, 1.32)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.19, depth=0.22, location=(cx, -0.02, cz), rotation=(math.pi * 0.5, 0.0, 0.0))
        jwl = bpy.context.active_object
        jwl.data.materials.append(mat_ruby)

        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.085, depth=0.28, location=(cx, -0.04, cz), rotation=(math.pi * 0.5, 0.0, 0.0))
        scr = bpy.context.active_object
        scr.data.materials.append(mat_blued)

    # Recessed Rhodium Geneva-Striped Calibre Mainplate behind the gears
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=3.4, depth=0.25, location=(0.0, 0.36, 0.25), rotation=(math.pi * 0.5, 0.0, 0.0))
    plate = bpy.context.active_object
    plate.data.materials.append(mat_steel)

    # Secondary decorative background watch gear for rich horological depth
    gear_bg = import_ply_smooth(f"{MESH_DIR}/swiss_gear_L_v16.ply", "Swiss_Gear_BG", shade_smooth=False)
    gear_bg.location = (-1.45, 0.18, -1.35)
    gear_bg.scale = (0.85, 0.85, 0.85)
    gear_bg.data.materials.append(mat_gold)

    k_d = bpy.data.lights.new("WatchKey", type="AREA")
    k_d.energy = 85.0
    k_d.size = 6.5
    k_d.color = (1.0, 0.90, 0.70)
    k = bpy.data.objects.new("WatchKey", k_d)
    aim_camera_at(k, (0.8, -5.2, 1.4), (0.0, 0.0, 0.1))
    scene.collection.objects.link(k)

    r_d = bpy.data.lights.new("WatchRim", type="AREA")
    r_d.energy = 38.0
    r_d.size = 4.5
    r_d.color = (1.0, 0.84, 0.62)
    r = bpy.data.objects.new("WatchRim", r_d)
    aim_camera_at(r, (-2.2, -4.5, -1.5), (0.0, 0.0, 0.1))
    scene.collection.objects.link(r)

    cam_d = bpy.data.cameras.new("WatchCam")
    cam_d.lens = 95.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 3.2
    cam = bpy.data.objects.new("WatchCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "gear_L": gear_L,
        "gear_R": gear_R,
        "pinion_top": pinion_top,
        "gear_bg": gear_bg,
    }


def update_S02A(ctx, f):
    t = f / 30.0
    u = smoothstep(4.033, 6.367, t)
    # Crisp 28,800 vph Swiss mechanical escapement beat (8 ticks/sec) + continuous sweep!
    step_phase = t * 8.0
    quant = math.floor(step_phase) + smoothstep(0.0, 0.35, step_phase - math.floor(step_phase))
    ang = quant * (2.0 * math.pi / (28.0 * 3.0))
    half_tooth = math.pi / 28.0

    ctx["gear_L"].rotation_euler = (0.0, +ang, 0.0)
    ctx["gear_R"].rotation_euler = (0.0, -ang + half_tooth, 0.0)
    ctx["pinion_top"].rotation_euler = (0.0, +ang * (28.0 / 16.0), 0.0)
    ctx["gear_bg"].rotation_euler = (0.0, -ang * 1.15, 0.0)

    # Match-cut push-in ending at exact S02B entry framing!
    cam_pos = (lerp(0.24, 0.0, u), lerp(-7.8, -6.2, u), lerp(0.55, 0.25, u))
    target = (0.0, 0.0, lerp(0.18, 0.08, u))
    aim_camera_at(ctx["cam"], cam_pos, target)
    ctx["cam_d"].dof.focus_distance = (mathutils.Vector(cam_pos) - mathutils.Vector(target)).length


def build_scene_S02B_sem(res_x, res_y, samples):
    """
    S02B (f 191..263, 6.37s..8.80s): '...inside a living creature.'
    Wider SEM anatomical cutaway showing meshing 3D curved trochanters + coxa + tendons + muscles + cyan resilin!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles(scene, res_x, res_y, samples, exposure=0.20)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.45,
        rot_z=2.1,
        bg_override_color=(0.006, 0.009, 0.014),
    )

    mat_gear = build_sem_shader(
        "SEM_Sputter_Gold_Chitin",
        core_rgb=(0.028, 0.018, 0.008),
        mid_rgb=(0.54, 0.38, 0.15),
        rim_rgb=(1.00, 0.91, 0.68),
        emit_strength=0.32,
        pit_scale=68.0,
    )
    mat_coxa = build_sem_shader(
        "SEM_Coxa_Cuticle",
        core_rgb=(0.016, 0.014, 0.013),
        mid_rgb=(0.22, 0.18, 0.12),
        rim_rgb=(0.72, 0.64, 0.50),
        emit_strength=0.20,
        pit_scale=45.0,
    )
    mat_muscle = build_sem_shader(
        "SEM_Striated_Muscle",
        core_rgb=(0.045, 0.012, 0.016),
        mid_rgb=(0.44, 0.14, 0.15),
        rim_rgb=(0.94, 0.56, 0.50),
        emit_strength=0.26,
        pit_scale=95.0,
    )
    mat_tendon = build_sem_shader(
        "SEM_Apodeme_Tendon",
        core_rgb=(0.06, 0.07, 0.09),
        mid_rgb=(0.55, 0.60, 0.66),
        rim_rgb=(0.96, 0.98, 1.00),
        emit_strength=0.35,
        pit_scale=80.0,
    )
    mat_resilin = build_sem_shader(
        "SEM_Resilin_Cyan",
        core_rgb=(0.01, 0.08, 0.14),
        mid_rgb=(0.06, 0.58, 0.80),
        rim_rgb=(0.60, 0.98, 1.00),
        emit_strength=0.90,
        pit_scale=40.0,
    )

    center_half_x = 0.955
    troch_L = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_L_v16.ply", "SEM_Trochanter_L")
    troch_L.location = (-center_half_x, 0.0, 0.0)
    troch_L.data.materials.append(mat_gear)

    troch_R = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_R_v16.ply", "SEM_Trochanter_R")
    troch_R.location = (+center_half_x, 0.0, 0.0)
    troch_R.data.materials.append(mat_gear)

    for side, sign in (("L", -1.0), ("R", +1.0)):
        coxa = import_ply_smooth(f"{MESH_DIR}/sem_coxa_{side}_v16.ply", f"SEM_Coxa_{side}")
        coxa.location = (0.0, 0.25, 0.0)
        coxa.data.materials.append(mat_coxa)
        mus = import_ply_smooth(f"{MESH_DIR}/sem_muscle_{side}_v16.ply", f"SEM_Muscle_{side}")
        mus.location = (-sign * 0.28, -0.32, -0.18)
        mus.data.materials.append(mat_muscle)
        ten = import_ply_smooth(f"{MESH_DIR}/sem_tendon_{side}_v16.ply", f"SEM_Tendon_{side}")
        ten.location = (-sign * 0.16, -0.38, -0.12)
        ten.data.materials.append(mat_tendon)
        res = import_ply_smooth(f"{MESH_DIR}/sem_resilin_{side}_v16.ply", f"SEM_Resilin_{side}")
        res.location = (-sign * 0.56, -0.36, -0.22)
        res.data.materials.append(mat_resilin)

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 1.45, 0.3), rotation=(math.pi * 0.5, 0.0, 0.0))
    bg_plate = bpy.context.active_object
    bg_plate.data.materials.append(mat_coxa)

    l_top_d = bpy.data.lights.new("SEM_Detector_Top", type="AREA")
    l_top_d.energy = 68.0
    l_top_d.size = 5.5
    l_top_d.color = (1.0, 0.93, 0.80)
    l_top = bpy.data.objects.new("SEM_Detector_Top", l_top_d)
    aim_camera_at(l_top, (0.0, -5.2, 2.6), (0.0, 0.0, 0.65))
    scene.collection.objects.link(l_top)

    l_rim_d = bpy.data.lights.new("SEM_Grazing_Rim", type="AREA")
    l_rim_d.energy = 38.0
    l_rim_d.size = 3.2
    l_rim_d.color = (0.72, 0.92, 1.0)
    l_rim = bpy.data.objects.new("SEM_Grazing_Rim", l_rim_d)
    aim_camera_at(l_rim, (-3.2, -2.5, -1.5), (0.0, 0.0, 0.3))
    scene.collection.objects.link(l_rim)

    cam_d = bpy.data.cameras.new("SEMCam")
    cam_d.lens = 54.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 5.6
    cam = bpy.data.objects.new("SEMCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {"scene": scene, "cam": cam, "cam_d": cam_d, "troch_L": troch_L, "troch_R": troch_R}


def update_S02B(ctx, f):
    t = f / 30.0
    u = smoothstep(6.367, 8.800, t)
    sweep_angle = math.radians(-16.0 + 32.0 * u)
    ctx["troch_L"].rotation_euler = (0.0, +sweep_angle, 0.0)
    ctx["troch_R"].rotation_euler = (0.0, -sweep_angle, 0.0)

    # 54mm SEM lens frames the complete catapult anatomy (cyan resilin + striated muscles + tendons) -> pushes into meshing teeth!
    cam_pos = (0.0, lerp(-6.65, -4.15, u), lerp(0.75, 0.22, u))
    target = (0.0, 0.0, lerp(0.55, 0.10, u))
    aim_camera_at(ctx["cam"], cam_pos, target)
    ctx["cam_d"].dof.focus_distance = (mathutils.Vector(cam_pos) - mathutils.Vector(target)).length


def build_scene_S03_street(res_x, res_y, samples):
    """
    S03 (f 264..451, 8.80s..15.07s):
    Grounded CarbonFrameBike + photographed Georgian brick lane + 1.00-meter parabolic arc!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles(scene, res_x, res_y, samples, exposure=0.18)
    setup_hdri_world(scene, f"{ASSET_DIR}/hdr/quarry_01_1k.hdr", strength=1.08, rot_z=0.55)

    bpy.ops.import_scene.gltf(filepath=f"{ASSET_DIR}/glb/CarbonFrameBike_clean.glb")
    # Remove ALL AR shadow quads AND invisible bounding Icosphere helpers first!
    for o in list(bpy.data.objects):
        nl = o.name.lower()
        if "shadowquad" in nl or nl.startswith("icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)

    bike_root = bpy.data.objects.new("Bike_Root", None)
    scene.collection.objects.link(bike_root)

    mat_carbon = bpy.data.materials.new("Carbon_Weave")
    mat_carbon.use_nodes = True
    bsdf_c = mat_carbon.node_tree.nodes["Principled BSDF"]
    bsdf_c.inputs["Base Color"].default_value = (0.032, 0.040, 0.048, 1.0)
    bsdf_c.inputs["Metallic"].default_value = 0.25
    bsdf_c.inputs["Roughness"].default_value = 0.28
    bsdf_c.inputs["Coat Weight"].default_value = 0.85
    bsdf_c.inputs["Coat Roughness"].default_value = 0.08

    mat_rubber = bpy.data.materials.new("Tire_Rubber")
    mat_rubber.use_nodes = True
    bsdf_t = mat_rubber.node_tree.nodes["Principled BSDF"]
    bsdf_t.inputs["Base Color"].default_value = (0.020, 0.020, 0.022, 1.0)
    bsdf_t.inputs["Roughness"].default_value = 0.68

    mat_chrome = bpy.data.materials.new("Bike_Chrome")
    mat_chrome.use_nodes = True
    bsdf_m = mat_chrome.node_tree.nodes["Principled BSDF"]
    bsdf_m.inputs["Base Color"].default_value = (0.78, 0.80, 0.83, 1.0)
    bsdf_m.inputs["Metallic"].default_value = 1.0
    bsdf_m.inputs["Roughness"].default_value = 0.16

    for o in list(bpy.data.objects):
        if o != bike_root and o.parent is None:
            o.parent = bike_root
    for o in bpy.data.objects:
        if o.type == "MESH":
            nm = o.name.lower()
            o.data.materials.clear()
            if "schlauch" in nm or "tire" in nm:
                o.data.materials.append(mat_rubber)
            elif "shape_6" in nm or "icosphere" in nm:
                o.data.materials.append(mat_chrome)
            else:
                o.data.materials.append(mat_carbon)

    bike_root.scale = (0.82, 0.82, 0.82)
    bike_root.location = (0.06, 0.36, 0.0)
    bpy.context.view_layer.update()
    # Exact ground-plane tire contact alignment!
    min_z = min(
        (o.matrix_world @ mathutils.Vector(c)).z
        for o in bpy.data.objects
        if o.type == "MESH"
        for c in o.bound_box
    )
    bike_root.location.z = -min_z
    bpy.context.view_layer.update()

    # Georgian Brick Wall + Upper Limestone Window Sill
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0.0, 0.82, 2.2), rotation=(math.pi * 0.5, 0.0, 0.0))
    wall = bpy.context.active_object
    wall.data.materials.append(build_brick_material())

    mat_stone = bpy.data.materials.new("Limestone_Sill")
    mat_stone.use_nodes = True
    mat_stone.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.72, 0.68, 0.60, 1.0)
    mat_stone.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.68
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.77, 1.88))
    sill = bpy.context.active_object
    sill.scale = (2.6, 0.12, 0.09)
    sill.data.materials.append(mat_stone)

    # Damp Cambridge Stone Pavement (properly wired Object coordinates!)
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0.0, 0.0, 0.0))
    road = bpy.context.active_object
    mat_road = bpy.data.materials.new("Cobble_Pavement")
    mat_road.use_nodes = True
    nt = mat_road.node_tree
    bsdf_rd = nt.nodes["Principled BSDF"]
    coord_rd = nt.nodes.new("ShaderNodeTexCoord")
    vor_rd = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rd.inputs["Scale"].default_value = 16.0
    vor_rd.inputs["Randomness"].default_value = 0.35
    nt.links.new(coord_rd.outputs["Object"], vor_rd.inputs["Vector"])

    ramp_rd = nt.nodes.new("ShaderNodeValToRGB")
    ramp_rd.color_ramp.elements[0].position = 0.0
    ramp_rd.color_ramp.elements[0].color = (0.045, 0.048, 0.052, 1.0)
    ramp_rd.color_ramp.elements[1].position = 0.35
    ramp_rd.color_ramp.elements[1].color = (0.11, 0.105, 0.10, 1.0)
    nt.links.new(vor_rd.outputs["Distance"], ramp_rd.inputs["Fac"])
    nt.links.new(ramp_rd.outputs["Color"], bsdf_rd.inputs["Base Color"])

    bump_rd = nt.nodes.new("ShaderNodeBump")
    bump_rd.inputs["Strength"].default_value = 0.45
    bump_rd.inputs["Distance"].default_value = 0.012
    nt.links.new(vor_rd.outputs["Distance"], bump_rd.inputs["Height"])
    nt.links.new(bump_rd.outputs["Normal"], bsdf_rd.inputs["Normal"])
    bsdf_rd.inputs["Roughness"].default_value = 0.28
    bsdf_rd.inputs["Coat Weight"].default_value = 0.45
    road.data.materials.append(mat_road)

    # Foreground Potted Plant on the left (`x = -0.52m`)
    bpy.ops.import_scene.gltf(filepath=f"{ASSET_DIR}/glb/DiffuseTransmissionPlant.glb")
    pot_root = bpy.data.objects.new("Street_Plant", None)
    scene.collection.objects.link(pot_root)
    for o in list(bpy.data.objects):
        if "firefly" in o.name.lower():
            bpy.data.objects.remove(o, do_unlink=True)
        elif o not in (bike_root, wall, sill, road, pot_root) and o.parent is None:
            o.parent = pot_root
    pot_root.scale = (0.68, 0.68, 0.68)
    pot_root.location = (-0.54, -0.08, 0.0)

    nymph = assemble_nymph_rig(scene)

    curve_data = bpy.data.curves.new("JumpArcCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0065
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("POLY")
    n_arc = 48
    spline.points.add(n_arc - 1)
    x0, y0, z0 = -0.48, -0.06, 0.52
    x1, y1, z1 = +0.52, -0.02, 0.54
    for i in range(n_arc):
        s = i / (n_arc - 1)
        px = lerp(x0, x1, s)
        py = lerp(y0, y1, s)
        pz = lerp(z0, z1, s) + 0.52 * 4.0 * s * (1.0 - s)
        spline.points[i].co = (px, py, pz, 1.0)
    arc_obj = bpy.data.objects.new("JumpArcObj", curve_data)
    mat_arc = bpy.data.materials.new("Mat_Golden_Arc")
    mat_arc.use_nodes = True
    bsdf_a = mat_arc.node_tree.nodes["Principled BSDF"]
    bsdf_a.inputs["Base Color"].default_value = (1.0, 0.78, 0.22, 1.0)
    bsdf_a.inputs["Emission Color"].default_value = (1.0, 0.72, 0.16, 1.0)
    bsdf_a.inputs["Emission Strength"].default_value = 2.8
    arc_obj.data.materials.append(mat_arc)
    scene.collection.objects.link(arc_obj)

    sun_d = bpy.data.lights.new("StreetSun", type="SUN")
    sun_d.energy = 3.2
    sun_d.color = (1.0, 0.92, 0.78)
    sun_d.angle = math.radians(2.8)
    sun = bpy.data.objects.new("StreetSun", sun_d)
    sun.rotation_euler = (math.radians(52.0), math.radians(15.0), math.radians(-35.0))
    scene.collection.objects.link(sun)

    cam_d = bpy.data.cameras.new("StreetCam")
    cam_d.lens = 46.0
    cam_d.clip_start = 0.005
    cam_d.clip_end = 50.0
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("StreetCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "nymph": nymph,
        "arc_data": curve_data,
        "arc_obj": arc_obj,
        "p0": (x0, y0, z0),
        "p1": (x1, y1, z1),
    }


def update_S03(ctx, f):
    t = f / 30.0
    x0, y0, z0 = ctx["p0"]
    x1, y1, z1 = ctx["p1"]
    rig = ctx["nymph"]["rig"]
    hl = ctx["nymph"]["hind_L"]
    hr = ctx["nymph"]["hind_R"]

    pullback = smoothstep(8.95, 11.45, t)
    jump_u = smoothstep(11.45, 14.75, t)

    px = lerp(x0, x1, jump_u)
    py = lerp(y0, y1, jump_u)
    pz = lerp(z0, z1, jump_u) + 0.52 * 4.0 * jump_u * (1.0 - jump_u)
    rig.location = (px, py, pz)

    sc = lerp(0.0055, 0.024, pullback)
    rig.scale = (sc, sc, sc)

    if t < 11.45:
        rig.rotation_euler = (0.18, 0.0, -math.pi * 0.5)
        cock = smoothstep(10.2, 11.40, t)
        hl.rotation_euler = (0.32 * cock, 0.0, 0.0)
        hr.rotation_euler = (0.32 * cock, 0.0, 0.0)
        ctx["arc_obj"].hide_render = True
    else:
        ctx["arc_obj"].hide_render = False
        ctx["arc_data"].bevel_factor_start = 0.0
        ctx["arc_data"].bevel_factor_end = jump_u
        dz_ds = (z1 - z0) + 0.52 * 4.0 * (1.0 - 2.0 * jump_u)
        pitch = math.atan2(dz_ds, (x1 - x0))
        rig.rotation_euler = (pitch, 0.0, -math.pi * 0.5)
        snap = smoothstep(11.45, 11.60, t)
        hl.rotation_euler = (lerp(0.32, -1.30, snap), 0.0, 0.0)
        hr.rotation_euler = (lerp(0.32, -1.30, snap), 0.0, 0.0)

    cam_pos = (
        lerp(x0 - 0.055, 0.02, pullback) + 0.06 * jump_u,
        lerp(y0 - 0.085, -2.45, pullback),
        lerp(z0 + 0.032, 0.86, pullback),
    )
    target = (
        lerp(x0, 0.02, pullback) + 0.10 * jump_u,
        lerp(y0, 0.25, pullback),
        lerp(z0 + 0.004, 0.68, pullback),
    )
    aim_camera_at(ctx["cam"], cam_pos, target)
    ctx["cam_d"].dof.focus_distance = (mathutils.Vector(cam_pos) - mathutils.Vector(target)).length
    ctx["cam_d"].dof.aperture_fstop = lerp(2.6, 4.2, pullback)


def render_frames_for_shot(shot_id, f_start, f_end, out_dir, res_x=540, res_y=960, samples=4):
    os.makedirs(out_dir, exist_ok=True)
    t_init = time.time()
    if shot_id == "S01":
        ctx = build_scene_macro_leaf(res_x, res_y, samples, with_spin_trail=False)
        updater = update_S01
    elif shot_id == "S02A":
        ctx = build_scene_S02A_watch(res_x, res_y, samples)
        updater = update_S02A
    elif shot_id == "S02B":
        ctx = build_scene_S02B_sem(res_x, res_y, samples)
        updater = update_S02B
    elif shot_id == "S03":
        ctx = build_scene_S03_street(res_x, res_y, samples)
        updater = update_S03
    elif shot_id == "S04":
        ctx = build_scene_macro_leaf(res_x, res_y, samples, with_spin_trail=True)
        updater = update_S04
    else:
        raise ValueError(f"Unknown shot_id: {shot_id}")

    print(f"[{shot_id}] Scene built in {time.time()-t_init:.2f}s | Rendering frames {f_start}..{f_end}", flush=True)
    scene = ctx["scene"]
    for f in range(f_start, f_end + 1):
        out_path = os.path.join(out_dir, f"frame_{f:04d}.png")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 4096:
            continue
        tf = time.time()
        updater(ctx, f)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        if (f - f_start) % 15 == 0 or f == f_end:
            print(f"  [{shot_id}] frame {f:04d}/{f_end:04d} -> {time.time()-tf:.2f}s", flush=True)


def run_lookdev_stills():
    os.makedirs(LOOKDEV_DIR, exist_ok=True)
    stills = [
        ("S01", 24, "v2_01_S01_macro_nymph_f0024.png"),
        ("S01", 108, "v2_02_S01_hindleg_pushin_f0108.png"),
        ("S02A", 150, "v2_03_S02A_swiss_watch_f0150.png"),
        ("S02B", 225, "v2_04_S02B_sem_trochanter_gears_f0225.png"),
        ("S03", 385, "v2_05_S03_street_bike_1m_leap_f0385.png"),
        ("S04", 508, "v2_06_S04_yaw_spin_fail_f0508.png"),
    ]
    for shot_id, frame_idx, fname in stills:
        t0 = time.time()
        if shot_id == "S01":
            ctx = build_scene_macro_leaf(540, 960, 4, with_spin_trail=False)
            update_S01(ctx, frame_idx)
        elif shot_id == "S02A":
            ctx = build_scene_S02A_watch(540, 960, 4)
            update_S02A(ctx, frame_idx)
        elif shot_id == "S02B":
            ctx = build_scene_S02B_sem(540, 960, 4)
            update_S02B(ctx, frame_idx)
        elif shot_id == "S03":
            ctx = build_scene_S03_street(540, 960, 4)
            update_S03(ctx, frame_idx)
        elif shot_id == "S04":
            ctx = build_scene_macro_leaf(540, 960, 4, with_spin_trail=True)
            update_S04(ctx, frame_idx)

        out_p = os.path.join(LOOKDEV_DIR, fname)
        ctx["scene"].render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[LOOKDEV_V2] {fname} rendered in {time.time()-t0:.2f}s -> {out_p}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], required=True)
    ap.add_argument("--shot", type=str, default="S01")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=0)
    ap.add_argument("--res-x", type=int, default=540)
    ap.add_argument("--res-y", type=int, default=960)
    ap.add_argument("--samples", type=int, default=4)
    args = ap.parse_args()

    if args.mode == "lookdev":
        run_lookdev_stills()
    else:
        render_frames_for_shot(args.shot, args.start, args.end, FRAME_OUT_DIR, args.res_x, args.res_y, args.samples)
