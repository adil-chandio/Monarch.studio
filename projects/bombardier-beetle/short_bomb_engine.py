"""POV: YOU JUST SWALLOWED A LIVE BOMB — the 45 s vertical short.

This is not a re-cut of the long film and it is not a template run. The long
620 s film is landscape; a Short lives in a 9:16 window where a horizontal train
of parts does not fit, so every set here is re-framed for the vertical axis
(sensor fit VERTICAL, train viewed down its own length) and every beat is a
different set + camera + subject action + effect.

Beats (24 fps, 1080 frames = 45.00 s), hand-cut from the doc's 7-shot table:

    S01 SWALLOW   f   0- 107   4.50 s   throat tunnel, dive
    S02 INSIDE    f 108- 287   7.50 s   the cavity, the landing
    S03 ARMED     f 288- 491   8.50 s   the machine taken apart
    S04 FIRE      f 492- 611   5.00 s   valve macro, three pulses
    S05 EJECTED   f 612- 779   7.00 s   the cavity turns inside out
    S06 ALIVE     f 780- 875   4.00 s   out, wet, walking
    S07 43%       f 876- 983   4.50 s   the number
    S08 562 DAYS  f 984-1079   4.00 s   the second number

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/short_bomb_engine.py --mode lookdev
    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/short_bomb_engine.py --mode render --res 540x960 --spp 5
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "sdk"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import asset_kit as A  # noqa: E402
import blender_bombardier_act2 as A2  # noqa: E402
import blender_bombardier_act3 as A3  # noqa: E402
import bombardier_scene as S  # noqa: E402
import wetleaf_engine as W  # noqa: E402
from monarch_blender_v16 import motion_kit as M  # noqa: E402

FPS = 24
RES = {"x": 540, "y": 960}
TOTAL_F = 1080

# --------------------------------------------------------------------- the cut
PLAN = {
    "B01": dict(set="throat", start=0, end=54, lens=(30.0, 17.0),
                  fstop=2.4, res="486x864",
                  cam=dict(r=(30.0, 3.2), az=(92.0, 97.0),
                           el=(11.0, 3.0), roll=(0.0, 80.0),
                           ease="in"),
                  target=(0.0, -4.4, 0.6), action="dive",
                  optics=(0.34, 0.94), shake=0.0026, blur=True),
    "B02": dict(set="throat", start=55, end=109, lens=(22.0, 26.0),
                  fstop=2.2, res="486x864",
                  cam=dict(r=(9.5, 5.0), az=(84.0, 66.0),
                           el=(2.0, 10.0), roll=(0.0, -14.0),
                           ease="out"),
                  target=(0.0, -6.0, 0.4), action="dive",
                  optics=(0.34, 0.94), shake=0.0026, blur=True),
    "B03": dict(set="gut", start=110, end=176, lens=(42.0, 48.0),
                  fstop=2.4, res="486x864",
                  cam=dict(r=(20.0, 15.0), az=(40.0, 78.0),
                           el=(9.0, 15.0), roll=(0.0, -4.0),
                           ease="out"),
                  target=(0.0, 0.0, -1.4), action="land",
                  optics=(0.34, 0.94), shake=0.0026),
    "B04": dict(set="gut", start=177, end=238, lens=(72.0, 80.0),
                  fstop=1.8, res="486x864",
                  cam=dict(r=(11.0, 8.6), az=(18.0, 52.0),
                           el=(14.0, 6.0), roll=(0.0, 3.0),
                           ease="out"),
                  target=(0.0, 0.0, -1.5), action="macro",
                  optics=(0.34, 0.94), shake=0.0026),
    "B05": dict(set="gut", start=239, end=291, lens=(40.0, 44.0),
                  fstop=2.6, res="486x864",
                  cam=dict(r=(17.0, 22.0), az=(92.0, 120.0),
                           el=(6.0, 13.0), roll=(0.0, -3.0),
                           ease="out"),
                  target=(0.0, 0.0, -1.4), action="stand",
                  optics=(0.34, 0.94), shake=0.0026),
    "B06": dict(set="cutaway", start=292, end=358, lens=(44.0, 40.0),
                  fstop=5.0, res="486x864",
                  cam=dict(r=(26.0, 20.0), az=(18.0, 34.0),
                           el=(16.0, 8.0), roll=(0.0, 2.0),
                           ease="out"),
                  target=(0.0, -1.3, 2.9), action="explode",
                  optics=(0.34, 0.94), shake=0.0026),
    "B07": dict(set="cutaway", start=359, end=411, lens=(52.0, 58.0),
                  fstop=3.2, res="486x864",
                  cam=dict(r=(20.0, 14.0), az=(36.0, 20.0),
                           el=(10.0, 6.0), roll=(0.0, -1.5),
                           ease="out"),
                  target=(-1.6, -1.0, 2.7), action="tankfill",
                  optics=(0.34, 0.94), shake=0.0026),
    "B08": dict(set="cutaway", start=412, end=464, lens=(58.0, 66.0),
                  fstop=2.6, res="486x864",
                  cam=dict(r=(16.0, 11.0), az=(10.0, 28.0),
                           el=(8.0, 4.0), roll=(0.0, 1.5),
                           ease="out"),
                  target=(-0.2, -1.0, 2.6), action="valvecrack",
                  optics=(0.34, 0.94), shake=0.0026),
    "B09": dict(set="cutaway", start=465, end=512, lens=(64.0, 70.0),
                  fstop=2.4, res="486x864",
                  cam=dict(r=(13.0, 9.5), az=(24.0, 44.0),
                           el=(8.0, 5.0), roll=(0.0, 0.8),
                           ease="out"),
                  target=(1.6, -1.2, 2.6), action="mix",
                  optics=(0.34, 0.94), shake=0.0026),
    "B10": dict(set="jet", start=513, end=550, lens=(56.0, 64.0),
                  fstop=2.6, res="486x864",
                  cam=dict(r=(17.0, 12.5), az=(150.0, 160.0),
                           el=(8.0, 4.0), roll=(0.0, 3.0),
                           ease="out"),
                  target=(0.0, -2.0, 2.6), action="pulse",
                  optics=(0.34, 0.94), shake=0.0026),
    "B11": dict(set="jet", start=551, end=588, lens=(58.0, 66.0),
                  fstop=2.2, res="486x864",
                  cam=dict(r=(16.5, 11.0), az=(166.0, 152.0),
                           el=(6.0, 10.0), roll=(0.0, -4.0),
                           ease="out"),
                  target=(0.0, -2.2, 2.6), action="pulse",
                  optics=(0.34, 0.94), shake=0.0026),
    "B12": dict(set="jet", start=589, end=631, lens=(70.0, 80.0),
                  fstop=2.0, res="486x864",
                  cam=dict(r=(14.0, 10.0), az=(146.0, 172.0),
                           el=(9.0, 3.0), roll=(0.0, 6.0),
                           ease="out"),
                  target=(0.0, -2.4, 2.6), action="pulse",
                  optics=(0.34, 0.94), shake=0.0026, blur=True),
    "B13": dict(set="gut", start=632, end=693, lens=(34.0, 42.0),
                  fstop=2.4, res="486x864",
                  cam=dict(r=(10.0, 20.0), az=(-40.0, 10.0),
                           el=(3.0, 12.0), roll=(0.0, 120.0),
                           ease="out"),
                  target=(0.0, 0.0, -1.4), action="collapse",
                  optics=(0.34, 0.94), shake=0.0026, blur=True),
    "B14": dict(set="gut", start=694, end=755, lens=(28.0, 38.0),
                  fstop=2.2, res="486x864",
                  cam=dict(r=(9.0, 26.0), az=(-10.0, 40.0),
                           el=(4.0, 16.0), roll=(120.0, 196.0),
                           ease="out"),
                  target=(0.0, 0.0, -1.4), action="eject",
                  optics=(0.34, 0.94), shake=0.0026, blur=True),
    "B15": dict(set="leaf", start=756, end=813, lens=(58.0, 66.0),
                  fstop=2.8, res="486x864",
                  cam=dict(r=(22.0, 15.0), az=(34.0, 52.0),
                           el=(12.0, 7.0), roll=(0.0, -2.0),
                           ease="out"),
                  target=(0.3, 0.0, 0.5), action="wetland",
                  optics=(0.34, 0.94), shake=0.0026),
    "B16": dict(set="leaf", start=814, end=871, lens=(70.0, 80.0),
                  fstop=2.6, res="486x864",
                  cam=dict(r=(18.0, 12.0), az=(44.0, 66.0),
                           el=(10.0, 6.0), roll=(0.0, -3.0),
                           ease="out"),
                  target=(0.9, 0.0, 0.5), action="walkout",
                  optics=(0.34, 0.94), shake=0.0026),
    "B17": dict(set="card", start=872, end=943, lens=(54.0, 62.0),
                  fstop=8.0, res="486x864",
                  cam=dict(r=(16.0, 11.4), az=(90.0, 93.0),
                           el=(1.0, 2.5), roll=(0.0, 0.6),
                           ease="out"),
                  target=(0.0, 0.6, 2.6), action="card",
                  optics=(0.34, 0.94), shake=0.0026, card="short_43"),
    "B18": dict(set="card", start=944, end=1015, lens=(52.0, 58.0),
                  fstop=8.0, res="486x864",
                  cam=dict(r=(15.0, 10.8), az=(90.0, 94.0),
                           el=(1.0, 2.0), roll=(0.0, -0.8),
                           ease="out"),
                  target=(0.0, 0.6, 2.5), action="card",
                  optics=(0.34, 0.94), shake=0.0026, card="short_562"),
    "B19": dict(set="card", start=1016, end=1079, lens=(50.0, 56.0),
                  fstop=8.0, res="486x864",
                  cam=dict(r=(15.0, 10.6), az=(90.0, 95.0),
                           el=(1.0, 2.0), roll=(0.0, 0.5),
                           ease="out"),
                  target=(0.0, 0.6, 2.4), action="card",
                  optics=(0.34, 0.94), shake=0.0026, card="short_end"),
}

CARD_COPY = {
    "short_43": dict(kicker="SURVIVAL RATE", head="43%",
                     sub="37 bombardiers fed to toads"),
    "short_562": dict(kicker="AFTER THE STOMACH", head="562\nDAYS",
                      sub="still alive, inside a toad"),
    "short_end": dict(kicker="FULL STORY THIS WEEK", head="SUBSCRIBE",
                      sub="rate your survival chances, 1 to 10"),
}


# ------------------------------------------------------------------- sets
def throat_world():
    """The swallow, seen from the beetle's side: a funnel of rings into the dark.

    The dive is sold by geometry the camera can pass through, not by a push-in on
    a still. Six rings, each smaller than the last, and a light at the end.
    """
    A.hdri_world(strength=0.03, rot_z=0.4, name="hdr/quarry_01_1k.hdr", visible=False)
    m = A.chitin("ThroatWall", dark=(0.085, 0.014, 0.016), light=(0.38, 0.07, 0.07),
                 sss=0.60, coat=0.80)
    shell = A.world_shell(radius=34.0, color=(0.004, 0.003, 0.004))
    _ = shell

    # the funnel: rings receding along -Y, radius falling 7.4 -> 2.0
    for i, (y, rad) in enumerate(((6.0, 7.6), (2.6, 6.4), (-0.6, 5.2),
                                  (-3.6, 4.1), (-6.4, 3.1), (-8.8, 2.2))):
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=rad * 0.20,
                                         major_segments=64, minor_segments=18,
                                         location=(0.0, y, 0.6),
                                         rotation=(math.radians(90), 0, 0))
        ring = bpy.context.object
        ring.name = f"Ring{i}"
        ring.data.materials.append(m)
        for p in ring.data.polygons:
            p.use_smooth = True
        # rings breathe: a throat is muscle, not pipe
        for f in range(0, TOTAL_F, 2):
            t = f / FPS
            sq = 1.0 + 0.045 * math.sin(2 * math.pi * 0.55 * t + i * 0.9)
            ring.scale = (sq, sq, 1.0 + 0.10 * math.sin(2 * math.pi * 0.9 * t + i))
            ring.keyframe_insert("scale", frame=f)

    # the light at the end, and the animal waiting in it
    glow = S._sphere("ThroatGlow", (0.0, -11.0, 0.6), (1.5, 1.5, 1.3),
                     S.materials()["glow"], segments=24, rings=12)
    glow.visible_shadow = False
    rig = A.beetle_rig(scale=0.62, light=(0.075, 0.045, 0.014),
                       dark=(0.007, 0.005, 0.003))
    rig["rig"].location = (0.0, -8.2, 0.35)
    rig["rig"].rotation_euler = (math.radians(-8), 0, math.radians(172))

    # speed: debris in the throat that the dive blows past
    rnd = random.Random(17)
    junk = []
    mat = A.chitin("ThroatJunk", dark=(0.10, 0.08, 0.05), light=(0.55, 0.42, 0.22),
                   sss=0.0, coat=0.9)
    for i in range(16):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6,
                                             radius=rnd.uniform(0.03, 0.09),
                                             location=(rnd.uniform(-6, 6), rnd.uniform(-14, 10),
                                                       rnd.uniform(-4, 6)))
        ob = bpy.context.object
        ob.name = f"Junk{i}"
        ob.scale = (1.0, 1.0, 2.6)
        ob.data.materials.append(mat)
        junk.append((ob, rnd.uniform(20.0, 34.0)))
    for ob, speed in junk:
        x0, y0, z0 = ob.location
        for f in range(0, TOTAL_F, 2):
            ob.location = (x0, y0 + (speed * f / FPS) % 26.0 - 13.0, z0)
            ob.keyframe_insert("location", frame=f)

    return dict(kind="creature", rig=rig, glow=glow, funnel=None)


def cavity_world():
    """Inside the toad: a ribbed chamber big enough to orbit in.

    The long-film `gut` set is a 9-unit sphere and the camera has to sit outside
    it, which is why the first lookdev was a red wall. Here the chamber is 26
    units and the camera never leaves it: the beetle is always the target and
    the wall is always background.
    """
    A.hdri_world(strength=0.02, rot_z=0.4, name="hdr/quarry_01_1k.hdr", visible=False)

    def flesh(name, base, rough=0.34, sss=0.55, coat=1.0):
        """Plain wet tissue. `A.chitin` carries a striae bump built for a 0.5-unit
        beetle; on a 26-unit wall that same bump renders as felt."""
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        b = mat.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*base, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (2.2, 0.55, 0.45)
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.11
        return mat

    m = flesh("CavityWall", (0.085, 0.013, 0.015))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=72, radius=26.0)
    shell = bpy.context.object
    shell.name = "Cavity"
    shell.scale = (1.0, 1.0, 0.86)
    shell.data.materials.append(m)
    for p in shell.data.polygons:
        p.use_smooth = True
    sol = shell.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.05
    sol.offset = 1.0

    # ribs: the wall is muscle, and muscle is not a sphere
    rnd = random.Random(41)
    ribs = []
    for i in range(13):
        az = math.radians(i * 27.7 + rnd.uniform(-9, 9))
        el = math.radians(rnd.uniform(-26, 30))
        R = 25.2
        loc = (R * math.cos(el) * math.cos(az), R * math.cos(el) * math.sin(az),
               R * math.sin(el) * 0.86)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16,
                                            radius=rnd.uniform(1.4, 2.6),
                                            location=loc)
        rib = bpy.context.object
        rib.name = f"Rib{i}"
        rib.scale = (rnd.uniform(1.5, 2.2), rnd.uniform(1.0, 1.5), 0.42)
        rib.rotation_euler = (0, 0, az)
        rib.data.materials.append(m)
        ribs.append(rib)

    # wet highlight patches: the only things that catch a specular in a dark room
    wet = flesh("CavityWet", (0.34, 0.13, 0.13), rough=0.16, sss=0.15)
    for i in range(9):
        az = math.radians(i * 41.0 + 13.0)
        el = math.radians(rnd.uniform(-14, 22))
        R = 24.6
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12,
                                            radius=rnd.uniform(1.3, 2.4),
                                            location=(R * math.cos(el) * math.cos(az),
                                                      R * math.cos(el) * math.sin(az),
                                                      R * math.sin(el) * 0.86))
        ob = bpy.context.object
        ob.name = f"Wet{i}"
        ob.scale = (2.2, 1.4, 0.18)
        ob.rotation_euler = (0, 0, az)
        ob.data.materials.append(wet)

    rig = A.beetle_rig(scale=0.38, light=(0.070, 0.042, 0.013),
                       dark=(0.006, 0.004, 0.002))
    rig["rig"].location = (0.0, 0.0, -1.4)
    rig["rig"].rotation_euler = (0.0, 0.0, math.radians(-28))

    glow = S._sphere("CavityGlow", (2.4, 7.5, -5.0), (2.2, 2.2, 1.8),
                     S.materials()["glow"], segments=24, rings=12)
    glow.visible_shadow = False

    # a little air: drifting motes catch the key and sell the depth
    motes = A.chitin("Motes", dark=(0.6, 0.5, 0.4), light=(1.0, 0.9, 0.8),
                     sss=0.0, coat=1.0)
    rnd2 = random.Random(5)
    for i in range(40):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=5,
                                            radius=rnd2.uniform(0.02, 0.06),
                                            location=(rnd2.uniform(-11, 11),
                                                      rnd2.uniform(-11, 11),
                                                      rnd2.uniform(-9, 7)))
        ob = bpy.context.object
        ob.name = f"Mote{i}"
        ob.data.materials.append(motes)
        z0 = ob.location.z
        ph = rnd2.uniform(0, 6.28)
        for f in range(0, TOTAL_F, 3):
            t = f / FPS
            ob.location = (ob.location.x, ob.location.y,
                           z0 + 0.55 * math.sin(0.6 * t + ph))
            ob.keyframe_insert("location", frame=f)

    return dict(kind="creature", rig=rig, glow=glow, ribs=ribs, cavity=shell)


def portrait_card_world(cfg):
    """A 9:16 plate. The landscape card is 7.4 x 3.9 and simply does not fit."""
    slug = cfg["card"]
    A3.CARDS[slug] = CARD_COPY[slug]
    A.hdri_world(strength=0.04, rot_z=0.0, name="hdr/ferndale_studio_04_1k.hdr",
                 visible=False)
    m = A3.mats()
    rot = (math.radians(90), 0, 0)
    trot = (math.radians(90), 0, math.radians(180))
    A2.K.ground(m["bench"], size=120.0, relief=0.25)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.55, 2.55), rotation=rot)
    panel = bpy.context.object
    panel.name = "Panel"
    panel.scale = (3.55, 6.30, 1.0)
    panel.data.materials.append(m["paper"])

    card = CARD_COPY[slug]
    objs = {}
    objs["kicker"] = A3._text(card["kicker"], (0.0, 0.82, 4.62), size=0.150,
                              mat=m["type_amber"], extrude=0.002)
    longest = max(len(w) for w in card["head"].split("\n"))
    head_size = 0.62 if longest <= 4 else (0.52 if longest <= 6 else 0.40)
    objs["head"] = A3._text(card["head"], (0.0, 0.82, 2.95), size=head_size,
                            mat=m["type"], extrude=0.010, spacing=0.86)
    objs["sub"] = A3._text(card["sub"], (0.0, 0.82, 1.10), size=0.135,
                           mat=m["type"], extrude=0.002)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.82, 4.05),
                                    rotation=trot)
    rule = bpy.context.object
    rule.name = "Rule"
    rule.scale = (2.6, 0.008, 0.008)
    rule.data.materials.append(m["type_amber"])
    objs["rule"] = rule
    for ob in objs.values():
        ob.rotation_euler = trot
        ob.visible_shadow = False
    return dict(kind="card", objs=objs)


SETS = dict(throat=throat_world, gut=cavity_world, cutaway=W.cutaway_world,
            jet=W.jet_world, leaf=W.leaf_world, card=portrait_card_world)


# ------------------------------------------------------------------- camera
def _ease(kind, t):
    if kind == "in":
        return t * t * t
    return 1.0 - (1.0 - t) ** 3


def animate_camera(cam, cfg, frames):
    c = cfg["cam"]
    target = Vector(cfg["target"])
    n = max(len(frames) - 1, 1)
    seed = float(cfg["start"] % 31)
    for i, f in enumerate(frames):
        t = i / n
        e = _ease(c["ease"], t)
        es = _ease("out", t)
        r = c["r"][0] + (c["r"][1] - c["r"][0]) * e
        az = c["az"][0] + (c["az"][1] - c["az"][0]) * es
        el = c["el"][0] + (c["el"][1] - c["el"][0]) * es
        pos = M.spherical(target, az, el, r)
        tt = i / FPS
        amp = cfg["shake"] * r
        pos += Vector((M.fbm(tt * 1.1, seed), M.fbm(tt * 0.9, seed + 2.0),
                       M.fbm(tt * 1.3, seed + 4.0))) * amp
        cam.location = pos
        cam.keyframe_insert("location", frame=f)

        look = target + Vector((M.fbm(tt * 0.7, seed + 9.0) * 0.015 * r,
                                M.fbm(tt * 0.6, seed + 11.0) * 0.015 * r,
                                M.fbm(tt * 0.8, seed + 13.0) * 0.012 * r))
        eul = (look - pos).to_track_quat("-Z", "Y").to_euler()
        eul.rotate_axis("Z", math.radians(c["roll"][0] +
                                          (c["roll"][1] - c["roll"][0]) * es))
        cam.rotation_euler = eul
        cam.keyframe_insert("rotation_euler", frame=f)

        lens = cfg["lens"][0] + (cfg["lens"][1] - cfg["lens"][0]) * es
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)
        if cam.data.dof.use_dof:
            cam.data.dof.focus_distance = max(1.2, r - 1.5)
            cam.data.dof.keyframe_insert("focus_distance", frame=f)


# ------------------------------------------------------------------- action
def _key_rig(rig, frame):
    for ob in rig["parts"]:
        ob.keyframe_insert("rotation_euler", frame=frame)
        ob.keyframe_insert("location", frame=frame)
    rig["rig"].keyframe_insert("rotation_euler", frame=frame)
    rig["rig"].keyframe_insert("location", frame=frame)
    rig["rig"].keyframe_insert("scale", frame=frame)


def animate_subject(world, cfg, frames):
    act = cfg["action"]
    n = max(len(frames) - 1, 1)
    rig = world.get("rig")

    if rig is None:
        if act == "explode":
            _machine(world, cfg, frames)
        elif cfg["set"] == "card":
            _card_push(world, cfg, frames)
        return

    base = Vector(rig["rig"].location)
    base_rot = tuple(rig["rig"].rotation_euler)
    base_sc = Vector(rig["rig"].scale)
    sc = lambda k: tuple(base_sc[i] * k for i in range(3))  # noqa: E731

    for i, f in enumerate(frames):
        t = i / n
        breath = math.sin(2 * math.pi * 1.4 * t)

        if act == "dive":
            # the beetle is the thing we are falling towards: it drifts, it does
            # not pose. The dive itself is the camera.
            A.pose_legs(rig, phase=t * math.pi * 5.0, amp=0.9)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(2.2 * breath),
                                         base_rot[1] + math.radians(1.4 * math.sin(3.1 * t)),
                                         base_rot[2])
            rig["rig"].scale = sc(1.0 + 0.02 * breath)

        elif act == "land":
            # drop from above, hit, squash, overshoot, settle - the parts arrive
            # late (Johnston & Thomas), which is what makes it land
            drop = max(0.0, 1.0 - t / 0.22)
            hit = 1.0 - _ease("out", min(t / 0.22, 1.0))
            squash = math.exp(-((t - 0.235) / 0.030) ** 2)
            over = math.exp(-((t - 0.290) / 0.050) ** 2)
            z = base.z + 2.6 * drop ** 2 - 0.13 * squash + 0.06 * over
            A.pose_legs(rig, phase=t * math.pi * 2.2, amp=0.35 + 1.1 * (1.0 - hit))
            rig["rig"].location = (base.x + 0.05 * math.sin(math.pi * 2 * t),
                                   base.y, z)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(7.0 * drop
                                                                   - 2.4 * squash),
                                         base_rot[1], base_rot[2])
            rig["rig"].scale = sc(1.0 + 0.10 * squash - 0.05 * over)

        elif act == "macro":
            # the animal under the lens: legs shuffle, the shell breathes, the
            # body never truly stops - a moving hold, not a still
            A.pose_legs(rig, phase=t * math.pi * 3.4, amp=0.55)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(1.4 * breath),
                                         base_rot[1] + math.radians(1.1 * math.sin(2.4 * t)),
                                         base_rot[2] + math.radians(1.6 * math.sin(math.pi * 1.1 * t)))
            rig["rig"].scale = sc(1.0 + 0.014 * breath)

        elif act == "stand":
            rise = _ease("out", min(1.0, t / 0.45))
            A.pose_legs(rig, phase=t * math.pi * 2.8, amp=0.5)
            rig["rig"].location = (base.x, base.y, base.z + 0.10 * (1.0 - rise))
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(6.0 * (1.0 - rise)),
                                         base_rot[1], base_rot[2])
            rig["rig"].scale = sc(1.0 - 0.05 * (1.0 - rise))

        elif act == "collapse":
            A.pose_legs(rig, phase=t * math.pi * 5.0, amp=0.9)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(4.0 * t),
                                         base_rot[1] + math.radians(9.0 * t),
                                         base_rot[2])
            rig["rig"].scale = sc(1.0 + 0.10 * t)

        elif act == "wetland":
            drop = max(0.0, 1.0 - t / 0.30)
            squash = math.exp(-((t - 0.32) / 0.035) ** 2)
            A.pose_legs(rig, phase=t * math.pi * 2.0, amp=0.4 + 1.2 * (1.0 - min(1.0, t / 0.3)))
            rig["rig"].location = (base.x, base.y, base.z + 2.2 * drop ** 2)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(9.0 * drop - 3.0 * squash),
                                         base_rot[1], base_rot[2])
            rig["rig"].scale = sc(1.0 + 0.12 * squash)

        elif act == "walkout":
            A.pose_legs(rig, phase=t * math.pi * 14.0, amp=1.5)
            rig["rig"].location = (base.x + 4.6 * t, base.y - 0.6 * t,
                                   base.z + 0.05 * math.sin(t * math.pi * 28.0))
            rig["rig"].rotation_euler = (base_rot[0],
                                         base_rot[1] + math.radians(3.2 * math.sin(t * math.pi * 14.0)),
                                         base_rot[2])

        elif act == "evert":
            # fired out: it comes at the lens, spinning, and grows
            A.pose_legs(rig, phase=t * math.pi * 9.0, amp=1.3)
            rig["rig"].location = (base.x + 0.7 * math.sin(math.pi * 1.4 * t),
                                   base.y - 7.4 * t ** 1.4,
                                   base.z + 0.5 * t)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(38.0 * t),
                                         base_rot[1] + math.radians(120.0 * t),
                                         base_rot[2])
            rig["rig"].scale = sc(1.0 + 1.25 * t ** 1.6)

        elif act == "walk":
            A.pose_legs(rig, phase=t * math.pi * 13.0, amp=1.5)
            rig["rig"].location = (base.x + 3.4 * t, base.y - 0.5 * t,
                                   base.z + 0.045 * math.sin(t * math.pi * 26.0))
            rig["rig"].rotation_euler = (base_rot[0],
                                         base_rot[1] + math.radians(3.0 * math.sin(
                                             t * math.pi * 13.0)),
                                         base_rot[2])

        else:
            A.pose_legs(rig, phase=t * math.pi * 2.6, amp=0.4)
            rig["rig"].rotation_euler = (base_rot[0] + math.radians(0.6 * breath),
                                         base_rot[1], base_rot[2])

        _key_rig(rig, f)

    # the evert: the cavity itself collapses, which is the shot
    wall = world.get("cavity")
    if wall is not None and act in ("evert", "collapse", "eject"):
        span = {"collapse": 0.62, "eject": 0.30}.get(act, 0.72)
        for i, f in enumerate(frames):
            t = i / n
            k = 1.0 - 0.94 * _ease("out", min(1.0, t / span))
            wall.scale = (1.2 * k, 1.0 * k, 0.9 * k ** 0.8)
            wall.keyframe_insert("scale", frame=f)

    # the breath of the cavity behind it: light, not geometry
    glow = world.get("glow")
    if glow is not None and cfg["set"] in ("gut", "throat"):
        base_e = 6.0
        for i, f in enumerate(frames):
            t = i / n
            heart = 0.55 + 0.45 * abs(math.sin(math.pi * 0.85 * (i / FPS)))
            glow.scale = (1.0 + 0.10 * heart,) * 3
            glow.keyframe_insert("scale", frame=f)
            _ = base_e, t


def _machine(world, cfg, frames):
    """S03/S04: the instrument is the subject."""
    objs = world["objs"]
    beat = {"explode": "tank", "tankfill": "tank", "valvecrack": "valve",
            "mix": "chamber", "pulse": "pulses"}[cfg["action"]]
    A2.animate_section(objs, dict(cfg, beat=beat))
    if cfg["action"] == "explode":
        homes = {k: Vector(v.location) for k, v in objs.items()
                 if hasattr(v, "location") and k != "_homes"}
        n = max(len(frames) - 1, 1)
        for i, f in enumerate(frames):
            t = i / n
            k = math.sin(math.pi * min(1.0, t * 1.55)) if t < 0.66 else 1.0
            for name, home in homes.items():
                direction = {"tank_a": Vector((-1.7, 0.0, 0.0)),
                             "tank_b": Vector((-0.85, 0.0, 0.0)),
                             "valve": Vector((0.0, 0.0, 0.55)),
                             "chamber": Vector((0.95, 0.0, 0.0)),
                             "nozzle": Vector((1.9, 0.0, 0.0))}.get(
                                 name.split("_")[0], Vector((0, 0, 0)))
                ob = objs[name]
                ob.location = home + direction * (1.75 * k)
                ob.keyframe_insert("location", frame=f)
        _scan_plane(cfg, frames)
    else:
        _strobe(objs, cfg, frames)


def _scan_plane(cfg, frames):
    """The X-ray peel: a thin emissive sheet crosses the plate, once."""
    mat = bpy.data.materials.new("ScanLine")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.10, 0.55, 0.85, 1.0)
    b.inputs["Emission Color"].default_value = (0.15, 0.80, 1.0, 1.0)
    b.inputs["Emission Strength"].default_value = 14.0
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, -1.2, 4.2),
                                     rotation=(math.radians(90), 0, 0))
    sheet = bpy.context.object
    sheet.name = "ScanSheet"
    sheet.scale = (7.0, 0.06, 1.0)
    sheet.data.materials.append(mat)
    sheet.visible_shadow = False
    n = max(len(frames) - 1, 1)
    for i, f in enumerate(frames):
        t = i / n
        # one pass down, inside the first 45 % of the shot, then gone
        tt = min(1.0, t / 0.45)
        sheet.location = (0.0, -1.2, 5.6 - 6.4 * tt)
        sheet.keyframe_insert("location", frame=f)


def _strobe(objs, cfg, frames):
    """Three fired pulses: the chamber climbs, the valve cracks open, light jumps."""
    chamber = objs.get("chamber")
    valve = objs.get("valve")
    n = max(len(frames) - 1, 1)
    fires = (0.22, 0.50, 0.78)
    for i, f in enumerate(frames):
        t = i / n
        pulse = 0.0
        for k, at in enumerate(fires):
            d = t - at
            if -0.03 <= d < 0.16:
                pulse = max(pulse, math.exp(-max(d, 0.0) * 11.0) * (1.0 - 0.18 * k))
        for ob, base in ((chamber, 1.0), (valve, 1.0)):
            if ob is None:
                continue
            ob.scale = ((1.0 + 0.11 * pulse) * base, (1.0 + 0.11 * pulse) * base,
                        (1.0 + 0.30 * pulse) * base)
            ob.keyframe_insert("scale", frame=f)


def _card_push(world, cfg, frames):
    """Type arrives in two moves: the head, then the line under it."""
    objs = world["objs"]
    n = max(len(frames) - 1, 1)
    for i, f in enumerate(frames):
        t = i / n
        a = min(1.0, t / 0.18)
        b = min(1.0, max(0.0, (t - 0.26) / 0.22))
        for key, t01 in (("kicker", a), ("head", a), ("rule", b), ("sub", b)):
            ob = objs.get(key)
            if ob is None:
                continue
            g = max(0.02, _ease("out", t01))
            # the type is rotated flat to the lens, so its local Y is screen
            # vertical: wiping Y wipes the words in, wiping Z would only flatten
            if key == "rule":
                ob.scale = (2.6 * g, 0.008, 0.008)
            else:
                ob.scale = (1.0, g, 1.0)
            ob.keyframe_insert("scale", frame=f)


# --------------------------------------------------------------------- build
def setup(scene, cfg, spp):
    W.setup(scene, cfg, spp)
    # motion blur is only worth its 25 % on the two shots that actually move fast
    scene.render.use_motion_blur = bool(cfg.get("blur", False))
    # 9:16: the vertical axis owns the sensor, so lens numbers mean what they say
    scene.render.resolution_x = RES["x"]
    scene.render.resolution_y = RES["y"]
    scene.render.film_transparent = False
    scene.view_settings.exposure = {"leaf": -0.04, "gut": 0.42, "throat": 0.34,
                                    "cutaway": -0.06, "jet": -0.12,
                                    "card": 0.06}[cfg["set"]]


def build(cfg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    builder = SETS[cfg["set"]]
    world = builder(cfg) if cfg["set"] == "card" else builder()

    if cfg["set"] in ("leaf", "gut", "throat"):
        W.light_creature()
    else:
        W.light_bench()
    if cfg["set"] == "gut":
        for loc, energy, size, col in (((-11.0, 6.0, 8.0), 5200.0, 6.0, (1.0, 0.46, 0.36)),
                                       ((9.0, -10.0, 5.0), 3600.0, 4.0, (1.0, 0.32, 0.26)),
                                       ((0.0, 12.0, -7.0), 2200.0, 5.0, (0.85, 0.32, 0.48))):
            bpy.ops.object.light_add(type="AREA", location=loc)
            lamp = bpy.context.object
            lamp.data.energy = energy
            lamp.data.size = size
            lamp.data.color = col
            lamp.rotation_euler = (Vector((0, 0, -1.0)) - lamp.location).to_track_quat(
                "-Z", "Y").to_euler()
        bpy.ops.object.light_add(type="SPOT", location=(0.0, -6.0, 5.0))
        key = bpy.context.object
        key.data.energy = 2600.0
        key.data.spot_size = math.radians(52)
        key.data.color = (1.0, 0.72, 0.52)
        key.rotation_euler = (Vector((0, 0, -1.2)) - key.location).to_track_quat(
            "-Z", "Y").to_euler()
    if cfg["set"] == "gut":
        bpy.ops.object.light_add(type="AREA", location=(3.0, 14.0, 6.0))
        rim = bpy.context.object
        rim.data.energy = 5200.0
        rim.data.size = 2.0
        rim.data.color = (1.0, 0.58, 0.30)
        rim.rotation_euler = (Vector((0, 0, -1.4)) - rim.location).to_track_quat(
            "-Z", "Y").to_euler()
    if cfg["set"] == "leaf":
        bpy.ops.object.light_add(type="AREA", location=(-8.0, -12.0, 7.0))
        kick = bpy.context.object
        kick.data.energy = 2600.0
        kick.data.size = 3.5
        kick.data.color = (1.0, 0.62, 0.34)
        kick.rotation_euler = (Vector((0, 0, 0.6)) - kick.location).to_track_quat(
            "-Z", "Y").to_euler()
    if cfg["set"] == "throat":
        bpy.ops.object.light_add(type="AREA", location=(0.0, 3.0, 3.2))
        fill = bpy.context.object
        fill.data.energy = 260.0
        fill.data.size = 5.0
        fill.data.color = (1.0, 0.34, 0.30)
        fill.rotation_euler = (Vector((0, -1, 0.6)) - fill.location).to_track_quat(
            "-Z", "Y").to_euler()

    bpy.ops.object.camera_add(location=(0.0, 0.0, 0.0))
    cam = bpy.context.object
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_width = 36.0
    cam.data.lens = cfg["lens"][0]
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = cfg["fstop"]
    scene.camera = cam

    frames = list(range(cfg["start"], cfg["end"] + 1))
    animate_camera(cam, cfg, frames)
    animate_subject(world, cfg, frames)
    setup(scene, cfg, 3)
    return scene, cam


def render_frame(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], default="lookdev")
    ap.add_argument("--shots", default="")
    ap.add_argument("--out", default="/tmp/short_bomb/lookdev")
    ap.add_argument("--frames-dir", default="/tmp/short_bomb/frames")
    ap.add_argument("--res", default="540x960")
    ap.add_argument("--spp", type=int, default=5)
    ap.add_argument("--range", default=None)
    ap.add_argument("--look-at", type=float, default=0.5)
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--patch", default=None, help="JSON of per-shot cfg overrides")
    ap.add_argument("--tag", default="", help="suffix for lookdev filenames")
    a = ap.parse_args()

    if a.patch:
        import json
        for shot, over in json.loads(a.patch).items():
            for k, v in over.items():
                if k == "cam":
                    PLAN[shot]["cam"].update(v)
                elif k in ("r", "az", "el", "roll", "ease"):
                    PLAN[shot]["cam"][k] = v
                else:
                    PLAN[shot][k] = v

    RES["x"], RES["y"] = (int(v) for v in a.res.lower().split("x"))
    out = Path(a.out if a.mode == "lookdev" else a.frames_dir)
    out.mkdir(parents=True, exist_ok=True)

    tokens = [s.strip().upper() for s in a.shots.split(",") if s.strip()] or list(PLAN)
    for token in tokens:
        if token not in PLAN:
            raise SystemExit(f"no shot {token}; have {', '.join(PLAN)}")
        cfg = PLAN[token]
        if cfg.get("res"):
            RES["x"], RES["y"] = (int(v) for v in cfg["res"].split("x"))
        scene, cam = build(cfg)
        scene.cycles.samples = a.spp
        if a.mode == "lookdev":
            f = cfg["start"] + int((cfg["end"] - cfg["start"]) * a.look_at)
            scene.frame_set(f)
            render_frame(out / f"{token}_{a.tag}_f{f:04d}.png")
            print(f"[{token}] lookdev f{f} -> {out}/{token}_{a.tag}", flush=True)
            continue
        frames = list(range(cfg["start"], cfg["end"] + 1))
        if a.range:
            lo, _, hi = a.range.partition("-")
            lo, hi = int(lo), int(hi or lo)
            frames = [f for f in frames if lo <= f <= hi]
        if a.max_frames:
            frames = frames[:a.max_frames]
        done = 0
        for f in frames:
            target = out / f"frame_{f:05d}.png"
            if target.exists():
                continue
            scene.frame_set(f)
            render_frame(target)
            done += 1
            if done % 12 == 0:
                print(f"[{token}] {f} ({done})", flush=True)
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
