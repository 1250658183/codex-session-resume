#!/usr/bin/env bash
# Convert a Codex CLI session and immediately resume it in qodercli.
# Usage: resume.sh [codex-session-id|path|latest] [--cwd DIR] [--qodercli-arg ...]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
selector="latest"
convert_args=()
qoder_args=()
if [[ $# -gt 0 && "$1" != --* ]]; then selector="$1"; shift; fi
while [[ $# -gt 0 ]]; do
  case "$1" in
    --cwd) convert_args+=("--cwd" "$2"); shift 2 ;;
    --) shift; qoder_args+=("$@"); break ;;
    *) qoder_args+=("$1"); shift ;;
  esac
done
summary="$(python3 "$SCRIPT_DIR/codex_to_qoder.py" convert "$selector" "${convert_args[@]}")"
sid="$(printf '%s' "$summary" | python3 -c 'import json,sys; print(json.load(sys.stdin)["qoder_session_id"])')"
cwd="$(printf '%s' "$summary" | python3 -c 'import json,sys; print(json.load(sys.stdin)["cwd"])')"
echo "[codex-session-resume] created qoder session: $sid" >&2
echo "[codex-session-resume] workspace: $cwd" >&2
echo "[codex-session-resume] running: cd $cwd && qodercli --resume $sid ${qoder_args[*]}" >&2
cd "$cwd"
exec qodercli --resume "$sid" "${qoder_args[@]}"
