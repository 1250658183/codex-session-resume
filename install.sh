#!/usr/bin/env bash
# Install codex-session-resume for qodercli, optionally run an action immediately.
#
# Local clone:
#   ./install.sh                          # install user-level: ~/.qoder/skills/codex-session-resume
#   ./install.sh --list                   # install + list current workspace Codex sessions
#   ./install.sh --convert <SESSION> ...  # install + convert a Codex session
#   ./install.sh --project [DIR]          # project-level: DIR/.agents/skills/codex-session-resume
#   ./install.sh --project DIR --list
#
# Fresh machine (no clone needed):
#   curl -fsSL https://raw.githubusercontent.com/1250658183/codex-session-resume/main/install.sh | bash -s -- --list
set -euo pipefail

DEFAULT_REPO_URL="https://github.com/1250658183/codex-session-resume.git"
MODE="user"
DEST=""
URL=""
ACTION=""
ACTION_ARGS=()
CLEANUP_DIR=""

usage() {
  cat <<'EOF'
Usage: install.sh [install options] [--list | --convert SESSION ...]

Install options:
  --project [DIR]    Install to DIR/.agents/skills/codex-session-resume (default DIR: $PWD)
  --url URL          Clone/install from URL instead of the local repo (default repo on GitHub)
  -h, --help         Show this help

Immediate action (runs after install):
  --list [list options]       Run codex_to_qoder.py list; defaults to --cwd "$PWD"
  --convert SESSION [options]  Run codex_to_qoder.py convert SESSION

Examples:
  ./install.sh
  ./install.sh --list
  ./install.sh --list --cwd /path/to/workspace
  ./install.sh --convert latest --last-turns 8 --no-tools
  ./install.sh --project . --list
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      MODE="project"
      if [[ $# -gt 1 && "$2" != --* ]]; then DEST="$2"; shift 2; else DEST="$PWD"; shift; fi
      ;;
    --url)
      if [[ $# -lt 2 ]]; then echo "--url requires a repository URL" >&2; exit 1; fi
      URL="$2"
      shift 2
      ;;
    --list)
      ACTION="list"
      shift
      ACTION_ARGS=("$@")
      break
      ;;
    --convert)
      ACTION="convert"
      shift
      if [[ $# -lt 1 ]]; then echo "--convert requires a SESSION argument" >&2; exit 1; fi
      ACTION_ARGS=("$@")
      break
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

cleanup() {
  if [[ -n "$CLEANUP_DIR" ]]; then rm -rf "$CLEANUP_DIR"; fi
}
trap cleanup EXIT

fetch_remote_repo() {
  local repo_url="$1"
  CLEANUP_DIR="$(mktemp -d)"
  local repo_dir="$CLEANUP_DIR/repo"
  local fetched=false
  if command -v git >/dev/null 2>&1; then
    if git clone --depth 1 "$repo_url" "$repo_dir" >/dev/null 2>&1; then
      fetched=true
    else
      rm -rf "$repo_dir"
    fi
  fi
  if [[ "$fetched" == false ]]; then
    if command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1; then
      mkdir -p "$repo_dir"
      local tarball_url="${repo_url%.git}/archive/refs/heads/main.tar.gz"
      if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$tarball_url" | tar -xz --strip-components=1 -C "$repo_dir"
      else
        wget -qO- "$tarball_url" | tar -xz --strip-components=1 -C "$repo_dir"
      fi
      fetched=true
    fi
  fi
  if [[ "$fetched" == false ]]; then
    echo "failed to fetch $repo_url (install git, curl or wget and check the URL)" >&2
    exit 1
  fi
  SRC_DIR="$repo_dir"
}

SCRIPT_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]:-}" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
if [[ -z "$URL" && -n "$SCRIPT_DIR" && -f "$SCRIPT_DIR/SKILL.md" && -f "$SCRIPT_DIR/scripts/codex_to_qoder.py" ]]; then
  SRC_DIR="$SCRIPT_DIR"
else
  fetch_remote_repo "${URL:-$DEFAULT_REPO_URL}"
fi

if [[ "$MODE" == "user" ]]; then
  QODER_ROOT="${QODER_CONFIG_DIR:-$HOME/.qoder}"
  TARGET="$QODER_ROOT/skills/codex-session-resume"
else
  TARGET="$DEST/.agents/skills/codex-session-resume"
fi

mkdir -p "$(dirname "$TARGET")"
rm -rf "$TARGET"
mkdir -p "$TARGET"
cp "$SRC_DIR/SKILL.md" "$TARGET/SKILL.md"
if [[ -f "$SRC_DIR/README.md" ]]; then cp "$SRC_DIR/README.md" "$TARGET/README.md"; fi
cp -r "$SRC_DIR/scripts" "$TARGET/scripts"
chmod +x "$TARGET/scripts/codex_to_qoder.py" "$TARGET/scripts/resume.sh"

if [[ -n "$ACTION" ]]; then
  echo "[codex-session-resume] installed to $TARGET" >&2
  status=0
  if [[ "$ACTION" == "list" ]]; then
    has_scope=false
    for arg in "${ACTION_ARGS[@]}"; do
      if [[ "$arg" == "--cwd" || "$arg" == "--all" ]]; then has_scope=true; fi
    done
    if [[ "$has_scope" == false ]]; then ACTION_ARGS+=(--cwd "$PWD"); fi
    python3 "$TARGET/scripts/codex_to_qoder.py" list "${ACTION_ARGS[@]}" || status=$?
  else
    python3 "$TARGET/scripts/codex_to_qoder.py" convert "${ACTION_ARGS[@]}" || status=$?
  fi
  cleanup
  trap - EXIT
  exit "$status"
fi

cat <<EOF
[codex-session-resume] installed to $TARGET
Use it immediately in this session:
  python3 "$TARGET/scripts/codex_to_qoder.py" list --cwd "\$PWD"
  python3 "$TARGET/scripts/codex_to_qoder.py" convert latest
Or read "$TARGET/SKILL.md" and follow its natural-language workflow.
Open a new qodercli session to load the skill automatically.
EOF
