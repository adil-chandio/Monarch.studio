"""Act III of *Eaten Alive* — the argument act (S24-S43, frames 5520-10319).

Act III is the part of the film that is not about the beetle's body: it is the
argument, the kitchen experiment, the foam that ends the argument, and the
ladder of rungs. Five archetypes carry all twenty shots:

  card     typographic plate — claims, labels, gene map, missing rungs
  explode  the machine taken apart, part by part, to face the argument
  lab      glassware on the bench: peroxide + reducer, nothing else
  foam     macro foam on a leaf — the half-built cannon that wins
  macro    cuticle / gland wall at extreme magnification
  duel     two beetles, one hot spray

Same night-bench light language as Act II so the film does not change skin
between acts.

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/blender_bombardier_act3.py --mode lookdev --shots S28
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
from monarch_blender_v16.render_backend import configure  # noqa: E402

FPS = 24
FILM = REPO / "films" / "eaten-alive-then-it-fired-from-inside.json"
RES = {"x": 720, "y": 405}

# ---------------------------------------------------------------- what is said
# short on-screen words per card scene; the voice-over carries the sentences
CARDS = {
    "debate_card_gish": dict(kicker="1970s  ·  THE ARGUMENT",
                             head="IRREDUCIBLY\nCOMPLEX",
                             sub="remove one part and the beetle kills itself"),
    "book_1996": dict(kicker="1996  ·  DARWIN'S BLACK BOX",
                      head="THE SAME\nARGUMENT",
                      sub="now in a bestseller"),
    "claim_card_screen": dict(kicker="THE CLAIM, REPEATED ONLINE",
                              head="HALF A BEETLE\nWOULD EXPLODE",
                              sub="in its own face"),
    "missing_rungs": dict(kicker="WHAT IS ACTUALLY MISSING",
                          head="THE ORDER\nOF THE RUNGS",
                          sub="not the ladder"),
    "gene_map": dict(kicker="GENOMICS",
                     head="ONE SAFE\nPRECURSOR",
                     sub="peroxidase genes duplicated · both chemicals from one stock"),
    "label_card": dict(kicker="WHAT THE EVIDENCE SUPPORTS",
                       head="THE SEQUENCE\nIS UNPROVEN",
                       sub="the parts are alive · the order is not settled"),
    "claim_card_broken": dict(kicker="WHAT DIED",
                              head="THE WORD\n'IMPOSSIBLE'",
                              sub="wrong chemistry · living intermediates · parts with day jobs"),
}

# scene slug -> archetype, camera, motion beat
PLAN = {
    "debate_card_gish": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                             lens=64.0, fstop=8.0, beat="card"),
    "parts_explode_apart": dict(kind="explode", cam=(0.8, 18.5, 6.6), look=(0.0, 0.0, 2.55),
                                lens=40.0, fstop=8.0, beat="explode"),
    "book_1996": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                      lens=64.0, fstop=8.0, beat="card"),
    "claim_card_screen": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                              lens=64.0, fstop=8.0, beat="card"),
    "lab_bench_glassware": dict(kind="lab", cam=(6.4, 14.5, 6.4), look=(0, -1.4, 2.65),
                                lens=58.0, fstop=7.0, beat="setup"),
    "slow_brown_liquid": dict(kind="lab", cam=(5.0, 10.5, 4.2), look=(0, -1.2, 2.05),
                              lens=88.0, fstop=6.0, beat="brown"),
    "enzyme_micrograph": dict(kind="macro", cam=(7.0, 12.0, 6.0), look=(0, -1.0, 2.4),
                              lens=95.0, fstop=6.5, beat="enzyme"),
    "cuticle_quinone": dict(kind="macro", cam=(6.0, 11.0, 5.2), look=(0, -1.0, 2.4),
                            lens=105.0, fstop=6.0, beat="quinone"),
    "stink_sac": dict(kind="foam", cam=(6.0, 12.0, 5.0), look=(0, -1.2, 2.3),
                      lens=78.0, fstop=7.0, beat="sac"),
    "metrius_foam": dict(kind="foam", cam=(4.4, 9.2, 3.9), look=(0.3, -1.9, 1.9),
                         lens=78.0, fstop=6.0, beat="foam"),
    "foam_on_leaf": dict(kind="foam", cam=(3.6, 8.0, 3.2), look=(0.35, -2.0, 1.75),
                         lens=90.0, fstop=5.6, beat="foam"),
    "beetle_vs_beetle": dict(kind="duel", cam=(9.0, 16.0, 6.0), look=(0, -1.0, 2.4),
                             lens=70.0, fstop=7.5, beat="duel"),
    "gland_wall": dict(kind="macro", cam=(5.2, 9.5, 4.6), look=(0, -1.0, 2.35),
                       lens=110.0, fstop=5.6, beat="gland"),
    "hotter_mix": dict(kind="macro", cam=(5.6, 10.0, 4.8), look=(0, -1.0, 2.4),
                       lens=100.0, fstop=6.0, beat="hot"),
    "chamber_cuticle": dict(kind="macro", cam=(5.4, 10.0, 4.4), look=(0, -1.2, 2.3),
                            lens=105.0, fstop=5.6, beat="wall"),
    "valve_and_aim": dict(kind="explode", cam=(1.6, 9.2, 3.6), look=(0.0, 0.2, 2.55),
                          lens=80.0, fstop=6.5, beat="valve"),
    "missing_rungs": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                          lens=64.0, fstop=8.0, beat="card"),
    "gene_map": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                     lens=64.0, fstop=8.0, beat="card"),
    "label_card": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                       lens=64.0, fstop=8.0, beat="card"),
    "claim_card_broken": dict(kind="card", cam=(2.4, 12.6, 3.5), look=(0.0, 0.45, 2.60),
                              lens=64.0, fstop=8.0, beat="card"),
}


def shot_table():
    film = json.loads(FILM.read_text())
    out = {}
    for name, sh in film["shots"].items():
        if not (5520 <= sh["start"] <= 10319):
            continue
        plan = PLAN.get(sh["scene"].replace("-", "_"))
        if not plan:
            continue
        cfg = dict(plan)
        cfg.update(start=sh["start"], end=sh["end"], scene=sh["scene"])
        out[name] = cfg
    return dict(sorted(out.items()))


SHOTS = shot_table()


# --------------------------------------------------------------------- materials
def mats():
    m = S.materials()
    m["bench"] = K.principled("BenchA3", (0.020, 0.018, 0.016), rough=0.42, coat=0.45)
    m["paper"] = K.principled("Paper", (0.007, 0.007, 0.008), rough=0.90)
    m["type"] = K.principled("Type", (0.95, 0.95, 0.93), rough=0.35,
                             emit=(1.0, 0.97, 0.92), emit_strength=2.2)
    m["type_amber"] = K.principled("TypeAmber", (0.95, 0.62, 0.20), rough=0.35,
                                   emit=(1.0, 0.55, 0.14), emit_strength=3.0)
    m["type_red"] = K.principled("TypeRed", (0.90, 0.28, 0.22), rough=0.35,
                                 emit=(1.0, 0.24, 0.16), emit_strength=2.4)
    m["foam"] = K.principled("Foam", (0.86, 0.80, 0.62), rough=0.35,
                             transmission=0.25, emit=(1.0, 0.72, 0.35), emit_strength=0.25)
    m["foam_hot"] = K.principled("FoamHot", (0.95, 0.66, 0.30), rough=0.30,
                                 emit=(1.0, 0.48, 0.14), emit_strength=1.6)
    m["liquid_a"] = K.principled("PeroxideLiquid", (0.62, 0.80, 0.78), rough=0.06,
                                 transmission=0.85, ior=1.33,
                                 emit=(0.35, 0.72, 0.62), emit_strength=0.18)
    m["liquid_b"] = K.principled("EnzymeLiquid", (0.72, 0.42, 0.10), rough=0.08,
                                 transmission=0.60, ior=1.36,
                                 emit=(0.90, 0.40, 0.08), emit_strength=0.45)
    m["liquid_brown"] = K.principled("BrownLiquid", (0.19, 0.10, 0.04), rough=0.12,
                                     transmission=0.35, ior=1.36)
    return m


# ---------------------------------------------------------------------- builders
def _text(body, loc, size=1.0, mat=None, align="CENTER", extrude=0.012, spacing=1.0):
    cu = bpy.data.curves.new("txt", type="FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.space_line = spacing
    ob = bpy.data.objects.new("Text", cu)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    if mat:
        cu.materials.append(mat)
    return ob


def _plate(m, w=9.0, h=4.6, loc=(0, 0, 1.6)):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    ob = bpy.context.object
    ob.name = "Plate"
    ob.scale = (w, h, 1.0)
    ob.data.materials.append(m["paper"])
    return ob


def build_card(m, cfg, look):
    """A dark plate squared to the lens, type doing the talking.

    Cards were the first thing that looked wrong: bright paper and vertical
    text turn into a blank white sheet four metres from the camera. The fix is
    the film's own rule - the plate is part of the dark bench, the words are
    the only thing allowed to be bright.
    """
    slug = cfg["scene"].replace("-", "_")
    card = CARDS.get(slug, dict(kicker="", head=slug.replace("_", " ").upper(), sub=""))
    # the plane faces -Y; type is turned a further 180 so it reads, not mirrors
    rot = (math.radians(90), 0, 0)
    trot = (math.radians(90), 0, math.radians(180))
    K.ground(m["bench"], size=120.0, relief=0.25)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.62, 2.55), rotation=rot)
    panel = bpy.context.object
    panel.name = "Panel"
    panel.scale = (7.4, 3.9, 1.0)
    panel.data.materials.append(m["paper"])

    objs = {}
    objs["kicker"] = _text(card["kicker"], (0.0, 0.86, 3.72), size=0.235,
                           mat=m["type_amber"], extrude=0.002)
    objs["head"] = _text(card["head"], (0.0, 0.86, 3.00), size=0.60,
                         mat=m["type"], extrude=0.010, spacing=0.88)
    objs["sub"] = _text(card["sub"], (0.0, 0.86, 1.92), size=0.205,
                        mat=m["type"], extrude=0.002)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.86, 3.48), rotation=trot)
    rule = bpy.context.object
    rule.name = "Rule"
    rule.scale = (2.9, 0.010, 0.010)
    rule.data.materials.append(m["type_amber"])

    for ob in objs.values():
        ob.rotation_euler = trot
        ob.visible_shadow = False
    return objs


def build_explode(m, cfg):
    """The cannon taken apart: what the 'half a beetle' argument assumes."""
    K.ground(m["bench"], size=140.0, relief=0.3)
    objs = {}
    homes = {}
    parts = [
        ("tank_a", (-4.6, 0.0, 2.55), 1.05, m["tank"], "sphere"),
        ("tank_b", (-2.4, 0.0, 2.55), 1.05, m["tank"], "sphere"),
        ("valve", (0.0, 0.0, 2.55), 0.40, m["steel"], "barrel"),
        ("chamber", (2.2, 0.0, 2.55), 0.90, m["tank"], "cone"),
        ("nozzle", (4.4, 0.0, 2.55), 0.40, m["steel"], "cone"),
    ]
    for name, loc, r, mat, kind in parts:
        if kind == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=r, location=loc)
        elif kind == "barrel":
            bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r, depth=0.66,
                                               location=loc, rotation=(0, math.radians(90), 0))
        else:
            bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r, radius2=r * 0.55,
                                            depth=1.7, location=loc,
                                            rotation=(0, math.radians(90), 0))
        ob = bpy.context.object
        ob.name = name.title()
        ob.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        objs[name] = ob
        homes[name] = Vector(ob.location)
        if kind == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16,
                                                 radius=r * 0.86, location=loc)
            fluid = bpy.context.object
            fluid.name = name + "_fluid"
            fluid.data.materials.append(m["peroxide"] if name == "tank_a" else m["enzyme"])
            bpy.ops.object.shade_smooth()
            objs[name + "_fluid"] = fluid
            homes[name + "_fluid"] = Vector(fluid.location)
    # the tubes that hold them together are the first thing to go
    for i, (a, b) in enumerate((("tank_a", "tank_b"), ("tank_b", "valve"), ("valve", "chamber"))):
        p0 = Vector(objs[a].location)
        p1 = Vector(objs[b].location)
        d = p1 - p0
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.16, depth=d.length,
                                            location=(p0 + p1) / 2)
        t = bpy.context.object
        t.name = f"Tube{i}"
        t.rotation_euler = d.to_track_quat("Z", "Y").to_euler()  # Z of the cylinder follows d
        t.data.materials.append(m["steel"])
        objs[f"tube{i}"] = t
        homes[f"tube{i}"] = Vector(t.location)
    objs["_homes"] = homes
    return objs


def build_lab(m, cfg):
    """Two beakers, the two chemicals, and absolutely nothing else."""
    K.ground(m["bench"], size=120.0, relief=0.3)
    objs = {}
    for i, (x, mat) in enumerate(((-1.15, m["liquid_a"]), (1.15, m["liquid_b"]))):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.72, depth=1.9,
                                            location=(x, 0.0, 2.5))
        glass = bpy.context.object
        glass.name = f"Beaker{i}"
        glass.data.materials.append(m["tank"])
        bpy.ops.object.shade_smooth()
        objs[f"beaker{i}"] = glass
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.66, depth=1.05,
                                            location=(x, 0.0, 2.1))
        liq = bpy.context.object
        liq.name = f"Liquid{i}"
        liq.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        objs[f"liquid{i}"] = liq
    # a third beaker where the two are poured together
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.86, depth=2.3,
                                        location=(0.0, -2.4, 2.7))
    mix = bpy.context.object
    mix.name = "MixBeaker"
    mix.data.materials.append(m["tank"])
    bpy.ops.object.shade_smooth()
    objs["mix_beaker"] = mix
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.80, depth=0.02,
                                        location=(0.0, -2.4, 1.62))
    pool = bpy.context.object
    pool.name = "Pool"
    pool.data.materials.append(m["liquid_brown"])
    objs["pool"] = pool
    return objs


def build_macro(m, cfg):
    """Cuticle, gland wall, enzyme fluid: the same tissue at four magnifications."""
    K.ground(m["bench"], size=90.0, relief=0.5)
    objs = {}
    # a wall of chitin: overlapping slabs with a striated skin
    for i in range(7):
        x = -3.0 + i * 1.0
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.62, depth=2.4,
                                            location=(x, 0.4 - 0.22 * (i % 3), 2.5),
                                            rotation=(math.radians(90), 0, 0))
        wall = bpy.context.object
        wall.name = f"Wall{i}"
        wall.data.materials.append(m["chitin"])
        wall.scale.y = 0.55
        bpy.ops.object.shade_smooth()
        objs[f"wall{i}"] = wall
    # gland sacs pressed against the wall
    for i in range(5):
        x = -2.2 + i * 1.1
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.40,
                                             location=(x, -1.15, 2.3 + 0.15 * math.sin(i)))
        sac = bpy.context.object
        sac.name = f"Sac{i}"
        sac.data.materials.append(m["enzyme"])
        sac.scale = (1.0, 0.72, 0.9)
        bpy.ops.object.shade_smooth()
        objs[f"sac{i}"] = sac
    return objs


def build_foam(m, cfg):
    """Macro foam: the half-built cannon that works anyway."""
    K.ground(m["leaf"], size=90.0, relief=0.6)
    objs = {}
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                         location=(0.0, -1.0, 1.55))
    body = bpy.context.object
    body.name = "Abdomen"
    body.data.materials.append(m["chitin"])
    body.scale = (2.1, 1.35, 0.95)
    bpy.ops.object.shade_smooth()
    objs["abdomen"] = body
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.85,
                                          location=(0.6, -2.35, 1.5))
    foam = bpy.context.object
    foam.name = "Foam"
    foam.data.materials.append(m["foam_hot"])
    foam.scale = (1.35, 1.35, 1.1)
    objs["foam"] = foam
    # bubbles: the foam is a solid mass of them, not a smooth blob
    for i in range(26):
        a = i * 2.399
        r = 0.35 + 0.75 * ((i * 0.37) % 1.0)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=16, ring_count=8, radius=0.10 + 0.10 * ((i * 0.53) % 1.0),
            location=(0.6 + r * math.cos(a) * 0.9, -2.35 + r * math.sin(a) * 0.55,
                      1.5 + 0.55 * ((i * 0.71) % 1.0)))
        bub = bpy.context.object
        bub.name = f"Bubble{i}"
        bub.data.materials.append(m["foam"])
        bpy.ops.object.shade_smooth()
        objs[f"bubble{i}"] = bub
    return objs


def _iter_objs(beetle):
    for v in beetle.values():
        if isinstance(v, (list, tuple)):
            for ob in v:
                yield ob
        else:
            yield v


def build_duel(m, cfg):
    """Two beetles on one leaf: the spray that is merely hot already wins."""
    K.ground(m["bench"], size=140.0, relief=0.3)
    first = S.build_beetle(m)
    for ob in _iter_objs(first):
        ob.location.x -= 3.4
        ob.location.y -= 0.6
    second = S.build_beetle(m)
    for ob in _iter_objs(second):
        ob.location.x += 3.4
        ob.location.y += 0.6
        ob.rotation_euler.z += math.pi
    return dict(first)


def build_scene(m, cfg):
    kind = cfg["kind"]
    if kind == "card":
        return build_card(m, cfg, cfg["look"])
    if kind == "explode":
        return build_explode(m, cfg)
    if kind == "lab":
        return build_lab(m, cfg)
    if kind == "macro":
        return build_macro(m, cfg)
    if kind == "foam":
        return build_foam(m, cfg)
    if kind == "duel":
        return build_duel(m, cfg)
    raise SystemExit(f"unknown archetype {kind}")


# --------------------------------------------------------------------- animation
def animate(objs, cfg):
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    beat = cfg.get("beat")
    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        ease = t * t * (3 - 2 * t)

        if cfg["kind"] == "explode":
            homes = objs["_homes"]
            e = ease
            moves = {
                "tank_a": Vector((-1.5, 0.0, 0.0)) * e,
                "tank_b": Vector((-0.75, 0.0, 0.0)) * e,
                "valve": Vector((0.0, 0.0, 0.55)) * e,
                "chamber": Vector((0.85, 0.0, 0.0)) * e,
                "nozzle": Vector((1.7, 0.0, 0.0)) * e,
            }
            moves["tank_a_fluid"] = moves["tank_a"]
            moves["tank_b_fluid"] = moves["tank_b"]
            for key, delta in moves.items():
                ob = objs[key]
                ob.location = homes[key] + delta
                ob.keyframe_insert("location", frame=f)
            for i in range(3):
                tube = objs[f"tube{i}"]
                tube.scale.z = max(0.01, 1.0 - ease * 1.6)
                tube.keyframe_insert("scale", frame=f)

        elif cfg["kind"] == "foam":
            grow = 0.25 + 0.75 * min(1.0, t * 1.8)
            objs["foam"].scale = (grow, grow, grow)
            objs["foam"].keyframe_insert("scale", frame=f)
            for key, ob in objs.items():
                if key.startswith("bubble"):
                    s = 0.2 + 1.0 * min(1.0, t * 2.2)
                    ob.scale = (s, s, s)
                    ob.keyframe_insert("scale", frame=f)

        elif cfg["kind"] == "lab" and beat == "brown":
            # the whole point of the shot: colour drifts to brown, nothing explodes
            mat = objs["pool"].data.materials[0]
            bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
            mix = min(1.0, t * 1.25)
            base = bsdf.inputs["Base Color"]
            base.default_value = (0.72 - 0.53 * mix, 0.62 - 0.52 * mix, 0.45 - 0.41 * mix, 1.0)
            base.keyframe_insert("default_value", frame=f)

        elif cfg["kind"] == "macro" and beat in ("hot", "enzyme"):
            for key, ob in objs.items():
                if key.startswith("sac"):
                    mat = ob.data.materials[0]
                    bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
                    sock = bsdf.inputs["Emission Strength"]
                    sock.default_value = 0.9 + 3.4 * ease
                    sock.keyframe_insert("default_value", frame=f)


def animate_camera(cam, cfg):
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    base = Vector(cfg["cam"])
    look = Vector(cfg["look"])
    view = look - base
    dist = view.length
    fwd = view.normalized()
    right = fwd.cross(Vector((0, 0, 1)))
    right = right.normalized() if right.length > 1e-6 else Vector((1, 0, 0))
    push = 0.05 if cfg["kind"] != "card" else 0.03
    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        ease = t * t * (3 - 2 * t)
        cam.location = (base + fwd * (push * ease * dist)
                        + right * (0.045 * (ease - 0.5) * dist))
        cam.keyframe_insert("location", frame=f)


# ------------------------------------------------------------------------ render
def setup_render(scene, cfg, spp, blur=True):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = spp
    scene.cycles.use_denoising = True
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
    scene.view_settings.exposure = 0.30
    configure(scene, device="CPU", seed=11)
    scene.cycles.use_adaptive_sampling = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def build(cfg):
    scene = S.reset_scene()
    K.night_world(strength=0.03)
    m = mats()
    objs = build_scene(m, cfg)
    # one light language for the whole act
    K.night_rig(key=2.4, rim=2.6, fill=0.07, focus=(0, -1.6, 2.6))
    K.haze(density=0.0009, color=(0.15, 0.20, 0.30))
    bpy.ops.object.light_add(type="AREA", location=(0.0, 4.0, 12.0))
    box = bpy.context.object
    box.name = "Softbox"
    box.data.energy = 2400.0
    box.data.size = 10.0
    box.data.color = (0.92, 0.95, 1.0)
    box.rotation_euler = (Vector((0, -1.4, 2.6)) - box.location).to_track_quat("-Z", "Y").to_euler()
    if cfg["kind"] != "card":
        animate(objs, cfg)
    cam = K.camera(cfg["cam"], cfg["look"], cfg["lens"], cfg["fstop"])
    animate_camera(cam, cfg)
    return scene, cam


def render_frame(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["lookdev", "render"], default="lookdev")
    ap.add_argument("--shots", default="S28")
    ap.add_argument("--out", default="/tmp/bombardier_build/lookdev_act3")
    ap.add_argument("--frames-dir", default="/tmp/bombardier_build/frames_3d")
    ap.add_argument("--spp", type=int, default=4)
    ap.add_argument("--res", default="720x405")
    ap.add_argument("--range", default=None)
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--look-frame", type=float, default=0.55)
    a = ap.parse_args()

    RES["x"], RES["y"] = (int(v) for v in a.res.lower().split("x"))
    wanted = [s.strip().upper() for s in a.shots.split(",") if s.strip()]
    out = Path(a.out if a.mode == "lookdev" else a.frames_dir)
    out.mkdir(parents=True, exist_ok=True)

    def resolve(token):
        token = token.upper()
        for key in SHOTS:
            if key == token or key.startswith(token + "_"):
                return key
        raise SystemExit(f"no shot {token!r} in Act III; have {', '.join(sorted(SHOTS))}")

    total = 0
    for token in wanted:
        name = resolve(token)
        cfg = SHOTS[name]
        scene, cam = build(cfg)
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
