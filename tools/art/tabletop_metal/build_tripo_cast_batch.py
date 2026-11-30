"""Build tabletop casts from checksummed H2 GLBs.

Run with Blender in background mode. The standard cast exporter supplies the
dedicated root, neutral Idle, and round hero or sidekick base used by the viewer.
"""

import argparse
import json
import sys
from pathlib import Path

import bmesh
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_source_cast_batch as exporter  # noqa: E402

preview = exporter.preview
CASTS = {
    "Alice": {
        "asset_id": "ASSET-ALICE-001",
        "filename": "alice-h2-tripo-ea4da65a-parts11.glb",
        "sha256": "117688c8dfd5273d4386238dcfeca06e0142ea4a744dace5d87d4e0c3ca6672f",
        "base": 3,
        "head": 2,
        "contacts": {"left_foot": (7,), "right_foot": (6,)},
        "weapon": {"sword": (8,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Faith": {
        "asset_id": "ASSET-FAITH-001",
        "filename": "faith-h2-tripo-7898e416-parts11.glb",
        "sha256": "3d9ee2958e36a9136e5febcc7cdb1adf986125a60b4b50fac5d6011060eb44fb",
        "base": 0,
        "head": 2,
        "contacts": {"left_foot": (4,), "right_foot": (5,)},
        "weapon": {"stake": (7,)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "Huntsman": {
        "asset_id": "ASSET-HUNTSMAN-001",
        "filename": "huntsman-h2-tripo-196bc466-parts14.glb",
        "sha256": "7583b1d6ea7853e28611742e16f55e8c063a4ee352f9c49b91e1429879012b5a",
        "base": 5,
        "head": 3,
        "contacts": {"left_foot": (8,), "right_foot": (9,)},
        "weapon": {"axe": (4, 13)},
        "axe": (4,),
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "TheGenie": {
        "asset_id": "ASSET-THE-GENIE-001",
        "filename": "the-genie-h2-tripo-c6feec77-parts1.glb",
        "sha256": "686070bf5d5d1c22abc4daca3424c99d4e91402ffea510f7efe6ad300b09930d",
        "single_mesh": True,
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Bigfoot": {
        "asset_id": "ASSET-BIGFOOT-001",
        "filename": "bigfoot-h2-tripo-eda22aca-parts15.glb",
        "sha256": "025d99ed4459d7cb8f108617b76f41fd0f5e4d337576ed11e0e340828d5a5c35",
        "base": 6,
        "head": 2,
        "contacts": {"left_foot": (8,), "right_foot": (9,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "RobinHood": {
        "asset_id": "ASSET-ROBIN-HOOD-001",
        "filename": "robin-hood-h2-tripo-9b24d073-parts16.glb",
        "sha256": "d88208813f5e4a68f68728ca555862d2c5f16f41f6c2cabd62b96e61b56b7683",
        "base": 5,
        "head": 1,
        "contacts": {"left_foot": (6,), "right_foot": (7,)},
        "weapon": {"bow": (4,)},
        "weapon_side": "left",
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Chupacabra": {
        "asset_id": "ASSET-CHUPACABRA-001",
        "filename": "chupacabra-h2-tripo-055c4b72-parts17.glb",
        "sha256": "527c82b248738ec86adbd13c934155c25223cf225ead87b1370f89efdd129bd8",
        "base": 3,
        "head": 1,
        "contacts": {"left_foot": (7,), "right_foot": (6,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "BloodyMary": {
        "asset_id": "ASSET-BLOODY-MARY-001",
        "filename": "bloody-mary-h2-tripo-0f4d6979-parts16.glb",
        "sha256": "67edc374cf7ad7be68d6cc53fbe67cdd74246916c9f3ac0ec3611193636a4336",
        "base": 4,
        "head": 5,
        "contacts": {"left_foot": (12,), "right_foot": (11,)},
        "additional_support": {"gown_train": (1,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "SunWukong": {
        "asset_id": "ASSET-SUN-WUKONG-001",
        "filename": "sun-wukong-h2-tripo-22b33713-parts12.glb",
        "sha256": "78d8dade5c5684f9c2aeae29b94e9940f4cc24d55715ec746f088a848602b8d5",
        "base": 6,
        "head": 2,
        "contacts": {"left_foot": (3,), "right_foot": (8,), "staff": (5,)},
        "weapon": {"staff": (5,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Yennenga": {
        "asset_id": "ASSET-YENNENGA-001",
        "filename": "yennenga-h2-tripo-3faad1f5-parts17.glb",
        "sha256": "f10c07f28994e67941e288d7dfe9e757e9bac50114b6d54a8af6c73def5a20e2",
        "base": 6,
        "head": 1,
        "contacts": {"left_foot": (3, 16), "right_foot": (4,), "spear": (7,)},
        "weapon": {"spear": (7, 14)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "LittleRed": {
        "asset_id": "ASSET-LITTLE-RED-001",
        "filename": "little-red-h2-tripo-d6fc3621-parts14.glb",
        "sha256": "bcf0ce2cfca51d095bff3a21fe7ff7f4b451b40c286e13aa917ee3a8429345fd",
        "base": 3,
        "head": 2,
        "contacts": {"left_foot": (5,), "right_foot": (4,)},
        "weapon": {"axe": (8, 12)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "OdaNobunaga": {
        "asset_id": "ASSET-ODA-NOBUNAGA-001",
        "filename": "oda-nobunaga-h2-tripo-d18f3699-parts14.glb",
        "sha256": "5994020424c618a077b46224a91a4f1010c8389f6a37e54166c5b6de5713c4a9",
        "base": 4,
        "head": 2,
        "contacts": {"left_foot": (6,), "right_foot": (5,)},
        "weapon": {"katana": (12,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "TomoeGozen": {
        "asset_id": "ASSET-TOMOE-GOZEN-001",
        "filename": "tomoe-gozen-h2-tripo-30412ff0-parts11.glb",
        "sha256": "11bd262ffd989a43426a43de011cf7c4418a5c03a5e76c388bf88bbc800965d7",
        "base": 5,
        "head": 1,
        "contacts": {"left_foot": (3,), "right_foot": (2,), "naginata": (10,)},
        "weapon": {"naginata": (4, 10)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Blackbeard": {
        "asset_id": "ASSET-BLACKBEARD-001",
        "filename": "blackbeard-h2-tripo-6fa26c5c-parts16.glb",
        "sha256": "7a5668e52d06eecd19cf2c7506706c02c58c1fc9affcb82360e1f46d761f5f6d",
        "base": 2,
        "head": 3,
        "contacts": {"left_foot": (6,), "right_foot": (5,)},
        "weapon": {"cutlass": (9,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Ashigaru": {
        "asset_id": "ASSET-ASHIGARU-001",
        "filename": "ashigaru-h2-tripo-87452712-parts14.glb",
        "sha256": "22304d91c4a2e1ec238cfff2a7b8467b6c4acc7e5467192f0285af8012f7b1a6",
        "base": 6,
        "head": 10,
        "contacts": {"left_foot": (2,), "right_foot": (12,), "yari": (13,)},
        "weapon": {"yari": (3, 13)},
        "back_mount": {"part": 11, "center_blender_uu": (3.36, 4.41, 33.55), "radius_uu": 2.0, "forward_uu": 0.24},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "HarryHoudini": {
        "asset_id": "ASSET-HARRY-HOUDINI-001",
        "filename": "harry-houdini-h2-tripo-01c2eaed-parts11.glb",
        "sha256": "9b7fda6ee40487dc3c07b1c00ad98e673cb3d6fec5b33198e82cbed848b773d8",
        "base": 3,
        "head": 2,
        "contacts": {"left_foot": (8,), "right_foot": (9,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "BessHoudini": {
        "asset_id": "ASSET-BESS-HOUDINI-001",
        "filename": "bess-houdini-h2-tripo-85854262-parts15.glb",
        "sha256": "8a45dfdced7fa0fd2b427af526a62e2d748b56b1631bfa3ad5352686fcf2d71e",
        "base": 12,
        "head": 2,
        "contacts": {"left_foot": (4,), "right_foot": (6,)},
        "weapon": {"key_ring": (7,)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "PirateCrewman": {
        "asset_id": "ASSET-PIRATE-CREWMAN-001",
        "filename": "pirate-crewman-h2-tripo-384b17a2-parts14.glb",
        "sha256": "406c65ada5e8204d1200f591a7a5785466a54e32f290845f52ec617fe24b2f42",
        "base": 2,
        "head": 1,
        "contacts": {"left_foot": (9,), "right_foot": (10,)},
        "weapon": {"axe": (4, 13)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "Dracula": {
        "asset_id": "ASSET-DRACULA-001",
        "filename": "dracula-h2-tripo-629e3e8b-parts12.glb",
        "sha256": "3a9ffce275326d21bc3e3c4ea8f694e8b019b6174eafdd70f054f318d25270d2",
        "base": 2,
        "head": 5,
        "contacts": {"left_foot": (10,), "right_foot": (9,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "InvisibleMan": {
        "asset_id": "ASSET-INVISIBLE-MAN-001",
        "filename": "invisible-man-h2-tripo-62e01e95-parts16.glb",
        "sha256": "09111f4b2b59417255e7bc40c055c786a4df64945d3789872efa48e3f47fe320",
        "base": 2,
        "head": 5,
        "contacts": {"left_foot": (9,), "right_foot": (11,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "DrJekyll": {
        "asset_id": "ASSET-DR-JEKYLL-001",
        "filename": "dr-jekyll-h2-tripo-972947c0-parts15.glb",
        "sha256": "a31e5615a5de4442a2ee6812b8d708d5fd08428fd1e605c39d2088aa1b8ab1cb",
        "base": 3,
        "head": 5,
        "contacts": {"left_foot": (10,), "right_foot": (11,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "MrHyde": {
        "asset_id": "ASSET-MR-HYDE-001",
        "filename": "mr-hyde-h2-tripo-bd9bf674-parts13.glb",
        "sha256": "09c1501821cf6ddc5f0e4df870243f34ec85f1676476527816e91fa5fc2f15e7",
        "base": 6,
        "head": 5,
        "contacts": {"left_foot": (11,), "right_foot": (8,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "LittleJohn": {
        "asset_id": "ASSET-LITTLE-JOHN-001",
        "filename": "little-john-h2-tripo-96fafc3c-parts14.glb",
        "sha256": "5441c11328dc2805f01730f1dacde6f0d6bedb41fadb1c60f6b0ceaf290b943c",
        "base": 12,
        "head": 2,
        "contacts": {"left_foot": (4,), "right_foot": (5,), "staff": (3,)},
        "weapon": {"staff": (3, 13)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "Wiglaf": {
        "asset_id": "ASSET-WIGLAF-001",
        "filename": "wiglaf-h2-tripo-b69d95e7-parts23.glb",
        "sha256": "ca2c534019527ada88afeb17c969d2b7d3d97b28b5428865582fd7e190459ad0",
        "fused_pedestal": {"center_part": 21, "shoulder_cut_m": 0.043},
        "head": 13,
        "contacts": {"left_foot": (5,), "right_foot": (3,)},
        "weapon": {"axe": (9, 15)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "Hamlet": {
        "asset_id": "ASSET-HAMLET-001",
        "filename": "hamlet-h2-tripo-f936006e-parts13.glb",
        "sha256": "47b852cdb309f2d5686d3d0101bf51687072eb0fe89c50780c20f4201f78f712",
        "base": 4,
        "head": 2,
        "contacts": {"left_foot": (3,), "right_foot": (8,)},
        "weapon": {"rapier": (5,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "WilliamShakespeare": {
        "asset_id": "ASSET-WILLIAM-SHAKESPEARE-001",
        "filename": "william-shakespeare-h2-tripo-ec11338e-parts16.glb",
        "sha256": "0765e73ea98176ddd8f25c1e50b1e17401affd9d53dc4a29ebb8f5886e081bca",
        "base": 4,
        "head": 3,
        "contacts": {"left_foot": (8,), "right_foot": (9,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Pandora": {
        "asset_id": "ASSET-PANDORA-001",
        "filename": "pandora-h2-tripo-597e7e6c-parts16.glb",
        "sha256": "2beb3975a25c6c60aa137a801f990fe427b21de37a88464038bab9a2f822f68a",
        "base": 3,
        "head": 1,
        "contacts": {"left_foot": (13,), "right_foot": (4,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "WaywardSister": {
        "asset_id": "ASSET-WAYWARD-SISTER-001",
        "filename": "wayward-sister-h2-tripo-26542649-parts16.glb",
        "sha256": "59a1dba5f670a59dfcca552d377a76248b303f7814b0b831ea328d192d2e62e4",
        "base": 4,
        "head": 0,
        "contacts": {"left_foot": (9,), "right_foot": (8,), "staff": (12,)},
        "weapon": {"staff": (2, 12)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "WaywardSister2": {
        "asset_id": "ASSET-WAYWARD-SISTER-2-001",
        "filename": "wayward-sister-2-h2-tripo-a39e2406-parts13.glb",
        "sha256": "bad6bb1fa2537a173a45725c74cf1227f54972220a91ea151b4adf00774f3622",
        "base": 5,
        "head": 3,
        "contacts": {"left_foot": (10,), "right_foot": (8, 12), "staff": (1,)},
        # The left factory boot sits 0.499689 UU above the staff/right-sole plane.
        "contact_tolerance_uu": 0.50,
        "weapon": {"staff": (1,)},
        "weapon_side": "left",
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "WaywardSister3": {
        "asset_id": "ASSET-WAYWARD-SISTER-3-001",
        "filename": "wayward-sister-3-h2-tripo-7d572a0f-parts12.glb",
        "sha256": "28c1647fd15e3c29c2904b76c8885f5c07461ec73635ee45b9c747c488c4c81b",
        "base": 2,
        "head": 1,
        "contacts": {"left_foot": (6,), "right_foot": (7,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "AnnieChristmas": {
        "asset_id": "ASSET-ANNIE-CHRISTMAS-001",
        "filename": "annie-christmas-h2-tripo-11720176-parts13.glb",
        "sha256": "0b6abee776d37affba02ed4ccc726e5102dd333b94d6a2869e702f2fb59923f2",
        "base": 1,
        "head": 2,
        "contacts": {"left_foot": (6,), "right_foot": (7,), "pole": (4,)},
        "weapon": {"pole": (4,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "NikolaTesla": {
        "asset_id": "ASSET-NIKOLA-TESLA-001",
        "filename": "nikola-tesla-h2-tripo-930b120b-parts11.glb",
        "sha256": "127d365e52aaa4423ced11d800edfea21d5ad4c56e38fcd9da203d935c7f9aa4",
        "base": 1,
        "head": 2,
        "contacts": {"left_foot": (9,), "right_foot": (8,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "DrJillTrent": {
        "asset_id": "ASSET-DR-JILL-TRENT-001",
        "filename": "dr-jill-trent-h2-tripo-133d2c86-parts15.glb",
        "sha256": "e3fe8411a71e03ff36b3543dfee50aeb91188cea807eaddbc0713e1c6c040c7e",
        "base": 2,
        "head": 1,
        "contacts": {"left_foot": (8,), "right_foot": (6,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Titania": {
        "asset_id": "ASSET-TITANIA-001",
        "filename": "titania-h2-tripo-e67f5d7d-parts19.glb",
        "sha256": "11c7a22c57c5a763ddf13788356c55278702ee320ce802abf00335d769101e27",
        "base": 4,
        "head": 1,
        "contacts": {"left_foot": (2,), "right_foot": (2,)},
        # The two sandals and legs share source part 2; X separates their soles.
        "contact_x_sign": {"left_foot": 1, "right_foot": -1},
        "additional_support": {"gown_train": (0,)},
        "weapon": {"sprig": (6,)},
        "figure_top_uu": 55,
        "base_top_uu": 6,
    },
    "Charlie": {
        "asset_id": "ASSET-CHARLIE-001",
        "filename": "charlie-h2-tripo-6ce09548-parts15.glb",
        "sha256": "2e3d58a1fa894881b8df72d487b40f22e4cd1dbea435a4714be92d025905ff8a",
        # Part 1 holds the original disc and right boot. Its broad shoulder
        # peaks between 0.0325 and 0.0335 m; the measured cut clears the rim.
        "fused_boot_pedestal": {"contact": "right_foot", "shoulder_cut_m": 0.0348},
        "head": 6,
        "contacts": {"left_foot": (5,), "right_foot": (1,)},
        "weapon": {"pistol": (9,)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "Oberon": {
        "asset_id": "ASSET-OBERON-001",
        "filename": "oberon-h2-tripo-bc9e8ff7-parts14.glb",
        "sha256": "409ea7c3c69c331d45d71301201a84db050b66e6b114957c6acec87d90e2175f",
        "base": 2,
        "head": 1,
        "contacts": {"left_foot": (6,), "right_foot": (5,)},
        "weapon": {"staff": (3,)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "Daisy": {
        "asset_id": "ASSET-DAISY-001",
        "filename": "daisy-h2-tripo-31ab447e-parts10.glb",
        "sha256": "595d99769b588b26f00a62af352be022371a748e06f98441b4a0f1b30a14afea",
        "base": 2,
        "head": 1,
        "contacts": {"left_foot": (5,), "right_foot": (4,)},
        "weapon": {"wrench": (7,)},
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "ShakespeareActor": {
        "asset_id": "ASSET-SHAKESPEARE-ACTOR-001",
        "filename": "actor-h2-tripo-604aab5b-parts15.glb",
        "sha256": "2cc79fcf19cbb5ebafe9aa77d9e66dfb509dc8929d6c41cb408f7086c6113d95",
        "base": 2,
        "head": 10,
        "contacts": {"left_foot": (6,), "right_foot": (7,)},
        "weapon": {"half_mask": (9, 14)},
        "weapon_side": "left",
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
    "SisterWife": {
        "asset_id": "ASSET-SISTER-WIFE-001",
        "filename": "sister-wife-h2-tripo-d1f0e9f4-parts11.glb",
        "sha256": "59f6bd218dd06cad2716df9b7981bfebffeb86fe91560bbb5caa6b4166c89a1b",
        "base": 3,
        "head": 1,
        "gown_support": 0,
        "figure_top_uu": 45,
        "base_top_uu": 5,
    },
}
SOURCE_CONTACT_TOLERANCE_UU = 0.3
LAMP_CONTACT_BAND_M = 0.00018


def part_name(number):
    return f"tripo_part_{number}"


def vertices_for(parts, numbers):
    return np.concatenate([parts[part_name(number)] for number in numbers])


def load_source(args, spec, scene):
    relative = (Path("art/pipeline-candidates") / spec["asset_id"]
                / "20261127-h2-tripo/source" / spec["filename"])
    path = args.source or preview.REPO / relative
    sha = preview.core.sha256(path)
    if sha != spec["sha256"]:
        raise ValueError(f"{path.name} SHA-256 {sha} does not match the approved H2 source")
    parts = preview.import_parts(scene, path)
    source = {"path": relative.as_posix(), "sha256": sha, "bytes": path.stat().st_size}
    return parts, source


def make_lamp_anchors(vertices):
    low = vertices[np.abs(vertices[:, 2] - vertices[:, 2].min()) <= LAMP_CONTACT_BAND_M]
    if len(low) < 3:
        raise ValueError("The lamp bottom has fewer than three contact vertices")
    minimum = low[:, :2].min(axis=0)
    span = low[:, :2].max(axis=0) - minimum
    if (span <= 0).any():
        raise ValueError("The lamp bottom does not span both axes")
    # Choose points near the centre of each edge of the contact patch. Bare
    # X/Y extrema can be the same corner on a slightly rotated lamp.
    xy = (low[:, :2] - minimum) / span
    left = int(np.argmin(np.linalg.norm(xy - [1.0, 0.5], axis=1)))
    right = int(np.argmin(np.linalg.norm(xy - [0.0, 0.5], axis=1)))
    axis = low[left, :2] - low[right, :2]
    offset = low[:, :2] - low[right, :2]
    area_uu2 = abs(axis[0] * offset[:, 1] - axis[1] * offset[:, 0]) * 5_000
    front_candidates = np.flatnonzero(area_uu2 >= 0.3)
    if not len(front_candidates):
        raise ValueError("The lamp bottom has no broad three-point contact")
    front = int(front_candidates[np.argmin(np.linalg.norm(xy[front_candidates] - [0.5, 0.0], axis=1))])
    anchors = {
        "lamp_left": low[left].copy(),
        "lamp_right": low[right].copy(),
        "lamp_front": low[front].copy(),
    }
    check_lamp_span(anchors)
    return anchors


def check_lamp_span(anchors):
    left, right, front = [anchors[name][:2] for name in ("lamp_left", "lamp_right", "lamp_front")]
    width = float(np.linalg.norm(left - right)) * 100
    side, depth = left - right, front - right
    area = abs(float(side[0] * depth[1] - side[1] * depth[0])) * 5_000
    if width < 1.0 or area < 0.3:
        raise ValueError(f"Lamp contact is not broad: width {width:.3f} UU, triangle area {area:.3f} UU²")
    return {"span_uu": round(width, 4), "contact_triangle_uu2": round(area, 4)}


def connected_vertices(mesh, seed):
    for vertex in mesh.verts:
        vertex.tag = False
    group = [seed]
    seed.tag = True
    for vertex in group:
        for edge in vertex.link_edges:
            other = edge.other_vert(vertex)
            if not other.tag:
                other.tag = True
                group.append(other)
    return group


def source_contact_plane(obj, points, pedestal_bounds):
    """Measure the broad, upward-facing factory base shoulder on a single mesh."""
    count = len(obj.data.polygons)
    centers = np.empty(count * 3, dtype=np.float32)
    normals = centers.copy()
    areas = np.empty(count, dtype=np.float32)
    obj.data.polygons.foreach_get("center", centers)
    obj.data.polygons.foreach_get("normal", normals)
    obj.data.polygons.foreach_get("area", areas)
    centers, normals = centers.reshape(-1, 3), normals.reshape(-1, 3)
    shape = preview.bounds(points)
    height = float(shape[1, 2] - shape[0, 2])
    floor = float(shape[0, 2])
    center = pedestal_bounds.mean(axis=0)[:2]
    radii = (pedestal_bounds[1, :2] - pedestal_bounds[0, :2]) / 2
    relative_z = (centers[:, 2] - floor) / height
    radial = np.linalg.norm((centers[:, :2] - center) / radii, axis=1)
    candidates = ((normals[:, 2] > 0.85) & (radial > 0.68)
                  & (relative_z > 0.015) & (relative_z < 0.11))
    z, weight = centers[candidates, 2], areas[candidates]
    if not len(z) or float(weight.sum()) < float(np.prod(radii)) * 0.3:
        raise ValueError("No broad upward factory pedestal plane was measured")
    intervals = np.linspace(floor + 0.015 * height, floor + 0.11 * height, 39)
    weighted_area, _ = np.histogram(z, bins=intervals, weights=weight)
    peak = int(np.argmax(weighted_area))
    nearby = (z >= intervals[max(0, peak - 1)]) & (z <= intervals[min(len(intervals) - 1, peak + 2)])
    shoulder = float(np.quantile(z[nearby], 0.995))
    return shoulder + 0.0012 * height, {
        "factory_shoulder_z_m": round(shoulder, 6),
        "factory_shoulder_sample_area_m2": round(float(weight[nearby].sum()), 6),
    }


def separate_factory_pedestal(obj):
    """Prefer deleting a loose factory island. Cut only a fused factory disc."""
    points = preview.points(obj)
    body_bounds = preview.bounds(points)
    floor, top = (float(v) for v in body_bounds[:, 2])
    height = top - floor
    foot = points[points[:, 2] < floor + 0.02 * height]
    pedestal_bounds = preview.bounds(foot)
    factory_center = pedestal_bounds.mean(axis=0)[:2]
    plane, metrics = source_contact_plane(obj, points, pedestal_bounds)
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        weld = 0.000022 * height
        bmesh.ops.remove_doubles(mesh, verts=mesh.verts[:], dist=weld)
        pedestal = connected_vertices(mesh, min(mesh.verts, key=lambda v: v.co.z))
        ceiling = max(vertex.co.z for vertex in pedestal)
        if ceiling < floor + 0.11 * height:
            bmesh.ops.delete(mesh, geom=pedestal, context="VERTS")
            metrics.update({"factory_extraction": "detached pedestal island", "detached_vertices": len(pedestal)})
        else:
            cut = bmesh.ops.bisect_plane(
                mesh, geom=mesh.verts[:] + mesh.edges[:] + mesh.faces[:], dist=1e-7,
                plane_co=(0, 0, plane), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False,
            )
            boundary = [edge for edge in cut["geom_cut"] if isinstance(edge, bmesh.types.BMEdge)
                        and edge.is_valid and edge.is_boundary]
            capped = bmesh.ops.holes_fill(mesh, edges=boundary)["faces"]
            metrics.update({"factory_extraction": "planar cut of fused factory base",
                            "cut_z_m": round(plane, 6), "hidden_contact_cap_faces": len(capped)})
        mesh.normal_update()
        mesh.to_mesh(obj.data)
        obj.data.update()
    finally:
        mesh.free()
    points = preview.points(obj)
    contact = points[points[:, 2] <= float(points[:, 2].min()) + 0.0016 * height]
    ratio = (np.ptp(contact[:, :2], axis=0) / np.ptp(foot[:, :2], axis=0)).max()
    if not 0.15 <= ratio < 0.72:
        raise ValueError(f"Factory separation did not leave the lamp contact footprint: ratio={ratio:.4f}")
    metrics["retained_to_factory_contact_width_ratio"] = round(float(ratio), 5)
    return factory_center, metrics


def trim_fused_boot_pedestal(parts, spec):
    """Separate Wiglaf's two retained soles from the segmented factory disc."""
    factory = spec["fused_pedestal"]
    center_part = parts.pop(part_name(factory["center_part"]))
    boots = {name: parts[part_name(numbers[0])] for name, numbers in spec["contacts"].items()}
    plane = factory["shoulder_cut_m"]
    center_points = preview.points(center_part)
    if not 0 < plane - float(center_points[:, 2].max()) < 0.001:
        raise ValueError("Factory disc middle no longer matches the measured shoulder")
    original = np.concatenate([center_points, *(preview.points(obj) for obj in boots.values())])
    factory_bounds = preview.bounds(original[original[:, 2] < plane / 2])
    center = factory_bounds.mean(axis=0)[:2]
    footprint = factory_bounds[1, :2] - factory_bounds[0, :2]
    diagnostics = {"factory_extraction": "separate fused left and right boots above the measured factory shoulder",
                   "factory_pedestal": part_name(factory["center_part"]),
                   "factory_center_xy_m": center.tolist(), "factory_diameter_xy_m": footprint.tolist(),
                   "factory_middle_max_z_m": round(float(center_points[:, 2].max()), 6),
                   "factory_cut_z_m": plane, "retained_soles": {}}
    for name, obj in boots.items():
        diagnostics["retained_soles"][name] = trim_factory_sole(name, obj, plane, footprint)
    return center, diagnostics


def trim_factory_sole(name, obj, plane, footprint):
    """Cut and cap one measured source boot just above its factory disc."""
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        bmesh.ops.remove_doubles(mesh, verts=mesh.verts[:], dist=0.000022)
        cut = bmesh.ops.bisect_plane(
            mesh, geom=mesh.verts[:] + mesh.edges[:] + mesh.faces[:], dist=1e-7,
            plane_co=(0, 0, plane), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False,
        )
        boundary = [edge for edge in cut["geom_cut"] if isinstance(edge, bmesh.types.BMEdge)
                    and edge.is_valid and edge.is_boundary]
        caps = bmesh.ops.holes_fill(mesh, edges=boundary)["faces"]
        area = sum(face.calc_area() for face in caps)
        if area < 0.005:
            raise ValueError(f"{name} lacks retained sole contact after cutting the factory disc: {area:.6f} m2")
        mesh.normal_update()
        mesh.to_mesh(obj.data)
        obj.data.update()
    finally:
        mesh.free()
    points = preview.points(obj)
    contact = points[np.abs(points[:, 2] - plane) <= 0.0001]
    ratios = np.ptp(contact[:, :2], axis=0) / footprint
    if points[:, 2].min() < plane - 1e-5 or np.any(ratios < 0.1) or np.any(ratios > 0.55):
        raise ValueError(f"{name} retained an unexpected factory footprint: {ratios}")
    return {"cut_contact_vertices": len(contact), "hidden_cap_area_m2": round(area, 6),
            "width_ratios": ratios.tolist()}


def trim_one_fused_boot_pedestal(parts, spec):
    factory = spec["fused_boot_pedestal"]
    contact = factory["contact"]
    name = part_name(spec["contacts"][contact][0])
    obj = parts[name]
    plane = factory["shoulder_cut_m"]
    points = preview.points(obj)
    factory_bounds = preview.bounds(points[points[:, 2] < plane / 2])
    footprint = factory_bounds[1, :2] - factory_bounds[0, :2]
    center = factory_bounds.mean(axis=0)[:2]
    if np.any(footprint < 0.35) or np.any(footprint > 0.60):
        raise ValueError(f"Unexpected factory disc footprint: {footprint}")
    sole = trim_factory_sole(contact, obj, plane, footprint)
    retained = preview.points(obj)
    if np.any(np.ptp(retained[:, :2], axis=0) > footprint * 0.55):
        raise ValueError(f"{contact} retained geometry wider than its boot footprint")
    return center, {
        "factory_extraction": "separate one fused boot above the measured factory shoulder",
        "factory_pedestal": name,
        "factory_center_xy_m": center.tolist(),
        "factory_diameter_xy_m": footprint.tolist(),
        "factory_cut_z_m": plane,
        "factory_part_retained_above_cut": name,
        "retained_soles": {contact: sole},
    }


def seat_single_lamp(obj, center, spec):
    data = preview.points(obj)
    body_bounds = preview.bounds(data)
    floor, top = (float(v) for v in body_bounds[:, 2])
    base_top = spec["base_top_uu"] / 100
    scale = (spec["figure_top_uu"] / 100 - base_top) / (top - floor)
    if not 0.35 <= scale <= 0.7:
        raise ValueError(f"H2 lamp figure scale is outside the expected range: {scale}")
    data[:, :2] = (data[:, :2] - center) * scale
    data[:, 2] = (data[:, 2] - floor) * scale + base_top
    obj.data.vertices.foreach_set("co", data.ravel())
    obj.data.update()
    return make_lamp_anchors(data), scale


def check_lamp_connected(body, contacts):
    data = preview.points(body)
    indices = [int(np.argmin(np.linalg.norm(data - point, axis=1))) for point in contacts.values()]
    mesh = bmesh.new()
    try:
        mesh.from_mesh(body.data)
        mesh.verts.ensure_lookup_table()
        group = connected_vertices(mesh, mesh.verts[indices[0]])
        if not all(mesh.verts[index].tag for index in indices) or max(v.co.z for v in group) < data[:, 2].max() - 0.001:
            raise ValueError("The reduced mesh does not connect the broad lamp foot through the smoke to the head")
        return {"contact_to_head_connected": True, "component_vertices": len(group),
                "component_max_z_uu": round(max(v.co.z for v in group) * 100, 4), **check_lamp_span(contacts)}
    finally:
        mesh.free()


def gown_anchors(vertices, base_top):
    """Select actual low vertices from three separate regions of the train."""
    low = vertices[np.abs(vertices[:, 2] - base_top) <= preview.CONTACT_DRIFT_UU / 100]
    sectors = {
        "gown_left": (low[:, 0] >= 0.05) & (low[:, 1] <= 0.04),
        "gown_right": (low[:, 0] <= -0.05) & (low[:, 1] <= 0.04),
        "gown_rear": (np.abs(low[:, 0]) <= 0.045) & (low[:, 1] >= 0.07),
    }
    if not all(mask.any() for mask in sectors.values()):
        raise ValueError("The lower gown has no retained left, right and rear pedestal contacts")
    contacts = {name: preview.support_anchor(low[mask]) for name, mask in sectors.items()}
    left, right, rear = [point[:2] * 100 for point in contacts.values()]
    side, depth = left - right, rear - right
    area = abs(float(side[0] * depth[1] - side[1] * depth[0])) / 2
    return contacts, {"contact_triangle_uu2": round(area, 4), "plane_vertex_count": len(low)}


def check_gown_connected(body, contacts):
    data = preview.points(body)
    indices = [int(np.argmin(np.linalg.norm(data - point, axis=1))) for point in contacts.values()]
    mesh = bmesh.new()
    try:
        mesh.from_mesh(body.data)
        mesh.verts.ensure_lookup_table()
        group = connected_vertices(mesh, mesh.verts[indices[0]])
        if not all(mesh.verts[index].tag for index in indices) or max(v.co.z for v in group) < 0.30:
            raise ValueError("The reduced gown lacks a continuous surface from the three contact regions to the upper dress")
        return len(group)
    finally:
        mesh.free()


def seat_h2(parts, center, spec):
    positions = {name: preview.points(obj) for name, obj in parts.items()}
    groups = spec.get("contacts", {}).copy()
    gown = spec.get("gown_support")
    if gown is not None:
        groups["gown"] = (gown,)
    contact_x_sign = spec.get("contact_x_sign", {})

    def contact_points(name, group, origin_x=0.0):
        points = vertices_for(positions, group)
        if sign := contact_x_sign.get(name):
            points = points[(points[:, 0] - origin_x) * sign > 0]
            if not len(points):
                raise ValueError(f"{name} is missing its source half of the shared part")
        return points

    source_lows = {name: float(contact_points(name, group, center[0])[:, 2].min())
                   for name, group in groups.items()}
    lowest = min(source_lows.values())
    base_top = spec["base_top_uu"] / 100
    source_top = float(positions[part_name(spec["head"])][:, 2].max())
    scale = (spec["figure_top_uu"] / 100 - base_top) / (source_top - lowest)
    if not 0.35 <= scale <= 0.7:
        raise ValueError(f"H2 sizing is outside the board-figure range: {scale}")
    for name, group in spec.get("additional_support", {}).items():
        groups[name] = group
        source_lows[name] = float(vertices_for(positions, group)[:, 2].min())
    if "axe" in spec:
        axe = float(vertices_for(positions, spec["axe"])[:, 2].min())
        if abs(axe - lowest) * scale * 100 <= SOURCE_CONTACT_TOLERANCE_UU:
            groups["axe"] = spec["axe"]
            source_lows["axe"] = axe
    for vertices in positions.values():
        vertices[:, :2] = (vertices[:, :2] - center) * scale
        vertices[:, 2] = (vertices[:, 2] - lowest) * scale + base_top
    contacts, shifts = {}, {}
    for name, numbers in groups.items():
        support_z = (source_lows[name] - lowest) * scale + base_top
        adjustment = base_top - support_z
        if abs(adjustment) * 100 > spec.get("contact_tolerance_uu", SOURCE_CONTACT_TOLERANCE_UU):
            raise ValueError(f"{name} contact misses pedestal by {adjustment * 100:.4f} UU")
        for number in numbers:
            coords = positions[part_name(number)]
            weights = np.clip(1 - (coords[:, 2] - support_z) / preview.CONTACT_BLEND_M, 0, 1)
            if sign := contact_x_sign.get(name):
                weights[coords[:, 0] * sign <= 0] = 0
            coords[:, 2] += adjustment * weights * weights * (3 - 2 * weights)
        if name != "gown":
            contacts[name] = preview.support_anchor(contact_points(name, numbers))
        shifts[name] = round(adjustment * 100, 6)
    diagnostics = {"source_support_min_z_m": source_lows}
    if "base" in spec:
        diagnostics["factory_pedestal"] = part_name(spec["base"])
    if gown is not None:
        contacts, footprint = gown_anchors(positions[part_name(gown)], base_top)
        diagnostics["gown_contact_before_reduction"] = footprint
    if mount := spec.get("back_mount"):
        # Seat the existing lower banner pole at the backplate locally. The
        # banner and its clearance at jingasa height lie beyond this patch.
        coords = positions[part_name(mount["part"])]
        distances_uu = np.linalg.norm(coords * 100 - mount["center_blender_uu"], axis=1)
        weights = np.clip(1 - distances_uu / mount["radius_uu"], 0, 1)
        shift_uu = mount["forward_uu"] * weights * weights * (3 - 2 * weights)
        coords[:, 1] -= shift_uu / 100
        diagnostics["back_mount_seating"] = {**mount, "max_forward_shift_uu": round(float(shift_uu.max()), 6)}
    if "weapon" in spec:
        authored_side = spec.get("weapon_side", "right")
        expected_sign = {"left": 1, "right": -1}[authored_side]
        for name, numbers in spec["weapon"].items():
            if np.median(vertices_for(positions, numbers)[:, 0]) * expected_sign <= 0:
                raise ValueError(f"{name} is not on the figure's authored {authored_side}")
    for name, obj in parts.items():
        obj.data.vertices.foreach_set("co", positions[name].ravel())
        obj.data.update()
    return contacts, shifts, scale, diagnostics


def prepare_geometry(args, spec, scene, rotation):
    parts, source = load_source(args, spec, scene)
    inventory = preview.part_inventory(parts)
    if spec.get("single_mesh"):
        if len(parts) != 1:
            raise ValueError(f"Expected one source mesh for the lamp cast, found {len(parts)}")
        body = next(iter(parts.values()))
        center, diagnostics = separate_factory_pedestal(body)
        contacts, scale = seat_single_lamp(body, center, spec)
        args.lamp_diagnostics = diagnostics
        return {"parts": parts, "sources": {"body": source}, "inventory": inventory,
                "contacts": contacts, "shifts": {"lamp": 0.0}, "scale": scale,
                "diagnostics": {"h2_geometry": diagnostics}}
    if "fused_pedestal" in spec:
        center, factory_diagnostics = trim_fused_boot_pedestal(parts, spec)
    elif "fused_boot_pedestal" in spec:
        center, factory_diagnostics = trim_one_fused_boot_pedestal(parts, spec)
    else:
        pedestal = parts.pop(part_name(spec["base"]))
        center = preview.bounds(preview.points(pedestal)).mean(axis=0)[:2]
        factory_diagnostics = {}
    contacts, shifts, scale, diagnostics = seat_h2(parts, center, spec)
    diagnostics.update(factory_diagnostics)
    if "gown_support" in spec:
        args.gown_diagnostics = diagnostics
    if spec.get("additional_support"):
        args.support_diagnostics = diagnostics
        args.cast_rotation = np.array(rotation)
    return {"parts": parts, "sources": {"body": source}, "inventory": inventory,
            "contacts": contacts, "shifts": shifts, "scale": scale,
            "diagnostics": {"h2_geometry": diagnostics}}


def check_contacts(args, body, expected, radius_uu, base_top):
    if "gown_left" in expected:
        data = preview.points(body)
        actual, footprint = gown_anchors(data, base_top)
        source_area = args.gown_diagnostics["gown_contact_before_reduction"]["contact_triangle_uu2"]
        if (data[:, 2].min() < base_top - preview.CONTACT_DRIFT_UU / 100
                or max(np.linalg.norm(point[:2]) * 100 for point in actual.values()) > radius_uu - 1.1
                or footprint["contact_triangle_uu2"] < max(20.0, source_area * 0.5)):
            raise ValueError(f"The reduced gown does not preserve broad pedestal contact: {footprint}")
        footprint["connected_vertices"] = check_gown_connected(body, actual)
        args.gown_diagnostics["gown_contact_after_reduction"] = footprint
        return actual
    if "lamp_left" not in expected:
        actual = exporter.contacts_on_cast(body, expected, radius_uu, base_top)
        if additional := CASTS[args.key].get("additional_support"):
            args.support_diagnostics["additional_support_uu"] = {
                name: preview.ue_point(actual.pop(name), args.cast_rotation) for name in additional
            }
        return actual
    vertices = preview.points(body)
    near_plane = vertices[np.abs(vertices[:, 2] - base_top) <= LAMP_CONTACT_BAND_M]
    source_span = check_lamp_span(expected)
    # QEM may remove the particular source landmark on a continuous contact
    # patch. Verify the retained patch itself without moving any geometry.
    actual = make_lamp_anchors(near_plane)
    measured = check_lamp_connected(body, actual)
    if (vertices[:, 2].min() < base_top - LAMP_CONTACT_BAND_M
            or max(np.linalg.norm(point[:2]) * 100 for point in actual.values()) > radius_uu - 1.1
            or measured["span_uu"] < source_span["span_uu"] * 0.8
            or measured["contact_triangle_uu2"] < source_span["contact_triangle_uu2"] * 0.5):
        raise ValueError(f"Lamp feet or footprint fell outside the retained source support: {measured}")
    args.lamp_diagnostics.update({"before_reduction": source_span, **measured})
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", choices=CASTS, required=True)
    parser.add_argument("--source", type=Path, help="Explicit approved source path before relocation")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    def inspect_contacts(body, expected, radius_uu, base_top):
        return check_contacts(args, body, expected, radius_uu, base_top)

    exporter.build_cast(args, args.key, CASTS[args.key], prepare=prepare_geometry, check_contacts=inspect_contacts)


if __name__ == "__main__":
    main()
