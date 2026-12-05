"""
Smooth-SDF Organic Sculpting & Watertight Precision Mesh Builders (`sculpt_sdf.py`)
===================================================================================
Eliminates "toy-like" intersecting CSG primitives via:
  - Polynomial C1 Smooth Union (`smin`) / Smooth Subtraction (`smax`)
  - Marching Cubes extraction with automatic volume/winding verification
  - Concentric-ring curved gear/condyle builders (zero single-vertex fan streaks)
  - Tapered multi-segment limb/spine tubes & surface-normal sensory micro-setae
"""
import math
import numpy as np
import trimesh
from skimage.measure import marching_cubes


def smin(a, b, k=0.12):
    """Polynomial smooth minimum (C1 continuous organic blend between SDF fields)."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k=0.08):
    """Smooth boolean subtraction / intersection helper."""
    return -smin(-a, -b, k)


def sdf_ellipsoid(X, Y, Z, center, radii):
    cx, cy, cz = center
    rx, ry, rz = radii
    q = np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 + ((Z - cz) / rz) ** 2 + 1e-12)
    return (q - 1.0) * min(rx, ry, rz)


def sdf_capsule(X, Y, Z, a, b, r_a, r_b=None):
    if r_b is None:
        r_b = r_a
    ax, ay, az = a
    bx, by, bz = b
    pax, pay, paz = X - ax, Y - ay, Z - az
    bax, bay, baz = bx - ax, by - ay, bz - az
    denom = bax * bax + bay * bay + baz * baz + 1e-12
    h = np.clip((pax * bax + pay * bay + paz * baz) / denom, 0.0, 1.0)
    dx = pax - bax * h
    dy = pay - bay * h
    dz = paz - baz * h
    r = r_a + (r_b - r_a) * h
    return np.sqrt(dx * dx + dy * dy + dz * dz + 1e-12) - r


def extract_watertight_sdf_mesh(sdf_grid, bounds_min, spacing, smooth_iters=4):
    """
    Runs Marching Cubes at level=0.0, translates to world coordinates, applies
    volume-preserving Taubin smoothing, and enforces outward normals (`volume > 0`).
    """
    verts, faces, _, _ = marching_cubes(sdf_grid, level=0.0, spacing=spacing)
    verts[:, 0] += bounds_min[0]
    verts[:, 1] += bounds_min[1]
    verts[:, 2] += bounds_min[2]
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    if smooth_iters > 0:
        trimesh.smoothing.filter_taubin(mesh, lamb=0.45, nu=-0.47, iterations=smooth_iters)
    trimesh.repair.fix_winding(mesh)
    trimesh.repair.fix_inversion(mesh)
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def sweep_tapered_tube(points, radii, radial_seg=24):
    """Sweeps a closed, outward-oriented tubular mesh along a 3D polyline."""
    pts = np.asarray(points, dtype=np.float64)
    rads = np.asarray(radii, dtype=np.float64)
    n = len(pts)
    tangents = np.zeros_like(pts)
    tangents[0] = pts[1] - pts[0]
    tangents[-1] = pts[-1] - pts[-2]
    if n > 2:
        tangents[1:-1] = pts[2:] - pts[:-2]
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True) + 1e-12

    up = np.array([0.0, 0.0, 1.0])
    if abs(np.dot(tangents[0], up)) > 0.92:
        up = np.array([1.0, 0.0, 0.0])
    normal = np.cross(tangents[0], up)
    normal /= np.linalg.norm(normal) + 1e-12

    verts = []
    for i in range(n):
        t = tangents[i]
        normal = normal - np.dot(normal, t) * t
        nl = np.linalg.norm(normal)
        if nl < 1e-8:
            normal = np.array([1.0, 0.0, 0.0])
        else:
            normal /= nl
        binorm = np.cross(t, normal)
        angles = np.linspace(0.0, 2.0 * math.pi, radial_seg, endpoint=False)
        ring = (
            pts[i][None, :]
            + rads[i] * (np.cos(angles)[:, None] * normal[None, :] + np.sin(angles)[:, None] * binorm[None, :])
        )
        verts.extend(ring)

    idx_start = len(verts)
    verts.append(pts[0])
    idx_end = len(verts)
    verts.append(pts[-1])

    faces = []
    for i in range(n - 1):
        b0 = i * radial_seg
        b1 = (i + 1) * radial_seg
        for j in range(radial_seg):
            jn = (j + 1) % radial_seg
            faces.append([b0 + j, b1 + j, b1 + jn])
            faces.append([b0 + j, b1 + jn, b0 + jn])

    for j in range(radial_seg):
        jn = (j + 1) % radial_seg
        faces.append([idx_start, jn, j])
        b_last = (n - 1) * radial_seg
        faces.append([idx_end, b_last + j, b_last + jn])

    m = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    trimesh.repair.fix_winding(m)
    trimesh.repair.fix_inversion(m)
    if m.volume < 0:
        m.invert()
    return m


def distribute_surface_setae(body_mesh, count=280, min_up_z=0.18, length_range=(0.11, 0.20), seed=42):
    """Samples outward surface points on a mesh and grows curved sensory micro-bristles."""
    rng = np.random.default_rng(seed)
    pts, face_idx = trimesh.sample.sample_surface(body_mesh, count * 3, seed=seed)
    norms = body_mesh.face_normals[face_idx]
    keep = norms[:, 2] > min_up_z
    pts = pts[keep][:count]
    norms = norms[keep][:count]

    bristles = []
    for p, nrm in zip(pts, norms):
        length = rng.uniform(length_range[0], length_range[1])
        bend = np.array([0.0, -0.35, 0.15])
        d1 = nrm + 0.25 * bend
        d1 /= np.linalg.norm(d1) + 1e-12
        d2 = nrm + 0.65 * bend
        d2 /= np.linalg.norm(d2) + 1e-12
        curve_pts = [
            p - nrm * 0.015,
            p + d1 * (length * 0.45),
            p + d2 * length,
        ]
        bristles.append(sweep_tapered_tube(curve_pts, [0.011, 0.0065, 0.0018], radial_seg=6))

    return trimesh.util.concatenate(bristles) if bristles else trimesh.Trimesh()
