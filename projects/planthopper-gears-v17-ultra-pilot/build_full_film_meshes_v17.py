#!/usr/bin/env python3
"""
Sculpts the bespoke watertight 3D organic & mechanical `.ply` meshes required for Acts II-IV
(`S05 .. S16`, frames `552 .. 2297`) of the Full 76.60s V17.1 Planthopper Ultra Film.
"""
import math
import os
import time
import numpy as np
import trimesh

OUT_DIR = "/tmp/v16_pilot_build/meshes"
os.makedirs(OUT_DIR, exist_ok=True)


def sweep_tube(pts: np.ndarray, radii: np.ndarray, radial_seg: int = 18) -> trimesh.Trimesh:
    n = len(pts)
    verts, faces = [], []
    angles = np.linspace(0.0, 2.0 * math.pi, radial_seg, endpoint=False)
    for i in range(n):
        if i == 0:
            tang = pts[1] - pts[0]
        elif i == n - 1:
            tang = pts[-1] - pts[-2]
        else:
            tang = pts[i + 1] - pts[i - 1]
        tang = tang / max(1e-9, np.linalg.norm(tang))
        up = np.array([0.0, 0.0, 1.0]) if abs(tang[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        n1 = np.cross(tang, up)
        n1 /= max(1e-9, np.linalg.norm(n1))
        n2 = np.cross(tang, n1)
        r = float(radii[i])
        for a in angles:
            verts.append(pts[i] + r * (math.cos(a) * n1 + math.sin(a) * n2))
    for i in range(n - 1):
        b0, b1 = i * radial_seg, (i + 1) * radial_seg
        for j in range(radial_seg):
            jn = (j + 1) % radial_seg
            faces.append([b0 + j, b0 + jn, b1 + jn])
            faces.append([b0 + j, b1 + jn, b1 + j])
    # End caps
    c0 = len(verts)
    verts.append(pts[0])
    c1 = len(verts)
    verts.append(pts[-1])
    for j in range(radial_seg):
        jn = (j + 1) % radial_seg
        faces.append([c0, jn, j])
        faces.append([c1, (n - 1) * radial_seg + j, (n - 1) * radial_seg + jn])
    m = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    trimesh.repair.fix_winding(m)
    return m


def build_neural_axon_tract():
    """Thoracic ganglion + twin branching sciatic hindleg nerve fibers for S05."""
    parts = []
    # Central thoracic ganglion node
    g1 = trimesh.creation.icosphere(subdivisions=3, radius=0.34)
    g1.vertices[:, 2] *= 1.45
    g1.vertices += np.array([0.0, 0.0, 2.55])
    parts.append(g1)

    # Descending spinal cord from head
    u = np.linspace(0.0, 1.0, 18)
    cord = np.stack([np.zeros_like(u), 0.05 * np.sin(u * math.pi), 3.85 - 1.30 * u], axis=1)
    parts.append(sweep_tube(cord, np.linspace(0.11, 0.16, 18), radial_seg=16))

    # Left & Right hindleg motor nerve axons curving down to muscles
    for sgn in (-1.0, +1.0):
        ax_pts = np.stack(
            [
                sgn * (0.15 + 1.48 * (u ** 0.85)),
                -0.06 * np.sin(u * math.pi),
                2.50 - 1.35 * (u ** 1.15),
            ],
            axis=1,
        )
        parts.append(sweep_tube(ax_pts, np.linspace(0.095, 0.042, 18), radial_seg=14))

    m = trimesh.util.concatenate(parts)
    m.export(f"{OUT_DIR}/neural_axon_tract_v17.ply")


def build_surgical_micro_forceps():
    """Precision stainless-steel Cambridge lab micro-forceps / tendon hook for S07 & S08."""
    parts = []
    u = np.linspace(0.0, 1.0, 28)
    for blade_sgn in (-1.0, +1.0):
        # Twin tweezers blades converging to fine curved micro-hook tip at (0, 0, 0)
        spread = 0.035 + 0.36 * (u ** 1.25)
        pts = np.stack(
            [
                blade_sgn * spread * 0.25,
                blade_sgn * spread,
                3.60 * u,
            ],
            axis=1,
        )
        # Fine hook bend at tip (u < 0.12)
        pts[:, 0] -= 0.09 * np.exp(-u * 18.0)
        r = 0.022 + 0.085 * (u ** 0.85)
        parts.append(sweep_tube(pts, r, radial_seg=16))

    m = trimesh.util.concatenate(parts)
    m.export(f"{OUT_DIR}/surgical_micro_forceps_v17.ply")


def build_adult_forewings():
    """Domed, ribbed translucent-veined hemelytra forewings of adult Issus coleoptratus (S10, S12)."""
    nu, nv = 42, 26
    us = np.linspace(0.0, 1.0, nu)
    vs = np.linspace(0.0, 1.0, nv)

    for side, sgn in (("L", -1.0), ("R", +1.0)):
        verts, faces = [], []
        for thickness_pass, z_off in ((0, 0.0), (1, -0.048)):
            for iu, u in enumerate(us):
                # Length along body Y: from pronotum (+0.85) to past abdomen tip (-2.95)
                vy = 0.85 - 3.80 * u
                # Width envelope (broad beetle-like hemelytra dome characteristic of Issus!)
                w_env = math.sin(math.pi * min(1.0, u * 0.96 + 0.04)) ** 0.68
                for iv, v in enumerate(vs):
                    vx = sgn * (0.06 + 1.22 * v * w_env)
                    # Domed dorsal shell + raised longitudinal venation ribs!
                    dome_z = 0.92 - 0.58 * (v ** 1.55) - 0.38 * (u ** 1.7)
                    veins = 0.028 * math.cos(v * math.pi * 6.0) ** 2 * (1.0 - 0.5 * u) if thickness_pass == 0 else 0.0
                    vz = dome_z + veins + z_off
                    verts.append([vx, vy, vz])

        # Connect top & bottom surfaces + perimeter seam
        stride = nu * nv
        for iu in range(nu - 1):
            for iv in range(nv - 1):
                a = iu * nv + iv
                b = a + 1
                c = (iu + 1) * nv + iv + 1
                d = (iu + 1) * nv + iv
                if sgn > 0:
                    faces.extend([[a, b, c], [a, c, d], [stride + a, stride + c, stride + b], [stride + a, stride + d, stride + c]])
                else:
                    faces.extend([[a, c, b], [a, d, c], [stride + a, stride + b, stride + c], [stride + a, stride + c, stride + d]])

        # Stitch outer boundary loop so mesh is 100% closed manifold!
        perim = (
            [iu * nv + 0 for iu in range(nu)]
            + [(nu - 1) * nv + iv for iv in range(1, nv)]
            + [iu * nv + (nv - 1) for iu in range(nu - 2, -1, -1)]
            + [0 * nv + iv for iv in range(nv - 2, 0, -1)]
        )
        for k in range(len(perim)):
            p0 = perim[k]
            p1 = perim[(k + 1) % len(perim)]
            if sgn > 0:
                faces.extend([[p0, stride + p0, stride + p1], [p0, stride + p1, p1]])
            else:
                faces.extend([[p0, stride + p1, stride + p0], [p0, p1, stride + p1]])

        m = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
        trimesh.repair.fix_winding(m)
        trimesh.smoothing.filter_taubin(m, lamb=0.42, nu=-0.44, iterations=3)
        m.export(f"{OUT_DIR}/adult_forewing_{side}_v17.ply")


def build_adult_friction_pads():
    """Gearless high-friction micro-ribbed coxa-trochanter clamping pads of adult Issus (S12)."""
    n_ang, n_y = 240, 36
    phis = np.linspace(0.0, 2.0 * math.pi, n_ang, endpoint=False)
    ys = np.linspace(-0.28, 0.28, n_y)

    for side, sgn in (("L", -1.0), ("R", +1.0)):
        verts, faces = [], []
        for yv in ys:
            yn = yv / 0.28
            crown = math.sqrt(max(0.0, 1.0 - 0.50 * yn * yn))
            for phi in phis:
                rel = ((phi + math.pi) % (2.0 * math.pi)) - math.pi if sgn < 0 else (phi - math.pi)
                # Instead of protruding teeth, adult has a dense micro-textured frictional contact pad!
                pad_zone = math.exp(-((rel / 0.52) ** 4))
                micro_ribs = 0.012 * math.cos(rel * 95.0) * pad_zone
                r = (0.945 * pad_zone + 0.86 * (1.0 - pad_zone)) * (0.82 + 0.18 * crown) + micro_ribs
                verts.append([r * math.cos(phi), yv, r * math.sin(phi)])

        for iy in range(n_y - 1):
            b0, b1 = iy * n_ang, (iy + 1) * n_ang
            for ip in range(n_ang):
                ipn = (ip + 1) % n_ang
                faces.extend([[b0 + ip, b0 + ipn, b1 + ipn], [b0 + ip, b1 + ipn, b1 + ip]])

        # Concentric end-caps
        for rim_row, y_sign in ((0, -1.0), (n_y - 1, +1.0)):
            c_idx = len(verts)
            verts.append([0.0, y_sign * 0.30, 0.0])
            base = rim_row * n_ang
            for ip in range(n_ang):
                ipn = (ip + 1) % n_ang
                if y_sign < 0:
                    faces.append([c_idx, base + ipn, base + ip])
                else:
                    faces.append([c_idx, base + ip, base + ipn])

        condyle = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
        u = np.linspace(0.0, 1.0, 22)
        fem_pts = np.stack([sgn * (0.55 + 1.80 * u), np.zeros_like(u), -0.25 - 1.50 * (u ** 1.18)], axis=1)
        fem = sweep_tube(fem_pts, 0.34 + 0.14 * np.sin(u * math.pi), radial_seg=22)
        m = trimesh.util.concatenate([condyle, fem])
        trimesh.repair.fix_winding(m)
        m.export(f"{OUT_DIR}/adult_friction_pad_{side}_v17.ply")


def build_broken_trochanter_and_shard():
    """
    Sculpts `broken_trochanter_L_v17.ply` (exact match to `sem_trochanter_L_v16.ply` EXCEPT central
    tooth #0 is jaggedly fractured off at the root!) + `sheared_tooth_shard_v17.ply` (the broken tooth!).
    """
    n_ang, n_y = 360, 44
    phis = np.linspace(0.0, 2.0 * math.pi, n_ang, endpoint=False)
    ys = np.linspace(-0.28, 0.28, n_y)
    d_theta = math.radians(6.2)
    n_teeth = 11
    half_span = n_teeth * 0.5

    verts, faces = [], []
    for yv in ys:
        yn = yv / 0.28
        crown = math.sqrt(max(0.0, 1.0 - 0.55 * yn * yn))
        tooth_env_y = math.exp(-((yn / 0.72) ** 4))
        for phi in phis:
            rel = ((phi + math.pi) % (2.0 * math.pi)) - math.pi
            u_tooth = rel / d_theta
            r_base = (0.86 + 0.05 * math.cos(2.0 * rel - 0.5) + 0.03 * math.sin(3.0 * rel)) * (0.78 + 0.22 * crown)

            if abs(u_tooth) <= half_span + 0.6:
                strip_env = (
                    0.5 * (1.0 + math.cos(math.pi * max(0.0, (abs(u_tooth) - (half_span - 0.4)) / 1.0)))
                    if abs(u_tooth) > (half_span - 0.4)
                    else 1.0
                )
                frac = u_tooth - math.floor(u_tooth)
                tooth_idx = int(math.floor(u_tooth))
                if tooth_idx == 0:
                    # JAGGED FRACTURE SCAR where central tooth #0 sheared off!
                    h_tooth = -0.045 + 0.025 * math.sin(frac * 19.0 + yn * 7.0)
                else:
                    if frac < 0.14:
                        h_tooth = 0.04 * (1.0 - math.cos((frac / 0.14) * math.pi * 0.5))
                    elif frac < 0.72:
                        h_tooth = 0.04 + 0.96 * math.sin(((frac - 0.14) / 0.58) * math.pi * 0.5) ** 0.82
                    elif frac < 0.88:
                        h_tooth = 0.5 * (1.0 + math.cos(((frac - 0.72) / 0.16) * math.pi))
                    else:
                        h_tooth = 0.0
                r_rim = 0.892 * (0.88 + 0.12 * crown)
                r_base = r_base * (1.0 - strip_env) + r_rim * strip_env
                r_total = r_base + strip_env * tooth_env_y * (0.168 * h_tooth)
            else:
                r_total = r_base
            verts.append([r_total * math.cos(phi), yv, r_total * math.sin(phi)])

    for iy in range(n_y - 1):
        b0, b1 = iy * n_ang, (iy + 1) * n_ang
        for ip in range(n_ang):
            ipn = (ip + 1) % n_ang
            faces.extend([[b0 + ip, b0 + ipn, b1 + ipn], [b0 + ip, b1 + ipn, b1 + ip]])

    for rim_row, y_sign in ((0, -1.0), (n_y - 1, +1.0)):
        c_idx = len(verts)
        verts.append([0.0, y_sign * 0.29, 0.0])
        base = rim_row * n_ang
        for ip in range(n_ang):
            ipn = (ip + 1) % n_ang
            if y_sign < 0:
                faces.append([c_idx, base + ipn, base + ip])
            else:
                faces.append([c_idx, base + ip, base + ipn])

    condyle = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    trimesh.smoothing.filter_taubin(condyle, lamb=0.42, nu=-0.44, iterations=3)
    u = np.linspace(0.0, 1.0, 22)
    fem_pts = np.stack([-(0.55 + 1.85 * u), 0.03 * np.sin(u * math.pi), -0.25 - 1.55 * (u ** 1.18)], axis=1)
    fem = sweep_tube(fem_pts, 0.34 + 0.14 * np.sin(u * math.pi), radial_seg=22)
    m = trimesh.util.concatenate([condyle, fem])
    trimesh.repair.fix_winding(m)
    m.export(f"{OUT_DIR}/broken_trochanter_L_v17.ply")

    # Sculpt an authentic sharp asymmetric shark-fin tooth wedge with jagged root fracture!
    nx_s, ny_s = 28, 18
    xs_s = np.linspace(-0.09, 0.09, nx_s)
    ys_s = np.linspace(-0.18, 0.18, ny_s)
    s_verts, s_faces = [], []
    for p_id in (0, 1):
        for iy_s, yv in enumerate(ys_s):
            yn = yv / 0.18
            crown = math.exp(-((yn / 0.82) ** 4))
            for ix_s, xv in enumerate(xs_s):
                u_s = (xv + 0.09) / 0.18  # 0..1 across tooth base
                if p_id == 0:
                    # Sharp asymmetric shark-fin crest peaking at u_s = 0.68
                    if u_s < 0.68:
                        hz = 0.165 * ((u_s / 0.68) ** 0.78)
                    else:
                        hz = 0.165 * max(0.0, 1.0 - ((u_s - 0.68) / 0.32) ** 0.9)
                    vz = hz * crown
                else:
                    # Jagged sheared root fracture surface!
                    vz = -0.018 + 0.014 * math.sin(u_s * 17.0 + yn * 9.0)
                s_verts.append([xv, yv, vz])
    st_s = nx_s * ny_s
    for iy_s in range(ny_s - 1):
        for ix_s in range(nx_s - 1):
            a = iy_s * nx_s + ix_s
            b, c, d = a + 1, (iy_s + 1) * nx_s + ix_s + 1, (iy_s + 1) * nx_s + ix_s
            s_faces.extend([[a, b, c], [a, c, d], [st_s + a, st_s + c, st_s + b], [st_s + a, st_s + d, st_s + c]])
    per_s = (
        [ix_s for ix_s in range(nx_s)]
        + [iy_s * nx_s + (nx_s - 1) for iy_s in range(1, ny_s)]
        + [(ny_s - 1) * nx_s + ix_s for ix_s in range(nx_s - 2, -1, -1)]
        + [iy_s * nx_s for iy_s in range(ny_s - 2, 0, -1)]
    )
    for k in range(len(per_s)):
        p0, p1 = per_s[k], per_s[(k + 1) % len(per_s)]
        s_faces.extend([[p0, p1, st_s + p1], [p0, st_s + p1, st_s + p0]])
    shard = trimesh.Trimesh(vertices=np.array(s_verts), faces=np.array(s_faces), process=True)
    trimesh.repair.fix_winding(shard)
    shard.export(f"{OUT_DIR}/sheared_tooth_shard_v17.ply")


def build_shark_fin_fillet_hero():
    """
    Ultra-high-detail hero engineering sculpture of 3 asymmetric Burrows & Sutton shark-fin
    biological gear teeth with pronounced curved stress-relief root fillets + glowing fillet gauge!
    """
    nx, ny = 220, 48
    xs = np.linspace(-1.65, 1.65, nx)
    ys = np.linspace(-0.42, 0.42, ny)

    def tooth_profile_z(x_val: float) -> float:
        # 3 asymmetric one-way shark-fin teeth with smooth parabolic root fillets (pitch = 0.95)
        u = (x_val + 1.425) / 0.95
        if u < -0.15 or u > 3.15:
            return 0.0
        env = math.sin(math.pi * np.clip((u + 0.15) / 3.30, 0.0, 1.0)) ** 0.35
        frac = u - math.floor(u)
        if frac < 0.22:
            # Smooth concave root fillet radius!
            t = frac / 0.22
            h = 0.14 * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
        elif frac < 0.74:
            # Sweeping convex forward-thrust flank
            t = (frac - 0.22) / 0.52
            h = 0.14 + 0.86 * (math.sin(t * math.pi * 0.5) ** 0.85)
        elif frac < 0.90:
            # Steep locking face dropping into root fillet
            t = (frac - 0.74) / 0.16
            h = 0.5 * (1.0 + math.cos(t * math.pi))
        else:
            h = 0.0
        return 0.78 * h * env

    verts, faces = [], []
    # Top sculpted profile + curved root base (-0.55)
    for pass_id in (0, 1):
        for iy, yv in enumerate(ys):
            yn = yv / 0.42
            crown = math.exp(-((yn / 0.88) ** 4))
            for ix, xv in enumerate(xs):
                arch_z = -0.10 * (xv * xv)  # Gentle trochanter curvature
                if pass_id == 0:
                    vz = arch_z + tooth_profile_z(xv) * crown
                else:
                    vz = arch_z - 0.52
                verts.append([xv, yv, vz])

    stride = nx * ny
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            a = iy * nx + ix
            b = a + 1
            c = (iy + 1) * nx + ix + 1
            d = (iy + 1) * nx + ix
            faces.extend([[a, b, c], [a, c, d], [stride + a, stride + c, stride + b], [stride + a, stride + d, stride + c]])

    perim = (
        [0 * nx + ix for ix in range(nx)]
        + [iy * nx + (nx - 1) for iy in range(1, ny)]
        + [(ny - 1) * nx + ix for ix in range(nx - 2, -1, -1)]
        + [iy * nx + 0 for iy in range(ny - 2, 0, -1)]
    )
    for k in range(len(perim)):
        p0, p1 = perim[k], perim[(k + 1) % len(perim)]
        faces.extend([[p0, p1, stride + p1], [p0, stride + p1, stride + p0]])

    hero = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    trimesh.repair.fix_winding(hero)
    trimesh.smoothing.filter_taubin(hero, lamb=0.38, nu=-0.40, iterations=3)
    hero.export(f"{OUT_DIR}/shark_fin_fillet_hero_v17.ply")

    # Sculpt glowing curved root-fillet highlight ribbon right in the central tooth root valley!
    t_arc = np.linspace(0.0, 1.0, 28)
    arc_x = -0.52 + 0.34 * t_arc
    arc_z = np.array([-0.10 * (x * x) + tooth_profile_z(x) + 0.028 for x in arc_x])
    arc_pts = np.stack([arc_x, np.full_like(arc_x, -0.34), arc_z], axis=1)
    fillet_arc = sweep_tube(arc_pts, np.full(28, 0.026), radial_seg=16)
    fillet_arc.export(f"{OUT_DIR}/fillet_radius_arc_v17.ply")


if __name__ == "__main__":
    t0 = time.time()
    build_neural_axon_tract()
    build_surgical_micro_forceps()
    build_adult_forewings()
    build_adult_friction_pads()
    build_broken_trochanter_and_shard()
    build_shark_fin_fillet_hero()
    print(f"[Meshes V17] Sculpted all bespoke Act II-IV watertight .ply meshes in {time.time() - t0:.2f}s!")
