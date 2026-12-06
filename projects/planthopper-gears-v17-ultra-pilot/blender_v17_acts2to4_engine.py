#!/usr/bin/env python3
"""
Monarch V17.1 ("Autonomous Ultra Monarch") — Acts II-IV Blender 4.5 Cycles Engine (`f 552..2297`)
=================================================================================================
Renders Shots `S05 .. S16` (`1,746 frames` = `18.40s .. 76.60s`) seamlessly continuing from
`frames_3d/frame_0000..0551.png` (`S01A .. S04`) and converging at `f=2297` (`S16`) onto the exact
`f=0000` pose/optics of `S01A` for an invisible infinite Mobius loop!
"""
import argparse
import math
import os
import subprocess
import sys
import time
import bpy
import mathutils

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(THIS_DIR, "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "sdk"))
sys.path.insert(0, THIS_DIR)

from monarch_blender_v16.biomech_physics import (
    create_macro_pollen_motes,
    damped_recoil_spring,
    eval_ballistic_droplet,
    smoothstep,
    speed_ramp_progress,
    update_macro_pollen_motes,
)
from monarch_blender_v16.cinema_camera_rig import (
    aim_camera_with_shake,
    bake_shot_fcurves_and_render,
)
from blender_v17_ultra_engine import (
    ASSET_DIR,
    MESH_DIR,
    aim_light_at,
    assemble_nymph_rig,
    build_chitin_cuticle_material,
    build_scene_macro_leaf,
    build_sem_shader,
    configure_cycles_v17,
    import_ply_smooth,
    lerp,
    setup_hdri_world,
)

FULL_FRAME_DIR = "/tmp/v17_full_build/frames_3d"
FULL_LOOKDEV_DIR = "/tmp/v17_full_build/lookdev"


def ensure_all_v17_meshes():
    if not os.path.exists(f"{MESH_DIR}/nymph_body_v16.ply"):
        subprocess.run([sys.executable, os.path.join(REPO_ROOT, "projects/planthopper-gears-v16-pilot/build_organic_assets_v16.py")], check=True)
    if not os.path.exists(f"{MESH_DIR}/shark_fin_fillet_hero_v17.ply"):
        subprocess.run([sys.executable, os.path.join(THIS_DIR, "build_full_film_meshes_v17.py")], check=True)


# ==============================================================================
# SCENE A: NEURAL X-RAY & 30-MICROSECOND TOOTH CANYON (`S05`, `S06`)
# ==============================================================================

def build_scene_neural_sem(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.22, glare_strength=0.32)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.48,
        rot_z=2.2,
        bg_override_color=(0.005, 0.008, 0.015),
    )

    mat_gear = build_sem_shader("Mat_Golden_Chitin_SEM", (0.032, 0.020, 0.008), (0.62, 0.43, 0.16), (1.0, 0.93, 0.70), 0.38, 68.0)
    mat_coxa = build_sem_shader("Mat_Coxa_SEM", (0.015, 0.014, 0.014), (0.20, 0.18, 0.14), (0.68, 0.62, 0.50), 0.18, 45.0)
    mat_muscle = build_sem_shader("Mat_Muscle_SEM", (0.05, 0.012, 0.016), (0.48, 0.14, 0.16), (0.96, 0.56, 0.52), 0.28, 92.0)
    mat_resilin = build_sem_shader("Mat_Resilin_Bow", (0.01, 0.10, 0.18), (0.06, 0.68, 0.90), (0.68, 1.0, 1.0), 1.15, 38.0)
    mat_nerve = build_sem_shader("Mat_Neural_Tract", (0.03, 0.02, 0.05), (0.28, 0.18, 0.46), (0.78, 0.62, 1.0), 0.42, 55.0)

    center_half_x = 0.955
    troch_L = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_L_v16.ply", "Troch_L")
    troch_L.location = (-center_half_x, 0.0, 0.0)
    troch_L.data.materials.append(mat_gear)

    troch_R = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_R_v16.ply", "Troch_R")
    troch_R.location = (+center_half_x, 0.0, 0.0)
    troch_R.data.materials.append(mat_gear)

    resilin_objs = []
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        coxa = import_ply_smooth(f"{MESH_DIR}/sem_coxa_{side}_v16.ply", f"Coxa_{side}")
        coxa.location = (0.0, 0.25, 0.0)
        coxa.data.materials.append(mat_coxa)

        mus = import_ply_smooth(f"{MESH_DIR}/sem_muscle_{side}_v16.ply", f"Muscle_{side}")
        mus.location = (0.0, 0.22, 0.0)
        mus.data.materials.append(mat_muscle)

        res = import_ply_smooth(f"{MESH_DIR}/sem_resilin_{side}_v16.ply", f"Resilin_{side}")
        res.location = (0.0, 0.18, 0.0)
        res.data.materials.append(mat_resilin)
        resilin_objs.append((res, sgn))

    nerve = import_ply_smooth(f"{MESH_DIR}/neural_axon_tract_v17.ply", "Neural_Tract")
    nerve.location = (0.0, 0.12, 0.0)
    nerve.data.materials.append(mat_nerve)

    # Sluggish glowing amber action-potential spike orb inside the neural trunk ("Nerves are 300x too slow!")
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.068, location=(0.0, 0.11, 3.6))
    spike_orb = bpy.context.active_object
    spike_orb.name = "Neural_Spike_Orb"
    mat_spike = bpy.data.materials.new("Mat_Spike_Glow")
    mat_spike.use_nodes = True
    bsdf_sp = mat_spike.node_tree.nodes["Principled BSDF"]
    bsdf_sp.inputs["Base Color"].default_value = (1.0, 0.55, 0.12, 1.0)
    bsdf_sp.inputs["Emission Color"].default_value = (1.0, 0.48, 0.08, 1.0)
    bsdf_sp.inputs["Emission Strength"].default_value = 4.5
    spike_orb.data.materials.append(mat_spike)

    # Subtle micro-spark right at tooth contact point (never obscures teeth!)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.016, location=(0.0, -0.22, 0.0))
    lock_orb = bpy.context.active_object
    lock_orb.name = "Tooth_Lock_Flash"
    mat_lk = bpy.data.materials.new("Mat_Lock_Cyan")
    mat_lk.use_nodes = True
    bsdf_lk = mat_lk.node_tree.nodes["Principled BSDF"]
    bsdf_lk.inputs["Base Color"].default_value = (0.3, 0.95, 1.0, 1.0)
    bsdf_lk.inputs["Emission Color"].default_value = (0.2, 0.92, 1.0, 1.0)
    bsdf_lk.inputs["Emission Strength"].default_value = 2.8
    lock_orb.data.materials.append(mat_lk)

    for nm, pos, col, eng, sz in [
        ("KeyL", (-3.8, -4.5, 3.2), (1.0, 0.92, 0.78), 42.0, 3.2),
        ("RimR", (4.2, 2.2, 2.5), (0.35, 0.85, 1.0), 48.0, 2.8),
        ("TopFill", (0.0, -2.5, 5.0), (0.90, 0.94, 1.0), 26.0, 4.0),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy, ld.color, ld.size = eng, col, sz
        lo = bpy.data.objects.new(nm, ld)
        aim_light_at(lo, pos, (0.0, 0.0, 0.6))
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("NeuralCam")
    cam_d.lens = 75.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.05
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("NeuralCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    anim_objs = [troch_L, troch_R, spike_orb, lock_orb, *[r[0] for r in resilin_objs]]
    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "troch_L": troch_L,
        "troch_R": troch_R,
        "resilin": resilin_objs,
        "spike_orb": spike_orb,
        "lock_orb": lock_orb,
        "anim_objs": anim_objs,
        "prev_eul": None,
    }


def update_S05(ctx, f):
    """S05 (f 552..713, 18.40..23.77s): Sluggish neural pulse above -> whip-tilt down to resilin & curved gear strip!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 552.0) / 161.0))
    tilt_down = smoothstep(0.42, 0.78, u)

    # Sluggish amber nerve signal crawling slowly down left axon (shows neural delay!)
    nu = min(1.0, u * 1.15)
    if nu < 0.35:
        su = nu / 0.35
        ctx["spike_orb"].location = (0.0, 0.02, lerp(3.75, 2.55, su))
    else:
        su = (nu - 0.35) / 0.65
        ctx["spike_orb"].location = (-0.15 - 1.45 * (su ** 0.85), -0.05 * math.sin(su * math.pi), 2.50 - 1.30 * (su ** 1.15))
    ctx["spike_orb"].scale = (1.0 + 0.22 * math.sin(t * 14.0),) * 3
    ctx["lock_orb"].scale = (0.001, 0.001, 0.001)

    # Gears cocking & cyan pleural resilin compressing as camera tilts down
    cock = smoothstep(0.40, 0.98, u)
    ang = lerp(-0.32, +0.26, cock)
    ctx["troch_L"].rotation_euler = (0.0, +ang, 0.0)
    ctx["troch_R"].rotation_euler = (0.0, -ang, 0.0)
    for res_obj, _ in ctx["resilin"]:
        res_obj.scale = (1.0 + 0.18 * cock, 1.0, 1.0 - 0.24 * cock)

    cam_pos = (
        lerp(-0.55, 0.35, u),
        lerp(-6.8, -5.1, tilt_down),
        lerp(2.55, 0.35, tilt_down),
    )
    target = (0.0, 0.0, lerp(2.35, 0.15, tilt_down))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.025 * math.sin(u * math.pi), t=t, handheld_amp=0.0025, prev_euler=ctx["prev_eul"], seed=5.1
    )
    ctx["cam_d"].lens = lerp(68.0, 78.0, tilt_down)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 1.6


def update_S06(ctx, f):
    """S06 (f 714..843, 23.80..28.10s): Grazing extreme macro down the 10-12 tapered teeth locking in 30 microseconds!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 714.0) / 129.0))
    ctx["spike_orb"].scale = (0.001, 0.001, 0.001)

    # Bullet-time slow-motion roll across 8 meshing teeth!
    prog = speed_ramp_progress(u, slow_start=0.22, slow_end=0.78, slow_factor=0.32)
    ang = lerp(-0.42, +0.44, prog)
    ctx["troch_L"].rotation_euler = (0.0, +ang, 0.0)
    ctx["troch_R"].rotation_euler = (0.0, -ang, 0.0)

    # Subtle cyan contact pulse each time a tooth seats into the root valley (11 teeth over 68 deg)
    tooth_phase = abs(math.sin(prog * math.pi * 7.0))
    pulse = (tooth_phase ** 6) * 1.15
    ctx["lock_orb"].scale = (0.0001, 0.0001, 0.0001)

    for res_obj, _ in ctx["resilin"]:
        res_obj.scale = (1.14, 1.0, 0.82)

    # Dramatic grazing canyon angle showing the 3D crowned thickness & interlocking shark-fin teeth!
    cam_pos = (
        lerp(-1.35, +0.95, smoothstep(0.0, 1.0, u)),
        lerp(-2.85, -2.55, smoothstep(0.0, 1.0, u)),
        lerp(-0.55, +0.48, smoothstep(0.0, 1.0, u)),
    )
    target = (0.0, -0.05, lerp(-0.08, 0.08, u))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=-0.04 + 0.08 * u, t=t, handheld_amp=0.0020, prev_euler=ctx["prev_eul"], seed=6.2
    )
    ctx["cam_d"].lens = 82.0
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 1.9


# ==============================================================================
# SCENE B: 2013 CAMBRIDGE LAB DEAD-NYMPH TENDON EXPERIMENT (`S07`, `S08`)
# ==============================================================================

def build_scene_cambridge_lab(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.20, glare_strength=0.25)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.72,
        rot_z=2.75,
        bg_override_color=(0.012, 0.016, 0.022),
    )

    # Anodized dark aluminum microscope stage + frosted glass slide
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.95))
    stage = bpy.context.active_object
    stage.scale = (18.0, 18.0, 0.50)
    mat_stage = bpy.data.materials.new("Mat_Anodized_Stage")
    mat_stage.use_nodes = True
    bs_st = mat_stage.node_tree.nodes["Principled BSDF"]
    bs_st.inputs["Base Color"].default_value = (0.035, 0.042, 0.055, 1.0)
    bs_st.inputs["Metallic"].default_value = 0.88
    bs_st.inputs["Roughness"].default_value = 0.34
    stage.data.materials.append(mat_stage)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.62))
    slide = bpy.context.active_object
    slide.scale = (9.5, 14.0, 0.14)
    mat_glass = bpy.data.materials.new("Mat_Lab_Slide")
    mat_glass.use_nodes = True
    bs_gl = mat_glass.node_tree.nodes["Principled BSDF"]
    bs_gl.inputs["Base Color"].default_value = (0.86, 0.94, 0.98, 1.0)
    bs_gl.inputs["Roughness"].default_value = 0.08
    bs_gl.inputs["Transmission Weight"].default_value = 0.82
    bs_gl.inputs["IOR"].default_value = 1.52
    slide.data.materials.append(mat_glass)

    nymph = assemble_nymph_rig(scene)
    # Place specimen ventral-side accessible / angled heroically on lab slide + exposed left white tendon!
    nymph["rig"].location = (0.0, 0.0, 0.0)

    # Exposed white apodeme tendon loop on LEFT hindleg that the surgical forceps pulls!
    tendon = import_ply_smooth(f"{MESH_DIR}/sem_tendon_L_v16.ply", "Exposed_Left_Tendon")
    tendon.scale = (0.42, 0.42, 0.48)
    tendon.location = (0.18, 0.25, -0.22)
    mat_ten = bpy.data.materials.new("Mat_Pearlescent_Tendon")
    mat_ten.use_nodes = True
    bs_tn = mat_ten.node_tree.nodes["Principled BSDF"]
    bs_tn.inputs["Base Color"].default_value = (0.95, 0.96, 1.0, 1.0)
    bs_tn.inputs["Roughness"].default_value = 0.22
    bs_tn.inputs["Emission Color"].default_value = (0.65, 0.88, 1.0, 1.0)
    bs_tn.inputs["Emission Strength"].default_value = 0.45
    tendon.data.materials.append(mat_ten)
    tendon.parent = nymph["rig"]

    # Brushed surgical stainless-steel micro-forceps
    forceps = import_ply_smooth(f"{MESH_DIR}/surgical_micro_forceps_v17.ply", "Cambridge_Micro_Forceps")
    mat_steel = bpy.data.materials.new("Mat_Surgical_Steel")
    mat_steel.use_nodes = True
    bs_ss = mat_steel.node_tree.nodes["Principled BSDF"]
    bs_ss.inputs["Base Color"].default_value = (0.76, 0.80, 0.86, 1.0)
    bs_ss.inputs["Metallic"].default_value = 0.96
    bs_ss.inputs["Roughness"].default_value = 0.19
    forceps.data.materials.append(mat_steel)

    # Golden 400G launch trail arc for S08
    arc_data = bpy.data.curves.new("LabLaunchArc", type="CURVE")
    arc_data.dimensions = "3D"
    arc_data.bevel_depth = 0.032
    arc_data.bevel_resolution = 3
    sp = arc_data.splines.new("POLY")
    sp.points.add(39)
    for i in range(40):
        s = i / 39.0
        sp.points[i].co = (0.0, 9.5 * s, 5.8 * s - 1.8 * s * s, 1.0)
    arc_obj = bpy.data.objects.new("LabLaunchArcObj", arc_data)
    mat_arc = bpy.data.materials.new("Mat_Lab_Arc")
    mat_arc.use_nodes = True
    bs_a = mat_arc.node_tree.nodes["Principled BSDF"]
    bs_a.inputs["Emission Color"].default_value = (1.0, 0.78, 0.25, 1.0)
    bs_a.inputs["Emission Strength"].default_value = 4.2
    arc_obj.data.materials.append(mat_arc)
    arc_obj.hide_render = True
    scene.collection.objects.link(arc_obj)

    for nm, pos, col, eng, sz in [
        ("ScopeRingKey", (-3.5, 5.5, 6.2), (1.0, 0.95, 0.86), 65.0, 4.2),
        ("CoolLabRim", (5.2, -4.5, 3.8), (0.55, 0.82, 1.0), 52.0, 3.5),
        ("SpecKick", (-4.8, -2.5, 2.6), (1.0, 0.86, 0.65), 35.0, 2.8),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy, ld.color, ld.size = eng, col, sz
        lo = bpy.data.objects.new(nm, ld)
        aim_light_at(lo, pos, (0.0, 0.0, 0.0))
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("LabCam")
    cam_d.lens = 75.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.05
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("LabCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "nymph": nymph,
        "tendon": tendon,
        "forceps": forceps,
        "arc_data": arc_data,
        "arc_obj": arc_obj,
        "anim_objs": [nymph["rig"], nymph["hind_L"], nymph["hind_R"], tendon, forceps],
        "prev_eul": None,
    }


def update_S07(ctx, f):
    """S07 (f 844..1049, 28.13..34.97s): Surgical micro-forceps enters & gently pulls ONLY ONE tendon on dead nymph!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 844.0) / 205.0))
    ctx["arc_obj"].hide_render = True

    reach = smoothstep(0.05, 0.52, u)
    pull = smoothstep(0.55, 0.98, u)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, 0.0, 0.0)
    # Slight supine-tilted lab dissection angle so BOTH hindlegs & left tendon are clearly visible!
    rig.rotation_euler = (0.12, 0.32, -0.45)

    # Forceps descends to hook ONLY the left tendon (-0.36, 0.25, 0.12), then pulls +Z/+Y gently!
    tip_x = lerp(-2.4, -0.36, reach) - 0.12 * pull
    tip_y = lerp(1.8, 0.22, reach) + 0.28 * pull
    tip_z = lerp(2.2, 0.18, reach) + 0.24 * pull
    ctx["forceps"].location = (tip_x, tip_y, tip_z)
    ctx["forceps"].rotation_euler = (0.45, -0.52, -0.35)
    ctx["tendon"].location = (0.18, 0.25 + 0.22 * pull, -0.22 + 0.18 * pull)

    # Because of the gears, pulling ONLY the left tendon begins cocking BOTH hindlegs in 1:1 lockstep!
    ctx["nymph"]["hind_L"].rotation_euler = (0.28 * pull, 0.0, 0.0)
    ctx["nymph"]["hind_R"].rotation_euler = (0.28 * pull, 0.0, 0.0)

    cam_pos = (lerp(-8.8, -6.2, u), lerp(9.2, 6.8, u), lerp(5.4, 3.6, u))
    target = (-0.25, 0.10, 0.12)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.015 * math.sin(t * 1.4), t=t, handheld_amp=0.0022, prev_euler=ctx["prev_eul"], seed=7.1
    )
    ctx["cam_d"].lens = lerp(68.0, 78.0, u)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.85


def update_S08(ctx, f):
    """S08 (f 1050..1245, 35.00..41.50s): Both legs snap together & launch dead nymph at 400G in 2ms (f=1142)!"""
    t = f / 30.0
    t_snap = 1142.0 / 30.0  # 38.067s exact ("hitting four hundred G's in two milliseconds")

    rig = ctx["nymph"]["rig"]
    hl = ctx["nymph"]["hind_L"]
    hr = ctx["nymph"]["hind_R"]

    if t < t_snap:
        u_pre = max(0.0, min(1.0, (t - 35.0) / (t_snap - 35.0)))
        pull = 1.0 + 0.35 * smoothstep(0.0, 0.95, u_pre)
        rig.location = (0.0, 0.0, -0.04 * u_pre)
        rig.rotation_euler = (0.12, 0.32 * (1.0 - 0.5 * u_pre), -0.45)
        ctx["forceps"].location = (-0.48 - 0.10 * u_pre, 0.50 + 0.15 * u_pre, 0.42 + 0.18 * u_pre)
        ctx["forceps"].rotation_euler = (0.45, -0.52, -0.35)
        hl.rotation_euler = (0.38 * pull, 0.0, 0.0)
        hr.rotation_euler = (0.38 * pull, 0.0, 0.0)
        ctx["arc_obj"].hide_render = True
        trauma = 0.0
    else:
        fly_t = t - t_snap
        s = min(1.0, (fly_t / 3.35) ** 0.72)
        snap = smoothstep(0.0, 0.08, fly_t)
        hl.rotation_euler = (lerp(0.51, -1.32, snap), 0.0, 0.0)
        hr.rotation_euler = (lerp(0.51, -1.32, snap), 0.0, 0.0)

        # Pure straight arrow-true ballistic launch (ZERO yaw spin because gears locked both legs!)
        rig.location = (0.0, 9.5 * s, 5.8 * s - 1.8 * s * s)
        rig.rotation_euler = (-0.42 + 0.35 * s, 0.0, 0.0)
        ctx["forceps"].location = (-0.85, 0.65, 0.72)

        ctx["arc_obj"].hide_render = False
        ctx["arc_data"].bevel_factor_start = max(0.0, s - 0.35)
        ctx["arc_data"].bevel_factor_end = s
        trauma = 0.65 * math.exp(-fly_t * 4.5)

    lock = smoothstep(t_snap, t_snap + 0.22, t)
    npos = rig.location
    cam_pos = (
        lerp(-6.4, -7.8, lock),
        lerp(6.2, npos.y - 5.8, lock),
        lerp(3.2, npos.z + 2.2, lock),
    )
    target = (lerp(-0.15, npos.x, lock), lerp(0.15, npos.y, lock), lerp(0.10, npos.z, lock))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.0, t=t, handheld_amp=0.0028, trauma=trauma, prev_euler=ctx["prev_eul"], seed=8.2
    )
    ctx["cam_d"].lens = lerp(76.0, 64.0, lock)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.92


# ==============================================================================
# SCENE C: FINAL MOLT INTO WINGED ADULT & SHEDDING GEARS (`S09`, `S10`, `S12` Launch)
# ==============================================================================

def build_scene_molt_and_adult(res_x, res_y, samples):
    ctx = build_scene_macro_leaf(res_x, res_y, samples, with_spin_trail=False)
    scene = ctx["scene"]

    # Attach sculpted adult veined hemelytra forewings onto the emerging adult rig!
    mat_wing = build_chitin_cuticle_material("Mat_Adult_Hemelytra", dark_joints=False)
    wing_L = import_ply_smooth(f"{MESH_DIR}/adult_forewing_L_v17.ply", "Adult_Wing_L")
    wing_R = import_ply_smooth(f"{MESH_DIR}/adult_forewing_R_v17.ply", "Adult_Wing_R")
    for w_obj in (wing_L, wing_R):
        w_obj.data.materials.append(mat_wing)
        w_obj.parent = ctx["nymph"]["rig"]

    # Translucent ghost-pearlescent shed nymphal exuviae shell + 2 detached golden gear strips!
    exuviae = import_ply_smooth(f"{MESH_DIR}/nymph_body_v16.ply", "Shed_Exuviae_Shell")
    mat_ghost = bpy.data.materials.new("Mat_Shed_Exuviae")
    mat_ghost.use_nodes = True
    bs_gh = mat_ghost.node_tree.nodes["Principled BSDF"]
    bs_gh.inputs["Base Color"].default_value = (0.92, 0.90, 0.84, 1.0)
    bs_gh.inputs["Roughness"].default_value = 0.24
    bs_gh.inputs["Transmission Weight"].default_value = 0.72
    bs_gh.inputs["Subsurface Weight"].default_value = 0.45
    bs_gh.inputs["IOR"].default_value = 1.48
    bs_gh.inputs["Alpha"].default_value = 0.76
    exuviae.data.materials.append(mat_ghost)

    mat_shed_gear = build_sem_shader("Mat_Shed_Amber_Gear", (0.08, 0.04, 0.01), (0.85, 0.56, 0.16), (1.0, 0.92, 0.65), 0.75, 55.0)
    shed_gear_L = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_L_v16.ply", "Shed_Gear_L")
    shed_gear_R = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_R_v16.ply", "Shed_Gear_R")
    for sg in (shed_gear_L, shed_gear_R):
        sg.scale = (0.36, 0.36, 0.36)
        sg.data.materials.append(mat_shed_gear)

    # Golden 700G hyper-launch streak for S12
    arc700_d = bpy.data.curves.new("Hyper700GArc", type="CURVE")
    arc700_d.dimensions = "3D"
    arc700_d.bevel_depth = 0.042
    arc700_d.bevel_resolution = 3
    sp = arc700_d.splines.new("POLY")
    sp.points.add(39)
    for i in range(40):
        s = i / 39.0
        sp.points[i].co = (0.0, 12.5 * s, 7.2 * s - 1.5 * s * s, 1.0)
    arc700_o = bpy.data.objects.new("Hyper700GArcObj", arc700_d)
    mat_700 = bpy.data.materials.new("Mat_700G_Streak")
    mat_700.use_nodes = True
    bs_7 = mat_700.node_tree.nodes["Principled BSDF"]
    bs_7.inputs["Emission Color"].default_value = (0.35, 0.95, 1.0, 1.0)
    bs_7.inputs["Emission Strength"].default_value = 5.5
    arc700_o.data.materials.append(mat_700)
    arc700_o.hide_render = True
    scene.collection.objects.link(arc700_o)

    ctx.update(
        {
            "wing_L": wing_L,
            "wing_R": wing_R,
            "exuviae": exuviae,
            "shed_gear_L": shed_gear_L,
            "shed_gear_R": shed_gear_R,
            "arc700_d": arc700_d,
            "arc700_o": arc700_o,
        }
    )
    ctx["anim_objs"].extend([wing_L, wing_R, exuviae, shed_gear_L, shed_gear_R])
    return ctx


def update_S09(ctx, f):
    """S09 (f 1246..1321, 41.53..44.03s): 'Wait. On its final molt into adulthood...' Dorsal ecdysial emergence!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 1246.0) / 75.0))
    ctx["arc700_o"].hide_render = True
    # Hold eerie stillness during Villeneuve Vacuum ("Wait." 41.53..42.35s), then emerge!
    emerge = smoothstep(42.32, 44.00, t)

    update_macro_pollen_motes(ctx["motes"], t)
    ctx["leaf_pivot"].rotation_euler = (0.010 * math.sin(t * 1.8), 0.0, 0.0)

    # Shed translucent shell stays anchored behind while adult rises forward & unfurls forewings!
    ctx["exuviae"].location = (0.0, -0.35 * emerge, -0.06 * emerge)
    ctx["exuviae"].rotation_euler = (-0.06 * emerge, 0.0, -0.32)
    ctx["exuviae"].scale = (1.03, 1.02, 1.01)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, +0.95 * emerge, +0.32 * emerge)
    rig.rotation_euler = (0.08 * emerge, 0.0, -0.32)

    wing_unfurl = smoothstep(0.25, 1.0, emerge)
    ctx["wing_L"].scale = (0.35 + 0.65 * wing_unfurl,) * 3
    ctx["wing_R"].scale = (0.35 + 0.65 * wing_unfurl,) * 3
    ctx["wing_L"].rotation_euler = (0.0, -0.22 * (1.0 - wing_unfurl), -0.18 * (1.0 - wing_unfurl))
    ctx["wing_R"].rotation_euler = (0.0, +0.22 * (1.0 - wing_unfurl), +0.18 * (1.0 - wing_unfurl))

    ctx["shed_gear_L"].scale = (0.001, 0.001, 0.001)
    ctx["shed_gear_R"].scale = (0.001, 0.001, 0.001)

    cam_pos = (lerp(-9.6, -7.8, u), lerp(8.8, 7.4, u), lerp(3.4, 2.9, u))
    target = (0.0, 0.35 * emerge, 0.25 + 0.15 * emerge)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.0, t=t, handheld_amp=0.0022, prev_euler=ctx["prev_eul"], seed=9.1
    )
    ctx["cam_d"].lens = lerp(70.0, 78.0, u)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.72


def update_S10(ctx, f):
    """S10 (f 1322..1392, 44.07..46.40s): '...it throws every single gear away.' Shed gears tumble in bullet-time!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 1322.0) / 70.0))
    s = speed_ramp_progress(u, slow_start=0.15, slow_end=0.75, slow_factor=0.35)
    ctx["arc700_o"].hide_render = True

    update_macro_pollen_motes(ctx["motes"], t)

    # Winged adult stands proudly in soft background while foreground shed gears tumble away!
    rig = ctx["nymph"]["rig"]
    rig.location = (0.25, 1.85 + 0.35 * s, 0.18)
    rig.rotation_euler = (0.02, 0.0, -0.35)
    ctx["wing_L"].scale = (1.0, 1.0, 1.0)
    ctx["wing_R"].scale = (1.0, 1.0, 1.0)

    ctx["exuviae"].location = (-0.35 - 0.55 * s, -1.15 - 0.85 * s, -0.05 + 0.25 * s)
    ctx["exuviae"].rotation_euler = (-0.25 - 0.5 * s, 0.4 * s, -0.55)

    # Twin golden-amber shed trochanter gear strips tumbling cleanly in mid-ground beside the winged adult!
    ctx["shed_gear_L"].scale = (0.24, 0.24, 0.24)
    ctx["shed_gear_R"].scale = (0.22, 0.22, 0.22)
    ctx["shed_gear_L"].location = (lerp(-0.45, -1.15, s), lerp(1.0, 2.35, s), lerp(0.45, 1.18, s) - 0.35 * s * s)
    ctx["shed_gear_R"].location = (lerp(+0.45, +1.05, s), lerp(0.85, 2.15, s), lerp(0.38, 0.95, s) - 0.30 * s * s)
    # Orient curved 11-tooth rims toward camera while tumbling gracefully!
    ctx["shed_gear_L"].rotation_euler = (1.35 + 1.1 * s, 0.45 * s, 3.14 + 1.2 * s)
    ctx["shed_gear_R"].rotation_euler = (1.45 - 0.9 * s, -0.55 * s, -1.1 * s)

    cam_pos = (lerp(-5.4, -4.6, u), lerp(9.4, 10.2, u), lerp(2.6, 2.9, u))
    target = (0.0, lerp(1.6, 2.1, s), lerp(0.45, 0.68, s))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.03 * math.sin(u * math.pi), t=t, handheld_amp=0.0025, prev_euler=ctx["prev_eul"], seed=10.2
    )
    ctx["cam_d"].lens = 74.0
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.78


# ==============================================================================
# SCENE D: BROKEN TOOTH HYPOTHESIS (`S11`) & ADULT FRICTION PADS (`S12A` + `S12B`)
# ==============================================================================

def build_scene_broken_tooth_and_pads(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.22, glare_strength=0.30)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.52,
        rot_z=2.4,
        bg_override_color=(0.007, 0.009, 0.015),
    )

    mat_gear = build_sem_shader("Mat_Chitin_Gear_Fracture", (0.035, 0.020, 0.008), (0.64, 0.44, 0.16), (1.0, 0.92, 0.68), 0.36, 68.0)
    mat_shard = build_sem_shader("Mat_Broken_Shard", (0.06, 0.022, 0.010), (0.88, 0.48, 0.18), (1.0, 0.90, 0.65), 0.65, 65.0)
    mat_pad = build_sem_shader("Mat_Friction_Pad", (0.015, 0.05, 0.08), (0.14, 0.56, 0.78), (0.72, 0.98, 1.0), 0.52, 85.0)

    intact_L = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_L_v16.ply", "Intact_Troch_L")
    broken_L = import_ply_smooth(f"{MESH_DIR}/broken_trochanter_L_v17.ply", "Broken_Troch_L")
    troch_R = import_ply_smooth(f"{MESH_DIR}/sem_trochanter_R_v16.ply", "Troch_R")
    shard = import_ply_smooth(f"{MESH_DIR}/sheared_tooth_shard_v17.ply", "Sheared_Tooth_Shard")

    for g in (intact_L, broken_L, troch_R):
        g.data.materials.append(mat_gear)
    shard.data.materials.append(mat_shard)

    pad_L = import_ply_smooth(f"{MESH_DIR}/adult_friction_pad_L_v17.ply", "Friction_Pad_L")
    pad_R = import_ply_smooth(f"{MESH_DIR}/adult_friction_pad_R_v17.ply", "Friction_Pad_R")
    pad_L.data.materials.append(mat_pad)
    pad_R.data.materials.append(mat_pad)

    for nm, pos, col, eng, sz in [
        ("KeyMain", (-3.5, -4.8, 3.0), (1.0, 0.92, 0.78), 46.0, 3.2),
        ("AlertRim", (4.0, 2.0, 2.2), (1.0, 0.36, 0.28), 42.0, 2.8),
        ("CyanFill", (-2.5, 2.8, -2.0), (0.28, 0.85, 1.0), 34.0, 3.0),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy, ld.color, ld.size = eng, col, sz
        lo = bpy.data.objects.new(nm, ld)
        aim_light_at(lo, pos, (0.0, 0.0, 0.0))
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("FractureCam")
    cam_d.lens = 78.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.05
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("FractureCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "intact_L": intact_L,
        "broken_L": broken_L,
        "troch_R": troch_R,
        "shard": shard,
        "pad_L": pad_L,
        "pad_R": pad_R,
        "anim_objs": [intact_L, broken_L, troch_R, shard, pad_L, pad_R],
        "prev_eul": None,
    }


def update_S11(ctx, f):
    """S11 (f 1393..1634, 46.43..54.47s): Single tooth fractures off at f=1540 -> broken gears slip & jam for life!"""
    t = f / 30.0
    t_break = 1540.0 / 30.0  # 51.33s ("while an adult is stuck with broken gears for life")
    u = max(0.0, min(1.0, (f - 1393.0) / 241.0))

    ctx["pad_L"].scale = (0.001, 0.001, 0.001)
    ctx["pad_R"].scale = (0.001, 0.001, 0.001)
    ctx["troch_R"].location = (+0.955, 0.0, 0.0)
    ctx["troch_R"].scale = (1.0, 1.0, 1.0)

    if t < t_break:
        # Smooth healthy meshing before tooth shears!
        ctx["intact_L"].location = (-0.955, 0.0, 0.0)
        ctx["intact_L"].scale = (1.0, 1.0, 1.0)
        ctx["broken_L"].scale = (0.001, 0.001, 0.001)
        ctx["shard"].scale = (0.001, 0.001, 0.001)

        ang = 0.28 * math.sin((t - 46.43) * 2.2)
        ctx["intact_L"].rotation_euler = (0.0, +ang, 0.0)
        ctx["troch_R"].rotation_euler = (0.0, -ang, 0.0)
        trauma = 0.0
    else:
        # Instant swap to fractured trochanter + flying sheared tooth shard + slipping/jamming gears!
        bt = t - t_break
        s = speed_ramp_progress(min(1.0, bt / 3.1), slow_start=0.05, slow_end=0.60, slow_factor=0.32)
        ctx["intact_L"].scale = (0.001, 0.001, 0.001)
        ctx["broken_L"].location = (-0.955, 0.0, 0.0)
        ctx["broken_L"].scale = (1.0, 1.0, 1.0)

        ctx["shard"].scale = (0.95, 0.95, 0.95)
        # Sheared shark-fin tooth wedge flies upward-outward IN THE FOCAL PLANE right above the missing gap!
        ctx["shard"].location = (-0.06 + 0.36 * s, -0.18 - 0.18 * s, 0.08 + 0.58 * s - 0.32 * s * s)
        ctx["shard"].rotation_euler = (1.55 + 2.8 * s, -3.4 * s, 2.2 * s)

        # Right gear slips violently past the missing tooth gap while Left gear shudders!
        ctx["broken_L"].rotation_euler = (0.0, 0.04 * math.sin(bt * 38.0), 0.0)
        ctx["troch_R"].rotation_euler = (0.0, -0.58 * smoothstep(0.0, 0.45, s) + 0.05 * math.sin(bt * 32.0), 0.0)
        trauma = 0.72 * math.exp(-bt * 4.2)

    cam_pos = (lerp(-0.45, +0.35, u), lerp(-3.85, -3.15, smoothstep(0.2, 0.8, u)), lerp(0.32, -0.18, u))
    target = (0.0, -0.10, 0.0)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=-0.05 * smoothstep(t_break, t_break + 0.4, t), t=t, handheld_amp=0.0024, trauma=trauma, prev_euler=ctx["prev_eul"], seed=11.3
    )
    ctx["cam_d"].lens = 80.0
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 1.8


def update_S12(ctx, f):
    """S12 (f 1635..1812, 54.50..60.40s): Winged adult presses friction pads & blasts off at 700 G's (f=1722)!"""
    t = f / 30.0
    t_blast = 1722.0 / 30.0  # 57.40s ("launching even faster at seven hundred G's!")
    u = max(0.0, min(1.0, (f - 1635.0) / 177.0))

    ctx["exuviae"].scale = (0.001, 0.001, 0.001)
    ctx["shed_gear_L"].scale = (0.001, 0.001, 0.001)
    ctx["shed_gear_R"].scale = (0.001, 0.001, 0.001)
    ctx["wing_L"].scale = (1.0, 1.0, 1.0)
    ctx["wing_R"].scale = (1.0, 1.0, 1.0)

    update_macro_pollen_motes(ctx["motes"], t, wind_impulse=(0.0, 0.65 * max(0.0, t - t_blast), 0.0))
    recoil = damped_recoil_spring(t, t_blast, amplitude=0.085, freq_hz=8.5, zeta=0.20)
    ctx["leaf_pivot"].rotation_euler = (-recoil, 0.0, 0.0)

    rig = ctx["nymph"]["rig"]
    hl, hr = ctx["nymph"]["hind_L"], ctx["nymph"]["hind_R"]

    if t < t_blast:
        clamp = smoothstep(54.55, t_blast - 0.04, t)
        # Press hindleg bases tightly inward (friction pad clamping!) + deep 700G crouch
        rig.location = (0.0, 0.0, -0.14 * clamp)
        rig.rotation_euler = (-0.10 * clamp, 0.0, -0.25)
        hl.location = (-0.30 + 0.08 * clamp, -0.22, -0.18)
        hr.location = (+0.30 - 0.08 * clamp, -0.22, -0.18)
        hl.rotation_euler = (0.36 * clamp, 0.0, 0.0)
        hr.rotation_euler = (0.36 * clamp, 0.0, 0.0)
        ctx["arc700_o"].hide_render = True
        trauma = 0.0
    else:
        bt = t - t_blast
        s = min(1.0, (bt / 2.95) ** 0.65)
        snap = smoothstep(0.0, 0.06, bt)
        hl.rotation_euler = (lerp(0.36, -1.42, snap), 0.0, 0.0)
        hr.rotation_euler = (lerp(0.36, -1.42, snap), 0.0, 0.0)
        ctx["wing_L"].rotation_euler = (0.0, -0.28 * snap, -0.22 * snap)
        ctx["wing_R"].rotation_euler = (0.0, +0.28 * snap, +0.22 * snap)

        rig.location = (0.0, 12.5 * s, 7.2 * s - 1.5 * s * s)
        rig.rotation_euler = (-0.48 + 0.28 * s, 0.0, 0.0)
        ctx["arc700_o"].hide_render = False
        ctx["arc700_d"].bevel_factor_start = max(0.0, s - 0.38)
        ctx["arc700_d"].bevel_factor_end = s
        trauma = 0.85 * math.exp(-bt * 4.8)

    lock = smoothstep(t_blast, t_blast + 0.18, t)
    npos = rig.location
    # Start ultra-tight on hindleg friction clamp, then whip-pull into blistering 700G chase!
    cam_pos = (
        lerp(-5.4, -7.2, lock),
        lerp(5.2, npos.y - 6.2, lock),
        lerp(1.45, npos.z + 1.85, lock),
    )
    target = (lerp(0.0, npos.x, lock), lerp(-0.15, npos.y, lock), lerp(-0.08, npos.z, lock))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.0, t=t, handheld_amp=0.0032, trauma=trauma, prev_euler=ctx["prev_eul"], seed=12.4
    )
    ctx["cam_d"].lens = lerp(78.0, 58.0, lock)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 0.78


# ==============================================================================
# SCENE E: SHARK-FIN FILLET BLUEPRINT (`S13`) & 1957->2013 DISCOVERY (`S14`)
# ==============================================================================

def build_scene_fillet_and_history(res_x, res_y, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_v17(scene, res_x, res_y, samples, exposure=0.20, glare_strength=0.28)
    setup_hdri_world(
        scene,
        f"{ASSET_DIR}/hdr/ferndale_studio_04_1k.hdr",
        strength=0.62,
        rot_z=2.75,
        bg_override_color=(0.008, 0.012, 0.020),
    )

    mat_tooth = build_sem_shader("Mat_SharkFin_Hero", (0.032, 0.020, 0.008), (0.68, 0.46, 0.18), (1.0, 0.94, 0.72), 0.36, 58.0)
    hero_teeth = import_ply_smooth(f"{MESH_DIR}/shark_fin_fillet_hero_v17.ply", "SharkFin_Fillet_Hero")
    hero_teeth.data.materials.append(mat_tooth)

    fillet_arc = import_ply_smooth(f"{MESH_DIR}/fillet_radius_arc_v17.ply", "Fillet_Radius_Arc")
    mat_cyan_glow = bpy.data.materials.new("Mat_Fillet_Glow")
    mat_cyan_glow.use_nodes = True
    bs_fg = mat_cyan_glow.node_tree.nodes["Principled BSDF"]
    bs_fg.inputs["Base Color"].default_value = (0.2, 0.95, 1.0, 1.0)
    bs_fg.inputs["Emission Color"].default_value = (0.15, 0.90, 1.0, 1.0)
    bs_fg.inputs["Emission Strength"].default_value = 7.5
    fillet_arc.data.materials.append(mat_cyan_glow)

    # Vintage 1957 Brass Magnifier Ring + Modern 2013 Multi-Coated Cinema Lens Element for S14!
    bpy.ops.mesh.primitive_torus_add(major_radius=1.55, minor_radius=0.11, major_segments=64, minor_segments=24, location=(0.0, -1.65, 0.20))
    brass_ring = bpy.context.active_object
    brass_ring.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    for p in brass_ring.data.polygons:
        p.use_smooth = True
    mat_brass = bpy.data.materials.new("Mat_1957_Brass")
    mat_brass.use_nodes = True
    bs_br = mat_brass.node_tree.nodes["Principled BSDF"]
    bs_br.inputs["Base Color"].default_value = (0.88, 0.62, 0.22, 1.0)
    bs_br.inputs["Metallic"].default_value = 0.94
    bs_br.inputs["Roughness"].default_value = 0.23
    brass_ring.data.materials.append(mat_brass)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.48, location=(0.0, -1.65, 0.20))
    lens_glass = bpy.context.active_object
    lens_glass.scale = (1.0, 0.14, 1.0)
    for p in lens_glass.data.polygons:
        p.use_smooth = True
    mat_lens = bpy.data.materials.new("Mat_Optical_Crown_Glass")
    mat_lens.use_nodes = True
    bs_ln = mat_lens.node_tree.nodes["Principled BSDF"]
    bs_ln.inputs["Base Color"].default_value = (0.88, 0.96, 1.0, 1.0)
    bs_ln.inputs["Roughness"].default_value = 0.03
    bs_ln.inputs["Transmission Weight"].default_value = 0.92
    bs_ln.inputs["IOR"].default_value = 1.02
    bs_ln.inputs["Coat Weight"].default_value = 0.65
    lens_glass.data.materials.append(mat_lens)

    key_d = bpy.data.lights.new("Warm1957Key", type="AREA")
    key_d.energy, key_d.color, key_d.size = 55.0, (1.0, 0.86, 0.62), 3.6
    key_l = bpy.data.objects.new("Warm1957Key", key_d)
    aim_light_at(key_l, (-3.6, -4.5, 3.2), (0.0, 0.0, 0.2))
    scene.collection.objects.link(key_l)

    rim_d = bpy.data.lights.new("Modern2013Rim", type="AREA")
    rim_d.energy, rim_d.color, rim_d.size = 52.0, (0.32, 0.86, 1.0), 3.0
    rim_l = bpy.data.objects.new("Modern2013Rim", rim_d)
    aim_light_at(rim_l, (3.8, 2.5, 2.6), (0.0, 0.0, 0.2))
    scene.collection.objects.link(rim_l)

    cam_d = bpy.data.cameras.new("BlueprintCam")
    cam_d.lens = 75.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.05
    cam_d.dof.use_dof = True
    cam = bpy.data.objects.new("BlueprintCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return {
        "scene": scene,
        "cam": cam,
        "cam_d": cam_d,
        "hero_teeth": hero_teeth,
        "fillet_arc": fillet_arc,
        "brass_ring": brass_ring,
        "lens_glass": lens_glass,
        "anim_objs": [hero_teeth, fillet_arc, brass_ring, lens_glass],
        "prev_eul": None,
    }


def update_S13(ctx, f):
    """S13 (f 1813..1994, 60.43..66.47s): Sweeping macro showcase of curved root fillet & one-way shark-fin teeth!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 1813.0) / 181.0))

    ctx["brass_ring"].scale = (0.001, 0.001, 0.001)
    ctx["lens_glass"].scale = (0.001, 0.001, 0.001)

    ctx["hero_teeth"].rotation_euler = (0.06 * math.sin(u * math.pi), 0.0, lerp(-0.22, +0.24, smoothstep(0.0, 1.0, u)))
    ctx["fillet_arc"].rotation_euler = ctx["hero_teeth"].rotation_euler
    pulse = 0.85 + 0.25 * math.sin(t * 9.0)
    ctx["fillet_arc"].scale = (1.0, pulse, pulse)

    cam_pos = (lerp(-1.45, +1.25, smoothstep(0.0, 1.0, u)), lerp(-3.9, -3.3, math.sin(u * math.pi)), lerp(0.85, 0.42, u))
    target = (lerp(-0.35, 0.15, u), 0.0, 0.18)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.02 * math.sin(u * math.pi), t=t, handheld_amp=0.0020, prev_euler=ctx["prev_eul"], seed=13.1
    )
    ctx["cam_d"].lens = 76.0
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 1.8


def update_S14(ctx, f):
    """S14 (f 1995..2129, 66.50..70.97s): 1957 brass optical magnifier study -> 2013 high-speed macro focus push!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 1995.0) / 134.0))
    era_shift = smoothstep(0.32, 0.78, u)

    ctx["hero_teeth"].rotation_euler = (0.0, 0.0, lerp(-0.18, 0.18, u))
    ctx["fillet_arc"].rotation_euler = ctx["hero_teeth"].rotation_euler
    ctx["fillet_arc"].scale = (era_shift, era_shift, era_shift)

    # Camera frames the 1957 brass magnifier ring cleanly around all 3 teeth, then dollies smoothly toward 2013 teeth!
    ctx["brass_ring"].scale = (1.08, 1.08, 1.08)
    ctx["lens_glass"].scale = (1.08, 0.06, 1.08)
    ctx["brass_ring"].location = (0.0, -1.65, 0.22)
    ctx["lens_glass"].location = (0.0, -1.65, 0.22)
    ctx["brass_ring"].rotation_euler = (math.radians(90.0), 0.22 * (1.0 - era_shift), 0.0)

    cam_pos = (lerp(-0.55, 0.0, era_shift), lerp(-7.2, -4.2, smoothstep(0.0, 1.0, u)), lerp(0.65, 0.35, era_shift))
    target = (0.0, -0.35 * (1.0 - era_shift), 0.22)
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.0, t=t, handheld_amp=0.0020, prev_euler=ctx["prev_eul"], seed=14.2
    )
    ctx["cam_d"].lens = lerp(64.0, 74.0, era_shift)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = 2.4


# ==============================================================================
# SCENE F: BOTANICAL GARDEN CRANE (`S15`) & SEAMLESS MOBIUS LOOP (`S16` -> `S01A` f=0!)
# ==============================================================================

def update_S15(ctx, f):
    """S15 (f 2130..2229, 71.00..74.30s): 'Which creature's hidden machine should we open next?' Wide-to-macro garden glide!"""
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 2130.0) / 99.0))
    k = smoothstep(0.0, 1.0, u)

    sway = 0.014 * math.sin(t * 1.9)
    ctx["leaf_pivot"].rotation_euler = (sway, 0.008 * math.cos(t * 1.5), 0.0)
    update_macro_pollen_motes(ctx["motes"], t)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, 0.0, 4.5 * sway)
    rig.rotation_euler = (sway, 0.0, -0.36)

    # Sweeping botanical garden crane descending through sunlit bokeh foliage toward the leaf
    angle = lerp(-1.55, -1.12, k)
    radius = lerp(28.5, 19.8, k)
    cam_pos = (radius * math.sin(angle), radius * math.cos(angle), lerp(9.2, 4.6, k))
    target = (lerp(-1.2, -0.35, k), lerp(-0.8, 0.10, k), lerp(1.2, 0.28, k))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.02 * math.sin(t * 1.4), t=t, handheld_amp=0.0032, prev_euler=ctx["prev_eul"], seed=15.1
    )
    ctx["cam_d"].lens = lerp(52.0, 62.0, k)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = lerp(1.15, 0.78, k)


def update_S16(ctx, f):
    """
    S16 (f 2230..2297, 74.33..76.57s): 'Look closely before it leaps, because...'
    Converges at `f=2297` (`u=1.0`) onto the EXACT mathematical pose, camera position, lens,
    and f-stop of `S01A` (`f=0000`) for a 100% invisible Mobius loop!
    """
    t = f / 30.0
    u = max(0.0, min(1.0, (f - 2230.0) / 67.0))
    k = smoothstep(0.0, 1.0, u)
    damp = 1.0 - k  # Damps sway & handheld shake smoothly to 0 at f=2297 so f=2297 -> f=0000 matches!

    sway = 0.012 * math.sin(t * 2.1) * damp
    ctx["leaf_pivot"].rotation_euler = (sway, 0.0, 0.0)
    update_macro_pollen_motes(ctx["motes"], t * damp)

    rig = ctx["nymph"]["rig"]
    rig.location = (0.0, 0.0, 4.5 * sway)
    rig.rotation_euler = (sway, 0.0, -0.36)
    ctx["nymph"]["hind_L"].rotation_euler = (0.0, 0.0, 0.0)
    ctx["nymph"]["hind_R"].rotation_euler = (0.0, 0.0, 0.0)

    # Exact S01A f=0000 target state: angle=-0.88, radius=16.2, z=2.85, target=(-0.18, 0.05, 0.14), lens=65.0, fstop=0.68
    angle = lerp(-1.12, -0.88, k)
    radius = lerp(19.8, 16.2, k)
    cam_pos = (radius * math.sin(angle), radius * math.cos(angle), lerp(4.6, 2.85, k))
    target = (lerp(-0.35, -0.18, k), lerp(0.10, 0.05, k), lerp(0.28, 0.14, k))
    ctx["prev_eul"], dist = aim_camera_with_shake(
        ctx["cam"], cam_pos, target, roll=0.0, t=t, handheld_amp=0.0030 * damp, prev_euler=ctx["prev_eul"], seed=1.1
    )
    ctx["cam_d"].lens = lerp(62.0, 65.0, k)
    ctx["cam_d"].dof.focus_distance = dist
    ctx["cam_d"].dof.aperture_fstop = lerp(0.78, 0.68, k)


# ==============================================================================
# SHOT REGISTRY & BATCH / LOOKDEV RUNNER (`S05 .. S16`, spp=3 adaptive OIDN)
# ==============================================================================

ACTS2TO4_SPECS = {
    "S05": (552, 713, "neural_sem", update_S05, 0.22, 2),
    "S06": (714, 843, "neural_sem", update_S06, 0.24, 2),
    "S07": (844, 1049, "cambridge_lab", update_S07, 0.20, 2),
    "S08": (1050, 1245, "cambridge_lab", update_S08, 0.25, 2),
    "S09": (1246, 1321, "molt_adult", update_S09, 0.20, 2),
    "S10": (1322, 1392, "molt_adult", update_S10, 0.24, 2),
    "S11": (1393, 1634, "fracture", update_S11, 0.24, 2),
    "S12": (1635, 1812, "molt_adult", update_S12, 0.26, 2),
    "S13": (1813, 1994, "fillet_hist", update_S13, 0.20, 2),
    "S14": (1995, 2129, "fillet_hist", update_S14, 0.22, 2),
    "S15": (2130, 2229, "macro_leaf", update_S15, 0.22, 2),
    "S16": (2230, 2297, "macro_leaf", update_S16, 0.20, 2),
}


def build_ctx(kind, res_x, res_y, spp):
    if kind == "neural_sem":
        return build_scene_neural_sem(res_x, res_y, spp)
    if kind == "cambridge_lab":
        return build_scene_cambridge_lab(res_x, res_y, spp)
    if kind == "molt_adult":
        return build_scene_molt_and_adult(res_x, res_y, spp)
    if kind == "fracture":
        return build_scene_broken_tooth_and_pads(res_x, res_y, spp)
    if kind == "fillet_hist":
        return build_scene_fillet_and_history(res_x, res_y, spp)
    if kind == "macro_leaf":
        return build_scene_macro_leaf(res_x, res_y, spp, with_spin_trail=False)
    raise ValueError(kind)


def run_lookdev():
    ensure_all_v17_meshes()
    os.makedirs(FULL_LOOKDEV_DIR, exist_ok=True)
    probes = [
        ("S05", 640, "09_S05_neural_xray_resilin_f0640.png"),
        ("S06", 780, "10_S06_30us_tooth_canyon_f0780.png"),
        ("S07", 970, "11_S07_cambridge_forceps_tendon_f0970.png"),
        ("S08", 1162, "12_S08_dead_nymph_400g_snap_f1162.png"),
        ("S09", 1298, "13_S09_final_molt_emergence_f1298.png"),
        ("S10", 1360, "14_S10_shed_gears_bullettime_f1360.png"),
        ("S11", 1568, "15_S11_broken_tooth_fracture_f1568.png"),
        ("S12", 1742, "16_S12_adult_700g_hyperblast_f1742.png"),
        ("S13", 1900, "17_S13_sharkfin_fillet_hero_f1900.png"),
        ("S14", 2060, "18_S14_1957_brass_to_2013_f2060.png"),
        ("S15", 2180, "19_S15_botanical_garden_crane_f2180.png"),
        ("S16", 2297, "20_S16_mobius_loop_match_f2297.png"),
    ]
    for shot_id, fp, fname in probes:
        t0 = time.time()
        _, _, kind, updater, shutter, spp = ACTS2TO4_SPECS[shot_id]
        ctx = build_ctx(kind, 540, 960, 4)
        sc = ctx["scene"]
        prev_eulers = {}
        objs = list(ctx["anim_objs"]) + [ctx["cam"]]
        ctx["prev_eul"] = None
        for kf in (fp - 1, fp, fp + 1):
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
        sc.frame_set(fp)
        updater(ctx, fp)
        sc.render.filepath = os.path.join(FULL_LOOKDEV_DIR, fname)
        bpy.ops.render.render(write_still=True)
        print(f"[LOOKDEV {shot_id}] {fname} -> {time.time() - t0:.2f}s", flush=True)


def render_shot(shot_id, f_start=None, f_end=None, res_x=540, res_y=960):
    ensure_all_v17_meshes()
    os.makedirs(FULL_FRAME_DIR, exist_ok=True)
    def_s, def_e, kind, updater, shutter, spp = ACTS2TO4_SPECS[shot_id]
    s = def_s if f_start is None else f_start
    e = def_e if f_end is None else f_end

    # Skip already-rendered contiguous slice if 100% present (idempotent batch safety!)
    missing = [f for f in range(s, e + 1) if not os.path.exists(os.path.join(FULL_FRAME_DIR, f"frame_{f:04d}.png"))]
    if not missing:
        print(f"[SKIP {shot_id}] Frames {s}..{e} already 100% rendered!", flush=True)
        return

    t0 = time.time()
    ctx = build_ctx(kind, res_x, res_y, spp)
    print(
        f"[V17.1 {shot_id}] Scene built in {time.time() - t0:.2f}s | Rendering {s}..{e} (spp={spp}, shutter={shutter})",
        flush=True,
    )
    bake_shot_fcurves_and_render(
        scene=ctx["scene"],
        updater_fn=updater,
        ctx=ctx,
        f_start=s,
        f_end=e,
        out_dir=FULL_FRAME_DIR,
        shot_label=shot_id,
        animated_objects=ctx["anim_objs"],
        use_motion_blur=True,
        shutter=shutter,
        samples=spp,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], required=True)
    ap.add_argument("--shot", choices=list(ACTS2TO4_SPECS.keys()), default="S05")
    ap.add_argument("--shots", type=str, default=None, help="Comma-separated list of shots, e.g. S05,S06,S07")
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--res-x", type=int, default=540)
    ap.add_argument("--res-y", type=int, default=960)
    args = ap.parse_args()

    if args.mode == "lookdev":
        run_lookdev()
    elif args.shots:
        for sid in [x.strip() for x in args.shots.split(",") if x.strip()]:
            render_shot(sid, None, None, args.res_x, args.res_y)
    else:
        render_shot(args.shot, args.start, args.end, args.res_x, args.res_y)
