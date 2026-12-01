import json, subprocess, sys

import sys
from pathlib import Path
_TOOLS_DIR = Path(__file__).resolve().parents[2]
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from _common import mcp_client_path  # noqa: E402

def view(params, shot=None, size=1600):
    code = "PARAMS = " + repr(json.dumps(params)) + "\n" + open("C:/tmp/a1v3/blender/b6_view.py", encoding="utf-8").read()
    open("C:/tmp/a1v3/blender/_b6_run.py", "w", encoding="utf-8").write(code)
    c = str(mcp_client_path("blender_mcp.py"))
    print(subprocess.run([sys.executable, c, "exec", "C:/tmp/a1v3/blender/_b6_run.py"], capture_output=True, text=True).stdout[-400:])
    if shot:
        print(subprocess.run([sys.executable, c, "shot", shot, str(size)], capture_output=True, text=True).stdout[-300:])
