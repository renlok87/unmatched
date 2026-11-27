"""Export the shared flat backdrop mesh with the normal EnvKit FBX preset, using Blender Python."""
from pathlib import Path
import sys

import bpy

FILE = Path(__file__).resolve()
REPO = FILE.parents[3]
sys.path.insert(0, str(FILE.parents[1] / "env_kit"))
import k_blender as kit

bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = kit.MeshBuilder("SM_AuthoredBoardSurround", n_uv=1)
mesh.add_verts([(-2100,-2200,-6),(2100,-2200,-6),(2100,2200,-6),(-2100,2200,-6)])
mesh.add_face([0,1,2,3], [(0,0),(1,0),(1,1),(0,1)], 0)
obj = mesh.to_object([kit.flat_material("Backdrop", (.08,.08,.08), 1)])
path = REPO / "scraped-data/derived/maps/SM_AuthoredBoardSurround.fbx"
path.parent.mkdir(parents=True, exist_ok=True)
kit.export(obj, path)
