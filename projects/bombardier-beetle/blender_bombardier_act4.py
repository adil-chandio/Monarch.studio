"""Acts IV and V — the swallow, the survival, and the engineering (S44-S61).

Act IV (430-540 s) is the toad: 37 beetles fed to hungry toads one at a time,
one beetle swallowed and then walking out. Act V (540-620 s) is the argument
converted into engineering: pulse trains, cooling margins, blueprints, and the
end card.

Archetypes, all sharing Act II/III's night-bench light:

  lab        a dissection tray with beetles on it
  toad       the toad, lit from inside, swallowing
  stomach    the inside of a stomach: a wet cavity with the beetle alive in it
  mucus      the beetle after the stomach, wet, on its own legs
  counter    a big number on the plate (days, weeks, sprays)
  graph      emissive bars: one bang versus a train
  blueprint  line art of the injector, drawn in glowing edges
  capsule    the drug capsule the injector became
  endcard    the last card
  walkaway   the opening framing, reversed: the beetle leaves frame

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/blender_bombardier_act4.py --mode lookdev --shots S45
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
import blender_bombardier_act3 as A3  # noqa: E402
from monarch_blender_v16 import macro_kit as K  # noqa: E402
from monarch_blender_v16.render_backend import configure  # noqa: E402

FPS = 24
FILM = REPO / "films" / "eaten-alive-then-it-fired-from-inside.json"
RES = {"x": 720, "y": 405}

NUMBERS = {
    "counter_two_weeks": dict(kicker="SURVIVED", head="14 DAYS", sub="the beetle was still alive inside"),
    "counter_562": dict(kicker="RECORD", head="562 DAYS", sub="one beetle sat in a toad for over a year and a half"),
    "end_card": dict(kicker="CHEMISTRY OF SMALL THINGS", head="EATEN ALIVE\nTHEN IT FIRED\nFROM INSIDE",
                     sub="sources: Arndt et al. 2015 · Sugiura & Sato 2018 · Aneshansley & Eisner 1969"),
}

PLAN = {
    "kobe_lab": dict(kind="lab", cam=(8.0, 18.0, 7.6), look=(0.0, -1.2, 2.2), lens=44.0, fstop=7.0),
    "feeding_tray": dict(kind="lab", cam=(7.2, 15.5, 6.6), look=(0.0, -1.2, 2.05), lens=46.0, fstop=6.5),
    "toad_recoil": dict(kind="toad", cam=(27.0, 52.0, 17.0), look=(0.0, 18.0, 5.0), lens=54.0, fstop=7.0),
    "clock_timelapse": dict(kind="counter", cam=(0.4, 12.6, 3.5), look=(0.0, 0.45, 2.60), lens=64.0, fstop=8.0),
    "stomach_evert": dict(kind="stomach", cam=(7.0, 13.0, 5.0), look=(0, -1.6, 2.5), lens=72.0, fstop=6.0),
    "beetle_mucus": dict(kind="mucus", cam=(9.0, 16.0, 6.5), look=(0, -1.0, 2.6), lens=85.0, fstop=6.5),
    "counter_two_weeks": dict(kind="counter", cam=(0.4, 12.6, 3.5), look=(0.0, 0.45, 2.60), lens=64.0, fstop=8.0),
    "counter_562": dict(kind="counter", cam=(0.4, 12.6, 3.5), look=(0.0, 0.45, 2.60), lens=64.0, fstop=8.0),
    "empty_beetle": dict(kind="mucus", cam=(8.0, 15.0, 6.0), look=(0, -1.0, 2.5), lens=78.0, fstop=7.0),
    "beetle_walk_away": dict(kind="walkaway", cam=(22.0, 40.0, 16.0), look=(0, 0.0, 3.0), lens=85.0, fstop=7.5),
    "single_bang_vs_train": dict(kind="graph", cam=(0.4, 15.2, 3.9), look=(0.0, 0.30, 2.62), lens=52.0, fstop=8.0),
    "cooling_between_pulses": dict(kind="graph", cam=(0.4, 14.0, 3.7), look=(0.0, 0.30, 2.55), lens=58.0, fstop=7.5),
    "rhythm_diagram": dict(kind="graph", cam=(0.4, 14.6, 3.8), look=(0.0, 0.30, 2.60), lens=54.0, fstop=8.0),
    "injector_blueprint": dict(kind="blueprint", cam=(0.4, 13.6, 3.7), look=(0.0, 0.30, 2.58), lens=50.0, fstop=8.0),
    "blueprints_wall": dict(kind="blueprint", cam=(0.8, 15.0, 5.0), look=(0.0, 0.45, 2.80), lens=48.0, fstop=8.0),
    "drug_capsule": dict(kind="capsule", cam=(4.6, 9.6, 4.0), look=(0, -1.2, 2.35), lens=88.0, fstop=6.0),
    "blueprint_to_beetle": dict(kind="blueprint", cam=(3.0, 11.0, 4.6), look=(0.0, 0.3, 2.55), lens=70.0, fstop=7.0),
    "end_card": dict(kind="counter", cam=(0.4, 12.4, 3.4), look=(0.0, 0.45, 2.55), lens=60.0, fstop=8.0),
}


def shot_table():
    film = json.loads(FILM.read_text())
    out = {}
    for name, sh in film["shots"].items():
        if sh["start"] < 10320:
            continue
        plan = PLAN.get(sh["scene"].replace("-", "_"))
        if not plan:
            continue
        cfg = dict(plan)
        cfg.update(start=sh["start"], end=sh["end"], scene=sh["scene"])
        out[name] = cfg
    return dict(sorted(out.items()))


SHOTS = shot_table()


# --------------------------------------------------------------------- builders

def flat_quad(name, x, z, w, h, mat, y=0.82):
    # NOTE: the camera looks down -Y, so world +X lands on the left of frame.
    # Every layout below is written left-to-right in frame space and flipped here.
    """A rectangle drawn in the camera plane (X across, Z up). Thin plates in 3D
    kept turning into slabs; flat quads in world XZ stay flat by construction."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-x, y, z),
                                     rotation=(math.radians(90), 0, 0))
    ob = bpy.context.object
    ob.name = name
    ob.scale = (w, h, 1.0)
    ob.data.materials.append(mat)
    return ob


def frame_quad(name, cx, cz, w, h, t, mat, y=0.80):
    """A rectangle drawn as four thin edges: line art, not a slab."""
    o = {}
    o["top"] = flat_quad(f"{name}_t", cx, cz + h / 2, w, t, mat, y)
    o["bot"] = flat_quad(f"{name}_b", cx, cz - h / 2, w, t, mat, y)
    o["lft"] = flat_quad(f"{name}_l", cx - w / 2, cz, t, h, mat, y)
    o["rgt"] = flat_quad(f"{name}_r", cx + w / 2, cz, t, h, mat, y)
    return o


def flat_text(body, x, z, size, mat, y=0.72):
    t = A3._text(body, (-x, y, z), size=size, mat=mat, extrude=0.0015)
    t.rotation_euler = (math.radians(90), 0, math.radians(180))
    t.visible_shadow = False
    return t


def build_lab(m, cfg):
    """A metal tray, a row of beetles, one of them being picked up."""
    K.ground(m["bench"], size=120.0, relief=0.3)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.4, 1.62))
    tray = bpy.context.object
    tray.name = "Tray"
    tray.scale = (4.6, 3.0, 0.12)
    tray.data.materials.append(m["steel"])
    objs = {"tray": tray}
    beetle = S.build_beetle(m)
    for ob in A3._iter_objs(beetle):
        ob.location.x -= 1.5
        ob.location.z += 0.35
    objs.update({f"b_{k}": v for k, v in beetle.items()})
    return objs


def build_toad(m, cfg):
    K.ground(m["bench"], size=150.0, relief=0.3)
    toad = S.build_toad(m)          # same placement Act I uses
    glow = S._sphere("Gut", (3.0, 16.0, 6.0), (1.6, 1.6, 1.4), m["glow"], segments=20, rings=10)
    glow.visible_shadow = False
    return {"toad": toad, "glow": glow}


def build_stomach(m, cfg):
    """A wet cavity: the beetle is a silhouette against the stomach wall."""
    K.ground(m["bench"], size=110.0, relief=0.5)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=6.0,
                                         location=(0.0, 2.0, 3.4))
    gut = bpy.context.object
    gut.name = "GutWall"
    gut.data.materials.append(m["toad"])
    gut.scale = (1.25, 1.0, 0.85)
    bpy.ops.object.shade_smooth()
    beetle = S.build_beetle(m)
    for ob in A3._iter_objs(beetle):
        ob.location.y -= 1.2
        ob.scale = tuple(v * 0.55 for v in ob.scale)
    return {"gut": gut}


def build_mucus(m, cfg):
    """Out of the toad: the same beetle, wet, standing on its own legs."""
    K.ground(m["leaf"], size=90.0, relief=0.6)
    beetle = S.build_beetle(m)
    objs = {}
    for i, ob in enumerate(A3._iter_objs(beetle)):
        ob.location.y -= 1.0
        objs[f"part{i}"] = ob
    # a mucus skin: a slightly larger, glossy copy over the abdomen
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                         location=(0.0, 0.4, 2.6))
    skin = bpy.context.object
    skin.name = "Mucus"
    skin.data.materials.append(m["tank"])
    skin.scale = (2.3, 2.9, 1.5)
    bpy.ops.object.shade_smooth()
    objs["mucus"] = skin
    return objs


def build_counter(m, cfg):
    slug = cfg["scene"].replace("-", "_")
    A3.CARDS[slug] = NUMBERS.get(slug, dict(kicker="", head=slug.replace("_", " ").upper(), sub=""))
    objs = A3.build_card(m, cfg, cfg["look"])
    for ob in objs.values():
        ob.visible_shadow = False      # a lit word was casting a ghost of itself
    return objs


def build_graph(m, cfg):
    """One bang against a train of thirteen, on a baseline."""
    objs = {}
    objs["panel"] = flat_quad("Panel", 0.0, 2.7, 12.4, 6.0, m["paper"], y=0.55)
    base_z = 1.75
    n = 6 if cfg["scene"] == "cooling-between-pulses" else 13
    span = 7.9
    step = span / n
    for i in range(n):
        h = 1.9 if i == 0 else 0.55 + 0.5 * ((i * 7) % 3) / 2.0
        x = -span / 2 + step * (i + 0.5)
        objs[f"bar{i}"] = flat_quad(f"Bar{i}", x, base_z + h / 2, step * 0.62, h,
                                    m["type_amber"] if i == 0 else m["type"], y=0.80)
        objs[f"bar{i}"]["_x"] = x
        objs[f"bar{i}"]["_h"] = h
    objs["_base_z"] = base_z
    objs["baseline"] = flat_quad("Base", 0.0, base_z - 0.04, 9.2, 0.05, m["type"], y=0.78)
    objs["title"] = flat_text("ONE BANG  ·  THEN A TRAIN OF THIRTEEN" if n == 13
                              else "THE GAP IS THE COOLING", 0.0, 4.05, 0.22, m["type_amber"])
    return objs


def build_blueprint(m, cfg):
    """Block schematic of the injector, drawn flat on the plate."""
    objs = {}
    objs["panel"] = flat_quad("Panel", 0.0, 2.6, 12.4, 6.2, m["paper"], y=0.55)
    blocks = [
        ("tank", -2.95, 2.55, 1.4, 1.4, m["type"]),
        ("valve", -1.6, 2.55, 0.44, 0.8, m["type_amber"]),
        ("chamber", 0.6, 2.55, 1.8, 1.0, m["type"]),
        ("nozzle", 2.7, 2.55, 0.85, 0.42, m["type_amber"]),
    ]
    for name, x, z, w, h, mat in blocks:
        objs.update(frame_quad(name, x, z, w, h, 0.035, mat))
    for i, (x0, x1) in enumerate(((-2.45, -1.82), (-1.38, -0.30), (1.5, 2.27))):
        objs[f"link{i}"] = flat_quad(f"Link{i}", (x0 + x1) / 2, 2.55, x1 - x0, 0.045,
                                     m["type_amber"], y=0.78)
    labels = [(-2.95, "PEROXIDE +\nHYDROQUINONE"), (-1.6, "VALVE"),
              (0.6, "CHAMBER"), (2.7, "NOZZLE")]
    for i, (x, txt) in enumerate(labels):
        objs[f"label{i}"] = flat_text(txt, x, 1.30, 0.17, m["type"])
    objs["title"] = flat_text("THE INJECTOR, AFTER THE BEETLE" if cfg["scene"] == "injector-blueprint"
                              else "THE SAME MACHINE, TWELVE TIMES", 0.0, 4.02, 0.24, m["type_amber"])
    return objs


def build_capsule(m, cfg):
    """The lab version of the same machine: a capsule with two chambers."""
    K.ground(m["bench"], size=110.0, relief=0.4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.85, depth=3.2,
                                        location=(0, -0.6, 2.5),
                                        rotation=(0, math.radians(90), math.radians(24)))
    body = bpy.context.object
    body.name = "Capsule"
    body.data.materials.append(m["tank"])
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.70, depth=1.3,
                                        location=(-0.95, -0.6, 2.36),
                                        rotation=(0, math.radians(90), math.radians(24)))
    a = bpy.context.object
    a.name = "ChamberA"
    a.data.materials.append(m["peroxide"])
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.70, depth=1.3,
                                        location=(0.95, -0.6, 2.64),
                                        rotation=(0, math.radians(90), math.radians(24)))
    b = bpy.context.object
    b.name = "ChamberB"
    b.data.materials.append(m["enzyme"])
    return {"capsule": body, "a": a, "b": b}


def build_walkaway(m, cfg):
    K.ground(m["leaf"], size=110.0, relief=0.6)
    beetle = S.build_beetle(m)
    objs = {}
    for i, ob in enumerate(A3._iter_objs(beetle)):
        objs[f"part{i}"] = ob
    return objs


def build_scene(m, cfg):
    kind = cfg["kind"]
    if kind == "lab":
        return build_lab(m, cfg)
    if kind == "toad":
        return build_toad(m, cfg)
    if kind == "stomach":
        return build_stomach(m, cfg)
    if kind == "mucus":
        return build_mucus(m, cfg)
    if kind == "counter":
        return build_counter(m, cfg)
    if kind == "graph":
        return build_graph(m, cfg)
    if kind == "blueprint":
        return build_blueprint(m, cfg)
    if kind == "capsule":
        return build_capsule(m, cfg)
    if kind == "walkaway":
        return build_walkaway(m, cfg)
    raise SystemExit(f"unknown archetype {kind}")


# --------------------------------------------------------------------- animation
def animate(objs, cfg):
    start, end = cfg["start"], cfg["end"]
    n = end - start + 1
    kind = cfg["kind"]

    if kind == "toad":
        glow = objs["glow"]
        mat = glow.data.materials[0]
        bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
        sock = bsdf.inputs["Emission Strength"]
        for i, f in enumerate(range(start, end + 1)):
            t = i / max(n - 1, 1)
            # two muffled pops from inside the toad, then stillness
            pulse = math.exp(-((t - 0.35) ** 2) / 0.004) + 0.8 * math.exp(-((t - 0.62) ** 2) / 0.004)
            sock.default_value = 0.3 + 9.0 * pulse
            sock.keyframe_insert("default_value", frame=f)

    elif kind == "mucus":
        film = objs.get("mucus")
        if film:
            for i, f in enumerate(range(start, end + 1)):
                t = i / max(n - 1, 1)
                s = 1.0 + 0.03 * math.sin(2 * math.pi * 3.0 * t)
                film.scale = (2.3 * s, 2.9 * s, 1.5 * s)
                film.keyframe_insert("scale", frame=f)

    elif kind == "walkaway":
        for i, f in enumerate(range(start, end + 1)):
            t = i / max(n - 1, 1)
            for key, ob in objs.items():
                home = ob.get("_home")
                if home is None:
                    ob["_home"] = tuple(ob.location)
                    home = ob["_home"]
                ob.location = (home[0] + 7.0 * t, home[1] - 3.2 * t, home[2])
                ob.keyframe_insert("location", frame=f)

    elif kind == "graph":
        base_z = objs["_base_z"]
        for i, f in enumerate(range(start, end + 1)):
            t = i / max(n - 1, 1)
            for key, ob in objs.items():
                if not key.startswith("bar"):
                    continue
                idx = int(key[3:])
                grow = min(1.0, max(0.0, (t - idx * 0.04) * 5.0))
                h = ob["_h"] * grow
                ob.scale = (ob.scale.x, max(0.001, h), 1.0)
                ob.location = (ob["_x"], ob.location.y, base_z + h / 2)
                ob.keyframe_insert("scale", frame=f)
                ob.keyframe_insert("location", frame=f)

    elif kind == "capsule":
        for i, f in enumerate(range(start, end + 1)):
            t = i / max(n - 1, 1)
            objs["a"].rotation_euler = (0, math.radians(90), math.radians(24 + 18 * t))
            objs["a"].keyframe_insert("rotation_euler", frame=f)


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
    push = 0.06 if cfg["kind"] in ("toad", "stomach", "mucus") else 0.035
    for i, f in enumerate(range(start, end + 1)):
        t = i / max(n - 1, 1)
        ease = t * t * (3 - 2 * t)
        cam.location = (base + fwd * (push * ease * dist)
                        + right * (0.04 * (ease - 0.5) * dist))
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
    scene.view_settings.exposure = 0.34
    configure(scene, device="CPU", seed=11)
    scene.cycles.use_adaptive_sampling = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def build(cfg):
    scene = S.reset_scene()
    K.night_world(strength=0.03)
    m = A3.mats()
    objs = build_scene(m, cfg)
    K.night_rig(key=2.6, rim=3.2, fill=0.10, focus=(0, -1.0, 2.8))
    K.haze(density=0.0008, color=(0.14, 0.19, 0.30))
    bpy.ops.object.light_add(type="AREA", location=(0.0, 4.0, 12.0))
    box = bpy.context.object
    box.name = "Softbox"
    box.data.energy = 2200.0
    box.data.size = 10.0
    box.data.color = (0.92, 0.95, 1.0)
    box.rotation_euler = (Vector((0, -1.2, 2.6)) - box.location).to_track_quat("-Z", "Y").to_euler()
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
    ap.add_argument("--shots", default="S45")
    ap.add_argument("--out", default="/tmp/bombardier_build/lookdev_act4")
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
        raise SystemExit(f"no shot {token!r} in Act IV/V; have {', '.join(sorted(SHOTS))}")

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
