"""INJECTOR — a 20 second macro film. Seven shots, one event each, one set each.

v2. v1 rendered objects floating in a void: no deck, no backdrop, no contact shadow,
subject at ~15% of frame. That is the "dark but empty" failure. v2 rules:

  * every shot stands on the same deck (real floor -> real contact shadow -> real space)
  * a backdrop 8 units behind gives depth separation and a lighting gradient
  * low haze so light is visible in air, not just on surfaces
  * the subject fills 55-75% of the frame; camera 5-8 units out, 60-100mm, f/4-5.6
  * procedural materials (noise -> colour + roughness + bump): chitin, brass, steel,
    stone, water, glass. No flat plastic.
  * one physical event per shot, its length set by the event, not by a slot
  * the cut at each boundary has a different set, lens, key direction and palette

Run:
    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 projects/injector-20s/engine.py --stills
    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 projects/injector-20s/engine.py --render
"""
from __future__ import annotations

import argparse
import math
import sys
import os
import time
from pathlib import Path

import bpy
from mathutils import Vector

FPS = 24
# rendered low, finished to 1920x1080
SAMPLES = int(os.environ.get("INJ_SAMPLES", "20"))
RES = {"x": int(os.environ.get("INJ_W", "640")), "y": int(os.environ.get("INJ_H", "360"))}
ROOT = Path(__file__).resolve().parent
FRAMES = ROOT / "frames"

# end = last frame of the shot. 480 frames @ 24 = 20.0 s
SHOTS = [
    # lengths are the event's own duration, not a slot. 480 frames total = 20.0 s.
    # height = r*36/lens*(9/16); width = r*36/lens. Subject at 55-75% of frame.
    dict(id="S01", start=0,   end=49,  set="seam",    lens=85, fstop=5.6,
         az=(22, 36),   el=(8, 15),  r=(7.2, 6.6),  target=(0, 0.30, 0.62), at=40),
    dict(id="S02", start=50,  end=112, set="valve",   lens=85, fstop=5.6,
         az=(34, 22),   el=(30, 22), r=(9.0, 8.2),  target=(0, 0, 1.05), at=104),
    dict(id="S03", start=113, end=182, set="fluid",   lens=60, fstop=4.5,
         az=(94, 82),   el=(6, 12),  r=(9.6, 8.8),  target=(0, 0, 1.20), at=175),
    dict(id="S04", start=183, end=222, set="chamber", lens=75, fstop=4.5,
         az=(140, 116), el=(8, 18),  r=(9.2, 8.2),  target=(0, 0, 0.85), at=218),
    dict(id="S05", start=223, end=301, set="jet",     lens=70, fstop=5.6, shutter=0.12,
         az=(44, 62),   el=(9, 15),  r=(7.6, 6.9),  target=(0, -0.55, 0.60), at=290),
    dict(id="S06", start=302, end=359, set="splash",  lens=50, fstop=6.3,
         az=(118, 98),  el=(26, 20), r=(3.0, 2.7),  target=(0, 0, 0.03), at=350),
    dict(id="S07", start=360, end=419, set="plate",   lens=55, fstop=6.3,
         az=(9, 2),     el=(3, 1),   r=(5.2, 4.6),  target=(0, 0, 0.74), at=400),
    dict(id="S08", start=420, end=479, set="wide",    lens=45, fstop=8.0,
         az=(28, 12),   el=(9, 5),   r=(9.8, 13.0), target=(0, 0.9, 0.55), at=470),
]


# ------------------------------------------------------------------ materials


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def proc_mat(name, c1, c2, metallic=0.0, rough=0.4, nscale=14.0, detail=6.0,
             bump=0.15, bump_dist=0.0015, rough_spread=0.12, transmission=0.0, ior=1.45,
             emission=None, emission_strength=0.0, aniso=0.0, emission_rough=1.0):
    """Procedural surface: noise drives colour, roughness and micro-bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)

    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = nscale
    tex.inputs["Detail"].default_value = detail
    tex.inputs["Roughness"].default_value = 0.55

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (*c1, 1.0)
    ramp.color_ramp.elements[1].position = 0.66
    ramp.color_ramp.elements[1].color = (*c2, 1.0)
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])

    rng = nt.nodes.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = 0.25
    rng.inputs["From Max"].default_value = 0.75
    rng.inputs["To Min"].default_value = max(0.0, rough - rough_spread)
    rng.inputs["To Max"].default_value = min(1.0, rough + rough_spread)
    nt.links.new(tex.outputs["Fac"], rng.inputs["Value"])
    nt.links.new(rng.outputs["Result"], b.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    bmp.inputs["Distance"].default_value = bump_dist
    nt.links.new(tex.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    b.inputs["Metallic"].default_value = metallic
    b.inputs["IOR"].default_value = ior
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if aniso:
        b.inputs["Anisotropic"].default_value = aniso
    if emission:
        b.inputs["Emission Color"].default_value = (*emission, 1.0)
        b.inputs["Emission Strength"].default_value = emission_strength
    return m


def palette():
    P = proc_mat
    return {
        # beetle chitin: near-black green-brown, hard specular, micro grain only
        "chitin": P("Chitin", (0.016, 0.021, 0.015), (0.040, 0.036, 0.017),
                    metallic=0.25, rough=0.24, nscale=260, bump=0.20, bump_dist=0.0008,
                    rough_spread=0.09),
        "brass": P("Brass", (0.60, 0.38, 0.12), (0.78, 0.53, 0.20),
                   metallic=1.0, rough=0.20, nscale=180, bump=0.12, bump_dist=0.0008,
                   rough_spread=0.09),
        "steel": P("Steel", (0.32, 0.34, 0.37), (0.50, 0.52, 0.56),
                   metallic=1.0, rough=0.26, nscale=150, bump=0.14, bump_dist=0.0009,
                   rough_spread=0.10),
        "oxide": P("BlackOxide", (0.010, 0.011, 0.013), (0.030, 0.031, 0.036),
                   metallic=0.9, rough=0.38, nscale=210, bump=0.18, bump_dist=0.0010,
                   rough_spread=0.12),
        "stone": P("Deck", (0.030, 0.031, 0.034), (0.070, 0.068, 0.062),
                   metallic=0.0, rough=0.55, nscale=300, bump=0.25, bump_dist=0.0015,
                   rough_spread=0.18),
        "glass": P("Glass", (0.88, 0.94, 0.95), (0.80, 0.90, 0.91),
                   metallic=0.0, rough=0.030, nscale=60, bump=0.02, bump_dist=0.0004,
                   rough_spread=0.015, transmission=1.0, ior=1.46),
        "amber": P("Amber", (0.62, 0.20, 0.02), (0.90, 0.42, 0.05),
                   metallic=0.0, rough=0.08, nscale=90, bump=0.04, bump_dist=0.0006,
                   rough_spread=0.03, transmission=0.80, ior=1.38,
                   emission=(1.0, 0.42, 0.06), emission_strength=0.22),
        # water reads as liquid, not as black glass: partial transmission + a lit body
        "water": P("Water", (0.018, 0.065, 0.072), (0.045, 0.155, 0.165),
                   metallic=0.0, rough=0.055, nscale=120, bump=0.04, bump_dist=0.0004,
                   rough_spread=0.03, transmission=0.72, ior=1.333),
        "ember": P("Ember", (0.55, 0.16, 0.02), (0.95, 0.48, 0.10),
                   metallic=0.0, rough=0.32, nscale=220, bump=0.15, bump_dist=0.0008,
                   emission=(1.0, 0.44, 0.09), emission_strength=0.35),
        # the pool: nearly opaque, so it can carry a specular sheen instead of going black
        "pool": P("Pool", (0.012, 0.045, 0.050), (0.030, 0.095, 0.105),
                  metallic=0.0, rough=0.13, nscale=200, bump=0.05, bump_dist=0.0004,
                  rough_spread=0.06, transmission=0.12, ior=1.333),
        "membrane": P("Membrane", (0.30, 0.03, 0.015), (0.85, 0.16, 0.03),
                      metallic=0.0, rough=0.28, nscale=200, bump=0.12, bump_dist=0.0006,
                      emission=(1.0, 0.24, 0.04), emission_strength=1.0),
        "slate": P("Slate", (0.020, 0.022, 0.024), (0.050, 0.049, 0.048),
                   metallic=0.0, rough=0.50, nscale=140, bump=0.22, bump_dist=0.0018,
                   rough_spread=0.16),
    }


# ---------------------------------------------------------------- stage pieces


def cyl(name, r, depth, loc, rot=(0, 0, 0), mat_=None, verts=64, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth,
                                        location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    if mat_:
        ob.data.materials.append(mat_)
    if smooth:
        bpy.ops.object.shade_smooth()
    return ob


def box(name, size, loc, rot=(0, 0, 0), mat_=None, bevel=0.006):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if mat_:
        ob.data.materials.append(mat_)
    if bevel:
        b = ob.modifiers.new("bev", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.harden_normals = True
    return ob


def sphere(name, r, loc, mat_=None, segs=32, rings=16, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=segs,
                                         ring_count=rings)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    if mat_:
        ob.data.materials.append(mat_)
    bpy.ops.object.shade_smooth()
    return ob


def torus(name, R, r, loc, rot=(0, 0, 0), mat_=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc,
                                     rotation=rot, major_segments=64, minor_segments=14)
    ob = bpy.context.object
    ob.name = name
    if mat_:
        ob.data.materials.append(mat_)
    bpy.ops.object.shade_smooth()
    return ob


def deck(m, size=40.0):
    """The floor. Everything stands on it, so everything casts a contact shadow."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    ob = bpy.context.object
    ob.name = "Deck"
    ob.data.materials.append(m["stone"])
    return ob


def backdrop(m, mat_name="slate", dist=9.0, width=34.0, height=16.0):
    """A wall behind the subject. Out of focus, but it catches light -> depth."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, dist, height / 2 - 1.0))
    ob = bpy.context.object
    ob.name = "Backdrop"
    ob.scale = (width, height, 1.0)
    ob.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    ob.data.materials.append(m[mat_name])
    return ob


def haze(scene, density=0.012, color=(0.55, 0.62, 0.72)):  # unused: kept for reference
    """Faint aerial haze: light becomes visible in the air, not only on surfaces."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 3, 5))
    ob = bpy.context.object
    ob.name = "Haze"
    ob.scale = (26, 22, 14)
    bpy.ops.object.transform_apply(scale=True)
    mat = bpy.data.materials.new("HazeVol")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*color, 1.0)
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = 0.45
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob


def studio(kind, m, scene):
    """Shared stage: deck + backdrop + haze. Per-shot variation comes from dressing and rig."""
    deck(m)
    if kind == "plate":
        backdrop(m, "slate", dist=7.0)
    elif kind == "fluid":
        backdrop(m, "slate", dist=10.0)
    else:
        backdrop(m, "slate", dist=9.0)
    # no volume: the gradient world + bloom gives separation at a fraction of the samples


# --------------------------------------------------------------------- lights


def area(loc, energy, size, color, aim, shape="SQUARE", size_y=None, spread=None):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.data.energy = energy * 0.26
    ob.data.shape = shape
    ob.data.size = size
    if size_y is not None:
        ob.data.size_y = size_y
    if spread is not None:
        ob.data.spread = spread
    ob.data.color = color
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    return ob


def rig(kind, m):
    """Key / rim / fill, but the direction and colour temperature change with the shot."""
    if kind == "seam":                       # hard raking key from behind-right, cold
        area((4.2, 2.6, 3.0), 900, 1.1, (0.72, 0.86, 1.0), (0, 0, 0.6))
        area((-3.4, -3.0, 1.4), 260, 2.0, (1.0, 0.72, 0.45), (0, 0, 0.5))
        area((-1.2, 3.6, 4.2), 400, 3.0, (0.85, 0.92, 1.0), (0, 0, 0.8))
    elif kind == "valve":                    # hard side key + a rim behind the wheel
        area((3.4, -1.6, 3.0), 2600, 1.0, (1.0, 0.80, 0.58), (0, 0, 1.0))
        area((-3.4, -2.2, 2.4), 900, 2.2, (0.62, 0.80, 1.0), (0, 0, 0.9))
        area((0.0, 3.2, 3.0), 1400, 1.4, (0.9, 0.94, 1.0), (0, 0, 1.1))
        area((0.4, -5.0, 1.4), 260, 1.6, (1.0, 0.86, 0.66), (0, 0, 0.9))
    elif kind == "fluid":                    # backlit: the ampoule is the light
        area((0.6, 3.8, 2.4), 1300, 1.6, (1.0, 0.60, 0.28), (0, 0, 0.9))
        area((-3.6, -2.4, 2.6), 380, 2.2, (0.70, 0.86, 1.0), (0, 0, 0.8))
        area((3.4, 0.4, 1.2), 160, 1.4, (1.0, 0.85, 0.7), (0, 0, 0.7))
    elif kind == "chamber":                  # the chamber lights the room
        area((-3.2, 2.8, 3.0), 520, 1.4, (0.70, 0.86, 1.0), (0, 0, 0.7))
        area((2.8, 2.2, 1.0), 260, 1.6, (1.0, 0.55, 0.25), (0, 0, 0.7))
        area((0, -3.6, 2.2), 60, 1.8, (0.8, 0.9, 1.0), (0, 0, 0.7))
    elif kind == "jet":                      # under-lit nozzle, glowing droplets
        area((2.6, 3.4, 2.6), 700, 1.0, (0.66, 0.84, 1.0), (0, 0, 0.6))
        area((-2.8, 2.6, 1.2), 420, 1.2, (1.0, 0.62, 0.30), (0, 0, 0.6))
        area((0, -3.4, 1.2), 90, 1.6, (0.9, 0.8, 0.7), (0, 0, 0.5))
    elif kind == "splash":                   # hard backlight behind the crown + raking key
        area((0.6, 1.9, 1.5), 2100, 0.8, (0.82, 0.92, 1.0), (0, 0, 0.16))
        area((2.6, 2.2, 2.8), 1200, 1.2, (1.0, 0.68, 0.36), (0, 0, 0.2))
        area((-3.0, -1.6, 1.2), 700, 1.6, (1.0, 0.66, 0.34), (0, 0, 0.3))
        area((0, -4.0, 1.6), 340, 2.0, (0.62, 0.82, 1.0), (0, 0, 0.35))
    elif kind == "wide":                     # one hard backlight: pure silhouette + rim
        area((0.8, 3.4, 3.2), 2200, 1.2, (1.0, 0.72, 0.44), (0, 0.6, 0.5))
        area((-4.4, 1.0, 1.6), 320, 2.2, (0.60, 0.80, 1.0), (0, 0.8, 0.45))
        area((0, -4.0, 1.2), 70, 2.0, (0.9, 0.9, 0.9), (0, 0.8, 0.45))
    else:                                    # plate: raking key across engraved text
        area((1.2, -1.0, 3.4), 760, 1.2, (1.0, 0.86, 0.66), (0, 0, 0.55))
        area((-3.4, 2.2, 1.6), 300, 2.0, (0.60, 0.80, 1.0), (0, 0, 0.55))
        area((0, 3.0, 3.2), 220, 3.0, (1.0, 0.6, 0.3), (0, 0, 0.65))


# ---------------------------------------------------------------- set builders
# Subject scale: 1.0 unit ~ 1 cm. Frames are ~3.2 units wide at the lens/radius used,
# so the subject has to be 1.8-2.4 units tall to fill 55-75%.


def build_seam(m):
    """S01 — the injector tip: two chitin jaws part and a hot membrane shows through.

    Legibility rules applied here: hard beveled edges, a visible gap from frame one,
    a bright element behind the gap, and a second, out-of-focus mass for depth.
    """
    objs = {}
    # barrel: axis along -Y so the tip points at the lens
    cyl("Barrel", 0.42, 2.2, (0, 1.05, 0.62), rot=(math.radians(90), 0, 0), mat_=m["oxide"])
    for i, y in enumerate((0.30, 0.75, 1.20, 1.65)):
        cyl(f"Rib{i}", 0.47, 0.075, (0, y, 0.62), rot=(math.radians(90), 0, 0),
            mat_=m["brass"])
    cyl("Collar", 0.50, 0.14, (0, -0.02, 0.62), rot=(math.radians(90), 0, 0), mat_=m["steel"])

    # the two jaws: chitin shells that hinge open
    jaws = []
    for sign, nm in ((-1, "JawL"), (1, "JawR")):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sign * 0.17, -0.42, 0.62))
        j = bpy.context.object
        j.name = nm
        j.scale = (0.26, 0.90, 0.34)
        bpy.ops.object.transform_apply(scale=True)
        j.data.materials.append(m["chitin"])
        bev = j.modifiers.new("bev", "BEVEL")
        bev.width = 0.05
        bev.segments = 4
        bpy.ops.object.shade_smooth()
        trim = box(f"Trim{nm}", (0.06, 0.92, 0.05), (sign * 0.29, -0.42, 0.62),
                   mat_=m["brass"], bevel=0.01)
        jaws.append(j)

    # hinge pins so the opening has a mechanism
    for sign in (-1, 1):
        cyl(f"Pin{'L' if sign < 0 else 'R'}", 0.055, 0.40,
            (sign * 0.30, 0.02, 0.62), rot=(math.radians(90), 0, 0), mat_=m["steel"])

    # membrane: the bright thing the jaws uncover
    mem = box("Membrane", (0.17, 0.07, 0.30), (0, -0.30, 0.62), mat_=m["membrane"],
              bevel=0.02)
    objs["Membrane"] = mem
    bpy.ops.object.light_add(type="POINT", location=(0, -0.34, 0.62))
    em = bpy.context.object
    em.name = "MemLight"
    em.data.energy = 2.0
    em.data.color = (1.0, 0.30, 0.08)
    em.data.shadow_soft_size = 0.12
    objs["MemLight"] = em

    # depth: the beetle's body, far enough back to be soft
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.6, location=(0.4, 3.6, 0.34),
                                         segments=48, ring_count=24)
    bg = bpy.context.object
    bg.name = "BeetleBody"
    bg.scale = (1.35, 1.0, 0.62)
    bg.data.materials.append(m["chitin"])
    bpy.ops.object.shade_smooth()
    for i in range(5):
        torus(f"Terg{i}", 1.60 - i * 0.03, 0.018, (0.4, 2.55 + i * 0.46, 0.34),
              rot=(math.radians(-8), 0, 0), mat_=m["oxide"])

    objs["JawL"], objs["JawR"] = jaws
    return objs


def build_valve(m):
    """S02 — a handwheel turns 89 degrees on a valve body sitting on the deck.

    Layout is authored in world space and checked with probe_layout.py: pipe along X,
    body at the origin, stem up, wheel horizontal so the turn is visible from above.
    """
    objs = {}
    pipe = cyl("Pipe", 0.26, 3.4, (0, 0, 0.62), rot=(0, math.radians(90), 0), mat_=m["steel"])
    for x in (-0.72, 0.72):
        cyl(f"Weld{x}", 0.30, 0.10, (x, 0, 0.62), rot=(0, math.radians(90), 0),
            mat_=m["brass"])
    body = box("Body", (0.86, 0.86, 0.80), (0, 0, 0.62), mat_=m["oxide"], bevel=0.05)
    for i in range(6):
        ang = i * math.pi / 3
        cyl(f"Bolt{i}", 0.042, 0.14, (0.34 * math.cos(ang), 0.34 * math.sin(ang), 1.05),
            mat_=m["brass"], verts=6)
    cyl("Stem", 0.10, 0.55, (0, 0, 1.32), mat_=m["steel"])

    # wheel: horizontal disc + 5 spokes + knurled rim, joined so they turn together
    wheel = cyl("Wheel", 0.66, 0.055, (0, 0, 1.58), mat_=m["brass"], verts=64, smooth=False)
    parts = [wheel]
    for i in range(5):
        ang = i * 2 * math.pi / 5
        sp = box(f"Spoke{i}", (1.26, 0.055, 0.030), (0, 0, 1.58),
                 rot=(0, 0, ang), mat_=m["brass"], bevel=0.006)
        parts.append(sp)
    for i in range(28):
        ang = i * math.pi / 14
        kn = box(f"Knurl{i}", (0.035, 0.085, 0.062),
                 (0.645 * math.cos(ang), 0.645 * math.sin(ang), 1.58),
                 rot=(0, 0, ang), mat_=m["brass"], bevel=0.004)
        parts.append(kn)
    parts.append(cyl("Hub", 0.13, 0.11, (0, 0, 1.60), mat_=m["oxide"]))
    bpy.ops.object.select_all(action="DESELECT")
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    objs["Wheel"] = bpy.data.objects["Wheel"]
    return objs


def build_fluid(m):
    """S03 — an ampoule drains; backlit, so the falling level is a moving light source."""
    objs = {}
    cyl("CapBot", 0.40, 0.22, (0, 0, 0.11), mat_=m["brass"])
    cyl("CapTop", 0.40, 0.22, (0, 0, 2.29), mat_=m["brass"])
    cyl("Ampoule", 0.33, 2.1, (0, 0, 1.20), mat_=m["glass"])
    for i, z in enumerate((0.30, 2.10)):    # collars
        torus(f"Collar{i}", 0.34, 0.035, (0, 0, z), mat_=m["oxide"])
    # liquid: starts nearly full, drains to a stub
    liq = cyl("Liquid", 0.30, 1.0, (0, 0, 1.6), mat_=m["amber"])
    objs["Liquid"] = liq
    # a soft light inside the liquid so the drain changes the room light too
    bpy.ops.object.light_add(type="POINT", location=(0, 0, 1.6))
    pin = bpy.context.object
    pin.name = "LiquidLight"
    pin.data.energy = 22
    pin.data.color = (1.0, 0.52, 0.16)
    pin.data.shadow_soft_size = 0.35
    objs["LiquidLight"] = pin
    # meniscus ring that rides on top of the liquid
    men = torus("Meniscus", 0.295, 0.014, (0, 0, 2.1), mat_=m["water"])
    objs["Meniscus"] = men
    return objs


def build_chamber(m):
    """S04 — a coil inside a windowed chamber ignites; the window is the only light."""
    objs = {}
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.55, depth=1.5,
                                        location=(0, 0, 0.80), end_fill_type="NOTHING")
    win = bpy.context.object
    win.name = "Window"
    win.data.materials.append(m["glass"])
    bpy.ops.object.shade_smooth()

    for i, z in enumerate((0.05, 1.55)):
        cyl(f"End{i}", 0.62, 0.16, (0, 0, z), mat_=m["steel"])
        torus(f"Ring{i}", 0.56, 0.05, (0, 0, z + (0.10 if i == 0 else -0.10)), mat_=m["brass"])

    # ignition coil: a helix, shrunk slightly so it sits inside the window
    coil = []
    for i in range(56):
        t = i / 55.0
        ang = t * math.pi * 7
        r = 0.17
        sphere(f"Coil{i}", 0.026, (r * math.cos(ang), r * math.sin(ang), 0.20 + t * 1.15),
               mat_=m["ember"], segs=12, rings=8)
        coil.append(bpy.data.objects[f"Coil{i}"])
    objs["Coil"] = coil
    objs["Core"] = bpy.data.objects["Coil0"]

    bpy.ops.object.light_add(type="POINT", location=(0, 0, 0.78))
    p = bpy.context.object
    p.name = "CoreLight"
    p.data.energy = 3.0
    p.data.color = (1.0, 0.45, 0.12)
    p.data.shadow_soft_size = 0.18
    objs["CoreLight"] = p

    cyl("Base", 0.70, 0.30, (0, 0, -0.15), mat_=m["oxide"])
    return objs


def build_jet(m):
    """S05 — thirteen pulses leave a nozzle toward the lens, backlit."""
    objs = {}
    cyl("Nozzle", 0.24, 1.0, (0, 0.95, 0.60), rot=(math.radians(90), 0, 0), mat_=m["brass"])
    cyl("NozzleTip", 0.145, 0.22, (0, 0.38, 0.60), rot=(math.radians(90), 0, 0),
        mat_=m["steel"])
    cyl("Mount", 0.46, 0.42, (0, 1.45, 0.60), rot=(math.radians(90), 0, 0), mat_=m["oxide"])
    for i in range(6):
        a = i * math.pi / 3
        cyl(f"Stud{i}", 0.045, 0.16, (0.36 * math.cos(a), 1.22, 0.60 + 0.36 * math.sin(a)),
            rot=(math.radians(90), 0, 0), mat_=m["brass"], verts=6)

    drops = []
    for i in range(9):
        y = 0.14 - i * 0.21
        r = 0.048 + 0.016 * math.sin(i * 1.7)
        d = sphere(f"Drop{i}", r, (0.014 * math.sin(i * 2.1), y, 0.60 + 0.012 * math.cos(i)),
                   mat_=m["amber"], scale=(1.0, 1.5, 1.0))
        drops.append(d)
    objs["Drops"] = drops
    objs["Jet"] = drops[0]
    return objs


def build_splash(m):
    """S06 — a drop hits still water. The event is the impact and the rings running out.

    A crown of spheres read as eggs and a flared sheet read as a plastic cup; both were
    the wrong shape for the light available. Ripples on a mirror-black pool read as water
    immediately, and their expansion is the largest true motion in the film.
    """
    objs = {}
    bpy.ops.mesh.primitive_plane_add(size=16.0, location=(0, 0, 0.0))
    pool = bpy.context.object
    pool.name = "Pool"
    pool.data.materials.append(m["pool"])

    rings = []
    for i in range(6):
        r = 0.085 + i * 0.052
        rings.append(torus(f"Ripple{i}", r, 0.0055, (0, 0, 0.004), mat_=m["pool"]))
    objs["Rings"] = rings

    drop = sphere("Falling", 0.055, (0, 0, 0.62), mat_=m["water"], scale=(1.0, 1.0, 1.55))
    objs["Falling"] = drop

    stray = []
    for i in range(7):                       # the few droplets the impact throws
        a_ = i * 0.9
        r0 = 0.13 + 0.03 * i
        d = sphere(f"Stray{i}", 0.013, (r0 * math.cos(a_), r0 * math.sin(a_), 0.03),
                   mat_=m["water"])
        d["base"] = (r0 * math.cos(a_), r0 * math.sin(a_), 0.03)
        stray.append(d)
    objs["Stray"] = stray
    return objs


def build_plate(m):
    """S07 — a dark plate standing on the deck, its lettering lit from within.

    The v2 plate was rotated 84 degrees, i.e. lying on its back: the text was edge-on
    and invisible. Upright means no rotation at all; the text is rotated 90 about X
    so its face normal points down -Y at the lens.
    """
    objs = {}
    plate = box("Plate", (2.4, 0.08, 1.45), (0, 0.34, 0.74), mat_=m["oxide"], bevel=0.012)
    objs["Plate"] = plate
    box("Foot", (0.9, 0.55, 0.07), (0, 0.34, 0.035), mat_=m["oxide"], bevel=0.01)
    box("Brace", (0.10, 0.42, 0.30), (0, 0.62, 0.20), rot=(math.radians(38), 0, 0),
        mat_=m["oxide"], bevel=0.01)

    def text(body, size, z, extrude, mat_):
        bpy.ops.object.text_add(location=(0, 0.27, z))
        t = bpy.context.object
        t.data.body = body
        t.data.size = size
        t.data.extrude = extrude
        t.data.bevel_depth = 0.0015
        t.data.align_x = "CENTER"
        t.data.align_y = "CENTER"
        t.rotation_euler = (math.radians(90), 0, 0)
        t.data.materials.append(mat_)
        return t

    glow = proc_mat("TypeGlow", (1.0, 0.52, 0.14), (1.0, 0.82, 0.46), metallic=0.0,
                    rough=0.4, nscale=200, bump=0.05,
                    emission=(1.0, 0.58, 0.20), emission_strength=2.4)
    text("INJECTOR", 0.46, 0.96, 0.012, glow)
    text("ONE BEETLE / 500 PULSES A SECOND", 0.10, 0.58, 0.006, glow)

    bpy.ops.object.light_add(type="POINT", location=(1.9, -1.9, 1.5))
    p = bpy.context.object
    p.name = "PlateGlow"
    p.data.energy = 0.0
    p.data.color = (1.0, 0.72, 0.42)
    p.data.shadow_soft_size = 0.5
    objs["PlateGlow"] = p
    return objs


def build_wide(m):
    """S08 — the whole apparatus in silhouette; the membrane breathes. Ends on the object."""
    objs = build_seam(m)
    # a beetle alongside, for scale: the film's whole argument in one shape
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, location=(-1.9, 1.5, 0.42),
                                         segments=48, ring_count=24)
    beetle = bpy.context.object
    beetle.name = "Beetle"
    beetle.scale = (1.0, 1.45, 0.62)
    beetle.data.materials.append(m["chitin"])
    bpy.ops.object.shade_smooth()
    sphere("Head", 0.34, (-1.9, 0.45, 0.42), mat_=m["chitin"], scale=(1.0, 1.1, 0.8))
    for i in range(6):                       # legs, thin, catching a rim
        a = -0.5 + i * 0.2
        cyl(f"Leg{i}", 0.022, 0.72, (-1.9 + 0.62 * math.cos(a), 1.5 + 0.9 * math.sin(a), 0.22),
            rot=(math.radians(64), 0, a), mat_=m["oxide"], verts=8)
    objs["Beetle"] = beetle
    return objs


BUILDERS = {
    "seam": build_seam,
    "valve": build_valve,
    "fluid": build_fluid,
    "chamber": build_chamber,
    "jet": build_jet,
    "splash": build_splash,
    "plate": build_plate,
    "wide": build_wide,
}


# ---------------------------------------------------------------- scene / camera


SHUTTER = [0.45]


def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)   # wipes datablocks: materials come after
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 6
    sc.cycles.glossy_bounces = 4
    sc.cycles.diffuse_bounces = 3
    sc.cycles.volume_bounces = 1
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.sample_clamp_indirect = 3.0
    sc.render.resolution_x = RES["x"]
    sc.render.resolution_y = RES["y"]
    sc.render.fps = FPS
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = SHUTTER[0]
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0

    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[1].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.004, 0.005, 0.007, 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.030, 0.038, 0.052, 1)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return sc


def compositor(sc):
    """A little bloom on the hot spots. Free realism, no post-hoc cards."""
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 1.0
    glare.size = 7
    glare.mix = -0.30
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])


def camera(shot):
    bpy.ops.object.camera_add(location=(0, 0, 0))
    cam = bpy.context.object
    cam.name = "Camera"
    cam.data.lens = shot["lens"]
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start = 0.01
    cam.data.clip_end = 200.0
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = shot["fstop"]
    cam.data.dof.aperture_blades = 7
    cam.data.dof.aperture_rotation = math.radians(12)
    bpy.context.scene.camera = cam
    return cam


def place(cam, shot, t):
    """Camera orbit; t in 0..1 across the shot. Slow, continuous, never a snap."""
    az0, az1 = shot["az"]
    el0, el1 = shot["el"]
    r0, r1 = shot["r"]
    tgt = Vector(shot["target"])
    e = ease(t)
    az = math.radians(az0 + (az1 - az0) * e)
    el = math.radians(el0 + (el1 - el0) * e)
    r = r0 + (r1 - r0) * e
    pos = Vector((math.cos(el) * math.sin(az) * r,
                  -math.cos(el) * math.cos(az) * r,
                  tgt.z + math.sin(el) * r))
    cam.location = pos
    cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.focus_distance = (tgt - pos).length


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# -------------------------------------------------------------------- animation


def emission_of(ob):
    mat = ob.data.materials[0]
    b = _bsdf(mat)
    return b.inputs["Emission Strength"]


def key(ob, path, frame):
    ob.keyframe_insert(path, frame=frame)


def animate(shot, objs, cam):
    """One event per shot. The event's own length sets where the shot ends."""
    a, b = shot["start"], shot["end"]
    at = shot["at"]
    kind = shot["set"]

    for f in range(a, b + 1):
        t = (f - a) / max(b - a, 1)
        place(cam, shot, t)
        key(cam, "location", f)
        key(cam, "rotation_euler", f)
        # event progress: eased, arriving at 'at'
        k = ease((f - a) / max(at - a, 1))

        if kind == "wide":
            pass
        elif kind == "seam":                 # jaws hinge open, membrane blooms
            for ob, sign in ((objs["JawL"], -1), (objs["JawR"], 1)):
                ob.location = (sign * (0.17 + 0.13 * k), -0.42, 0.62 - 0.02 * k)
                ob.rotation_euler = (0, 0, sign * math.radians(-9) * k)
                key(ob, "location", f)
                key(ob, "rotation_euler", f)
            str_e = emission_of(objs["Membrane"])
            str_e.default_value = 0.30 + 1.5 * k
            str_e.keyframe_insert("default_value", frame=f)
            ml = objs["MemLight"]
            ml.data.energy = 1.5 + 16.0 * k
            ml.data.keyframe_insert("energy", frame=f)
        elif kind == "valve":                # 89 degree turn
            w = objs["Wheel"]
            w.rotation_euler = (0, 0, math.radians(89) * k)
            key(w, "rotation_euler", f)
        elif kind == "fluid":                # level falls from 1.9 to 0.30
            liq = objs["Liquid"]
            top = 1.9 - 1.6 * k
            liq.scale = (1.0, 1.0, (top - 0.15) / 1.0)
            liq.location = (0, 0, 0.15 + (top - 0.15) / 2)
            key(liq, "scale", f)
            key(liq, "location", f)
            men = objs["Meniscus"]
            men.location = (0, 0, top)
            key(men, "location", f)
            pl = objs["LiquidLight"]
            pl.location = (0, 0, 0.15 + (top - 0.15) / 2)
            pl.data.energy = 6 + 26 * (top / 1.9)
            pl.data.keyframe_insert("energy", frame=f)
        elif kind == "chamber":              # coil ignites: 0.4 -> 22, light follows
            e = 0.35 + 4.2 * k
            for ob in objs["Coil"]:
                st = emission_of(ob)
                st.default_value = e
                st.keyframe_insert("default_value", frame=f)
            pl = objs["CoreLight"]
            pl.data.energy = 0.4 + 26.0 * k
            pl.data.keyframe_insert("energy", frame=f)
        elif kind == "jet":                  # 13 pulses travel out along -Y
            for i, d in enumerate(objs["Drops"]):
                ph = ((f - a) * 0.55 + i) % 9.0
                d.location = (d.location.x, 0.14 - ph * 0.21, 0.60 + 0.02 * math.cos(i * 1.3))
                d.scale = (1.0, 1.0 + 1.1 * (1.0 - ph), 1.0)
                key(d, "location", f)
                key(d, "scale", f)
        elif kind == "splash":               # impact, then the rings run out
            kk = ease((f - a) / max(at - a, 1))
            for ob in objs["Stray"]:         # droplets flicked out by the hit
                bx, by, bz = ob["base"]
                g = 1.0 + 3.4 * kk
                ob.location = (bx * g, by * g, bz + 0.30 * kk - 0.55 * kk * kk)
                key(ob, "location", f)
            for i, r in enumerate(objs["Rings"]):   # rings run out, each on its own start
                lead = max(0.0, kk - i * 0.12) / max(1e-6, 1.0 - i * 0.12)
                sc = 0.20 + 2.1 * lead
                r.scale = (sc, sc, 1.0)
                key(r, "scale", f)
            fall = objs["Falling"]
            fall.location = (0, 0, 0.62 - 0.60 * ease((f - a) / max(at - a, 1)))
            fall.scale = (1.0, 1.0, 1.55 * (1.0 - 0.75 * ease((f - a) / max(at - a, 1))))
            key(fall, "location", f)
            key(fall, "scale", f)
        elif kind == "wide":                 # the membrane breathes; the wide just holds
            str_e = emission_of(objs["Membrane"])
            str_e.default_value = 1.1 + 0.5 * math.sin((f - a) * 2 * math.pi * 13.0 / FPS)
            str_e.keyframe_insert("default_value", frame=f)
            ml = objs["MemLight"]
            ml.data.energy = 6.0 + 3.5 * math.sin((f - a) * 2 * math.pi * 13.0 / FPS)
            ml.data.keyframe_insert("energy", frame=f)
        elif kind == "plate":                # engraved plate warms under the key
            pl = objs["PlateGlow"]
            pl.data.energy = 0.1 + 1.1 * k
            pl.data.keyframe_insert("energy", frame=f)
            plate = objs["Plate"]
            plate.rotation_euler = (0, 0, math.radians(-1.0 + 2.0 * t))
            key(plate, "rotation_euler", f)


def build_shot(shot):
    SHUTTER[0] = shot.get("shutter", 0.45)
    sc = new_scene()
    m = palette()
    studio(shot["set"], m, sc)
    objs = BUILDERS[shot["set"]](m)
    rig(shot["set"], m)
    cam = camera(shot)
    animate(shot, objs, cam)
    compositor(sc)
    sc.frame_start, sc.frame_end = shot["start"], shot["end"]
    w = shot["r"][0] * 36.0 / shot["lens"]
    print(f"{shot['id']} frame {w:.2f} x {w * 9 / 16:.2f} units at {shot['r'][0]:.1f}", flush=True)
    return objs


# ----------------------------------------------------------------------- driver


def render(still=False, only=""):
    FRAMES.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for shot in SHOTS:
        if only and shot["id"] != only:
            continue
        build_shot(shot)
        sc = bpy.context.scene
        if still:
            sc.frame_set(shot["at"])
            sc.render.filepath = str(FRAMES / f"{shot['id']}_still.png")
            bpy.ops.render.render(write_still=True)
            print(f"{shot['id']} still @ {shot['at']}  ({time.time() - t0:.1f}s)", flush=True)
        else:
            for f in range(shot["start"], shot["end"] + 1):
                sc.frame_set(f)
                sc.render.filepath = str(FRAMES / f"{f:04d}.png")
                bpy.ops.render.render(write_still=True)
                if f % 8 == 0:
                    n = f + 1
                    rate = (time.time() - t0) / max(n, 1)
                    print(f"frame {f:4d}  {rate:.2f} s/frame  "
                          f"eta {(480 - n) * rate / 60:.1f} min", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if not (a.stills or a.render):
        ap.error("choose --stills or --render")
    render(still=a.stills, only=a.only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
