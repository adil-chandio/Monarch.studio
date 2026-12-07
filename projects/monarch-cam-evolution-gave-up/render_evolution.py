#!/usr/bin/env python3
"""Monarch Cam 5-Animals production renderer.

Headless Blender 4.5.17 / Cycles / OIDN / native 180-degree motion blur.
Run through the bootstrapped venv, not the system Python:
  LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 render_evolution.py --mode lookdev --scene S0
  LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 render_evolution.py --mode render --scene S0 --start 0 --end 47 --quality preview

Frame arguments are scene-local, zero-based, inclusive. Images go outside Git by default.
"""
from __future__ import annotations
import argparse
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import bpy
import mathutils
from mathutils import Vector

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parents[1]
SDK_DIR = REPO_ROOT / "sdk"
sys.path.insert(0, str(SDK_DIR))

from monarch_blender_v16.asset_paths import require_asset
from monarch_blender_v16.cinema_camera_rig import aim_camera_with_shake
from monarch_blender_v16.retention_compositor import setup_blender45_optical_compositor

REGISTRY = json.loads((PROJECT_DIR / "scene_registry.json").read_text(encoding="utf-8"))
FPS = int(REGISTRY["delivery"]["fps"])
DEFAULT_BUILD = Path(os.environ.get("MONARCH_EVOLUTION_BUILD", "/tmp/monarch_cam_evolution_build"))
CAPTION_SCHEDULE = []
_SRT_RE = re.compile(r"(?m)^\d+\s*\n(\d{2}):(\d{2}):(\d{2}),(\d{3}) --> (\d{2}):(\d{2}):(\d{2}),(\d{3})\s*\n([^\n]+)")
for _match in _SRT_RE.finditer((PROJECT_DIR / "captions.srt").read_text(encoding="utf-8")):
    h0, m0, s0, ms0, h1, m1, s1, ms1 = map(int, _match.groups()[:8])
    _caption = _match.group(9).strip()
    CAPTION_SCHEDULE.append((h0*3600 + m0*60 + s0 + ms0/1000.0,
                             h1*3600 + m1*60 + s1 + ms1/1000.0, _caption))
IMPACT_FRAMES = [int(c["frame"]) for c in json.loads((PROJECT_DIR / "cue_sheet.json").read_text(encoding="utf-8"))["cues"] if c["type"] == "impact_hit"]
PLAN_PATH = PROJECT_DIR / "director-plan.json"
if PLAN_PATH.exists():
    _plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    HUD_FREE_WINDOWS = [tuple(map(float, pair)) for pair in _plan.get("sound_dramaturgy", {}).get("protected_hud_free_climax_windows_s", [])]
else:
    HUD_FREE_WINDOWS = []

SPECIES = {
    "babirusa": {
        "base": (0.23, 0.095, 0.040, 1.0), "accent": (0.42, 0.22, 0.10, 1.0), "dark": (0.025, 0.018, 0.014, 1.0),
        "body": [(0, 0, 1.35, (1.35, .58, .68)), (-.72, 0, 1.56, (.67, .52, .65)), (0.76, 0, 1.43, (.74, .54, .54)),
                 (-.65, 0, .78, (.43, .42, .52)), (.48, 0, .82, (.46, .42, .53)), (-.95, 0, 1.14, (.36, .39, .36)),
                 (1.22, 0, 1.70, (.58, .43, .44)), (1.66, 0, 1.53, (.54, .37, .29))],
        "eye": (1.35, -.405, 1.88), "eye_size": .075,
    },
    "sloth": {
        "base": (0.30, 0.20, 0.10, 1.0), "accent": (0.49, 0.36, 0.20, 1.0), "dark": (0.075, 0.045, 0.025, 1.0),
        "body": [(0, 0, 1.35, (1.02, .57, .88)), (-.2, 0, 1.83, (.77, .55, .64)), (0.72, 0, 1.42, (.54, .46, .63)),
                 (-.85, 0, 1.15, (.42, .4, .72)), (.80, 0, .82, (.34, .34, .68)), (1.05, 0, 1.93, (.46, .42, .43)),
                 (1.36, 0, 1.76, (.33, .35, .27))],
        "eye": (1.42, -.337, 1.94), "eye_size": .055,
    },
    "panda": {
        "base": (0.70, 0.71, 0.66, 1.0), "accent": (0.90, 0.88, 0.83, 1.0), "dark": (0.035, 0.032, 0.030, 1.0),
        "body": [(0, 0, 1.34, (1.05, .67, .93)), (-.12, 0, 1.77, (.77, .60, .59)), (-.72, 0, 1.12, (.52, .51, .60)),
                 (.73, 0, 1.20, (.48, .50, .60)), (1.00, 0, 2.00, (.57, .51, .56)), (1.37, 0, 1.75, (.41, .38, .34)),
                 (-.90, 0, .65, (.43, .42, .60)), (.78, 0, .65, (.42, .43, .60))],
        "eye": (1.20, -.46, 2.18), "eye_size": .065,
    },
    "koala": {
        "base": (0.35, 0.36, 0.34, 1.0), "accent": (0.57, 0.55, 0.51, 1.0), "dark": (0.055, 0.040, 0.032, 1.0),
        "body": [(0, 0, 1.18, (.94, .56, .88)), (.58, 0, 1.78, (.72, .55, .58)), (-.72, 0, 1.08, (.43, .40, .57)),
                 (.72, 0, 1.11, (.42, .42, .56)), (.89, 0, 1.95, (.57, .48, .62)), (1.26, 0, 1.70, (.40, .34, .30)),
                 (-.88, 0, .57, (.43, .38, .53)), (.78, 0, .56, (.40, .38, .52))],
        "eye": (1.25, -.42, 2.02), "eye_size": .055,
    },
    "kakapo": {
        "base": (0.36, 0.39, 0.18, 1.0), "accent": (0.56, 0.53, 0.26, 1.0), "dark": (0.055, 0.040, 0.027, 1.0),
        "body": [(-.06, 0, 1.04, (1.00, .69, .82)), (-.63, 0, .82, (.54, .54, .53)), (.75, 0, .90, (.45, .51, .48)),
                 (.84, 0, 1.51, (.48, .43, .44)), (1.12, 0, 1.28, (.37, .35, .33)), (-.79, 0, .40, (.43, .34, .29)),
                 (.67, 0, .38, (.41, .34, .28))],
        "eye": (1.00, -.38, 1.65), "eye_size": .052,
    },
}

# All easing in this engine is smooth, curved and deterministic.
def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease5(x: float) -> float:
    x = clamp01(x)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def ease_out(x: float) -> float:
    x = clamp01(x)
    q = 1.0 - x
    return 1.0 - q * q * q * q


def ease_in(x: float) -> float:
    x = clamp01(x)
    return x * x * x * x


def curved_mix(a, b, x: float, mode="smooth"):
    u = ease5(x) if mode == "smooth" else (ease_out(x) if mode == "out" else ease_in(x))
    return a + (b - a) * u


def soft_pulse(t: float, center: float, width: float) -> float:
    return math.exp(-((t - center) / max(width, 1e-4)) ** 2)


def local_frame(global_frame: int, scene_spec: dict) -> int:
    return global_frame - int(scene_spec["start_frame"])


def shot_for_frame(scene_spec: dict, global_frame: int) -> dict:
    for shot in scene_spec["shots"]:
        if shot["start_frame"] <= global_frame <= shot["end_frame"]:
            return shot
    return scene_spec["shots"][-1]


def linear_to_hex(rgb):
    return tuple(max(0.0, min(1.0, v)) for v in rgb)


def link_obj(obj, collection=None):
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def create_material(name: str, color, *, roughness=.42, sss=.22, emission=None, emission_strength=0.0, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    try:
        mat.surface_render_method = "DITHERED"
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.subsurface_method = "BURLEY"
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, .58, .24)
    bsdf.inputs["Subsurface Scale"].default_value = .11 if sss > .05 else .025
    bsdf.inputs["Coat Weight"].default_value = .24
    bsdf.inputs["Coat Roughness"].default_value = .24
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    tex = nt.nodes.new("ShaderNodeTexCoord")
    macro = nt.nodes.new("ShaderNodeTexNoise")
    macro.inputs["Scale"].default_value = 5.2
    macro.inputs["Detail"].default_value = 5.0
    macro.inputs["Roughness"].default_value = .66
    nt.links.new(tex.outputs["Object"], macro.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .22
    ramp.color_ramp.elements[0].color = tuple(c * .68 for c in color[:3]) + (1.0,)
    ramp.color_ramp.elements[1].position = .78
    ramp.color_ramp.elements[1].color = tuple(min(.99, c * 1.22 + .035) for c in color[:3]) + (1.0,)
    nt.links.new(macro.outputs["Fac"], ramp.inputs["Fac"])

    # Zero-ray curvature variation: Cycles Pointiness, never AO shader nodes.
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    curv = nt.nodes.new("ShaderNodeValToRGB")
    curv.color_ramp.elements[0].position = .24
    curv.color_ramp.elements[0].color = (.45, .45, .45, 1.0)
    curv.color_ramp.elements[1].position = .72
    curv.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], curv.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = .20
    nt.links.new(ramp.outputs["Color"], mix.inputs[1])
    nt.links.new(curv.outputs["Color"], mix.inputs[2])
    nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])

    micro = nt.nodes.new("ShaderNodeTexNoise")
    micro.inputs["Scale"].default_value = 74.0
    micro.inputs["Detail"].default_value = 3.0
    nt.links.new(tex.outputs["Object"], micro.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .12
    bump.inputs["Distance"].default_value = .025
    nt.links.new(micro.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    opacity_mix = nt.nodes.new("ShaderNodeMixShader")
    opacity_mix.name = "Material_Opacity_Control"
    opacity_mix.inputs[0].default_value = 1.0  # 1 = fully shaded surface; 0 = transparent.
    transparent = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(transparent.outputs["BSDF"], opacity_mix.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], opacity_mix.inputs[2])
    nt.links.new(opacity_mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_metaball(name: str, parts, material, collection=None, resolution=.12):
    data = bpy.data.metaballs.new(name + "_field")
    data.resolution = resolution
    data.render_resolution = resolution * .55
    data.threshold = .62
    for x, y, z, size in parts:
        el = data.elements.new()
        el.type = "ELLIPSOID"
        el.co = (x, y, z)
        el.radius = 1.0
        el.size_x, el.size_y, el.size_z = size
    obj = bpy.data.objects.new(name, data)
    link_obj(obj, collection)
    data.materials.append(material)
    return obj


def make_curve(name: str, points, material, bevel=.06, collection=None, radii=None, cyclic=False):
    data = bpy.data.curves.new(name + "_curve", "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 16
    data.bevel_depth = bevel
    data.bevel_resolution = 4
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for i, p in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
        if radii and i < len(radii):
            bp.radius = radii[i]
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    link_obj(obj, collection)
    if material:
        data.materials.append(material)
    return obj


def make_leaf(name, center, length, width, material, collection=None, bend=.12):
    # A curved, vein-bearing mesh leaf, not a flat card.
    verts, faces = [], []
    rows, cols = 12, 7
    cx, cy, cz = center
    for i in range(rows + 1):
        u = i / rows
        half = math.sin(math.pi * u) * width * .5
        for j in range(cols + 1):
            v = (j / cols) * 2.0 - 1.0
            verts.append((cx + (u - .5) * length, cy + v * half, cz + bend * math.sin(math.pi * u) * (1.0 - v * v)))
    for i in range(rows):
        for j in range(cols):
            a = i * (cols + 1) + j
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)
    for poly in mesh.polygons:
        poly.use_smooth = True
    sub = obj.modifiers.new("Leaf micro curvature", "SUBSURF")
    sub.levels = 1
    solid = obj.modifiers.new("Leaf membrane", "SOLIDIFY")
    solid.thickness = .012
    return obj


def make_ellipsoid(name, location, scale, material, collection=None, parent=None, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    if material:
        obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
        obj.location = location
    if collection:
        # bpy operator links to active scene; move to requested collection if needed.
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)
    return obj


def make_empty(name, collection=None, parent=None, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    link_obj(obj, collection)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = .15
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    obj.location = location
    return obj


def parent_local(obj, parent, loc=None):
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()
    if loc is not None:
        obj.location = loc
    return obj


def setup_world(scene, hdri_rel, camera_color=(.005, .006, .010, 1.0), strength=.42, rot_z=.0):
    hdri = require_asset(hdri_rel)
    world = bpy.data.worlds.new("Evolution_World")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    env_bg = nt.nodes.new("ShaderNodeBackground")
    env_bg.inputs["Strength"].default_value = strength
    tex = nt.nodes.new("ShaderNodeTexEnvironment")
    tex.image = bpy.data.images.load(hdri, check_existing=True)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = rot_z
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], env_bg.inputs["Color"])
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Color"].default_value = camera_color
    cam_bg.inputs["Strength"].default_value = 1.0
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(env_bg.outputs["Background"], mix.inputs[1])
    nt.links.new(cam_bg.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


def aim_light(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_area_light(name, loc, target, color, energy, size, collection=None):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    link_obj(obj, collection)
    obj.location = loc
    aim_light(obj, target)
    return obj


def composite_screen_overlays_png(path: Path, global_frame: int, scene_id: str):
    """Composite clean, camera-locked keyword/title graphics after the optical render."""
    sec = global_frame / FPS
    hud_free = any(a <= sec < b for a, b in HUD_FREE_WINDOWS)
    title_active = scene_id == "S0" and 14.0 <= sec < 20.0 and not hud_free
    caption_text = None if hud_free or title_active else next(
        (caption for a, b, caption in CAPTION_SCHEDULE if a <= sec < b), None
    )
    if not caption_text and not title_active:
        return

    image = Image.open(path).convert("RGBA")
    width, height = image.size
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font_path = REPO_ROOT / "sdk" / "monarch_blender_v16" / "fonts" / "Montserrat-VF.ttf"

    def load_font(size, weight):
        font = ImageFont.truetype(str(font_path), size=max(10, int(size)))
        try:
            font.set_variation_by_name(weight)
        except Exception:
            pass
        return font

    def measure(text, font, multiline=False, spacing=0):
        if multiline:
            box = draw.multiline_textbbox((0, 0), text, font=font, spacing=spacing, align="center")
        else:
            box = draw.textbbox((0, 0), text, font=font)
        return box, box[2] - box[0], box[3] - box[1]

    def draw_card(text, center_y, base_size, max_width, fill, weight, multiline=False,
                  anchor_x=None, align="center"):
        spacing = max(2, int(height * .012)) if multiline else 0
        font = load_font(base_size, weight)
        box, text_w, text_h = measure(text, font, multiline, spacing)
        while text_w > max_width and font.size > 12:
            font = load_font(font.size - 1, weight)
            box, text_w, text_h = measure(text, font, multiline, spacing)
        if align == "left":
            x = (int(width * .08) if anchor_x is None else anchor_x) - box[0]
        elif align == "right":
            x = (int(width * .92) if anchor_x is None else anchor_x) - text_w - box[0]
        else:
            x = (width - text_w) * .5 - box[0]
        y = center_y - text_h * .5 - box[1]
        stroke_width = max(2, int(height * .0035))
        if multiline:
            draw.multiline_text((x + 1, y + 2), text, font=font, fill=(0, 0, 0, 150),
                                spacing=spacing, align=align)
            draw.multiline_text((x, y), text, font=font, fill=fill, spacing=spacing,
                                align=align, stroke_width=stroke_width,
                                stroke_fill=(8, 9, 12, 250))
        else:
            draw.text((x + 1, y + 2), text, font=font, fill=(0, 0, 0, 150))
            draw.text((x, y), text, font=font, fill=fill,
                      stroke_width=stroke_width, stroke_fill=(8, 9, 12, 250))

    if title_active:
        title = "5 ANIMALS\nEVOLUTION CLEARLY\nGAVE UP ON"
        draw_card(title, int(height * .29), int(height * .078), int(width * .50),
                  (250, 249, 244, 255), "Bold", multiline=True,
                  anchor_x=int(width * .065), align="left")
    elif caption_text:
        is_stat = bool(re.search(r"\d|\b[ABCDE]\s*/|\bB[+-]\b", caption_text, re.IGNORECASE))
        font_size = int(height * (.060 if is_stat else .052))
        if scene_id == "S0" and 168 <= global_frame < 336:
            # The tusk/skull macro has clear negative space at upper-left; keep the label off the anatomy.
            draw_card(caption_text, int(height * .105), font_size, int(width * .46),
                      (255, 211, 104, 255), "SemiBold", multiline="\n" in caption_text,
                      anchor_x=int(width * .055), align="left")
        else:
            caption_y = .87 if scene_id == "S6" else .842
            draw_card(caption_text, int(height * caption_y), font_size, int(width * .86),
                      (255, 211, 104, 255), "SemiBold", multiline="\n" in caption_text)

    Image.alpha_composite(image, overlay).convert("RGB").save(path, format="PNG", optimize=False)

def _impact_speed(progress):
    if progress <= .5:
        return 2.5 + (.25 - 2.5) * ease5(progress * 2.0)
    return .25 + (1.0 - .25) * ease5((progress - .5) * 2.0)


def impact_warped_time(global_sec):
    # A one-second time remap per impact: 250% approach -> 25% at reveal -> 100% recovery.
    # The positive pre-roll and negative recovery integrate to zero, preserving shot timing.
    offset = 0.0
    for frame in IMPACT_FRAMES:
        impact_sec = frame / FPS
        x = global_sec - impact_sec
        if not (-.5 < x < .5):
            continue
        end = x + .5
        steps = 20
        h = end / steps
        accum = 0.0
        for i in range(steps + 1):
            p = i / steps * end
            weight = 1.0 if i in (0, steps) else (4.0 if i % 2 else 2.0)
            accum += weight * (_impact_speed(p) - 1.0)
        offset += accum * h / 3.0
    return global_sec + offset


def build_creature(kind: str, collection, root_location=(0, 0, 0), scale=1.0, xray=True):
    cfg = SPECIES[kind]
    root = make_empty(f"{kind.title()}_Root", collection, location=root_location)
    root.scale = (scale, scale, scale)
    main_mat = create_material(f"{kind}_soft_cuticle", cfg["base"], sss=.34 if kind in {"sloth", "koala", "kakapo"} else .20)
    light_mat = create_material(f"{kind}_warm_highlights", cfg["accent"], roughness=.5, sss=.42)
    dark_mat = create_material(f"{kind}_deep_markings", cfg["dark"], roughness=.28, sss=.08)
    bone_mat = create_material(f"{kind}_clinical_bone", (.10, .48, .66, 1.0), roughness=.42, sss=.18,
                               emission=(.025, .20, .34, 1.0), emission_strength=.52)
    ivory_mat = create_material(f"{kind}_ivory", (.88, .74, .49, 1.0), roughness=.25, sss=.07)

    body = make_metaball(f"{kind.title()}_ContinuousBody", cfg["body"], main_mat, collection)
    parent_local(body, root, (0, 0, 0))
    parts = {"root": root, "body": body, "shell_material": main_mat, "appendages": [], "motes": [], "xray": []}

    # Soft markings and living features.
    eye = make_ellipsoid(f"{kind}_eye", cfg["eye"], (cfg["eye_size"], cfg["eye_size"] * .55, cfg["eye_size"]), dark_mat, collection, root)
    eye_hi = make_ellipsoid(f"{kind}_eye_catchlight", (cfg["eye"][0] + .025, cfg["eye"][1] - .036, cfg["eye"][2] + .025),
                            (.018, .012, .018), create_material(f"{kind}_eye_glint", (1, .77, .45, 1), sss=0, emission=(1, .62, .26, 1), emission_strength=.9), collection, root)
    parts["appendages"].extend([eye, eye_hi])

    if kind == "babirusa":
        # The paired upper tusks are tapered curves, anatomically suggestive but never shown as an injury.
        far_tusk = make_curve("Babirusa_Tusk_Far", [(1.52, .17, 1.56), (1.70, .16, 1.90), (1.73, .16, 2.28), (1.57, .16, 2.57), (1.18, .16, 2.62)], ivory_mat, .105, collection, [1.0, .90, .72, .46, .10])
        near_tusk = make_curve("Babirusa_Tusk_Near", [(1.52, -.32, 1.56), (1.72, -.38, 1.93), (1.76, -.39, 2.35), (1.55, -.39, 2.71), (1.10, -.39, 2.76)], ivory_mat, .12, collection, [1.0, .96, .72, .42, .08])
        for o in (far_tusk, near_tusk):
            parent_local(o, root)
            parts["appendages"].append(o)
        ear_left = make_curve("Babirusa_Ear_L", [(1.10, -.05, 2.00), (1.00, -.08, 2.40), (.82, -.08, 2.56)], light_mat, .14, collection, [1.0, .85, .10])
        ear_right = make_curve("Babirusa_Ear_R", [(1.10, .18, 2.00), (1.04, .22, 2.38), (.89, .23, 2.50)], main_mat, .12, collection, [1.0, .8, .10])
        for o in (ear_left, ear_right):
            parent_local(o, root)
            parts["appendages"].append(o)
        # Skull is a separate glowing cyan form revealed through the intact shell.
        skull_parts = [(0.60, -.05, 1.91, (.48, .31, .34)), (1.00, -.05, 1.82, (.40, .27, .24)),
                       (1.34, -.05, 1.71, (.28, .21, .18)), (.30, -.05, 1.73, (.25, .22, .20))]
        skull = make_metaball("Babirusa_Clinical_Skull", skull_parts, bone_mat, collection, .10)
        parent_local(skull, root, (0, -.12, 0))
        jaw = make_curve("Babirusa_Jawline_Xray", [(0.23, -.42, 1.58), (.58, -.44, 1.48), (1.04, -.43, 1.46), (1.48, -.40, 1.55)], bone_mat, .042, collection)
        parent_local(jaw, root)
        parts["xray"].extend([skull, jaw])
        parts["near_tusk"] = near_tusk

    elif kind == "sloth":
        # Long curved arms, hooked claws, and a living branch with spring-lag sway.
        branch_mat = create_material("Canopy_Bark_SSS", (.12, .055, .026, 1), roughness=.75, sss=.10)
        branch = make_curve("Sloth_Branch", [(-3.0, .3, 2.85), (-1.2, .20, 3.05), (.65, .2, 2.98), (2.8, .25, 3.2)], branch_mat, .18, collection)
        # Parent the perch with the sloth so it disappears during the cold-open species montage.
        parent_local(branch, root)
        parts["appendages"].append(branch)
        for sign, offset in [(-1, -.35), (1, .32)]:
            arm = make_curve(f"Sloth_Arm_{sign}", [(0.20, offset, 2.0), (.68, offset, 2.40), (1.23, offset, 2.42), (1.62, offset, 2.95)], light_mat, .19, collection, [1.0, 1.0, .83, .56])
            claw = make_curve(f"Sloth_Claw_{sign}", [(1.55, offset, 2.92), (1.68, offset, 3.10), (1.57, offset, 3.25)], ivory_mat, .055, collection, [1.0, .8, .08])
            parent_local(arm, root); parent_local(claw, root)
            parts["appendages"].extend([arm, claw])
        skull = make_metaball("Sloth_Clinical_Skull", [(1.0, 0, 1.98, (.32, .26, .3)), (1.26, 0, 1.88, (.24, .20, .16))], bone_mat, collection)
        parent_local(skull, root); parts["xray"].append(skull)
        parts["branch"] = branch

    elif kind == "panda":
        # Distinct eye patches and thumb / radial-sesamoid bone; belly remains elastic.
        for x in (1.10, 1.46):
            patch = make_ellipsoid("Panda_Eye_Patch", (x, -.468, 2.05), (.13, .055, .17), dark_mat, collection, root)
            parts["appendages"].append(patch)
        ear_l = make_ellipsoid("Panda_Ear_L", (.76, -.02, 2.34), (.18, .16, .19), dark_mat, collection, root)
        ear_r = make_ellipsoid("Panda_Ear_R", (1.50, -.02, 2.34), (.18, .16, .19), dark_mat, collection, root)
        panda_nose = make_ellipsoid("Panda_Nose", (1.58, -.45, 1.80), (.095, .085, .075), dark_mat, collection, root)
        parts["appendages"].extend([ear_l, ear_r, panda_nose])
        thumb = make_metaball("Panda_Radial_Sesamoid", [(-.50, -.62, 1.38, (.25, .12, .13)), (-.34, -.66, 1.55, (.14, .10, .23))], bone_mat, collection)
        parent_local(thumb, root); parts["xray"].append(thumb)
        bamboo_mat = create_material("Panda_Bamboo_SSS", (.12, .34, .10, 1), roughness=.55, sss=.28)
        bamboo = make_curve("Panda_Bamboo_Stem", [(-.45, -.62, 1.28), (-.10, -.72, 1.55), (.25, -.72, 1.83), (.60, -.69, 2.03)], bamboo_mat, .08, collection)
        parent_local(bamboo, root); parts["appendages"].append(bamboo)
        parts["belly"] = body

    elif kind == "koala":
        # Broad sculpted ears, dark nose, and a smooth-brain visual cue.
        ear_l = make_metaball("Koala_Ear_L", [(.18, -.01, 2.20, (.52, .18, .47)), (.10, -.02, 2.22, (.42, .13, .38))], light_mat, collection)
        ear_r = make_metaball("Koala_Ear_R", [(1.58, -.01, 2.20, (.52, .18, .47)), (1.70, -.02, 2.22, (.42, .13, .38))], light_mat, collection)
        parent_local(ear_l, root); parent_local(ear_r, root)
        nose = make_ellipsoid("Koala_Nose", (1.40, -.39, 1.77), (.23, .16, .32), dark_mat, collection, root)
        parts["appendages"].extend([ear_l, ear_r, nose])
        brain = make_metaball("Koala_Smooth_Brain_Xray", [(1.05, -.10, 2.06, (.38, .27, .27))], bone_mat, collection)
        parent_local(brain, root); parts["xray"].append(brain)
        parts["ears"] = [ear_l, ear_r]

    elif kind == "kakapo":
        # Plump silhouette, softly articulated wing lobes, feather filaments and a small curved beak.
        wing_l = make_metaball("Kakapo_Wing_L", [(-.05, -.50, 1.18, (.55, .17, .35)), (.28, -.52, 1.04, (.48, .15, .27))], light_mat, collection)
        wing_r = make_metaball("Kakapo_Wing_R", [(-.05, .48, 1.18, (.55, .17, .35)), (.28, .50, 1.04, (.48, .15, .27))], light_mat, collection)
        parent_local(wing_l, root); parent_local(wing_r, root)
        beak = make_curve("Kakapo_Beak", [(1.08, -.31, 1.51), (1.35, -.40, 1.43), (1.50, -.38, 1.33)], ivory_mat, .09, collection, [1.0, .6, .05])
        parent_local(beak, root)
        parts["appendages"].extend([wing_l, wing_r, beak])
        feathers = []
        for i in range(8):
            x = -.65 + i * .20
            z = 1.28 + .18 * math.sin(i * .75)
            f = make_curve(f"Kakapo_Feather_{i:02d}", [(x, -.60, z), (x + .10, -.69, z + .20), (x + .28, -.66, z + .28)], light_mat, .027, collection, [1.0, .65, .05])
            parent_local(f, root); feathers.append(f)
        parts["feathers"] = feathers
        brain = make_metaball("Kakapo_Clinical_Skull", [(1.0, -.06, 1.65, (.28, .22, .24))], bone_mat, collection)
        parent_local(brain, root); parts["xray"].append(brain)

    # A translucent clinical shell lets the X-ray layer read without gore or a peeled wound.
    shell_opacity = main_mat.node_tree.nodes.get("Material_Opacity_Control").inputs[0]
    parts["opacity_socket"] = shell_opacity
    parts["kind"] = kind
    parts["scale"] = scale
    if kind == "panda":
        # Make the panda's eye ring black but the face remains a soft SSS surface.
        pass
    return parts


def create_floor(collection, material, z=0.0, size=200):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    obj = bpy.context.object
    obj.name = "Environment_Ground"
    obj.data.materials.append(material)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def make_environment(scene_id: str, collection):
    floor_mat = create_material("Environment_Ground_SSS", (.035, .030, .023, 1), roughness=.82, sss=.05)
    leaf_mat = create_material("Leaf_Subsurface_Green", (.08, .22, .06, 1), roughness=.37, sss=.48)
    bark_mat = create_material("Bark_Soft_Rough", (.11, .055, .028, 1), roughness=.78, sss=.10)
    warm_leaf = create_material("Bamboo_Leaf_Warm", (.17, .30, .07, 1), roughness=.50, sss=.40)
    red_mat = create_material("Emergency_Red_Accent", (.45, .018, .012, 1), roughness=.48, sss=.15, emission=(.22, .005, .002, 1), emission_strength=.18)
    create_floor(collection, floor_mat, z=0.0)
    env = {"objects": [], "leaf_material": leaf_mat, "red_material": red_mat}

    if scene_id in {"S0", "S5"}:
        # Dark charcoal stage and low wallow ripple curves.
        floor_mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (.012, .014, .018, 1)
        for i in range(3):
            ripple = make_curve(f"Wallow_Ripple_{i}", [(-3.0 + .4*i, .2, .04 + i*.006), (-1.5, -.05, .035 + i*.006), (0.5, .08, .035 + i*.006), (3, .2, .04 + i*.006)], bark_mat, .018 + .005*i, collection)
            env["objects"].append(ripple)
    elif scene_id == "S1":
        for i in range(5):
            x = -4.2 + i * 2.0
            branch = make_curve(f"Canopy_Branch_{i}", [(x-1.1, .35, 3.3+i*.10), (x-.2, .1, 3.6+i*.08), (x+1.2, .28, 3.45+i*.07)], bark_mat, .13, collection)
            env["objects"].append(branch)
            for j in range(3):
                leaf = make_leaf(f"Canopy_Leaf_{i}_{j}", (x-.65+j*.55, .28, 3.4+i*.08), .90, .44, leaf_mat, collection, .13)
                env["objects"].append(leaf)
    elif scene_id == "S2":
        for i in range(10):
            x = -5.5 + i * 1.25
            stalk = make_curve(f"Bamboo_Stalk_{i}", [(x, .55, .05), (x+.04*math.sin(i), .52, 1.7), (x-.08, .5, 3.6), (x+.08, .46, 5.2)], warm_leaf, .075, collection)
            env["objects"].append(stalk)
            for h in (1.1, 2.3, 3.6, 4.6):
                node = make_curve(f"Bamboo_Node_{i}_{h}", [(x-.13, .50, h), (x, .43, h+.025), (x+.13, .50, h)], warm_leaf, .018, collection)
                env["objects"].append(node)
            for j in range(2):
                leaf = make_leaf(f"Bamboo_Leaf_{i}_{j}", (x+.10, .36, 2.3+j*.60), 1.05, .34, leaf_mat, collection, .12)
                env["objects"].append(leaf)
    elif scene_id == "S3":
        trunk = make_curve("Eucalyptus_Branch", [(-4, .45, 2.9), (-1, .35, 3.1), (1.4, .4, 2.8), (4.5, .5, 3.3)], bark_mat, .16, collection)
        env["objects"].append(trunk)
        for i in range(12):
            x = -3.7 + (i % 6) * 1.25
            z = 2.55 + (i // 6) * .72
            leaf = make_leaf(f"Eucalyptus_Leaf_{i}", (x, .22, z), 1.2, .43, leaf_mat, collection, .18)
            env["objects"].append(leaf)
    elif scene_id == "S4":
        # A distant, low island ridge leaves the human-arrival silhouette readable on the horizon.
        island_mat = create_material("NZ_Island_Moss", (.18, .22, .12, 1), roughness=.86, sss=.12)
        hill = make_metaball("Island_Ridge", [(-4, 2.55, .25, (3.8, 1.25, .42)), (0, 2.55, .18, (3.8, 1.45, .36)), (4, 2.55, .25, (3.8, 1.25, .42))], island_mat, collection, .20)
        env["objects"].append(hill)
        for i in range(20):
            x = -5.0 + i*.52
            fern = make_curve(f"Island_Fern_{i}", [(x, .24, .12), (x+.12*math.sin(i), .22, .68), (x+.31, .18, .92)], leaf_mat, .027, collection)
            env["objects"].append(fern)
        ship_mat = create_material("Ship_Silhouette", (.42, .008, .012, 1), roughness=.72, sss=.015,
                                   emission=(.18, .002, .004, 1), emission_strength=.08)
        # A small, filled red-sail silhouette sits above the ridge: a clear human-arrival cue,
        # while preserving the scene's single red emergency accent. It gently yaws toward the camera.
        ship_root = make_empty("Arriving_Ship_Root", collection, location=(-2.8, 1.5, .2))
        ship_root.scale = (.55, .55, .55)
        ship = make_curve("Arriving_Ship_Hull", [(-1.65, 0, 1.52), (-1.10, 0, 1.38),
                                                  (1.10, 0, 1.38), (1.55, 0, 1.52)],
                          ship_mat, .045, collection, [.55, 1.0, 1.0, .45])
        mast = make_curve("Arriving_Ship_Mast", [(0, 0, 1.43), (0, 0, 2.55)], ship_mat, .026, collection)
        for obj in (ship, mast):
            obj.parent = ship_root
            obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        sail_mesh = bpy.data.meshes.new("Arriving_Ship_Sail_Mesh")
        sail_mesh.from_pydata([(0, 0, 2.49), (0, 0, 1.50), (.98, 0, 1.50)], [], [(0, 1, 2)])
        sail_mesh.materials.append(ship_mat)
        sail_obj = bpy.data.objects.new("Arriving_Ship_Sail", sail_mesh)
        link_obj(sail_obj, collection)
        sail_obj.parent = ship_root
        sail_obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        env["objects"].extend([ship, mast, sail_obj])
        env["ship_root"] = ship_root
    elif scene_id == "S6":
        # Sunrise arch and two discreet 3D end-card anchors; editorial typography is composited later.
        sunrise_mat = create_material("Sunrise_Gold", (.55, .24, .05, 1), roughness=.75, sss=.24, emission=(.20, .055, .008, 1), emission_strength=.15)
        arch = make_curve("Sunrise_Horizon_Arc", [(-12, 2.3, .4), (-6, 2.6, 1.4), (0, 2.8, 1.75), (6, 2.6, 1.4), (12, 2.3, .4)], sunrise_mat, .035, collection)
        env["objects"].append(arch)
        beetle_mat = create_material("Bombardier_Beetle_Cuticle", (.075, .061, .026, 1), roughness=.34, sss=.08, metallic=.06)
        beetle = make_metaball("Beetle_Teaser_Sculpt", [(-.5, 0, .3, (.48, .3, .25)), (0, 0, .32, (.35, .26, .25)), (.43, 0, .31, (.34, .25, .23))], beetle_mat, collection, .12)
        beetle.location = (0, 2.0, .08)
        beetle.scale = (1.4, 1.4, 1.4)
        env["beetle"] = beetle
        leg_mat = create_material("Beetle_Appendage_Cuticle", (.045, .034, .012, 1), roughness=.36, sss=.04)
        shell_mat = create_material("Bombardier_Beetle_Elytra", (.035, .052, .022, 1), roughness=.25, sss=.035, metallic=.12)
        shell = make_ellipsoid("Beetle_Elytra", (-.13, 0, .49), (.46, .29, .12), shell_mat, collection)
        shell.parent = beetle
        shell.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        eye_mat = create_material("Beetle_Compound_Eye", (.008, .014, .012, 1), roughness=.16, sss=0, metallic=.08)
        insect_eye = make_ellipsoid("Beetle_Compound_Eye_L", (.60, -.21, .42), (.075, .048, .070), eye_mat, collection)
        insect_eye.parent = beetle
        insect_eye.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        seam = make_curve("Beetle_Elytra_Seam", [(-.54, 0, .52), (-.39, 0, .59), (-.13, 0, .61), (.12, 0, .58), (.28, 0, .52)],
                          leg_mat, .010, collection, [.55, .85, .95, .80, .45])
        seam.parent = beetle
        seam.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        env["objects"].extend([shell, insect_eye, seam])
        for side in (-1, 1):
            for idx, x in enumerate((-.28, .02, .30)):
                leg = make_curve(f"Beetle_Teaser_Leg_{side}_{idx}",
                                 [(x, side*.10, .24), (x+side*.09, side*.30, .15),
                                  (x+side*.20, side*.44, .05)], leg_mat, .026, collection, [.9, .65, .08])
                leg.parent = beetle
                leg.matrix_parent_inverse = mathutils.Matrix.Identity(4)
                env["objects"].append(leg)
        for side in (-1, 1):
            antenna = make_curve(f"Beetle_Teaser_Antenna_{side}",
                                 [(.60, side*.04, .40), (.78, side*.10, .55), (.96, side*.16, .53)],
                                 beetle_mat, .024, collection, [1.0, .55, .08])
            antenna.parent = beetle
            antenna.matrix_parent_inverse = mathutils.Matrix.Identity(4)
            env["objects"].append(antenna)
        pop = make_curve("Muffled_Spray_Pop", [(0, 1.7, .4), (.17, 1.7, .48), (.34, 1.7, .35)], red_mat, .03, collection)
        env["objects"].append(pop)
    return env


def build_motes(collection, material, count=18, seed=77):
    rng = random.Random(seed)
    motes = []
    for i in range(count):
        x = rng.uniform(-5.5, 5.5)
        y = rng.uniform(-2.8, 2.4)
        z = rng.uniform(.4, 4.5)
        radius = rng.uniform(.018, .065)
        obj = make_ellipsoid(f"Dust_Mote_{i:02d}", (x, y, z), (radius, radius, radius), material, collection, None, 12, 8)
        motes.append({"object": obj, "base": (x, y, z), "radius": radius,
                      "phase": rng.random()*math.tau, "speed": rng.uniform(.35, 1.1)})
    return motes


def create_scene(scene_spec: dict, quality: str, resolution=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.use_persistent_data = True
    scene.render.resolution_x = resolution[0] if resolution else 960
    scene.render.resolution_y = resolution[1] if resolution else 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 10
    scene.render.film_transparent = False
    scene.render.fps = FPS
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO"
    scene.cycles.denoising_prefilter = "FAST"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .035 if quality == "lookdev" else .06
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 3.0
    scene.cycles.samples = 24 if quality == "lookdev" else (2 if quality == "preview" else 4)
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = .5  # 180-degree shutter = half a 24 fps frame.
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = .20
    scene.view_settings.gamma = 1.0
    try:
        setup_blender45_optical_compositor(scene, glare_threshold=1.15, glare_strength=.24, glare_size=.48,
                                           lens_distortion=-.003, chromatic_dispersion=.004)
    except Exception as exc:
        print(f"[WARN] optical compositor disabled after setup error: {exc}", flush=True)

    collection = bpy.data.collections.new(f"{scene_spec['id']}_Stage")
    scene.collection.children.link(collection)
    hdri = "hdr/spruit_sunrise_1k.hdr" if scene_spec["id"] == "S6" else "hdr/quarry_01_1k.hdr"
    bg = (.005, .007, .010, 1) if scene_spec["id"] in {"S0", "S5"} else (.012, .018, .024, 1)
    setup_world(scene, hdri, bg, strength=.45, rot_z=.45 if scene_spec["id"] in {"S1", "S2", "S3"} else 1.1)
    if scene_spec["id"] == "S4" and scene.node_tree:
        # Emergency passage desaturates the island while leaving the red accent legible.
        lens_node = next((n for n in scene.node_tree.nodes if n.bl_idname == "CompositorNodeLensdist"), None)
        if lens_node:
            sat = scene.node_tree.nodes.new("CompositorNodeHueSat")
            sat.inputs["Saturation"].default_value = .48
            source_link = next((link for link in list(scene.node_tree.links) if link.to_node == lens_node and link.to_socket == lens_node.inputs["Image"]), None)
            if source_link:
                source_socket = source_link.from_socket
                scene.node_tree.links.remove(source_link)
                scene.node_tree.links.new(source_socket, sat.inputs["Image"])
                scene.node_tree.links.new(sat.outputs["Image"], lens_node.inputs["Image"])

    env = make_environment(scene_spec["id"], collection)
    env["bases"] = {obj.name: (tuple(obj.location), tuple(obj.rotation_euler)) for obj in env.get("objects", [])}
    ivory = create_material("Dust_Luminous_Ivory", (.38, .30, .18, 1), roughness=.7, sss=.20,
                            emission=(.12, .065, .018, 1), emission_strength=.16)
    motes = build_motes(collection, ivory, 24 if scene_spec["id"] in {"S0", "S4"} else 16, seed=120 + int(scene_spec["id"][1]))

    species = {"S0": ["babirusa", "sloth", "panda", "koala", "kakapo"],
               "S1": ["sloth"], "S2": ["panda"], "S3": ["koala"], "S4": ["kakapo"],
               "S5": ["babirusa"], "S6": ["babirusa", "sloth", "panda", "koala", "kakapo"]}[scene_spec["id"]]
    creatures = {}
    if scene_spec["id"] == "S6":
        x_positions = [-5.1, -2.55, 0.0, 2.55, 5.1]
        for kind, x in zip(species, x_positions):
            parts = build_creature(kind, collection, root_location=(x, 0, .0), scale=.64, xray=True)
            # Child curves/spheres were authored in each creature's local coordinates. Canceling
            # the root inverse here lets the lineup translation and scale apply to appendages too.
            for obj in collection.objects:
                if obj.parent == parts["root"]:
                    obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)
            creatures[kind] = parts
            parts["root"].name += "_Lineup"
    else:
        for kind in species:
            creatures[kind] = build_creature(kind, collection, root_location=(0, 0, .0), scale=1.0, xray=True)

    # Camera/lights are motivated by the scene's specified color mode.
    camera_data = bpy.data.cameras.new("Evolution_Cinema_Camera")
    camera = bpy.data.objects.new("Evolution_Cinema_Camera", camera_data)
    link_obj(camera, collection)
    scene.camera = camera
    camera_data.lens = 50
    camera_data.sensor_width = 36
    camera_data.dof.use_dof = True
    camera_data.dof.aperture_fstop = 4.0
    camera_data.dof.focus_distance = 8.0
    camera_data.lens = 50
    add_area_light("Warm_Key", (-3.5, -4.5, 6.0), (0, 0, 1.4), (1.0, .68, .38), 720, 4.0, collection)
    add_area_light("Amber_Rim", (3.2, 2.0, 4.3), (0, 0, 1.5), (1.0, .34, .09), 1050, 2.6, collection)
    add_area_light("Cyan_Xray_Fill", (-4.0, -1.2, 2.7), (0, 0, 1.6), (.20, .72, 1.0), 230, 3.2, collection)
    add_area_light("Soft_Top", (0.0, -.4, 7.0), (0, 0, 1.2), (1.0, .83, .62), 360, 5.0, collection)
    if scene_spec["id"] == "S4":
        add_area_light("Emergency_Red_Rim", (4.2, .1, 3.2), (0, 0, 1.0), (1.0, .015, .008), 480, 2.0, collection)
    if scene_spec["id"] == "S6":
        add_area_light("Sunrise_Gold_Key", (-4, 3.5, 4.5), (0, 0, 1.1), (1.0, .52, .18), 960, 5.0, collection)

    # Build a scene-level lookdev control for X-ray skin opacity.
    scene.frame_start = int(scene_spec["start_frame"])
    scene.frame_end = int(scene_spec["end_frame"])
    scene.render.filepath = "//evolution_frame_"
    scene["production_scene_id"] = scene_spec["id"]
    scene["production_source"] = REGISTRY["source"]
    scene["motion_blur_shutter_degrees"] = 180
    return {"scene": scene, "camera": camera, "camera_data": camera_data, "collection": collection,
            "creatures": creatures, "motes": motes, "environment": env,
            "scene_spec": scene_spec, "quality": quality, "last_euler": None}


def _camera_path(ctx, shot, global_frame, global_sec, u):
    cam = ctx["camera"]
    cam_data = ctx["camera_data"]
    sid = ctx["scene_spec"]["id"]
    mode_text = shot["camera"].lower()
    focus = Vector((0.0, 0.0, 1.38))
    if sid == "S1": focus.z = 1.65
    if sid == "S2": focus.z = 1.50
    if sid == "S3": focus.z = 1.75
    if sid == "S4": focus.z = 1.15
    if sid == "S6": focus.z = 1.35

    phase = ease5(u)
    # Every camera path is curved; no linear camera interpolation is used.
    radius = 10.8
    angle = .03 * math.sin(global_sec * .31)
    height = 4.1
    lens = 54.0
    if "snap zoom" in mode_text:
        punch = ease_out(clamp01(u * 5.0))
        lens = 48.0 + 42.0 * punch
        radius = 10.0 - 1.2 * punch
        focus = Vector((1.30, 0.0, 1.98))
    elif "slow push-in" in mode_text or "push ->" in mode_text or "push-in" in mode_text:
        radius = curved_mix(11.4, 7.3, phase, "out")
        lens = curved_mix(48.0, 62.0, phase)
        focus.x = .78 + .28 * phase
        focus.z = 1.84
    elif "montage" in mode_text:
        angle = curved_mix(-.30, .34, phase)
        radius = curved_mix(11.0, 7.4, phase)
        lens = curved_mix(44.0, 70.0, phase)
        focus.x = .16 * math.sin(math.tau * phase)
    elif "island wide" in mode_text or "waddle" in mode_text:
        angle = .12 * math.sin(math.tau * phase)
        radius = curved_mix(12.8, 7.6, phase)
        lens = curved_mix(44.0, 66.0, phase)
        focus.x = .45 * math.sin(math.pi * phase)
    elif "orbit 60" in mode_text or "turntable" in mode_text or "orbit" in mode_text:
        angle = math.radians(60.0 if "60" in mode_text else 92.0) * phase
        # Hold a generous section frame: the former 84 mm / 7.2 m end-push clipped the tusks
        # and made the X-ray read as disconnected fragments instead of a clear skull relation.
        radius = curved_mix(10.8, 9.8, phase)
        height = curved_mix(3.55, 3.10, phase)
        lens = curved_mix(63.0, 68.0, phase)
        focus = Vector((.28 + .32 * phase, 0.0, 1.50 + .08 * phase))
    elif "match-zoom" in mode_text or "match zoom" in mode_text:
        radius = curved_mix(10.2, 3.1, phase, "in")
        lens = curved_mix(46.0, 88.0, phase)
        focus = Vector((1.52 * phase, 0.0, 1.85 + .4 * phase))
    elif "infinite-zoom" in mode_text or "infinite zoom" in mode_text:
        radius = 10.0 * (1.0 - .92 * ease_in(u)) + .52
        lens = curved_mix(42.0, 96.0, phase)
        focus = Vector((.30 + .60*phase, -.05, 1.70 + .24*phase))
    elif "crane-down" in mode_text:
        height = curved_mix(8.3, 3.6, phase, "in")
        radius = curved_mix(11.0, 8.5, phase)
        angle = -.18 + .11 * phase
        lens = 48.0
    elif "side x-ray" in mode_text or "side xray" in mode_text:
        angle = curved_mix(-.38, .42, phase)
        radius = curved_mix(8.0, 6.2, phase)
        lens = 68.0
    elif "dolly-zoom" in mode_text or "dolly zoom" in mode_text:
        pulse = math.sin(math.pi * u) ** 2
        radius = 10.0 + 2.8 * pulse
        lens = 52.0 + 34.0 * pulse
        focus.x = .20 * phase
    elif "scale-shrink" in mode_text or "scale shrink" in mode_text:
        radius = curved_mix(4.8, 13.0, phase, "out")
        lens = curved_mix(85.0, 56.0, phase)
        focus.z = 1.35
    elif "macro orbit" in mode_text:
        angle = math.radians(115.0) * phase
        radius = curved_mix(4.2, 3.2, phase)
        lens = 82.0
    elif "brain morph" in mode_text:
        radius = curved_mix(7.8, 4.3, phase)
        lens = curved_mix(58.0, 105.0, phase)
        focus = Vector((1.06, 0.0, 2.03))
    elif "clock" in mode_text:
        angle = .72 * math.sin(math.pi * phase)
        height = 3.2 + .85 * math.sin(math.tau * phase)
        radius = 7.6
        lens = 70.0
    elif "door-lock" in mode_text or "door lock" in mode_text:
        radius = curved_mix(7.2, 9.2, phase)
        focus = Vector((0.0, .1, 1.45 + .12*math.sin(math.pi*phase)))
        lens = 56.0
    elif "freeze-fall" in mode_text or "freeze-fall" in mode_text:
        radius = 8.6
        height = 4.0 - .45 * phase
        focus.z = 1.0 - .42 * ease5(u)
        lens = 58.0
    elif "map timeline" in mode_text:
        angle = math.radians(160.0) * phase
        radius = curved_mix(9.2, 6.8, phase)
        height = 4.0 + .9 * math.sin(math.pi*phase)
        lens = 52.0
    elif "counter slam" in mode_text or "portrait" in mode_text:
        radius = curved_mix(10.5, 6.0, phase)
        lens = curved_mix(50.0, 74.0, phase)
    elif "wallow hero" in mode_text or "full tusk" in mode_text or "tusk" in mode_text:
        angle = math.radians(34.0) * phase
        radius = curved_mix(9.8, 5.6, phase)
        lens = curved_mix(50.0, 82.0, phase)
        focus = Vector((.62 + .30*phase, 0.0, 1.60 + .24*phase))
    elif "lineup" in mode_text or "pull-back" in mode_text or "pullback" in mode_text:
        # Begin on the returning babirusa, then track across to the centered five-creature spread.
        radius = curved_mix(9.0, 20.0, phase, "out")
        lens = curved_mix(84.0, 45.0, phase, "out")
        focus.x = curved_mix(-5.1, 0.0, phase, "out")
        focus.z = 1.30
    elif "dark chamber" in mode_text:
        radius = curved_mix(9.2, 5.8, phase)
        lens = curved_mix(64.0, 78.0, phase)
        focus = Vector((0.0, 1.9, .52))
    elif "end-card" in mode_text:
        radius = 7.5
        lens = 64.0
        focus = Vector((0.0, 2.0, .70))
    elif "wide bamboo" in mode_text:
        radius = curved_mix(13.2, 7.0, phase)
        lens = curved_mix(44.0, 76.0, phase)
    elif "split x-ray" in mode_text:
        radius = curved_mix(8.2, 6.4, phase)
        lens = 62.0
        focus.z = 1.70
    elif "look-to-camera" in mode_text:
        radius = curved_mix(7.5, 6.5, phase)
        lens = 58.0
    elif "slow drift" in mode_text:
        angle = .16 * math.sin(math.tau * phase)
        radius = 10.8 - .4*phase
        lens = 54.0
    elif "crunch" in mode_text:
        radius = curved_mix(9.6, 5.4, phase)
        lens = curved_mix(48.0, 78.0, phase)

    # Marked realizations all receive a pronounced but eased dolly-zoom pulse at their exact frame.
    pulse = 0.0
    for marker in shot.get("dolly_markers", []):
        marker_frame = int(marker)
        pulse = max(pulse, soft_pulse(float(global_frame), marker_frame, 6.0))
    # Also inherit explicit ⚡ markers from the registry's story/beat annotations.
    marker_sets = {
        "S0": [168], "S1": [2016, 3720], "S2": [4608, 5280], "S3": [6720, 7320],
        "S4": [9240, 10440], "S5": [13440, 13824], "S6": [14880]
    }
    if global_frame in range(int(ctx["scene_spec"]["start_frame"]), int(ctx["scene_spec"]["end_frame"])+1):
        for marker in marker_sets.get(sid, []):
            pulse = max(pulse, soft_pulse(float(global_frame), marker, 6.0))
    radius *= 1.0 + .31 * pulse
    lens *= 1.0 + .31 * pulse

    lineup_track_x = focus.x if sid == "S6" and ("lineup" in mode_text or "pull-back" in mode_text or "pullback" in mode_text) else 0.0
    cam.location = Vector((lineup_track_x + math.sin(angle) * radius, -math.cos(angle) * radius, height))
    # Curved, continuous target drift prevents robotic locked holds.
    focus += Vector((.16 * math.sin(global_sec*.23), 0.0, .035 * math.sin(global_sec*.61)))
    direction = focus - cam.location
    quat = direction.to_track_quat("-Z", "Y")
    rot = quat.to_euler("XYZ")
    if ctx["last_euler"] is not None:
        rot.make_compatible(ctx["last_euler"])
    # Post-aim organic shake; no Track-To constraint can overwrite this.
    eul, focus_dist = aim_camera_with_shake(cam, cam.location, focus, t=global_sec,
                                             handheld_amp=.0018, trauma=.10 * pulse,
                                             prev_euler=ctx["last_euler"], seed=17.0)
    ctx["last_euler"] = eul.copy()
    cam_data.lens = max(20.0, min(135.0, lens))
    cam_data.dof.focus_distance = max(.25, focus_dist)
    cam_data.dof.aperture_fstop = 3.2 if focus_dist > 1.0 else 5.6


def update_creatures(ctx, shot, global_frame, global_sec, u, animation_sec=None):
    sid = ctx["scene_spec"]["id"]
    anim_sec = global_sec if animation_sec is None else animation_sec
    active_kind = None
    if sid == "S0" and 20 <= global_sec < 40:
        beat = min(4, int((global_sec - 20.0) / 4.0))
        active_kind = ["sloth", "panda", "koala", "kakapo", "babirusa"][beat]
    elif sid == "S0":
        active_kind = "babirusa"
    elif sid == "S6":
        active_kind = None
    else:
        active_kind = {"S1": "sloth", "S2": "panda", "S3": "koala", "S4": "kakapo", "S5": "babirusa"}.get(sid)

    if sid == "S6":
        shot_id = shot.get("id")
        beetle_visible = shot_id == "S6_03" or (shot_id == "S6_02" and u >= .08)
        beetle = ctx["environment"].get("beetle")
        if beetle:
            beetle.hide_render = not beetle_visible
            beetle_breath = 1.4 * (1.0 + .012 * math.sin(anim_sec * 2.1))
            beetle.scale = (beetle_breath,) * 3
        for obj in ctx["environment"].get("objects", []):
            if obj.name.startswith(("Beetle_Elytra", "Beetle_Compound_Eye", "Beetle_Teaser_Leg_", "Beetle_Teaser_Antenna_")):
                obj.hide_render = not beetle_visible
            elif obj.name.startswith("Muffled_Spray_Pop"):
                obj.hide_render = shot_id != "S6_02" or u < .82

    for kind, parts in ctx["creatures"].items():
        root = parts["root"]
        if sid == "S6":
            # The five-animal lineup belongs only to S6_01; the following shots are beetle end-card beats.
            branch = parts.get("branch")
            if branch:
                branch.hide_render = True  # a sloth perch is not part of the five-species lineup.
            if shot.get("id") != "S6_01":
                root.scale = (0.0001, 0.0001, 0.0001)
                continue
            phase = anim_sec * .48 + list(ctx["creatures"]).index(kind) * .67
            root.scale = (parts["scale"] * (1.0 + .012 * math.sin(phase)),) * 3
            root.rotation_euler = (0.0, .015 * math.sin(phase * .7), .018 * math.sin(phase))
            parts["opacity_socket"].default_value = .34
            continue
        if kind != active_kind:
            # Keep non-current montage creatures out of camera without deleting their scene data.
            root.scale = (0.0001, 0.0001, 0.0001)
            continue
        base = parts["scale"]
        breath = math.sin(anim_sec * (2.0 * math.pi * .34) + .37)
        pulse = math.sin(anim_sec * (2.0 * math.pi * .68) + .91)
        sx = base * (1.0 + .010 * breath)
        sy = base * (1.0 - .006 * breath)
        sz = base * (1.0 + .018 * breath + .006 * pulse)
        root.scale = (sx, sy, sz)
        root.location = (0.06 * math.sin(anim_sec * .24), 0.015 * math.sin(anim_sec * .48), 0)
        root.rotation_euler = (0.0, .012 * math.sin(anim_sec * .52), .014 * math.sin(anim_sec * .33))

        if kind == "sloth":
            if parts.get("branch"):
                parts["branch"].rotation_euler.z = .025 * math.sin(anim_sec * .55)
            for idx, obj in enumerate(parts["appendages"]):
                if "Claw" in obj.name or "Arm" in obj.name:
                    obj.rotation_euler.y = .028 * math.sin(anim_sec * .63 + idx)
        elif kind == "panda":
            # Belly and bamboo flex are small but continuous secondary motion.
            parts["body"].scale = (1.0 + .018 * breath, 1.0, 1.0 + .032 * breath)
            for obj in parts["appendages"]:
                if "Bamboo" in obj.name:
                    obj.rotation_euler.y = .06 * math.sin(anim_sec * 1.1)
        elif kind == "koala":
            for idx, ear in enumerate(parts.get("ears", [])):
                ear.rotation_euler.x = .08 * math.sin(anim_sec * .72 + idx * 2.2)
                ear.scale = (1.0, 1.0 + .03 * math.sin(anim_sec * .90 + idx), 1.0)
        elif kind == "kakapo":
            # Soft belly jiggle, wing lag and feather spring. Fall is a padded comedy beat.
            fall = 0.0
            if sid == "S4" and 410 <= global_sec < 435:
                fall_u = clamp01((global_sec - 410) / 25.0)
                fall = ease5(fall_u)
                root.location.z = -.20 * fall
                root.rotation_euler.y = .48 * fall
                root.rotation_euler.x = .045 * math.sin(anim_sec * 8.0) * fall
            for idx, obj in enumerate(parts.get("feathers", [])):
                obj.rotation_euler.y = .045 * math.sin(anim_sec * 4.5 + idx * .8) * (1.0 + fall)
            for idx, obj in enumerate(parts["appendages"]):
                if "Wing" in obj.name:
                    obj.rotation_euler.y = .05 * math.sin(anim_sec * 1.7 + idx)
        elif kind == "babirusa":
            # Snout breath and tusk spring-lag; jaw never depicts harm.
            for idx, obj in enumerate(parts["appendages"]):
                if "Tusk" in obj.name:
                    obj.rotation_euler.y = .010 * math.sin(anim_sec * .65 + idx * .45)
                if "Ear" in obj.name:
                    obj.rotation_euler.x = .05 * math.sin(anim_sec * .8 + idx)

        # X-ray opacity is a reveal of intact anatomy, never a wound.
        opacity = 1.0
        if sid == "S0" and 3.0 <= global_sec <= 14.0:
            opacity = 1.0 - .92 * ease5((global_sec - 3.0) / 1.8)
        elif sid == "S5" and 525.0 <= global_sec <= 560.0:
            opacity = 1.0 - .88 * ease5((global_sec - 525.0) / 2.0)
        elif sid == "S6" and 595.0 <= global_sec <= 620.0:
            opacity = .34
        parts["opacity_socket"].default_value = opacity


def update_motes(ctx, global_sec):
    for mote in ctx["motes"]:
        x, y, z = mote["base"]
        phase = mote["phase"]
        speed = mote["speed"]
        obj = mote["object"]
        obj.location = (x + .16 * math.sin(global_sec * speed + phase),
                        y + .08 * math.cos(global_sec * speed * .73 + phase),
                        z + .13 * math.sin(global_sec * speed * .41 + phase * 1.3))
        r = .8 + .16 * math.sin(global_sec * 1.9 + phase)
        radius = mote["radius"]
        obj.scale = (radius * r, radius * r, radius * r)


def update_environment(ctx, global_sec):
    # Wind response is layered onto each object's authored placement; it never recenters the set.
    env = ctx["environment"]
    bases = env.get("bases", {})
    for idx, obj in enumerate(env.get("objects", [])):
        base_loc, base_rot = bases.get(obj.name, ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
        phase = global_sec * (.48 + .025 * (idx % 7)) + idx * .73
        amp = .018 if ("Leaf" in obj.name or "Fern" in obj.name) else .009
        obj.location = (base_loc[0] + amp * math.sin(phase),
                        base_loc[1] + amp * .65 * math.cos(phase * .79), base_loc[2])
        obj.rotation_euler = base_rot
        if "Bamboo_Stalk" in obj.name or "Branch" in obj.name:
            obj.rotation_euler.y += .006 * math.sin(phase * .61)


def apply_frame(ctx, shot, global_frame: int, keyframe=False):
    scene = ctx["scene"]
    scene.frame_set(global_frame)
    sec = global_frame / FPS
    warped_sec = impact_warped_time(sec)
    span = max(1, int(shot["end_frame"]) - int(shot["start_frame"]))
    u = clamp01((global_frame - int(shot["start_frame"])) / span)
    warped_u = clamp01((warped_sec * FPS - int(shot["start_frame"])) / span)
    _camera_path(ctx, shot, global_frame, warped_sec, warped_u)
    update_creatures(ctx, shot, global_frame, sec, u, animation_sec=warped_sec)
    update_motes(ctx, warped_sec)
    update_environment(ctx, warped_sec)
    ship_root = ctx["environment"].get("ship_root")
    if ctx["scene_spec"]["id"] == "S4":
        ship_visible = shot.get("id") == "S4_03"
        if ship_root:
            ship_root.hide_render = not ship_visible
        for obj in ctx["environment"].get("objects", []):
            if obj.name.startswith("Arriving_Ship_"):
                obj.hide_render = not ship_visible
        if ship_root and ship_visible:
            to_camera = ctx["camera"].location - ship_root.location
            ship_root.rotation_euler.z = math.atan2(to_camera.x, -to_camera.y)
    # Keep the macro x-ray silhouette clean; floor ripples reappear on the other S0 shots.
    hide_wallow_ripples = ctx["scene_spec"]["id"] == "S0" and shot.get("id") == "S0_03"
    for obj in ctx["environment"].get("objects", []):
        if obj.name.startswith("Wallow_Ripple_"):
            obj.hide_render = hide_wallow_ripples
    scene.render.motion_blur_shutter = .5  # exact 180-degree shutter at 24 fps.
    bpy.context.view_layer.update()  # flush direct transform/material edits before rendering or keying.
    if keyframe:
        animated = [ctx["camera"]]
        for parts in ctx["creatures"].values():
            animated.append(parts["root"])
            animated.extend(parts.get("appendages", []))
        animated.extend([m["object"] for m in ctx["motes"]])
        animated.extend(ctx["environment"].get("objects", []))
        if ctx["environment"].get("ship_root"):
            animated.append(ctx["environment"]["ship_root"])
        seen = set()
        for obj in animated:
            if obj is None or obj.name in seen:
                continue
            seen.add(obj.name)
            obj.keyframe_insert(data_path="location", frame=global_frame, group="Motion")
            obj.keyframe_insert(data_path="rotation_euler", frame=global_frame, group="Motion")
            obj.keyframe_insert(data_path="scale", frame=global_frame, group="Motion")
        ctx["camera_data"].keyframe_insert(data_path="lens", frame=global_frame, group="Optics")
        ctx["camera_data"].dof.keyframe_insert(data_path="focus_distance", frame=global_frame, group="Optics")
        # X-ray opacity is updated directly at each integer render frame; animation is a clinical visualization, not anatomy motion.


def smooth_all_fcurves(scene):
    anim = scene.animation_data
    if not anim or not anim.action:
        return
    action = anim.action
    # Blender 4.5 actions may be layered; iterate all fcurves available via legacy action API.
    try:
        curves = action.fcurves
    except Exception:
        curves = []
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def get_scene_spec(scene_id: str):
    for spec in REGISTRY["scenes"]:
        if spec["id"] == scene_id:
            return spec
    raise ValueError(f"Unknown scene ID {scene_id}")


def render_lookdev(scene_id: str, shot_id: str | None, out_root: Path, resolution):
    spec = get_scene_spec(scene_id)
    ctx = create_scene(spec, "lookdev", resolution)
    look_dir = out_root / "lookdev" / scene_id
    look_dir.mkdir(parents=True, exist_ok=True)
    selected = [s for s in spec["shots"] if not shot_id or s["id"] == shot_id]
    if not selected:
        raise ValueError(f"No shot {shot_id} in {scene_id}")
    for idx, shot in enumerate(selected, 1):
        hero_frame = (int(shot["start_frame"]) + int(shot["end_frame"])) // 2
        apply_frame(ctx, shot, hero_frame, keyframe=False)
        safe_name = shot["camera"].lower().replace(" ", "_").replace("/", "_").replace("->", "to")[:38]
        path = look_dir / f"{idx:02d}_{shot['id']}_{safe_name}_f{hero_frame:05d}.png"
        ctx["scene"].render.filepath = str(path)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        composite_screen_overlays_png(path, hero_frame, scene_id)
        print(f"[LOOKDEV] {shot['id']} frame {hero_frame} -> {path} ({time.time()-t0:.2f}s)", flush=True)


def render_range(scene_id: str, start: int | None, end: int | None, out_root: Path, quality: str, resolution):
    spec = get_scene_spec(scene_id)
    ctx = create_scene(spec, quality, resolution)
    scene_start = int(spec["start_frame"])
    scene_end = int(spec["end_frame"])
    scene_length = scene_end - scene_start + 1
    start = 0 if start is None else int(start)
    end = scene_length - 1 if end is None else int(end)
    if start < 0 or end < start or end >= (scene_end - scene_start + 1):
        raise ValueError(f"Scene-local frame range must be within 0..{scene_end-scene_start}; got {start}..{end}")
    global_start, global_end = scene_start + start, scene_start + end
    frame_dir = out_root / "frames" / scene_id
    frame_dir.mkdir(parents=True, exist_ok=True)
    print(f"[RENDER] {scene_id} scene-local {start}..{end} | global {global_start}..{global_end} | {quality} | {resolution}", flush=True)

    # Curved transform curves are baked at every 24 fps frame, including one shutter guard frame on each side.
    # Only the selected contiguous frame range is rendered; existing completed files are idempotently skipped.
    bake_start = max(scene_start, global_start - 1)
    bake_end = min(scene_end, global_end + 1)
    for gf in range(bake_start, bake_end + 1):
        shot = shot_for_frame(spec, gf)
        apply_frame(ctx, shot, gf, keyframe=True)
    smooth_all_fcurves(ctx["scene"])

    done = 0
    t0 = time.time()
    for gf in range(global_start, global_end + 1):
        local = gf - scene_start
        output = frame_dir / f"frame_{local:05d}.png"
        if output.exists() and output.stat().st_size > 4096:
            continue
        shot = shot_for_frame(spec, gf)
        # Reset the evaluator to exact baked frame values; preserve continuous animation for 180-degree shutter.
        ctx["scene"].frame_set(gf)
        apply_frame(ctx, shot, gf, keyframe=False)
        ctx["scene"].render.filepath = str(output)
        bpy.ops.render.render(write_still=True)
        composite_screen_overlays_png(output, gf, scene_id)
        done += 1
        if done % 12 == 0 or gf == global_end:
            elapsed = time.time() - t0
            print(f"  [{scene_id}] local {local:05d}/{end:05d} | rendered {done} | {elapsed:.1f}s", flush=True)
    print(f"[DONE] {scene_id} frames {start}..{end} in {time.time()-t0:.1f}s", flush=True)


def parse_resolution(raw: str):
    try:
        x, y = raw.lower().split("x", 1)
        return int(x), int(y)
    except Exception as exc:
        raise argparse.ArgumentTypeError("resolution must be WIDTHxHEIGHT, e.g. 960x540") from exc


def main():
    parser = argparse.ArgumentParser(description="Render one scene from the locked Monarch Cam production bible")
    parser.add_argument("--mode", choices=["lookdev", "render"], required=True)
    parser.add_argument("--scene", choices=[s["id"] for s in REGISTRY["scenes"]], required=True)
    parser.add_argument("--shot", default=None, help="optional shot ID for one look-dev still")
    parser.add_argument("--start", type=int, default=None, help="scene-local first frame, inclusive")
    parser.add_argument("--end", type=int, default=None, help="scene-local last frame, inclusive")
    parser.add_argument("--quality", choices=["preview", "production"], default="production")
    parser.add_argument("--resolution", type=parse_resolution, default=(960, 540))
    parser.add_argument("--out", type=Path, default=DEFAULT_BUILD)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.mode == "lookdev":
        render_lookdev(args.scene, args.shot, args.out, args.resolution)
    else:
        render_range(args.scene, args.start, args.end, args.out, args.quality, args.resolution)

if __name__ == "__main__":
    main()
