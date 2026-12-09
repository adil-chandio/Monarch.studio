#!/usr/bin/env python3
"""
Bombardier beetle — Act II, the weapon (18 shots, frames 1200-5519)
===================================================================
The film's centrepiece, and the act this engine is actually good at: a glass
cutaway — two reservoirs, a valve, a reaction chamber with a tapered nozzle —
floating over a dark bench. No creature realism required, so no model weakness
to hide.

Shot timing comes from `films/eaten-alive-then-it-fired-from-inside.json`; this
file only decides what each scene looks like. One archetype per scene:

  section - the cutaway, camera orbiting/pushing, organs animated per beat
  beetle  - the whole animal on the bench, turntable or on a mount
  jet     - macro on the nozzle, the jet is the subject

  .venv/bin/python3 .../blender_bombardier_act2.py --mode lookdev --shots S06,S08
  .venv/bin/python3 .../blender_bombardier_act2.py --mode render --frames-dir /tmp/bombardier_build/frames_3d
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "sdk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import bombardier_scene as S  # noqa: E402
from monarch_blender_v16 import macro_kit as K  # noqa: E402
from monarch_blender_v16 import motion_kit as M  # noqa: E402
from monarch_blender_v16.render_backend import configure  # noqa: E402

FPS = 24
FILM = REPO / "films" / "eaten-alive-then-it-fired-from-inside.json"
RES = {"x": 720, "y": 405}
DENOISE = True

# scene slug -> what the camera does and which organs move
SCENE_PLAN = {
    "beetle_turntable": dict(mode="beetle", cam=(40, 62, 28), look=(0, -1, 3.6), lens=78.0,
                             fstop=9.0, beat="idle", spin=True),
    "cycle_repeat": dict(mode="section", cam=(7.0, 15.0, 8.0), look=(0.0, -3.4, 2.6),
                         lens=62.0, fstop=8.5, beat="reopen"),
    "turntable": dict(mode="beetle", cam=(38, 58, 26), look=(0, -1, 3.4), lens=85.0,
                      fstop=11.0, spin=True),
    "cross_section_dive": dict(mode="section", cam=(34, 46, 22), look=(0, -2.2, 2.6),
                               lens=70.0, fstop=13.0, dive=True),
    "tank_peroxide": dict(mode="section", cam=(6.0, 17.5, 9.5), look=(-0.7, -2.2, 2.6),
                          lens=55.0, fstop=9.0, beat="tank"),
    "chamber_enzymes": dict(mode="section", cam=(5.5, 15.0, 8.5), look=(0.0, -4.2, 2.6),
                            lens=58.0, fstop=9.0, beat="chamber"),
    "valve_between": dict(mode="section", cam=(4.2, 9.5, 5.6), look=(0.0, -3.0, 2.55),
                          lens=85.0, fstop=8.0, beat="valve"),
    "catalase_split": dict(mode="section", cam=(7.0, 10.0, 5.4), look=(0.0, -3.6, 2.6),
                           lens=110.0, fstop=8.0, beat="catalase"),
    "peroxidase_burn": dict(mode="section", cam=(7.0, 10.5, 5.2), look=(0.0, -4.0, 2.6),
                            lens=105.0, fstop=8.0, beat="burn"),
    "chamber_heat": dict(mode="section", cam=(8.0, 11.5, 6.0), look=(0.0, -4.2, 2.6),
                         lens=100.0, fstop=8.5, beat="heat"),
    "flash_vapour": dict(mode="section", cam=(9.0, 13.0, 7.0), look=(0.0, -4.2, 2.8),
                         lens=95.0, fstop=9.0, beat="vapour"),
    "valve_slam": dict(mode="section", cam=(6.0, 9.0, 5.0), look=(0.0, -3.0, 2.6),
                       lens=110.0, fstop=8.0, beat="slam"),
    "jet_exit": dict(mode="jet", cam=(5.6, -1.2, 5.2), look=(0.0, -8.2, 2.5),
                     lens=68.0, fstop=8.0, beat="jet"),
    "synchrotron_bench": dict(mode="beetle", cam=(34, 52, 24), look=(0, -1.5, 3.2),
                              lens=90.0, fstop=12.0, xray=True),
    "xray_pulses": dict(mode="section", cam=(5.0, 13.0, 7.2), look=(0.0, -4.4, 2.6),
                        lens=72.0, fstop=8.0, beat="pulses"),
    "pulse_count_graph": dict(mode="section", cam=(10.0, 14.0, 7.0), look=(0.0, -4.0, 2.7),
                              lens=90.0, fstop=11.0, beat="count"),
    "pulse_rate_dial": dict(mode="section", cam=(9.0, 12.0, 6.2), look=(0.0, -3.8, 2.7),
                            lens=95.0, fstop=10.0, beat="rate"),
    "pop_stream": dict(mode="jet", cam=(4.2, 7.0, 3.0), look=(0.0, -6.0, 2.3),
                       lens=120.0, fstop=7.0, beat="stream"),
    "valve_reopen": dict(mode="section", cam=(6.4, 9.4, 5.2), look=(0.0, -3.0, 2.6),
                         lens=110.0, fstop=8.0, beat="reopen"),
    "abdomen_emptying": dict(mode="section", cam=(12.0, 16.0, 8.0), look=(0.0, -3.0, 2.6),
                             lens=85.0, fstop=12.0, beat="empty"),
}


def shot_table() -> dict:
    film = json.loads(FILM.read_text())
    out = {}
    for name, sh in film["shots"].items():
        if sh["start"] < 1200 or sh["start"] > 5519:
            continue
        plan = SCENE_PLAN.get(sh["scene"].replace("-", "_"))
        if not plan:
            continue
        cfg = dict(plan)
        cfg.update(start=sh["start"], end=sh["end"], scene=sh["scene"])
        out[name] = cfg
    return dict(sorted(out.items()))


SHOTS = shot_table()


# ------------------------------------------------------------------ materials
def mats():
    m = S.materials()
    m["bench"] = K.principled("Bench", (0.004, 0.004, 0.005), rough=0.92)
    # the cutaway is an instrument image, not a glass product shot
    m["tank"] = K.xray("TankShell", base=(0.02, 0.022, 0.028), rim=(0.62, 0.86, 1.0),
                       rim_power=2.0, rim_strength=9.0)
    m["steel"] = K.xray("SteelEdge", base=(0.015, 0.015, 0.018), rim=(1.0, 0.72, 0.32),
                        rim_power=2.4, rim_strength=6.0)
    m["peroxide"], m["_level_a"] = K.fluid_vessel("TankPeroxide", fluid=(0.20, 0.95, 0.70),
                                                 level=0.62)
    m["enzyme"], m["_level_b"] = K.fluid_vessel("TankEnzyme", fluid=(1.0, 0.48, 0.10),
                                               level=0.58, rim=(1.0, 0.72, 0.32))
    m["steam"] = K.principled("Steam", (0.9, 0.93, 0.95), rough=0.6,
                              emit=(0.75, 0.82, 0.90), emit_strength=0.8)
    m["hot"] = K.principled("Hot", (1.0, 0.6, 0.2), rough=0.4,
                            emit=(1.0, 0.45, 0.10), emit_strength=18.0)
    m["xray"] = K.principled("XRayShell", (0.55, 0.75, 0.95), rough=0.3,
                             transmission=0.55, emit=(0.35, 0.6, 0.85), emit_strength=0.7)
    return m


def build_section(m, cfg=None):
    cfg = cfg or {}
    """The cutaway: two tanks, a valve, a chamber, a nozzle — floating over a bench."""
    objs = {}
    bpy.ops.mesh.primitive_plane_add(size=34, location=(0, 0, -0.15))
    bench = bpy.context.object
    bench.name = "Bench"
    bench.data.materials.append(m["bench"])

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 16.0, 10.0),
                                     rotation=(math.radians(90), 0, 0))
    back = bpy.context.object
    back.name = "Backdrop"
    back.data.materials.append(m["bench"])

    for name, x in (("tank_a", -1.9), ("tank_b", 1.9)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0,
                                             location=(x, 0.4, 2.6))
        shell = bpy.context.object
        shell.name = name
        shell.scale = (1.05, 1.55, 1.05)
        shell.data.materials.append(m["tank"])
        bpy.ops.object.shade_smooth()

        # The shell is glass; the *fluid* lives inside it as its own body. Painting
        # the shell with the fluid material turned the tanks into glowing balls —
        # an instrument image needs a surface you can see through and a liquid you
        # can see into.
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=0.88,
                                             location=(x, 0.4, 2.6))
        fluid = bpy.context.object
        fluid.name = name + "_fluid"
        fluid.scale = (1.05, 1.42, 1.05)
        fluid.data.materials.append(m["peroxide"] if name == "tank_a" else m["enzyme"])
        bpy.ops.object.shade_smooth()
        objs[name] = fluid
        objs[name + "_shell"] = shell

        # machined hoops: they sit *on* the tank and give the eye a scale cue.
        for hz in (-0.92, 0.34, 1.02):
            bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.042,
                                             major_segments=44, minor_segments=8,
                                             location=(x, 0.4, 2.6 + hz))
            hoop = bpy.context.object
            hoop.name = f"{name}_hoop{int((hz + 2) * 10)}"
            hoop.scale = (1.05, 1.45, 1.0)
            hoop.data.materials.append(m["steel"])
            objs[hoop.name] = hoop

        # feed tube from each tank down to the valve
        p0 = Vector((x * 0.62, -0.9, 2.2))
        p1 = Vector((0.0, -3.0, 2.55))
        d = p1 - p0
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.20, radius2=0.16,
                                        depth=d.length, location=(p0 + p1) / 2)
        tube = bpy.context.object
        tube.name = name + "_tube"
        tube.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        tube.data.materials.append(m["steel"])
        objs[name + "_tube"] = tube

    # valve: a barrel that can rotate shut
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.34, depth=0.62,
                                        location=(0.0, -3.05, 2.55),
                                        rotation=(math.radians(90), 0, 0))
    valve = bpy.context.object
    valve.name = "Valve"
    valve.data.materials.append(m["steel"])
    objs["valve"] = valve

    # chamber with a tapered nozzle
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.95, radius2=0.55, depth=2.6,
                                    location=(0.0, -4.7, 2.55),
                                    rotation=(math.radians(90), 0, 0))
    chamber = bpy.context.object
    chamber.name = "Chamber"
    chamber.data.materials.append(m["tank"])
    bpy.ops.object.shade_smooth()
    objs["chamber"] = chamber

    bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=0.52, radius2=0.20, depth=1.3,
                                    location=(0.0, -6.55, 2.55),
                                    rotation=(math.radians(90), 0, 0))
    nozzle = bpy.context.object
    nozzle.name = "Nozzle"
    nozzle.data.materials.append(m["steel"])
    objs["nozzle"] = nozzle

    # the reaction core: what actually lights up
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.34,
                                         location=(0.0, -4.7, 2.55))
    core = bpy.context.object
    core.name = "ReactionCore"
    core.data.materials.append(m["enzyme"])
    objs["core"] = core

    # the jet leaving the nozzle
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.17, radius2=0.55, depth=2.4,
                                    location=(0.0, -8.3, 2.55),
                                    rotation=(math.radians(-90), 0, 0))
    jet = bpy.context.object
    jet.name = "Jet"
    jet.data.materials.append(m["quinone"])
    jet.scale = (0.001, 0.001, 0.001)
    objs["jet"] = jet

    # vapour puff
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=0.7,
                                         location=(0.0, -4.9, 2.55))
    puff = bpy.context.object
    puff.name = "Vapour"
    puff.data.materials.append(m["steam"])
    puff.scale = (0.001, 0.001, 0.001)
    objs["vapour"] = puff

    if cfg.get("mode") == "jet":
        # the plume has to be the light source of its own shot, or it is a dark cone on black
        glow = bpy.data.materials.new("JetGlow")
        glow.use_nodes = True
        b = glow.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.04, 0.28, 0.62, 1.0)
        b.inputs["Roughness"].default_value = 0.22
        b.inputs["Emission Color"].default_value = (0.20, 0.62, 1.0, 1.0)
        b.inputs["Emission Strength"].default_value = 7.0
        jet.data.materials.clear()
        jet.data.materials.append(glow)
        # a hard side light so the steel nozzle still has an edge
        bpy.ops.object.light_add(type="AREA", location=(3.0, -7.2, 4.6))
        side = bpy.context.object
        side.name = "JetSide"
        side.data.energy = 900.0
        side.data.size = 3.0
        side.data.color = (0.72, 0.86, 1.0)
        side.rotation_euler = (Vector((0.0, -6.6, 2.45)) - side.location).to_track_quat("-Z", "Y").to_euler()
    return objs


def build_beetle_scene(m, cfg):
    bench = K.ground(m["bench"], size=140.0, relief=0.4)
    beetle = S.build_beetle(m)
    if cfg.get("xray"):
        # the shell is replaced by the transparency of the beam: same geometry, other body
        for key in ("elytra",):
            for ob in beetle.get(key, []):
                ob.data.materials.clear()
                ob.data.materials.append(m["xray"])
    return beetle, bench


# ------------------------------------------------------------------ animation
def ease_local(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def animate_section(objs, cfg):
    """Per-beat organ motion. Nothing here is decorative: each beat moves the part it explains."""
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    beat = cfg.get("beat")
    core = objs["core"]
    valve = objs["valve"]
    jet = objs["jet"]
    puff = objs["vapour"]
    core_mat = core.data.materials[0]
    bsdf = next(nd for nd in core_mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    emit_socket = bsdf.inputs["Emission Strength"]   # keyframe the socket, not the node

    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        strength = 0.6
        jet_scale = 0.0
        puff_scale = 0.0
        valve_angle = 0.0

        if beat in ("heat", "burn"):
            strength = 0.6 + 16.0 * min(1.0, t * 1.6)
        elif beat == "vapour":
            strength = 10.0
            puff_scale = 1.0 + 1.9 * min(1.0, t * 2.2)
        elif beat == "slam":
            valve_angle = math.radians(85) * min(1.0, t * 5.0)
            strength = 8.0 * max(0.0, 1.0 - t * 1.4)
        elif beat in ("jet", "stream"):
            strength = 9.0
            jet_scale = min(1.0, t * 2.4)
        elif beat in ("pulses", "count", "rate"):
            # thirteen discrete explosions, which is what the measurement actually says
            phase = (t * 13.0) % 1.0
            strength = 1.0 + 24.0 * math.exp(-phase * 6.0)
            jet_scale = 0.45 + 0.25 * math.exp(-phase * 6.0)
        elif beat == "reopen":
            valve_angle = math.radians(85) * max(0.0, 1.0 - t * 3.0)
            strength = 2.0
        elif beat == "empty":
            strength = max(0.0, 6.0 * (1.0 - t * 1.2))
            jet_scale = max(0.0, 0.6 * (1.0 - t * 1.5))
        elif beat == "tank":
            strength = 0.8 + 1.2 * math.sin(2 * math.pi * 1.5 * t)
        elif beat == "chamber":
            strength = 1.5 + 1.0 * math.sin(2 * math.pi * 2.0 * t)
        elif beat == "valve":
            valve_angle = math.radians(70) * min(1.0, max(0.0, (t - 0.35) * 4.0))
        elif beat == "catalase":
            strength = 2.0 + 8.0 * min(1.0, t * 1.5)

        emit_socket.default_value = strength
        emit_socket.keyframe_insert("default_value", frame=f)

        valve.rotation_euler = (math.radians(90), valve_angle, 0)
        valve.keyframe_insert("rotation_euler", frame=f)

        for idx, key in enumerate(("tank_a_fluid", "tank_b_fluid")):
            fl = objs.get(key)
            if fl is None:
                continue
            fill = 0.62 + 0.30 * ease_local(t)              # the tank empties into the chamber
            slosh = 0.012 * math.sin(2 * math.pi * 1.6 * t + idx)
            fl.scale = (0.84, 1.30, fill)
            fl.location = (fl.location.x + slosh * 0.0, 0.4,
                           2.6 - 0.24 * (fill / 0.92))
            fl.keyframe_insert("scale", frame=f)
            fl.keyframe_insert("location", frame=f)

        sc = max(0.001, jet_scale)
        jet.scale = (sc, sc, sc)
        jet.keyframe_insert("scale", frame=f)

        ps = max(0.001, puff_scale)
        puff.scale = (ps, ps, ps)
        puff.keyframe_insert("scale", frame=f)


def animate_beetle(beetle, cfg, platform=None):
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        if robust := True:
            pass
        for ob in beetle.get("elytra", []) + [beetle["abdomen"]]:
            if cfg.get("spin"):
                ob.rotation_euler = (0, 0, math.radians(28 * (t - 0.5)))
                ob.keyframe_insert("rotation_euler", frame=f)


def animate_camera(cam, cfg):
    """Cut *inside* the shot.

    A ten-second shot with one slow dolly is a still with a shelf life. The film
    json gives each beat ten seconds and the voice-over needs them, so the cut is
    made here instead: every shot is split into two or three setups with
    different lenses and angles, and each setup carries its own orbit. The
    subject is continuous; the camera cuts. That is the planthopper pilot's
    grammar and it does not touch the edit list.
    """
    start, end = cfg["start"], cfg["end"]
    frames = list(range(start, end + 1))
    target, az, el, r = M.tracks_from_cam(cfg["cam"], cfg["look"])
    seed = sum(ord(c) for c in cfg.get("scene", "x")) % 17
    rnd = __import__("random").Random(seed)

    n_setups = 3 if len(frames) >= 190 else 2
    # each setup: (az offset, el offset, radius mult, lens mult)
    library = [(0.0, 0.0, 1.0, 1.0),
               (34.0, 9.0, 0.66, 1.35),
               (-26.0, -6.0, 0.84, 0.82)]
    rnd.shuffle(library)
    setups = library[:n_setups]

    trauma_windows = {}
    if cfg.get("beat") in ("heat", "burn", "slam", "jet", "pulses", "vapour", "catalase"):
        trauma_windows = {0: (0.42, 0.70), 1: (0.30, 0.55), 2: (0.45, 0.80)}

    edges = [round(len(frames) * i / n_setups) for i in range(n_setups)] + [len(frames)]
    for s_i in range(n_setups):
        seg = frames[edges[s_i]:edges[s_i + 1]]
        if not seg:
            continue
        daz, del_, dr, dl = setups[s_i]
        sign = 1.0 if (s_i + seed) % 2 else -1.0
        sweep = rnd.uniform(13.0, 22.0) * sign
        M.kinetic_camera(
            cam, target, seg,
            az=(az + daz, az + daz + sweep),
            el=(el + del_, el + del_ + rnd.uniform(-3.0, 5.0)),
            radius=(r * dr, r * dr * rnd.uniform(0.80, 0.90)),
            roll=(0.0, rnd.uniform(0.9, 2.2) * sign),
            shake=0.0022,
            trauma=trauma_windows.get(s_i),
            focus=(r * dr, r * dr * 0.85) if cam.data.dof.use_dof else None,
            lens=(cfg["lens"] * dl, cfg["lens"] * dl * rnd.uniform(0.97, 1.04)),
            seed=float(seed + s_i * 3.7),
        )


def setup_render(scene, cfg, spp, blur=True):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = spp
    scene.cycles.use_denoising = DENOISE
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"
    scene.render.resolution_x = RES["x"]
    scene.render.resolution_y = RES["y"]
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.use_motion_blur = blur
    scene.render.motion_blur_shutter = 0.28
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.10
    configure(scene, device="CPU", seed=11)
    # the volume is atmosphere, not a fog machine: coarse steps buy ~35 % of the frame time
    scene.cycles.volume_step_rate = 4.0
    scene.cycles.volume_max_steps = 64
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.max_bounces = 6
    scene.cycles.transmission_bounces = 4
    scene.cycles.glossy_bounces = 3
    scene.cycles.use_adaptive_sampling = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def build(name, cfg):
    scene = S.reset_scene()
    K.night_world(strength=0.02)
    m = mats()
    if cfg["mode"] in ("section", "jet"):
        objs = build_section(m, cfg)
        K.night_rig(key=1.7, rim=2.4, fill=0.03, focus=(0, -3, 2.6))
        K.haze(density=0.00022, color=(0.10, 0.16, 0.28))
        # a close softbox: glass only reads if something bright is reflected in it
        bpy.ops.object.light_add(type="AREA", location=(0.0, 3.0, 13.0))
        box = bpy.context.object
        box.name = "Softbox"
        box.data.energy = 2600.0
        box.data.size = 9.0
        box.data.color = (0.90, 0.95, 1.0)
        box.rotation_euler = (Vector((0, -2, 2.6)) - box.location).to_track_quat("-Z", "Y").to_euler()
        animate_section(objs, cfg)
    else:
        beetle, _ = build_beetle_scene(m, cfg)
        K.night_rig(key=1.1, rim=4.6, fill=0.02, focus=(0, 0, 3))
        # motes give the orbit something to parallax against on a dark subject
        m["mote"] = K.principled("Mote", (0.9, 0.9, 0.85), rough=0.9,
                                 emit=(0.95, 0.88, 0.72), emit_strength=6.0)
        motes = K.emissive_motes(m["mote"], count=26, seed=11, spread=26.0, z=(2, 22))
        for i, mo in enumerate(motes):
            mo.scale = (0.05 + 0.03 * (i % 3),) * 3
            base = Vector(mo.location)
            for f in range(cfg["start"], cfg["end"] + 1, 6):
                tt = (f - cfg["start"]) / 24.0
                mo.location = base + Vector((0.6 * math.sin(0.3 * tt + i),
                                             0.5 * math.cos(0.24 * tt + i * 0.7),
                                             0.22 * tt))
                mo.keyframe_insert("location", frame=f)
        K.haze(density=0.0011, color=(0.10, 0.16, 0.26))
        animate_beetle(beetle, cfg)
    cam = K.camera(cfg["cam"], cfg["look"], cfg["lens"], cfg["fstop"])
    animate_camera(cam, cfg)
    return scene, cam


def render_frame(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], default="lookdev")
    ap.add_argument("--shots", default="S06")
    ap.add_argument("--out", default="/tmp/bombardier_build/lookdev_act2")
    ap.add_argument("--frames-dir", default="/tmp/bombardier_build/frames_3d")
    ap.add_argument("--spp", type=int, default=4)
    ap.add_argument("--res", default="720x405")
    ap.add_argument("--range", default=None)
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--look-frame", type=float, default=0.55)
    ap.add_argument("--no-denoise", action="store_true")
    a = ap.parse_args()

    RES["x"], RES["y"] = (int(v) for v in a.res.lower().split("x"))
    global DENOISE
    DENOISE = not a.no_denoise
    wanted = [s.strip().upper() for s in a.shots.split(",") if s.strip()]
    out = Path(a.out if a.mode == "lookdev" else a.frames_dir)
    out.mkdir(parents=True, exist_ok=True)

    def resolve(token):
        token = token.upper()
        for key in SHOTS:
            if key == token or key.startswith(token + "_"):
                return key
        raise SystemExit(f"no shot {token!r} in Act II; have {', '.join(sorted(SHOTS))}")

    total = 0
    for token in wanted:
        name = resolve(token)
        cfg = SHOTS[name]
        scene, cam = build(name, cfg)
        setup_render(scene, cfg, a.spp)
        if a.mode == "lookdev":
            f = cfg["start"] + int((cfg["end"] - cfg["start"]) * a.look_frame)
            scene.frame_set(f)
            render_frame(out / f"{name}_{cfg['scene']}_f{f:04d}.png")
            total += 1
            print(f"[{name}] {cfg['scene']} lookdev -> {out}", flush=True)
        else:
            frames = list(range(cfg["start"], cfg["end"] + 1))
            if a.range:
                lo, _, hi = a.range.partition("-")
                lo, hi = int(lo), int(hi or lo)
                frames = [f for f in frames if lo <= f <= hi]
            if a.max_frames:
                frames = frames[:a.max_frames]
            for f in frames:
                target = out / f"frame_{f:05d}.png"
                if target.exists():
                    continue
                scene.frame_set(f)
                render_frame(target)
                total += 1
                if total % 10 == 0:
                    print(f"[{name}] {f} ({total})", flush=True)
    print(f"done {total} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
