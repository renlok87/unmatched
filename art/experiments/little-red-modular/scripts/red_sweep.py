"""Adversarial audit of the packed .blend. Evaluate each co-visible pair at 96 Hz.

Fur stitched into the collar, shirt turnbacks and hair roots
are not free surfaces. Keep their raw intersections visible in the report.
"""

import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from red_output import write_text  # noqa: E402
from red_design import CLIPS, ROOT, MESH, SKINS, SLOTS
from red_cloth import CAPE, YOKE, positions
from red_hands import GripAudit
from red_drape import DrapeAudit
from red_reopen import check_master

MASTER = ROOT / "work/little_red_dressed_master.blend"
REPORT = ROOT / "work/interframe_qa.json"
MOUNTED = {
    "Blouse/Bodice": "Torso underlap inside the leather facing only",
    "Bodice/Skirt": "Waistband under the belt",
    "Cape/Hood": "Turned collar and clasp",
    "Cape/WolfTrim": "Yoke edging, pile roots, sewn emblem",
    "Hood/WolfTrim": "Fur along hood seam",
}
SUBSTEPS = 4


def world(ob):
    xf = np.asarray(ob.matrix_world)
    return positions(ob) @ xf[:3, :3].T + xf[:3, 3]


def stitched_areas(faces, slots, rest):
    """Recover the sewn panels and facings inside their exported objects."""

    def pick(key, *labels):
        return np.asarray(faces[key])[np.isin(slots[key], labels)]

    # Solidify duplicates the pattern vertices once, before adding piping.
    front = (YOKE[0] + 1) * (YOKE[1] + 1)
    span = front + (CAPE[0] + 1) * (CAPE[1] + 1)
    sheet = pick("Cape", "Wool")
    yoke = sheet[(sheet % span < front).all(axis=1)]
    tail = sheet[(sheet % span >= front).all(axis=1)]
    if not len(tail) or not len(yoke) or len(sheet) != len(yoke) + len(tail):
        raise ValueError("Cannot recover both cut panels")
    c, a = rest["Cape"], rest["Apron"]
    ivory = pick("Apron", "Ivory")
    cord = pick("Cape", "WoolEdge")
    # Four rolled mantle edges are authored last. Each capped 7-sided tube yields
    # 14 triangles per ring. The back has four bindings and one row of 4-sided stitches.
    hem = 14 * (2 * (YOKE[0] + 1) + 2 * (YOKE[1] + 1))
    if len(cord) != hem + 14 * (2 * (CAPE[0] + 1) + 2 * (CAPE[1] + 1)) + 16 * CAPE[0]:
        raise ValueError("Unexpected binding topology")
    mantle = np.concatenate((yoke, cord[-hem:]))
    neckline = (abs(c[mantle][:, :, 0]) < 0.06).all(axis=1) & (c[mantle][:, :, 1] < -0.04).all(axis=1)
    panel = pick("Apron", "Apron")
    groups = {
        "mantle": ("Cape", mantle),
        "back": ("Cape", np.concatenate((tail, cord[:-hem]))),
        "clasp": ("Cape", pick("Cape", "Bronze", "Brass")),
        "facing": ("Cape", mantle[neckline]),
        "sash": ("Apron", ivory[(a[ivory][:, :, 2] > 0.94).all(axis=1)]),
        "panel": ("Apron", panel[(a[panel][:, :, 2] > 0.92).all(axis=1)]),
    }
    parts = {}
    for label, (piece, tri) in groups.items():
        if not len(tri):
            raise ValueError(label)
        # Only the boundary strips of the two long panels can touch one another.
        if label == "back":
            tri = tri[(c[tri][:, :, 2] > 1.03).any(axis=1)]
        idx, inv = np.unique(tri.ravel(), return_inverse=True)
        parts[label] = (piece, idx, inv.reshape(tri.shape).tolist())
    return parts


STITCHES = (
    ("mantle", "back"),
    ("mantle", "hood"),
    ("clasp", "facing"),
    ("sash", "panel"),
    ("sash", "ribbon"),
)


def seam_contacts(parts, pose, hood, ribbon):
    # The turned edge can keep both panels in contact when the two sheets
    # alone no longer cross. Only use it if it moves with its own panel.
    trees = {
        k: BVHTree.FromPolygons(pose[ob][idx].tolist(), tri, all_triangles=True)
        for k, (ob, idx, tri) in parts.items()
    }
    trees.update(hood=hood, ribbon=ribbon)
    return {x + "/" + y: len(trees[x].overlap(trees[y])) for x, y in STITCHES}


def scan():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER))
    scene = bpy.context.scene
    rig = bpy.data.objects["ARM_Hero_Master"]
    meshes = {k: bpy.data.objects[n] for k, n in MESH.items()}
    source = hashlib.sha256(MASTER.read_bytes()).hexdigest()
    for s in ("l", "r"):
        pin = rig.data.bones["ik_foot_" + s]
        if pin.parent.name != "root" or rig.data.bones["foot_" + s].parent.name != "calf_" + s:
            raise RuntimeError("Invalid ankle parent or toe pin")
    masks = []
    for i, s in enumerate(SKINS):
        rig["LittleRedSkin"] = i
        rig.update_tag()
        bpy.context.view_layer.update()
        active = {k for k, o in meshes.items() if not o.hide_render}
        if set(meshes) - active != set(s["hiddenParts"]):
            raise ValueError(s)
        masks.append(active)
    # Enable even the alternative hair and fur for the duration of this read-only scan.
    for ob in meshes.values():
        if ob.animation_data:
            for d in ob.animation_data.drivers:
                if d.data_path in ("hide_render", "hide_viewport"):
                    d.mute = True
        ob.hide_set(False)
        ob.hide_render = ob.hide_viewport = False
        ob.update_tag()
    bpy.context.view_layer.update()
    pairs = [(a, b) for a, b in combinations(meshes, 2) if any({a, b} <= m for m in masks)]
    if len(pairs) != 87:
        raise ValueError("Unexpected wardrobe contents")
    faces = {}
    slots = {}
    rest = {k: positions(o) for k, o in meshes.items()}
    # Keep the complete armhole inset where the sleeve meets the gathered
    # neckline. Check free fabric against exposed arms beyond the two shoulders.
    shoulder = min(abs(rig.data.bones["upperarm_" + s].head_local.x) for s in "lr")
    body = meshes["Body"]
    for k, ob in meshes.items():
        ts = [t for t in ob.data.loop_triangles if SLOTS[k][t.material_index] not in ("Covered", "Shell")]
        faces[k] = [t.vertices[:] for t in ts]
        slots[k] = np.array([SLOTS[k][t.material_index] for t in ts])
        if k == "Blouse":
            free = np.array(
                [bool(ob.data.attributes["free_fabric"].data[t.polygon_index].value) for t in ts]
            )
        if k == "Body":
            arms = (np.abs(rest["Body"][np.asarray(faces[k]), 0]) > shoulder).any(axis=1)
    if free.sum() < 10000 or arms.sum() < 1000:
        raise ValueError("Missing sleeve test region")
    # The tie belongs to the apron mesh. A per-object broad phase misses
    # this internal collision when a folded knee drives the apron forward.
    panel = [f for f, m in zip(faces["Apron"], slots["Apron"]) if m == "Apron"]
    ribbons = [f for f, m in zip(faces["Apron"], slots["Apron"]) if m == "Ribbon"]
    if min(len(panel), len(ribbons)) < 500:
        raise ValueError("Insufficient apron coverage")
    # Do not count a cuff touching an armhole as a free sleeve, or a metal
    # band passing through the neckline as a permissible bodice underlap.
    tie_part = np.isin(slots["Bodice"], ["Brass", "Belt"]) & (
        rest["Bodice"][np.asarray(faces["Bodice"]), 2].min(axis=1) > 1.48
    )
    eye_mid = np.mean([rig.data.bones["eye_" + s].head_local[:] for s in "lr"], axis=0)
    center = rest["Body"][np.asarray(faces["Body"])].mean(axis=1) - eye_mid
    # Forelocks are distinct from eyebrow and eyelash cards. Guard the
    # medial eye sockets, mouth, nose and chin using rest-space triangle IDs.
    front = (abs(center[:, 0]) < 0.049) & (center[:, 1] < 0.013)
    front &= (center[:, 2] > -0.108) & (center[:, 2] < 0.011)
    if tie_part.sum() != 792 or front.sum() < 10000:
        raise ValueError("Missing braid or face check region")
    seams = stitched_areas(faces, slots, rest)
    drape = DrapeAudit(faces, slots)
    control = GripAudit(body, meshes, json.loads((ROOT / "export/fbx/sockets_ue5.json").read_bytes()))
    bverts = rest["Boots"]
    sides = [bverts[:, 0] < 0, bverts[:, 0] > 0]
    baseline = world(meshes["Pedestal"])[:, 2].max()
    if abs(baseline - 0.21) > 1e-5:
        raise ValueError("Unexpected deck height")
    result = dict(
        status="PENDING",
        master_sha256=source,
        sample_hz=24 * SUBSTEPS,
        skin_count=len(masks),
        pair_count=len(pairs),
        pairs=[a + "/" + b for a, b in pairs],
        attachment_seams=MOUNTED,
        other_contacts=[
            "Sole/slate contact within 0.10 mm",
            "Neck opening and inset armholes",
            "Scalp roots, brows and lashes",
        ],
        clips={},
        p0_failures=[],
    )
    result["surface_counts"] = dict(
        free_sleeve=int(free.sum()),
        arms=int(arms.sum()),
        ring=int(tie_part.sum()),
        central_face=int(front.sum()),
        panel=len(panel),
        ties=len(ribbons),
    )
    inner = np.flatnonzero(slots["Skirt"] == "Petticoat")
    outer = np.flatnonzero(slots["Skirt"] == "Skirt")
    if not len(inner) or not len(outer):
        raise ValueError("Missing skirt layers")
    layers = [np.asarray(faces["Skirt"])[ii].tolist() for ii in (inner, outer)]
    failures = result["p0_failures"]
    total = 0
    for key, cfg in CLIPS.items():
        rig.animation_data.action = bpy.data.actions["Anim_LittleRed_" + key]
        hits = {}
        contacts = {}
        # Rotation-independent footprint in the same frame as the slate.
        # Include the gripped objects and every wardrobe variant, not the VFX.
        radial = {k: 0.0 for k in meshes}
        errors = [0.0, 0.0]
        low = 1e5
        edge = 0
        samples = cfg["frames"] * SUBSTEPS + 1
        for i in range(samples):
            scene.frame_set(i // SUBSTEPS, subframe=(i % SUBSTEPS) / SUBSTEPS)
            dg = bpy.context.evaluated_depsgraph_get()
            p = {k: world(o.evaluated_get(dg)) for k, o in meshes.items()}
            if any(not np.isfinite(q).all() for q in p.values()):
                raise ValueError((key, i))
            trees = {
                k: BVHTree.FromPolygons(p[k].tolist(), f, all_triangles=True) for k, f in faces.items()
            }
            surface = BVHTree.FromPolygons(p["Apron"].tolist(), panel, all_triangles=True)
            tie = BVHTree.FromPolygons(p["Apron"].tolist(), ribbons, all_triangles=True)
            for name, count in seam_contacts(seams, p, trees["Hood"], tie).items():
                contacts[name] = min(count, contacts.get(name, count))
                if count == 0 and len(failures) < 32:
                    failures.append([key, i / SUBSTEPS, name, "detached"])
            inside, outside = [
                BVHTree.FromPolygons(p["Skirt"].tolist(), subset, all_triangles=True) for subset in layers
            ]
            crossing = inside.overlap(outside)
            if crossing and len(failures) < 32:
                failures.append([key, i / SUBSTEPS, "Skirt/Petticoat", len(crossing)])
            if key == "Idle" and i == 15 * SUBSTEPS:
                top = max(float(p[k][:, 2].max()) for k in ("Body", "Hood", "HairBare"))
                result["bounds_top_uu"] = round(top * 100, 4)
            internal = tie.overlap(surface)
            if internal:
                label = "WaistRibbon/ApronPanel"
                hits[label] = max(hits.get(label, 0), len(internal))
                if len(failures) < 32:
                    failures.append([key, i / SUBSTEPS, label, len(internal)])
            for a, b in pairs:
                xx = trees[a].overlap(trees[b])
                if not xx:
                    continue
                label = a + "/" + b
                hits[label] = max(hits.get(label, 0), len(xx))
                if label in MOUNTED and label != "Blouse/Bodice":
                    continue
                index = np.asarray(xx)
                ia, ib = index[:, 0], index[:, 1]
                if label == "Blouse/Bodice":
                    invalid = np.any(tie_part[ib])
                elif label == "Body/Blouse":
                    invalid = np.any(arms[ia] & free[ib])
                elif a == "Body" and b.startswith("Hair"):
                    invalid = not set(slots[a][ia]) <= {"Head", "Lashes"}
                    invalid |= np.any(front[ia] & (slots[b][ib] == "Hair"))
                elif label == "Boots/Pedestal":
                    invalid = set(slots[a][ia]) != {"Sole"} or set(slots[b][ib]) != {"Slate"}
                else:
                    invalid = True
                if invalid and len(failures) < 32:
                    failures.append([key, i / SUBSTEPS, label, len(xx)])
            control.sample(rig, p["Body"])
            drape.sample(p, key, i / SUBSTEPS)
            for name, q in p.items():
                radius_sq = float((q[:, 0] ** 2 + q[:, 1] ** 2).max())
                radial[name] = max(radial[name], radius_sq)
            shoes = p["Boots"]
            for side, mask in enumerate(sides):
                e = abs(float(shoes[mask, 2].min() - baseline)) * 1000
                errors[side] = max(errors[side], e)
            near = shoes[shoes[:, 2] < baseline + 0.015]
            edge = max(edge, float(np.linalg.norm(near[:, :2], axis=1).max()) * 100)
            low = min(
                low,
                min(
                    float(p[k][:, 2].min() - baseline) * 1000
                    for k in ("Skirt", "Cape", "Apron", "Basket", "Axe")
                ),
            )
            total += 1
        if max(errors) >= 0.1 or edge >= 50 or low < 0:
            failures.append([key, "plinth", errors, edge, low])
        result["clips"][key] = dict(
            samples=samples,
            sole_error_mm=[round(v, 6) for v in errors],
            max_contact_radius_cm=round(edge, 5),
            min_clearance_mm=round(low, 5),
            radial_extent_cm={k: round(100 * r**0.5, 4) for k, r in radial.items()},
            peak_triangle_pairs=hits,
            minimum_seam_contacts=contacts,
        )
        print(key, errors, edge, low, "issues", failures[:4], flush=True)
    result["drape"] = drape.report()
    if drape.hits:
        failures.extend([[k, "continuous cloth self-intersection", h] for k, h in drape.hits.items()])
    if min(drape.tip_drop) < 65:
        failures.append(["LungeAttack", 7, "bow collapsed in contact pose", drape.tip_drop])
    result["grips"] = control.report
    for label, grip in control.report.items():
        if (
            grip["samples"] != total
            or grip["prop_overlap_pairs"]
            or grip["interdigital_overlap_pairs"]
            or max(grip["max_contact_gap_mm"].values()) >= 2
        ):
            failures.append([label, "fingers", grip])
    if source != hashlib.sha256(MASTER.read_bytes()).hexdigest() or total != 839:
        raise ValueError("Incomplete scan")
    result.update(
        status="PASS" if not failures else "REWORK",
        samples=total,
        pair_samples=total * len(pairs),
        ribbon_panel_samples=total,
        skirt_layer_samples=total,
        stitched_attachment_checks=total * len(STITCHES),
        braid_tie_checks=total * 3,
        facial_clearance_checks=total * 2,
        p0_count=len(failures),
    )
    write_text(REPORT, json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise ValueError(failures[:4])
    print("LittleRed checked", total, total * len(pairs), flush=True)


if __name__ == "__main__":
    check_master()
    scan()
