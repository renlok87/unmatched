"""Run context, lock management, and Blender/Unreal backend transports."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from .constants import (
    BACKENDS,
    BLENDER_SCRIPTS,
    BLENDER_TIMEOUT_S,
    DEFAULT_BLENDER,
    DEFAULT_MCP_CLIENTS,
    EXIT_LOCKED,
    EXIT_USAGE,
    PipelineError,
    RUN_SCHEMA,
    TOOL_DIR,
    TOOL_VERSION,
    UE_PY_LAUNCHER,
    UE_TOOLSETS,
)
from .io_utils import _no_window, atomic_write_text, dump_json, load_json, now_iso, pid_alive


class Context:
    def __init__(self, run_dir: Path, repo_root: Path, blender: str | None, interrupt_at: str | None = None,
                 backend: str | None = None, blender_mcp_client: str | None = None,
                 unreal_mcp_client: str | None = None):
        self.run_dir = run_dir.resolve()
        self.repo_root = repo_root.resolve()
        self.interrupt_at = interrupt_at
        self.manifest_path = self.run_dir / "manifest.json"
        self.journal_path = self.run_dir / "journal.jsonl"
        self.lock_path = self.run_dir / "run.lock"
        self.staging_root = self.run_dir / ".staging"
        self.backend = backend or os.environ.get("TRIPO_PIPELINE_BACKEND") or "headless"
        if self.backend not in BACKENDS:
            raise PipelineError("--backend must be one of %s" % (BACKENDS,), EXIT_USAGE)
        env_cmd = os.environ.get("TRIPO_PIPELINE_BLENDER_CMD")
        if env_cmd:
            self.blender_cmd = json.loads(env_cmd)
        else:
            self.blender_cmd = [blender or os.environ.get("TRIPO_PIPELINE_BLENDER") or DEFAULT_BLENDER]
        self.blender_mcp_cmd = client_command("TRIPO_PIPELINE_BLENDER_MCP_CMD", blender_mcp_client,
                                              DEFAULT_MCP_CLIENTS / "blender_mcp.py")
        self.unreal_mcp_cmd = unreal_client_override(unreal_mcp_client)
        if self.backend == "mcp":
            self.blender = McpBlender(self.blender_mcp_cmd)
        else:
            self.blender = HeadlessBlender(self.blender_cmd)
        self._unreal = None
        self.manifest = None
        self._manifest_text = None
        self._locked = False

    # -- manifest
    def load(self) -> dict:
        if not self.manifest_path.exists():
            raise PipelineError("run is not initialised (no manifest.json): %s; use init" % self.run_dir, EXIT_USAGE)
        self._manifest_text = self.manifest_path.read_text(encoding="utf-8")
        self.manifest = json.loads(self._manifest_text)
        if self.manifest.get("schema") != RUN_SCHEMA:
            raise PipelineError("unsupported manifest schema: %s" % self.manifest.get("schema"))
        return self.manifest

    def save(self) -> bool:
        """Write the manifest only if its content changed. Returns True when written."""
        text = dump_json(self.manifest)
        if text == self._manifest_text:
            return False
        atomic_write_text(self.manifest_path, text)
        self._manifest_text = text
        return True

    def journal(self, event: str, **fields) -> None:
        record = {"ts": now_iso(), "pid": os.getpid(), "event": event}
        record.update(fields)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        with open(self.journal_path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    # -- lock
    def acquire_lock(self, command: str) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"pid": os.getpid(), "command": command, "started_at": now_iso(),
                              "host": platform.node()})
        for _ in range(2):
            try:
                fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    held = load_json(self.lock_path)
                except (OSError, ValueError):
                    held = {"pid": -1}
                if pid_alive(int(held.get("pid", -1))) and int(held.get("pid", -1)) != os.getpid():
                    raise PipelineError("run is locked by live pid %s (%s)" % (held.get("pid"), held.get("command")),
                                        EXIT_LOCKED)
                self.journal("stale_lock_recovered", previous=held, command=command)
                os.remove(self.lock_path)
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            self._locked = True
            return
        raise PipelineError("could not acquire run lock", EXIT_LOCKED)

    def release_lock(self) -> None:
        try:
            self.staging_root.rmdir()  # only succeeds when empty
        except OSError:
            pass
        if self._locked and self.lock_path.exists():
            os.remove(self.lock_path)
        self._locked = False

    # -- paths
    def repo_path(self, rel: str) -> Path:
        return (self.repo_root / rel).resolve()

    def run_path(self, rel: str) -> Path:
        return (self.run_dir / rel).resolve()

    # -- tools
    def blender_version(self) -> str:
        return self.blender.version()

    def unreal(self) -> "McpUnreal":
        if self.backend != "mcp":
            raise PipelineError("stage ue-import needs --backend mcp (live UnrealEditor via unreal_mcp.py). "
                                "Headless UE import is not part of this scaffold: UnrealEditor-Cmd must not "
                                "run on the project while the user's editor has it open.", EXIT_USAGE)
        if self._unreal is None:
            self._unreal = McpUnreal(self.unreal_mcp_cmd)
        return self._unreal


def client_command(env_name: str, override: str | None, default: Path) -> list:
    env_cmd = os.environ.get(env_name)
    if env_cmd:
        return json.loads(env_cmd)
    return [sys.executable, str(Path(override) if override else default)]


def unreal_client_override(path: str | None):
    """Explicit CLI clients keep their existing protocol, including test doubles."""
    if path or os.environ.get("TRIPO_PIPELINE_UNREAL_MCP_CMD"):
        return client_command("TRIPO_PIPELINE_UNREAL_MCP_CMD", path, DEFAULT_MCP_CLIENTS / "unreal_mcp.py")
    return None


def client_script(cmd: list) -> Path:
    """The .py client inside an MCP client command line (last *.py argument)."""
    return Path(next((c for c in reversed(cmd) if str(c).lower().endswith(".py")), cmd[-1]))


# ---------------------------------------------------------------------- backends

class HeadlessBlender:
    """Fresh `blender -b` process per stage (isolation mode "process")."""

    kind = "headless"
    isolation = "process"

    def __init__(self, cmd: list):
        self.cmd = cmd
        self._version = None

    def describe(self) -> dict:
        return {"backend": self.kind, "isolation": self.isolation, "command": [Path(c).name for c in self.cmd]}

    def version(self) -> str:
        if self._version is None:
            try:
                proc = subprocess.run(self.cmd + ["--version"], capture_output=True, timeout=120, **_no_window())
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise PipelineError("Blender is not runnable (%s): %s" % (self.cmd, exc))
            text = proc.stdout.decode("utf-8", "replace")
            match = re.search(r"Blender\s+(\S+(?:\s+LTS)?)", text)
            if proc.returncode != 0 or not match:
                raise PipelineError("cannot parse Blender version from: %r" % text[:200])
            self._version = match.group(1)
        return self._version

    def run_stage(self, stage: str, params_path: Path, staging: Path) -> tuple:
        cmd = self.cmd + ["-b", "--factory-startup", "--python-exit-code", "1",
                          "--python", str(BLENDER_SCRIPTS[stage]), "--", str(params_path)]
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  timeout=BLENDER_TIMEOUT_S, **_no_window())
            return proc.returncode, proc.stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired as exc:
            return -1, (exc.stdout or b"").decode("utf-8", "replace") + "\n[tripo-pipeline] TIMEOUT\n"


def run_client(cmd: list, args: list, timeout: int, what: str) -> dict:
    """Run an MCP CLI client (blender_mcp.py / unreal_mcp.py) and parse its JSON stdout."""
    try:
        proc = subprocess.run(cmd + args, capture_output=True, timeout=timeout, **_no_window())
    except (FileNotFoundError, PermissionError) as exc:
        raise PipelineError("%s client not runnable (%s): %s" % (what, cmd, exc))
    except subprocess.TimeoutExpired:
        raise PipelineError("%s client timed out after %ss: %s" % (what, timeout, args[:2]))
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    try:
        data = json.loads(out) if out.strip() else None
    except ValueError:
        data = None
    if data is None:
        raise PipelineError("%s client gave no JSON (exit %s): %s" % (what, proc.returncode,
                                                                     (err or out).strip()[-600:]))
    return {"exit": proc.returncode, "response": data, "stderr": err}


class McpBlender:
    """Running Blender GUI through blender_mcp.py (isolation mode "live").

    The stage script is sent verbatim via execute_code with two injected globals
    (params path, isolation mode). The scripts never reset, open or save the
    user's file; they work in temporary scenes and delete what they created.
    """

    kind = "mcp"
    isolation = "live"

    def __init__(self, cmd: list):
        self.cmd = cmd
        self._version = None

    def describe(self) -> dict:
        return {"backend": self.kind, "isolation": self.isolation, "client": client_script(self.cmd).name,
                "endpoint": "127.0.0.1:9876 (blender-mcp addon)"}

    def version(self) -> str:
        if self._version is None:
            code = "print('TRIPO_PIPELINE_BLENDER_VERSION', bpy.app.version_string)"
            res = run_client(self.cmd, ["exec-str", code], 120, "blender-mcp")["response"]
            text = ((res.get("result") or {}).get("result") or "") if isinstance(res, dict) else ""
            match = re.search(r"TRIPO_PIPELINE_BLENDER_VERSION\s+(\S+(?:\s+LTS)?)", text)
            if not isinstance(res, dict) or res.get("status") == "error" or not match:
                raise PipelineError("live Blender (MCP) did not report its version: %s"
                                    % json.dumps(res, ensure_ascii=False)[:400])
            self._version = match.group(1)
        return self._version

    def run_stage(self, stage: str, params_path: Path, staging: Path) -> tuple:
        header = ("# tripo-pipeline %s: stage %s via blender-mcp execute_code\n"
                  "TRIPO_PIPELINE_PARAMS = %r\nTRIPO_PIPELINE_ISOLATION = \"live\"\n"
                  % (TOOL_VERSION, stage, str(params_path)))
        wrapper = staging / ("%s.mcp.py" % stage)
        wrapper.write_text(header + BLENDER_SCRIPTS[stage].read_text(encoding="utf-8"), encoding="utf-8")
        try:
            call = run_client(self.cmd, ["exec", str(wrapper)], BLENDER_TIMEOUT_S, "blender-mcp")
        except PipelineError as exc:
            return -1, "[tripo-pipeline] %s\n" % exc
        res = call["response"]
        stdout = ((res.get("result") or {}).get("result") or "") if isinstance(res, dict) else ""
        text = "[tripo-pipeline] blender-mcp exec %s (client exit %s)\n%s\n[response]\n%s\n" % (
            wrapper.name, call["exit"], stdout, json.dumps(res, ensure_ascii=False, indent=1)[:20000])
        failed = call["exit"] != 0 or not isinstance(res, dict) or res.get("status") == "error"
        return (1 if failed else 0), text


class McpUnreal:
    """One editor MCP session, or the explicitly configured CLI transport."""

    def __init__(self, cmd: list | None = None):
        self.cmd = cmd
        self._live = None
        self.calls = []
        self.tool_name_style = None  # "short" or "qualified", detected on first call

    def describe(self) -> dict:
        url = os.environ.get("UE_MCP_URL", "http://127.0.0.1:8123/mcp")  # the client's own default (slot 0)
        return {"backend": "mcp", "client": client_script(self.cmd).name if self.cmd else "ue_live.py",
                "endpoint": url.split("://", 1)[-1]}

    def _once(self, toolset: str, tool: str, args: dict):
        call = run_client(self.cmd, ["call", toolset, tool, json.dumps(args, ensure_ascii=False)], 900,
                          "unreal-mcp")
        res = call["response"] or {}
        if res.get("error"):
            return False, json.dumps(res["error"], ensure_ascii=False)
        result = res.get("result") or {}
        texts = [c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)]
        if result.get("isError") or call["exit"] != 0:
            return False, " ".join(texts) or json.dumps(res, ensure_ascii=False)[:600]
        payload = result.get("structuredContent")
        if payload is None:
            try:
                payload = json.loads(texts[0]) if texts else {}
            except ValueError:
                payload = {"text": texts[0]}
        return True, payload

    def editor_python(self, script: Path, args_path: Path, out: Path, timeout: int = 600) -> dict:
        """Run a Python file in the live editor: `py "<launcher>" <args>` typed into the editor console (the "Cmd" box)
        through SlateInspectorToolset, as review/ue_live.py does. The script writes `out` itself.

        The launcher (UE_PY_LAUNCHER) first writes `<out>.started`, then runs the script. SlateInspector's Type only
        warns ("Could not focus widget for typing") while another application holds the keyboard focus, and the
        Slate tree is empty while the editor window is not on the current desktop (both measured 2026-09-29 with a
        parallel session on the same desktop); the editor log does not prove a start either (a typed `py` command that
        ran had no `Cmd:` line). So: no started file within the grace time -> the command is typed again (at most 5
        times); a started command is never typed twice."""
        started = Path(str(out) + ".started")
        for stale in (out, started):
            if stale.exists():
                stale.unlink()
        launcher = script.with_name(script.stem + ".launch.py")
        launcher.write_text(UE_PY_LAUNCHER.replace("@STARTED@", started.as_posix()).replace("@TARGET@", script.as_posix()),
                            encoding="utf-8", newline="\n")
        command = 'py "%s" %s' % (launcher.as_posix(), args_path.as_posix())
        drop = os.environ.get("UE_CONSOLE_DROP")
        if drop:
            # hidden editor started with review/ue_py/console_drop.py (ART-016; pilot 2026-10-14): the command is handed
            # over as a file (cmd-<seq>.json -> done-<seq>.json), as review/ue_live.py does — a -RenderOffScreen editor
            # cannot focus its Cmd box. Without UE_CONSOLE_DROP the typed path below is unchanged.
            if not os.path.exists(os.path.join(drop, "ready.json")):
                raise PipelineError("UE_CONSOLE_DROP=%s: no ready.json (console_drop.py not running in the editor)" % drop)
            seq = int(time.time() * 1000)
            while os.path.exists(os.path.join(drop, "cmd-%d.json" % seq)) or os.path.exists(os.path.join(drop, "done-%d.json" % seq)):
                seq += 1
            cmd_path = os.path.join(drop, "cmd-%d.json" % seq)
            with open(cmd_path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump({"seq": seq, "command": command}, handle)
            os.replace(cmd_path + ".tmp", cmd_path)
            self.calls.append({"editor_python_drop": script.name, "drop_seq": seq})
            done = os.path.join(drop, "done-%d.json" % seq)
            deadline = time.time() + timeout
            while time.time() < deadline:
                if out.exists():
                    time.sleep(0.3)
                    try:
                        return load_json(out)
                    except ValueError:
                        pass
                if os.path.exists(done) and not started.exists() and not out.exists():
                    try:
                        res = load_json(Path(done))
                    except ValueError:
                        res = {}
                    if res and not res.get("ok"):
                        raise PipelineError("console (drop) %s failed: %s" % (script.name, res.get("error")))
                time.sleep(0.5)
            raise PipelineError("editor python %s (drop) wrote no %s within %ss" % (script.name, out.name, timeout))
        grace = float(os.environ.get("TRIPO_PIPELINE_CONSOLE_GRACE_S", "20"))
        for attempt in range(5):
            m = None
            for _ in range(24):
                snap = self.call("slate", "Snapshot", {"ref": "", "maxDepth": 60, "bIncludeSourceLocations": False})
                text = snap if isinstance(snap, str) else json.dumps(snap)
                i = text.find('text "Cmd"')
                m = re.search(r"textbox [^\n]*\[ref=(\w+)\]", text[i:i + 600]) if i >= 0 else None
                if m:
                    break
                time.sleep(5)
            if not m:
                raise PipelineError("editor console (Cmd box) not found through SlateInspector")
            self.call("slate", "Type", {"ref": m.group(1), "submit": True, "text": command})
            deadline = time.time() + grace
            while time.time() < deadline and not (started.exists() or out.exists()):
                time.sleep(0.25)
            if started.exists() or out.exists():
                break
            self.calls.append({"editor_python_retype": script.name, "attempt": attempt + 1})
        else:
            raise PipelineError("the editor console did not start %s after 5 attempts (focus)" % script.name)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if out.exists():
                time.sleep(0.3)
                try:
                    return load_json(out)
                except ValueError:
                    pass
            time.sleep(0.5)
        raise PipelineError("editor python %s wrote no %s within %ss" % (script.name, out.name, timeout))

    def call(self, toolset_key: str, tool: str, args: dict):
        if self.cmd is None:
            if str(TOOL_DIR) not in sys.path:
                sys.path.insert(0, str(TOOL_DIR))
            from review.ue_live import Ue, UeError
            try:
                if self._live is None:
                    self._live = Ue()
                    self._live.calls = self.calls
                    self.tool_name_style = "short"
                return self._live.call(toolset_key, tool, args)
            except UeError as exc:
                raise PipelineError(str(exc)) from exc
        toolset = UE_TOOLSETS[toolset_key]
        styles = [self.tool_name_style] if self.tool_name_style else ["short", "qualified"]
        error = None
        for style in styles:
            name = tool if style == "short" else "%s.%s" % (toolset, tool)
            ok, payload = self._once(toolset, name, args)
            self.calls.append({"toolset": toolset, "tool": name, "args": args, "ok": ok,
                               "result": payload if ok else None, "error": None if ok else payload})
            if ok:
                self.tool_name_style = style
                return payload.get("returnValue") if isinstance(payload, dict) else payload
            error = payload
            if not re.search(r"not found|unknown tool|no tool|invalid tool", str(payload), re.I):
                break
        raise PipelineError("UE MCP %s.%s failed: %s" % (toolset, tool, str(error)[:600]))
