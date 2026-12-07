#!/usr/bin/env python3
"""
Real-UI 36x36 All-vs-All Round-Robin Tournament & 453-Card Coverage Orchestrator.

Runs two persistent Unreal Engine 5.9 clients (`UnrealEditor.exe Unmatched.uproject -game`)
with full UMG HUD active (`-S09Tourney=<dir> -S09TourneyRole=host|joiner`) against a real
NestJS+Postgres+Redis backend, executing all 630 unique matchups (Berger circle method)
across 8 real authored/original boards while tracking live coverage of all 453 unique cards
and harvesting UMG HUD invariant violations, rejections, engine log warnings, and PNG evidence.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
UNREAL_PROJECT = REPO_ROOT / "unreal" / "Unmatched" / "Unmatched.uproject"
BACKEND_ENV_PATH = REPO_ROOT / "backend" / ".env"
DEFAULT_UE_EDITOR = Path(os.environ.get("UE_ROOT", r"C:\Program Files\Epic Games\UE_5.9")) / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe"
DEFAULT_QA_LAUNCHER = REPO_ROOT / "tools" / "s09" / "qa_backend_3001.cjs"
DEFAULT_RUNTIME_CARDS: Path | None = None

# 8 real authored/original boards covering all core board mechanics (standard, secret passages,
# portable doors, high ground, item tokens, 2P & 4P layouts).
TOURNEY_BOARDS = [
    ("c121b47f8d6eb28daccb76d05", "Marmoreal"),
    ("c7fa64a26c29a0835f2383e63", "Sarpedon"),
    ("c925f5c36344a7239262d4c44", "Baskerville Manor"),
    ("c21e8cafc978d16d3f55accd4", "Sherwood Forest"),
    ("cc92745cc858c94223a24c9be", "Soho"),
    ("cc955ce4da46ae88f3039fbf2", "Heorot"),
    ("c71a64d31063a846ab0b4e4a7", "Hanging Gardens"),
    ("c5f355ec51a65c6c012e8daee", "Sanctum Sanctorum"),
]

LOG_ERROR_PATTERNS = [
    ("CARD_ART_FALLBACK", re.compile(r"CARD-ART fallback|fallback=[1-9]", re.IGNORECASE)),
    ("PORTRAIT_FALLBACK", re.compile(r"PORTRAIT fallback|Missing portrait", re.IGNORECASE)),
    ("SLATE_WARNING", re.compile(r"LogSlate:\s*(Warning|Error)", re.IGNORECASE)),
    ("MATERIAL_ERROR", re.compile(r"LogMaterial:\s*Error", re.IGNORECASE)),
    ("ENSURE_OR_ASSERT", re.compile(r"Ensure condition failed|Assertion failed|Fatal error|Unhandled Exception", re.IGNORECASE)),
    ("JSON_PARSE_ERROR", re.compile(r"PARSE error|ValidateJsonText", re.IGNORECASE)),
]


def load_dotenv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            v = v[1:-1]
        out[k] = v
    return out


def atomic_write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json_safe(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def gql_request(api_url: str, query: str, variables: dict[str, Any] | None = None, token: str | None = None) -> dict[str, Any]:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(api_url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_for_health(api_url: str, timeout_sec: float = 45.0) -> bool:
    health_url = api_url.replace("/graphql", "/health")
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=3) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def gql_login(api_url: str, email: str, password: str) -> str:
    q = """
    mutation Login($input: LoginDto!) {
      login(input: $input) {
        accessToken
      }
    }
    """
    resp = gql_request(api_url, q, {"input": {"email": email, "password": password}})
    if "errors" in resp:
        raise RuntimeError(f"login error: {resp['errors']}")
    return resp["data"]["login"]["accessToken"]


def fetch_catalog_heroes_and_cards(
    api_url: str, runtime_cards_path: Path | None, token: str
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Returns (ue5_ready_heroes_sorted, cards_by_hero_slug)."""
    # Query catalogHeroes from live GraphQL so hero IDs match Postgres exactly.
    q = """
    query {
      catalogHeroes(limit: 200) {
        total
        items {
          id
          name
          playableTier
          cardCount
        }
      }
    }
    """
    resp = gql_request(api_url, q, token=token)
    if "errors" in resp:
        raise RuntimeError(f"catalogHeroes error: {resp['errors']}")
    catalog = resp["data"]["catalogHeroes"]["items"]

    ue5_rows = [h for h in catalog if h.get("playableTier") == "UE5_READY"]
    cards_by_slug: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    name_to_slug: dict[str, str] = {}

    if runtime_cards_path is not None and runtime_cards_path.exists():
        runtime_cards = json.loads(runtime_cards_path.read_text(encoding="utf-8"))
        for c in runtime_cards:
            slug = c["heroSlug"]
            cards_by_slug[slug].append(c)
            name_to_slug[c["hero"].strip().lower()] = slug
    elif ue5_rows:
        # Self-contained live fetch: batch all UE5_READY heroes' cards in ONE GraphQL query
        # using aliases so it never relies on external files and does not trip rate limits.
        alias_to_hero: dict[str, tuple[str, str]] = {}
        selections: list[str] = []
        for idx, h in enumerate(ue5_rows):
            alias = f"h{idx}"
            slug = re.sub(r"[^a-z0-9]+", "-", h["name"].strip().lower()).strip("-")
            alias_to_hero[alias] = (h["name"], slug)
            name_to_slug[h["name"].strip().lower()] = slug
            hid_escaped = json.dumps(h["id"])
            selections.append(
                f"{alias}: catalogCards(heroId: {hid_escaped}, limit: 100) {{ items {{ id name }} }}"
            )
        batch_q = "query {\n" + "\n".join(selections) + "\n}"
        cresp = gql_request(api_url, batch_q, token=token)
        if "errors" in cresp:
            raise RuntimeError(f"catalogCards batch error: {cresp['errors']}")
        cdata = cresp["data"]
        for alias, (hname, slug) in alias_to_hero.items():
            items = (cdata.get(alias) or {}).get("items") or []
            for item in items:
                cards_by_slug[slug].append({
                    "hero": hname,
                    "heroSlug": slug,
                    "cardId": item["id"],
                    "name": item["name"],
                })

    heroes: list[dict[str, Any]] = []
    for h in ue5_rows:
        slug = name_to_slug.get(h["name"].strip().lower())
        if not slug:
            slug = re.sub(r"[^a-z0-9]+", "-", h["name"].strip().lower()).strip("-")
        heroes.append({
            "id": h["id"],
            "name": h["name"],
            "slug": slug,
            "cardCount": len(cards_by_slug.get(slug, [])),
        })
    heroes.sort(key=lambda x: x["slug"])
    if not heroes:
        print("[WARN] No UE5_READY heroes returned by catalogHeroes", flush=True)
    return heroes, dict(cards_by_slug)


def build_berger_round_robin(heroes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Standard Berger circle method: n=36 -> 35 rounds x 18 pairs = 630 unique matchups."""
    n = len(heroes)
    arr = list(heroes)
    if n % 2 == 1:
        arr.append({"id": "", "name": "BYE", "slug": "bye"})
        n += 1
    fixed = arr[0]
    rotating = arr[1:]
    matchups: list[dict[str, Any]] = []
    idx = 0
    for rnd in range(n - 1):
        round_order = [fixed] + rotating
        for slot in range(n // 2):
            a = round_order[slot]
            b = round_order[n - 1 - slot]
            if not a["id"] or not b["id"]:
                continue
            # Alternate host/joiner fairly across rounds & slots
            if (rnd + slot) % 2 == 1:
                host, joiner = b, a
            else:
                host, joiner = a, b
            board_id, board_name = TOURNEY_BOARDS[idx % len(TOURNEY_BOARDS)]
            matchups.append({
                "matchIndex": idx,
                "round": rnd + 1,
                "boardId": board_id,
                "boardName": board_name,
                "host": host,
                "joiner": joiner,
            })
            idx += 1
        rotating = [rotating[-1]] + rotating[:-1]
    return matchups


def abort_stale_demo_games(host_email: str, joiner_email: str) -> None:
    """Clean up any leftover LOBBY/IN_PROGRESS rows belonging strictly to demo accounts in Postgres."""
    sql = (
        f"UPDATE \"Game\" SET status = 'ABORTED' "
        f"WHERE status IN ('LOBBY', 'IN_PROGRESS') AND id IN ("
        f"  SELECT gp.\"gameId\" FROM \"GamePlayer\" gp "
        f"  JOIN \"User\" u ON u.id = gp.\"userId\" "
        f"  WHERE u.email IN ('{host_email}', '{joiner_email}')"
        f");"
    )
    subprocess.run(
        ["docker", "exec", "-i", "unmatched-postgres", "psql", "-U", "unmatched", "-d", "unmatched"],
        input=sql,
        text=True,
        capture_output=True,
        timeout=15,
    )


class LogTailScanner:
    def __init__(self, path: Path, label: str, patterns: list[tuple[str, re.Pattern]] | None = None):
        self.path = path
        self.label = label
        self.patterns = patterns or LOG_ERROR_PATTERNS
        self.offset = 0
        self.counts: dict[str, int] = collections.defaultdict(int)
        self.samples: dict[str, list[str]] = collections.defaultdict(list)
        self.unique_keys: dict[str, set[str]] = collections.defaultdict(set)

    def scan_new(self) -> list[tuple[str, str]]:
        hits: list[tuple[str, str]] = []
        if not self.path.exists():
            return hits
        size = self.path.stat().st_size
        if size < self.offset:
            self.offset = 0
        if size == self.offset:
            return hits
        with self.path.open("rb") as f:
            f.seek(self.offset)
            chunk = f.read(size - self.offset)
            self.offset = size
        text = chunk.decode("utf-8", errors="ignore")
        for line in text.splitlines():
            for code, pat in self.patterns:
                if pat.search(line):
                    self.counts[code] += 1
                    clean = line.strip()[:240]
                    # Deduplicate fallback/error keys so we collect up to 100 distinct root causes
                    m_key = re.search(r"key=([^\s]+)", clean)
                    dedup = m_key.group(1) if m_key else clean[-80:]
                    cap = 120 if "FALLBACK" in code else 25
                    if dedup not in self.unique_keys[code] and len(self.samples[code]) < cap:
                        self.unique_keys[code].add(dedup)
                        self.samples[code].append(clean)
                    hits.append((code, clean))
        return hits


BACKEND_ERROR_PATTERNS = [
    ("BACKEND_ERROR", re.compile(r"\[Nest\].*ERROR|UnhandledPromiseRejection|TypeError:|ReferenceError:|PrismaClient|InternalServerError", re.IGNORECASE)),
]


def spawn_ue5_client(
    ue_exe: Path,
    role: str,
    tourney_dir: Path,
    api_url: str,
    email: str,
    password: str,
    lang: str,
    offscreen: bool,
    log_path: Path,
) -> subprocess.Popen:
    env = os.environ.copy()
    env["S08_EMAIL"] = email
    env["S08_PASSWORD"] = password
    cmd = [
        str(ue_exe),
        str(UNREAL_PROJECT),
        "-game",
        "-Windowed",
        "-ResX=1920",
        "-ResY=1080",
        "-nosplash",
        "-unattended",
        "-nopause",
        "-S08Fps=30",
        "-S08AnimSpeed=none",
        f"-S08Lang={lang}",
        f"-S08Api={api_url}",
        f"-S09Tourney={tourney_dir}",
        f"-S09TourneyRole={role}",
        f"-abslog={log_path}",
    ]
    if offscreen:
        cmd.append("-RenderOffScreen")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )


def wait_for_ready(tourney_dir: Path, role: str, proc: subprocess.Popen, timeout_sec: float = 120.0) -> bool:
    ready_file = tourney_dir / f"ready-{role}.json"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        if ready_file.exists():
            return True
        time.sleep(0.25)
    return False


def stop_process_cleanly(proc: subprocess.Popen | None, name: str, grace_sec: float = 8.0) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        try:
            proc.wait(timeout=grace_sec)
        except subprocess.TimeoutExpired:
            print(f"[CLEANUP] Terminating {name} (PID {proc.pid})", flush=True)
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5.0)


def main() -> int:
    ap = argparse.ArgumentParser(description="Real-UI 36x36 All-vs-All Tournament Orchestrator")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--api", default="http://127.0.0.1:3001/graphql")
    ap.add_argument("--start-qa-backend", action="store_true")
    ap.add_argument("--qa-launcher", type=Path, default=DEFAULT_QA_LAUNCHER)
    ap.add_argument("--runtime-cards", type=Path, default=DEFAULT_RUNTIME_CARDS, help="Optional local cards JSON; defaults to live GraphQL catalogCards")
    ap.add_argument("--ue-exe", type=Path, default=DEFAULT_UE_EDITOR)
    ap.add_argument("--limit", type=int, default=0, help="0 = run all scheduled matchups")
    ap.add_argument("--start-index", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--matchups-json", type=Path, default=None)
    ap.add_argument("--max-match-sec", type=float, default=65.0)
    ap.add_argument("--lang", default="ru")
    ap.add_argument("--visible", action="store_true", help="Disable -RenderOffScreen")
    args = ap.parse_args()

    out_dir: Path = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    shots_dir = out_dir / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    env_cfg = load_dotenv(BACKEND_ENV_PATH)
    host_email = env_cfg.get("S09_DEMO_HOST_EMAIL", "")
    host_pass = env_cfg.get("S09_DEMO_HOST_PASSWORD", "")
    joiner_email = env_cfg.get("S09_DEMO_JOINER_EMAIL", "")
    joiner_pass = env_cfg.get("S09_DEMO_JOINER_PASSWORD", "")
    if not (host_email and host_pass and joiner_email and joiner_pass):
        print("[ERR] Missing S09_DEMO_HOST/JOINER credentials in backend/.env", file=sys.stderr)
        return 2

    qa_proc: subprocess.Popen | None = None
    host_proc: subprocess.Popen | None = None
    joiner_proc: subprocess.Popen | None = None
    qa_log_fh = None

    try:
        # 1) Optionally start isolated QA backend on :3001
        if args.start_qa_backend:
            if not wait_for_health(args.api, timeout_sec=1.5):
                qa_log_path = out_dir / "backend-qa.log"
                qa_log_fh = qa_log_path.open("a", encoding="utf-8")
                qa_env = os.environ.copy()
                qa_env["QA_PORT"] = "3001"
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                print(f"[QA] Starting local QA backend ({args.qa_launcher}) on {args.api}...", flush=True)
                qa_proc = subprocess.Popen(
                    ["node", str(args.qa_launcher)],
                    cwd=str(REPO_ROOT / "backend"),
                    env=qa_env,
                    stdout=qa_log_fh,
                    stderr=qa_log_fh,
                    creationflags=creationflags,
                )
                if not wait_for_health(args.api, timeout_sec=45.0):
                    print("[ERR] QA backend failed to become healthy within 45s", file=sys.stderr)
                    return 3
                print("[QA] Local QA backend healthy!", flush=True)
            else:
                print(f"[QA] Backend at {args.api} already healthy.", flush=True)
        else:
            if not wait_for_health(args.api, timeout_sec=10.0):
                print(f"[ERR] Backend at {args.api} is not reachable", file=sys.stderr)
                return 3

        # 2) Fetch live 36 UE5_READY heroes & 453 cards
        host_token = gql_login(args.api, host_email, host_pass)
        heroes, cards_by_slug = fetch_catalog_heroes_and_cards(args.api, args.runtime_cards, host_token)
        total_unique_cards = sum(len(v) for v in cards_by_slug.values())
        print(f"[ROSTER] {len(heroes)} UE5_READY heroes, {total_unique_cards} unique cards loaded.", flush=True)

        # 3) Build or load matchup schedule
        if args.matchups_json:
            matchups = json.loads(args.matchups_json.read_text(encoding="utf-8"))
        else:
            matchups = build_berger_round_robin(heroes)
        atomic_write_json(out_dir / "schedule.json", matchups)

        # 4) Load checkpoint if resuming
        ckpt_path = out_dir / "checkpoint.json"
        completed_results: dict[int, dict[str, Any]] = {}
        cards_covered_by_slug: dict[str, set[str]] = collections.defaultdict(set)
        heroes_showcased: set[str] = set()
        bug_tally: dict[str, int] = collections.defaultdict(int)
        bug_examples: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        rejection_tally: dict[str, int] = collections.defaultdict(int)
        pending_tally: dict[str, int] = collections.defaultdict(int)

        if args.resume and ckpt_path.exists():
            ck = json.loads(ckpt_path.read_text(encoding="utf-8"))
            for r in ck.get("results", []):
                completed_results[r["matchIndex"]] = r
            for slug, cids in ck.get("cardsCoveredBySlug", {}).items():
                cards_covered_by_slug[slug].update(cids)
            heroes_showcased.update(ck.get("heroesShowcased", []))
            for k, v in ck.get("bugTally", {}).items():
                bug_tally[k] = v
            for k, v in ck.get("bugExamples", {}).items():
                bug_examples[k] = v
            for k, v in ck.get("rejectionTally", {}).items():
                rejection_tally[k] = v
            for k, v in ck.get("pendingTally", {}).items():
                pending_tally[k] = v
            print(
                f"[RESUME] Loaded {len(completed_results)} completed matches, "
                f"{sum(len(s) for s in cards_covered_by_slug.values())}/{total_unique_cards} cards covered.",
                flush=True,
            )

        # Clean stale stop.flag and ready/next markers before launching clients
        for fname in ["stop.flag", "ready-host.json", "ready-joiner.json", "next-host.json", "next-joiner.json"]:
            p = out_dir / fname
            if p.exists():
                p.unlink()

        abort_stale_demo_games(host_email, joiner_email)

        # 5) Launch the 2 persistent UE5 clients
        host_log = out_dir / "ue5-host.log"
        joiner_log = out_dir / "ue5-joiner.log"
        qa_log_path = out_dir / "backend-qa.log"
        host_scanner = LogTailScanner(host_log, "host")
        joiner_scanner = LogTailScanner(joiner_log, "joiner")
        backend_scanner = LogTailScanner(qa_log_path, "backend", BACKEND_ERROR_PATTERNS)

        def launch_role(role: str) -> subprocess.Popen:
            rf = out_dir / f"ready-{role}.json"
            if rf.exists():
                rf.unlink()
            email = host_email if role == "host" else joiner_email
            pw = host_pass if role == "host" else joiner_pass
            lp = host_log if role == "host" else joiner_log
            print(f"[UE5] Launching persistent {role} client (30 FPS, -S08Lang={args.lang})...", flush=True)
            proc = spawn_ue5_client(
                args.ue_exe, role, out_dir, args.api, email, pw, args.lang, not args.visible, lp
            )
            if not wait_for_ready(out_dir, role, proc, timeout_sec=150.0):
                raise RuntimeError(f"UE5 {role} client failed to reach READY state within 150s (exit={proc.poll()})")
            print(f"[UE5] {role} READY (PID {proc.pid})", flush=True)
            return proc

        host_proc = launch_role("host")
        joiner_proc = launch_role("joiner")

        # 6) Filter scheduled range
        selected = [m for m in matchups if m["matchIndex"] >= args.start_index]
        if args.limit > 0:
            selected = selected[: args.limit]
        print(f"[RUN] Executing {len(selected)} matchups (out of {len(matchups)} total)...", flush=True)

        run_started = time.time()

        def save_checkpoint() -> None:
            total_cov = sum(len(s) for s in cards_covered_by_slug.values())
            summary = {
                "updatedAt": datetime.datetime.now().isoformat(),
                "elapsedSec": round(time.time() - run_started, 1),
                "totalScheduled": len(matchups),
                "completedMatches": len(completed_results),
                "finishedMatches": sum(1 for r in completed_results.values() if r["status"] == "FINISHED"),
                "stalledMatches": sum(1 for r in completed_results.values() if r["status"] == "STALLED"),
                "timeoutMatches": sum(1 for r in completed_results.values() if r["status"] == "TIMEOUT"),
                "crashedMatches": sum(1 for r in completed_results.values() if "CRASH" in r["status"]),
                "cardsCovered": total_cov,
                "totalUniqueCards": total_unique_cards,
                "coveragePct": round(100.0 * total_cov / max(1, total_unique_cards), 2),
                "heroesShowcased": sorted(heroes_showcased),
                "bugTally": dict(sorted(bug_tally.items(), key=lambda kv: -kv[1])),
                "bugExamples": dict(bug_examples),
                "rejectionTally": dict(sorted(rejection_tally.items(), key=lambda kv: -kv[1])),
                "pendingTally": dict(sorted(pending_tally.items(), key=lambda kv: -kv[1])),
                "engineLogCounts": {
                    "host": dict(host_scanner.counts),
                    "joiner": dict(joiner_scanner.counts),
                    "backend": dict(backend_scanner.counts),
                },
                "engineLogSamples": {
                    "host": dict(host_scanner.samples),
                    "joiner": dict(joiner_scanner.samples),
                    "backend": dict(backend_scanner.samples),
                },
                "cardsCoveredBySlug": {k: sorted(v) for k, v in sorted(cards_covered_by_slug.items())},
                "results": [completed_results[k] for k in sorted(completed_results)],
            }
            atomic_write_json(ckpt_path, summary)
            # Also save compact summary without full results list for quick inspection
            compact = {k: v for k, v in summary.items() if k != "results"}
            atomic_write_json(out_dir / "summary.json", compact)

        for m in selected:
            mi = m["matchIndex"]
            if mi in completed_results:
                continue

            # Ensure both clients are alive before dispatching
            if host_proc.poll() is not None:
                print(f"[RECOVER] Host died before match {mi} (exit={host_proc.poll()}), restarting...", flush=True)
                abort_stale_demo_games(host_email, joiner_email)
                host_proc = launch_role("host")
            if joiner_proc.poll() is not None:
                print(f"[RECOVER] Joiner died before match {mi} (exit={joiner_proc.poll()}), restarting...", flush=True)
                abort_stale_demo_games(host_email, joiner_email)
                joiner_proc = launch_role("joiner")

            host_h = m["host"]
            joiner_h = m["joiner"]
            h_slug = host_h["slug"]
            j_slug = joiner_h["slug"]

            # Clean stale per-match IPC files
            for p in [
                out_dir / f"room-{mi:04d}.json",
                out_dir / f"done-host-{mi:04d}.json",
                out_dir / f"done-joiner-{mi:04d}.json",
            ]:
                if p.exists():
                    p.unlink()

            # Compute unplayed priority cards for each hero
            h_uncovered = [c for c in cards_by_slug.get(h_slug, []) if c["cardId"] not in cards_covered_by_slug[h_slug]]
            j_uncovered = [c for c in cards_by_slug.get(j_slug, []) if c["cardId"] not in cards_covered_by_slug[j_slug]]

            h_showcase = h_slug not in heroes_showcased
            j_showcase = j_slug not in heroes_showcased

            host_job = {
                "matchIndex": mi,
                "boardId": m["boardId"],
                "heroId": host_h["id"],
                "heroSlug": h_slug,
                "oppHeroSlug": j_slug,
                "priorityCardIds": [c["cardId"] for c in h_uncovered],
                "priorityCardNames": [c["name"] for c in h_uncovered],
                "maxDurationSec": args.max_match_sec,
                "captureShowcase": h_showcase,
                "showcaseShotPath": str(shots_dir / f"hero-{h_slug}.png") if h_showcase else "",
            }
            joiner_job = {
                "matchIndex": mi,
                "boardId": m["boardId"],
                "heroId": joiner_h["id"],
                "heroSlug": j_slug,
                "oppHeroSlug": h_slug,
                "priorityCardIds": [c["cardId"] for c in j_uncovered],
                "priorityCardNames": [c["name"] for c in j_uncovered],
                "maxDurationSec": args.max_match_sec,
                "captureShowcase": j_showcase,
                "showcaseShotPath": str(shots_dir / f"hero-{j_slug}.png") if j_showcase else "",
            }

            t0 = time.time()
            atomic_write_json(out_dir / "next-host.json", host_job)
            atomic_write_json(out_dir / "next-joiner.json", joiner_job)

            done_h_path = out_dir / f"done-host-{mi:04d}.json"
            done_j_path = out_dir / f"done-joiner-{mi:04d}.json"
            wall_deadline = t0 + args.max_match_sec + 35.0

            done_h = None
            done_j = None
            crashed_role = None

            while time.time() < wall_deadline:
                if done_h is None and done_h_path.exists():
                    done_h = read_json_safe(done_h_path)
                if done_j is None and done_j_path.exists():
                    done_j = read_json_safe(done_j_path)
                if done_h is not None and done_j is not None:
                    break
                if host_proc.poll() is not None:
                    crashed_role = f"host(exit={host_proc.poll()})"
                    break
                if joiner_proc.poll() is not None:
                    crashed_role = f"joiner(exit={joiner_proc.poll()})"
                    break
                time.sleep(0.15)

            dur = round(time.time() - t0, 2)
            log_hits_h = host_scanner.scan_new()
            log_hits_j = joiner_scanner.scan_new()
            log_hits_b = backend_scanner.scan_new()
            if log_hits_b:
                bug_tally["BACKEND_ERROR"] += len(log_hits_b)
                for _, bline in log_hits_b[:3]:
                    if len(bug_examples["BACKEND_ERROR"]) < 25:
                        bug_examples["BACKEND_ERROR"].append({"match": mi, "host": h_slug, "joiner": j_slug, "detail": bline})

            if crashed_role:
                status = f"CRASH_{crashed_role}"
                bug_tally["P0_CLIENT_CRASH"] += 1
                bug_examples["P0_CLIENT_CRASH"].append({"match": mi, "host": h_slug, "joiner": j_slug, "detail": crashed_role})
                # Restart dead client(s) after aborting active game
                abort_stale_demo_games(host_email, joiner_email)
                if host_proc.poll() is not None:
                    host_proc = launch_role("host")
                if joiner_proc.poll() is not None:
                    joiner_proc = launch_role("joiner")
            elif done_h is None or done_j is None:
                status = "ORCH_WALL_TIMEOUT"
                bug_tally["P0_ORCH_HANG"] += 1
                bug_examples["P0_ORCH_HANG"].append({
                    "match": mi, "host": h_slug, "joiner": j_slug,
                    "hostDone": done_h is not None, "joinerDone": done_j is not None,
                })
                abort_stale_demo_games(host_email, joiner_email)
                # Restart any hung client cleanly so subsequent matches stay unaffected
                stop_process_cleanly(host_proc, "host", grace_sec=2.0)
                stop_process_cleanly(joiner_proc, "joiner", grace_sec=2.0)
                host_proc = launch_role("host")
                joiner_proc = launch_role("joiner")
            else:
                hs = done_h.get("status", "UNKNOWN")
                js = done_j.get("status", "UNKNOWN")
                if hs == "FINISHED" or js == "FINISHED":
                    status = "FINISHED"
                elif hs == "STALLED" or js == "STALLED":
                    status = "STALLED"
                elif hs == "TIMEOUT" or js == "TIMEOUT":
                    status = "TIMEOUT"
                else:
                    status = f"{hs}/{js}"

                # If stalled/timed out, ensure server game is aborted before next match
                if status != "FINISHED":
                    abort_stale_demo_games(host_email, joiner_email)

            # Aggregate card coverage, pending types, bugs, and rejections
            new_cards_this_match = 0
            for role_slug, done_obj in [(h_slug, done_h), (j_slug, done_j)]:
                if not done_obj:
                    continue
                valid_cids = {c["cardId"] for c in cards_by_slug.get(role_slug, [])}
                for cid in done_obj.get("cardsPlayed", []):
                    if cid in valid_cids and cid not in cards_covered_by_slug[role_slug]:
                        cards_covered_by_slug[role_slug].add(cid)
                        new_cards_this_match += 1
                for p in done_obj.get("pendingSeen", []):
                    pending_tally[p] += 1
                for b in done_obj.get("bugs", []):
                    bcode = b.split(":", 1)[0].strip()
                    bug_tally[bcode] += 1
                    if len(bug_examples[bcode]) < 8:
                        bug_examples[bcode].append({
                            "match": mi, "hero": role_slug, "opp": j_slug if role_slug == h_slug else h_slug,
                            "board": m["boardName"], "detail": b[:220],
                        })
                for r in done_obj.get("rejections", []):
                    rkey = r[:90]
                    rejection_tally[rkey] += 1

            if h_showcase and (shots_dir / f"hero-{h_slug}.png").exists():
                heroes_showcased.add(h_slug)
            if j_showcase and (shots_dir / f"hero-{j_slug}.png").exists():
                heroes_showcased.add(j_slug)

            rec = {
                "matchIndex": mi,
                "round": m.get("round", 0),
                "boardId": m["boardId"],
                "boardName": m["boardName"],
                "host": h_slug,
                "joiner": j_slug,
                "gameId": (done_h or done_j or {}).get("gameId", ""),
                "status": status,
                "winnerHero": (done_h or done_j or {}).get("winnerHero", ""),
                "turns": max((done_h or {}).get("turns", 0), (done_j or {}).get("turns", 0)),
                "finalSeq": max((done_h or {}).get("finalSeq", 0), (done_j or {}).get("finalSeq", 0)),
                "durationSec": dur,
                "hostBugs": len((done_h or {}).get("bugs", [])),
                "joinerBugs": len((done_j or {}).get("bugs", [])),
                "hostRej": len((done_h or {}).get("rejections", [])),
                "joinerRej": len((done_j or {}).get("rejections", [])),
                "newCards": new_cards_this_match,
                "logWarnings": len(log_hits_h) + len(log_hits_j),
            }
            completed_results[mi] = rec
            save_checkpoint()

            total_cov = sum(len(s) for s in cards_covered_by_slug.values())
            print(
                f"[m{mi+1:03d}/{len(matchups)}] {h_slug:18s} vs {j_slug:18s} @ {m['boardName']:17s} "
                f"-> {status:9s} ({rec['turns']:2d}t, seq={rec['finalSeq']:3d}, {dur:4.1f}s) | "
                f"cards={total_cov:3d}/{total_unique_cards} (+{new_cards_this_match}) | "
                f"bugs={rec['hostBugs']+rec['joinerBugs']} rej={rec['hostRej']+rec['joinerRej']}",
                flush=True,
            )

        save_checkpoint()
        total_cov = sum(len(s) for s in cards_covered_by_slug.values())
        print(
            f"\n[DONE] Completed {len(completed_results)}/{len(matchups)} matches | "
            f"Card coverage: {total_cov}/{total_unique_cards} ({100.0*total_cov/max(1,total_unique_cards):.1f}%) | "
            f"Unique bug codes: {len(bug_tally)}",
            flush=True,
        )
        return 0

    finally:
        # Clean shutdown of every process we spawned
        try:
            (out_dir / "stop.flag").write_text("stop\n", encoding="utf-8")
        except Exception:
            pass
        stop_process_cleanly(host_proc, "ue5-host", grace_sec=8.0)
        stop_process_cleanly(joiner_proc, "ue5-joiner", grace_sec=8.0)
        if qa_proc is not None:
            print(f"[CLEANUP] Stopping QA backend (PID {qa_proc.pid})", flush=True)
            qa_proc.terminate()
            try:
                qa_proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                qa_proc.kill()
        if qa_log_fh is not None:
            qa_log_fh.close()
        try:
            abort_stale_demo_games(host_email, joiner_email)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
