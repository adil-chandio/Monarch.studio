"""WET LEAF — the level-first 90 second piece.

Twenty-four shots, none longer than five seconds, each one dressed: sculpted
geometry, an HDRI world, textured sets, effects, and a compositor pass. The long
620 s film's voice-over is reused where the beat matches; this engine only carries
picture.

Sets are shared, but no shot is a template: a shot is a set + a camera move + a
subject action + an effect, and every one of those four is written per shot in
`SHOT_PLAN`.

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/wetleaf_engine.py --mode lookdev --shots S01
    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/wetleaf_engine.py --mode render --range 0-96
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
import build_beetle_assets as _assets  # noqa: F401,E402  (ensures meshes exist)
from monarch_blender_v16 import motion_kit as M  # noqa: E402
from monarch_blender_v16.render_backend import configure  # noqa: E402

FPS = 24
NO_OPTICS = False
RES = {"x": 720, "y": 405}

# ------------------------------------------------------------------ shot plan
# start..end are frame numbers on the 24 fps timeline of this piece
SHOT_PLAN = {
    # --- act 1: the animal that gets eaten
    "S01": dict(set="leaf", start=0, end=215, lens=30.0, radius=(26.0, 17.5),
                az=(114.0, 146.0), el=(18.0, 11.0), fstop=4.0,
                action="beetle_idle", optics=(0.34, 0.95)),
    "S02": dict(set="leaf", start=216, end=335, lens=42.0, radius=(24.0, 18.0),
                az=(150.0, 116.0), el=(10.0, 16.0), fstop=3.5,
                action="abdomen_raise", optics=(0.30, 1.0)),
    "S03": dict(set="gut", start=336, end=397, lens=60.0, radius=(26.0, 18.0),
                az=(70.0, 96.0), el=(6.0, 2.0), fstop=4.5,
                action="gut_swallow", optics=(0.42, 0.85)),
    "S04": dict(set="gut", start=398, end=455, lens=85.0, radius=(19.5, 10.0),
                az=(-40.0, 16.0), el=(0.0, 12.0), fstop=2.8,
                action="gut_fire", optics=(0.55, 0.75)),
    # --- act 2: the machine, in the instrument's language
    "S05": dict(set="cutaway", start=456, end=545, lens=44.0, radius=(33.0, 20.0),
                az=(88.0, 134.0), el=(22.0, 9.0), fstop=5.6,
                action="tanks_fill", optics=(0.28, 1.05)),
    "S06": dict(set="cutaway", start=546, end=581, lens=78.0, radius=(17.0, 12.5),
                az=(140.0, 112.0), el=(8.0, 14.0), fstop=4.0,
                action="valve_crack", optics=(0.30, 1.0)),
    "S07": dict(set="cutaway", start=582, end=647, lens=56.0, radius=(23.0, 17.0),
                az=(70.0, 40.0), el=(14.0, 20.0), fstop=4.5,
                action="chamber_mix", optics=(0.40, 0.90)),
    "S08": dict(set="cutaway", start=648, end=679, lens=52.0, radius=(26.0, 19.0),
                az=(112.0, 88.0), el=(10.0, 16.0), fstop=4.0,
                action="ignite", optics=(0.60, 0.70)),
    "S09": dict(set="cutaway", start=680, end=701, lens=62.0, radius=(20.0, 27.0),
                az=(30.0, 62.0), el=(18.0, 10.0), fstop=3.6,
                action="valve_slam", optics=(0.34, 0.95)),
    "S10": dict(set="jet", start=702, end=801, lens=68.0, radius=(16.0, 21.0),
                az=(150.0, 168.0), el=(8.0, 4.0), fstop=3.2,
                action="jet_train", optics=(0.70, 0.65)),
    # --- act 3: the claim, and the test that kills it
    "S11": dict(set="cutaway", start=802, end=833, lens=42.0, radius=(34.0, 25.0),
                az=(100.0, 130.0), el=(22.0, 14.0), fstop=5.6,
                action="explode", optics=(0.26, 1.05)),
    "S12": dict(set="lab", start=834, end=965, lens=62.0, radius=(20.0, 14.0),
                az=(64.0, 92.0), el=(16.0, 10.0), fstop=3.6,
                action="lab_pour", optics=(0.34, 0.95)),
    "S13": dict(set="lab", start=966, end=1049, lens=90.0, radius=(12.0, 8.0),
                az=(96.0, 74.0), el=(8.0, 13.0), fstop=2.6,
                action="lab_brown", optics=(0.30, 1.0)),
    "S14": dict(set="foam", start=1050, end=1105, lens=72.0, radius=(14.0, 9.5),
                az=(120.0, 96.0), el=(12.0, 17.0), fstop=3.4,
                action="metrius_foam", optics=(0.36, 0.92)),
    "S15": dict(set="foam", start=1106, end=1177, lens=100.0, radius=(9.5, 6.5),
                az=(70.0, 96.0), el=(9.0, 14.0), fstop=2.4,
                action="metrius_foam", optics=(0.38, 0.90)),
    # --- act 4: evidence, numbers, engineering
    "S16": dict(set="tray", start=1178, end=1255, lens=54.0, radius=(24.0, 17.0),
                az=(78.0, 104.0), el=(24.0, 16.0), fstop=5.0,
                action="tray_feed", optics=(0.30, 0.98)),
    "S17": dict(set="gut", start=1256, end=1351, lens=70.0, radius=(22.0, 12.0),
                az=(-56.0, -8.0), el=(2.0, 13.0), fstop=3.0,
                action="gut_survive", optics=(0.40, 0.88)),
    "S18": dict(set="card", start=1352, end=1459, lens=64.0, radius=(12.4, 10.5),
                az=(88.0, 96.0), el=(2.0, 4.0), fstop=8.0,
                action="card_number", optics=(0.22, 1.1), card="5462"),
    "S19": dict(set="blueprint", start=1460, end=1615, lens=52.0, radius=(15.0, 11.5),
                az=(92.0, 104.0), el=(3.0, 6.0), fstop=8.0,
                action="bp_draw", optics=(0.24, 1.1)),
    "S20": dict(set="cutaway", start=1616, end=1727, lens=38.0, radius=(41.0, 23.0),
                az=(96.0, 140.0), el=(28.0, 13.0), fstop=6.0,
                action="machine_hero", optics=(0.30, 1.0)),
    # --- act 5: the close
    "S21": dict(set="leaf", start=1728, end=1835, lens=85.0, radius=(26.0, 17.0),
                az=(-40.0, -6.0), el=(10.0, 16.0), fstop=3.6,
                action="walk_out", optics=(0.32, 0.98)),
    "S22": dict(set="leaf", start=1836, end=2039, lens=70.0, radius=(34.0, 44.0),
                az=(120.0, 138.0), el=(14.0, 20.0), fstop=5.6,
                action="leaf_wide", optics=(0.30, 1.0)),
    "S23": dict(set="card", start=2040, end=2159, lens=60.0, radius=(12.0, 10.0),
                az=(90.0, 96.0), el=(2.0, 3.0), fstop=8.0,
                action="card_number", optics=(0.22, 1.1), card="end"),
}


# ---------------------------------------------------------------------- worlds
def leaf_world(seed=3):
    A.hdri_world(strength=0.16, rot_z=1.15, visible=False)
    litter = A.wet_leaf("Litter", tint=(0.045, 0.028, 0.014))
    A.litter_ground(litter, size=72.0, relief=0.5)
    A.world_shell(radius=60.0, color=(0.008, 0.011, 0.008))
    leaf = A.wet_leaf("LeafGreen", tint=(0.022, 0.045, 0.016))
    A.leaf_litter(leaf, count=18, radius=11.0)

    # A macro set is a tray, not a landscape. The ground bows up at its rim and a
    # wall of big blades sits on the far side of the subject, so the frame always
    # ends in leaves or darkness — never in a horizon line.
    ground = bpy.context.scene.objects.get("Litter")
    if ground:
        for v in ground.data.vertices:
            d = math.hypot(v.co.x, v.co.y)
            if d > 6.0:
                v.co.z += ((d - 6.0) / 24.0) ** 1.7 * 7.5

    thicket = A.wet_leaf("Thicket", tint=(0.014, 0.026, 0.011))
    _tb = thicket.node_tree.nodes["Principled BSDF"]
    _tb.inputs["Roughness"].default_value = 0.78
    _tb.inputs["Specular IOR Level"].default_value = 0.18
    _tb.inputs["Subsurface Weight"].default_value = 0.0
    for i in range(11):
        a = math.radians(258.0 + i * 8.6)
        rad = random.uniform(9.5, 13.5)
        A.leaf_blade(thicket, length=random.uniform(11.0, 17.0), width=random.uniform(5.0, 8.5),
                     curl=random.uniform(-0.9, 0.9), seed=300 + i,
                     loc=(rad * math.cos(a), rad * math.sin(a), random.uniform(1.0, 5.5)),
                     rot=(math.radians(random.uniform(58, 86)), math.radians(random.uniform(-16, 16)),
                          a + math.radians(random.uniform(-35, 35))))

    dew = A.chitin("Dew", dark=(0.4, 0.45, 0.5), light=(0.9, 0.95, 1.0), sss=0.0, coat=1.0)
    A.dew_drops(dew, count=44, radius=12.0)
    # a standing puddle: water normals give the leaves something to reflect into
    water = A.wet_leaf("Puddle", tint=(0.012, 0.016, 0.020))
    water.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.13
    water.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.33
    bpy.ops.mesh.primitive_plane_add(size=42, location=(0, 0, 0.015))
    pool = bpy.context.object
    pool.name = "Puddle"
    pool.data.materials.append(water)

    # moisture + detritus: a forest floor is a wet mat of fragments, not a plane.
    for i in range(12):
        a = random.uniform(0, 2 * math.pi)
        r = random.uniform(1.8, 9.0)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=8,
                                             radius=random.uniform(1.1, 3.4),
                                             location=(r * math.cos(a), r * math.sin(a), -0.02))
        skim = bpy.context.object
        skim.name = f"Skim{i}"
        skim.scale = (1.0, 0.8, 0.055)
        skim.data.materials.append(water)
    det = A.wet_leaf("Detritus", tint=(0.030, 0.020, 0.009), veins=False)
    _db = det.node_tree.nodes["Principled BSDF"]
    _db.inputs["Roughness"].default_value = 0.5
    for i in range(34):
        a = random.uniform(0, 2 * math.pi)
        r = random.uniform(1.0, 11.0)
        A.leaf_blade(det, length=random.uniform(0.5, 1.8), width=random.uniform(0.18, 0.5),
                     curl=random.uniform(-0.4, 0.4), seed=700 + i,
                     loc=(r * math.cos(a), r * math.sin(a), random.uniform(0.0, 0.12)),
                     rot=(random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15),
                          random.uniform(0, 6.28)))

    # rain as falling drops: with the shutter they smear into streaks, and the
    # near ones go to bokeh. Static rods read as chopsticks.
    rain_mat = A.chitin("Rain", dark=(0.55, 0.62, 0.70), light=(0.85, 0.92, 1.0),
                        sss=0.0, coat=1.0)
    rnd = random.Random(9)
    drops = []
    for i in range(14):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=rnd.uniform(0.03, 0.07),
                                             location=(rnd.uniform(-10, 10), rnd.uniform(-10, 10),
                                                       rnd.uniform(1.5, 9.0)))
        drop = bpy.context.object
        drop.name = f"Rain{i}"
        drop.scale = (1.0, 1.0, 3.4)     # elongated along the fall axis
        drop.data.materials.append(rain_mat)
        drops.append((drop, rnd.uniform(5.0, 9.0)))
    for drop, speed in drops:
        base_z = drop.location.z
        for f in range(0, 240, 2):
            drop.location = (drop.location.x, drop.location.y,
                             base_z - (speed * (f / 24.0)) % 9.0)
            drop.keyframe_insert("location", frame=f)

    rig = A.beetle_rig(scale=0.55, light=(0.075, 0.045, 0.015), dark=(0.008, 0.005, 0.003))
    rig["rig"].location = (0.0, 0.0, 0.52)
    rig["rig"].rotation_euler = (0.0, 0.0, math.radians(-24))

    # Foreground occlusion. Macro shooters bring out-of-focus foliage into the
    # near field: it buys parallax, it hides the set edge, and it makes the frame
    # feel like it is inside something instead of pointed at a stage.
    fg_leaf = A.wet_leaf("LeafFore", tint=(0.026, 0.044, 0.017))
    _fb = fg_leaf.node_tree.nodes["Principled BSDF"]
    _fb.inputs["Roughness"].default_value = 0.62
    _fb.inputs["Specular IOR Level"].default_value = 0.30
    for i, (az, rad, z, ln) in enumerate(((130.0, 21.5, 2.0, 18.0),)):
        a = math.radians(az)
        A.leaf_blade(fg_leaf, length=ln, width=ln * 0.42, curl=0.7, seed=91 + i,
                     loc=(rad * math.cos(a), rad * math.sin(a), z),
                     rot=(math.radians(74), math.radians(-22), a + math.radians(90)))
    return dict(kind="creature", rig=rig)


def gut_world():
    """Inside the toad: a wet cavity, the beetle a dark mass against the wall."""
    A.hdri_world(strength=0.05, rot_z=0.4, name="hdr/quarry_01_1k.hdr", visible=False)
    m = A.chitin("GutWall", dark=(0.10, 0.012, 0.014), light=(0.42, 0.06, 0.06),
                 sss=0.55, coat=0.85)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=9.0,
                                         location=(0.0, 4.0, 1.0))
    gut = bpy.context.object
    gut.name = "Gut"
    gut.scale = (1.2, 1.0, 0.9)
    gut.data.materials.append(m)
    for p in gut.data.polygons:
        p.use_smooth = True
    # flip the sphere inside out: we are looking from within
    sol = gut.modifiers.new("Flip", "SOLIDIFY")
    sol.thickness = 0.02
    rig = A.beetle_rig(scale=0.45, light=(0.06, 0.035, 0.012), dark=(0.006, 0.004, 0.002))
    rig["rig"].location = (0.0, -1.0, 0.0)
    glow = S._sphere("GutGlow", (1.5, 5.0, -2.0), (1.4, 1.4, 1.2), S.materials()["glow"],
                     segments=20, rings=10)
    glow.visible_shadow = False
    return dict(kind="creature", rig=rig, glow=glow, gut=gut)


def retune_instrument(m):
    """Re-dress the cutaway so the *instrument* is visible, not just its fluids.

    The first pass rendered three glowing spheres on a black floor: every material
    except the liquids was either rim-only or black. An instrument shot lives on
    metal catching a hard light, so bench, steel and glass get real surfaces and
    the fluids come down to a glow you can believe.
    """
    def bsdf(mat_name):
        mat = bpy.data.materials.get(mat_name)
        return mat.node_tree.nodes["Principled BSDF"] if mat and mat.use_nodes else None

    bench = bsdf("Bench")
    if bench:
        bench.inputs["Base Color"].default_value = (0.020, 0.019, 0.017, 1.0)
        bench.inputs["Roughness"].default_value = 0.58

    steel = bsdf("SteelEdge")
    if steel:
        steel.inputs["Base Color"].default_value = (0.055, 0.056, 0.060, 1.0)
        steel.inputs["Metallic"].default_value = 1.0
        steel.inputs["Roughness"].default_value = 0.24

    glass = bsdf("TankShell")
    if glass:
        glass.inputs["Base Color"].default_value = (0.30, 0.34, 0.38, 1.0)
        glass.inputs["Roughness"].default_value = 0.06
        glass.inputs["Transmission Weight"].default_value = 0.88
        glass.inputs["IOR"].default_value = 1.46
        glass.inputs["Emission Strength"].default_value = 0.15

    # fluids: rebuilt with a low glow instead of 1.25, so the fill line reads as
    # liquid density and not as a lightbulb
    for key, name, tint, rim in (("peroxide", "TankPeroxide", (0.16, 0.88, 0.62), (0.62, 0.86, 1.0)),
                                 ("enzyme", "TankEnzyme", (0.95, 0.42, 0.08), (1.0, 0.72, 0.32))):
        mat = bpy.data.materials.get(name)
        if mat:
            b = mat.node_tree.nodes["Principled BSDF"]
            b.inputs["Emission Strength"].default_value = 0.55
            b.inputs["Roughness"].default_value = 0.30
    return m


def cutaway_world():
    """The instrument plate: dark bodies, lit edges, animatable fill lines."""
    A.hdri_world(strength=0.06, rot_z=2.2, name="hdr/ferndale_studio_04_1k.hdr", visible=False)
    m = retune_instrument(A2.mats())
    objs = A2.build_section(m, dict(mode="section"))
    return dict(kind="section", objs=objs, mats=m)


def jet_world():
    A.hdri_world(strength=0.06, rot_z=2.2, name="hdr/ferndale_studio_04_1k.hdr", visible=False)
    m = A2.mats()
    objs = A2.build_section(m, dict(mode="jet"))
    return dict(kind="section", objs=objs, mats=m)


def lab_world():
    A.hdri_world(strength=0.12, rot_z=1.4, name="hdr/ferndale_studio_04_1k.hdr", visible=False)
    m = A3.mats()
    objs = A3.build_lab(m, {})
    return dict(kind="lab", objs=objs, mats=m)


def foam_world():
    A.hdri_world(strength=0.14, rot_z=2.6, visible=False)
    m = A3.mats()
    objs = A3.build_foam(m, {})
    return dict(kind="foam", objs=objs, mats=m)


def tray_world():
    A.hdri_world(strength=0.10, rot_z=0.9, name="hdr/quarry_01_1k.hdr", visible=False)
    m = A3.mats()
    objs = A3.build_lab(m, {})
    return dict(kind="lab", objs=objs, mats=m)


def card_world(cfg):
    A.hdri_world(strength=0.04, rot_z=0.0, name="hdr/ferndale_studio_04_1k.hdr", visible=False)
    m = A3.mats()
    slug = "end_card" if cfg.get("card") == "end" else "counter_562"
    A3.CARDS[slug] = (
        dict(kicker="CHEMISTRY OF SMALL THINGS",
             head="EATEN ALIVE\nTHEN IT FIRED\nFROM INSIDE",
             sub="Arndt et al. 2015  ·  Sugiura & Sato 2018")
        if cfg.get("card") == "end" else
        dict(kicker="SURVIVED", head="562 DAYS",
             sub="one beetle, inside one toad, for over a year and a half")
    )
    objs = A3.build_card(m, dict(cfg, scene=slug), (0, 0, 0))
    return dict(kind="card", objs=objs)


def blueprint_world():
    A.hdri_world(strength=0.04, rot_z=0.0, name="hdr/ferndale_studio_04_1k.hdr", visible=False)
    m = A3.mats()
    panel = A3._plate(m, w=12.4, h=6.0, loc=(0, 0.55, 2.5))
    panel.rotation_euler = (math.radians(90), 0, 0)
    objs = {"panel": panel}
    blocks = [("tank", -3.1, 2.55, 1.5, 1.5), ("valve", -1.6, 2.55, 0.44, 0.8),
              ("chamber", 0.7, 2.55, 1.8, 1.0), ("nozzle", 2.8, 2.55, 0.85, 0.42)]
    for name, x, z, w, h in blocks:
        for edge, (dx, dz, ew, eh) in (("t", (0, h / 2, w, 0.035)),
                                       ("b", (0, -h / 2, w, 0.035)),
                                       ("l", (-w / 2, 0, 0.035, h)),
                                       ("r", (w / 2, 0, 0.035, h))):
            bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-(x + dx), 0.80, z + dz),
                                             rotation=(math.radians(90), 0, 0))
            ob = bpy.context.object
            ob.name = f"{name}_{edge}"
            ob.scale = (ew, eh, 1.0)
            ob.data.materials.append(m["type_amber"] if name in ("valve", "nozzle") else m["type"])
            objs[f"{name}_{edge}"] = ob
    for i, (x0, x1) in enumerate(((-2.35, -1.82), (-1.38, -0.20), (1.6, 2.37))):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-((x0 + x1) / 2), 0.78, 2.55),
                                         rotation=(math.radians(90), 0, 0))
        ob = bpy.context.object
        ob.name = f"link{i}"
        ob.scale = (x1 - x0, 0.045, 1.0)
        ob.data.materials.append(m["type_amber"])
        objs[f"link{i}"] = ob
    t = A3._text("THE INJECTOR, AFTER THE BEETLE", (0.0, 0.72, 3.95), size=0.24,
                 mat=m["type_amber"], extrude=0.002)
    t.rotation_euler = (math.radians(90), 0, math.radians(180))
    objs["title"] = t
    return dict(kind="card", objs=objs)


SETS = dict(leaf=leaf_world, gut=gut_world, cutaway=cutaway_world, jet=jet_world,
            lab=lab_world, foam=foam_world, tray=tray_world, card=card_world,
            blueprint=blueprint_world)


# ------------------------------------------------------------------- lighting
def light_creature():
    bpy.ops.object.light_add(type="SUN", location=(10, 16, 14))
    key = bpy.context.object
    key.data.energy = 3.0
    key.data.color = (0.74, 0.85, 1.0)
    key.data.angle = math.radians(7.0)
    key.rotation_euler = (Vector((0, 0, 0.7)) - key.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="SUN", location=(-16, -12, 9))
    rim = bpy.context.object
    rim.data.energy = 7.0
    rim.data.color = (1.0, 0.70, 0.40)
    rim.data.angle = math.radians(8.0)
    rim.rotation_euler = (Vector((0, 0, 0.8)) - rim.location).to_track_quat("-Z", "Y").to_euler()


def light_bench():
    # hard side light: the edge of every cylinder and tank, which is what makes
    # machined metal read as machined
    bpy.ops.object.light_add(type="AREA", location=(-11.0, -5.0, 6.5))
    side = bpy.context.object
    side.data.energy = 1400.0
    side.data.size = 2.2
    side.data.color = (0.72, 0.82, 1.0)
    side.rotation_euler = (Vector((0, -1.4, 3.0)) - side.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(9.0, 4.0, 5.0))
    kick = bpy.context.object
    kick.data.energy = 900.0
    kick.data.size = 1.6
    kick.data.color = (1.0, 0.66, 0.34)
    kick.rotation_euler = (Vector((0, -2.0, 2.8)) - kick.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(0.0, 8.0, 12.0))
    box = bpy.context.object
    box.data.energy = 2200.0
    box.data.size = 9.0
    box.data.color = (0.90, 0.95, 1.0)
    box.rotation_euler = (Vector((0, -1.0, 2.4)) - box.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="SUN", location=(-14, -8, 10))
    rim = bpy.context.object
    rim.data.energy = 3.0
    rim.data.color = (1.0, 0.72, 0.42)
    rim.data.angle = math.radians(9.0)
    rim.rotation_euler = (Vector((0, -2, 2.4)) - rim.location).to_track_quat("-Z", "Y").to_euler()


# ------------------------------------------------------------------- animation
def animate_subject(world, cfg, frames):
    act = cfg["action"]
    n = len(frames)
    if world["kind"] == "creature":
        rig = world["rig"]
        base_rot = tuple(rig["rig"].rotation_euler)
        base_loc = tuple(rig["rig"].location)
        for i, f in enumerate(frames):
            t = i / max(n - 1, 1)
            breath = math.sin(2 * math.pi * 1.2 * t)          # 1.2 s cycle: alive, not animated
            if act == "beetle_idle":
                # moving hold: the body never truly stops, it only slows
                A.pose_legs(rig, phase=t * math.pi * 2.4, amp=0.35)
                rig["rig"].rotation_euler = (base_rot[0] + math.radians(0.5 * breath),
                                             base_rot[1] + math.radians(0.7 * math.sin(2.1 * t)),
                                             base_rot[2] + math.radians(0.9 * math.sin(math.pi * 1.3 * t)))
                rig["rig"].scale = (1.0 + 0.006 * breath,) * 3
            elif act == "abdomen_raise":
                # anticipation -> rise -> overshoot -> settle (Johnston & Thomas,
                # applied literally: the parts do not arrive together)
                dip = -0.14 * min(t / 0.16, 1.0) ** 2
                rise = 1.0 if t < 0.16 else min((t - 0.16) / 0.52, 1.0)
                rise = 1 - (1 - rise) ** 3
                over = 0.16 * math.exp(-((t - 0.80) / 0.075) ** 2)
                lift = -34.0 * (dip + rise + over)
                A.pose_legs(rig, phase=t * math.pi * 1.8, amp=0.45)
                rig["rig"].rotation_euler = (base_rot[0] + math.radians(lift + 0.4 * breath),
                                             base_rot[1], base_rot[2])
                rig["rig"].scale = (1.0 + 0.010 * breath,
                                    1.0 + 0.010 * breath,
                                    1.0 + 0.016 * breath)
            elif act == "walk_out":
                A.pose_legs(rig, phase=t * math.pi * 12.0, amp=1.4)
                bob = 0.03 * math.sin(t * math.pi * 24.0)
                rig["rig"].location = (base_loc[0] + 3.2 * t, base_loc[1] - 0.4 * t,
                                       base_loc[2] + bob)
            else:
                A.pose_legs(rig, phase=t * math.pi * 6.0, amp=1.0)
                rig["rig"].rotation_euler = (base_rot[0] + math.radians(0.6 * breath),
                                             base_rot[1], base_rot[2])
            for ob in rig["parts"]:
                ob.keyframe_insert("rotation_euler", frame=f)
            rig["rig"].keyframe_insert("rotation_euler", frame=f)
            rig["rig"].keyframe_insert("location", frame=f)
            rig["rig"].keyframe_insert("scale", frame=f)

    elif world["kind"] == "section":
        objs = world["objs"]
        A2.animate_section(objs, dict(cfg, beat=_section_beat(act)))
        if act == "explode":
            _explode(objs, frames)


def _section_beat(act):
    return {"tanks_fill": "tank", "valve_crack": "valve", "chamber_mix": "chamber",
            "ignite": "heat", "valve_slam": "slam", "jet_train": "pulses",
            "explode": "tank", "machine_hero": "tank"}.get(act, "tank")


def _explode(objs, frames):
    """The parts step apart, then come back together: the argument, then the answer."""
    homes = {k: Vector(v.location) for k, v in objs.items() if hasattr(v, "location")}
    n = len(frames)
    for i, f in enumerate(frames):
        t = i / max(n - 1, 1)
        k = math.sin(math.pi * min(1.0, t * 1.6)) if t < 0.62 else 1.0
        for name, home in homes.items():
            ob = objs[name]
            direction = {"tank_a": Vector((-1.6, 0.0, 0.0)),
                         "tank_b": Vector((-0.8, 0.0, 0.0)),
                         "valve": Vector((0.0, 0.0, 0.6)),
                         "chamber": Vector((0.9, 0.0, 0.0)),
                         "nozzle": Vector((1.8, 0.0, 0.0))}.get(name, Vector((0, 0, 0)))
            ob.location = home + direction * (1.9 * k)
            ob.keyframe_insert("location", frame=f)


def animate_camera(cam, cfg, frames):
    target = Vector((0.0, -0.2, 0.9))
    if cfg["set"] in ("cutaway", "jet"):
        target = Vector((0.0, -2.6, 2.55))
    elif cfg["set"] in ("lab", "foam", "tray"):
        target = Vector((0.0, -1.0, 2.2))
    elif cfg["set"] in ("card", "blueprint"):
        target = Vector((0.0, 0.45, 2.55))
    elif cfg["set"] == "gut":
        target = Vector((0.0, 1.0, 0.6))
    M.kinetic_camera(cam, target, frames,
                     az=cfg["az"], el=cfg["el"], radius=cfg["radius"],
                     roll=(0.0, 1.4), shake=0.0018,
                     focus=cfg["radius"] if cam.data.dof.use_dof else None,
                     lens=(cfg["lens"], cfg["lens"] * 1.06), seed=float(cfg["start"] % 17))

    # Operator life. A flawless CG move reads as a slider; a real macro plate has
    # 1-2 px of pulse in it. Layered sines at incommensurate rates never repeat.
    rng = random.Random(cfg["start"])
    ph = [rng.uniform(0, 2 * math.pi) for _ in range(6)]
    base_loc = cam.location.copy()
    base_rot = cam.rotation_euler.copy()
    for i, f in enumerate(frames):
        t = i / 24.0
        jx = 0.030 * math.sin(1.7 * t + ph[0]) + 0.018 * math.sin(4.3 * t + ph[1])
        jy = 0.026 * math.sin(1.3 * t + ph[2]) + 0.014 * math.sin(5.1 * t + ph[3])
        roll = math.radians(0.16 * math.sin(0.9 * t + ph[4]) + 0.08 * math.sin(3.7 * t + ph[5]))
        cam.location = base_loc + Vector((jx, jy, 0.012 * math.sin(2.9 * t + ph[0])))
        cam.rotation_euler = (base_rot[0], base_rot[1], base_rot[2] + roll)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)


# ---------------------------------------------------------------------- build
def setup(scene, cfg, spp):
    scene.render.engine = "CYCLES"
    configure(scene, device="CPU", seed=11)
    scene.cycles.samples = spp
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"
    scene.cycles.use_adaptive_sampling = False
    # keep the BVH between frames: without this every plate rebuilds the scene
    scene.render.use_persistent_data = True
    # hair and glass are the two costs here; four bounces is enough for both
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.blur_glossy = 1.2
    scene.render.resolution_x = RES["x"]
    scene.render.resolution_y = RES["y"]
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.30
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.28 if cfg["set"] in ("leaf", "gut") else 0.10
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    if not NO_OPTICS:
        A.optics(glare=cfg["optics"][0], threshold=cfg["optics"][1], dispersion=0.008)


def build(cfg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = SETS[cfg["set"]](cfg) if cfg["set"] == "card" else SETS[cfg["set"]]()

    if cfg["set"] in ("leaf", "gut"):
        light_creature()
    elif cfg["set"] in ("cutaway", "jet", "lab", "foam", "tray", "blueprint", "card"):
        if cfg["set"] in ("cutaway", "jet"):
            A2.K.night_rig(key=1.7, rim=2.4, fill=0.03, focus=(0, -3, 2.6))
        else:
            light_bench()

    bpy.ops.object.camera_add(location=(0, 0, 0))
    cam = bpy.context.object
    cam.data.lens = cfg["lens"]
    cam.data.sensor_width = 36.0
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
    ap.add_argument("--shots", default="", help="comma list; empty = every shot")
    ap.add_argument("--out", default="/tmp/wetleaf/lookdev")
    ap.add_argument("--frames-dir", default="/tmp/wetleaf/frames")
    ap.add_argument("--res", default="720x405")
    ap.add_argument("--spp", type=int, default=3)
    ap.add_argument("--range", default=None)
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--look-at", type=float, default=0.5)
    a = ap.parse_args()

    RES["x"], RES["y"] = (int(v) for v in a.res.lower().split("x"))
    out = Path(a.out if a.mode == "lookdev" else a.frames_dir)
    out.mkdir(parents=True, exist_ok=True)

    tokens = [s.strip().upper() for s in a.shots.split(",") if s.strip()] or list(SHOT_PLAN)
    for token in tokens:
        if token not in SHOT_PLAN:
            raise SystemExit(f"no shot {token}; have {', '.join(SHOT_PLAN)}")
        cfg = SHOT_PLAN[token]
        scene, cam = build(cfg)
        scene.cycles.samples = a.spp
        if a.mode == "lookdev":
            f = cfg["start"] + int((cfg["end"] - cfg["start"]) * a.look_at)
            scene.frame_set(f)
            render_frame(out / f"{token}_{cfg['set']}_f{f:04d}.png")
            print(f"[{token}] lookdev -> {out}", flush=True)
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
            if done % 8 == 0:
                print(f"[{token}] {f} ({done})", flush=True)
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
