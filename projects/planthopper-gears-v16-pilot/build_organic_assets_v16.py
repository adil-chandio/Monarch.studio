#!/usr/bin/env python3
"""
Monarch V16.0 — Smooth-SDF & Anatomical Bio-Sculpt Generator
Builds organic, zero-primitive 3D meshes for Issus coleoptratus (4mm nymph)
and its internal 380-um trochanteral gear mechanism (Burrows & Sutton, Science 2013).
Outputs meshes to /tmp/v16_pilot_build/meshes/
"""
import os
import math
import time
import numpy as np
from skimage.measure import marching_cubes
from scipy.ndimage import gaussian_filter
import trimesh

OUT_DIR = "/tmp/v16_pilot_build/meshes"
os.makedirs(OUT_DIR, exist_ok=True)


def smin(a, b, k=0.08):
    """Polynomial smooth minimum (Inigo Quilez) — fuses SDFs with organic fillet radius k."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * h * k * (1.0 / 6.0)


def smax(a, b, k=0.05):
    return -smin(-a, -b, k)


def sd_capsule(px, py, pz, a, b, r_a, r_b=None):
    """Tapered capsule SDF from 3D point a to b with radii r_a -> r_b."""
    if r_b is None:
        r_b = r_a
    ax, ay, az = a
    bx, by, bz = b
    pax, pay, paz = px - ax, py - ay, pz - az
    bax, bay, baz = bx - ax, by - ay, bz - az
    b2 = bax * bax + bay * bay + baz * baz + 1e-12
    h = np.clip((pax * bax + pay * bay + paz * baz) / b2, 0.0, 1.0)
    dx = pax - bax * h
    dy = pay - bay * h
    dz = paz - baz * h
    r = r_a + (r_b - r_a) * h
    return np.sqrt(dx * dx + dy * dy + dz * dz) - r


def sd_ellipsoid(px, py, pz, center, radii):
    cx, cy, cz = center
    rx, ry, rz = radii
    qx = (px - cx) / rx
    qy = (py - cy) / ry
    qz = (pz - cz) / rz
    k0 = np.sqrt(qx * qx + qy * qy + qz * qz + 1e-12)
    k1 = np.sqrt((qx / rx) ** 2 + (qy / ry) ** 2 + (qz / rz) ** 2 + 1e-12)
    return k0 * (k0 - 1.0) / k1


def extract_smooth_mesh(sdf_grid, origin, spacing, smooth_iters=6):
    verts, faces, normals, _ = marching_cubes(sdf_grid, level=0.0, spacing=spacing)
    verts += np.array(origin, dtype=np.float64)
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    if smooth_iters > 0:
        trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=smooth_iters)
    mesh.fix_normals()
    return mesh


def build_nymph_body_and_parts():
    """
    Sculpts a 4.2 mm Issus coleoptratus nymph (scaled in scene units: 1 unit = 1 mm,
    so body spans ~4.2 units along Y: head at +Y, caudal tip at -Y, dorsal at +Z).
    """
    t0 = time.time()
    # Grid bounds in mm: X in [-1.45, 1.45], Y in [-2.65, 2.25], Z in [-0.85, 1.55]
    nx, ny, nz = 136, 216, 112
    xmin, xmax = -1.45, 1.45
    ymin, ymax = -2.65, 2.25
    zmin, zmax = -0.85, 1.55
    xs = np.linspace(xmin, xmax, nx, dtype=np.float32)
    ys = np.linspace(ymin, ymax, ny, dtype=np.float32)
    zs = np.linspace(zmin, zmax, nz, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")

    # 1. Head capsule & broad carinate planthopper frons/vertex (shovel-like Issus crown, NO CONE!)
    d_head = sd_ellipsoid(X, Y, Z, (0.0, 1.32, 0.24), (0.68, 0.56, 0.46))
    # Forward-angled paraboloid frons/rostrum plate (characteristic flat-fronted Issus face)
    d_frons = sd_capsule(X, Y, Z, (0.0, 1.28, 0.24), (0.0, 1.82, 0.06), 0.44, 0.24)
    # Ventral clypeus/labrum tucking backward toward mouthparts
    d_clypeus = sd_capsule(X, Y, Z, (0.0, 1.50, 0.02), (0.0, 0.95, -0.34), 0.28, 0.14)
    sdf = smin(d_head, d_frons, k=0.18)
    sdf = smin(sdf, d_clypeus, k=0.14)

    # Subtle dorsal median + lateral carinae (ridges on frons/vertex)
    carina_mask = np.exp(-((Y - 1.45) / 0.45) ** 2) * np.exp(-((Z - 0.35) / 0.35) ** 2)
    lateral_keel = np.exp(-((np.abs(X) - 0.34) / 0.055) ** 2) + 0.7 * np.exp(-(X / 0.045) ** 2)
    sdf -= 0.028 * carina_mask * lateral_keel

    # 2. Pronotum (shield collar behind eyes) & Mesonotum + Wing-pad buds (nymphal hemelytra pads!)
    d_pronotum = sd_ellipsoid(X, Y, Z, (0.0, 0.78, 0.36), (0.82, 0.46, 0.48))
    d_mesonotum = sd_ellipsoid(X, Y, Z, (0.0, 0.18, 0.40), (0.96, 0.68, 0.54))
    sdf = smin(sdf, d_pronotum, k=0.14)
    sdf = smin(sdf, d_mesonotum, k=0.15)

    # Nymphal lateral wing-pad lobes sweeping down-back on left & right
    for sgn in (-1.0, 1.0):
        d_wpad = sd_capsule(
            X, Y, Z,
            (sgn * 0.62, 0.42, 0.34),
            (sgn * 0.88, -0.58, 0.08),
            0.34, 0.21
        )
        sdf = smin(sdf, d_wpad, k=0.12)

    # 3. Broad segmented planthopper abdomen tapering to caudal apex + overlapping tergite plates
    d_abd1 = sd_ellipsoid(X, Y, Z, (0.0, -0.68, 0.28), (0.92, 0.85, 0.52))
    d_abd2 = sd_capsule(X, Y, Z, (0.0, -0.75, 0.24), (0.0, -2.08, 0.12), 0.74, 0.19)
    d_abd = smin(d_abd1, d_abd2, k=0.20)

    # Carve subtle dorsal-lateral abdominal tergite segmentation rings!
    abd_zone = np.clip((0.05 - Y) / 0.4, 0.0, 1.0) * np.clip((Y + 2.05) / 0.3, 0.0, 1.0)
    tergite_wave = np.sin((Y + 0.2) * (2.0 * math.pi / 0.31))
    # Sawtooth-like overlapping plate profile
    tergite_disp = 0.024 * abd_zone * (tergite_wave + 0.35 * np.sin(2.0 * (Y + 0.2) * (2.0 * math.pi / 0.31)))
    d_abd -= tergite_disp

    # Pronotal-mesonotal suture crease
    suture1 = 0.022 * np.exp(-((Y - 0.52) / 0.045) ** 2) * np.clip((Z + 0.1) / 0.4, 0.0, 1.0)
    suture2 = 0.020 * np.exp(-((Y - 1.04) / 0.045) ** 2) * np.clip((Z + 0.1) / 0.4, 0.0, 1.0)
    sdf = smin(sdf, d_abd, k=0.14) + suture1 + suture2

    # Ventral sternite flattening & coxal cavities (keep Z > -0.32)
    d_ventral_cut = -(Z + 0.32 - 0.07 * np.cos(X * 1.3))
    sdf = smax(sdf, d_ventral_cut, k=0.12)

    # 4. Smooth raised sclerotized ocular collar around each bulging compound eye (NO jagged boolean cut!)
    eye_centers = [(-0.62, 1.18, 0.33), (0.62, 1.18, 0.33)]
    for ecx, ecy, ecz in eye_centers:
        d_collar = sd_ellipsoid(X, Y, Z, (ecx * 0.90, ecy, ecz), (0.30, 0.35, 0.29))
        sdf = smin(sdf, d_collar, k=0.09)

    spacing = ((xmax - xmin) / (nx - 1), (ymax - ymin) / (ny - 1), (zmax - zmin) / (nz - 1))
    body_mesh = extract_smooth_mesh(sdf, (xmin, ymin, zmin), spacing, smooth_iters=9)
    body_mesh.export(f"{OUT_DIR}/nymph_body_v16.ply")

    # 5. High-resolution bulbous compound eyes (fit snugly inside the sculpted ocular sockets)
    eyes = []
    for sgn, (ecx, ecy, ecz) in zip((-1.0, 1.0), eye_centers):
        sph = trimesh.creation.icosphere(subdivisions=4, radius=1.0)
        v = sph.vertices.copy()
        # Slightly kidney/bean-shaped arthropod compound eye oriented along head contour
        v[:, 0] *= 0.255
        v[:, 1] *= 0.305
        v[:, 2] *= 0.248
        # Slight flatten on medial side, bulge on lateral side
        ang = sgn * -0.22
        ca, sa = math.cos(ang), math.sin(ang)
        vx = v[:, 0] * ca - v[:, 1] * sa
        vy = v[:, 0] * sa + v[:, 1] * ca
        v[:, 0], v[:, 1] = vx + ecx * 0.99, vy + ecy
        v[:, 2] += ecz
        sph.vertices = v
        sph.fix_normals()
        eyes.append(sph)
    eye_mesh = trimesh.util.concatenate(eyes)
    eye_mesh.export(f"{OUT_DIR}/nymph_eyes_v16.ply")

    # 6. Aristate planthopper antennae (bulbous pedicel + fine sensory arista bristle below eye!)
    ant_parts = []
    for sgn in (-1.0, 1.0):
        ped = trimesh.creation.icosphere(subdivisions=3, radius=0.085)
        ped.vertices[:, 0] *= 1.35
        ped.vertices += np.array([sgn * 0.64, 1.34, 0.08])
        ant_parts.append(ped)
        # Fine curved arista bristle
        t = np.linspace(0.0, 1.0, 18)
        pts = np.stack([
            sgn * (0.68 + 0.42 * t),
            1.36 + 0.28 * t - 0.08 * t * t,
            0.08 - 0.04 * t + 0.09 * np.sin(t * 2.2)
        ], axis=1)
        rads = 0.018 * (1.0 - 0.78 * t)
        ant_parts.append(sweep_tapered_tube(pts, rads, radial_seg=10))

    # 7. Characteristic Issus coleoptratus nymph caudal wax tuft (fan of fine curved filaments at tail!)
    for i in range(13):
        u = (i / 12.0) * 2.0 - 1.0
        t = np.linspace(0.0, 1.0, 20)
        pts = np.stack([
            u * (0.11 + 0.42 * (t ** 1.25)),
            -2.02 - 0.78 * t,
            0.13 + (0.26 - 0.10 * abs(u)) * (t ** 1.35) + 0.04 * np.sin(t * 4.0 + i)
        ], axis=1)
        rads = 0.024 * (1.0 - 0.72 * t)
        ant_parts.append(sweep_tapered_tube(pts, rads, radial_seg=8))

    wax_and_ant = trimesh.util.concatenate([p for p in ant_parts if p is not None])
    # Export antennae and wax separately so Blender gives wax pearlescent white SSS!
    ant_only = trimesh.util.concatenate(ant_parts[:4])
    wax_only = trimesh.util.concatenate(ant_parts[4:])
    ant_only.export(f"{OUT_DIR}/nymph_antennae_v16.ply")
    wax_only.export(f"{OUT_DIR}/nymph_wax_tuft_v16.ply")

    # 8. Articulated Organic Legs: Fore, Mid, and Spined Hind Jumping Legs (separate left/right hind legs for animation!)
    build_arthropod_leg_pair("fore", hip=(0.36, 0.92, -0.18), knee=(0.98, 1.28, 0.05), ankle=(1.22, 1.56, -0.44), foot=(1.38, 1.74, -0.48), r_fem=0.115, spines=False)
    build_arthropod_leg_pair("mid",  hip=(0.44, 0.28, -0.20), knee=(1.18, 0.34, 0.06), ankle=(1.42, 0.20, -0.45), foot=(1.58, 0.16, -0.48), r_fem=0.125, spines=False)
    # Hind legs built around local origin (0,0,0 = trochanter pivot!) so Blender can rotate them cleanly during jump & yaw spin!
    build_hind_jumping_leg("L", sgn=-1.0)
    build_hind_jumping_leg("R", sgn=+1.0)

    print(f"[V16 Sculpt] Nymph anatomy built in {time.time()-t0:.2f}s | Body tris: {len(body_mesh.faces):,}")
    build_nymph_setae(body_mesh, eye_centers)


def build_nymph_setae(body_mesh, eye_centers):
    """Deterministic golden sensory setae (micro-hairs) along carinae, pronotum, and tergites, avoiding eyes."""
    rng = np.random.default_rng(2013)
    pts, face_idx = trimesh.sample.sample_surface(body_mesh, 420, seed=2013)
    nrms = body_mesh.face_normals[face_idx]
    hairs = []
    for p, n in zip(pts, nrms):
        # Skip ventral belly and skip close to compound eyes
        if p[2] < -0.10:
            continue
        near_eye = any(np.linalg.norm(p - np.array(ec)) < 0.44 for ec in eye_centers)
        if near_eye:
            continue
        length = rng.uniform(0.075, 0.145)
        t = np.linspace(0.0, 1.0, 5)
        # Sweep slightly backward (-Y) along body flow like real arthropod setae
        bend = np.array([0.0, -0.45 * length, -0.12 * length])
        curve = p[None, :] + n[None, :] * (length * t[:, None]) + bend[None, :] * (t ** 1.8)[:, None]
        rads = np.linspace(0.0085, 0.0015, 5)
        hairs.append(sweep_tapered_tube(curve, rads, radial_seg=5))
    if hairs:
        setae_mesh = trimesh.util.concatenate(hairs)
        setae_mesh.export(f"{OUT_DIR}/nymph_setae_v16.ply")
        print(f"[V16 Sculpt] Generated {len(hairs)} sensory micro-setae bristles.")


def sweep_tapered_tube(pts, radii, radial_seg=14, ridge_amp=0.0):
    """Sweeps a smooth organic cross-section along 3D curve pts with hemispherical caps."""
    n = len(pts)
    tangents = np.zeros_like(pts)
    tangents[1:-1] = pts[2:] - pts[:-2]
    tangents[0] = pts[1] - pts[0]
    tangents[-1] = pts[-1] - pts[-2]
    tangents /= (np.linalg.norm(tangents, axis=1, keepdims=True) + 1e-12)

    # Parallel-transport frame
    up = np.array([0.0, 0.0, 1.0])
    if abs(np.dot(tangents[0], up)) > 0.92:
        up = np.array([1.0, 0.0, 0.0])
    nrm = np.cross(tangents[0], up)
    nrm /= np.linalg.norm(nrm)

    verts = []
    thetas = np.linspace(0.0, 2.0 * math.pi, radial_seg, endpoint=False)
    for i in range(n):
        t_vec = tangents[i]
        nrm = nrm - np.dot(nrm, t_vec) * t_vec
        nl = np.linalg.norm(nrm)
        if nl < 1e-8:
            nrm = np.array([1.0, 0.0, 0.0])
        else:
            nrm /= nl
        binrm = np.cross(t_vec, nrm)
        r = radii[i]
        for th in thetas:
            # Subtle carinate longitudinal chitin fluting if ridge_amp > 0
            rr = r * (1.0 + ridge_amp * math.cos(4.0 * th))
            p = pts[i] + rr * (math.cos(th) * nrm + math.sin(th) * binrm)
            verts.append(p)

    # Add end cap centers
    start_idx = len(verts)
    verts.append(pts[0] - tangents[0] * radii[0] * 0.45)
    end_idx = len(verts)
    verts.append(pts[-1] + tangents[-1] * radii[-1] * 0.45)

    faces = []
    for i in range(n - 1):
        base0 = i * radial_seg
        base1 = (i + 1) * radial_seg
        for j in range(radial_seg):
            jn = (j + 1) % radial_seg
            faces.append([base0 + j, base1 + j, base1 + jn])
            faces.append([base0 + j, base1 + jn, base0 + jn])
    for j in range(radial_seg):
        jn = (j + 1) % radial_seg
        faces.append([start_idx, jn, j])
        faces.append([end_idx, (n - 1) * radial_seg + j, (n - 1) * radial_seg + jn])

    m = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    m.fix_normals()
    return m


def build_arthropod_leg_pair(name, hip, knee, ankle, foot, r_fem=0.12, spines=False):
    parts = []
    for sgn in (-1.0, 1.0):
        h = np.array([sgn * hip[0], hip[1], hip[2]])
        k = np.array([sgn * knee[0], knee[1], knee[2]])
        a = np.array([sgn * ankle[0], ankle[1], ankle[2]])
        f = np.array([sgn * foot[0], foot[1], foot[2]])

        # Coxa-trochanter bulb
        coxa_pts = np.linspace(h * np.array([0.75, 1.0, 1.0]), h, 8)
        parts.append(sweep_tapered_tube(coxa_pts, np.linspace(r_fem * 1.15, r_fem * 0.92, 8), radial_seg=14))

        # Sculpted femur (muscular bulge in middle, tapered at ends, fluted chitin ridges)
        u = np.linspace(0.0, 1.0, 18)
        fem_pts = (1.0 - u)[:, None] * h + u[:, None] * k
        fem_pts[:, 2] += 0.04 * np.sin(u * math.pi)
        fem_r = r_fem * (0.72 + 0.52 * np.sin(u * math.pi) ** 0.8)
        parts.append(sweep_tapered_tube(fem_pts, fem_r, radial_seg=16, ridge_amp=0.07))

        # Knee joint condyle bulb
        k_sph = trimesh.creation.icosphere(subdivisions=2, radius=r_fem * 0.82)
        k_sph.vertices += k
        parts.append(k_sph)

        # Slender fluted tibia
        tib_pts = (1.0 - u)[:, None] * k + u[:, None] * a
        tib_r = r_fem * np.linspace(0.66, 0.42, 18)
        parts.append(sweep_tapered_tube(tib_pts, tib_r, radial_seg=14, ridge_amp=0.08))

        # 3-segmented tarsus + paired curved claws + arolium pad
        tar_pts = np.linspace(a, f, 12)
        tar_r = r_fem * (0.38 - 0.12 * np.linspace(0, 1, 12) + 0.04 * np.sin(np.linspace(0, 3 * math.pi, 12)))
        parts.append(sweep_tapered_tube(tar_pts, tar_r, radial_seg=12))
        for cs in (-1.0, 1.0):
            tc = np.linspace(0.0, 1.0, 10)
            dir_xy = f - a
            dir_xy /= (np.linalg.norm(dir_xy) + 1e-9)
            perp = np.array([-dir_xy[1], dir_xy[0], 0.0])
            c_pts = f[None, :] + dir_xy[None, :] * (0.14 * tc[:, None]) + perp[None, :] * (cs * 0.045 * tc[:, None]) + np.array([0, 0, -0.06])[None, :] * (tc ** 2)[:, None]
            parts.append(sweep_tapered_tube(c_pts, np.linspace(0.022, 0.004, 10), radial_seg=8))

    mesh = trimesh.util.concatenate(parts)
    mesh.export(f"{OUT_DIR}/nymph_legs_{name}_v16.ply")


def build_hind_jumping_leg(side, sgn):
    """
    Powerhouse metathoracic jumping leg centered at trochanter pivot (0,0,0),
    placed in scene at (sgn*0.26, -0.22, -0.22). Features muscular femur,
    diagnostic Issus tibial spines + crown of apical spurs, and tarsal claws!
    """
    parts = []
    u = np.linspace(0.0, 1.0, 22)
    # In cocked posture, femur angles forward-outward, tibia folds underneath ready to catapult!
    h = np.array([0.0, 0.0, 0.0])
    k = np.array([sgn * 0.92, 0.55, 0.22])
    a = np.array([sgn * 0.78, -0.82, -0.26])
    f = np.array([sgn * 0.88, -1.28, -0.28])

    # Trochanter-femur muscular base
    fem_pts = (1.0 - u)[:, None] * h + u[:, None] * k
    fem_pts[:, 2] += 0.06 * np.sin(u * math.pi)
    fem_r = 0.165 * (0.78 + 0.58 * np.sin(u * math.pi * 0.92) ** 0.75)
    parts.append(sweep_tapered_tube(fem_pts, fem_r, radial_seg=18, ridge_amp=0.06))

    # Sculpted femoro-tibial knee capsule
    k_cap = trimesh.creation.icosphere(subdivisions=3, radius=0.14)
    k_cap.vertices[:, 1] *= 1.25
    k_cap.vertices += k
    parts.append(k_cap)

    # Long hind tibia with lateral spines + apical crown of jumping spurs!
    tib_pts = (1.0 - u)[:, None] * k + u[:, None] * a
    tib_r = 0.088 * np.linspace(1.05, 0.68, 22)
    parts.append(sweep_tapered_tube(tib_pts, tib_r, radial_seg=16, ridge_amp=0.09))

    # Lateral tibial spines (characteristic of Issus coleoptratus!)
    for frac in (0.35, 0.55, 0.74, 0.88):
        idx = int(frac * 21)
        base_p = tib_pts[idx]
        ts = np.linspace(0.0, 1.0, 8)
        sp_dir = np.array([sgn * 0.14, -0.16, -0.05])
        sp_pts = base_p[None, :] + sp_dir[None, :] * ts[:, None]
        parts.append(sweep_tapered_tube(sp_pts, np.linspace(0.028, 0.004, 8), radial_seg=8))

    # Crown of 5 apical tibial spurs at ankle
    for j in range(5):
        ang = -0.8 + j * 0.4
        sp_dir = np.array([sgn * 0.08 * math.sin(ang), -0.17, -0.07 * math.cos(ang)])
        ts = np.linspace(0.0, 1.0, 8)
        parts.append(sweep_tapered_tube(a[None, :] + sp_dir[None, :] * ts[:, None], np.linspace(0.025, 0.004, 8), radial_seg=8))

    # Hind tarsomeres + claws
    tar_pts = np.linspace(a, f, 14)
    tar_r = 0.056 * (1.0 - 0.28 * np.linspace(0, 1, 14))
    parts.append(sweep_tapered_tube(tar_pts, tar_r, radial_seg=12))
    for cs in (-1.0, 1.0):
        tc = np.linspace(0.0, 1.0, 10)
        c_pts = f[None, :] + np.array([cs * 0.05, -0.16, -0.05])[None, :] * tc[:, None]
        parts.append(sweep_tapered_tube(c_pts, np.linspace(0.024, 0.004, 10), radial_seg=8))

    mesh = trimesh.util.concatenate(parts)
    mesh.export(f"{OUT_DIR}/nymph_hindleg_{side}_v16.ply")


def build_sem_trochanter_gears():
    """
    Sculpts the 3D curved trochanteral gear mechanism (Burrows & Sutton, Science 2013)
    for Shot S02 SEM micrograph cutaway.
    ZERO flat Pac-Man discs, ZERO clipped tubes:
      - Curved 3D trochanteral condyle sculpted continuously into the proximal femur shaft!
      - 11 asymmetric shark-fin cuticular teeth with curved root fillets carved along the
        medial condyle rim, with 3D transverse crown thickness!
      - Sculpted Coxa socket housings, striated myofibril muscle bundles, apodeme tendons,
        and metathoracic pleural-arch resilin spring!
    """
    t0 = time.time()
    R_pitch = 1.00          # Normalized pitch radius (1 unit = ~380 um gear radius)
    center_half_x = 0.965   # Slight interdigitation of teeth (root radius 0.90, tip radius 1.055)
    n_teeth = 11
    d_theta = math.radians(6.2)  # Angular pitch per tooth (~68 deg total strip = ~400 um arc!)

    for side, sgn in (("L", -1.0), ("R", +1.0)):
        # Build single continuous 3D trochanter condyle + gear sector + femur neck!
        # Parametric cylindrical-toroidal surface around local pivot (0,0,0) in X-Z plane (camera looks along +Y)
        n_ang = 360
        n_y = 44
        phis = np.linspace(0.0, 2.0 * math.pi, n_ang, endpoint=False)
        ys = np.linspace(-0.28, 0.28, n_y)

        # Medial tooth engagement zone:
        # Left gear engages on its RIGHT side (phi around 0.0 rad)
        # Right gear engages on its LEFT side (phi around pi rad)
        # Wait: to mesh cleanly without collision, Right gear phase is shifted by half a tooth pitch!
        verts = []
        for iy, yv in enumerate(ys):
            y_norm = yv / 0.28  # [-1, 1] across thickness
            # Crowned organic profile across Y (rounded biological condyle, not a flat extruded coin!)
            crown = math.sqrt(max(0.0, 1.0 - 0.55 * y_norm * y_norm))
            tooth_envelope_y = math.exp(- (y_norm / 0.72) ** 4)  # Teeth taper smoothly into the condyle walls!

            for ip, phi in enumerate(phis):
                # Map angle relative to medial engagement center
                if sgn < 0:
                    # Left trochanter: medial face at phi = 0
                    rel = ((phi + math.pi) % (2.0 * math.pi)) - math.pi
                    u_tooth = rel / d_theta
                else:
                    # Right trochanter: medial face at phi = pi, shifted by +0.5 pitch so teeth interleave!
                    rel = phi - math.pi
                    # Mirror sign so asymmetric driving faces oppose/lock properly during counter-rotation!
                    u_tooth = (-rel / d_theta) + 0.5

                # Base organic condyle radius (sculpted anatomical hub with subtle muscular fossa)
                r_base = (0.86 + 0.05 * math.cos(2.0 * rel - 0.5) + 0.03 * math.sin(3.0 * rel)) * (0.78 + 0.22 * crown)

                # Asymmetric Burrows & Sutton shark-fin tooth profile with curved stress-relief fillet!
                half_span = n_teeth * 0.5
                if abs(u_tooth) <= half_span + 0.6:
                    # Smooth window at ends of the 11-tooth strip
                    strip_env = 0.5 * (1.0 + math.cos(math.pi * max(0.0, (abs(u_tooth) - (half_span - 0.4)) / 1.0))) if abs(u_tooth) > (half_span - 0.4) else 1.0
                    frac = u_tooth - math.floor(u_tooth)  # [0, 1) within one tooth
                    # Asymmetric profile:
                    # [0.00 .. 0.14]: smooth concave stress-relief root fillet!
                    # [0.14 .. 0.72]: convex curved driving flank rising to rounded tip
                    # [0.72 .. 0.88]: steep locking flank dropping back into fillet
                    # [0.88 .. 1.00]: smooth root valley fillet
                    if frac < 0.14:
                        t_f = frac / 0.14
                        h_tooth = 0.04 * (1.0 - math.cos(t_f * math.pi * 0.5))
                    elif frac < 0.72:
                        t_f = (frac - 0.14) / 0.58
                        # Convex involute-like biological curve
                        h_tooth = 0.04 + 0.96 * math.sin(t_f * math.pi * 0.5) ** 0.82
                    elif frac < 0.88:
                        t_f = (frac - 0.72) / 0.16
                        # Steep locking face with rounded crest
                        h_tooth = 0.5 * (1.0 + math.cos(t_f * math.pi))
                    else:
                        h_tooth = 0.0

                    # In engaging zone, base condyle rim aligns cleanly to root circle 0.895
                    r_rim = 0.892 * (0.88 + 0.12 * crown)
                    r_base = r_base * (1.0 - strip_env) + r_rim * strip_env
                    r_total = r_base + strip_env * tooth_envelope_y * (0.168 * h_tooth)
                else:
                    r_total = r_base

                vx = r_total * math.cos(phi)
                vz = r_total * math.sin(phi)
                verts.append([vx, yv, vz])

        # Cap front and back of the condyle with smooth concentric organic rings (eliminates radial fan streaks!)
        faces = []
        for iy in range(n_y - 1):
            b0 = iy * n_ang
            b1 = (iy + 1) * n_ang
            for ip in range(n_ang):
                ipn = (ip + 1) % n_ang
                faces.append([b0 + ip, b0 + ipn, b1 + ipn])
                faces.append([b0 + ip, b1 + ipn, b1 + ip])

        n_cap_rings = 8
        for side_cap, rim_row, y_sign in (("front", 0, -1.0), ("back", n_y - 1, +1.0)):
            rim_pts = np.array(verts[rim_row * n_ang : (rim_row + 1) * n_ang])
            prev_ring_start = rim_row * n_ang
            for ir in range(1, n_cap_rings):
                frac_r = 1.0 - (ir / n_cap_rings)
                # Subtle concave central muscular fossa + smooth rounded dome shoulder
                dome_y = y_sign * (0.28 + 0.055 * math.sin((1.0 - frac_r) * math.pi) - 0.03 * ((1.0 - frac_r) ** 2))
                ring_start = len(verts)
                for ip in range(n_ang):
                    verts.append([rim_pts[ip, 0] * frac_r, dome_y, rim_pts[ip, 2] * frac_r])
                for ip in range(n_ang):
                    ipn = (ip + 1) % n_ang
                    if y_sign < 0:
                        faces.append([prev_ring_start + ip, ring_start + ipn, prev_ring_start + ipn])
                        faces.append([prev_ring_start + ip, ring_start + ip, ring_start + ipn])
                    else:
                        faces.append([prev_ring_start + ip, prev_ring_start + ipn, ring_start + ipn])
                        faces.append([prev_ring_start + ip, ring_start + ipn, ring_start + ip])
                prev_ring_start = ring_start

            c_idx = len(verts)
            verts.append([0.0, y_sign * 0.26, 0.0])
            for ip in range(n_ang):
                ipn = (ip + 1) % n_ang
                if y_sign < 0:
                    faces.append([c_idx, prev_ring_start + ipn, prev_ring_start + ip])
                else:
                    faces.append([c_idx, prev_ring_start + ip, prev_ring_start + ipn])

        condyle_mesh = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
        trimesh.smoothing.filter_taubin(condyle_mesh, lamb=0.45, nu=-0.47, iterations=4)

        # Fuse organic proximal Femur shaft sweeping outward-downward from the lateral side of the trochanter!
        u = np.linspace(0.0, 1.0, 26)
        fem_pts = np.stack([
            sgn * (0.55 + 1.85 * u),
            0.03 * np.sin(u * math.pi),
            -0.25 - 1.55 * (u ** 1.18)
        ], axis=1)
        fem_r = 0.42 + 0.24 * np.sin(u * math.pi * 0.85)
        fem_shaft = sweep_tapered_tube(fem_pts, fem_r, radial_seg=28, ridge_amp=0.055)

        full_troch = trimesh.util.concatenate([condyle_mesh, fem_shaft])
        full_troch.fix_normals()
        full_troch.export(f"{OUT_DIR}/sem_trochanter_{side}_v16.ply")

        # Sculpted Coxa socket cup + dorsal sternite bridge (static housing above each trochanter)
        coxa_u = np.linspace(0.0, 1.0, 20)
        coxa_pts = np.stack([
            sgn * (center_half_x + 0.18 * coxa_u - 0.35 * (coxa_u ** 2)),
            np.zeros_like(coxa_u) + 0.12,
            0.62 + 1.65 * coxa_u
        ], axis=1)
        coxa_r = 0.68 * (1.0 - 0.25 * coxa_u)
        coxa_mesh = sweep_tapered_tube(coxa_pts, coxa_r, radial_seg=24, ridge_amp=0.04)
        coxa_mesh.export(f"{OUT_DIR}/sem_coxa_{side}_v16.ply")

        # Sculpted Striated Pennate Muscle Bundle (7 braided myofibril fascicles converging onto the apodeme tendon!)
        fascicles = []
        tendon_top = np.array([sgn * (center_half_x + 0.36), -0.04, 0.72])
        tendon_insertion = np.array([sgn * (center_half_x + 0.44), -0.04, 0.28])
        # Glistening apodeme tendon
        t_u = np.linspace(0.0, 1.0, 14)
        t_pts = (1.0 - t_u)[:, None] * tendon_insertion + t_u[:, None] * (tendon_top + np.array([0, 0, 0.65]))
        tendon_mesh = sweep_tapered_tube(t_pts, np.linspace(0.065, 0.11, 14), radial_seg=14, ridge_amp=0.08)
        tendon_mesh.export(f"{OUT_DIR}/sem_tendon_{side}_v16.ply")

        # Pennate muscle fibers fanning upward-outward from central apodeme!
        for fi in range(9):
            ang_f = (fi / 8.0) * 2.0 * math.pi
            fu = np.linspace(0.0, 1.0, 18)
            origin_top = tendon_top + np.array([sgn * 0.42 + 0.26 * math.cos(ang_f), 0.18 * math.sin(ang_f), 1.95])
            attach_mid = tendon_top + np.array([0.05 * math.cos(ang_f), 0.05 * math.sin(ang_f), 0.25 + 0.35 * (fi / 8.0)])
            f_pts = (1.0 - fu)[:, None] * attach_mid + fu[:, None] * origin_top
            f_pts[:, 0] += sgn * 0.12 * np.sin(fu * math.pi)
            f_r = 0.14 * (0.45 + 0.75 * np.sin(fu * math.pi * 0.85))
            fascicles.append(sweep_tapered_tube(f_pts, f_r, radial_seg=12, ridge_amp=0.10))
        muscle_mesh = trimesh.util.concatenate(fascicles)
        muscle_mesh.export(f"{OUT_DIR}/sem_muscle_{side}_v16.ply")

        # Curved Pleural-Arch Resilin Energy Spring (bioluminescent cyan bow on lateral thorax wall!)
        ru = np.linspace(0.0, 1.0, 24)
        res_pts = np.stack([
            sgn * (center_half_x + 0.78 + 0.42 * np.sin(ru * math.pi)),
            np.zeros_like(ru) - 0.06,
            0.15 + 1.85 * ru
        ], axis=1)
        res_r = 0.14 * (0.65 + 0.55 * np.sin(ru * math.pi))
        res_mesh = sweep_tapered_tube(res_pts, res_r, radial_seg=16, ridge_amp=0.04)
        res_mesh.export(f"{OUT_DIR}/sem_resilin_{side}_v16.ply")

    print(f"[V16 Sculpt] SEM 3D Trochanter Gear Assembly built in {time.time()-t0:.2f}s")


def build_swiss_watch_movement():
    """
    Precision-machined Swiss horological dual escapement gear train + ruby jewels + spoked brass wheels
    framed in exact visual match-cut alignment with S02B's biological trochanter gears!
    """
    t0 = time.time()
    for name, n_teeth, r_pitch, thickness in (("swiss_gear_L", 28, 1.00, 0.14), ("swiss_gear_R", 28, 1.00, 0.14), ("swiss_pinion_top", 16, 0.56, 0.16)):
        n_ang = n_teeth * 16
        phis = np.linspace(0.0, 2.0 * math.pi, n_ang, endpoint=False)
        r_outer = []
        for phi in phis:
            u = (phi / (2.0 * math.pi)) * n_teeth
            frac = u - math.floor(u)
            # Crisp symmetric horological involute tooth profile
            if frac < 0.22:
                h = 0.0
            elif frac < 0.36:
                h = (frac - 0.22) / 0.14
            elif frac < 0.64:
                h = 1.0
            elif frac < 0.78:
                h = 1.0 - (frac - 0.64) / 0.14
            else:
                h = 0.0
            r_outer.append((r_pitch - 0.065) + 0.135 * h)
        r_outer = np.array(r_outer)
        r_inner_rim = r_pitch * 0.72
        r_hub = r_pitch * 0.26

        # Build Solid Rim Ring (r_inner_rim -> r_outer) + Central Hub + 5 Chamfered Spokes!
        parts = []
        # Rim ring
        verts, faces = [], []
        for iz, zv in enumerate((-thickness * 0.5, +thickness * 0.5)):
            for ip in range(n_ang):
                verts.append([r_inner_rim * math.cos(phis[ip]), zv, r_inner_rim * math.sin(phis[ip])])
                verts.append([r_outer[ip] * math.cos(phis[ip]), zv, r_outer[ip] * math.sin(phis[ip])])
        stride = 2 * n_ang
        for ip in range(n_ang):
            ipn = (ip + 1) % n_ang
            # Front face (iz=0, y=-thickness/2)
            i0, o0 = 2 * ip, 2 * ip + 1
            i1, o1 = 2 * ipn, 2 * ipn + 1
            faces.append([i0, o1, o0])
            faces.append([i0, i1, o1])
            # Back face (iz=1)
            bi0, bo0 = stride + 2 * ip, stride + 2 * ip + 1
            bi1, bo1 = stride + 2 * ipn, stride + 2 * ipn + 1
            faces.append([bi0, bo0, bo1])
            faces.append([bi0, bo1, bi1])
            # Outer tooth wall
            faces.append([o0, o1, bo1])
            faces.append([o0, bo1, bo0])
            # Inner rim wall
            faces.append([i0, bi1, i1])
            faces.append([i0, bi0, bi1])
        rim_m = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
        trimesh.repair.fix_winding(rim_m)
        trimesh.repair.fix_inversion(rim_m)
        if rim_m.volume < 0:
            rim_m.invert()
        parts.append(rim_m)

        # Central hub cylinder (along Y axis)
        hub = trimesh.creation.cylinder(radius=r_hub, height=thickness * 1.35, sections=48)
        rot_x = trimesh.transformations.rotation_matrix(math.pi * 0.5, [1, 0, 0])
        hub.apply_transform(rot_x)
        if hub.volume < 0:
            hub.invert()
        parts.append(hub)

        # 5 slender horological spokes
        for sp in range(5):
            ang = sp * (2.0 * math.pi / 5.0)
            pts = np.stack([
                np.linspace(r_hub * 0.85, r_inner_rim * 1.03, 6) * math.cos(ang),
                np.zeros(6),
                np.linspace(r_hub * 0.85, r_inner_rim * 1.03, 6) * math.sin(ang),
            ], axis=1)
            sp_m = sweep_tapered_tube(pts, np.linspace(0.055 * r_pitch, 0.038 * r_pitch, 6), radial_seg=12)
            if sp_m.volume < 0:
                sp_m.invert()
            parts.append(sp_m)

        gear_m = trimesh.util.concatenate(parts)
        gear_m.export(f"{OUT_DIR}/{name}_v16.ply")
    print(f"[V16 Sculpt] Swiss horological gear train built in {time.time()-t0:.2f}s")


if __name__ == "__main__":
    build_nymph_body_and_parts()
    build_sem_trochanter_gears()
    build_swiss_watch_movement()
