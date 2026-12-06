#!/usr/bin/env python3
"""
Monarch V17.0 ("Autonomous Ultra Monarch") — Headless Blender 4.5 LTS (`CYCLES` + `OIDN`) Engine
================================================================================================
Kinetic 8-Shot Director's Cut Pilot (552 frames @ 30.00 fps = 18.400s exact, avg shot = 2.30s):
  - S01A (f 000..068, 0.00s..2.27s): Cold-open in-motion orbital glide through 3D golden bokeh pollen
                                     motes onto breathing 4.2mm Issus nymph w/ SecondOrderDynamics lag
  - S01B (f 069..141, 2.30s..4.70s): Zack-D Infinite Macro Dive accelerating straight between cocked
                                     spined hindlegs into the 0.3mm coxa-trochanter cuticle seam!
  - S02A (f 142..192, 4.73s..6.40s): Whip-zoom emergence onto 18k-gold 28,800 vph Swiss horological
                                     escapement, synthetic ruby jewels, and Geneva-striped mainplate
  - S02B (f 193..263, 6.43s..8.77s): Optical match-cut to False-Color SEM cutaway w/ C1 bullet-time
                                     speed-ramp on meshing 25um chitin teeth & compressing cyan resilin!
  - S03A (f 264..324, 8.80s..10.80s): Grounded Cambridge lane macro perch cocking & pre-launch tension
                                     with CarbonFrameBike towering in f/2.4 background bokeh
  - S03B (f 325..396, 10.83s..13.20s): 400G Detonation (f=332) + Newton-3rd-law leaf recoil + ballistic
                                     dewdrop scatter + velocity-FOV FPV whip-chase past bike spokes!
  - S03C (f 397..478, 13.23s..15.93s): Wide architectural hero 1.00m (238x) parabolic arc apex & crisp
                                     tarsal touchdown at f=452 w/ SecondOrderDynamics camera settle
  - S04  (f 479..551, 15.97s..18.37s): Asymmetric 2.4ms gearless misfire (f=496) -> asymmetric leaf
                                     twist + Dutch-angle trauma + 86 rev/s slow-mo corkscrew yaw tumble!
"""
import argparse
import math
import os
import subprocess
import sys
import time
import bpy
import mathutils

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))

from monarch_blender_v16.biomech_physics import (
    create_macro_pollen_motes,
    damped_recoil_spring,
    eval_ballistic_droplet,
    smoothstep,
    speed_ramp_progress,
    update_macro_pollen_motes,
)
from monarch_blender_v16.cinema_camera_rig import (
    SecondOrderDynamics,
    aim_camera_with_shake,
    bake_shot_fcurves_and_render,
)
from monarch_blender_v16.retention_compositor import setup_blender45_optical_compositor

MESH_DIR = "/tmp/v16_pilot_build/meshes"
from monarch_blender_v16.asset_paths import assets_root
ASSET_DIR = str(assets_root())   # repo assets/ first, /tmp legacy fallback
FRAME_OUT_DIR = "/tmp/v17_pilot_build/frames_3d"
LOOKDEV_DIR = "/tmp/v17_pilot_build/lookdev"


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ensure_organic_meshes():
    req = os.path.join(MESH_DIR, "nymph_body_v16.ply")
    if os.path.exists(req):
        return
    print("[V17] Generating watertight organic SDF & curved SEM meshes...")
    gen_script = os.path.join(REPO_ROOT, "projects/planthopper-gears-v16-pilot/build_organic_assets_v16.py")
    subprocess.run([sys.executable, gen_script], check=True)


def configure_cycles_v17(scene, res_x=540, res_y=960, samples=4, exposure=0.18, glare_strength=0.25):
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
    scene.cycles.adaptive_threshold = 0.065
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"

    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.use_fast_gi = True
    scene.cycles.sample_clamp_direct = 8.5
    scene.cycles.sample_clamp_indirect = 3.2
    scene.cycles.blur_glossy = 0.32

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = exposure

    # Blender 4.5 32-bit linear optical halation + subtle radial lens dispersion
    setup_blender45_optical_compositor(
        scene,
        glare_threshold=1.18,
        glare_strength=glare_strength,
        glare_size=0.52,
        lens_distortion=-0.005,
        chromatic_dispersion=0.006,
    )


def setup_hdri_world(scene, hdr_path, strength=1.0, rot_z=0.0, bg_override_color=None):
    world = bpy.data.worlds.new("WorldV17")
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


def aim_light_at(light_obj, pos, target):
    light_obj.location = mathutils.Vector(pos)
    direction = mathutils.Vector(target) - light_obj.location
    light_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


# ==============================================================================
# ZERO-RAY-EXPLOSION PHOTOREALISTIC SHADERS
# ==============================================================================

def build_chitin_cuticle_material(name="Mat_Issus_Chitin", dark_joints=False):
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
    bsdf.inputs["Coat Weight"].default_value = 0.88
    bsdf.inputs["Coat Roughness"].default_value = 0.11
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
        elems[0].color = (0.042, 0.022, 0.008, 1.0)
        elems[1].position = 0.86
        elems[1].color = (0.39, 0.25, 0.068, 1.0)
        em = ramp.color_ramp.elements.new(0.64)
        em.color = (0.19, 0.115, 0.032, 1.0)
    else:
        elems[0].position = 0.45
        elems[0].color = (0.055, 0.032, 0.010, 1.0)
        elems[1].position = 0.88
        elems[1].color = (0.50, 0.34, 0.088, 1.0)
        em = ramp.color_ramp.elements.new(0.65)
        em.color = (0.22, 0.148, 0.042, 1.0)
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
    rough_ramp.color_ramp.elements[0].color = (0.17, 0.17, 0.17, 1.0)
    rough_ramp.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1.0)
    nt.links.new(noise_macro.outputs["Fac"], rough_ramp.inputs["Fac"])
    nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    vor_pore = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_pore.inputs["Scale"].default_value = 85.0
    nt.links.new(coord.outputs["Object"], vor_pore.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.13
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
    bsdf.inputs["Base Color"].default_value = (0.12, 0.014, 0.016, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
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
        bsdf.inputs["Base Color"].default_value = (0.86, 0.91, 0.97, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.22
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
    bsdf.inputs["Roughness"].default_value = 0.004
    bsdf.inputs["IOR"].default_value = 1.333
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Coat Weight"].default_value = 0.45
    return mat


def build_botanical_leaf_material(name="Mat_Hero_Botanical_Leaf"):
    mat_leaf = bpy.data.materials.new(name)
    mat_leaf.use_nodes = True
    nt_l = mat_leaf.node_tree
    bsdf_l = nt_l.nodes["Principled BSDF"]
    bsdf_l.subsurface_method = "BURLEY"
    bsdf_l.inputs["Subsurface Weight"].default_value = 0.48
    bsdf_l.inputs["Subsurface Radius"].default_value = (0.36, 0.90, 0.12)
    bsdf_l.inputs["Subsurface Scale"].default_value = 0.026
    bsdf_l.inputs["Roughness"].default_value = 0.26
    bsdf_l.inputs["Coat Weight"].default_value = 0.58
    bsdf_l.inputs["Coat Roughness"].default_value = 0.15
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
    ramp_l.color_ramp.elements[0].color = (0.030, 0.095, 0.022, 1.0)
    ramp_l.color_ramp.elements[1].position = 0.92
    ramp_l.color_ramp.elements[1].color = (0.105, 0.225, 0.045, 1.0)
    nt_l.links.new(wave_v.outputs["Fac"], ramp_l.inputs["Fac"])
    nt_l.links.new(ramp_l.outputs["Color"], bsdf_l.inputs["Base Color"])
    bump_l = nt_l.nodes.new("ShaderNodeBump")
    bump_l.inputs["Strength"].default_value = 0.22
    bump_l.inputs["Distance"].default_value = 0.015
    nt_l.links.new(wave_v.outputs["Fac"], bump_l.inputs["Height"])
    nt_l.links.new(bump_l.outputs["Normal"], bsdf_l.inputs["Normal"])
    return mat_leaf


def build_sem_shader(name, core_rgb, mid_rgb, rim_rgb, emit_strength=0.35, pit_scale=65.0):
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

    return {"rig": rig, "body": body, "ant": ant, "wax": wax, "hind_L": hind_L, "hind_R": hind_R}


# ==============================================================================
# SCENE 1: MACRO LEAF ARENA (S01A, S01B, S04) — WITH 3D BOKEH POLLEN & LEAF RECOIL
# ==============================================================================

def build_scene_macro_leaf(res_x, res_y, samples, with_spin_trail=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.22, glare_strength=0.24)
    setup_hdri_world(scene, f"{ASSET_DIR}/hdr/spruit_sunrise_1k.hdr", strength=1.08, rot_z=1.85)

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

    # Elastic Leaf Perch Pivot Empty (for Newton's 3rd Law recoil & living wind sway!)
    leaf_pivot = bpy.data.objects.new("Leaf_Recoil_Pivot", None)
    leaf_pivot.location = (0.0, -4.5, -0.49)
    scene.collection.objects.link(leaf_pivot)

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=64, y_subdivisions=64, size=20.0, location=(0.0, 4.0, 0.0))
    perch = bpy.context.active_object
    perch.name = "Hero_Leaf_Perch"
    for v in perch.data.vertices:
        x, y = v.co.x, v.co.y - 4.0
        arch = -0.020 * (x * x) - 0.009 * ((y + 0.5) ** 2) + 0.045 * math.exp(-abs(x) * 1.8)
        serr = 0.014 * math.sin(x * 2.5) * math.cos(y * 2.2)
        v.co.z += arch + serr
    for p in perch.data.polygons:
        p.use_smooth = True
    perch.data.materials.append(build_botanical_leaf_material())
    perch.parent = leaf_pivot

    mat_dew = build_dewdrop_material()
    dew_objs = []
    dew_specs = [
        ((-1.85, 1.85, -0.37), 0.34, (-1.2, 0.8, 2.4)),
        ((2.10, 1.15, -0.40), 0.26, (1.4, 0.6, 2.8)),
        ((-2.65, -1.40, -0.46), 0.42, (-0.9, -1.1, 1.9)),
        ((1.65, -2.25, -0.45), 0.22, (1.1, -0.9, 3.1)),
        ((0.85, 2.55, -0.43), 0.17, (0.5, 1.3, 3.4)),
    ]
    for idx, (dpos, dr, dvel) in enumerate(dew_specs):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=dr, location=dpos)
        dw = bpy.context.active_object
        dw.name = f"Dewdrop_{idx}"
        dw.scale = (1.0, 1.0, 0.72)
        for p in dw.data.polygons:
            p.use_smooth = True
        dw.data.materials.append(mat_dew)
        dew_objs.append({"obj": dw, "base": dpos, "vel": dvel})

    # 3D Floating Golden-Hour Pollen Motes (real optical Cycles bokeh + dive speed streaks!)
    motes = create_macro_pollen_motes(
        scene,
        count=28,
        bounds=((-7.8, 7.8), (-6.5, 9.5), (-0.1, 4.8)),
        radius_range=(0.018, 0.048),
        seed=1704 if not with_spin_trail else 1799,
        warm_gold=(1.0, 0.84, 0.42),
        emit_strength=2.35,
    )

    nymph = assemble_nymph_rig(scene)
    nymph["rig"].location = (0.0, 0.0, 0.0)

    spin_curve_data = None
    spin_curve_obj = None
    if with_spin_trail:
        spin_curve_data = bpy.data.curves.new("YawCorkscrew", type="CURVE")
        spin_curve_data.dimensions = "3D"
        spin_curve_data.bevel_depth = 0.034
        spin_curve_data.bevel_resolution = 3
        spin_curve_data.use_fill_caps = True
        sp = spin_curve_data.splines.new("POLY")
        n_pts = 64
        sp.points.add(n_pts - 1)
        for i in range(n_pts):
            s = i / (n_pts - 1)
            px = 2.75 * (s ** 1.15) + 0.32 * math.cos(s * 18.0) * s
            py = 3.05 * s + 0.32 * math.sin(s * 18.0) * s
            pz = 2.45 * s - 1.65 * (s ** 2)
            sp.points[i].co = (px, py, pz, 1.0)
        spin_curve_obj = bpy.data.objects.new("YawCorkscrewObj", spin_curve_data)
        mat_err = bpy.data.materials.new("Mat_Yaw_Trail")
        mat_err.use_nodes = True
        bsdf_e = mat_err.node_tree.nodes["Principled BSDF"]
        bsdf_e.inputs["Base Color"].default_value = (1.0, 0.28, 0.12, 1.0)
        bsdf_e.inputs["Emission Color"].default_value = (1.0, 0.24, 0.08, 1.0)
        bsdf_e.inputs["Emission Strength"].default_value = 3.2
        spin_curve_obj.data.materials.append(mat_err)
        scene.collection.objects.link(spin_curve_obj)

    sun_d = bpy.data.lights.new("MorningSun", type="SUN")
    sun_d.energy = 3.8
    sun_d.color = (1.0, 0.90, 0.72)
    sun_d.angle = math.radians(4.0)
    sun = bpy.data.objects.new("MorningSun", sun_d)
    sun.rotation_euler = (math.radians(58.0), math.radians(-18.0), math.radians(142.0))
    scene.collection.objects.link(sun)

    fill_d = bpy.data.lights.new("MacroSoftDiffuser", type="AREA")
    fill_d.energy = 28.0
    fill_d.size = 7.0
    fill_d.color = (0.85, 0.94, 1.0)
    fill = bpy.data.objects.new("MacroSoftDiffuser", fill_d)
    aim_light_at(fill, (-4.5, 6.2, 4.2), (0.0, 0.0, 0.2))
    scene.collection.objects.link(fill)

    rim_d = bpy.data.lights.new("GoldenBackRim", type="AREA")
    rim_d.energy = 34.0
    rim_d.size = 4.5
    rim_d.color = (1.0, 0.82, 0.50)
    rim = bpy.data.objects.new("GoldenBackRim", rim_d)
    aim_light_at(rim, (4.8, -5.2, 2.8), (0.0, 0.0, 0.1))
    scene.collection.objects.link(rim)

    cam_d = bpy.data.cameras.new("MacroCam")
    cam_d.lens = 75.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.05
    cam_d.clip_end = 400.0
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("MacroCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    anim_objs = [
        nymph["rig"],
        nymph["ant"],
        nymph["wax"],
        nymph["hind_L"],
        nymph["hind_R"],
        leaf_pivot,
        *[d["obj"] for d in dew_objs],
        *[m["obj"] for m in motes],
    ]
    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "nymph": nymph,
        "leaf_pivot": leaf_pivot,
        "dew": dew_objs,
        "motes": motes,
        "spin_curve_data": spin_curve_data,
        "spin_curve_obj": spin_curve_obj,
        "anim_objs": anim_objs,
        "prev_eul": None,
    }


def update_S01A(ctx, f):
    """
    S01A (f 000..068, 0.00s..2.27s): 'Inside this tiny insect's back legs'
    Starts IN MOTION (zero static frame 0!), gliding past glowing foreground bokeh pollen
    motes in a sweeping low-to-hero orbital arc around the living, breathing 4.2mm nymph!
    """
    t = f / 30.0
    u = max(0.0, min(1.0, f / 68.0))
    # Smooth kinetic curve with non-zero initial velocity (0.45*u + 0.55*smoothstep)
    k = 0.42 * u + 0.58 * smoothstep(0.0, 1.0, u)

    sway = 0.012 * math.sin(t * 2.1)
    ctx["leaf_pivot"].rotation_euler = (sway, 0.008 * math.cos(t * 1.7), 0.0)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, 0.0, 4.5 * sway + 0.016 * math.sin(t * 5.4))
    rig.rotation_euler = (sway + 0.02 * math.sin(t * 2.6), 0.0, -0.36 + 0.06 * math.sin(t * 1.5))
    # Secondary appendage lag on antennae & wax filaments
    ctx["nymph"]["ant"].rotation_euler = (0.07 * math.sin(t * 9.5 - 0.5), 0.0, 0.04 * math.cos(t * 7.8))
    ctx["nymph"]["wax"].rotation_euler = (0.03 * math.sin(t * 4.2 - 0.8), 0.0, 0.02 * math.cos(t * 3.6))
    ctx["nymph"]["hind_L"].rotation_euler = (0.04 * smoothstep(1.2, 2.2, t), 0.0, 0.0)
    ctx["nymph"]["hind_R"].rotation_euler = (0.04 * smoothstep(1.2, 2.2, t), 0.0, 0.0)

    update_macro_pollen_motes(ctx["motes"], t)
    for d in ctx["dew"]:
        pos, sc = eval_ballistic_droplet(d["base"], d["vel"], t, t_launch=999.0)
        d["obj"].location = pos
        d["obj"].scale = sc

    # Dynamic sweeping orbital glide: full 4.2mm nymph (eyes + antennae -> white wax tuft) framed heroically!
    angle = lerp(-0.88, -0.46, k)
    radius = lerp(16.2, 13.4, k)
    cam_pos = (
        radius * math.sin(angle),
        radius * math.cos(angle),
        lerp(2.85, 3.85, k),
    )
    target = (lerp(-0.18, -0.32, k), lerp(0.05, -0.08, k), lerp(0.14, 0.18, k))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.022 * math.sin(t * 1.6), t=t, handheld_amp=0.0035, prev_euler=ctx["prev_eul"], seed=1.1
    )
    ctx["cam_d"].lens = lerp(65.0, 72.0, k)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.68


def update_S01B(ctx, f):
    """
    S01B (f 069..141, 2.30s..4.70s): '...are real interlocking gears.'
    Zack-D Infinite Macro Dive! Keeps the cocked spined metathoracic hindleg razor-sharp
    through f=69..132, then punches exponentially into the coxa-trochanter cuticle seam
    across the final 9 frames (f=133..141) for a seamless whip-zoom transition into S02A!
    """
    t = f / 30.0
    local_u = max(0.0, min(1.0, (f - 69.0) / 72.0))
    cock = smoothstep(2.35, 3.85, t)
    dive = smoothstep(4.25, 4.70, t) ** 2.1

    sway = 0.008 * math.sin(t * 2.1)
    ctx["leaf_pivot"].rotation_euler = (sway, 0.0, 0.0)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, 0.0, 4.5 * sway - 0.04 * cock)
    rig.rotation_euler = (-0.04 * cock, 0.0, -0.28)
    ctx["nymph"]["ant"].rotation_euler = (0.06 * math.sin(t * 11.0), 0.0, 0.03 * math.cos(t * 8.5))
    ctx["nymph"]["hind_L"].rotation_euler = (0.26 * cock, 0.0, 0.0)
    ctx["nymph"]["hind_R"].rotation_euler = (0.26 * cock, 0.0, 0.0)

    update_macro_pollen_motes(ctx["motes"], t)

    # Crisp macro push onto the near cocked hindleg (-0.38, 0.18, -0.12), then final 0.45s whip-dive!
    push_u = smoothstep(0.0, 0.86, local_u)
    setup_pos = (
        lerp(-7.8, -4.6, push_u),
        lerp(8.4, 4.8, push_u),
        lerp(2.65, 1.15, push_u),
    )
    seam_pos = (-1.15, 1.05, 0.02)
    cam_pos = (
        lerp(setup_pos[0], seam_pos[0], dive),
        lerp(setup_pos[1], seam_pos[1], dive),
        lerp(setup_pos[2], seam_pos[2], dive),
    )
    # Focus directly on the near spined femur/trochanter surface so chitin bristles stay tack-sharp!
    target = (
        lerp(-0.35, -0.30, push_u),
        lerp(-0.10, -0.18, push_u),
        lerp(-0.04, -0.15, push_u),
    )
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"],
        cam_pos,
        target,
        roll=0.07 * dive,
        t=t,
        handheld_amp=0.0032,
        trauma=0.30 * dive,
        prev_euler=ctx["prev_eul"],
        seed=2.3,
    )
    ctx["cam_d"].lens = lerp(74.0, 44.0, dive)
    ctx["cam_d"].dof.focus_distance = max(0.55, dist - 0.35 * (1.0 - dive))
    # Compensate f-stop as magnification increases so the hero hindleg stays razor-sharp!
    ctx["cam_d"].dof.aperture_fstop = lerp(0.68, 0.95, push_u)


def update_S04(ctx, f):
    """
    S04 (f 479..551, 15.97s..18.37s): 'Without those gears, watch what goes wrong.'
    f 479..495: Tense crouch coil on the leaf.
    f 496 (16.53s): Asymmetric 2.4ms gearless misfire! Left leg fires while Right leg slips late ->
      - Leaf twists & recoils asymmetrically (pitch + roll spring!)
      - Dewdrops shatter sideways in parabolic arcs!
      - Camera takes quadratic trauma jolt + 8-deg Dutch roll!
      - Nymph erupts into an 86 rev/s chaotic lateral corkscrew yaw tumble in slow-motion!
    """
    t = f / 30.0
    t_fire = 496.0 / 30.0  # 16.533s exact

    rig = ctx["nymph"]["rig"]
    hl = ctx["nymph"]["hind_L"]
    hr = ctx["nymph"]["hind_R"]

    # Asymmetric leaf recoil + twist upon misfire!
    recoil_pitch = damped_recoil_spring(t, t_fire, amplitude=0.055, freq_hz=7.2, zeta=0.22)
    recoil_roll = damped_recoil_spring(t, t_fire, amplitude=0.075, freq_hz=9.4, zeta=0.20)
    ctx["leaf_pivot"].rotation_euler = (recoil_pitch, -recoil_roll, 0.0)

    for d in ctx["dew"]:
        pos, sc = eval_ballistic_droplet(d["base"], d["vel"], t, t_launch=t_fire, gravity=7.5)
        d["obj"].location = pos
        d["obj"].scale = sc

    wind_imp = (0.35 * max(0.0, t - t_fire), 0.25 * max(0.0, t - t_fire), 0.0)
    update_macro_pollen_motes(ctx["motes"], t, wind_impulse=wind_imp)

    if t < t_fire:
        crouch = smoothstep(15.97, t_fire - 0.03, t)
        rig.location = (0.0, 0.0, -0.10 * crouch)
        rig.rotation_euler = (-0.08 * crouch, 0.0, -0.22)
        hl.rotation_euler = (0.30 * crouch, 0.0, 0.0)
        hr.rotation_euler = (0.30 * crouch, 0.0, 0.0)
        if ctx["spin_curve_obj"]:
            ctx["spin_curve_obj"].hide_render = True
        trauma = 0.0
        dutch = 0.0
    else:
        fly_t = t - t_fire
        # Bullet-time slow-motion progression so every chaotic yaw rotation reads clearly!
        raw_u = min(1.0, fly_t / 1.84)
        s = speed_ramp_progress(raw_u, slow_start=0.08, slow_end=0.65, slow_factor=0.38)

        snap_L = smoothstep(0.0, 0.06, fly_t)
        snap_R = smoothstep(0.16, 0.34, fly_t)  # Late asymmetric misfire!
        hl.rotation_euler = (lerp(0.30, -1.38, snap_L), 0.0, -0.24 * snap_L)
        hr.rotation_euler = (lerp(0.30, -0.78, snap_R), 0.0, +0.18 * snap_R)

        px = 2.75 * (s ** 1.15)
        py = 3.05 * s
        pz = 2.45 * s - 1.65 * (s ** 2)
        rig.location = (px, py, pz)

        yaw = -0.22 - 17.5 * (s ** 1.06)
        roll = 2.9 * math.sin(s * 8.2)
        pitch = 0.78 * math.sin(s * 5.6)
        rig.rotation_euler = (pitch, roll, yaw)

        if ctx["spin_curve_obj"]:
            ctx["spin_curve_obj"].hide_render = False
            ctx["spin_curve_data"].bevel_factor_start = 0.0
            ctx["spin_curve_data"].bevel_factor_end = s

        trauma = 0.78 * math.exp(-fly_t * 3.8)
        dutch = -0.13 * smoothstep(0.0, 0.35, fly_t) * math.exp(-fly_t * 0.55)

    npos = rig.location
    push_in = smoothstep(15.97, t_fire, t)
    cam_pos = (
        lerp(-10.4, -8.8, push_in) + 0.52 * npos.x,
        lerp(13.4, 11.4, push_in) + 0.62 * npos.y,
        lerp(5.6, 4.7, push_in) + 0.48 * npos.z,
    )
    target = (npos.x * 0.75, npos.y * 0.75, npos.z * 0.75 - 0.05)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=dutch, t=t, handheld_amp=0.0040, trauma=trauma, prev_euler=ctx["prev_eul"], seed=8.4
    )
    ctx["cam_d"].lens = lerp(72.0, 62.0, smoothstep(t_fire, 18.2, t))
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.82


# ==============================================================================
# SCENE 2A: SWISS HOROLOGICAL ESCAPEMENT (S02A, f 142..192)
# ==============================================================================

def build_scene_S02A_watch(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.18, glare_strength=0.26)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.65,
        rot_z=2.75,
        bg_override_color=(0.008, 0.010, 0.016),
    )

    mat_gold = bpy.data.materials.new("Horology_18k_Gold")
    mat_gold.use_nodes = True
    nt_g = mat_gold.node_tree
    bsdf_g = nt_g.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.98, 0.70, 0.20, 1.0)
    bsdf_g.inputs["Metallic"].default_value = 0.94
    bsdf_g.inputs["Roughness"].default_value = 0.21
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
    bsdf_s.inputs["Base Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bsdf_s.inputs["Metallic"].default_value = 0.88
    bsdf_s.inputs["Roughness"].default_value = 0.30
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
    bsdf_b.inputs["Base Color"].default_value = (0.06, 0.24, 0.72, 1.0)
    bsdf_b.inputs["Metallic"].default_value = 1.0
    bsdf_b.inputs["Roughness"].default_value = 0.11

    mat_ruby = bpy.data.materials.new("Horology_Ruby_Jewel")
    mat_ruby.use_nodes = True
    bsdf_r = mat_ruby.node_tree.nodes["Principled BSDF"]
    bsdf_r.inputs["Base Color"].default_value = (0.88, 0.02, 0.12, 1.0)
    bsdf_r.inputs["Roughness"].default_value = 0.03
    bsdf_r.inputs["IOR"].default_value = 1.77
    bsdf_r.inputs["Transmission Weight"].default_value = 0.90
    bsdf_r.inputs["Emission Color"].default_value = (0.55, 0.01, 0.06, 1.0)
    bsdf_r.inputs["Emission Strength"].default_value = 0.42

    gear_L = import_ply_smooth(f"{MESH_DIR}/swiss_gear_L_v16.ply", "Swiss_Gear_L", shade_smooth=False)
    gear_L.location = (-0.975, 0.0, 0.0)
    gear_L.data.materials.append(mat_gold)

    gear_R = import_ply_smooth(f"{MESH_DIR}/swiss_gear_R_v16.ply", "Swiss_Gear_R", shade_smooth=False)
    gear_R.location = (+0.975, 0.0, 0.0)
    gear_R.data.materials.append(mat_gold)

    pinion_top = import_ply_smooth(f"{MESH_DIR}/swiss_pinion_top_v16.ply", "Swiss_Pinion_Top", shade_smooth=False)
    pinion_top.location = (0.0, -0.14, 1.32)
    pinion_top.data.materials.append(mat_steel)

    for cx, cz in ((-0.975, 0.0), (+0.975, 0.0), (0.0, 1.32)):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=48, radius=0.19, depth=0.22, location=(cx, -0.02, cz), rotation=(math.pi * 0.5, 0.0, 0.0)
        )
        bpy.context.active_object.data.materials.append(mat_ruby)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=36, radius=0.085, depth=0.28, location=(cx, -0.04, cz), rotation=(math.pi * 0.5, 0.0, 0.0)
        )
        bpy.context.active_object.data.materials.append(mat_blued)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=96, radius=3.4, depth=0.25, location=(0.0, 0.36, 0.25), rotation=(math.pi * 0.5, 0.0, 0.0)
    )
    bpy.context.active_object.data.materials.append(mat_steel)

    gear_bg = import_ply_smooth(f"{MESH_DIR}/swiss_gear_L_v16.ply", "Swiss_Gear_BG", shade_smooth=False)
    gear_bg.location = (-1.45, 0.18, -1.35)
    gear_bg.scale = (0.85, 0.85, 0.85)
    gear_bg.data.materials.append(mat_gold)

    k_d = bpy.data.lights.new("WatchKey", type="AREA")
    k_d.energy = 105.0
    k_d.size = 6.5
    k_d.color = (1.0, 0.91, 0.74)
    k = bpy.data.objects.new("WatchKey", k_d)
    aim_light_at(k, (1.4, -5.8, 1.8), (0.0, 0.0, 0.2))
    scene.collection.objects.link(k)

    r_d = bpy.data.lights.new("WatchRim", type="AREA")
    r_d.energy = 55.0
    r_d.size = 5.0
    r_d.color = (0.78, 0.88, 1.0)
    r = bpy.data.objects.new("WatchRim", r_d)
    aim_light_at(r, (-2.6, -5.0, 1.4), (0.0, 0.0, 0.2))
    scene.collection.objects.link(r)

    cam_d = bpy.data.cameras.new("WatchCam")
    cam_d.lens = 74.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 3.6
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
        "anim_objs": [gear_L, gear_R, pinion_top, gear_bg],
        "prev_eul": None,
    }


def update_S02A(ctx, f):
    """
    S02A (f 142..192, 4.73s..6.40s): 'Not inside a Swiss watch...'
    Emerges out of the whip-zoom showing BOTH ruby jewel chatons, blued screws, spoked
    18k-gold wheels, and top steel escapement pinion, settling into exact S02B match-cut!
    """
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 142.0) / 50.0))
    whip_in = 1.0 - smoothstep(0.0, 0.24, u)

    step_phase = t * 8.0
    quant = math.floor(step_phase) + smoothstep(0.0, 0.30, step_phase - math.floor(step_phase))
    ang = quant * (2.0 * math.pi / (28.0 * 3.0))
    half_tooth = math.pi / 28.0

    ctx["gear_L"].rotation_euler = (0.0, +ang, 0.0)
    ctx["gear_R"].rotation_euler = (0.0, -ang + half_tooth, 0.0)
    ctx["pinion_top"].rotation_euler = (0.0, +ang * (28.0 / 16.0), 0.0)
    ctx["gear_bg"].rotation_euler = (0.0, -ang * 1.15, 0.0)

    cam_pos = (
        lerp(0.32, 0.0, smoothstep(0.0, 1.0, u)),
        lerp(-8.4, -7.2, smoothstep(0.0, 1.0, u)),
        lerp(0.65, 0.28, smoothstep(0.0, 1.0, u)),
    )
    target = (0.0, 0.0, lerp(0.30, 0.14, u))
    roll = 0.08 * whip_in + 0.018 * math.sin(u * math.pi)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=roll, t=t, handheld_amp=0.0020, prev_euler=ctx["prev_eul"], seed=3.7
    )
    ctx["cam_d"].lens = lerp(66.0, 76.0, smoothstep(0.0, 0.65, u))
    ctx["cam_d"].dof.focus_distance = dist


# ==============================================================================
# SCENE 2B: FALSE-COLOR SEM CUTAWAY W/ BULLET-TIME SPEED RAMP (S02B, f 193..263)
# ==============================================================================

def build_scene_S02B_sem(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.21, glare_strength=0.32)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.46,
        rot_z=2.1,
        bg_override_color=(0.006, 0.009, 0.014),
    )

    mat_gear = build_sem_shader(
        "SEM_Sputter_Gold_Chitin",
        core_rgb=(0.028, 0.018, 0.008),
        mid_rgb=(0.56, 0.39, 0.16),
        rim_rgb=(1.00, 0.92, 0.70),
        emit_strength=0.34,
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
        core_rgb=(0.048, 0.012, 0.016),
        mid_rgb=(0.46, 0.14, 0.15),
        rim_rgb=(0.95, 0.58, 0.52),
        emit_strength=0.28,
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
        core_rgb=(0.01, 0.09, 0.16),
        mid_rgb=(0.07, 0.62, 0.85),
        rim_rgb=(0.64, 0.99, 1.00),
        emit_strength=1.05,
        pit_scale=40.0,
    )

    center_half_x = 0.955
    troch_L = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_L_v16.ply", "SEM_Trochanter_L")
    troch_L.location = (-center_half_x, 0.0, 0.0)
    troch_L.data.materials.append(mat_gear)

    troch_R = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_R_v16.ply", "SEM_Trochanter_R")
    troch_R.location = (+center_half_x, 0.0, 0.0)
    troch_R.data.materials.append(mat_gear)

    resilin_objs = []
    muscle_objs = []
    for side, sign in (("L", -1.0), ("R", +1.0)):
        coxa = import_ply_smooth(f"{MESH_DIR}/sem_coxa_{side}_v16.ply", f"SEM_Coxa_{side}")
        coxa.location = (0.0, 0.25, 0.0)
        coxa.data.materials.append(mat_coxa)

        mus = import_ply_smooth(f"{MESH_DIR}/sem_muscle_{side}_v16.ply", f"SEM_Muscle_{side}")
        mus.location = (-sign * 0.28, -0.32, -0.18)
        mus.data.materials.append(mat_muscle)
        muscle_objs.append((mus, sign))

        ten = import_ply_smooth(f"{MESH_DIR}/sem_tendon_{side}_v16.ply", f"SEM_Tendon_{side}")
        ten.location = (-sign * 0.16, -0.38, -0.12)
        ten.data.materials.append(mat_tendon)

        res = import_ply_smooth(f"{MESH_DIR}/sem_resilin_{side}_v16.ply", f"SEM_Resilin_{side}")
        res.location = (-sign * 0.56, -0.36, -0.22)
        res.data.materials.append(mat_resilin)
        resilin_objs.append((res, sign))

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 1.45, 0.3), rotation=(math.pi * 0.5, 0.0, 0.0))
    bpy.context.active_object.data.materials.append(mat_coxa)

    l_top_d = bpy.data.lights.new("SEM_Detector_Top", type="AREA")
    l_top_d.energy = 70.0
    l_top_d.size = 5.5
    l_top_d.color = (1.0, 0.93, 0.80)
    l_top = bpy.data.objects.new("SEM_Detector_Top", l_top_d)
    aim_light_at(l_top, (0.0, -5.2, 2.6), (0.0, 0.0, 0.65))
    scene.collection.objects.link(l_top)

    l_rim_d = bpy.data.lights.new("SEM_Grazing_Rim", type="AREA")
    l_rim_d.energy = 42.0
    l_rim_d.size = 3.2
    l_rim_d.color = (0.70, 0.92, 1.0)
    l_rim = bpy.data.objects.new("SEM_Grazing_Rim", l_rim_d)
    aim_light_at(l_rim, (-3.2, -2.5, -1.5), (0.0, 0.0, 0.3))
    scene.collection.objects.link(l_rim)

    cam_d = bpy.data.cameras.new("SEMCam")
    cam_d.lens = 54.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 5.6
    cam = bpy.data.objects.new("SEMCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    anim_objs = [troch_L, troch_R] + [r[0] for r in resilin_objs] + [m[0] for m in muscle_objs]
    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "troch_L": troch_L,
        "troch_R": troch_R,
        "resilin": resilin_objs,
        "muscles": muscle_objs,
        "anim_objs": anim_objs,
        "prev_eul": None,
    }


def update_S02B(ctx, f):
    """
    S02B (f 193..263, 6.43s..8.77s): '...inside a living creature.'
    Bullet-time speed-ramped SEM cutaway: enters fast from match-cut, slows to 0.25x right
    as central 25um teeth roll into lock while cyan pleural resilin pads visibly compress!
    """
    t = f / 30.0
    raw_u = max(0.0, min(1.0, (f - 193.0) / 70.0))
    ramped = speed_ramp_progress(raw_u, slow_start=0.28, slow_end=0.68, slow_factor=0.26)

    sweep_angle = math.radians(-17.5 + 35.0 * ramped)
    ctx["troch_L"].rotation_euler = (0.0, +sweep_angle, 0.0)
    ctx["troch_R"].rotation_euler = (0.0, -sweep_angle, 0.0)

    # Active biomechanical compression of cyan resilin springs & striated muscle bulge!
    for res_obj, _sign in ctx["resilin"]:
        res_obj.scale = (1.0 + 0.12 * ramped, 1.0 + 0.08 * ramped, 1.0 - 0.22 * ramped)
    for mus_obj, _sign in ctx["muscles"]:
        mus_obj.scale = (1.0 + 0.09 * ramped, 1.0 + 0.09 * ramped, 1.0 - 0.10 * ramped)

    cam_pos = (
        0.22 * math.sin(raw_u * math.pi),
        lerp(-8.35, -5.45, smoothstep(0.0, 1.0, raw_u)),
        lerp(0.82, 0.30, smoothstep(0.0, 1.0, raw_u)),
    )
    target = (0.0, 0.0, lerp(0.45, 0.14, raw_u))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=-0.022 * math.sin(raw_u * math.pi), t=t, handheld_amp=0.0022, prev_euler=ctx["prev_eul"], seed=5.1
    )
    ctx["cam_d"].lens = lerp(48.0, 56.0, raw_u)
    ctx["cam_d"].dof.focus_distance = dist


# ==============================================================================
# SCENE 3: CAMBRIDGE STREET 1.00m LEAP (S03A Cocking, S03B FPV Spoke Chase, S03C Hero Arc)
# ==============================================================================

def build_scene_S03_street(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.19, glare_strength=0.26)
    setup_hdri_world(scene, f"{ASSET_DIR}/hdr/quarry_01_1k.hdr", strength=1.10, rot_z=0.55)

    bpy.ops.import_scene.gltf(filepath=f"{ASSET_DIR}/glb/CarbonFrameBike_clean.glb")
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
    bsdf_m.inputs["Base Color"].default_value = (0.82, 0.84, 0.88, 1.0)
    bsdf_m.inputs["Metallic"].default_value = 1.0
    bsdf_m.inputs["Roughness"].default_value = 0.14

    for o in list(bpy.data.objects):
        if o != bike_root and o.parent is None:
            o.parent = bike_root
    for o in bpy.data.objects:
        if o.type == "MESH":
            nm = o.name.lower()
            o.data.materials.clear()
            if "schlauch" in nm or "tire" in nm:
                o.data.materials.append(mat_rubber)
            elif "shape_6" in nm:
                o.data.materials.append(mat_chrome)
            else:
                o.data.materials.append(mat_carbon)

    bike_root.scale = (0.82, 0.82, 0.82)
    bike_root.location = (0.06, 0.36, 0.0)
    bpy.context.view_layer.update()
    min_z = min(
        (o.matrix_world @ mathutils.Vector(c)).z
        for o in bpy.data.objects
        if o.type == "MESH"
        for c in o.bound_box
    )
    bike_root.location.z = -min_z
    bpy.context.view_layer.update()

    # Georgian Brick Wall + Limestone Sill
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

    # Damp Cambridge Stone Pavement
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

    # Foreground Potted Plant on the LEFT (`x = -0.54m`)
    before_p1 = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{ASSET_DIR}/glb/DiffuseTransmissionPlant.glb")
    pot_root = bpy.data.objects.new("Street_Plant_Left", None)
    scene.collection.objects.link(pot_root)
    for o in [obj for obj in bpy.data.objects if obj not in before_p1 and obj != pot_root]:
        if "firefly" in o.name.lower():
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.parent is None:
            o.parent = pot_root
    pot_root.scale = (0.68, 0.68, 0.68)
    pot_root.location = (-0.54, -0.08, 0.0)

    # Second Lush Potted Plant on the RIGHT (`x = +0.55m`) for authentic organic 1.00m touchdown!
    before_p2 = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{ASSET_DIR}/glb/DiffuseTransmissionPlant.glb")
    pot_right = bpy.data.objects.new("Street_Plant_Right", None)
    scene.collection.objects.link(pot_right)
    for o in [obj for obj in bpy.data.objects if obj not in before_p2 and obj != pot_right]:
        if "firefly" in o.name.lower():
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.parent is None:
            o.parent = pot_right
    pot_right.scale = (0.70, 0.70, 0.70)
    pot_right.rotation_euler = (0.0, 0.0, 2.15)
    pot_right.location = (+0.56, -0.05, 0.0)

    # Sculpted Hero Launch Leaf Blade at (-0.48, -0.06, 0.517) w/ Newton-3rd-Law Stem Pivot & 5 Dewdrops!
    x0, y0, z0 = -0.48, -0.06, 0.520
    x1, y1, z1 = +0.52, -0.02, 0.538

    launch_pivot = bpy.data.objects.new("Street_Leaf_Pivot", None)
    launch_pivot.location = (x0 - 0.045, y0, z0 - 0.004)
    scene.collection.objects.link(launch_pivot)

    mat_s_leaf = build_botanical_leaf_material("Mat_Street_Launch_Leaf")
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=32, y_subdivisions=24, size=0.095, location=(0.045, 0.0, 0.0))
    s_leaf = bpy.context.active_object
    s_leaf.name = "Street_Hero_Launch_Leaf"
    s_leaf.scale = (1.15, 0.68, 1.0)
    for v in s_leaf.data.vertices:
        lx, ly = v.co.x, v.co.y
        taper = max(0.0, 1.0 - abs(lx) * 14.0)
        v.co.y *= 0.35 + 0.65 * taper
        v.co.z += -4.5 * (ly * ly) - 1.2 * (lx * lx)
    for p in s_leaf.data.polygons:
        p.use_smooth = True
    s_leaf.data.materials.append(mat_s_leaf)
    s_leaf.parent = launch_pivot

    # Sculpted Right-Side Landing Leaf Blade at (+0.52, -0.02, 0.534)
    land_pivot = bpy.data.objects.new("Street_Land_Leaf_Pivot", None)
    land_pivot.location = (x1 + 0.042, y1, z1 - 0.004)
    scene.collection.objects.link(land_pivot)

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=20, size=0.092, location=(-0.042, 0.0, 0.0))
    l_leaf = bpy.context.active_object
    l_leaf.name = "Street_Hero_Landing_Leaf"
    l_leaf.scale = (1.15, 0.70, 1.0)
    for v in l_leaf.data.vertices:
        lx, ly = v.co.x, v.co.y
        taper = max(0.0, 1.0 - abs(lx) * 14.0)
        v.co.y *= 0.35 + 0.65 * taper
        v.co.z += -4.5 * (ly * ly) - 1.2 * (lx * lx)
    for p in l_leaf.data.polygons:
        p.use_smooth = True
    l_leaf.data.materials.append(mat_s_leaf)
    l_leaf.parent = land_pivot

    mat_dew = build_dewdrop_material()
    street_dews = []
    for idx, (dx, dy, dr, vx, vy, vz) in enumerate([
        (-0.492, -0.048, 0.0022, -0.06, 0.04, 0.24),
        (-0.468, -0.070, 0.0018, 0.07, -0.05, 0.28),
        (-0.502, -0.066, 0.0025, -0.08, -0.03, 0.20),
        (-0.474, -0.046, 0.0015, 0.05, 0.06, 0.31),
        (-0.486, -0.074, 0.0019, -0.03, -0.07, 0.26),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=dr, location=(dx, dy, z0 - 0.0015))
        dw = bpy.context.active_object
        dw.name = f"StreetDew_{idx}"
        for p in dw.data.polygons:
            p.use_smooth = True
        dw.data.materials.append(mat_dew)
        street_dews.append({"obj": dw, "base": (dx, dy, z0 - 0.0015), "vel": (vx, vy, vz)})

    nymph = assemble_nymph_rig(scene)

    curve_data = bpy.data.curves.new("JumpArcCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0038
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("POLY")
    n_arc = 56
    spline.points.add(n_arc - 1)
    for i in range(n_arc):
        s = i / (n_arc - 1)
        px = lerp(x0, x1, s)
        py = lerp(y0, y1, s)
        pz = lerp(z0, z1, s) + 0.54 * 4.0 * s * (1.0 - s)
        spline.points[i].co = (px, py, pz, 1.0)
    arc_obj = bpy.data.objects.new("JumpArcObj", curve_data)
    mat_arc = bpy.data.materials.new("Mat_Golden_Arc")
    mat_arc.use_nodes = True
    bsdf_a = mat_arc.node_tree.nodes["Principled BSDF"]
    bsdf_a.inputs["Base Color"].default_value = (1.0, 0.72, 0.14, 1.0)
    bsdf_a.inputs["Emission Color"].default_value = (1.0, 0.68, 0.12, 1.0)
    bsdf_a.inputs["Emission Strength"].default_value = 2.1
    arc_obj.data.materials.append(mat_arc)
    scene.collection.objects.link(arc_obj)

    sun_d = bpy.data.lights.new("StreetSun", type="SUN")
    sun_d.energy = 3.4
    sun_d.color = (1.0, 0.92, 0.78)
    sun_d.angle = math.radians(2.8)
    sun = bpy.data.objects.new("StreetSun", sun_d)
    sun.rotation_euler = (math.radians(52.0), math.radians(15.0), math.radians(-35.0))
    scene.collection.objects.link(sun)

    cam_d = bpy.data.cameras.new("StreetCam")
    cam_d.lens = 46.0
    cam_d.clip_start = 0.004
    cam_d.clip_end = 50.0
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("StreetCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    anim_objs = [
        nymph["rig"],
        nymph["hind_L"],
        nymph["hind_R"],
        launch_pivot,
        land_pivot,
        *[d["obj"] for d in street_dews],
    ]
    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "nymph": nymph,
        "launch_pivot": launch_pivot,
        "land_pivot": land_pivot,
        "street_dews": street_dews,
        "arc_data": curve_data,
        "arc_obj": arc_obj,
        "p0": (x0, y0, z0),
        "p1": (x1, y1, z1),
        "anim_objs": anim_objs,
        "prev_eul": None,
        "sod_cam": None,
    }


def eval_street_jump_state(ctx, f):
    """Shared physical trajectory evaluator across S03A (264..324), S03B (325..396), S03C (397..478)."""
    t = f / 30.0
    t_launch = 332.0 / 30.0  # 11.067s exact ("launches one full meter!")
    t_land = 452.0 / 30.0    # 15.067s exact

    x0, y0, z0 = ctx["p0"]
    x1, y1, z1 = ctx["p1"]
    rig = ctx["nymph"]["rig"]
    hl = ctx["nymph"]["hind_L"]
    hr = ctx["nymph"]["hind_R"]

    # Newton's 3rd Law elastic leaf recoil at launch (f=332) AND landing leaf recoil at touchdown (f=452)!
    leaf_recoil = damped_recoil_spring(t, t_launch, amplitude=0.22, freq_hz=7.8, zeta=0.22)
    ctx["launch_pivot"].rotation_euler = (0.0, -leaf_recoil, 0.0)
    land_leaf_recoil = damped_recoil_spring(t, t_land, amplitude=0.20, freq_hz=7.2, zeta=0.26)
    ctx["land_pivot"].rotation_euler = (0.0, +land_leaf_recoil, 0.0)
    for d in ctx["street_dews"]:
        pos, sc = eval_ballistic_droplet(d["base"], d["vel"], t, t_launch=t_launch, gravity=2.2)
        d["obj"].location = pos
        d["obj"].scale = sc

    if t < t_launch:
        cock = smoothstep(9.20, t_launch - 0.04, t)
        rig.location = (x0, y0, z0 - 0.0012 * cock)
        rig.rotation_euler = (0.20 + 0.08 * cock, 0.0, -math.pi * 0.5)
        hl.rotation_euler = (0.34 * cock, 0.0, 0.0)
        hr.rotation_euler = (0.34 * cock, 0.0, 0.0)
        ctx["arc_obj"].hide_render = True
        jump_u = 0.0
    elif t <= t_land:
        raw_u = (t - t_launch) / (t_land - t_launch)
        # Fast explosive launch -> subtle apex hang -> accelerating landing!
        jump_u = speed_ramp_progress(raw_u, slow_start=0.44, slow_end=0.68, slow_factor=0.52)
        px = lerp(x0, x1, jump_u)
        py = lerp(y0, y1, jump_u)
        pz = lerp(z0, z1, jump_u) + 0.54 * 4.0 * jump_u * (1.0 - jump_u)
        rig.location = (px, py, pz)

        ctx["arc_obj"].hide_render = False
        ctx["arc_data"].bevel_factor_start = 0.0
        ctx["arc_data"].bevel_factor_end = jump_u

        dz_ds = (z1 - z0) + 0.54 * 4.0 * (1.0 - 2.0 * jump_u)
        pitch = math.atan2(dz_ds, (x1 - x0))
        rig.rotation_euler = (pitch, 0.0, -math.pi * 0.5)
        snap = smoothstep(t_launch, t_launch + 0.07, t)
        tuck = smoothstep(t_launch + 0.45, t_land - 0.15, t)
        hl.rotation_euler = (lerp(0.34, lerp(-1.35, -0.25, tuck), snap), 0.0, 0.0)
        hr.rotation_euler = (lerp(0.34, lerp(-1.35, -0.25, tuck), snap), 0.0, 0.0)
    else:
        # Landed on stone bollard at (x1, y1, z1) with crisp knee-flex settle!
        jump_u = 1.0
        dt_l = t - t_land
        settle = damped_recoil_spring(t, t_land, amplitude=0.004, freq_hz=9.0, zeta=0.38)
        rig.location = (x1, y1, z1 + settle)
        rig.rotation_euler = (0.06 * math.exp(-dt_l * 4.0), 0.0, -math.pi * 0.5)
        hl.rotation_euler = (0.12, 0.0, 0.0)
        hr.rotation_euler = (0.12, 0.0, 0.0)
        ctx["arc_obj"].hide_render = False
        ctx["arc_data"].bevel_factor_start = 0.0
        ctx["arc_data"].bevel_factor_end = 1.0

    return t, t_launch, t_land, jump_u


def update_S03A(ctx, f):
    """
    S03A (f 264..324, 8.80s..10.80s): 'At barely four millimeters long,'
    Intimate low-angle macro orbit right beside the tack-sharp 4.2mm nymph on the Hero Launch
    Leaf, with the towering CarbonFrameBike looming behind in creamy optical bokeh!
    """
    t, _, _, _ = eval_street_jump_state(ctx, f)
    u = max(0.0, min(1.0, (f - 264.0) / 60.0))
    x0, y0, z0 = ctx["p0"]

    rig = ctx["nymph"]["rig"]
    rig.scale = (0.0068, 0.0068, 0.0068)

    # Low orbital push-around focused DEAD-ON the nymph's thorax/eye (f/11 macro DOF in meter units!)
    cam_pos = (
        x0 + lerp(-0.042, -0.062, u),
        y0 + lerp(-0.064, -0.088, u),
        z0 + lerp(0.022, 0.015, u),
    )
    target = (x0 + 0.002, y0, z0 + 0.003)
    ctx["prev_eul"], _ = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=-0.025 * u, t=t, handheld_amp=0.0032, prev_euler=ctx["prev_eul"], seed=6.1
    )
    exact_nymph_dist = (mathutils.Vector(cam_pos) - mathutils.Vector((x0, y0, z0 + 0.002))).length
    ctx["cam_d"].lens = lerp(50.0, 44.0, u)
    ctx["cam_d"].dof.focus_distance = exact_nymph_dist
    ctx["cam_d"].dof.aperture_fstop = 11.0


def update_S03B(ctx, f):
    """
    S03B (f 325..396, 10.83s..13.20s): 'this young planthopper launches one full meter,'
    f=332: 400G DETONATION + leaf recoil + dewdrop scatter + FPV Spoke Whip-Chase!
    Camera locks onto the flying planthopper immediately upon launch, tracking side-on as
    it rockets right across the CarbonFrameBike fork & chrome spokes with a golden comet tail!
    """
    t, t_launch, _, jump_u = eval_street_jump_state(ctx, f)
    x0, y0, z0 = ctx["p0"]
    npos = ctx["nymph"]["rig"].location

    lock = smoothstep(t_launch, t_launch + 0.20, t)
    chase = smoothstep(t_launch, 13.20, t)
    sc = lerp(0.008, 0.022, lock)
    ctx["nymph"]["rig"].scale = (sc, sc, sc)

    # During FPV chase, render the golden trajectory as a sleek comet tail behind the insect!
    if t >= t_launch:
        ctx["arc_data"].bevel_factor_start = max(0.0, jump_u - 0.26)
        ctx["arc_data"].bevel_factor_end = max(0.001, jump_u - 0.012)

    cam_pos = (
        lerp(x0 - 0.065, npos.x - 0.11, lock),
        lerp(y0 - 0.125, npos.y - 0.34, lock),
        lerp(z0 + 0.024, npos.z + 0.02, lock),
    )
    target = (
        lerp(x0 + 0.004, npos.x - 0.008, lock),
        lerp(y0, npos.y, lock),
        lerp(z0 + 0.003, npos.z - 0.005, lock),
    )

    dt_fire = max(0.0, t - t_launch)
    trauma = 0.68 * math.exp(-dt_fire * 4.8) if t >= t_launch else 0.0
    speed_burst = math.sin(math.pi * min(1.0, dt_fire / 2.0)) if t >= t_launch else 0.0
    roll = 0.065 * speed_burst

    ctx["prev_eul"], _ = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=roll, t=t, handheld_amp=0.0038, trauma=trauma, prev_euler=ctx["prev_eul"], seed=7.2
    )
    nymph_dist = (mathutils.Vector(cam_pos) - mathutils.Vector(npos)).length
    ctx["cam_d"].lens = lerp(46.0, 28.0, speed_burst)
    ctx["cam_d"].dof.focus_distance = nymph_dist
    ctx["cam_d"].dof.aperture_fstop = 9.5


def update_S03C(ctx, f):
    """
    S03C (f 397..478, 13.23s..15.93s): '...over two hundred times its own body length.'
    Wide architectural hero side-angle framing the complete 1.00m glowing golden vault
    across the CarbonFrameBike -> kinetic tarsal touchdown on the stone plinth at f=452!
    """
    t, _, t_land, jump_u = eval_street_jump_state(ctx, f)
    u = max(0.0, min(1.0, (f - 397.0) / 81.0))
    npos = ctx["nymph"]["rig"].location

    # Keep hero silhouette + golden trajectory crisp in wide architectural shot, then push in on landing!
    push_land = smoothstep(t_land - 0.35, 15.90, t)
    sc = lerp(0.022, 0.014, push_land)
    ctx["nymph"]["rig"].scale = (sc, sc, sc)

    cam_pos = (
        lerp(-0.04, 0.34, push_land) + 0.08 * u,
        lerp(-2.38, -1.35, push_land),
        lerp(0.88, 0.68, push_land),
    )
    target = (
        lerp(0.04, 0.48, push_land),
        lerp(0.20, 0.04, push_land),
        lerp(0.72, 0.56, push_land),
    )
    land_trauma = 0.38 * math.exp(-max(0.0, t - t_land) * 6.0) if t >= t_land else 0.0
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.0, t=t, handheld_amp=0.0028, trauma=land_trauma, prev_euler=ctx["prev_eul"], seed=7.9
    )
    ctx["cam_d"].lens = lerp(45.0, 56.0, push_land)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = lerp(4.0, 3.2, push_land)


# ==============================================================================
# SHOT REGISTRY & CLI ENTRYPOINT
# ==============================================================================

SHOT_SPECS = {
    "S01A": (0, 68, "macro", False, update_S01A, 0.22, 4),
    "S01B": (69, 141, "macro", False, update_S01B, 0.25, 4),
    "S02A": (142, 192, "watch", False, update_S02A, 0.22, 4),
    "S02B": (193, 263, "sem", False, update_S02B, 0.20, 4),
    "S03A": (264, 324, "street", False, update_S03A, 0.20, 4),
    "S03B": (325, 396, "street", False, update_S03B, 0.25, 4),
    "S03C": (397, 478, "street", False, update_S03C, 0.20, 4),
    "S04":  (479, 551, "macro", True, update_S04, 0.24, 4),
}


def build_ctx_for_kind(kind, res_x, res_y, samples, with_spin):
    if kind == "macro":
        return build_scene_macro_leaf(res_x, res_y, samples, with_spin_trail=with_spin)
    if kind == "watch":
        return build_scene_S02A_watch(res_x, res_y, samples)
    if kind == "sem":
        return build_scene_S02B_sem(res_x, res_y, samples)
    if kind == "street":
        return build_scene_S03_street(res_x, res_y, samples)
    raise ValueError(f"Unknown scene kind: {kind}")


def render_shot(shot_id, f_start=None, f_end=None, res_x=540, res_y=960):
    ensure_organic_meshes()
    def_s, def_e, kind, with_spin, updater, shutter, spp = SHOT_SPECS[shot_id]
    s = def_s if f_start is None else f_start
    e = def_e if f_end is None else f_end

    t0 = time.time()
    ctx = build_ctx_for_kind(kind, res_x, res_y, spp, with_spin)
    print(
        f"[V17 {shot_id}] Scene built in {time.time()-t0:.2f}s | Baking F-curves & rendering {s}..{e} (spp={spp}, shutter={shutter})",
        flush=True,
    )
    bake_shot_fcurves_and_render(
        scene=ctx["scene"],
        updater_fn=updater,
        ctx=ctx,
        f_start=s,
        f_end=e,
        out_dir=FRAME_OUT_DIR,
        shot_label=shot_id,
        animated_objects=ctx["anim_objs"],
        use_motion_blur=True,
        shutter=shutter,
        samples=spp,
    )


def run_lookdev_gate():
    """Renders 1 motion-blurred, optically-halated look-dev frame for all 8 V17 shots!"""
    ensure_organic_meshes()
    os.makedirs(LOOKDEV_DIR, exist_ok=True)
    probes = [
        ("S01A", 28, "01_S01A_bokeh_cold_open_f0028.png"),
        ("S01B", 122, "02_S01B_zackd_hindleg_dive_f0130.png"),
        ("S02A", 166, "03_S02A_swiss_horology_f0166.png"),
        ("S02B", 228, "04_S02B_sem_bullettime_resilin_f0228.png"),
        ("S03A", 300, "05_S03A_macro_leaf_bike_bokeh_f0300.png"),
        ("S03B", 352, "06_S03B_400g_fpv_spoke_chase_f0352.png"),
        ("S03C", 445, "07_S03C_hero_1m_arc_landing_f0445.png"),
        ("S04", 522, "08_S04_gearless_yaw_corkscrew_f0522.png"),
    ]
    for shot_id, f_probe, fname in probes:
        t0 = time.time()
        _, _, kind, with_spin, updater, shutter, spp = SHOT_SPECS[shot_id]
        ctx = build_ctx_for_kind(kind, 540, 960, spp, with_spin)
        sc = ctx["scene"]
        # Bake 3-frame window [f_probe-1 .. f_probe+1] so Cycles 3D shutter motion blur is 100% active!
        prev_eulers = {}
        objs = list(ctx["anim_objs"]) + [ctx["cam"]]
        ctx["prev_eul"] = None
        for kf in (f_probe - 1, f_probe, f_probe + 1):
            sc.frame_set(kf)
            updater(ctx, kf)
            for o in objs:
                eul = o.rotation_euler.copy()
                if o.name in prev_eulers:
                    eul.make_compatible(prev_eulers[o.name])
                    o.rotation_euler = eul
                prev_eulers[o.name] = eul.copy()
                o.keyframe_insert(data_path="location", frame=kf)
                o.keyframe_insert(data_path="rotation_euler", frame=kf)
                o.keyframe_insert(data_path="scale", frame=kf)
            ctx["cam_d"].keyframe_insert(data_path="lens", frame=kf)
            ctx["cam_d"].dof.keyframe_insert(data_path="focus_distance", frame=kf)
            ctx["cam_d"].dof.keyframe_insert(data_path="aperture_fstop", frame=kf)

        sc.render.use_motion_blur = True
        sc.render.motion_blur_shutter = shutter
        sc.frame_set(f_probe)
        updater(ctx, f_probe)
        out_p = os.path.join(LOOKDEV_DIR, fname)
        sc.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[V17 LOOKDEV] {fname} -> {time.time()-t0:.2f}s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], required=True)
    ap.add_argument("--shot", choices=list(SHOT_SPECS.keys()), default="S01A")
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--res-x", type=int, default=540)
    ap.add_argument("--res-y", type=int, default=960)
    args = ap.parse_args()

    if args.mode == "lookdev":
        run_lookdev_gate()
    else:
        render_shot(args.shot, args.start, args.end, args.res_x, args.res_y)
