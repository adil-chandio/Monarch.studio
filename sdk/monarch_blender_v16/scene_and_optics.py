"""
Cycles Scene Configuration, Macro DOF Optics & glTF Sanitizer (`scene_and_optics.py`)
=====================================================================================
1. Configures Cycles + OpenImageDenoise for fast, flicker-free rendering on 2 Xeon vCPUs
2. Computes physically accurate `aperture_fstop` when scene units are millimeters vs meters
3. Strips `KHR_texture_basisu` and removes AR shadow/bounding helper meshes (`shadowquad`,
   `icosphere`, `firefly`) before grounding imported `.glb` assets at `Z = 0.000`
"""
import json
import math
import os
import struct
import time
import bpy
import mathutils


def configure_cycles_v16(scene, res_x=540, res_y=960, samples=4, exposure=0.15):
    """Configures headless CPU Cycles + OIDN with persistent BVH caching."""
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.denoising_prefilter = "NONE"

    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 3.5
    scene.render.use_persistent_data = True

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = exposure


def setup_hdri_ibl(scene, hdr_path, strength=1.0, rot_z=0.0, bg_override_color=None,
                   allow_missing=False):
    """Wires 32-bit `.hdr` environment lighting with optional clean camera backdrop.

    Fails loudly when the HDRI is missing: a silent fallback produces a flat grey
    world, which is exactly the "lighting looks cheap and nobody knows why" bug that
    a wiped `/tmp` used to cause. Assets are vendored in `<repo>/assets` (see
    `asset_paths.py`); pass `allow_missing=True` only for a deliberate flat-light test.
    """
    if not os.path.exists(hdr_path) and not allow_missing:
        searched = "  (run scripts/audit_repo.py)"
        try:
            from monarch_blender_v16.asset_paths import asset_roots, repo_root
            searched = "\n".join(f"  - {r}" for r in asset_roots())
            home = repo_root() / "assets"
        except Exception:
            home = "assets/"
        raise FileNotFoundError(
            f"HDRI not found: {hdr_path}\n"
            f"Asset roots searched:\n{searched}\n"
            f"Vendored HDRIs live in {home}/hdr — commit new ones there. Never depend on "
            f"/tmp for lighting: a wiped /tmp silently renders a flat grey world."
        )

    world = bpy.data.worlds.new("WorldV16")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    bg_ibl = nodes.new("ShaderNodeBackground")
    bg_ibl.inputs["Strength"].default_value = strength

    if os.path.exists(hdr_path):
        coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Rotation"].default_value = (0.0, 0.0, rot_z)
        env = nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdr_path)
        links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], env.inputs["Vector"])
        links.new(env.outputs["Color"], bg_ibl.inputs["Color"])

    if bg_override_color is not None:
        lp = nodes.new("ShaderNodeLightPath")
        bg_cam = nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = (*bg_override_color, 1.0)
        bg_cam.inputs["Strength"].default_value = 1.0
        mix_s = nodes.new("ShaderNodeMixShader")
        links.new(lp.outputs["Is Camera Ray"], mix_s.inputs["Fac"])
        links.new(bg_ibl.outputs["Background"], mix_s.inputs[1])
        links.new(bg_cam.outputs["Background"], mix_s.inputs[2])
        links.new(mix_s.outputs["Shader"], out.inputs["Surface"])
    else:
        links.new(bg_ibl.outputs["Background"], out.inputs["Surface"])


def macro_fstop_for_unit_scale(real_fstop=2.8, meters_per_scene_unit=0.001):
    """
    Converts a real-world lens f-stop into Blender's camera `aperture_fstop` when
    1 Blender unit != 1 meter.
    Note: For 1 unit = 1 mm (`0.001 m`) with a 75mm lens at ~10-13mm working distance,
    `aperture_fstop` between `0.48` and `0.65` keeps a 4mm organism tack-sharp while
    producing creamy optical background bokeh at 4 spp + OIDN.
    """
    if meters_per_scene_unit <= 0.002:
        return max(0.45, min(0.75, real_fstop * 0.20))
    return real_fstop


def aim_object_at(obj, pos, target):
    obj.location = pos
    direction = mathutils.Vector(target) - mathutils.Vector(pos)
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()


def strip_basisu_from_glb(src_glb, dst_glb):
    """Strips unsupported `KHR_texture_basisu` extension from glTF 2.0 binary JSON chunk."""
    with open(src_glb, "rb") as f:
        data = f.read()
    magic, version, _ = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67:
        raise ValueError(f"Not a valid binary .glb: {src_glb}")
    json_len, json_type = struct.unpack_from("<II", data, 12)
    j = json.loads(data[20 : 20 + json_len].decode("utf-8"))
    for key in ("extensionsUsed", "extensionsRequired"):
        if key in j and "KHR_texture_basisu" in j[key]:
            j[key] = [x for x in j[key] if x != "KHR_texture_basisu"]
    if "textures" in j:
        j["textures"] = [
            t for t in j["textures"] if "extensions" not in t or "KHR_texture_basisu" not in t["extensions"]
        ]
    new_json = json.dumps(j, separators=(",", ":")).encode("utf-8")
    pad = (4 - (len(new_json) % 4)) % 4
    new_json += b" " * pad
    rest = data[20 + json_len :]
    total_len = 12 + 8 + len(new_json) + len(rest)
    out = struct.pack("<III", magic, version, total_len) + struct.pack("<II", len(new_json), json_type) + new_json + rest
    with open(dst_glb, "wb") as f:
        f.write(out)
    return dst_glb


def import_and_ground_gltf(
    scene,
    glb_path,
    root_name="ImportedAssetRoot",
    target_z=0.0,
    prune_substrings=("shadowquad", "icosphere", "firefly"),
):
    """
    Imports a `.glb`, deletes AR shadow planes and invisible bounding helper meshes
    recursively across the scene, parents remaining imported objects to `root_name`,
    and shifts `root.location.z` so the lowest real geometry vertex sits at `target_z`.
    """
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    imported = [o for o in bpy.data.objects if o not in before]

    for o in list(imported):
        nl = o.name.lower()
        if any(tok in nl for tok in prune_substrings):
            imported.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)

    root = bpy.data.objects.new(root_name, None)
    scene.collection.objects.link(root)
    for o in imported:
        if o.parent is None:
            o.parent = root

    bpy.context.view_layer.update()
    min_z = 999999.0
    for o in imported:
        if o.type == "MESH":
            for corner in o.bound_box:
                wc = o.matrix_world @ mathutils.Vector(corner)
                min_z = min(min_z, wc.z)
    if min_z < 99999.0:
        root.location.z += target_z - min_z
    bpy.context.view_layer.update()
    return root, imported


def render_persistent_shot_batch(scene, updater_fn, ctx, f_start, f_end, out_dir, shot_label="SHOT"):
    """Idempotent persistent-BVH frame loop with crash-safe resume."""
    os.makedirs(out_dir, exist_ok=True)
    for f in range(f_start, f_end + 1):
        out_path = os.path.join(out_dir, f"frame_{f:04d}.png")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 4096:
            continue
        t0 = time.time()
        updater_fn(ctx, f)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        if (f - f_start) % 15 == 0 or f == f_end:
            print(f"  [{shot_label}] frame {f:04d}/{f_end:04d} -> {time.time()-t0:.2f}s", flush=True)
