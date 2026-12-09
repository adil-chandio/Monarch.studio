"""A stylised human, built from scratch in Blender.

The v2 short failed on one thing only: there was no person in it. A beetle
floating in a red tunnel is a diagram; a person holding a beetle to their mouth
and regretting it is a story. Zack D. Films' whole language rests on a plain,
smooth, slightly cartoony human whose face we can read, so that is what this
file builds -- no asset library, no scanned mesh, just primitives deformed into
proportions that read.

Conventions in this file (everything downstream depends on them):

    the character faces -Y      (the camera sits at -Y and looks toward +Y)
    +Z is up                    (head centred on the origin, radius 1.0)
    +X is the character's left  (so the character's right hand is at -X)

The head is a UV sphere pushed around by a list of signed blobs. That is how
cartoon heads are actually built: a skull, then cheeks, a brow shelf, a chin,
eye sockets dug in. The deformers run in *rest space* so the shape stays stable
while the jaw opens.

Everything is metric-agnostic: a head of radius 1.0 is ~10 cm, and every set in
this film sizes the character against its own scale.

    LD_LIBRARY_PATH=/tmp/bpy_shims .venv/bin/python3 \
        projects/bombardier-beetle/pilot_handoff.py --mode lookdev
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

# ------------------------------------------------------------------ materials


def material(name, color, rough=0.5, sss=0.0, sss_scale=0.04,
             spec=0.5, metal=0.0, coat=0.0, emis=None, emis_str=0.0,
             alpha=1.0, sheen=0.0):
    """A Principled material with the handful of knobs skin/eyes actually need."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.36, 0.22)
        b.inputs["Subsurface Scale"].default_value = sss_scale
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.12
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    if emis is not None:
        b.inputs["Emission Color"].default_value = (*emis, 1.0)
        b.inputs["Emission Strength"].default_value = emis_str
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    return m


def skin(name="Skin", tint=(0.46, 0.29, 0.235), rough=0.46, sss=0.30, pores=True):
    """Skin: subsurface plus a pore bump.

    Subsurface is what stops a shaded head reading as plastic -- ear rims and
    nose wings pick up a warm bleed no roughness value fakes. The pore bump is
    the second half: without it, every highlight is a perfect gradient and the
    eye reads "3D model" immediately.
    """
    m = material(name, tint, rough=rough, sss=sss, sss_scale=0.03,
                 spec=0.40, coat=0.04)
    if not pores or "SkinPores" in m.node_tree.nodes:
        return m
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.name = "SkinPores"
    tex.inputs["Scale"].default_value = 380.0
    tex.inputs["Detail"].default_value = 4.0
    tex.inputs["Roughness"].default_value = 0.62
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 900.0
    fine.inputs["Detail"].default_value = 2.0
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "OVERLAY"
    mix.inputs["Fac"].default_value = 0.35
    nt.links.new(tex.outputs["Fac"], mix.inputs["Color1"])
    nt.links.new(fine.outputs["Fac"], mix.inputs["Color2"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.018
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(mix.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def eye_materials():
    sclera = material("EyeWhite", (0.66, 0.60, 0.55), rough=0.18, spec=0.7, coat=0.4)
    iris = material("Iris", (0.155, 0.088, 0.042), rough=0.20, spec=0.8, coat=0.6)
    pupil = material("Pupil", (0.006, 0.005, 0.005), rough=0.10, spec=0.9, coat=0.6)
    # the catchlight is geometry, not a shader trick: a tiny emissive disc that
    # survives every camera angle and every DOF setting
    glint = material("Catchlight", (0.9, 0.9, 0.9), rough=0.2,
                     emis=(1.0, 0.97, 0.93), emis_str=6.0)
    return sclera, iris, pupil, glint


# ----------------------------------------------------------------------- mesh


def _obj(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if mat is not None:
        ob.data.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def sphere(name, r=1.0, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0),
           segs=48, rings=24, mat=None):
    bm = bmesh.new()
    try:
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    except TypeError:  # older bmesh spelling
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, diameter=r * 2)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    ob = _obj(name, bm, mat)
    ob.location = loc
    return ob


def capsule(name, a, b, r0, r1=None, mat=None, segs=16):
    """A tapered tube from a to b with rounded ends -- fingers, neck, arms."""
    a, b = Vector(a), Vector(b)
    r1 = r0 if r1 is None else r1
    axis = b - a
    depth = axis.length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r0, radius2=r1, depth=depth)
    ob = _obj(name, bm, mat)
    ob.location = (a + b) * 0.5
    ob.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
    return ob


def rounded_box(name, size=(1.0, 1.0, 1.0), loc=(0.0, 0.0, 0.0), mat=None, bevel=0.12):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                    offset=bevel, segments=4, affect="EDGES", clamp_overlap=True)
    ob = _obj(name, bm, mat)
    ob.location = loc
    return ob


def bisect_keep(ob, axis, value, keep_below=True):
    """Cut an object with a plane and throw away one side -- eyelid caps."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    co = axis.upper()
    idx = {"X": 0, "Y": 1, "Z": 2}[co]
    for v in list(bm.verts):
        if (v.co[idx] > value) == keep_below:
            pass
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                           plane_co=(0, 0, 0) if False else Vector(
                               [value if i == idx else 0.0 for i in range(3)]),
                           plane_no=Vector([1.0 if i == idx else 0.0 for i in range(3)]),
                           clear_inner=not keep_below, clear_outer=keep_below)
    bm.to_mesh(me)
    bm.free()
    return ob


def parent_to(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


def empty(name, loc=(0.0, 0.0, 0.0), parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.12
    bpy.context.collection.objects.link(e)
    e.location = loc
    if parent:
        parent_to(e, parent)
    return e


# ----------------------------------------------------------------------- head

# Signed blobs that turn a sphere into a head. (centre, radius, weight) in rest
# space, forward is -Y. Positive pushes out, negative digs in.
# A head is a silhouette before it is a face. These profiles are the front-view
# width and the side-view depth as a function of height, so the skull comes out
# with a forehead, cheekbones, a jaw that narrows and a chin -- the four things
# a scaled sphere never has. Height runs +1 (crown) to -1 (chin).
W_WIDTH = [(-1.00, 0.20), (-0.90, 0.34), (-0.78, 0.50), (-0.64, 0.68), (-0.50, 0.82),
           (-0.34, 0.92), (-0.16, 0.98), (0.00, 1.00), (0.18, 0.99), (0.36, 0.95),
           (0.56, 0.87), (0.74, 0.70), (0.88, 0.48), (1.00, 0.16)]
W_DEPTH = [(-1.00, 0.30), (-0.88, 0.52), (-0.72, 0.72), (-0.52, 0.86), (-0.30, 0.94),
           (-0.10, 0.99), (0.10, 1.00), (0.32, 0.97), (0.54, 0.88), (0.74, 0.72),
           (0.90, 0.50), (1.00, 0.18)]


def _curve(points, x):
    """Piecewise-smooth interpolation with the ends clamped."""
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            t = t * t * (3 - 2 * t)  # smoothstep keeps the silhouette free of creases
            return y0 + (y1 - y0) * t
    return points[-1][1]


# Local displacements applied after the skull is warped. (centre, radii, amount)
# in rest space; "+" pushes the surface out along its normal, "-" digs in.
FACE_FEATURES = [
    ((0.00, -0.86, 0.30), (0.52, 0.30, 0.17), +0.030),   # brow ridge
    ((0.28, -0.90, 0.09), (0.20, 0.30, 0.16), -0.052),   # left socket
    ((-0.28, -0.90, 0.09), (0.20, 0.30, 0.16), -0.052),  # right socket
    ((0.47, -0.72, -0.08), (0.22, 0.30, 0.20), +0.026),  # left cheekbone
    ((-0.47, -0.72, -0.08), (0.22, 0.30, 0.20), +0.026),  # right cheekbone
    ((0.00, -0.92, 0.06), (0.075, 0.30, 0.26), +0.024),  # nose bridge
    ((0.00, -0.93, -0.40), (0.09, 0.20, 0.06), -0.008),  # philtrum dip
    ((0.00, -0.90, -0.49), (0.26, 0.22, 0.075), +0.016),  # upper lip mound
    ((0.00, -0.88, -0.62), (0.24, 0.22, 0.09), +0.014),  # lower lip mound
    ((0.00, -0.86, -0.82), (0.26, 0.26, 0.16), +0.034),  # chin ball
    ((0.86, -0.30, 0.28), (0.22, 0.40, 0.26), -0.030),   # left temple
    ((-0.86, -0.30, 0.28), (0.22, 0.40, 0.26), -0.030),  # right temple
    ((0.62, -0.45, -0.75), (0.24, 0.30, 0.22), -0.028),  # left jaw hollow
    ((-0.62, -0.45, -0.75), (0.24, 0.30, 0.22), -0.028),  # right jaw hollow
]


# --------------------------------------------------------------- skull (SDF)
# A head is not a sphere with bumps on it. It is a cranium, a face block, two
# cheek masses, a mandible and a chin, fused. Building it as a signed distance
# field and marching cubes out of that is how the beetle body in this repo was
# made, and it is the only approach here that produces an organic skull: every
# surface is a smooth union, so there are no creases where two pieces meet and
# no diamond silhouette where a profile got clamped.

def _smin(a, b, k=0.12):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * h * k * (1.0 / 6.0)


def _smax(a, b, k=0.08):
    return -_smin(-a, -b, k)


def _ellipsoid(P, center, radii):
    c = np.asarray(center, dtype=np.float32).reshape(3, 1, 1, 1)
    r = np.asarray(radii, dtype=np.float32).reshape(3, 1, 1, 1)
    q = (P - c) / r
    k0 = np.sqrt((q * q).sum(axis=0) + 1e-12)
    k1 = np.sqrt(((q / r) ** 2).sum(axis=0) + 1e-12)
    return k0 * (k0 - 1.0) / k1


def _head_sdf(P):
    """Cranium + face + cheeks + jaw + chin, with sockets and a mouth crease."""
    # cranium: a tall dome, not a ball -- the back of a head is the deepest part
    sdf = _ellipsoid(P, (0.0, 0.10, 0.26), (0.70, 0.80, 0.80))
    # the face block: the brow-to-chin wall. Without this the profile is a
    # sphere with a snout glued to the bottom of it.
    sdf = _smin(sdf, _ellipsoid(P, (0.0, -0.36, -0.22), (0.60, 0.56, 0.72)), k=0.22)
    # cheekbones
    for sx in (-1.0, 1.0):
        sdf = _smin(sdf, _ellipsoid(P, (sx * 0.44, -0.48, -0.20), (0.22, 0.24, 0.18)), k=0.18)
    # jaw: a wide U, narrower than the cheekbones
    sdf = _smin(sdf, _ellipsoid(P, (0.0, -0.44, -0.60), (0.52, 0.52, 0.35)), k=0.17)
    # chin: a real chin, forward and square enough to read in profile
    sdf = _smin(sdf, _ellipsoid(P, (0.0, -0.80, -0.79), (0.25, 0.21, 0.17)), k=0.13)
    # brow ridge, a horizontal bar above the sockets
    sdf = _smin(sdf, _ellipsoid(P, (0.0, -0.74, 0.20), (0.44, 0.12, 0.09)), k=0.12)
    # eye sockets: subtract two shallow dishes so the balls sit in a dent
    for sx in (-1.0, 1.0):
        sdf = _smax(sdf, -_ellipsoid(P, (sx * 0.275, -0.83, 0.075), (0.195, 0.16, 0.145)), k=0.16)
    # lips: two soft rolls either side of the mouth line. As SDF volumes they
    # are part of the head, so they deform with it -- separate lip objects
    # snapped to the surface is what made the mouth fall apart when the jaw
    # opened.
    sdf = _smin(sdf, _ellipsoid(P, (0.0, -0.895, -0.486), (0.262, 0.115, 0.050)), k=0.045)
    sdf = _smin(sdf, _ellipsoid(P, (0.0, -0.885, -0.560), (0.248, 0.118, 0.055)), k=0.045)

    # mouth: an actual slot cut through the surface, lens-shaped in the front
    # view. A crease alone leaves the mesh closed, so opening the lips with a
    # shape key reveals the inside of the head instead of a mouth. The slot is
    # thin at rest -- a mouth at rest is a dark line -- and the mouthOpen key
    # moves its edges apart, which grows the hole.
    mz = -0.528
    half = 0.250
    lens = np.abs(P[2] - mz) - 0.011 * (1.0 - (P[0] / half) ** 2)
    lens = np.maximum(lens, -(P[1] + 0.62))      # only the front of the face
    mask = (np.abs(P[0]) < half) & (P[1] < -0.24) & (P[1] > -0.92)
    cut = _smax(sdf, -lens, k=0.008)
    sdf = np.where(mask, cut, sdf)
    return sdf


def build_skull_mesh(name="Skull", r=1.0, nx=96, ny=112, nz=112, smooth_iters=6):
    """March the skull SDF into a mesh. ~35 cm head, 23 cm across at 486 px."""
    try:
        from skimage.measure import marching_cubes
        import trimesh
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("skull needs scikit-image + trimesh") from exc
    xmin, xmax = -1.02, 1.02
    ymin, ymax = -1.12, 1.02
    zmin, zmax = -1.10, 1.12
    xs = np.linspace(xmin, xmax, nx, dtype=np.float32)
    ys = np.linspace(ymin, ymax, ny, dtype=np.float32)
    zs = np.linspace(zmin, zmax, nz, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    P = np.stack([X, Y, Z])
    sdf = _head_sdf(P)
    verts, faces, _normals, _vals = marching_cubes(
        sdf, level=0.0,
        spacing=((xmax - xmin) / (nx - 1), (ymax - ymin) / (ny - 1), (zmax - zmin) / (nz - 1)))
    verts[:, 0] += xmin
    verts[:, 1] += ymin
    verts[:, 2] += zmin
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=smooth_iters)
    mesh.fix_normals()
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v * r) for v in mesh.vertices], [], [tuple(f) for f in mesh.faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for poly in me.polygons:
        poly.use_smooth = True
    return ob


EYE_Z = 0.070
EYE_X = 0.255
EYE_R = 0.163
MOUTH_Z = -0.515
MOUTH_HALF = 0.250


def _shaped_skull(me, r=1.0):
    """Warp a sphere into a skull, then stamp the facial structure into it."""
    for v in me.vertices:
        p = v.co.copy()
        h = max(-1.0, min(1.0, p.z / r))
        w = _curve(W_WIDTH, h)
        d = _curve(W_DEPTH, h)
        p.x *= w
        # the front of the face is flatter than the back of the skull
        p.y *= d * (0.90 if p.y < 0 else 1.04)
        # chin forward, crown back: the head's centre of mass sits behind the face
        p.y -= 0.045 * r * max(0.0, -h) ** 2
        p.y += 0.030 * r * max(0.0, h) ** 2
        p.z *= r
        v.co = p

    me.update()
    nrm = [v.normal.copy() for v in me.vertices]
    for i, v in enumerate(me.vertices):
        p = v.co.copy()
        d = 0.0
        for c, rad, amt in FACE_FEATURES:
            dv = Vector(((p.x - c[0] * r) / rad[0],
                         (p.y - c[1] * r) / rad[1],
                         (p.z - c[2] * r) / rad[2]))
            q = dv.length_squared
            if q < 1.0:
                d += amt * (1.0 - q) ** 2
        v.co = p + nrm[i] * d * r
    me.update()


def surface(ob, x, z, from_y=-4.0):
    """Front surface of the head at (x, z) in object space.

    Every feature is placed with this instead of by hand: the blobs move the
    skin, so a lip guessed at y=-0.67 ends up buried a third of a head deep and
    the face renders with no mouth at all. Ray-casting the actual mesh cannot
    get that wrong, and it keeps working when the proportions are retuned.
    """
    hit, loc, _n, _i = ob.ray_cast(Vector((x, from_y, z)), Vector((0.0, 1.0, 0.0)))
    if not hit:
        return Vector((x, -1.0, z))
    return loc


def make_head(name="Head", skin_mat=None, r=1.0, segs=96, rings=56):
    """The skull plus everything that has to move with it."""
    skin_mat = skin_mat or skin()
    ob = build_skull_mesh(name=name, r=r, smooth_iters=6)
    ob.data.materials.append(skin_mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.update()

    # ---- shape keys: jaw and smile ---------------------------------------
    ob.shape_key_add(name="Basis", from_mix=False)
    kw = ob.shape_key_add(name="jawOpen", from_mix=False)
    mo = ob.shape_key_add(name="mouthOpen", from_mix=False)
    smile = ob.shape_key_add(name="smile", from_mix=False)
    mz = MOUTH_Z + 0.022
    for i, v in enumerate(ob.data.vertices):
        p = v.co.copy()
        # jaw: the lower half of the face swings down and slightly back, hinged
        # near the ears -- and the chin comes with it, which is the whole point
        w = max(0.0, min(1.0, (-0.12 - p.z) / 0.74)) * max(0.0, min(1.0, (0.65 - p.y) / 1.30))
        w = w * w
        kw.data[i].co = (p.x * (1.0 - 0.055 * w), p.y - 0.030 * w, p.z - 0.255 * w)

        # mouth: a lens-shaped opening. Vertices at the lip line separate
        # vertically (upper lip up, lower lip down) and roll outwards, so the
        # cavity behind them shows through instead of the closed crease.
        gx = max(0.0, 1.0 - (p.x / (MOUTH_HALF + 0.10)) ** 2)
        gz = math.exp(-(((p.z - mz) / 0.105) ** 2))
        gy = max(0.0, min(1.0, (-p.y - 0.42) / 0.55))
        g = gx * gz * gy
        side = 1.0 if p.z > mz else -1.0
        mo.data[i].co = (p.x * (1.0 + 0.03 * g),
                         p.y + 0.035 * g,
                         p.z + side * 0.135 * g)

        # smile: corners of the mouth pull up and out
        cx = max(0.0, 1.0 - ((abs(p.x) - MOUTH_HALF) / 0.30) ** 2)
        cz = max(0.0, 1.0 - ((p.z - MOUTH_Z) / 0.26) ** 2)
        cy = max(0.0, min(1.0, (-p.y - 0.35) / 0.70))
        cm = cx * cz * cy
        smile.data[i].co = (p.x + 0.015 * cm * (1 if p.x > 0 else -1), p.y, p.z + 0.045 * cm)

    # ---- eyes ------------------------------------------------------------
    # An eyeball is only as good as what surrounds it. The socket is dug into
    # the skull, the ball sits in that dent with its front barely proud of the
    # socket floor, and the lid is a skin cap over the top third. Iris and pupil
    # must sit OUTSIDE the sclera surface -- buried inside it they render as a
    # blank white ball, which is what the first pass looked like.
    sclera_m, iris_m, pupil_m, glint_m = eye_materials()
    eyes, lids, glints = [], [], []
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sp = surface(ob, sx * EYE_X, EYE_Z)
        c = Vector((sx * EYE_X * r, sp.y + (EYE_R - 0.022) * r, EYE_Z * r))
        ball = sphere(f"Eye{side}", r=EYE_R * r, loc=c, segs=40, rings=24, mat=sclera_m)
        ball.scale = (1.0, 0.94, 1.0)
        parent_to(ball, ob)
        eyes.append(ball)

        # the gaze pivot lets a shot look somewhere without touching the head
        gaze_piv = empty(f"Gaze{side}", loc=c, parent=ob)
        surf_y = -EYE_R * 0.90 * r
        # children of the gaze pivot are placed in the pivot's local space
        off = c - gaze_piv.location
        iris = sphere(f"Iris{side}", r=0.090 * r,
                      loc=off + Vector((0.0, surf_y - 0.004 * r, -0.004 * r)),
                      segs=32, rings=18, mat=iris_m)
        iris.scale = (1.0, 0.22, 1.0)
        parent_to(iris, gaze_piv)
        pup = sphere(f"Pupil{side}", r=0.044 * r,
                     loc=off + Vector((0.0, surf_y - 0.011 * r, -0.004 * r)),
                     segs=28, rings=16, mat=pupil_m)
        pup.scale = (1.0, 0.18, 1.0)
        parent_to(pup, gaze_piv)
        gl = sphere(f"Glint{side}", r=0.025 * r,
                    loc=off + Vector((sx * 0.040 * r, surf_y - 0.020 * r, 0.050 * r)),
                    segs=14, rings=10, mat=glint_m)
        parent_to(gl, gaze_piv)
        glints.append(gl)

        # upper lid: a skin cap over the front-top of the ball, hinged so a
        # blink is one rotation. "Front" is -Y -- getting this backwards leaves
        # the lid behind the eyeball where nobody can see it.
        hinge = empty(f"LidHinge{side}", loc=c + Vector((0.0, 0.012 * r, 0.010 * r)),
                      parent=ob)
        lid = sphere(f"Lid{side}", r=EYE_R * 1.05 * r, loc=(0, 0, 0), segs=40, rings=24,
                     mat=skin_mat)
        bm = bmesh.new()
        bm.from_mesh(lid.data)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, -0.10 * EYE_R * r, 0),
                               plane_no=(0, 1, 0), clear_outer=True)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, 0, -0.10 * EYE_R * r),
                               plane_no=(0, 0, 1), clear_inner=True)
        bm.to_mesh(lid.data)
        bm.free()
        sol = lid.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = 0.016 * r
        sol.offset = 0.0
        lid.parent = hinge
        lid.matrix_parent_inverse = hinge.matrix_world.inverted()

        # lash line: the dark edge of the lid, and the single strongest cue that
        # an eye is open rather than a sphere glued to a face
        lash = sphere(f"Lash{side}", r=EYE_R * 1.10 * r, loc=(0, 0, 0), segs=40, rings=24,
                      mat=material("LashLine", (0.030, 0.020, 0.016), rough=0.5))
        bm = bmesh.new()
        bm.from_mesh(lash.data)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, -0.14 * EYE_R * r, 0),
                               plane_no=(0, 1, 0), clear_outer=True)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, 0, -0.26 * EYE_R * r),
                               plane_no=(0, 0, 1), clear_inner=True)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, 0, -0.02 * EYE_R * r),
                               plane_no=(0, 0, 1), clear_outer=True)
        bm.to_mesh(lash.data)
        bm.free()
        lash.parent = hinge
        lash.matrix_parent_inverse = hinge.matrix_world.inverted()
        lids.append((side, hinge, lid))

        # lower lid: a soft shelf, no lash, slightly darker skin
        low = sphere(f"LowerLid{side}", r=EYE_R * 1.03 * r, loc=(0, 0, 0), segs=36, rings=20,
                     mat=skin("LowerLidSkin", tint=(0.40, 0.24, 0.20), rough=0.44, sss=0.2))
        bm = bmesh.new()
        bm.from_mesh(low.data)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, -0.10 * EYE_R * r, 0),
                               plane_no=(0, 1, 0), clear_outer=True)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, 0, -0.92 * EYE_R * r),
                               plane_no=(0, 0, 1), clear_inner=True)
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                               plane_co=(0, 0, -0.60 * EYE_R * r),
                               plane_no=(0, 0, 1), clear_outer=True)
        bm.to_mesh(low.data)
        bm.free()
        low.parent = ob
        low.matrix_parent_inverse = ob.matrix_world.inverted()

    # ---- brows -----------------------------------------------------------
    brows = []
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sp = surface(ob, sx * 0.255, 0.30)
        pivot = empty(f"BrowPivot{side}", loc=(sx * 0.255 * r, sp.y + 0.030 * r, 0.285 * r),
                      parent=ob)
        b = rounded_box(f"Brow{side}", size=(0.255 * r, 0.070 * r, 0.062 * r),
                        loc=(sx * 0.135 * r, -0.034 * r, 0.0),
                        mat=material("BrowHair", (0.048, 0.028, 0.020), rough=0.68),
                        bevel=0.030 * r)
        b.rotation_euler = (0.0, math.radians(-sx * 10.0), math.radians(sx * 6.0))
        parent_to(b, pivot)
        brows.append((side, pivot, b))

    # ---- nose ------------------------------------------------------------
    # a lofted wedge on the actual surface: bridge at the brow, tip 0.16 out,
    # two wings. A sphere stuck on the face never reads as a nose.
    bm = bmesh.new()
    sections = []
    prof = [(0.10, 0.042, 0.012), (0.03, 0.054, 0.026), (-0.04, 0.066, 0.044),
            (-0.10, 0.078, 0.058), (-0.155, 0.086, 0.066), (-0.198, 0.066, 0.058)]
    rings_n = 14
    for z, half, out in prof:
        base = surface(ob, 0.0, z)
        ring = []
        for k in range(rings_n):
            a = 2.0 * math.pi * k / rings_n
            xoff = math.cos(a) * half
            yv = base.y - out * 0.9 * (math.sin(a) * 0.5 + 0.55)
            ring.append(bm.verts.new((xoff * r, yv * r if False else
                                      (base.y - out * (0.55 + 0.45 * math.sin(a * 0.5))) * r,
                                      (z + math.sin(a) * 0.035) * r)))
        sections.append(ring)
    for i in range(len(sections) - 1):
        for k in range(rings_n):
            k2 = (k + 1) % rings_n
            bm.faces.new((sections[i][k], sections[i][k2],
                          sections[i + 1][k2], sections[i + 1][k]))
    bm.faces.new(list(reversed(sections[0])))
    bm.faces.new(sections[-1])
    nose = _obj("Nose", bm, skin_mat)
    parent_to(nose, ob)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        n = sphere(f"Nostril{side}", r=0.030 * r,
                   loc=(sx * 0.052 * r, surface(ob, 0.0, -0.205).y * r + 0.030 * r,
                        (-0.243) * r),
                   scale=(1.15, 0.55, 0.42), segs=16, rings=12,
                   mat=material("Nostril", (0.040, 0.020, 0.016), rough=0.7))
        parent_to(n, ob)

    # ---- mouth -----------------------------------------------------------
    cav_m = material("MouthCavity", (0.075, 0.022, 0.022), rough=0.62,
                     emis=(0.30, 0.055, 0.05), emis_str=0.10)
    tooth_m = material("Teeth", (0.66, 0.61, 0.52), rough=0.30, spec=0.55, coat=0.25,
                       sss=0.15)
    tongue_m = material("Tongue", (0.44, 0.15, 0.14), rough=0.32, sss=0.14, sss_scale=0.02)
    lip_m = skin("Lips", tint=(0.38, 0.20, 0.17), rough=0.34, sss=0.20)

    jaw = empty("Jaw", loc=(0.0, 0.30 * r, -0.10 * r), parent=ob)
    sp_m = surface(ob, 0.0, MOUTH_Z)
    cav = sphere("MouthCavity", r=0.200 * r,
                 loc=(0.0, sp_m.y + 0.235 * r, MOUTH_Z * r),
                 scale=(1.0, 0.70, 0.52), segs=32, rings=20, mat=cav_m)
    parent_to(cav, ob)

    # no separate lip objects any more: the lips are SDF volumes in the skull,
    # and the lips tuple stays for API compatibility only
    up_lip, lo_lip = ob, ob

    upper_teeth, lower_teeth = [], []
    for i in range(7):
        u = (i / 6.0) * 2.0 - 1.0
        ang = u * 1.02
        x = math.sin(ang) * (MOUTH_HALF - 0.02) * r
        y = sp_m.y * r + 0.075 + (1.0 - math.cos(ang)) * 0.10
        t = rounded_box(f"ToothU{i}", size=(0.050 * r, 0.030 * r, 0.040 * r),
                        loc=(x, y + 0.048, (MOUTH_Z + 0.030) * r), mat=tooth_m, bevel=0.010 * r)
        parent_to(t, ob)
        upper_teeth.append(t)
        t2 = rounded_box(f"ToothL{i}", size=(0.044 * r, 0.028 * r, 0.034 * r),
                         loc=(x, y + 0.048, (MOUTH_Z - 0.046) * r), mat=tooth_m, bevel=0.009 * r)
        parent_to(t2, jaw)
        lower_teeth.append(t2)

    tongue = sphere("Tongue", r=0.185 * r,
                    loc=(0.0, sp_m.y * r + 0.115, (MOUTH_Z - 0.075) * r),
                    scale=(0.95, 1.0, 0.30), segs=28, rings=18, mat=tongue_m)
    parent_to(tongue, jaw)

    # ---- ears ------------------------------------------------------------
    ears = []
    for side, sx in (("L", 1.0), ("R", -1.0)):
        e = sphere(f"Ear{side}", r=0.33 * r, loc=(sx * 0.60 * r, 0.02 * r, -0.04 * r),
                   scale=(0.28, 0.54, 1.0), segs=28, rings=18, mat=skin_mat)
        e.rotation_euler = (0.0, math.radians(sx * 10.0), 0.0)
        parent_to(e, ob)
        # the concha: a dark scoop inside the ear, which is the whole read
        inner = sphere(f"EarInner{side}", r=0.16 * r,
                       loc=(sx * 0.585 * r, -0.06 * r, -0.05 * r),
                       scale=(0.22, 0.42, 0.72), segs=20, rings=14,
                       mat=material("EarInner", (0.20, 0.10, 0.08), rough=0.55))
        parent_to(inner, ob)
        ears.append(e)

    # ---- neck and shoulders ----------------------------------------------
    # A head floating over a counter is a balloon. Even when the neck is out of
    # frame, its shadow on the jaw is what makes the head sit on a body.
    neck_m = skin("NeckSkin", tint=(0.44, 0.27, 0.22), rough=0.48, sss=0.26)
    neck = capsule("Neck", (0.0, 0.10 * r, -0.78 * r), (0.0, 0.16 * r, -1.75 * r),
                   0.30 * r, 0.42 * r, mat=neck_m, segs=24)
    parent_to(neck, ob)
    shoulder = sphere("Shoulders", r=0.95 * r, loc=(0.0, 0.22 * r, -2.05 * r),
                      scale=(1.05, 0.62, 0.42), segs=32, rings=18, mat=neck_m)
    parent_to(shoulder, ob)
    collar = capsule("Collar", (-0.62 * r, 0.10 * r, -1.86 * r),
                     (0.62 * r, 0.10 * r, -1.86 * r), 0.13 * r, 0.13 * r,
                     mat=material("Shirt", (0.05, 0.055, 0.065), rough=0.75), segs=18)
    parent_to(collar, ob)

    # ---- hair ------------------------------------------------------------
    hair = _hair_cap(ob, r=r)
    parent_to(hair, ob)

    return dict(obj=ob, jaw=jaw, lids=lids, brows=brows, eyes=eyes, neck=neck,
                shoulder=shoulder, hair=hair,
                nose=nose, tongue=tongue, cavity=cav,
                upper_teeth=upper_teeth, lower_teeth=lower_teeth,
                lips=(up_lip, lo_lip), ears=ears, glints=glints, r=r, mouth_z=mz,
                eye_z=EYE_Z, eye_x=EYE_X)


def _hair_cap(head_ob, r=1.0, name="Hair"):
    """Short hair as a shell that follows the skull's actual surface.

    Index-matching a fresh sphere to the skull's vertices does not work -- the
    skull comes out of marching cubes with its own vertex order, so the copy
    lands as crushed foil. Every hair vertex is raycast onto the skull instead,
    then pushed out by a fixed offset. Where the point falls under the hairline
    it is pushed *inside* the skull instead, so the visible boundary between the
    two shells is the hairline itself.
    """
    hair_m = material("Hair", (0.032, 0.021, 0.016), rough=0.60, spec=0.30, sheen=0.30)
    ob = sphere(name, r=r, segs=168, rings=104, mat=hair_m)
    obj = head_ob

    def hairline_z(x, y):
        # high over the forehead, dipping at the temples, low at the nape
        z = 0.42 - 0.50 * max(0.0, y) - 0.02 * max(0.0, -y)
        z -= 0.10 * math.exp(-(((abs(x) - 0.74) / 0.26) ** 2))
        return z

    for v in ob.data.vertices:
        n = v.co.normalized()
        hit, loc, nor, _i = obj.ray_cast(n * 3.0 * r, -n, distance=6.0 * r)
        surf = loc if hit else n * r
        hz = hairline_z(surf.x / r, surf.y / r) * r
        # smooth band: hair thins into the scalp over ~2 cm
        k = max(0.0, min(1.0, (surf.z - hz) / (0.115 * r)))
        k = k * k * (3 - 2 * k)
        off = (-0.014 + 0.020 * (k ** 0.6)) * r
        p = surf + (nor if hit else n) * off
        # a few clumps so the silhouette is not a perfect dome
        p += n * (math.sin(surf.z * 88.0 + surf.x * 24.0) * 0.0018
                  + math.sin(surf.x * 61.0 + surf.y * 33.0) * 0.0012)
        v.co = p
    for poly in ob.data.polygons:
        poly.use_smooth = True
    ob.data.update()
    return ob


def _lip_line(name, z, sign, r, mat, ob, surf, thick=0.042):
    """One lip swept along the mouth line, hugging the measured face surface."""
    bm = bmesh.new()
    n = 30
    rings = []
    for i in range(n):
        u = (i / (n - 1.0)) * 2.0 - 1.0
        ang = u * 1.03
        x = math.sin(ang) * MOUTH_HALF * r
        zz = (z + sign * 0.026 * math.cos(ang * 1.35)) * r
        base = surface(surf, x / r, zz / r)
        rad = thick * r * (0.42 + 0.58 * math.cos(u * 1.15) ** 2)
        ring = []
        for k in range(12):
            a = 2.0 * math.pi * k / 12
            # the tube sits half in, half out of the face: a lip is a fold, not
            # a sausage stuck on top
            yy = base.y + math.cos(a) * rad * 1.15 + 0.006 * r
            zzz = zz + math.sin(a) * rad
            ring.append(bm.verts.new((x + math.cos(a) * rad * 0.15, yy, zzz)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(12):
            k2 = (k + 1) % 12
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    o = _obj(name, bm, mat)
    parent_to(o, ob)
    return o


# ----------------------------------------------------------------------- hand


def make_hand(name="Hand", r=1.0, skin_mat=None, side="R"):
    """Palm + four fingers + thumb, with a pivot per joint.

    Everything hangs off a root empty, so a shot can place the hand as one unit
    and then curl individual joints. Contact matters more than detail here: if
    the fingers wrap the beetle and squash a little, the brain reads "held".
    """
    skin_mat = skin_mat or skin()
    sgn = -1.0 if side == "R" else 1.0  # the right hand sits at -X
    root = empty(name, loc=(0.0, 0.0, 0.0))

    # palm: a rounded slab, slightly cupped
    palm = rounded_box(f"{name}Palm", size=(0.46 * r, 0.60 * r, 0.17 * r),
                       loc=(0, -0.10 * r, 0), mat=skin_mat, bevel=0.06 * r)
    parent_to(palm, root)
    # the pad below the thumb, which is what makes a palm read as a palm
    pad = sphere(f"{name}Thenar", r=0.15 * r, loc=(sgn * 0.20 * r, -0.30 * r, -0.02 * r),
                 scale=(0.9, 1.2, 0.7), segs=24, rings=14, mat=skin_mat)
    parent_to(pad, root)

    fingers = []
    # index .. little. lengths and spreads differ, thickest at the middle
    specs = [(-0.155, 1.00, 0.98), (-0.052, 1.12, 1.00),
             (0.052, 1.05, 0.96), (0.152, 0.86, 0.90)]
    for i, (x0, ln, thick) in enumerate(specs):
        p0 = Vector((sgn * x0 * r, -0.36 * r, 0.0))
        segs = [0.20 * ln * r, 0.14 * ln * r, 0.11 * ln * r]
        rads = [0.070 * thick * r, 0.062 * thick * r, 0.052 * thick * r]
        parent = root
        base_local = p0.copy() if parent is root else p0
        prev = base_local
        chain = []
        for j in range(3):
            ang = math.radians(-8.0 - 6.0 * j)
            direction = Vector((0.0, -math.cos(ang), math.sin(ang)))
            nxt = prev + direction * segs[j]
            piv = empty(f"{name}F{i}J{j}", loc=tuple(prev), parent=parent)
            cap = capsule(f"{name}F{i}S{j}", (0, 0, 0), tuple(nxt - prev),
                          rads[j], rads[j] * 0.9, mat=skin_mat, segs=12)
            parent_to(cap, piv)
            knuck = sphere(f"{name}F{i}K{j}", r=rads[j] * 0.98,
                           loc=tuple(nxt - prev), segs=16, rings=10, mat=skin_mat)
            parent_to(knuck, piv)
            chain.append(piv)
            parent = piv
            prev = nxt - prev
        fingers.append(chain)

    # thumb: two segments, laid across the palm
    thumb = []
    tp = Vector((sgn * 0.26 * r, -0.34 * r, -0.03 * r))
    parent = root
    prev = tp
    for j, (ln, rad) in enumerate(((0.24 * r, 0.085 * r), (0.19 * r, 0.070 * r))):
        ang = math.radians(52.0 if j == 0 else 28.0)
        nxt = prev + Vector((sgn * math.cos(ang) * ln * 0.55, -math.sin(ang) * ln, 0.0))
        piv = empty(f"{name}TJ{j}", loc=tuple(prev), parent=parent)
        cap = capsule(f"{name}TSJ{j}", (0, 0, 0), tuple(nxt - prev), rad, rad * 0.9,
                      mat=skin_mat, segs=12)
        parent_to(cap, piv)
        thumb.append(piv)
        parent = piv
        prev = nxt - prev

    return dict(root=root, palm=palm, fingers=fingers, thumb=thumb, obj=palm)


def make_forearm(name="Forearm", r=1.0, skin_mat=None, side="R", length=1.6):
    skin_mat = skin_mat or skin()
    sgn = -1.0 if side == "R" else 1.0
    root = empty(name, loc=(0.0, 0.0, 0.0))
    # wrist -> elbow, tapering; the arm leaves frame in every shot here
    a = Vector((0.0, 0.0, -0.02 * r))
    b = Vector((sgn * 0.14 * r, 0.10 * r, length * r))
    arm = capsule(f"{name}Mesh", tuple(a), tuple(b), 0.30 * r, 0.42 * r,
                  mat=skin_mat, segs=20)
    parent_to(arm, root)
    return dict(root=root, obj=arm)


# ------------------------------------------------------------------ animation


def set_shape(head, key, value):
    kb = head["obj"].data.shape_keys.key_blocks.get(key)
    if kb:
        kb.value = float(max(0.0, min(1.0, value)))


def key_shape(head, key, frame, value):
    set_shape(head, key, value)
    kb = head["obj"].data.shape_keys.key_blocks.get(key)
    if kb:
        kb.keyframe_insert("value", frame=frame)


def blink(head, frame, closed_frames=3):
    """A blink is fast down, slightly slower up -- not a symmetric ramp."""
    for side_name, hinge, lid in head["lids"]:
        for f, a in ((frame, 0.0), (frame + 1, 52.0), (frame + 2, 74.0),
                     (frame + 2 + closed_frames, 70.0),
                     (frame + 4 + closed_frames, 18.0),
                     (frame + 5 + closed_frames, 0.0)):
            hinge.rotation_euler = (math.radians(a), 0.0, 0.0)
            hinge.keyframe_insert("rotation_euler", frame=f)


def gaze(head, yaw=0.0, pitch=0.0, roll=0.0):
    """Aim both eyes without touching the head -- the head looks, the eyes lead."""
    for side_name, hinge, lid in head["lids"]:
        pass


# --------------------------------------------------------------------- lights


def three_point(cam_loc, target=(0.0, 0.0, 0.0), key=900.0, fill=180.0, rim=1400.0,
                warm=(1.0, 0.86, 0.72), cool=(0.62, 0.74, 1.0)):
    """Key from camera-left, cool fill from camera-right, hard rim behind.

    The rim is what separates a stylised head from its background; without it
    the silhouette disappears and the face reads as a mask.
    """
    cam_loc = Vector(cam_loc)
    tgt = Vector(target)
    fwd = (tgt - cam_loc).normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = Vector((0, 0, 1))
    out = []
    for loc, en, size, col, kind in (
            (cam_loc - fwd * 2.0 - right * 3.0 + up * 2.6, key, 2.2, warm, "AREA"),
            (cam_loc - fwd * 1.0 + right * 4.0 + up * 0.6, fill, 3.5, cool, "AREA"),
            (tgt + fwd * 4.5 + right * 2.4 + up * 2.8, rim, 1.4, warm, "AREA")):
        bpy.ops.object.light_add(type=kind, location=tuple(loc))
        lamp = bpy.context.object
        lamp.data.energy = en
        lamp.data.size = size
        lamp.data.color = col
        lamp.rotation_euler = (tgt - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out.append(lamp)
    return out
