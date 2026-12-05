"""
Pre-Calibrated Blender 4.5 Cycles Cinema Materials (`cycles_materials.py`)
==========================================================================
HARD SPEED LAW:
  NEVER instantiate `ShaderNodeAmbientOcclusion` inside Cycles surface shaders
  (multiplies rays across bounces + SSS and slows frames by 8x).
  Always use zero-ray `ShaderNodeNewGeometry -> Pointiness` + `ShaderNodeLayerWeight`!
"""
import os
import bpy


def build_chitin_sss_material(
    name="Mat_Chitin_SSS_V16",
    valley_rgba=(0.085, 0.052, 0.018, 1.0),
    ridge_rgba=(0.44, 0.34, 0.14, 1.0),
    sss_weight=0.52,
    sss_scale=0.014,
):
    """
    Photorealistic arthropod cuticle shader (Principled BSDF v2 + Burley SSS +
    Pointiness ridge/groove melanin + Voronoi organic mottling + micro-bump + clearcoat).
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.subsurface_method = "BURLEY"
    bsdf.inputs["Subsurface Weight"].default_value = sss_weight
    bsdf.inputs["Subsurface Radius"].default_value = (0.95, 0.58, 0.18)
    bsdf.inputs["Subsurface Scale"].default_value = sss_scale
    bsdf.inputs["IOR"].default_value = 1.54
    bsdf.inputs["Coat Weight"].default_value = 0.62
    bsdf.inputs["Coat Roughness"].default_value = 0.16
    bsdf.inputs["Coat IOR"].default_value = 1.56
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    geom = nodes.new("ShaderNodeNewGeometry")

    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 4.2
    noise_macro.inputs["Detail"].default_value = 5.0
    noise_macro.inputs["Roughness"].default_value = 0.62
    links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    vor_spots = nodes.new("ShaderNodeTexVoronoi")
    vor_spots.inputs["Scale"].default_value = 19.5
    links.new(tex_coord.outputs["Object"], vor_spots.inputs["Vector"])

    pt_ramp = nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.44
    pt_ramp.color_ramp.elements[0].color = (0.18, 0.11, 0.04, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.57
    pt_ramp.color_ramp.elements[1].color = (1.0, 0.88, 0.62, 1.0)
    links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    ramp_base = nodes.new("ShaderNodeValToRGB")
    ramp_base.color_ramp.elements[0].position = 0.22
    ramp_base.color_ramp.elements[0].color = valley_rgba
    ramp_base.color_ramp.elements[1].position = 0.78
    ramp_base.color_ramp.elements[1].color = ridge_rgba
    links.new(noise_macro.outputs["Fac"], ramp_base.inputs["Fac"])

    spot_ramp = nodes.new("ShaderNodeValToRGB")
    spot_ramp.color_ramp.elements[0].position = 0.0
    spot_ramp.color_ramp.elements[0].color = (0.28, 0.20, 0.09, 1.0)
    spot_ramp.color_ramp.elements[1].position = 0.30
    spot_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(vor_spots.outputs["Distance"], spot_ramp.inputs["Fac"])

    mix_spots = nodes.new("ShaderNodeMix")
    mix_spots.data_type = "RGBA"
    mix_spots.blend_type = "MULTIPLY"
    mix_spots.inputs["Factor"].default_value = 0.55
    links.new(ramp_base.outputs["Color"], mix_spots.inputs[6])
    links.new(spot_ramp.outputs["Color"], mix_spots.inputs[7])

    mix_pt = nodes.new("ShaderNodeMix")
    mix_pt.data_type = "RGBA"
    mix_pt.blend_type = "MULTIPLY"
    mix_pt.inputs["Factor"].default_value = 0.52
    links.new(mix_spots.outputs[2], mix_pt.inputs[6])
    links.new(pt_ramp.outputs["Color"], mix_pt.inputs[7])
    links.new(mix_pt.outputs[2], bsdf.inputs["Base Color"])

    rough_ramp = nodes.new("ShaderNodeValToRGB")
    rough_ramp.color_ramp.elements[0].position = 0.2
    rough_ramp.color_ramp.elements[0].color = (0.20, 0.20, 0.20, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.8
    rough_ramp.color_ramp.elements[1].color = (0.40, 0.40, 0.40, 1.0)
    links.new(noise_macro.outputs["Fac"], rough_ramp.inputs["Fac"])
    links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    noise_micro = nodes.new("ShaderNodeTexNoise")
    noise_micro.inputs["Scale"].default_value = 72.0
    noise_micro.inputs["Detail"].default_value = 4.0
    links.new(tex_coord.outputs["Object"], noise_micro.inputs["Vector"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.008
    links.new(noise_micro.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_sem_micrograph_material(
    name,
    core_rgb=(0.028, 0.018, 0.008),
    mid_rgb=(0.54, 0.38, 0.15),
    rim_rgb=(1.00, 0.91, 0.68),
    emit_strength=0.35,
    pit_scale=65.0,
):
    """
    True Scanning Electron Microscope (SEM) sputter-coated shader:
    dark core facing electron detector + bright secondary-electron grazing rims!
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.22
    bsdf.inputs["Roughness"].default_value = 0.46
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_c = nodes.new("ShaderNodeTexCoord")
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.44

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.06
    ramp.color_ramp.elements[0].color = (*core_rgb, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.55)
    e_mid.color = (*mid_rgb, 1.0)
    ramp.color_ramp.elements[-1].position = 0.90
    ramp.color_ramp.elements[-1].color = (*rim_rgb, 1.0)
    links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emit_strength

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = pit_scale
    noise.inputs["Detail"].default_value = 5.0
    links.new(tex_c.outputs["Object"], noise.inputs["Vector"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.005
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_horology_gold_material(name="Horology_18k_Gold"):
    """18k yellow-rose horological brass/gold with circular sunburst brushing."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.96, 0.72, 0.22, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Roughness"].default_value = 0.24
    coord = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "Y"
    wave.inputs["Scale"].default_value = 42.0
    nt.links.new(coord.outputs["Object"], wave.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_refractive_dewdrop_material(name="Mat_Dewdrop_Glass"):
    """Pure refractive morning dewdrop (`IOR 1.333`, `Transmission Weight = 1.0`)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.97, 1.0, 0.98, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.015
    bsdf.inputs["IOR"].default_value = 1.333
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Coat Weight"].default_value = 0.35
    return mat


def build_pbr_brick_material(tex_dir="/tmp/v16_assets/tex", uv_scale=(4.0, 3.2, 1.0)):
    """Loads photographed diffuse + roughness + bump brick maps with UV scaling."""
    mat = bpy.data.materials.new("Mat_Photographed_Brick")
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes["Principled BSDF"]

    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = uv_scale
    links.new(coord.outputs["UV"], mapping.inputs["Vector"])

    diff_p = os.path.join(tex_dir, "brick_diffuse.jpg")
    if os.path.exists(diff_p):
        tex_d = nodes.new("ShaderNodeTexImage")
        tex_d.image = bpy.data.images.load(diff_p)
        links.new(mapping.outputs["Vector"], tex_d.inputs["Vector"])
        links.new(tex_d.outputs["Color"], bsdf.inputs["Base Color"])

    rough_p = os.path.join(tex_dir, "brick_roughness.jpg")
    if os.path.exists(rough_p):
        tex_r = nodes.new("ShaderNodeTexImage")
        tex_r.image = bpy.data.images.load(rough_p)
        tex_r.image.colorspace_settings.name = "Non-Color"
        links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    bump_p = os.path.join(tex_dir, "brick_bump.jpg")
    if os.path.exists(bump_p):
        tex_b = nodes.new("ShaderNodeTexImage")
        tex_b.image = bpy.data.images.load(bump_p)
        tex_b.image.colorspace_settings.name = "Non-Color"
        links.new(mapping.outputs["Vector"], tex_b.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.45
        bump.inputs["Distance"].default_value = 0.02
        links.new(tex_b.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat
