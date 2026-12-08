"""Build, Dual-UV unwrap, 2K Cycles OptiX bake, and validate `SM_Alice_Pedestal` (`ASSET-ALICE-001`).

Exact Unmatched miniature 2-tier carved dark-grey stone plinth matching alice-front.png & beowulf-swarm:
  - Top standing surface at EXACT Z = 0.000 m, centered at (0, 0)
  - Upper tier: radius 0.420 m, height 0.055 m (Z = -0.055 .. 0.000) with beveled top molding lip + subtle chiseled rim
  - Lower tier: radius 0.466 m, height 0.085 m (Z = -0.140 .. -0.055) with clean stepped bevel
  - Real Rock058 CC0 2K textures calibrated to dark charcoal stone #46494D (crisp rim readability on Marmoreal!)
  - Polycount: 1,200 - 2,600 tris, 0 N-gons, 0 non-manifold edges

Outputs:
  - art/experiments/alice-swarm/parts/VorpalWeaponsProps/export/Pedestal.blend
  - art/experiments/alice-swarm/parts/VorpalWeaponsProps/export/textures/T_Pedestal_{BC,NormalDX,NormalGL,Roughness,AO}.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
import bpy
from mathutils import Vector

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from props_common import (  # noqa: E402
    EXPORT_DIR,
    WORK_DIR,
    MaterialSpecBuilder,
    audit_mesh,
    bake_pbr_textures,
    build_uv_tile,
    finalize_and_create,
    hex_to_linear_rgb,
    load_bible,
    loft,
    new_bm,
    reset_scene,
    save_clean_blend,
    wire_final_baked_materials,
)

MAT_STONE = 0


def _chisel_noise(phi: float, seed: float) -> float:
    """Subtle deterministic hand-carved stone edge irregularity (millimeter-scale, never jagged)."""
    return (
        0.55 * math.sin(7.0 * phi + seed)
        + 0.30 * math.sin(15.0 * phi - 1.7 * seed)
        + 0.15 * math.cos(23.0 * phi + 0.9 * seed)
    )


def build_pedestal(bm: bmesh.types.BMesh) -> None:
    """Build 2-tier carved stone circular Unmatched plinth with exact Z=0.000 flat standing surface.

    Profile matches alice-front.png 1:1:
      - Upper tier (R=0.420, Z=-0.055..0.000): flat top Z=0.000 -> beveled top lip molding ->
        subtle horizontal astragal groove -> carved upper tier side wall -> concave fillet to lower ledge
      - Lower tier (R=0.466, Z=-0.140..-0.055): stepped bevel ledge -> bold carved stone drum ->
        subtle base chamfer at Z=-0.140 -> watertight closed bottom cap.
    """
    seg = 64  # Smooth museum-grade circular silhouette (~1,920 tris total, right in 1,200..2,600!)

    # Profile stations: (radius_m, z_m, radial_chisel_amp_m, z_chisel_amp_m)
    # Note: Top surface stations (first 3) keep z_chisel_amp = 0.0 so standing plane is EXACT Z = 0.0000 m!
    profile: List[Tuple[float, float, float, float]] = [
        # Flat standing top surface at EXACT Z = 0.0000 m
        (0.2400, 0.0000, 0.0000, 0.0000),
        (0.3980, 0.0000, 0.0000, 0.0000),
        # Upper tier beveled top molding lip (R = 0.420 m)
        (0.4100, -0.0025, 0.0010, 0.0000),
        (0.4185, -0.0090, 0.0014, 0.0006),
        (0.4200, -0.0170, 0.0012, 0.0005),
        # Subtle recessed architectural molding groove around upper tier (visible in alice-front.png!)
        (0.4145, -0.0225, 0.0008, 0.0004),
        (0.4145, -0.0265, 0.0008, 0.0004),
        (0.4190, -0.0325, 0.0013, 0.0005),
        (0.4200, -0.0500, 0.0011, 0.0004),
        # Clean fillet transition into lower tier step at Z = -0.055 m
        (0.4250, -0.0550, 0.0008, 0.0004),
        # Lower tier stepped bevel & outer rim (R = 0.466 m, Z = -0.140 .. -0.055)
        (0.4530, -0.0555, 0.0012, 0.0005),
        (0.4635, -0.0620, 0.0016, 0.0007),
        (0.4660, -0.0720, 0.0014, 0.0006),
        (0.4655, -0.1050, 0.0014, 0.0005),
        (0.4660, -0.1325, 0.0013, 0.0005),
        # Clean bottom chamfer to exact Z = -0.1400 m
        (0.4580, -0.1400, 0.0005, 0.0000),
        (0.2600, -0.1400, 0.0000, 0.0000),
    ]

    rings = []
    # Top center pole at EXACT (0, 0, 0)
    rings.append([Vector((0.0, 0.0, 0.0))])
    for idx, (r, z, dr_amp, dz_amp) in enumerate(profile):
        ring = []
        seed = 1.37 * idx + 0.5
        for i in range(seg):
            phi = 2.0 * math.pi * i / seg
            n = _chisel_noise(phi, seed)
            rr = r + dr_amp * n
            zz = min(0.0, z + dz_amp * _chisel_noise(phi, seed + 3.1))
            ring.append(Vector((rr * math.cos(phi), rr * math.sin(phi), zz)))
        rings.append(ring)
    # Bottom center pole at EXACT (0, 0, -0.1400)
    rings.append([Vector((0.0, 0.0, -0.1400))])

    loft(bm, rings, MAT_STONE, cap0=False, cap1=False, closed=True, sharp_deg=28)


def unwrap_pedestal_dual_uv(obj: bpy.types.Object) -> None:
    """Clean planar-top + cylindrical-wall unwrap with minimal distortion and generous UV fill, plus UVTile."""
    me = obj.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")

    # Mark crisp circular seams at top rim, tier step, and bottom rim + one back seam (+Y)
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) > math.radians(38.0):
                e.seam = True
            else:
                v0, v1 = e.verts[0].co, e.verts[1].co
                # Single radial seam along +Y on vertical walls
                if v0.y > 0.35 and v1.y > 0.35 and abs(v0.x) < 0.025 and abs(v1.x) < 0.025:
                    e.seam = True
    bm.to_mesh(me)
    bm.free()

    for o in bpy.context.scene.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(48.0),
        island_margin=0.005,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    try:
        bpy.ops.uv.average_islands_scale()
    except Exception:
        pass
    bpy.ops.uv.pack_islands(rotate=True, margin=0.005)
    bpy.ops.object.mode_set(mode="OBJECT")

    build_uv_tile(obj)


def build_pedestal_bake_materials(obj: bpy.types.Object) -> List[MaterialSpecBuilder]:
    """Real Rock058 CC0 2K stone calibrated to #46494D dark charcoal plinth with subtle dusty
    beveled edge wear & chiseled crevice contrast for crisp Marmoreal readability."""
    bible = load_bible()["materials"]["MAT_Pedestal_Stone"]
    obj.data.materials.clear()
    mat = bpy.data.materials.new("MAT_Pedestal_Stone_Bake")
    obj.data.materials.append(mat)
    bs = MaterialSpecBuilder(mat)

    base_stone, rough_stone, met_stone, rock_micro = bs.cc0_pbr_inputs(
        "stone_pedestal",
        "#3D4044",  # calibrated dark charcoal stone (#46494D with dusty edge wear)
        tuple(bible["roughness_range"]),  # [0.74, 0.92]
        metallic=0.0,
        tile_scale_m=0.62,
        albedo_variation=0.52,
        micro_bump_strength=0.68,
        micro_bump_dist=0.0048,
    )

    # Geometric pointiness + subtle top/rim dusty stone edge highlights (matches alice-front.png plinth!)
    geo = bs.node("ShaderNodeNewGeometry")
    edge_wear = bs.math("MULTIPLY", bs.math("SUBTRACT", geo.outputs["Pointiness"], 0.506, clamp=True), 8.5, clamp=True)
    crevice = bs.math("MULTIPLY", bs.math("SUBTRACT", 0.498, geo.outputs["Pointiness"], clamp=True), 8.0, clamp=True)

    # Subtle radial stone marbling / dust variation on the standing top surface
    tc = bs.node("ShaderNodeTexCoord")
    noise = bs.node("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.5
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    bs.link(tc.outputs["Object"], noise.inputs["Vector"])

    # Combine noise breakup with edge wear so stone rims look authentically hand-carved, never uniform CGI lines
    wear_broken = bs.math("MULTIPLY", edge_wear, bs.math("ADD", 0.55, bs.math("MULTIPLY", noise.outputs["Fac"], 0.70)), clamp=True)

    dust_hi_rgb = hex_to_linear_rgb("#6C7178")   # dusty light-slate chiseled rim highlight
    crev_dk_rgb = hex_to_linear_rgb("#2C2F33")   # deep slate recess (never crushed pure black!)

    bc1 = bs.mix_color("MIX", bs.math("MULTIPLY", wear_broken, 0.55, clamp=True), base_stone, (*dust_hi_rgb, 1.0))
    bc_final = bs.mix_color("MIX", bs.math("MULTIPLY", crevice, 0.50, clamp=True), bc1, (*crev_dk_rgb, 1.0))

    # Secondary coarse stone chisel micro-normal layered cleanly over Rock058 scan
    chisel_bump = bs.node("ShaderNodeBump")
    chisel_bump.inputs["Strength"].default_value = 0.28
    chisel_bump.inputs["Distance"].default_value = 0.0022
    bs.link(noise.outputs["Fac"], chisel_bump.inputs["Height"])
    if rock_micro is not None:
        bs.link(rock_micro, chisel_bump.inputs["Normal"])
    bs.link(chisel_bump.outputs["Normal"], bs.bsdf.inputs["Normal"])

    # Roughness: slightly smoother polished dust on exposed edges (0.70), rougher in carved crevices (0.93)
    rgh_final = bs.math(
        "ADD",
        bs.math("SUBTRACT", rough_stone, bs.math("MULTIPLY", wear_broken, 0.08)),
        bs.math("MULTIPLY", crevice, 0.07),
        clamp=True,
    )

    bs.sockets = {
        "bc": bc_final,
        "roughness": rgh_final,
        "metallic": met_stone,
        "ao_mult": None,
    }
    return [bs]


def main() -> None:
    reset_scene()
    bm = new_bm()
    build_pedestal(bm)

    obj = finalize_and_create(bm, "SM_Alice_Pedestal", sharp_deg=28.0)
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)

    builders = build_pedestal_bake_materials(obj)
    unwrap_pedestal_dual_uv(obj)

    report = audit_mesh(obj, tex_res=2048, min_tris=1200, max_tris=2600)
    # Verify exact Z = 0.0000 top standing plane!
    assert abs(report["bbox_max_m"][2] - 0.0) < 1e-4, f"Pedestal top Z != 0.000: {report['bbox_max_m'][2]}"

    baked = bake_pbr_textures(
        obj,
        builders,
        prefix="Pedestal",
        res=2048,
        ao_distance=0.18,
        ao_samples=96,
        worker_name="weapons-props",
    )
    # Remove unused metallic file for dielectric stone if desired, or keep; wire dielectric metallic=0.0
    wire_final_baked_materials(
        obj,
        slot_names=["MAT_Pedestal_Stone"],
        baked=baked,
        specular_by_slot=[0.25],
        use_metallic_map=False,
    )

    blend_path = EXPORT_DIR / "Pedestal.blend"
    save_clean_blend(obj, blend_path)

    (WORK_DIR / "pedestal_audit.json").write_text(
        json.dumps({"audit": report, "textures": {k: str(v) for k, v in baked.items()}}, indent=2),
        encoding="utf-8",
    )
    print("[Pedestal] DONE", flush=True)


if __name__ == "__main__":
    main()
