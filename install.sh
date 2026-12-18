#!/usr/bin/env bash
# Install the codex-session-resume skill for qodercli.
# Usage:
#   ./install.sh                 # user-level: ~/.qoder/skills/codex-session-resume
#   ./install.sh --project [DIR] # project-level: DIR/.agents/skills/codex-session-resume
set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="user"
DEST=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      MODE="project"
      if [[ $# -gt 1 && "$2" != --* ]]; then DEST="$2"; shift 2; else DEST="$PWD"; shift; fi
      ;;
    -h|--help)
      sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "unknown argument: $1" >&2
      exit 1
      ;;
  esac
done
if [[ "$MODE" == "user" ]]; then
  QODER_ROOT="${QODER_CONFIG_DIR:-$HOME/.qoder}"
  TARGET="$QODER_ROOT/skills/codex-session-resume"
else
  TARGET="$DEST/.agents/skills/codex-session-resume"
fi
mkdir -p "$(dirname "$TARGET")"
rm -rf "$TARGET"
mkdir -p "$TARGET"
cp "$REPO_DIR/SKILL.md" "$TARGET/SKILL.md"
cp -r "$REPO_DIR/scripts" "$TARGET/scripts"
chmod +x "$TARGET/scripts/codex_to_qoder.py" "$TARGET/scripts/resume.sh"
echo "[codex-session-resume] installed to $TARGET"
echo "Restart qodercli (or open a new session) to load the skill; scripts can also be run directly from $REPO_DIR/scripts/."
