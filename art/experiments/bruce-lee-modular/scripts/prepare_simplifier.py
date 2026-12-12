"""Build only meshoptimizer's QEM solver for the Blender board copy on Win64."""

from argparse import ArgumentParser
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile
import urllib.request


VERSION = "0.2.30a0"
NAME = "meshoptimizer-" + VERSION
SHA = "36b18b61a95ba992de804b1e91e86be2ba185925e4e2c1481495f8c68a17f5db"
OUT = Path(__file__).resolve().parents[1] / "scratch/board-opt"


def versioned(folder, suffix):
    return max(
        (p for p in folder.iterdir() if (p / suffix).exists()),
        key=lambda p: tuple(int(n) for n in p.name.split(".")),
    )


def build(offline):
    OUT.mkdir(parents=True, exist_ok=True)
    package = OUT / (NAME + ".tar.gz")
    if offline or package.exists():
        data = (offline or package).read_bytes()
    else:
        url = "https://files.pythonhosted.org/packages/source/m/meshoptimizer/" + package.name
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(1048576)
    if hashlib.sha256(data).hexdigest() != SHA:
        raise RuntimeError("Unexpected meshoptimizer sdist")
    if not package.exists():
        package.write_bytes(data)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for src in ("meshoptimizer.h", "allocator.cpp", "simplifier.cpp"):
            (OUT / src).write_bytes(tar.extractfile(NAME + "/src/" + src).read())
    programs = Path(os.environ["ProgramFiles(x86)"])
    locate = programs / "Microsoft Visual Studio/Installer/vswhere.exe"
    install = subprocess.check_output(
        [
            locate,
            "-latest",
            "-products",
            "*",
            "-requires",
            "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "-property",
            "installationPath",
        ],
        text=True,
    ).strip()
    if not install:
        raise RuntimeError("Missing MSVC tools")
    cc = Path("bin/Hostx64/x64/cl.exe")
    toolset = versioned(Path(install) / "VC/Tools/MSVC", cc)
    windows = programs / "Windows Kits/10"
    sdk = versioned(windows / "Include", "ucrt/stdio.h")
    libraries = windows / "Lib" / sdk.name
    env = os.environ.copy()
    env["INCLUDE"] = os.pathsep.join(
        str(p) for p in (toolset / "include", sdk / "ucrt", sdk / "um", sdk / "shared")
    )
    env["LIB"] = os.pathsep.join(
        str(p) for p in (toolset / "lib/x64", libraries / "ucrt/x64", libraries / "um/x64")
    )
    subprocess.run(
        [
            toolset / cc,
            "/nologo",
            "/O2",
            "/MD",
            "/LD",
            "/EHsc",
            "/DNDEBUG",
            "allocator.cpp",
            "simplifier.cpp",
            "/link",
            "/export:meshopt_simplifyWithAttributes",
            "/out:BruceBoard.dll",
        ],
        cwd=OUT,
        env=env,
        check=True,
    )
    print(OUT / "BruceBoard.dll")


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("--archive", type=Path, help="Local copy of the pinned sdist")
    build(ap.parse_args().archive)
