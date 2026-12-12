"""Build the isolated meshoptimizer 0.22 C entry point used by Blender on Windows x64."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
from io import BytesIO
from tempfile import TemporaryDirectory
from urllib.request import urlopen


ARCHIVE = "meshoptimizer-0.2.30a0.tar.gz"
EXPECTED = "36b18b61a95ba992de804b1e91e86be2ba185925e4e2c1481495f8c68a17f5db"
ROOT = Path(__file__).resolve().parents[1] / "scratch/simplify"


def toolchain():
    env = os.environ.copy()
    if env.get("VSCMD_ARG_TGT_ARCH") == "x64" and (compiler := shutil.which("cl.exe")):
        return Path(compiler), env
    programs = Path(env.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
    vswhere = programs / "Microsoft Visual Studio/Installer/vswhere.exe"
    root = subprocess.check_output(
        [
            vswhere,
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
    if not root:
        raise RuntimeError("Install Visual Studio C++ x64 Build Tools or run from a Developer x64 shell.")
    vc_root = Path(root) / "VC/Tools/MSVC"
    versions = [p for p in vc_root.iterdir() if (p / "bin/Hostx64/x64/cl.exe").is_file()]
    tools = max(versions, key=lambda p: tuple(map(int, p.name.split("."))))
    sdk = programs / "Windows Kits/10"
    versions = [
        d.name for d in (sdk / "Include").glob("10.*") if (sdk / "Lib" / d.name / "ucrt/x64").is_dir()
    ]
    version = "10.0.26100.0" if "10.0.26100.0" in versions else max(versions)
    env["INCLUDE"] = os.pathsep.join(
        [str(tools / "include"), *(str(sdk / "Include" / version / f) for f in ("ucrt", "um", "shared"))]
    )
    env["LIB"] = os.pathsep.join(
        [str(tools / "lib/x64"), *(str(sdk / "Lib" / version / f / "x64") for f in ("ucrt", "um"))]
    )
    return tools / "bin/Hostx64/x64/cl.exe", env


def read_source(archive):
    # pip download --no-binary :all: runs metadata hooks and can recursively
    # compile build dependencies. Only the three pinned C++ sources are used.
    cached = ROOT / ARCHIVE
    if archive is not None or cached.is_file():
        data = (archive if archive is not None else cached).read_bytes()
    else:
        with urlopen(
            "https://files.pythonhosted.org/packages/source/m/meshoptimizer/" + ARCHIVE, timeout=40
        ) as response:
            data = response.read(1024 * 1024)
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("Wrong meshoptimizer source archive")
    if archive is None and not cached.exists():
        with TemporaryDirectory(dir=ROOT) as tmp:
            path = Path(tmp) / ARCHIVE
            path.write_bytes(data)
            os.replace(path, cached)
    return data


def build(archive):
    ROOT.mkdir(parents=True, exist_ok=True)
    source = read_source(archive)
    # Use the exact bytes that passed the checksum, even for a local archive.
    with tarfile.open(fileobj=BytesIO(source), mode="r:gz") as package:
        for leaf in ("meshoptimizer.h", "simplifier.cpp", "allocator.cpp"):
            code = package.extractfile(f"meshoptimizer-0.2.30a0/src/{leaf}").read()
            (ROOT / leaf).write_bytes(code)
    cl, env = toolchain()
    subprocess.run(
        [
            cl,
            "/nologo",
            "/LD",
            "/MD",
            "/O2",
            "/EHsc",
            "/DNDEBUG",
            "simplifier.cpp",
            "allocator.cpp",
            "/link",
            "/export:meshopt_simplifyWithAttributes",
            "/out:board_opt.dll",
        ],
        env=env,
        cwd=ROOT,
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Local copy of " + ARCHIVE)
    build(parser.parse_args().archive)
