#!/usr/bin/env python3
"""Fast visual close-up comparison of Quantum AAA Head + NoEdge CC4 Hair/Brows + Male Anatomy Sculpt."""
import math
from pathlib import Path

import bpy
from mathutils import Euler, Vector

EXT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\angel-modular\external_sources")
OUT = Path(r"c:\Users\ren\WebstormProjects\unmached\unmached\art\experiments\angel-modular\work\head_top3_closeup.png")


def make_pbr_mat(name, bc_path=None, nrm_path=None, op_path=None, rough=0.50, base_col=(0.8, 0.7, 0.65, 1.0)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = base_col
    bs.inputs["Roughness"].default_value = rough
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    if bc_path and Path(bc_path).is_file():
        td = nt.nodes.new("ShaderNodeTexImage")
        td.image = bpy.data.images.load(str(bc_path), check_existing=True)
        nt.links.new(td.outputs["Color"], bs.inputs["Base Color"])
        if op_path == "ALPHA":
            nt.links.new(td.outputs["Alpha"], bs.inputs["Alpha"])
    if op_path and op_path != "ALPHA" and Path(op_path).is_file():
        to = nt.nodes.new("ShaderNodeTexImage")
        to.image = bpy.data.images.load(str(op_path), check_existing=True)
        to.image.colorspace_settings.name = "Non-Color"
        nt.links.new(to.outputs["Color"], bs.inputs["Alpha"])
    if nrm_path and Path(nrm_path).is_file():
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(str(nrm_path), check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return mat


def bbox_world(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    return (
        Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
        Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))),
    )


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1500
    sc.render.resolution_y = 650
    sc.render.filepath = str(OUT)

    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.85

    # Check NoEdge hair textures on disk
    ne_tex_root = EXT / "hair_noedge" / "textures" / "textures"
    ne_hair_files = sorted(str(p.relative_to(ne_tex_root)) for p in ne_tex_root.rglob("*") if p.is_file() and ("hair" in p.name.lower() or "bushy" in p.name.lower() or "scalp" in p.name.lower()))
    print("NOEDGE_HAIR_FILES:", ne_hair_files, flush=True)

    # 1. LEFT: Quantum SKM_Body_Full (or SKM_Character) Head with real 4K PBR!
    qdir = EXT / "head_quantum" / "fbx" / "FBX"
    qtex = EXT / "head_quantum" / "textures" / "PBR_Textures" / "Body"
    for cand in ("SKM_Body_Full.fbx", "SKM_Character.fbx"):
        before = set(bpy.data.objects)
        try:
            bpy.ops.import_scene.fbx(filepath=str(qdir / cand))
            bpy.context.view_layer.update()
            added = [o for o in bpy.data.objects if o not in before]
            qmeshes = [o for o in added if o.type == "MESH"]
            keep_q = [o for o in qmeshes if o.name in ("Head", "Eye.001", "Eyelashes.001")]
            for o in list(qmeshes):
                if o not in keep_q:
                    bpy.data.objects.remove(o, do_unlink=True)
            qmeshes = keep_q
            added = [o for o in bpy.data.objects if o not in before]
            print(f"QUANTUM {cand} HEAD OK:", [(o.name, len(o.data.polygons)) for o in qmeshes], flush=True)
            m_qh = make_pbr_mat("QH", qtex / "T_Head_BaseColor.png", qtex / "T_Head_Unity_Normal.png", rough=0.48)
            m_qe = make_pbr_mat("QE", qtex / "T_Eyeball_BaseColor.png", qtex / "T_Eyeball_Unity_Normal.png", rough=0.10)
            m_ql = make_pbr_mat("QL", qtex / "T_Eyelashesh_BaseColor.png", None, "ALPHA", rough=0.45)
            for o in qmeshes:
                for i, ms in enumerate(o.material_slots):
                    mn = ms.material.name.lower() if ms.material else ""
                    if "eye" in mn and "lash" not in mn:
                        o.data.materials[i] = m_qe
                    elif "lash" in mn:
                        o.data.materials[i] = m_ql
                    elif "head" in mn:
                        o.data.materials[i] = m_qh
                    else:
                        o.data.materials[i] = m_qh
            bmin, bmax = bbox_world(qmeshes)
            pq = bpy.data.objects.new("PQ", None)
            sc.collection.objects.link(pq)
            for o in added:
                if o.parent is None:
                    o.parent = pq
            # Frame head region (top 22% of character!)
            head_h = (bmax.z - bmin.z) * 0.19 if (bmax.z - bmin.z) > 0.8 else (bmax.z - bmin.z)
            sq = 0.30 / max(head_h, 1e-4)
            cz = bmax.z - head_h * 0.55
            pq.scale = (sq, sq, sq)
            pq.location = (-0.42 - (bmin.x + bmax.x) * 0.5 * sq, -(bmin.y + bmax.y) * 0.5 * sq, -cz * sq)
            break
        except Exception as exc:
            print(f"QUANTUM {cand} ERR: {exc}", flush=True)

    # 2. MIDDLE: NoEdge CC4 Head + Hair_ + Male_Bushy (beard deleted!)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(EXT / "hair_noedge" / "fbx" / "fbx Fome.fbx"))
    bpy.context.view_layer.update()
    added_names = [o.name for o in bpy.data.objects if o not in before]
    for nm in list(added_names):
        o = bpy.data.objects.get(nm)
        if o and o.type == "MESH" and any(k in o.name.lower() for k in ("chin", "beard", "mustache", "stubble", "boxer", "occlusion", "tearline", "tongue")):
            bpy.data.objects.remove(o, do_unlink=True)
    added = [bpy.data.objects[nm] for nm in added_names if nm in bpy.data.objects]
    tdir = ne_tex_root / "maya.fbm"
    # Find hair opacity map anywhere in ne_tex_root
    hair_op = next((p for p in ne_tex_root.rglob("*") if p.is_file() and "hair" in p.name.lower() and ("opac" in p.name.lower() or "alpha" in p.name.lower())), None)
    print("NOEDGE_HAIR_OPACITY:", hair_op, flush=True)

    m_nh = make_pbr_mat("NH_Hair", tdir / "sm_2_m_hair_a_Transparency_Diffuse.png", tdir / "sm_2_m_hair_a_Transparency_Normal.png", hair_op or "ALPHA", rough=0.45, base_col=(0.06, 0.05, 0.05, 1.0))
    m_nb = make_pbr_mat("NH_Brow", tdir / "Male_Bushy_Transparency_Diffuse.png", None, tdir / "Male_Bushy_Transparency_Opacity.jpg", rough=0.55)
    m_ns = make_pbr_mat("NH_Skin", None, tdir / "Std_Skin_Head_Normal.png", None, rough=0.48, base_col=(0.76, 0.64, 0.58, 1.0))
    m_ne = make_pbr_mat("NH_Eye", tdir / "Std_Eye_L_Diffuse.jpg", None, None, rough=0.10)
    m_nsc = make_pbr_mat("NH_Scalp", tdir / "Scalp1_Transparency_Diffuse.jpg", None, tdir / "Scalp1_Transparency_Opacity.jpg", rough=0.55)
    for o in added:
        if o.type != "MESH":
            continue
        for i, ms in enumerate(o.material_slots):
            mn = ms.material.name.lower() if ms.material else ""
            if "hair" in mn:
                o.data.materials[i] = m_nh
            elif "bushy" in mn:
                o.data.materials[i] = m_nb
            elif "scalp" in mn:
                o.data.materials[i] = m_nsc
            elif "eye" in mn or "cornea" in mn:
                o.data.materials[i] = m_ne
            else:
                o.data.materials[i] = m_ns
    n_hair = next((o for o in added if o.type == "MESH" and "hair" in o.name.lower()), None)
    bmin_n, bmax_n = bbox_world([n_hair] if n_hair else [o for o in added if o.type == "MESH"])
    pn = bpy.data.objects.new("PN", None)
    sc.collection.objects.link(pn)
    for o in added:
        if o.parent is None:
            o.parent = pn
    sn = 0.28 / max(bmax_n.z - bmin_n.z, 1e-4)
    pn.scale = (sn, sn, sn)
    pn.location = (0.0 - (bmin_n.x + bmax_n.x) * 0.5 * sn, -(bmin_n.y + bmax_n.y) * 0.5 * sn, -(bmin_n.z + bmax_n.z) * 0.5 * sn + 0.04)

    # 3. RIGHT: Male Anatomy Sculpt Head close-up!
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(EXT / "head_sculpt" / "male_anatomy.fbx"))
    bpy.context.view_layer.update()
    added = [o for o in bpy.data.objects if o not in before]
    smeshes = [o for o in added if o.type == "MESH"]
    bmin_s, bmax_s = bbox_world(smeshes)
    ps = bpy.data.objects.new("PS", None)
    sc.collection.objects.link(ps)
    for o in added:
        if o.parent is None:
            o.parent = ps
    head_hs = (bmax_s.z - bmin_s.z) * 0.145
    ss = 0.30 / max(head_hs, 1e-4)
    czs = bmax_s.z - head_hs * 0.52
    ps.scale = (ss, ss, ss)
    ps.location = (0.42 - (bmin_s.x + bmax_s.x) * 0.5 * ss, -(bmin_s.y + bmax_s.y) * 0.5 * ss, -czs * ss)

    # Lights + Camera
    for name, loc, rot, e, sz in (
        ("Key", (0.5, -1.6, 0.7), (65, 0, 18), 110, 0.8),
        ("Fill", (-0.9, -1.5, 0.3), (75, 0, -28), 55, 1.1),
        ("Rim", (0.0, 1.2, 0.8), (118, 0, 0), 70, 0.9),
    ):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = e
        ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = Euler(tuple(math.radians(a) for a in rot), "XYZ")
        sc.collection.objects.link(lo)

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 68.0
    co = bpy.data.objects.new("Cam", cd)
    co.location = Vector((0.0, -1.65, 0.01))
    co.rotation_euler = Euler((math.radians(89.5), 0.0, 0.0), "XYZ")
    sc.collection.objects.link(co)
    sc.camera = co
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
