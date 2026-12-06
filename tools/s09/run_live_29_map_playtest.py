#!/usr/bin/env python3
"""Full Live 29-Map Unmatched Playtest Harness (Docker + Backend + UE 5.9 + Weather Switcher).

Runs EVERY SINGLE ONE of the 29 Unmatched maps end-to-end against the REAL local Docker stack
(Postgres + Redis + NestJS GraphQL/WS Backend at http://127.0.0.1:3000/graphql) and REAL
Unreal Engine 5.9 (-game, 1920x1080, real Audio Mixer, speakers muted via main submix capture):

  For each map (marmoreal .. point-pleasant):
    1. Cleans up any lingering non-terminal games for the demo user (respecting MAX_ACTIVE_GAMES=5).
    2. Launches REAL Unreal Engine 5.9 in VS_AI live match mode on that map's DB boardId:
       - Player 1: UE 5.9 client (-S08Auto -S08Create -S08Mode=VS_AI -S08BoardId=<cuid> -S08HeroId=<id>
         -S09Flow -S09Combat=attack+defend+resolve+scheme+abilityboost)
       - Player 2: REAL Backend AI Bot (AiTurnService + AiDecisionService) actively playing full turns,
         maneuvers, attacks, defenses, resolves, and pending choices over authoritative GraphQL + WS!
       - In-Game Weather Switcher (-S08WeatherSwitcher -S08WeatherSweepDir=<dir> -S08WeatherSweepStepS=<sec>)
         cycling EVERY allowed weather parameter during live gameplay:
         default, every allowed[] preset (incl. anomaly & clear), FinalStand=1, ForceThunder, ForceSpot,
         ReducedMotion=1, off, and auto recovery.
       - Full UE 5.9 master submix WAV recording (-S08AudioRecord=<dir>/live-mix.wav)
       - Frame/GPU/Game/Render telemetry (-S08Perf) + full engine log (-abslog=<dir>/ue5-engine.log)
    3. Monitors live progress via client trace + weather-sweep-telemetry.json, exits cleanly via DevExec
       `quit` once the full weather sweep + live turns/combat complete so EndPlay flushes live-mix.wav.
    4. Aborts any unfinished match cleanly on the backend so no stale IN_PROGRESS game lingers.
    5. Audits 4 pillars automatically and logs EVERY real bug found:
       - Gameplay (turns, moves, attacks, defenses, combats, schemes, WS/GraphQL errors, DB GameActions)
       - Weather Switcher telemetry (all presets, canopy isolation, LPF, FinalStand, thunder, spot, RM, off/auto, FPS)
       - Real Audio WAV DSP (EBU R128 LUFS-I, true peak <= -1.0 dBTP, 0 NaN/clipping, non-silent, L/R balance)
       - Engine Log + Client Trace + Backend Docker Logs (Error/Warning/Ensure/Assert/Crash/4xx/5xx/WS drops)
    6. Captures representative 1920x1080 screenshots, builds sheet_live_playtest_all29.jpg, and writes
       live-playtest-29-summary.json incrementally after every map.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "tools/art/map_surface"))
sys.path.insert(0, str(REPO / "tools/art/diorama"))
sys.path.insert(0, str(REPO / "tools/audio"))

from _common import (  # noqa: E402
    ProcessListUnavailable,
    get_process_identity,
    process_matches,
    write_json_atomic,
)
import capture_all_29_live_and_bench as LIVE  # noqa: E402
import render_all_29_boards_ue5 as R  # noqa: E402
import run_full_29_qa_sweep as FULL_QA  # noqa: E402
import loop as AUDIO_LOOP  # noqa: E402

MAIN_UPROJECT = REPO / "unreal/Unmatched/Unmatched.uproject"
WEATHER_PROFILES_PATH = REPO / "unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json"
DEFAULT_OUT = REPO / "docs/art-pipeline/evidence/live-playtest-29-2026-12-06"
DEFAULT_MANIFEST = DEFAULT_OUT / "stack-boards-manifest.json"
BACKEND_ENV_PATH = REPO / "backend/.env"
UE_CMD_LOCK = Path(r"C:\tmp\unmatched-ue-cmd.lock")

# Thematic 3D hero rotation per map (falls back cleanly to verified roster heroes if unavailable in DB).
# Uses heroes present in S08HeroesV2.json so live playtests exercise real 3D models + varied kits!
THEMATIC_HERO_BY_MAP: dict[str, str] = {
    "marmoreal": "King Arthur",
    "sarpedon": "Medusa",
    "baskerville-manor": "Sherlock Holmes",
    "sherwood-forest": "Robin Hood",
    "soho": "Dracula",
    "azuchi-castle": "Oda Nobunaga",
    "venice": "Sinbad",
    "globe-theatre": "Shakespeare",
    "yukon": "Bigfoot",
    "yukon-1900": "Alice",
    "heorot": "Beowulf",
    "hanging-gardens": "Achilles",
    "king-solomons-mine": "The Genie",
    "raptor-paddock": "Bruce Lee",
    "t-rex-paddock": "Medusa",
    "hells-kitchen": "Muhammad Ali",
    "helicarrier": "Nikola Tesla",
    "navy-pier": "Blackbeard",
    "sanctum-sanctorum": "Harry Houdini",
    "the-raft": "Invisible Man",
    "kaer-morhen": "Ancient Leshen",
    "fayrlund-forest": "Little Red",
    "streets-of-novigrad": "Yennenga",
    "naglfar": "Sun Wukong",
    "sunnydale-high": "Angel",
    "the-bronze": "Bloody Mary",
    "santas-workshop": "Tomoe Gozen",
    "mcminnville-or": "Dr. Jill Trent",
    "point-pleasant": "Golden Bat",
}

STABLE_HERO_FALLBACKS = ("King Arthur", "Medusa")

# Benign UE startup lines that are known non-bugs in uncooked editor -game runs.
BENIGN_ENGINE_PATTERNS = tuple(FULL_QA.BENIGN_LOG_PATTERNS) + (
    "LogSlate: Warning: Slate: Had to block on waiting for a draw buffer",
    "LogD3D12RHI: Warning: Descriptor cache",
    "LogAudioMixer: Display:",
    "LogStats: Warning: MetaData mismatch",
    "LogConsoleManager: Warning: Setting the console variable",
)

WATCHED_ENGINE_WARN_CATS = tuple(FULL_QA.LOG_WATCH_CATS) + (
    "LogS08Weather",
    "LogS08WeatherSwitcher",
    "LogS08Flow",
    "LogS08DevExec",
    "LogJson",
    "LogHttp",
    "LogWebSockets",
    "LogSlate",
    "LogUMG",
)

BACKEND_ERROR_PATTERNS = (
    re.compile(r"\bERROR\b"),
    re.compile(r"Exception\b"),
    re.compile(r"UnhandledPromiseRejection"),
    re.compile(r"LockAcquisitionError"),
    re.compile(r"PrismaClient\w*Error"),
    re.compile(r"status[=:\s]+5\d\d\b"),
    re.compile(r"statusCode[\":\s]+5\d\d\b"),
)

BACKEND_WARN_PATTERNS = (
    re.compile(r"\bWARN\b"),
    re.compile(r"status[=:\s]+4\d\d\b"),
    re.compile(r"statusCode[\":\s]+4\d\d\b"),
    re.compile(r"ThrottlerException"),
    re.compile(r"Too Many Requests"),
    re.compile(r"AI turn error"),
)


ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
COMMAND_FAILED_RE = re.compile(r"\b[A-Z][A-Z0-9_-]+\s+failed:")
FLOW_SETUP_FAILED_TOKENS = ("CREATE failed", "JOIN failed", "START failed", "LOGIN failed")
_UE_TS_PREFIX_RE = re.compile(r"^\[\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}\.\d{2}:\d{3}\]\[\s*\d+\]")
_TRACE_TS_PREFIX_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}\.\d{2}\s+")
_NEST_TS_PREFIX_RE = re.compile(r"^\[Nest\]\s+\d+\s+-\s+\d{2}/\d{2}/\d{4},\s+\d{1,2}:\d{2}:\d{2}\s+[AP]M\s+")
_ISO_TS_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\s+")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def normalize_log_signature(line: str) -> str:
    """Strip variable timestamps / PIDs / frame counters so identical warnings group cleanly."""
    s = strip_ansi(line).strip()
    s = _UE_TS_PREFIX_RE.sub("", s).strip()
    s = _TRACE_TS_PREFIX_RE.sub("", s).strip()
    s = _NEST_TS_PREFIX_RE.sub("", s).strip()
    s = _ISO_TS_PREFIX_RE.sub("", s).strip()
    s = re.sub(r"\s+", " ", s)
    return s[:220]


def group_log_lines(lines: list[str]) -> list[dict[str, Any]]:
    """Aggregate identical log/warning/error lines preserving exact total count (never hides behind [:3])."""
    groups: dict[str, dict[str, Any]] = {}
    for raw in lines:
        sig = normalize_log_signature(raw)
        if not sig:
            continue
        g = groups.get(sig)
        if g is None:
            groups[sig] = {"signature": sig, "count": 1, "sample": raw[:260]}
        else:
            g["count"] += 1
    return sorted(groups.values(), key=lambda item: (-int(item["count"]), str(item["signature"])))


def verify_png_integrity(path: Path) -> tuple[bool, str]:
    """Verify real PNG signature, every chunk CRC32, IHDR dimensions, IDAT presence, IEND EOF, and PIL decode."""
    if not path.is_file():
        return False, "missing"
    try:
        data = path.read_bytes()
    except OSError as exc:
        return False, f"read_error({exc})"
    if len(data) < 67:
        return False, f"too_small({len(data)}B)"
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False, "bad_png_signature"

    pos = 8
    n = len(data)
    chunk_idx = 0
    saw_ihdr = False
    saw_idat = False
    saw_iend = False
    width = 0
    height = 0

    while pos < n:
        if pos + 12 > n:
            return False, f"truncated_chunk_header(offset={pos},size={n})"
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        pos += 8
        if pos + length + 4 > n:
            return False, f"truncated_chunk_body({ctype.decode('latin1', 'replace')},need={length},rem={n - pos - 4})"
        cdata = data[pos : pos + length]
        pos += length
        (stored_crc,) = struct.unpack(">I", data[pos : pos + 4])
        pos += 4
        calc_crc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        if calc_crc != stored_crc:
            return False, f"crc_mismatch({ctype.decode('latin1', 'replace')},calc={calc_crc:#x},stored={stored_crc:#x})"
        if chunk_idx == 0:
            if ctype != b"IHDR" or length != 13:
                return False, f"bad_first_chunk({ctype.decode('latin1', 'replace')},len={length})"
            width, height = struct.unpack(">II", cdata[:8])
            if width <= 0 or height <= 0:
                return False, f"invalid_dimensions({width}x{height})"
            saw_ihdr = True
        if ctype == b"IDAT":
            saw_idat = True
        if ctype == b"IEND":
            if length != 0:
                return False, f"non_empty_iend(len={length})"
            saw_iend = True
            if pos != n:
                return False, f"trailing_bytes_after_iend({n - pos}B)"
            break
        chunk_idx += 1

    if not saw_ihdr:
        return False, "missing_ihdr"
    if not saw_idat:
        return False, "missing_idat"
    if not saw_iend:
        return False, "missing_iend_eof"

    try:
        with Image.open(path) as im:
            im.load()
            if im.size != (width, height):
                return False, f"pil_size_mismatch({im.size}!={(width, height)})"
    except Exception as exc:
        return False, f"pil_decode_failed({exc})"

    return True, f"ok:{width}x{height}"


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_dotenv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
            v = v[1:-1]
        out[k] = v
    return out


def resolve_demo_credentials(manifest: dict[str, Any]) -> tuple[str, str]:
    """Load demo host email/password from process env or backend/.env without ever printing them."""
    env_file = load_dotenv(BACKEND_ENV_PATH)

    def _get(key: str) -> str:
        return os.environ.get(key) or env_file.get(key) or ""

    # Check manifest-specified env var names first, then standard S09/S10 keys
    demo = manifest.get("demoUsers") or manifest.get("demoCredentials") or {}
    email_keys = []
    pass_keys = []
    if isinstance(demo, dict):
        for k in ("hostEmailEnv", "emailEnv", "p1EmailEnv"):
            if demo.get(k):
                email_keys.append(str(demo[k]))
        for k in ("hostPasswordEnv", "passwordEnv", "p1PasswordEnv"):
            if demo.get(k):
                pass_keys.append(str(demo[k]))
    email_keys.extend(["S09_DEMO_HOST_EMAIL", "S10_DEMO_HUMAN_EMAIL", "S08_EMAIL"])
    pass_keys.extend(["S09_DEMO_HOST_PASSWORD", "S10_DEMO_HUMAN_PASSWORD", "S08_PASSWORD"])

    email = ""
    password = ""
    for k in email_keys:
        v = _get(k)
        if v:
            email = v
            break
    for k in pass_keys:
        v = _get(k)
        if v:
            password = v
            break

    # Fallback: direct host email in manifest (never password) paired with env password
    if not email and isinstance(demo, dict):
        host_obj = demo.get("host") if isinstance(demo.get("host"), dict) else {}
        email = str(host_obj.get("email") or demo.get("hostEmail") or "")

    if not email or not password:
        raise RuntimeError(
            "Demo credentials not found in process env or backend/.env "
            "(expected S09_DEMO_HOST_EMAIL/S09_DEMO_HOST_PASSWORD or S10_DEMO_HUMAN_EMAIL/PASSWORD). "
            "Run `node tools/s09/ensure-demo-users.cjs` first."
        )
    return email, password


def load_weather_profiles(path: Path) -> dict[str, Any]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    maps = doc.get("maps")
    if isinstance(maps, list):
        by_slug = {m["slug"]: m for m in maps if isinstance(m, dict) and "slug" in m}
    elif isinstance(maps, dict):
        by_slug = {}
        for slug, cfg in maps.items():
            entry = dict(cfg)
            entry.setdefault("slug", slug)
            by_slug[slug] = entry
    else:
        raise ValueError(f"Unsupported maps format in {path}")
    return {
        "raw": doc,
        "enclosureRules": doc.get("enclosureRules") or {},
        "presets": doc.get("presets") or {},
        "anomalies": doc.get("anomalies") or {},
        "maps": by_slug,
    }


def load_stack_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Stack boards manifest not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    # Normalize boards mapping regardless of whether manifest uses list or dict under boards/maps
    boards_by_slug: dict[str, dict[str, Any]] = {}
    src = raw.get("boards") or raw.get("maps") or {}
    if isinstance(src, list):
        for item in src:
            if isinstance(item, dict) and item.get("slug"):
                boards_by_slug[str(item["slug"])] = item
    elif isinstance(src, dict):
        for slug, item in src.items():
            if isinstance(item, dict):
                entry = dict(item)
                entry.setdefault("slug", slug)
                boards_by_slug[str(slug)] = entry
            elif isinstance(item, str):
                boards_by_slug[str(slug)] = {"slug": str(slug), "boardId": item}

    endpoint = (
        raw.get("endpoint")
        or raw.get("graphqlEndpoint")
        or raw.get("graphqlUrl")
        or raw.get("api")
        or "http://127.0.0.1:3000/graphql"
    )
    ws_endpoint = (
        raw.get("wsEndpoint")
        or raw.get("wsUrl")
        or endpoint.replace("https://", "wss://").replace("http://", "ws://")
    )
    return {
        "raw": raw,
        "endpoint": str(endpoint),
        "wsEndpoint": str(ws_endpoint),
        "boards": boards_by_slug,
        "demoUsers": raw.get("demoUsers") or raw.get("demoCredentials") or {},
        "ue5ReadyHeroes": raw.get("ue5ReadyHeroes") or [],
    }


def gql_request(
    endpoint: str,
    query: str,
    variables: dict[str, Any] | None = None,
    token: str | None = None,
    timeout_s: float = 15.0,
) -> dict[str, Any]:
    payload = {"query": query}
    if variables is not None:
        payload["variables"] = variables
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(endpoint, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GraphQL HTTP {exc.code}: {body[:400]}") from exc
    except Exception as exc:
        raise RuntimeError(f"GraphQL transport error ({endpoint}): {exc}") from exc


def gql_login(endpoint: str, email: str, password: str) -> tuple[str, str]:
    q = "mutation L($input: LoginDto!) { login(input: $input) { accessToken user { id username } } }"
    res = gql_request(endpoint, q, {"input": {"email": email, "password": password}})
    if res.get("errors"):
        raise RuntimeError(f"Login failed: {res['errors'][0].get('message')}")
    login = (res.get("data") or {}).get("login") or {}
    token = str(login.get("accessToken") or "")
    uid = str((login.get("user") or {}).get("id") or "")
    if not token or not uid:
        raise RuntimeError("Login returned empty accessToken or user.id")
    return token, uid


def gql_list_heroes(endpoint: str, token: str, manifest_heroes: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    queries = [
        ("catalogHeroes", "query HL($limit: Int) { catalogHeroes(limit: $limit) { items { id name nameEn nameRu health movement playableTier cardCount } } }"),
        ("heroList", "query HL { heroList(limit: 200) { items { id name } } }"),
    ]
    last_err = None
    for field, q in queries:
        try:
            variables = {"limit": 200} if "$limit" in q else None
            res = gql_request(endpoint, q, variables=variables, token=token)
            if res.get("errors"):
                last_err = res["errors"][0].get("message")
                continue
            items = ((res.get("data") or {}).get(field) or {}).get("items") or []
            if items:
                return items
        except Exception as exc:
            last_err = str(exc)
    if manifest_heroes:
        return list(manifest_heroes)
    raise RuntimeError(f"hero catalog query failed: {last_err}")


def gql_check_ai_bot(endpoint: str, token: str) -> dict[str, Any]:
    q = 'query UB($u: String!) { userByUsername(username: $u) { id username } }'
    try:
        res = gql_request(endpoint, q, {"u": "AI Bot"}, token=token)
        if res.get("errors"):
            return {"ok": False, "error": res["errors"][0].get("message")}
        u = (res.get("data") or {}).get("userByUsername")
        if u and u.get("id"):
            return {"ok": True, "id": u["id"], "username": u.get("username")}
        return {"ok": False, "error": "AI Bot user not found"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def gql_my_games(endpoint: str, token: str) -> list[dict[str, Any]]:
    q = "query MG { myGames { id status mode boardId hostId opponentId } }"
    res = gql_request(endpoint, q, token=token)
    if res.get("errors"):
        raise RuntimeError(f"myGames failed: {res['errors'][0].get('message')}")
    return (res.get("data") or {}).get("myGames") or []


def gql_get_game(endpoint: str, token: str, game_id: str) -> dict[str, Any] | None:
    q = (
        "query G($id: String!) { game(id: $id) { "
        "id code status mode boardId hostId opponentId winnerId endedAt "
        "players { userId username heroId seatOrder isReady } "
        "} }"
    )
    res = gql_request(endpoint, q, {"id": game_id}, token=token)
    if res.get("errors"):
        return None
    return (res.get("data") or {}).get("game")


def gql_abort_game(endpoint: str, token: str, game_id: str) -> dict[str, Any]:
    q = "mutation AB($gameId: String!) { abortGame(gameId: $gameId) { id status } }"
    res = gql_request(endpoint, q, {"gameId": game_id}, token=token)
    if res.get("errors"):
        return {"ok": False, "error": res["errors"][0].get("message")}
    g = (res.get("data") or {}).get("abortGame") or {}
    return {"ok": True, "id": g.get("id"), "status": g.get("status")}


def gql_leave_game(endpoint: str, token: str, game_id: str) -> dict[str, Any]:
    q = "mutation LV($gameId: String!) { leaveGame(gameId: $gameId) }"
    res = gql_request(endpoint, q, {"gameId": game_id}, token=token)
    if res.get("errors"):
        return {"ok": False, "error": res["errors"][0].get("message")}
    return {"ok": True}


def cleanup_lingering_games(endpoint: str, token: str, user_id: str) -> list[dict[str, Any]]:
    """Abort or leave any non-terminal games owned by the demo user so MAX_ACTIVE_GAMES=5 never blocks."""
    cleaned: list[dict[str, Any]] = []
    try:
        games = gql_my_games(endpoint, token)
    except Exception as exc:
        return [{"error": f"myGames cleanup query failed: {exc}"}]
    active_statuses = {"PENDING", "LOBBY", "IN_PROGRESS"}
    for g in games:
        st = str(g.get("status") or "")
        gid = str(g.get("id") or "")
        if st not in active_statuses or not gid:
            continue
        if g.get("hostId") == user_id:
            r = gql_abort_game(endpoint, token, gid)
            if not r.get("ok"):
                # Fall back to leaveGame if abort rejected (e.g. already transitioned or LOBBY)
                r2 = gql_leave_game(endpoint, token, gid)
                cleaned.append({"gameId": gid, "prevStatus": st, "action": "abort->leave", "result": r2})
            else:
                cleaned.append({"gameId": gid, "prevStatus": st, "action": "abort", "result": r})
        else:
            r = gql_leave_game(endpoint, token, gid)
            cleaned.append({"gameId": gid, "prevStatus": st, "action": "leave", "result": r})
    return cleaned


def detect_docker_containers() -> tuple[str | None, str | None]:
    """Auto-detect running Unmatched backend and postgres Docker container names."""
    try:
        r = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        if r.returncode != 0:
            return None, None
        names = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
    except Exception:
        return None, None

    backend = None
    postgres = None
    for n in names:
        low = n.lower()
        if "backend" in low and "unmatched" in low:
            backend = n
        if "postgres" in low and "unmatched" in low:
            postgres = n
    if not backend:
        backend = next((n for n in names if "backend" in n.lower()), None)
    if not postgres:
        postgres = next((n for n in names if "postgres" in n.lower()), None)
    return backend, postgres


def query_heroes_with_cards_from_db(pg_container: str | None) -> set[str]:
    """Return set of Hero.id that actually have >=1 Card row in Postgres (safe read-only query)."""
    if not pg_container:
        return set()
    sql = 'SELECT DISTINCT "heroId" FROM "Card" WHERE "heroId" IS NOT NULL;'
    try:
        r = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "unmatched", "-d", "unmatched", "-At", "-c", sql],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        if r.returncode != 0:
            return set()
        return {ln.strip() for ln in r.stdout.splitlines() if ln.strip()}
    except Exception:
        return set()


def query_db_game_actions(pg_container: str | None, game_id: str) -> dict[str, Any]:
    """Read authoritative GameAction rows from Postgres for the played game."""
    if not pg_container or not game_id or not re.match(r"^[A-Za-z0-9_-]{6,64}$", game_id):
        return {"available": False, "count": 0, "byType": {}}
    sql = (
        "SELECT COALESCE(json_agg(json_build_object("
        "'type', type, 'seq', \"sequenceNumber\", 'playerId', \"playerId\""
        ") ORDER BY \"sequenceNumber\", timestamp), '[]'::json) "
        f"FROM \"GameAction\" WHERE \"gameId\" = '{game_id}';"
    )
    try:
        r = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "unmatched", "-d", "unmatched", "-At", "-c", sql],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        if r.returncode != 0:
            return {"available": False, "error": r.stderr.strip()[:200], "count": 0, "byType": {}}
        rows = json.loads(r.stdout.strip() or "[]")
        by_type: dict[str, int] = {}
        max_seq = 0
        for row in rows:
            t = str(row.get("type") or "UNKNOWN")
            by_type[t] = by_type.get(t, 0) + 1
            s = int(row.get("seq") or 0)
            if s > max_seq:
                max_seq = s
        return {"available": True, "count": len(rows), "maxSeq": max_seq, "byType": by_type}
    except Exception as exc:
        return {"available": False, "error": str(exc)[:200], "count": 0, "byType": {}}


def capture_backend_logs(
    backend_container: str | None,
    since_iso: str,
    until_iso: str,
    out_path: Path,
) -> dict[str, Any]:
    if not backend_container:
        return {"available": False, "errorCount": 0, "warningCount": 0, "errors": [], "warnings": []}
    try:
        r = subprocess.run(
            ["docker", "logs", "--since", since_iso, "--until", until_iso, backend_container],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        combined = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
        out_path.write_text(combined, encoding="utf-8", newline="\n")
    except Exception as exc:
        return {
            "available": False,
            "errorCount": 0,
            "warningCount": 0,
            "errors": [f"DOCKER_LOGS_FAILED: {exc}"],
            "warnings": [],
        }

    errors_all: list[str] = []
    warnings_all: list[str] = []
    for raw in combined.splitlines():
        line = strip_ansi(raw).strip()
        if not line:
            continue
        if any(p.search(line) for p in BACKEND_ERROR_PATTERNS):
            errors_all.append(line[:280])
        elif any(p.search(line) for p in BACKEND_WARN_PATTERNS):
            warnings_all.append(line[:280])
    error_groups = group_log_lines(errors_all)
    warning_groups = group_log_lines(warnings_all)
    return {
        "available": True,
        "container": backend_container,
        "lineCount": len(combined.splitlines()),
        "errorCount": len(errors_all),
        "warningCount": len(warnings_all),
        "errors": errors_all[:30],
        "warnings": warnings_all[:30],
        "errorGroups": error_groups,
        "warningGroups": warning_groups,
    }


def wait_for_ue_cmd_lock(context: str, timeout_s: float = 600.0) -> None:
    t0 = time.time()
    warned = False
    while UE_CMD_LOCK.exists():
        if time.time() - t0 > timeout_s:
            raise TimeoutError(f"Timed out waiting for {UE_CMD_LOCK} ({context})")
        if not warned:
            print(f"  [lock] waiting for {UE_CMD_LOCK} ({context})...", flush=True)
            warned = True
        time.sleep(2.0)


def pick_hero_for_map(
    slug: str,
    idx: int,
    heroes: list[dict[str, Any]],
    heroes_with_cards: set[str],
    mode: str,
) -> dict[str, Any]:
    by_name = {str(h.get("name") or "").strip().lower(): h for h in heroes}
    playable = [h for h in heroes if (not heroes_with_cards or h.get("id") in heroes_with_cards)]
    if not playable:
        playable = heroes

    def _find(name: str) -> dict[str, Any] | None:
        h = by_name.get(name.strip().lower())
        if h and (not heroes_with_cards or h.get("id") in heroes_with_cards):
            return h
        # Partial / alias match (e.g. "Little Red" vs "Little Red Riding Hood")
        low = name.strip().lower()
        for cand in playable:
            cn = str(cand.get("name") or "").strip().lower()
            if cn.startswith(low) or low.startswith(cn):
                return cand
        return None

    if mode == "thematic":
        wanted = THEMATIC_HERO_BY_MAP.get(slug)
        if wanted:
            found = _find(wanted)
            if found:
                return found

    fallback_name = STABLE_HERO_FALLBACKS[idx % len(STABLE_HERO_FALLBACKS)]
    found = _find(fallback_name)
    if found:
        return found
    return playable[idx % len(playable)]


def devexec_send_quit(devexec_dir: Path, timeout_s: float = 20.0) -> bool:
    """Send clean `quit` through -DevExec so Unreal runs EndPlay and flushes live-mix.wav."""
    if not (devexec_dir / "ready.json").is_file():
        return False
    max_seq = 0
    for p in devexec_dir.glob("*-*.*"):
        m = re.match(r"(?:cmd|done)-(\d+)\.", p.name)
        if m:
            max_seq = max(max_seq, int(m.group(1)))
    seq = max_seq + 1
    tmp = devexec_dir / f"cmd-{seq}.tmp"
    cmd = devexec_dir / f"cmd-{seq}.txt"
    tmp.write_text("quit\n", encoding="utf-8")
    tmp.replace(cmd)
    done = devexec_dir / f"done-{seq}.json"
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if done.is_file():
            return True
        time.sleep(0.1)
    return True


def safe_stop_ue_process(
    proc: subprocess.Popen,
    ident: dict[str, Any] | None,
    devexec_dir: Path,
    grace_s: float = 22.0,
) -> tuple[bool, int | None]:
    """Ask UE to exit cleanly via DevExec `quit`, wait for EndPlay/WAV flush, fail-closed kill only if stuck."""
    if proc.poll() is not None:
        return True, proc.returncode

    devexec_send_quit(devexec_dir, timeout_s=5.0)
    t0 = time.time()
    while time.time() - t0 < grace_s:
        if proc.poll() is not None:
            return True, proc.returncode
        time.sleep(0.25)

    # Fail-closed process identity verification before force-killing
    exe = (ident or {}).get("exe") or str(LIVE.UE_EDITOR)
    ctime = (ident or {}).get("create_time_utc")
    try:
        still_ours = process_matches(proc.pid, exe=exe, create_time_utc=ctime)
    except ProcessListUnavailable:
        still_ours = proc.poll() is None

    if still_ours and proc.poll() is None:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False)
        try:
            proc.wait(timeout=8.0)
        except subprocess.TimeoutExpired:
            pass
    return False, proc.poll()


def parse_trace_telemetry(trace_path: Path, expected_slug: str, expected_profile_id: str = "") -> dict[str, Any]:
    """Parse client.trace.log for gameplay actions, perf, weather, audio, and error signals."""
    if not trace_path.is_file():
        return {"exists": False, "errors": ["CLIENT_TRACE_MISSING"]}

    text = trace_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    game_id = None
    m_room = re.search(r"createGame -> room=([A-Za-z0-9_-]+)", text)
    if m_room:
        game_id = m_room.group(1)

    subscribed = "SUBSCRIBED gameStateUpdated" in text
    stage_started = ("AUTO complete: room started" in text) or subscribed
    # Capture the IN-MATCH board profile (after room/match start, before any post-GAME_OVER lobby return
    # which re-renders the SC-02 marmoreal-original menu backdrop).
    in_match = False
    match_profiles: list[str] = []
    for ln in lines:
        if "SNAPSHOT applied seq=" in ln or "SUBSCRIBED gameStateUpdated" in ln or "AUTO complete: room started" in ln:
            in_match = True
        if "LEFT room=" in ln:
            in_match = False
        mp = re.search(r"ARTPREVIEW board active profile=(\S+)", ln)
        if mp and in_match:
            match_profiles.append(mp.group(1))
    board_profiles = re.findall(r"ARTPREVIEW board active profile=(\S+)", text)
    active_profile = match_profiles[-1] if match_profiles else (board_profiles[-1] if board_profiles else None)
    valid_profiles = {expected_slug, f"{expected_slug}-original", f"{expected_slug}-authored"}
    if expected_profile_id:
        valid_profiles.add(expected_profile_id)

    seqs = [int(m) for m in re.findall(r"SNAPSHOT applied seq=(\d+)", text)]
    max_seq = max(seqs) if seqs else 0
    snapshots_count = len(seqs)

    own_turns = [int(m) for m in re.findall(r"S09AUTO own turn #(\d+)", text)]
    turn_counts = [int(m) for m in re.findall(r"turnCount=(\d+)", text)]
    cue_moves = re.findall(r"CUE move (\S+) \((-?\d+),(-?\d+)\)->\((-?\d+),(-?\d+)\) seq=(\d+)", text)
    attacks_sent = len(re.findall(r"\bATTACK sent\b", text))
    attacks_done = len(re.findall(r"\bATTACK done seq=\d+", text))
    defenses_sent = len(re.findall(r"\bDEFENSE sent\b", text))
    no_defenses_sent = len(re.findall(r"\bNO-DEFENSE sent\b", text))
    resolves_sent = len(re.findall(r"\bRESOLVE sent\b", text))
    combats_resolved = len(re.findall(r"\bCOMBAT-RESULT seq=\d+", text))
    schemes_done = len(re.findall(r"\bSCHEME done seq=\d+", text))
    pending_resolved = len(re.findall(r"\bPEND resolve done seq=\d+", text))
    result_match = re.search(r"RESULT seq=(\d+) outcome=([A-Z]+)", text)

    weather_sweep_steps = [ln.strip() for ln in lines if "WEATHER-SWEEP step=" in ln]
    weather_sweep_done = any("WEATHER-SWEEP done" in ln for ln in lines)
    weather_lines = [ln.strip() for ln in lines if ("WEATHER" in ln or "ARTPREVIEW weather " in ln)]

    # Perf windows from -S08Perf + SHOT hitch markers
    perf_fps: list[float] = []
    perf_frame_avg: list[float] = []
    perf_frame_p95: list[float] = []
    perf_gpu_avg: list[float] = []
    perf_game_avg: list[float] = []
    perf_in_match_game_avg: list[float] = []
    perf_hitches50: list[int] = []
    shot_hitch_ms: list[float] = []
    saw_match_start = False
    for ln in lines:
        if "AUDIO-REC start" in ln or "SNAPSHOT applied seq=" in ln:
            saw_match_start = True
        if "SHOT hitch " in ln:
            mh = re.search(r"\bms=([\d.]+)", ln)
            if mh:
                shot_hitch_ms.append(float(mh.group(1)))
        if "PERF window " in ln or "PERF summary scope=started" in ln:
            m_fps = re.search(r"\bfps=([\d.]+)", ln)
            m_avg = re.search(r"frameMs avg=([\d.]+)", ln)
            m_p95 = re.search(r"frameMs avg=[\d.]+ p50=[\d.]+ p95=([\d.]+)", ln)
            m_gpu = re.search(r"gpuMs avg=([\d.]+)", ln)
            m_game = re.search(r"gameMs avg=([\d.]+)", ln)
            m_h50 = re.search(r"\bhitches50=(\d+)", ln)
            if m_fps:
                perf_fps.append(float(m_fps.group(1)))
            if m_avg:
                perf_frame_avg.append(float(m_avg.group(1)))
            if m_p95:
                perf_frame_p95.append(float(m_p95.group(1)))
            if m_gpu:
                perf_gpu_avg.append(float(m_gpu.group(1)))
            if m_game:
                gval = float(m_game.group(1))
                perf_game_avg.append(gval)
                if saw_match_start and "PERF window " in ln:
                    perf_in_match_game_avg.append(gval)
            if m_h50 and "PERF window " in ln:
                perf_hitches50.append(int(m_h50.group(1)))

    # Audio recording trace line
    audio_rec_start = None
    audio_rec_stop = None
    audio_master_gain = None
    for ln in lines:
        if "AUDIO-REC start" in ln:
            audio_rec_start = ln.strip()
            mg = re.search(r"master=([\d.]+)", ln)
            if mg:
                audio_master_gain = float(mg.group(1))
        elif "AUDIO-REC stop" in ln:
            audio_rec_stop = ln.strip()
            mg = re.search(r"master=([\d.]+)", ln)
            if mg:
                audio_master_gain = float(mg.group(1))

    # Error/rejection scanning (BUG-LIVE-11: catch RESOLVE failed: and generic command failed:, never lose counts)
    flow_errors: list[str] = []
    rejects: list[str] = []
    ws_issues: list[str] = []
    audio_issues: list[str] = []
    stuck_signals: list[str] = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        is_flow_setup_fail = "[error]" in s or any(tok in s for tok in FLOW_SETUP_FAILED_TOKENS)
        if is_flow_setup_fail:
            flow_errors.append(s[:240])
        is_cmd_fail = (
            "RESOLVE failed:" in s
            or (not is_flow_setup_fail and bool(COMMAND_FAILED_RE.search(s)))
            or "Invalid phase" in s
            or "rejected" in s.lower()
            or "backoff" in s.lower()
        )
        if is_cmd_fail:
            rejects.append(s[:240])
        if "WS closed" in s or "WS error" in s or "WS disconnect" in s or "SESSION_EXPIRED" in s:
            ws_issues.append(s[:240])
        if "AUDIO-REC unavailable" in s or ("AUDIO-REC stop" in s and "ok=0" in s):
            audio_issues.append(s[:240])
        if "missing bank" in s.lower() or "unknown bank" in s.lower():
            audio_issues.append(s[:240])
        if "stayed open after" in s or "mandatory pending without a legal pick" in s or "retries exhausted" in s:
            stuck_signals.append(s[:240])

    flow_error_groups = group_log_lines(flow_errors)
    reject_groups = group_log_lines(rejects)
    ws_issue_groups = group_log_lines(ws_issues)
    audio_issue_groups = group_log_lines(audio_issues)
    stuck_signal_groups = group_log_lines(stuck_signals)

    return {
        "exists": True,
        "lineCount": len(lines),
        "gameId": game_id,
        "subscribed": subscribed,
        "stageStarted": stage_started,
        "activeBoardProfile": active_profile,
        "boardProfileMatches": (active_profile in valid_profiles) if active_profile else None,
        "snapshotsApplied": snapshots_count,
        "maxSeq": max_seq,
        "ownTurns": max(own_turns) if own_turns else 0,
        "maxTurnCount": max(turn_counts) if turn_counts else 0,
        "cueMoves": len(cue_moves),
        "attacksSent": attacks_sent,
        "attacksDone": attacks_done,
        "defensesSent": defenses_sent,
        "noDefensesSent": no_defenses_sent,
        "resolvesSent": resolves_sent,
        "combatsResolved": combats_resolved,
        "schemesDone": schemes_done,
        "pendingResolved": pending_resolved,
        "reachedGameOver": bool(result_match),
        "gameOverOutcome": result_match.group(2) if result_match else None,
        "weatherSweepStepsLogged": len(weather_sweep_steps),
        "weatherSweepDone": weather_sweep_done,
        "weatherTraceCount": len(weather_lines),
        "perf": {
            "windows": len(perf_fps),
            "fpsMean": round(sum(perf_fps) / len(perf_fps), 2) if perf_fps else None,
            "fpsMin": round(min(perf_fps), 2) if perf_fps else None,
            "frameMsAvg": round(sum(perf_frame_avg) / len(perf_frame_avg), 2) if perf_frame_avg else None,
            "frameMsP95Max": round(max(perf_frame_p95), 2) if perf_frame_p95 else None,
            "gpuMsAvg": round(sum(perf_gpu_avg) / len(perf_gpu_avg), 2) if perf_gpu_avg else None,
            "gameMsAvg": round(sum(perf_game_avg) / len(perf_game_avg), 2) if perf_game_avg else None,
            "inMatchGameMsAvg": (
                round(sum(perf_in_match_game_avg) / len(perf_in_match_game_avg), 2)
                if perf_in_match_game_avg
                else None
            ),
            "hitches50Total": sum(perf_hitches50),
        },
        "shotHitches": {
            "count": len(shot_hitch_ms),
            "over200msCount": sum(1 for ms in shot_hitch_ms if ms >= 200.0),
            "maxMs": round(max(shot_hitch_ms), 1) if shot_hitch_ms else 0.0,
            "meanMs": round(sum(shot_hitch_ms) / len(shot_hitch_ms), 1) if shot_hitch_ms else 0.0,
        },
        "audioRec": {
            "started": audio_rec_start is not None,
            "stopped": audio_rec_stop is not None,
            "stopOk": bool(audio_rec_stop and "ok=1" in audio_rec_stop),
            "masterGain": audio_master_gain,
            "stopLine": audio_rec_stop,
        },
        "flowErrorCount": len(flow_errors),
        "flowErrors": flow_errors[:30],
        "flowErrorGroups": flow_error_groups,
        "rejectCount": len(rejects),
        "rejects": rejects[:30],
        "rejectGroups": reject_groups,
        "wsIssueCount": len(ws_issues),
        "wsIssues": ws_issues[:30],
        "wsIssueGroups": ws_issue_groups,
        "audioIssueCount": len(audio_issues),
        "audioIssues": audio_issues[:30],
        "audioIssueGroups": audio_issue_groups,
        "stuckSignalCount": len(stuck_signals),
        "stuckSignals": stuck_signals[:20],
        "stuckSignalGroups": stuck_signal_groups,
    }


def scan_engine_log(log_path: Path) -> dict[str, Any]:
    if not log_path.is_file():
        return {
            "logFound": False,
            "crashCount": 0,
            "errorCount": 1,
            "warningCount": 0,
            "logConfigWarningCount": 0,
            "benignSuppressedCount": 0,
            "crashes": [],
            "errors": ["UE5_ENGINE_LOG_MISSING"],
            "warnings": [],
            "errorGroups": [{"signature": "UE5_ENGINE_LOG_MISSING", "count": 1, "sample": "UE5_ENGINE_LOG_MISSING"}],
            "warningGroups": [],
            "logConfigWarnings": [],
            "logConfigWarningGroups": [],
        }
    errors_all: list[str] = []
    warnings_all: list[str] = []
    crash_markers: list[str] = []
    log_config_warnings_all: list[str] = []
    benign_suppressed = 0
    for raw in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        # BUG-LIVE-11: report LogConfig warnings separately instead of silently dropping them in the benign whitelist
        if "LogConfig: Warning:" in raw:
            log_config_warnings_all.append(raw.strip()[:260])
            continue
        if any(b in raw for b in BENIGN_ENGINE_PATTERNS):
            benign_suppressed += 1
            continue
        is_crash = (
            "Fatal error" in raw
            or "Assertion failed" in raw
            or "Ensure condition failed" in raw
            or "Unhandled Exception" in raw
            or "GPU Crash dump" in raw
        )
        is_err = is_crash or ": Error:" in raw
        is_warn = ": Warning:" in raw
        if is_crash:
            crash_markers.append(raw.strip()[:260])
        if is_err:
            errors_all.append(raw.strip()[:260])
        elif is_warn and any(cat in raw for cat in WATCHED_ENGINE_WARN_CATS):
            warnings_all.append(raw.strip()[:260])

    error_groups = group_log_lines(errors_all)
    warning_groups = group_log_lines(warnings_all)
    log_config_groups = group_log_lines(log_config_warnings_all)
    return {
        "logFound": True,
        "crashCount": len(crash_markers),
        "errorCount": len(errors_all),
        "warningCount": len(warnings_all),
        "logConfigWarningCount": len(log_config_warnings_all),
        "benignSuppressedCount": benign_suppressed,
        "crashes": crash_markers[:20],
        "errors": errors_all[:40],
        "warnings": warnings_all[:40],
        "errorGroups": error_groups,
        "warningGroups": warning_groups,
        "logConfigWarnings": log_config_warnings_all[:20],
        "logConfigWarningGroups": log_config_groups,
    }


def analyze_live_wav(wav_path: Path, master_gain: float | None) -> dict[str, Any]:
    """Full WAV DSP audit matching Phase W4 gates (LUFS-I, true peak <= -1.0 dBTP, 0 NaN/clipping, L/R)."""
    base = FULL_QA.analyze_ue5_wav(wav_path)
    if not base.get("exists"):
        return base

    issues = list(base.get("issues") or [])
    nan_count = 0
    lufs_i = None
    lra = None
    true_peak_db = None
    norm_lufs_i = None
    norm_tp_db = None
    gain_corr_db = round(-20.0 * math.log10(master_gain), 2) if (master_gain and master_gain > 0) else 0.0

    try:
        arr_ch, sr = AUDIO_LOOP.read_wav(wav_path)
        nan_count = int(np.sum(~np.isfinite(arr_ch)))
        if nan_count > 0:
            issues.append(f"NON_FINITE_SAMPLES({nan_count})")
        ebur = AUDIO_LOOP.lufs(arr_ch, sr)
        lufs_i = round(float(ebur["I"]), 2)
        lra = round(float(ebur["LRA"]), 2)
        true_peak_db = round(float(ebur["TP"]), 2)
        norm_lufs_i = round(lufs_i + gain_corr_db, 2)
        norm_tp_db = round(true_peak_db + gain_corr_db, 2)
    except Exception as exc:
        nan_count = -1
        issues.append(f"EBUR128_ERROR({exc})")

    if float(base.get("durationS") or 0.0) < 5.0:
        issues.append(f"SHORT_LIVE_RECORDING({base.get('durationS')}s < 5.0s)")
    if true_peak_db is not None and true_peak_db > -1.0:
        issues.append(f"TRUE_PEAK_HOT({true_peak_db}dBTP > -1.0)")
    if lufs_i is not None:
        if lufs_i < -42.0:
            issues.append(f"LUFS_TOO_QUIET({lufs_i}LUFS < -42.0)")
        elif lufs_i > -12.0:
            issues.append(f"LUFS_TOO_LOUD({lufs_i}LUFS > -12.0)")

    # Deduplicate issues preserving order
    dedup_issues: list[str] = []
    for it in issues:
        if it not in dedup_issues:
            dedup_issues.append(it)

    out = dict(base)
    out.update({
        "nanCount": nan_count,
        "lufsI": lufs_i,
        "lra": lra,
        "truePeakDb": true_peak_db,
        "masterGain": master_gain,
        "masterCorrectionDb": gain_corr_db,
        "normalizedLufsI": norm_lufs_i,
        "normalizedTruePeakDb": norm_tp_db,
        "issues": dedup_issues,
        "pass": len(dedup_issues) == 0,
    })
    return out


def _get_any(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def audit_weather_sweep_telemetry(
    slug: str,
    map_dir: Path,
    map_cfg: dict[str, Any],
    weather_profiles: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Audit weather-sweep-telemetry.json against every enclosure, guardrail, and sweep-step requirement."""
    bugs: list[dict[str, Any]] = []
    telem_path = map_dir / "weather-sweep-telemetry.json"
    if not telem_path.is_file():
        bugs.append({
            "sev": "P0",
            "cat": "weather.telemetry_missing",
            "msg": f"{slug}: weather-sweep-telemetry.json missing (sweep did not complete or write output)",
        })
        return {"exists": False, "stepCount": 0, "steps": []}, bugs

    try:
        doc = json.loads(telem_path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:
        bugs.append({
            "sev": "P0",
            "cat": "weather.telemetry_corrupt",
            "msg": f"{slug}: weather-sweep-telemetry.json failed JSON parse: {exc}",
        })
        return {"exists": True, "parseError": str(exc), "stepCount": 0, "steps": []}, bugs

    steps = doc.get("steps") if isinstance(doc, dict) else (doc if isinstance(doc, list) else [])
    if not isinstance(steps, list) or not steps:
        bugs.append({
            "sev": "P0",
            "cat": "weather.sweep_empty",
            "msg": f"{slug}: weather-sweep-telemetry.json contains 0 steps",
        })
        return {"exists": True, "stepCount": 0, "steps": []}, bugs

    total_expected = int(doc.get("totalSteps") or len(steps)) if isinstance(doc, dict) else len(steps)
    completed_steps = int(doc.get("completedSteps") or len(steps)) if isinstance(doc, dict) else len(steps)
    sweep_completed = bool(doc.get("completed", True)) if isinstance(doc, dict) else True
    if not sweep_completed or completed_steps < total_expected:
        bugs.append({
            "sev": "P0",
            "cat": "weather.sweep_incomplete",
            "msg": f"{slug}: sweep incomplete completed={sweep_completed} ({completed_steps}/{total_expected} steps)",
        })

    enclosure = str(map_cfg.get("enclosure") or "outdoor")
    enc_rules = (weather_profiles.get("enclosureRules") or {}).get(enclosure) or {}
    allow_canopy = bool(map_cfg.get("allowBoardCanopy", enc_rules.get("allowBoardCanopy", True)))
    expect_lpf = bool(map_cfg.get("lpfEnabled", enc_rules.get("lpfEnabled", False)))
    allowed_presets = [str(p) for p in (map_cfg.get("allowed") or [])]

    seen_presets: set[str] = set()
    seen_labels: list[str] = []
    seen_actions: list[str] = []
    fps_vals: list[float] = []
    frame_ms_vals: list[float] = []
    shot_files_ok: list[str] = []
    shot_files_bad: list[str] = []
    png_checked_paths: set[Path] = set()
    png_corrupt: list[dict[str, str]] = []
    max_live_particles = 0
    max_emitters = 0
    blizzard_max_particles: int | None = None
    thunderstorm_max_emitters: int | None = None

    saw_default = False
    saw_final_stand = False
    saw_thunder = False
    saw_spot = False
    saw_rm = False
    saw_off = False
    saw_auto = False

    base_intensities_by_preset: dict[str, float] = {}
    final_stand_check: dict[str, Any] = {}
    thunder_check: dict[str, Any] = {}
    spot_check: dict[str, Any] = {}
    rm_check: dict[str, Any] = {}
    off_check: dict[str, Any] = {}
    auto_check: dict[str, Any] = {}
    any_in_combat = False
    max_sweep_turn = 0

    for idx, st in enumerate(steps):
        if not isinstance(st, dict):
            continue
        label = str(_get_any(st, "label", "name", "stepLabel", "id", default=f"step-{idx}")).lower()
        action = str(_get_any(st, "action", default="")).lower()
        seen_labels.append(label)
        seen_actions.append(action)
        preset = str(_get_any(st, "preset", "presetId", "activePreset", default=""))
        if preset:
            seen_presets.add(preset)

        intensity = float(_get_any(st, "intensity", "effectiveIntensity", default=0.0) or 0.0)
        emitters = int(_get_any(st, "emitters", "emitterCount", default=0) or 0)
        live_particles = int(_get_any(st, "liveParticles", "particles", default=0) or 0)
        if live_particles > max_live_particles:
            max_live_particles = live_particles
        if emitters > max_emitters:
            max_emitters = emitters
        if preset == "blizzard":
            blizzard_max_particles = max(blizzard_max_particles or 0, live_particles)
        if preset == "thunderstorm":
            thunderstorm_max_emitters = max(thunderstorm_max_emitters or 0, emitters)
        canopy_emitters = int(_get_any(st, "canopyEmitters", "canopyEmitterCount", default=0) or 0)
        flash = float(_get_any(st, "flash", "weatherFlash", default=0.0) or 0.0)
        peak_flash = float(_get_any(st, "peakFlash", default=flash) or 0.0)
        lantern_flicker = float(_get_any(st, "lanternFlickerMul", "lanternFlicker", default=1.0) or 1.0)
        lpf_enabled = bool(_get_any(st, "lpfEnabled", "muffled", default=False))
        lpf_hz = float(_get_any(st, "lpfHz", "lpfCutoffHz", default=0.0) or 0.0)
        beds_playing = int(_get_any(st, "weatherBedsPlaying", "bedsPlaying", default=0) or 0)
        thunder_trig = bool(_get_any(st, "thunderTriggered", "thunderFired", default=False))
        thunder_bank = str(_get_any(st, "thunderBank", default="") or "")
        thunder_delay_ms = int(_get_any(st, "thunderDelayMs", default=0) or 0)
        spot_trig = bool(_get_any(st, "spotTriggered", "spotFired", default=False))
        spot_bank = str(_get_any(st, "spotBank", default="") or "")
        rm_flag = (action == "reduced_motion") or bool(_get_any(st, "reducedMotion", "rm", default=False))
        fs_flag = (action == "final_stand") or bool(_get_any(st, "finalStand", "bFinalStand", default=False))
        is_off_step = (action == "mode_off") or (label == "off" or label == "mode_off")
        is_auto_step = (action == "restore_auto") or (label in ("auto", "restore_auto"))
        if bool(st.get("inCombat")):
            any_in_combat = True
        tn = int(_get_any(st, "turnNumber", default=0) or 0)
        if tn > max_sweep_turn:
            max_sweep_turn = tn

        fps = _get_any(st, "fps", default=None)
        frame_ms = _get_any(st, "frameMs", "frameTimeMs", default=None)
        if fps is not None and float(fps) > 0:
            fps_vals.append(float(fps))
        if frame_ms is not None and float(frame_ms) > 0:
            frame_ms_vals.append(float(frame_ms))

        # 1) Enclosure canopy guardrail on EVERY single step
        if not allow_canopy and canopy_emitters > 0:
            bugs.append({
                "sev": "P0",
                "cat": "weather.canopy_leak",
                "msg": f"{slug} [{label}/{preset}]: canopyEmitters={canopy_emitters} > 0 on {enclosure} map (allowBoardCanopy=false)",
            })

        # 2) Underground flash guardrail on EVERY single step
        if enclosure == "underground" and (flash > 0.001 or peak_flash > 0.001):
            bugs.append({
                "sev": "P0",
                "cat": "weather.underground_flash",
                "msg": f"{slug} [{label}/{preset}]: flash={flash:.3f} peakFlash={peak_flash:.3f} > 0 on underground map",
            })

        # 3) Record baseline non-FinalStand non-RM intensity per preset
        if action in ("default", "preset") and not fs_flag and not rm_flag and preset and preset not in base_intensities_by_preset:
            base_intensities_by_preset[preset] = intensity

        if action == "default" or "default" in label:
            saw_default = True

        # 4) LPF check during active weather on muffled enclosures
        if expect_lpf and not is_off_step and preset not in ("", "clear") and beds_playing > 0:
            if not lpf_enabled or lpf_hz <= 0.0:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.lpf_missing",
                    "msg": f"{slug} [{label}/{preset}]: expected LPF on {enclosure}, got lpfEnabled={lpf_enabled} lpfHz={lpf_hz}",
                })

        # 5) FinalStand escalation check
        if action == "final_stand":
            saw_final_stand = True
            base_i = base_intensities_by_preset.get(preset)
            final_stand_check = {
                "label": label,
                "preset": preset,
                "intensity": intensity,
                "baseIntensity": base_i,
                "lanternFlickerMul": lantern_flicker,
                "escalated": (intensity > base_i + 0.01) if base_i is not None else (intensity > 1.0),
            }
            if base_i is not None and preset != "clear" and intensity <= base_i + 0.01:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.final_stand_no_boost",
                    "msg": f"{slug} [{label}/{preset}]: FinalStand=1 intensity={intensity:.3f} did not increase above base={base_i:.3f}",
                })

        # 6) ForceThunder step
        if action == "force_thunder":
            saw_thunder = True
            thunder_check = {
                "label": label,
                "preset": preset,
                "thunderTriggered": thunder_trig,
                "thunderBank": thunder_bank,
                "thunderDelayMs": thunder_delay_ms,
                "peakFlash": peak_flash,
                "subtitleEmitted": bool(st.get("thunderSubtitleEmitted")),
            }
            if not thunder_trig:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.thunder_not_triggered",
                    "msg": f"{slug} [{label}/{preset}]: force_thunder step reported thunderTriggered=false",
                })

        # 7) ForceSpot step
        if action == "force_spot":
            saw_spot = True
            spot_check = {
                "label": label,
                "preset": preset,
                "spotTriggered": spot_trig,
                "spotBank": spot_bank,
                "lpfEnabled": lpf_enabled,
                "lpfHz": lpf_hz,
            }
            if not spot_trig:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.spot_not_triggered",
                    "msg": f"{slug} [{label}/{preset}]: force_spot step reported spotTriggered=false",
                })

        # 8) ReducedMotion=1 photosensitivity guardrails
        if action == "reduced_motion":
            saw_rm = True
            rm_check = {
                "label": label,
                "preset": preset,
                "flash": flash,
                "peakFlash": peak_flash,
                "lanternFlickerMul": lantern_flicker,
                "liveParticles": live_particles,
                "thunderTriggered": thunder_trig,
            }
            if flash > 0.001 or peak_flash > 0.001:
                bugs.append({
                    "sev": "P0",
                    "cat": "weather.rm_flash_violation",
                    "msg": f"{slug} [{label}/{preset}]: ReducedMotion=1 flash={flash:.4f} peakFlash={peak_flash:.4f} != 0",
                })
            if abs(lantern_flicker - 1.0) > 0.01:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.rm_flicker_violation",
                    "msg": f"{slug} [{label}/{preset}]: ReducedMotion=1 lanternFlickerMul={lantern_flicker:.3f} != 1.0",
                })

        # 9) WeatherMode=off step
        if is_off_step:
            saw_off = True
            off_check = {
                "label": label,
                "emitters": emitters,
                "liveParticles": live_particles,
                "weatherBedsPlaying": beds_playing,
            }
            if emitters > 0:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.off_emitters_leak",
                    "msg": f"{slug} [{label}]: WeatherMode=off still has emitters={emitters}",
                })
            if beds_playing > 0:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.off_audio_leak",
                    "msg": f"{slug} [{label}]: WeatherMode=off still has weatherBedsPlaying={beds_playing}",
                })

        # 10) WeatherMode=auto recovery step
        if is_auto_step:
            saw_auto = True
            auto_check = {
                "label": label,
                "preset": preset,
                "source": st.get("source"),
                "intensity": intensity,
                "emitters": emitters,
                "liveParticles": live_particles,
                "weatherBedsPlaying": beds_playing,
            }
            if not preset:
                bugs.append({
                    "sev": "P1",
                    "cat": "weather.auto_recovery_failed",
                    "msg": f"{slug} [{label}]: WeatherMode=auto recovery left preset empty",
                })

        # 11) Verify step screenshot file (real PNG header / CRC / IEND / PIL decode check!)
        shot_rel = _get_any(st, "screenshot", "shot", "screenshotPath", "image", default="")
        shot_saved = st.get("screenshotSaved", True)
        if shot_rel:
            sp = Path(str(shot_rel))
            if not sp.is_absolute():
                sp = map_dir / sp
            if not shot_saved or not sp.is_file():
                shot_files_bad.append(f"{label}:missing({sp.name},saved={shot_saved})")
            elif sp.stat().st_size < 15_000:
                shot_files_bad.append(f"{label}:tiny({sp.stat().st_size}B)")
                if sp.suffix.lower() == ".png":
                    png_checked_paths.add(sp.resolve())
                    ok_png, reason = verify_png_integrity(sp)
                    if not ok_png:
                        png_corrupt.append({"file": sp.name, "label": label, "reason": reason})
            else:
                if sp.suffix.lower() == ".png":
                    png_checked_paths.add(sp.resolve())
                    ok_png, reason = verify_png_integrity(sp)
                    if not ok_png:
                        shot_files_bad.append(f"{label}:corrupt_png({sp.name}:{reason})")
                        png_corrupt.append({"file": sp.name, "label": label, "reason": reason})
                    else:
                        shot_files_ok.append(str(sp))
                else:
                    shot_files_ok.append(str(sp))

    # Also verify ANY other *.png files written in map_dir (so no truncated PNG slips past telemetry)
    for extra_png in sorted(map_dir.glob("*.png")):
        resolved = extra_png.resolve()
        if resolved in png_checked_paths:
            continue
        png_checked_paths.add(resolved)
        ok_png, reason = verify_png_integrity(extra_png)
        if not ok_png:
            png_corrupt.append({"file": extra_png.name, "label": "extra", "reason": reason})

    if png_corrupt:
        bugs.append({
            "sev": "P0",
            "cat": "visual.corrupt_png",
            "count": len(png_corrupt),
            "msg": f"{slug}: {len(png_corrupt)} corrupt/truncated PNG(s): "
                   + ", ".join(f"{c['file']}({c['reason']})" for c in png_corrupt[:6]),
        })

    # Check all allowed presets were visited
    missing_allowed = [p for p in allowed_presets if p not in seen_presets]
    if missing_allowed:
        bugs.append({
            "sev": "P1",
            "cat": "weather.missing_allowed_presets",
            "msg": f"{slug}: sweep missed allowed preset(s): {missing_allowed} (seen={sorted(seen_presets)})",
        })

    for flag_name, seen in (
        ("default", saw_default),
        ("final_stand", saw_final_stand),
        ("reduced_motion", saw_rm),
        ("mode_off", saw_off),
        ("restore_auto", saw_auto),
    ):
        if not seen:
            bugs.append({
                "sev": "P1",
                "cat": "weather.missing_sweep_phase",
                "msg": f"{slug}: sweep missing required phase '{flag_name}' (actions={seen_actions})",
            })

    if shot_files_bad:
        bugs.append({
            "sev": "P1",
            "cat": "weather.sweep_shots_missing",
            "msg": f"{slug}: {len(shot_files_bad)} sweep screenshot(s) invalid: {shot_files_bad[:5]}",
        })

    mean_fps = round(sum(fps_vals) / len(fps_vals), 2) if fps_vals else None
    min_fps = round(min(fps_vals), 2) if fps_vals else None
    p95_frame_ms = round(float(np.percentile(frame_ms_vals, 95.0)), 2) if frame_ms_vals else None
    if mean_fps is not None and mean_fps < 20.0:
        bugs.append({
            "sev": "P1",
            "cat": "perf.low_fps",
            "msg": f"{slug}: low sweep FPS mean={mean_fps} min={min_fps} p95FrameMs={p95_frame_ms}",
        })

    summary = {
        "exists": True,
        "completed": sweep_completed,
        "totalSteps": total_expected,
        "completedSteps": completed_steps,
        "stepCount": len(steps),
        "labels": seen_labels,
        "actions": seen_actions,
        "seenPresets": sorted(seen_presets),
        "missingAllowedPresets": missing_allowed,
        "phases": {
            "default": saw_default,
            "finalStand": saw_final_stand,
            "thunder": saw_thunder,
            "spot": saw_spot,
            "reducedMotion": saw_rm,
            "off": saw_off,
            "auto": saw_auto,
        },
        "finalStandCheck": final_stand_check,
        "thunderCheck": thunder_check,
        "thunderSubtitleEmitted": bool(thunder_check.get("subtitleEmitted")) if thunder_check else None,
        "spotCheck": spot_check,
        "reducedMotionCheck": rm_check,
        "offCheck": off_check,
        "autoCheck": auto_check,
        "anyInCombat": any_in_combat,
        "maxTurnNumber": max_sweep_turn,
        "maxLiveParticles": max_live_particles,
        "maxEmitters": max_emitters,
        "blizzardMaxParticles": blizzard_max_particles,
        "thunderstormMaxEmitters": thunderstorm_max_emitters,
        "shotsOkCount": len(shot_files_ok),
        "shotsBad": shot_files_bad,
        "pngIntegrity": {
            "checked": len(png_checked_paths),
            "ok": len(png_checked_paths) - len(png_corrupt),
            "corruptCount": len(png_corrupt),
            "corrupt": png_corrupt,
        },
        "fpsMean": mean_fps,
        "fpsMin": min_fps,
        "frameMsP95": p95_frame_ms,
        "rawPath": str(telem_path),
    }
    return summary, bugs


def pick_representative_screenshot(map_dir: Path, slug: str, map_cfg: dict[str, Any]) -> Path | None:
    """Choose the best live-gameplay + Weather Switcher bar 1920x1080 screenshot and save representative JPG."""
    candidates = sorted(
        [p for p in map_dir.glob("sweep-*.*") if p.suffix.lower() in (".png", ".jpg", ".jpeg") and p.stat().st_size > 15_000]
    )
    if not candidates:
        candidates = sorted(
            [p for p in map_dir.glob("*.png") if p.stat().st_size > 15_000]
        )
    if not candidates:
        return None

    # Prefer active non-clear, non-off, non-rm weather shot (storm / blizzard / anomaly / rain / fog / default)
    preferred_tokens = ("thunderstorm", "blizzard", "anomaly", "final", "light_rain", "snowfall", "heavy_fog", "default")
    chosen = None
    for tok in preferred_tokens:
        for p in candidates:
            low = p.name.lower()
            if tok in low and "off" not in low and "rm" not in low and "reduced" not in low:
                chosen = p
                break
        if chosen:
            break
    if chosen is None:
        non_off = [p for p in candidates if "off" not in p.name.lower()]
        chosen = non_off[len(non_off) // 2] if non_off else candidates[0]

    dst = map_dir / "representative-live-1920x1080.jpg"
    im = Image.open(chosen).convert("RGB")
    im.save(dst, format="JPEG", quality=92)
    return dst


def build_live_contact_sheet(
    out_root: Path,
    slugs: list[str],
    results_by_slug: dict[str, Any],
    dest_path: Path,
) -> Path | None:
    tiles: list[Image.Image] = []
    for slug in slugs:
        rec = results_by_slug.get(slug) or {}
        shot = out_root / "maps" / slug / "representative-live-1920x1080.jpg"
        if not shot.is_file():
            # Placeholder tile so missing map is visually obvious!
            im = Image.new("RGB", (640, 360), (42, 16, 18))
        else:
            im = Image.open(shot).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)

        gp = rec.get("gameplay") or {}
        ws = rec.get("weatherSweep") or {}
        aw = rec.get("audioWav") or {}
        status = "PASS" if rec.get("pass") else f"BUGS({rec.get('p0p1Count', '?')})"
        col = (120, 255, 160) if rec.get("pass") else (255, 95, 95)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 640, 24], fill=(8, 10, 16))
        hero = str(rec.get("heroP1") or "?")[:14]
        turns = gp.get("maxTurnCount", gp.get("ownTurns", 0))
        cmbs = gp.get("combatsResolved", 0)
        steps = ws.get("stepCount", 0)
        fps = ws.get("fpsMean") or (gp.get("perf") or {}).get("fpsMean") or "?"
        lufs = aw.get("lufsI")
        dr.text(
            (6, 5),
            f"{slug} | {hero} | T={turns} C={cmbs} W={steps} | {fps}fps {lufs}LUFS | {status}",
            fill=col,
        )
        tiles.append(im)

    if not tiles:
        return None
    cols = 5 if len(tiles) >= 10 else min(len(tiles), 3)
    tw, th = 640, 360
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 10, 14))
    for i, im in enumerate(tiles):
        canvas.paste(im, ((i % cols) * tw, (i // cols) * th))
    canvas.save(dest_path, format="JPEG", quality=88)
    return dest_path


def export_timeline_screenshots(
    out_root: Path,
    results_by_slug: dict[str, Any],
    timeline_dir: Path,
) -> list[dict[str, str]]:
    """Copy 4 diverse full-window 1920x1080 live playtest screenshots into conversation brain dir."""
    timeline_dir.mkdir(parents=True, exist_ok=True)
    picks = [
        ("marmoreal", "live-playtest-marmoreal-1920x1080.jpg", "Marmoreal live match HUD with Weather Switcher bar"),
        ("baskerville-manor", "live-playtest-baskerville-manor-1920x1080.jpg", "Baskerville Manor live storm match and switcher"),
        ("sanctum-sanctorum", "live-playtest-sanctum-sanctorum-1920x1080.jpg", "Sanctum Sanctorum indoor live playtest weather sweep"),
        ("naglfar", "live-playtest-naglfar-1920x1080.jpg", "Naglfar blizzard live match with Weather Switcher"),
    ]
    exported: list[dict[str, str]] = []
    for slug, dst_name, caption in picks:
        src = out_root / "maps" / slug / "representative-live-1920x1080.jpg"
        if src.is_file():
            dst = timeline_dir / dst_name
            shutil.copy2(src, dst)
            exported.append({"slug": slug, "path": str(dst.resolve()), "caption": caption})
    return exported


def run_one_map(
    slug: str,
    idx: int,
    board_entry: dict[str, Any],
    map_cfg: dict[str, Any],
    weather_profiles: dict[str, Any],
    hero_p1: dict[str, Any],
    endpoint: str,
    email: str,
    password: str,
    token: str,
    user_id: str,
    backend_container: str | None,
    pg_container: str | None,
    out_root: Path,
    args: argparse.Namespace,
) -> dict[str, Any]:
    t_start = time.time()
    since_iso = utc_now_iso()
    map_dir = out_root / "maps" / slug
    if map_dir.exists():
        shutil.rmtree(map_dir, ignore_errors=True)
    map_dir.mkdir(parents=True, exist_ok=True)
    devexec_dir = map_dir / "devexec"
    devexec_dir.mkdir(parents=True, exist_ok=True)

    trace_path = map_dir / "client.trace.log"
    engine_log_path = map_dir / "ue5-engine.log"
    wav_path = map_dir / "live-mix.wav"
    backend_log_path = map_dir / "backend-docker.log"

    board_id = str(board_entry.get("boardId") or board_entry.get("id") or "")
    board_name = str(board_entry.get("boardName") or board_entry.get("name") or slug)
    hero_id = str(hero_p1.get("id") or "")
    hero_name = str(hero_p1.get("name") or "?")

    bugs: list[dict[str, Any]] = []

    # 1. Clean up any lingering active games for demo user before launching
    pre_cleanup = cleanup_lingering_games(endpoint, token, user_id)

    # 2. Respect UE locks
    wait_for_ue_cmd_lock(f"live-playtest:{slug}")
    R.acquire_gpu_lock(f"live-playtest:{slug}")

    proc: subprocess.Popen | None = None
    ident: dict[str, Any] | None = None
    clean_exit = False
    exit_code: int | None = None
    exit_reason = "unknown"
    game_id: str | None = None

    try:
        cli_args = [
            str(LIVE.UE_EDITOR),
            str(args.uproject),
            "/Game/S08/S08Arena?game=/Script/Unmatched.S08FlowGameMode",
            "-game",
            "-windowed",
            "-resx=1920",
            "-resy=1080",
            "-ForceRes",
            "-RenderOffScreen",
            "-nosplash",
            "-unattended",
            "-S08RenderPreset=High",
            f"-S08Api={endpoint}",
            "-S08Auto",
            "-S08Create",
            "-S08Mode=VS_AI",
            f"-S08BoardId={board_id}",
            f"-S08HeroId={hero_id}",
            "-S09Flow",
            f"-S09Combat={args.combat_plan}",
            "-S08WeatherSwitcher",
            f"-S08WeatherSweepDir={map_dir.resolve()}",
            f"-S08WeatherSweepStepS={args.step_s:g}",
            "-S08WeatherSweepExit",
            f"-S08AudioRecord={wav_path.resolve()}",
            "-S08Perf",
            f"-S08Trace={trace_path.resolve()}",
            f"-abslog={engine_log_path.resolve()}",
            f"-DevExec={devexec_dir.resolve()}",
            f"-S08ExitAfter={args.max_run_s}",
            "-ExecCmds=DisableAllScreenMessages",
        ]
        if args.extra_ue_args:
            cli_args.extend(args.extra_ue_args.split())

        env = dict(os.environ)
        env["S08_EMAIL"] = email
        env["S08_PASSWORD"] = password

        proc = subprocess.Popen(
            cli_args,
            cwd=str(LIVE.UE_EDITOR.parent),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        try:
            ident = get_process_identity(proc.pid)
        except ProcessListUnavailable:
            ident = None

        match_started_at: float | None = None
        last_seq = -1
        last_seq_at = time.time()
        subscribed = False
        sweep_done_at: float | None = None
        telem_path = map_dir / "weather-sweep-telemetry.json"
        deadline = time.time() + float(args.max_run_s) + 25.0

        while time.time() < deadline:
            if proc.poll() is not None:
                clean_exit = True
                exit_code = proc.returncode
                exit_reason = "natural_exit"
                break

            now = time.time()
            if trace_path.is_file():
                txt = trace_path.read_text(encoding="utf-8", errors="replace")
                if not game_id:
                    mr = re.search(r"createGame -> room=([A-Za-z0-9_-]+)", txt)
                    if mr:
                        game_id = mr.group(1)
                if not subscribed and "SUBSCRIBED gameStateUpdated" in txt:
                    subscribed = True
                    match_started_at = now
                    last_seq_at = now
                seqs = [int(m) for m in re.findall(r"SNAPSHOT applied seq=(\d+)", txt)]
                if seqs and max(seqs) > last_seq:
                    last_seq = max(seqs)
                    last_seq_at = now
                if sweep_done_at is None and ("WEATHER-SWEEP done" in txt) and telem_path.is_file():
                    sweep_done_at = now

                # Check completion condition: sweep finished AND telemetry written AND gameplay ran
                if sweep_done_at is not None and match_started_at is not None:
                    live_elapsed = now - match_started_at
                    has_combat = "COMBAT-RESULT seq=" in txt
                    has_turns = len(re.findall(r"S09AUTO own turn #\d+", txt)) >= 2
                    grace_ok = (now - sweep_done_at) >= 1.8
                    if grace_ok and (live_elapsed >= args.min_gameplay_s or has_combat or has_turns or "RESULT seq=" in txt):
                        exit_reason = "sweep_and_gameplay_complete"
                        clean_exit, exit_code = safe_stop_ue_process(proc, ident, devexec_dir, grace_s=24.0)
                        break

            # Startup watchdog: if not subscribed within 75s of launch, abort cleanly
            if not subscribed and (now - t_start) > 75.0:
                exit_reason = "startup_timeout"
                bugs.append({
                    "sev": "P0",
                    "cat": "gameplay.startup_timeout",
                    "msg": f"{slug}: UE client did not reach SUBSCRIBED/Started within 75s",
                })
                clean_exit, exit_code = safe_stop_ue_process(proc, ident, devexec_dir, grace_s=15.0)
                break

            # Mid-match stall watchdog (only after sweep not yet done or gameplay completely frozen)
            if subscribed and (now - last_seq_at) > float(args.stall_s) and sweep_done_at is not None:
                exit_reason = "stream_stall_post_sweep"
                bugs.append({
                    "sev": "P1",
                    "cat": "gameplay.stream_stall",
                    "msg": f"{slug}: no new SNAPSHOT seq for {args.stall_s}s after sweep (lastSeq={last_seq})",
                })
                clean_exit, exit_code = safe_stop_ue_process(proc, ident, devexec_dir, grace_s=20.0)
                break

            time.sleep(1.0)
        else:
            exit_reason = "hard_timeout"
            bugs.append({
                "sev": "P0",
                "cat": "gameplay.hard_timeout",
                "msg": f"{slug}: hit hard run timeout ({args.max_run_s}s)",
            })
            clean_exit, exit_code = safe_stop_ue_process(proc, ident, devexec_dir, grace_s=18.0)

        if not clean_exit:
            bugs.append({
                "sev": "P1",
                "cat": "client.unclean_exit",
                "msg": f"{slug}: UE client required forced taskkill after clean quit grace (exit_reason={exit_reason})",
            })
        if exit_code not in (0, None):
            bugs.append({
                "sev": "P0",
                "cat": "client.nonzero_exit",
                "msg": f"{slug}: UE client exited with code {exit_code} ({exit_reason})",
            })
    finally:
        if proc is not None and proc.poll() is None:
            safe_stop_ue_process(proc, ident, devexec_dir, grace_s=10.0)
        R.release_gpu_lock()

    until_iso = utc_now_iso()

    # 3. Parse trace, recover gameId if needed, check backend game row, and cleanly abort/finish match
    expected_profile_id = str(map_cfg.get("profileId") or slug)
    trace_info = parse_trace_telemetry(trace_path, slug, expected_profile_id)
    if not game_id and trace_info.get("gameId"):
        game_id = str(trace_info["gameId"])

    backend_game_before = gql_get_game(endpoint, token, game_id) if game_id else None
    post_abort = None
    if game_id and backend_game_before:
        st = str(backend_game_before.get("status") or "")
        if st not in ("FINISHED", "ABORTED"):
            post_abort = gql_abort_game(endpoint, token, game_id)
            if not post_abort.get("ok"):
                # Re-read: may have reached FINISHED concurrently
                recheck = gql_get_game(endpoint, token, game_id)
                if not recheck or recheck.get("status") != "FINISHED":
                    bugs.append({
                        "sev": "P1",
                        "cat": "backend.cleanup_abort_failed",
                        "msg": f"{slug}: failed to abort game {game_id}: {post_abort.get('error')}",
                    })
    # Also sweep any other lingering non-terminal games owned by demo user
    post_cleanup = cleanup_lingering_games(endpoint, token, user_id)

    # Identify P2 hero name from backend game row if available
    hero_p2_name = None
    if backend_game_before and isinstance(backend_game_before.get("players"), list):
        for p in backend_game_before["players"]:
            if p.get("userId") != user_id:
                hero_p2_name = p.get("heroId")

    # 4. Authoritative DB GameActions + Backend Docker logs + Engine log + Weather Sweep + Audio WAV
    db_actions = query_db_game_actions(pg_container, game_id or "")
    backend_log_audit = capture_backend_logs(backend_container, since_iso, until_iso, backend_log_path)
    engine_log_audit = scan_engine_log(engine_log_path)
    weather_audit, weather_bugs = audit_weather_sweep_telemetry(slug, map_dir, map_cfg, weather_profiles)
    bugs.extend(weather_bugs)

    master_gain = (trace_info.get("audioRec") or {}).get("masterGain")
    wav_audit = analyze_live_wav(wav_path, master_gain)

    # 5. Evaluate Gameplay / Audio / Log bugs honestly (BUG-LIVE-11: aggregate with exact count, ZERO [:3] hiding!)
    combat_tokens = [t.strip().lower() for t in str(args.combat_plan or "").split("+") if t.strip()]
    attack_plan_enabled = "attack" in combat_tokens

    def _emit_grouped_bugs(sev: str, cat: str, groups: list[dict[str, Any]], sev_fn=None) -> None:
        for grp in groups:
            cnt = int(grp.get("count") or 1)
            sample = str(grp.get("sample") or grp.get("signature") or "")
            eff_sev = sev_fn(sample) if sev_fn else sev
            prefix = f"{slug} (x{cnt})" if cnt > 1 else slug
            bugs.append({
                "sev": eff_sev,
                "cat": cat,
                "count": cnt,
                "signature": str(grp.get("signature") or sample[:220]),
                "msg": f"{prefix}: {sample}",
            })

    if not trace_info.get("exists"):
        bugs.append({"sev": "P0", "cat": "gameplay.no_trace", "count": 1, "msg": f"{slug}: client.trace.log missing"})
    else:
        if not trace_info.get("stageStarted"):
            bugs.append({"sev": "P0", "cat": "gameplay.never_started", "count": 1, "msg": f"{slug}: match never entered Started/Subscribed"})
        if trace_info.get("boardProfileMatches") is False:
            bugs.append({
                "sev": "P0",
                "cat": "gameplay.wrong_board_profile",
                "count": 1,
                "msg": f"{slug}: UE loaded profile='{trace_info.get('activeBoardProfile')}' instead of '{slug}'",
            })
        if trace_info.get("maxSeq", 0) < 3:
            bugs.append({
                "sev": "P0",
                "cat": "gameplay.no_progression",
                "count": 1,
                "msg": f"{slug}: match progressed only to seq={trace_info.get('maxSeq', 0)}",
            })
        if trace_info.get("cueMoves", 0) == 0 and (db_actions.get("byType") or {}).get("MANEUVER", 0) == 0:
            bugs.append({
                "sev": "P1",
                "cat": "gameplay.no_moves",
                "count": 1,
                "msg": f"{slug}: 0 CUE moves and 0 DB MANEUVER actions observed",
            })
        if attack_plan_enabled and trace_info.get("attacksSent", 0) == 0:
            bugs.append({
                "sev": "P1",
                "cat": "gameplay.no_p1_attacks",
                "count": 1,
                "msg": f"{slug}: --combat-plan={args.combat_plan} includes 'attack' but attacksSent=0 (attacksDone=0)",
            })
        _emit_grouped_bugs("P0", "gameplay.flow_error", trace_info.get("flowErrorGroups") or [])
        _emit_grouped_bugs(
            "P2",
            "gameplay.command_reject",
            trace_info.get("rejectGroups") or [],
            sev_fn=lambda s: "P1" if ("Invalid phase" in s or "Not in combat phase" in s) else "P2",
        )
        _emit_grouped_bugs("P1", "gameplay.ws_issue", trace_info.get("wsIssueGroups") or [])
        _emit_grouped_bugs("P1", "gameplay.stuck_signal", trace_info.get("stuckSignalGroups") or [])
        _emit_grouped_bugs("P1", "audio.trace_issue", trace_info.get("audioIssueGroups") or [])

        audio_rec = trace_info.get("audioRec") or {}
        if audio_rec.get("started") and not audio_rec.get("stopped"):
            bugs.append({
                "sev": "P2",
                "cat": "audio.rec_stop_missing",
                "count": 1,
                "msg": f"{slug}: AUDIO-REC start logged without matching AUDIO-REC stop before trace close",
            })

    if not wav_audit.get("pass"):
        for iss in wav_audit.get("issues") or ["AUDIO_AUDIT_FAIL"]:
            sev = "P0" if ("MISSING" in iss or "SILENT" in iss or "NON_FINITE" in iss) else "P1"
            bugs.append({"sev": sev, "cat": "audio.wav_dsp", "count": 1, "msg": f"{slug}: {iss}"})

    if engine_log_audit.get("crashCount", 0) > 0:
        _emit_grouped_bugs("P0", "ue.crash_assert", group_log_lines(engine_log_audit.get("crashes") or []))
    if engine_log_audit.get("errorCount", 0) > 0:
        _emit_grouped_bugs("P1", "ue.engine_error", engine_log_audit.get("errorGroups") or [])
    if engine_log_audit.get("warningCount", 0) > 0:
        _emit_grouped_bugs("P2", "ue.engine_warning", engine_log_audit.get("warningGroups") or [])

    if backend_log_audit.get("errorCount", 0) > 0:
        _emit_grouped_bugs("P1", "backend.error", backend_log_audit.get("errorGroups") or [])
    if backend_log_audit.get("warningCount", 0) > 0:
        _emit_grouped_bugs("P2", "backend.warning", backend_log_audit.get("warningGroups") or [])

    # 6. Representative 1920x1080 screenshot
    rep_shot = pick_representative_screenshot(map_dir, slug, map_cfg)
    if rep_shot is None:
        bugs.append({"sev": "P1", "cat": "visual.no_screenshot", "count": 1, "msg": f"{slug}: no live playtest screenshot captured"})

    # Ensure every bug entry carries an integer `count`
    for b in bugs:
        b.setdefault("count", 1)

    # Clean up transient devexec cmd/done files to keep evidence tidy
    shutil.rmtree(devexec_dir, ignore_errors=True)

    p0_count = sum(1 for b in bugs if b["sev"] == "P0")
    p1_count = sum(1 for b in bugs if b["sev"] == "P1")
    p2_count = sum(1 for b in bugs if b["sev"] == "P2")
    raw_events_total = sum(int(b.get("count") or 1) for b in bugs)

    rec: dict[str, Any] = {
        "slug": slug,
        "index": idx,
        "boardId": board_id,
        "boardName": board_name,
        "enclosure": str(map_cfg.get("enclosure") or "outdoor"),
        "defaultPreset": str(map_cfg.get("defaultPreset") or "clear"),
        "anomalyVariant": map_cfg.get("anomalyVariant") or None,
        "combatPlan": args.combat_plan,
        "attackPlanEnabled": attack_plan_enabled,
        "heroP1": hero_name,
        "heroP1Id": hero_id,
        "heroP2Id": hero_p2_name,
        "gameId": game_id,
        "startedAtUtc": since_iso,
        "endedAtUtc": until_iso,
        "seconds": round(time.time() - t_start, 2),
        "exitReason": exit_reason,
        "exitCode": exit_code,
        "cleanExit": clean_exit,
        "pass": (p0_count == 0 and p1_count == 0),
        "p0Count": p0_count,
        "p1Count": p1_count,
        "p2Count": p2_count,
        "p0p1Count": p0_count + p1_count,
        "bugCount": len(bugs),
        "bugEventsTotal": raw_events_total,
        "bugs": bugs,
        "gameplay": trace_info,
        "dbActions": db_actions,
        "backendGameStatus": (backend_game_before or {}).get("status"),
        "postAbort": post_abort,
        "preCleanupCount": len(pre_cleanup),
        "postCleanupCount": len(post_cleanup),
        "weatherSweep": weather_audit,
        "audioWav": wav_audit,
        "engineLog": engine_log_audit,
        "backendLog": backend_log_audit,
        "representativeShot": str(rep_shot) if rep_shot else None,
    }
    write_json_atomic(map_dir / "live-playtest-map-report.json", rec, indent=2)
    return rec


def save_summary(
    out_root: Path,
    endpoint: str,
    ws_endpoint: str,
    ordered_slugs: list[str],
    results: dict[str, Any],
    timeline_exports: list[dict[str, str]],
    sheet_path: Path | None,
    combat_plan: str = "defend+resolve+scheme",
) -> dict[str, Any]:
    ordered = {s: results[s] for s in ordered_slugs if s in results}
    all_bugs: list[dict[str, Any]] = []
    by_cat: dict[str, int] = {}
    by_cat_raw: dict[str, int] = {}
    for s, r in ordered.items():
        for b in r.get("bugs") or []:
            entry = dict(b)
            entry.setdefault("count", 1)
            entry["map"] = s
            all_bugs.append(entry)
            by_cat[b["cat"]] = by_cat.get(b["cat"], 0) + 1
            by_cat_raw[b["cat"]] = by_cat_raw.get(b["cat"], 0) + int(entry["count"])

    p0 = sum(1 for b in all_bugs if b["sev"] == "P0")
    p1 = sum(1 for b in all_bugs if b["sev"] == "P1")
    p2 = sum(1 for b in all_bugs if b["sev"] == "P2")
    raw_p0 = sum(int(b.get("count") or 1) for b in all_bugs if b["sev"] == "P0")
    raw_p1 = sum(int(b.get("count") or 1) for b in all_bugs if b["sev"] == "P1")
    raw_p2 = sum(int(b.get("count") or 1) for b in all_bugs if b["sev"] == "P2")

    # Aggregate BUG-LIVE-11 metrics cleanly across played maps
    combat_tokens = [t.strip().lower() for t in str(combat_plan or "").split("+") if t.strip()]
    attack_plan_enabled = "attack" in combat_tokens
    total_attacks_sent = 0
    total_attacks_done = 0
    maps_with_attack = 0

    thunder_emitted_count = 0
    thunder_total_count = 0
    thunder_missing_maps: list[str] = []

    log_config_total = 0
    log_config_maps = 0
    log_config_all_lines: list[str] = []

    audio_rec_stopped_count = 0
    audio_rec_not_stopped_maps: list[str] = []

    png_checked_total = 0
    png_ok_total = 0
    png_corrupt_files: list[dict[str, Any]] = []

    blizzard_max_particles = 0
    thunderstorm_max_emitters = 0
    overall_max_particles = 0
    overall_max_emitters = 0
    shot_hitches_total = 0
    shot_hitches_over200 = 0
    shot_hitch_max_ms = 0.0

    for slug, r in ordered.items():
        gp = r.get("gameplay") or {}
        ws = r.get("weatherSweep") or {}
        el = r.get("engineLog") or {}

        a_sent = int(gp.get("attacksSent") or 0)
        a_done = int(gp.get("attacksDone") or 0)
        total_attacks_sent += a_sent
        total_attacks_done += a_done
        if a_sent > 0:
            maps_with_attack += 1

        tc = ws.get("thunderCheck") or {}
        if tc or ws.get("thunderSubtitleEmitted") is not None:
            thunder_total_count += 1
            emitted = bool(tc.get("subtitleEmitted") if tc else ws.get("thunderSubtitleEmitted"))
            if emitted:
                thunder_emitted_count += 1
            else:
                thunder_missing_maps.append(slug)

        lc_cnt = int(el.get("logConfigWarningCount") or 0)
        log_config_total += lc_cnt
        if lc_cnt > 0:
            log_config_maps += 1
            log_config_all_lines.extend(el.get("logConfigWarnings") or [])

        ar = gp.get("audioRec") or {}
        if ar.get("stopped"):
            audio_rec_stopped_count += 1
        else:
            audio_rec_not_stopped_maps.append(slug)

        pi = ws.get("pngIntegrity") or {}
        png_checked_total += int(pi.get("checked") or 0)
        png_ok_total += int(pi.get("ok") or 0)
        for c in pi.get("corrupt") or []:
            png_corrupt_files.append({"map": slug, **c})

        bliz_p = ws.get("blizzardMaxParticles")
        if bliz_p is not None and int(bliz_p) > blizzard_max_particles:
            blizzard_max_particles = int(bliz_p)
        ts_e = ws.get("thunderstormMaxEmitters")
        if ts_e is not None and int(ts_e) > thunderstorm_max_emitters:
            thunderstorm_max_emitters = int(ts_e)
        overall_max_particles = max(overall_max_particles, int(ws.get("maxLiveParticles") or 0))
        overall_max_emitters = max(overall_max_emitters, int(ws.get("maxEmitters") or 0))

        sh = gp.get("shotHitches") or {}
        shot_hitches_total += int(sh.get("count") or 0)
        shot_hitches_over200 += int(sh.get("over200msCount") or 0)
        shot_hitch_max_ms = max(shot_hitch_max_ms, float(sh.get("maxMs") or 0.0))

    played_n = len(ordered)
    summary = {
        "schema": "unmatched.live-playtest-29-summary/1",
        "generatedAtUtc": utc_now_iso(),
        "endpoint": endpoint,
        "wsEndpoint": ws_endpoint,
        "ueBinary": str(LIVE.UE_EDITOR),
        "combatPlan": combat_plan,
        "attackPlanEnabled": attack_plan_enabled,
        "totalMapsExpected": len(ordered_slugs),
        "totalMapsPlayed": played_n,
        "passCount": sum(1 for r in ordered.values() if r.get("pass")),
        "failCount": sum(1 for r in ordered.values() if not r.get("pass")),
        "bugsTotal": len(all_bugs),
        "bugsRawEventsTotal": raw_p0 + raw_p1 + raw_p2,
        "bugsBySeverity": {"P0": p0, "P1": p1, "P2": p2},
        "bugsRawEventsBySeverity": {"P0": raw_p0, "P1": raw_p1, "P2": raw_p2},
        "bugsByCategory": dict(sorted(by_cat.items(), key=lambda kv: (-kv[1], kv[0]))),
        "bugsRawEventsByCategory": dict(sorted(by_cat_raw.items(), key=lambda kv: (-kv[1], kv[0]))),
        "attacks": {
            "planEnabled": attack_plan_enabled,
            "attacksSent": total_attacks_sent,
            "attacksDone": total_attacks_done,
            "mapsWithAttack": maps_with_attack,
            "ratio": f"{maps_with_attack}/{played_n}",
        },
        "thunderSubtitleEmitted": {
            "emitted": thunder_emitted_count,
            "total": thunder_total_count,
            "ratio": f"{thunder_emitted_count}/{thunder_total_count}",
            "missingMaps": thunder_missing_maps,
        },
        "logConfigWarnings": {
            "total": log_config_total,
            "mapsAffected": log_config_maps,
            "groups": group_log_lines(log_config_all_lines),
        },
        "audioRecStopped": {
            "stopped": audio_rec_stopped_count,
            "total": played_n,
            "ratio": f"{audio_rec_stopped_count}/{played_n}",
            "notStoppedMaps": audio_rec_not_stopped_maps,
        },
        "pngIntegrity": {
            "checked": png_checked_total,
            "ok": png_ok_total,
            "corruptCount": len(png_corrupt_files),
            "corruptFiles": png_corrupt_files,
        },
        "weatherBudgets": {
            "blizzardMaxParticles": blizzard_max_particles,
            "thunderstormMaxEmitters": thunderstorm_max_emitters,
            "overallMaxParticles": overall_max_particles,
            "overallMaxEmitters": overall_max_emitters,
        },
        "shotHitches": {
            "count": shot_hitches_total,
            "over200msCount": shot_hitches_over200,
            "maxMs": round(shot_hitch_max_ms, 1),
        },
        "contactSheet": str(sheet_path) if sheet_path else None,
        "timelineScreenshots": timeline_exports,
        "bugs": all_bugs,
        "maps": ordered,
    }
    write_json_atomic(out_root / "live-playtest-29-summary.json", summary, indent=2)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Full Live 29-Map Unmatched Playtest Harness")
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--weather-profiles", type=Path, default=WEATHER_PROFILES_PATH)
    ap.add_argument("--uproject", type=Path, default=MAIN_UPROJECT)
    ap.add_argument(
        "--out",
        "--out-dir",
        dest="out",
        type=Path,
        default=DEFAULT_OUT,
        help="Output directory for maps/, live-playtest-29-summary.json, and contact sheet",
    )
    ap.add_argument("--maps", default="all", help="'all' or comma-separated list of map slugs")
    ap.add_argument("--step-s", type=float, default=2.6, help="Seconds per Weather Switcher sweep step")
    ap.add_argument("--min-gameplay-s", type=float, default=26.0, help="Min live gameplay seconds after match start")
    ap.add_argument("--max-run-s", type=int, default=180, help="Hard per-map UE timeout (-S08ExitAfter)")
    ap.add_argument("--stall-s", type=int, default=65, help="Stream stall timeout in seconds")
    ap.add_argument("--heroes-mode", choices=("thematic", "stable"), default="thematic")
    ap.add_argument(
        "--combat-plan",
        default="defend+resolve+scheme",
        help="-S09Combat plan tokens (e.g. defend+resolve+scheme or attack+defend+resolve+scheme)",
    )
    ap.add_argument("--extra-ue-args", default="", help="Space-separated extra UE CLI flags")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--timeline-dir", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    weather_profiles = load_weather_profiles(args.weather_profiles)
    manifest = load_stack_manifest(args.manifest)
    endpoint = manifest["endpoint"]
    ws_endpoint = manifest["wsEndpoint"]
    boards = manifest["boards"]

    # Canonical 29-map order from S08WeatherProfiles.json
    all_slugs = list(weather_profiles["maps"].keys())
    if args.maps == "all":
        target_slugs = list(all_slugs)
    else:
        want = [s.strip() for s in args.maps.split(",") if s.strip()]
        unknown = [s for s in want if s not in weather_profiles["maps"]]
        if unknown:
            print(f"ERROR: unknown map slug(s): {unknown}", file=sys.stderr)
            return 2
        target_slugs = want

    missing_in_manifest = [s for s in target_slugs if s not in boards or not (boards[s].get("boardId") or boards[s].get("id"))]
    if missing_in_manifest:
        print(f"ERROR: map(s) missing live boardId in {args.manifest}: {missing_in_manifest}", file=sys.stderr)
        return 2

    email, password = resolve_demo_credentials(manifest)
    token, user_id = gql_login(endpoint, email, password)
    token_issued_at = time.time()
    heroes = gql_list_heroes(endpoint, token, manifest.get("ue5ReadyHeroes"))
    ai_bot = gql_check_ai_bot(endpoint, token)
    backend_container, pg_container = detect_docker_containers()
    heroes_with_cards = {str(h["id"]) for h in heroes if int(h.get("cardCount") or 0) > 0}
    if not heroes_with_cards:
        heroes_with_cards = query_heroes_with_cards_from_db(pg_container)

    print(
        f"LIVE 29-MAP PLAYTEST | endpoint={endpoint} | maps={len(target_slugs)}/{len(all_slugs)} | "
        f"heroes={len(heroes)} (withCards={len(heroes_with_cards)}) | "
        f"aiBot={ai_bot.get('ok')} ({ai_bot.get('username') or ai_bot.get('error')}) | "
        f"docker backend={backend_container} pg={pg_container}",
        flush=True,
    )
    if not ai_bot.get("ok"):
        print(f"WARNING: VS_AI bot lookup failed: {ai_bot}", file=sys.stderr)

    if args.dry_run:
        for i, slug in enumerate(target_slugs, 1):
            h = pick_hero_for_map(slug, i - 1, heroes, heroes_with_cards, args.heroes_mode)
            b = boards[slug]
            print(
                f"  [{i:2d}/{len(target_slugs)}] {slug:24s} boardId={b.get('boardId') or b.get('id')} "
                f"hero={h.get('name')} ({h.get('id')}) enc={weather_profiles['maps'][slug].get('enclosure')}",
                flush=True,
            )
        return 0

    args.out.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {}
    summary_path = args.out / "live-playtest-29-summary.json"
    if summary_path.is_file() and (args.skip_existing or args.maps != "all"):
        try:
            prev = json.loads(summary_path.read_text(encoding="utf-8"))
            results.update(prev.get("maps") or {})
        except Exception:
            pass

    last_map_start_at = 0.0
    for i, slug in enumerate(target_slugs, 1):
        existing = args.out / "maps" / slug / "live-playtest-map-report.json"
        if args.skip_existing and existing.is_file():
            rec = json.loads(existing.read_text(encoding="utf-8"))
            results[slug] = rec
            print(f"[{i:2d}/{len(target_slugs)}] {slug:24s} SKIP (pass={rec.get('pass')} bugs={rec.get('bugCount')})", flush=True)
            continue

        # Respect startGame/abortGame 5/min throttle: ensure >= 13s between map starts
        if last_map_start_at > 0:
            gap = time.time() - last_map_start_at
            if gap < 13.0:
                time.sleep(13.0 - gap)
        last_map_start_at = time.time()

        # Reuse 15m JWT across maps; refresh only after 11 minutes
        if time.time() - token_issued_at > 660.0:
            token, user_id = gql_login(endpoint, email, password)
            token_issued_at = time.time()

        hero = pick_hero_for_map(slug, i - 1, heroes, heroes_with_cards, args.heroes_mode)
        mcfg = weather_profiles["maps"][slug]
        bentry = boards[slug]
        print(
            f"[{i:2d}/{len(target_slugs)}] {slug} (enc={mcfg.get('enclosure')}, boardId={bentry.get('boardId') or bentry.get('id')}, "
            f"hero={hero.get('name')})...",
            flush=True,
        )
        rec = run_one_map(
            slug=slug,
            idx=i,
            board_entry=bentry,
            map_cfg=mcfg,
            weather_profiles=weather_profiles,
            hero_p1=hero,
            endpoint=endpoint,
            email=email,
            password=password,
            token=token,
            user_id=user_id,
            backend_container=backend_container,
            pg_container=pg_container,
            out_root=args.out,
            args=args,
        )
        results[slug] = rec
        gp = rec["gameplay"]
        ws = rec["weatherSweep"]
        aw = rec["audioWav"]
        el = rec["engineLog"]
        bl = rec["backendLog"]
        pi = ws.get("pngIntegrity") or {}
        ar = gp.get("audioRec") or {}
        tag = "PASS" if rec["pass"] else f"FAIL(P0={rec['p0Count']},P1={rec['p1Count']},P2={rec['p2Count']})"
        print(
            f"  -> {rec['seconds']:5.1f}s | {tag:22s} | seq={gp.get('maxSeq')} T={gp.get('maxTurnCount')} "
            f"mv={gp.get('cueMoves')} atk={gp.get('attacksSent')}/{gp.get('attacksDone')} cmb={gp.get('combatsResolved')} | "
            f"sweep={ws.get('stepCount')}steps {ws.get('fpsMean')}fps png={pi.get('ok', 0)}/{pi.get('checked', 0)} | "
            f"LUFS={aw.get('lufsI')} TP={aw.get('truePeakDb')}dBTP recStop={int(bool(ar.get('stopped')))} | "
            f"ue={el.get('errorCount')}E/{el.get('warningCount')}W(cfg={el.get('logConfigWarningCount', 0)}) "
            f"be={bl.get('errorCount')}E/{bl.get('warningCount')}W",
            flush=True,
        )
        for b in rec["bugs"][:10]:
            print(f"     [{b['sev']}] {b['cat']} (x{b.get('count', 1)}): {b['msg']}", flush=True)
        summary_slugs = all_slugs if (args.maps == "all" or len(results) > len(target_slugs)) else target_slugs
        save_summary(args.out, endpoint, ws_endpoint, summary_slugs, results, [], None, combat_plan=args.combat_plan)

    summary_slugs = all_slugs if (args.maps == "all" or len(results) > len(target_slugs)) else target_slugs
    present_slugs = [s for s in summary_slugs if s in results]
    sheet_path = build_live_contact_sheet(
        args.out,
        present_slugs,
        results,
        args.out / "sheet_live_playtest_all29.jpg",
    )
    timeline_exports = export_timeline_screenshots(args.out, results, args.timeline_dir) if args.timeline_dir else []
    summary = save_summary(
        args.out,
        endpoint,
        ws_endpoint,
        summary_slugs,
        results,
        timeline_exports,
        sheet_path,
        combat_plan=args.combat_plan,
    )

    print(
        f"DONE LIVE 29-MAP PLAYTEST | plan={args.combat_plan} | played={summary['totalMapsPlayed']}/{summary['totalMapsExpected']} | "
        f"PASS={summary['passCount']} FAIL={summary['failCount']} | "
        f"bugs={summary['bugsTotal']} (raw={summary['bugsRawEventsTotal']}; "
        f"P0={summary['bugsBySeverity']['P0']} P1={summary['bugsBySeverity']['P1']} P2={summary['bugsBySeverity']['P2']}) | "
        f"attacks={summary['attacks']['attacksSent']}/{summary['attacks']['attacksDone']} ({summary['attacks']['ratio']}) | "
        f"thunderSub={summary['thunderSubtitleEmitted']['ratio']} | "
        f"audioRecStop={summary['audioRecStopped']['ratio']} | "
        f"pngOk={summary['pngIntegrity']['ok']}/{summary['pngIntegrity']['checked']} (corrupt={summary['pngIntegrity']['corruptCount']}) | "
        f"logConfigW={summary['logConfigWarnings']['total']} | "
        f"blizMaxP={summary['weatherBudgets']['blizzardMaxParticles']} stormMaxE={summary['weatherBudgets']['thunderstormMaxEmitters']}",
        flush=True,
    )
    return 0 if summary["failCount"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
