#!/usr/bin/env bash
# Safe integration of a feature branch into fix/admin-panel in the main checkout.
#
# Two (or more) sessions work in parallel: one in the main checkout on
# fix/admin-panel, others in git worktrees on feature branches. A merge must
# never overwrite the other session's uncommitted work, never land untested
# code on top of commits the feature branch has not seen, and never swap
# UE sources under a running editor/build of the main checkout.
#
# usage: tools/git/safe-integrate.sh <feature-branch>            # preflight only
#        tools/git/safe-integrate.sh <feature-branch> --apply    # preflight + merge
# env:   UM_MAIN_CHECKOUT (default: auto-detected from script location / git common dir)
#        UM_TARGET_BRANCH (default: fix/admin-panel)
set -euo pipefail

fail() { echo "SAFE-INTEGRATE FAIL: $*" >&2; exit 2; }
ok() { echo "  ok  $*"; }

[ $# -ge 1 ] || fail "usage: safe-integrate.sh <feature-branch> [--apply]"
[ $# -le 2 ] || fail "unexpected extra arguments (usage: safe-integrate.sh <feature-branch> [--apply])"

BR=$1
APPLY=${2:-}
if [ -n "$APPLY" ] && [ "$APPLY" != "--apply" ]; then
  fail "unknown flag '$APPLY' (expected '--apply' or omit for dry run)"
fi

if [ -n "${UM_MAIN_CHECKOUT:-}" ]; then
  MAIN=$UM_MAIN_CHECKOUT
else
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  # If invoked from a git worktree, resolve the primary checkout via --git-common-dir.
  COMMON_GIT_DIR="$(git -C "$SCRIPT_DIR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
  if [ -n "$COMMON_GIT_DIR" ] && [ "$(basename "$COMMON_GIT_DIR")" = ".git" ]; then
    MAIN="$(dirname "$COMMON_GIT_DIR")"
  else
    MAIN="$(cd "$SCRIPT_DIR/../.." && pwd)"
  fi
fi

TARGET=${UM_TARGET_BRANCH:-fix/admin-panel}

cd "$MAIN" || fail "cannot enter main checkout: $MAIN"
MAIN_ABS="$(pwd)"
if command -v cygpath >/dev/null 2>&1; then
  MAIN_WIN="$(cygpath -m "$MAIN_ABS")"
else
  MAIN_WIN="$MAIN_ABS"
fi

echo "SAFE-INTEGRATE $BR -> $TARGET in $MAIN_WIN"

GD=$(git rev-parse --git-dir)
# Acquire an exclusive cross-process lock spanning preflight + merge (prevents TOCTOU races).
LOCK_DIR="$GD/safe-integrate.lock"
LOCK_ACQUIRED=0
cleanup_lock() {
  if [ "$LOCK_ACQUIRED" -eq 1 ]; then
    rm -rf "$LOCK_DIR"
  fi
}
trap cleanup_lock EXIT INT TERM

if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  HOLDER="$(cat "$LOCK_DIR/pid" 2>/dev/null || echo 'unknown')"
  fail "another safe-integrate is already running in main checkout (lock: $LOCK_DIR, holder: $HOLDER)"
fi
LOCK_ACQUIRED=1
printf '%s\n' "$$" > "$LOCK_DIR/pid"

# 1. The main checkout is on the target branch and idle in git terms.
[ "$(git branch --show-current)" = "$TARGET" ] || fail "main checkout is not on $TARGET"
for f in MERGE_HEAD REBASE_HEAD CHERRY_PICK_HEAD REVERT_HEAD index.lock; do
  [ -e "$GD/$f" ] && fail "git operation in progress in main checkout ($f)"
done
[ -d "$GD/rebase-merge" ] || [ -d "$GD/rebase-apply" ] && fail "rebase in progress in main checkout"
git diff --cached --quiet || fail "staged (uncommitted) changes in main checkout - the other session is mid-commit"
ok "main checkout on $TARGET, no git operation in progress, nothing staged"

# 2. The feature branch already contains every target commit, i.e. it was
#    merged with the latest target and verified (build + tests) on top of it.
git merge-base --is-ancestor "$TARGET" "$BR" ||
  fail "$BR does not contain the latest $TARGET ($(git rev-parse --short "$TARGET")): merge $TARGET into $BR, rebuild + test, then retry"
ok "$BR contains $TARGET ($(git rev-parse --short "$TARGET")) -> fast-forward"

# 3. No incoming file collides with the other session's uncommitted work.
CHANGED=$(git diff --name-only "$TARGET" "$BR")
overlap() { comm -12 <(printf '%s\n' "$1" | sed '/^$/d' | sort -u) <(printf '%s\n' "$2" | sed '/^$/d' | sort -u); }
O=$(overlap "$CHANGED" "$(git diff --name-only)")
[ -n "$O" ] && fail "incoming files have uncommitted edits in main checkout:"$'\n'"$O"
U=$(overlap "$CHANGED" "$(git ls-files --others --exclude-standard)")
[ -n "$U" ] && fail "incoming files exist as untracked files in main checkout:"$'\n'"$U"
ok "$(printf '%s\n' "$CHANGED" | sed '/^$/d' | wc -l) incoming files, none touches uncommitted/untracked work"

# 4. UE sources/config change -> nothing UE-related may run from the main checkout.
UE_CHANGED=$(printf '%s\n' "$CHANGED" | grep -E '^unreal/' || true)
if [ -n "$UE_CHANGED" ]; then
  RUNNING=$(
    UM_CHECKOUT_MATCH="$MAIN_WIN" powershell -NoProfile -NonInteractive -Command '
      $norm = ($env:UM_CHECKOUT_MATCH -replace "[/\\]+$", "")
      $escaped = [regex]::Escape($norm) -replace "(/|\\\\)", "[\\/]"
      $nameRe = "^(UnrealEditor|UnrealEditor-Cmd|UnrealBuildTool|Unmatched|Unmatched-Win64-(Shipping|DebugGame|Development))(\.exe)?$"
      Get-CimInstance Win32_Process |
        Where-Object { $_.Name -match $nameRe -and $_.CommandLine -match $escaped } |
        ForEach-Object { "{0} {1}" -f $_.ProcessId, $_.Name }
    ' | tr -d '\r'
  )
  [ -n "$RUNNING" ] && fail "UE/UBT processes of the main checkout are running (close/finish them first):"$'\n'"$RUNNING"
  ok "no UnrealEditor/UBT/packaged client of the main checkout running"
fi

if [ "$APPLY" != "--apply" ]; then
  echo "SAFE-INTEGRATE PREFLIGHT OK (dry run; add --apply to merge)"
  exit 0
fi

BEFORE_DIRTY=$(git status --porcelain)
git merge --ff-only "$BR"
AFTER_DIRTY=$(git status --porcelain)
[ "$BEFORE_DIRTY" = "$AFTER_DIRTY" ] || echo "WARNING: working-tree status changed beyond the merge - inspect 'git status'" >&2
echo "SAFE-INTEGRATE MERGED $TARGET -> $(git rev-parse --short HEAD)"
if [ -n "$UE_CHANGED" ]; then
  echo "NOTE: UE sources changed ($(printf '%s\n' "$UE_CHANGED" | wc -l) files): rebuild UnmatchedEditor in the main checkout before opening the editor (node tools/s08/build-editor.cjs UnmatchedEditor Win64 Development -Project=$MAIN_WIN/unreal/Unmatched/Unmatched.uproject -WaitMutex -NoXGE -MaxParallelActions=6)."
fi
