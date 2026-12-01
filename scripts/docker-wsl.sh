#!/usr/bin/env bash
# Portable WSL Docker Compose runner (no hardcoded user paths; AUD-P1-11 / AUD-P2-09).
set -euo pipefail

resolve_wsl_project_dir() {
  local script_dir win_project_dir
  script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  if grep -qi microsoft /proc/version 2>/dev/null; then
    dirname "$script_dir"
    return 0
  fi
  win_project_dir="$(dirname "$script_dir")"
  if command -v cygpath >/dev/null 2>&1; then
    win_project_dir="$(cygpath -w "$win_project_dir")"
  fi
  wsl -d Ubuntu -e wslpath -u "$win_project_dir" | tr -d '\r'
}

PROJECT_DIR="$(resolve_wsl_project_dir)"
if grep -qi microsoft /proc/version 2>/dev/null; then
  cd "$PROJECT_DIR"
  exec docker compose "$@"
else
  exec wsl -d Ubuntu --cd "$PROJECT_DIR" -e docker compose "$@"
fi
