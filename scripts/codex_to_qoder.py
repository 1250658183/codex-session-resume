#!/usr/bin/env python3
"""Convert Codex CLI rollout sessions (~/.codex/sessions/**/*.jsonl) into Qoder CLI session files.

The generated Qoder session lives in ~/.qoder/projects/<slug>/<uuid>.jsonl and can be
opened with `qodercli --resume <uuid>`.
"""
import argparse
import glob
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

CODEX_HOME = Path(os.environ.get("CODEX_HOME", "~/.codex")).expanduser()
QODER_ROOT = Path(os.environ.get("QODER_CONFIG_DIR", "~/.qoder")).expanduser()
VERSION = "1.1.111"


def iso(ts):
    if isinstance(ts, str) and ts:
        return ts
    if isinstance(ts, (int, float)):
        return ts_to_iso_ms(ts)
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def ts_to_iso_ms(val):
    sec = val / 1000.0 if val > 1e11 else float(val)
    return datetime.fromtimestamp(sec, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def ms(ts):
    if isinstance(ts, (int, float)):
        return int(ts if ts > 1e11 else ts * 1000)
    try:
        return int(datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp() * 1000)
    except Exception:
        return int(datetime.now(timezone.utc).timestamp() * 1000)


def slug_for(cwd):
    # matches qodercli's project folder encoding: every non-alphanumeric char -> "-"
    import re
    return re.sub(r"[^A-Za-z0-9]", "-", str(cwd).rstrip("/")) or "-"


def text_of(parts):
    if isinstance(parts, str):
        return parts
    if not isinstance(parts, list):
        return ""
    out = []
    for p in parts:
        if isinstance(p, dict):
            t = p.get("type")
            if t in ("input_text", "output_text", "text"):
                out.append(p.get("text", ""))
            elif t in ("input_image", "image"):
                out.append("[image omitted]")
            elif t == "input_file":
                out.append("[file: %s]" % (p.get("filename") or p.get("file_id") or "?"))
            elif "text" in p:
                out.append(str(p["text"]))
    return "\n".join(x for x in out if x)


def is_real_user(txt):
    s = txt.strip()
    if not s:
        return False
    if s.startswith("<environment_context>"):
        return False
    if s.startswith("<codex_internal_context"):
        return False
    return True


def clean_tool_output(payload):
    out = payload.get("output")
    chunks = []
    if isinstance(out, list):
        for item in out:
            if not isinstance(item, dict):
                chunks.append(str(item))
                continue
            txt = item.get("text", "")
            if not txt.strip():
                continue
            if txt.startswith("Script completed"):
                continue
            parsed = None
            try:
                parsed = json.loads(txt)
            except Exception:
                pass
            if isinstance(parsed, dict) and "output" in parsed:
                code = parsed.get("exit_code")
                body = str(parsed.get("output", ""))
                if code not in (0, None):
                    body = "[exit_code=%s]\n%s" % (code, body)
                chunks.append(body)
            else:
                chunks.append(txt)
    elif out is not None:
        chunks.append(str(out))
    return "\n".join(chunks).strip()


def truncate(s, limit, keep_head_ratio=0.7):
    if limit <= 0 or len(s) <= limit:
        return s
    head = int(limit * keep_head_ratio)
    tail = max(limit - head - 40, 0)
    return s[:head] + "\n... [truncated %d chars] ...\n" % (len(s) - head - tail) + (s[-tail:] if tail else "")


def describe_session(path):
    meta = None
    first_user = None
    last_ts = None
    turns = 0
    goal = None
    compactions = 0
    with open(path, "r", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("timestamp"):
                last_ts = r["timestamp"]
            t = r.get("type")
            if t == "session_meta":
                meta = r.get("payload", {})
            elif t == "compacted":
                compactions += 1
            elif t == "event_msg":
                pl = r.get("payload", {})
                if pl.get("type") == "thread_goal_updated":
                    goal = pl.get("goal")
            elif t == "response_item":
                pl = r.get("payload", {})
                if pl.get("type") == "message" and pl.get("role") == "user":
                    txt = text_of(pl.get("content"))
                    if is_real_user(txt):
                        turns += 1
                        if first_user is None:
                            first_user = txt.strip().splitlines()[0][:80]
    sid = (meta or {}).get("session_id") or (meta or {}).get("id") or Path(path).stem
    return {
        "id": sid,
        "path": str(path),
        "cwd": (meta or {}).get("cwd", ""),
        "turns": turns,
        "updated_at": last_ts,
        "modified_ms": int(os.path.getmtime(path) * 1000),
        "size": os.path.getsize(path),
        "first_user": first_user,
        "goal": goal,
        "compactions": compactions,
    }


def all_sessions(codex_home):
    paths = glob.glob(str(codex_home / "sessions" / "**" / "*.jsonl"), recursive=True)
    paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return paths


def find_session(selector, codex_home, cwd_filter=None):
    paths = all_sessions(codex_home)
    if selector and selector != "latest":
        sp = Path(selector).expanduser()
        if sp.exists() and sp.is_file():
            return str(sp)
        matches = [p for p in paths if Path(p).name.endswith(selector + ".jsonl") or selector in Path(p).name]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            exact = [p for p in matches if selector in Path(p).name.split("-")[-1]]
            if exact:
                return exact[0]
            raise SystemExit("ambiguous session selector %r matches %d files; pass the full path" % (selector, len(matches)))
        raise SystemExit("session not found: %s" % selector)
    for p in paths:
        info = describe_session(p)
        if cwd_filter and os.path.realpath(info["cwd"]) != os.path.realpath(cwd_filter):
            continue
        return p
    raise SystemExit("no matching codex sessions")


def convert(session_path, out_id=None, cwd_override=None, tool_out_chars=500, tool_in_chars=300,
            last_turns=0, max_total_chars=120000, no_tools=False, include_internal=False,
            force=False, dry_run=False, codex_home=None, qoder_root=None):
    codex_home = codex_home or CODEX_HOME
    qoder_root = qoder_root or QODER_ROOT
    meta = {}
    rows = []
    with open(session_path, "r", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    for r in rows:
        if r.get("type") == "session_meta":
            meta = r.get("payload", {})
            break
    sid_src = meta.get("session_id") or meta.get("id") or Path(session_path).stem
    cwd = cwd_override or meta.get("cwd") or os.getcwd()
    new_id = out_id or str(uuid.uuid4())

    settings_model = ""
    try:
        st = json.load(open(qoder_root / "settings.json"))
        settings_model = (st.get("model") or {}).get("name", "")
    except Exception:
        pass

    title = None
    try:
        for line in open(codex_home / "session_index.jsonl"):
            j = json.loads(line)
            if j.get("id") == sid_src and j.get("thread_name"):
                title = j["thread_name"]
                break
    except Exception:
        pass

    goal_info = None
    for r in rows:
        if r.get("type") == "event_msg" and r.get("payload", {}).get("type") == "thread_goal_updated":
            goal_info = r["payload"].get("goal")

    items = []
    first_user_text = None
    last_user_text = None
    for r in rows:
        if r.get("type") != "response_item":
            continue
        pl = r.get("payload", {})
        ts = r.get("timestamp")
        t = pl.get("type")
        if t == "message":
            role = pl.get("role")
            txt = text_of(pl.get("content")).strip()
            if not txt:
                continue
            if role == "user":
                if txt.startswith("<environment_context>"):
                    continue
                if txt.startswith("<codex_internal_context"):
                    if include_internal:
                        items.append({"kind": "user", "ts": ts, "text": txt})
                    continue
                if first_user_text is None:
                    first_user_text = txt
                last_user_text = txt
                items.append({"kind": "user", "ts": ts, "text": txt})
            elif role == "assistant":
                items.append({"kind": "assistant", "ts": ts, "text": txt})
        elif t == "custom_tool_call":
            call_id = pl.get("call_id") or pl.get("id")
            name = pl.get("name") or "exec"
            inp = pl.get("input")
            if isinstance(inp, str):
                inp = {"code": inp}
            elif not isinstance(inp, dict):
                inp = {"input": inp}
            items.append({"kind": "tool_call", "ts": ts, "call_id": call_id, "name": name, "input": inp})
        elif t == "custom_tool_call_output":
            items.append({"kind": "tool_result", "ts": ts, "call_id": pl.get("call_id"), "text": clean_tool_output(pl)})
        elif t == "function_call":
            call_id = pl.get("call_id") or pl.get("id")
            name = pl.get("name") or "function"
            if pl.get("namespace"):
                name = "%s.%s" % (pl["namespace"], name)
            args = pl.get("arguments")
            try:
                inp = json.loads(args) if isinstance(args, str) else args
            except Exception:
                inp = {"arguments": args}
            if not isinstance(inp, dict):
                inp = {"arguments": inp}
            items.append({"kind": "tool_call", "ts": ts, "call_id": call_id, "name": name, "input": inp})
        elif t == "function_call_output":
            out = pl.get("output")
            if isinstance(out, list):
                out = text_of(out)
            items.append({"kind": "tool_result", "ts": ts, "call_id": pl.get("call_id"), "text": str(out or "")})
        elif t == "local_shell_call":
            call_id = pl.get("call_id") or pl.get("id")
            items.append({"kind": "tool_call", "ts": ts, "call_id": call_id, "name": "local_shell", "input": pl.get("action") or {}})
        elif t == "local_shell_call_output":
            items.append({"kind": "tool_result", "ts": ts, "call_id": pl.get("call_id"), "text": str(pl.get("output") or "")})
        # reasoning / additional_tools / configuration_update are intentionally skipped

    if no_tools:
        items = [it for it in items if it["kind"] in ("user", "assistant")]

    if last_turns and last_turns > 0:
        user_positions = [i for i, it in enumerate(items) if it["kind"] == "user"]
        if len(user_positions) > last_turns:
            items = items[user_positions[-last_turns]:]

    # drop orphan tool results and unmatched tool calls without changing ordering
    seen_calls = {it["call_id"] for it in items if it["kind"] == "tool_call"}
    items = [it for it in items if it["kind"] != "tool_result" or it["call_id"] in seen_calls]

    # keep originals so the budget pass can re-truncate cleanly
    for it in items:
        if it["kind"] == "tool_call":
            it["_raw_input"] = json.dumps(it["input"], ensure_ascii=False)
        elif it["kind"] == "tool_result":
            it["_raw_text"] = it["text"]

    def truncate_tool_input(inp, budget):
        out = {}
        for k, v in inp.items():
            if isinstance(v, str):
                out[k] = truncate(v, budget)
            else:
                s = json.dumps(v, ensure_ascii=False)
                out[k] = v if len(s) <= budget else truncate(s, budget)
        return out

    def apply_limits(t_out, t_in):
        in_budget = max(t_in, 60)
        out_budget = max(t_out, 60)
        for it in items:
            if it["kind"] == "tool_call":
                it["input"] = truncate_tool_input(it["input"], in_budget)
            elif it["kind"] == "tool_result":
                it["text"] = truncate(it["_raw_text"], out_budget)

    def total_chars():
        s = 0
        for it in items:
            if it["kind"] in ("user", "assistant"):
                s += len(it["text"])
            elif it["kind"] == "tool_call":
                s += len(json.dumps(it["input"], ensure_ascii=False))
            elif it["kind"] == "tool_result":
                s += len(it["text"])
        return s

    apply_limits(tool_out_chars, tool_in_chars)
    if max_total_chars and total_chars() > max_total_chars:
        fixed = sum(len(it["text"]) for it in items if it["kind"] in ("user", "assistant"))
        remaining = max(max_total_chars - fixed, 20000)
        tool_count = max(1, sum(1 for it in items if it["kind"] in ("tool_call", "tool_result")))
        per_item = max(100, remaining // tool_count)
        apply_limits(max(60, int(per_item * 0.6)), max(60, int(per_item * 0.4)))
    for it in items:
        it.pop("_raw_input", None)
        it.pop("_raw_text", None)

    # Build qoder session JSONL
    qid = new_id
    lines = []

    def emit(obj):
        lines.append(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    emit({"type": "workspace-directories", "sessionId": qid, "directories": [cwd]})
    emit({"type": "runtime-config", "sessionId": qid, "model": settings_model, "reasoningEffort": None, "contextWindow": None, "generation": None, "timestamp": ms(now_iso)})
    emit({"type": "worktree-state", "sessionId": qid, "worktreeSession": None})

    state = {"parent": None, "prompt_id": None}

    def base_fields(u, ts):
        return {"uuid": u, "timestamp": iso(ts), "parentUuid": state["parent"], "isSidechain": False,
                "cwd": cwd, "sessionId": qid, "userType": "external", "entrypoint": "cli",
                "version": VERSION, "gitBranch": "HEAD"}

    def leaf(u, ts):
        emit({"type": "active-leaf", "sessionId": qid, "leafUuid": u, "explicit": False, "timestamp": ms(ts)})

    def add_user(text, ts):
        u = str(uuid.uuid4())
        pid = str(uuid.uuid4())
        state["prompt_id"] = pid
        ev = {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": text}]},
              "permissionMode": "auto", "origin": {"kind": "human"}, "promptId": pid,
              "humanInput": {"text": text, "mode": "prompt"}, "requestSetId": pid}
        ev.update(base_fields(u, ts))
        emit(ev)
        leaf(u, ts)
        state["parent"] = u
        return u

    def add_assistant(content, ts, stop_reason="end_turn"):
        u = str(uuid.uuid4())
        mid = "msg_" + str(uuid.uuid4())
        ev = {"type": "assistant",
              "message": {"id": mid, "type": "message", "role": "assistant",
                          "model": settings_model or "auto", "stop_reason": stop_reason,
                          "stop_sequence": None, "container": None, "context_management": None,
                          "content": content},
              "responseGroupId": str(uuid.uuid4())}
        ev.update(base_fields(u, ts))
        emit(ev)
        leaf(u, ts)
        state["parent"] = u
        return u

    def add_tool_call(name, input_dict, call_id, ts):
        content = [{"type": "tool_use", "id": call_id, "name": name, "input": input_dict}]
        return add_assistant(content, ts, stop_reason="tool_use")

    def add_tool_result(call_id, text, ts, assistant_uuid):
        u = str(uuid.uuid4())
        ev = {"type": "user",
              "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id, "content": text}]},
              "sourceToolAssistantUUID": assistant_uuid,
              "promptId": state["prompt_id"] or str(uuid.uuid4())}
        ev.update(base_fields(u, ts))
        emit(ev)
        leaf(u, ts)
        state["parent"] = u
        return u

    first_ts = items[0]["ts"] if items else now_iso
    pre = [
        "<codex-session-handoff>",
        "Imported from Codex CLI session %s (%s)." % (sid_src, session_path),
        "Workspace: %s" % cwd,
        "Imported at: %s" % now_iso,
        "Notes: converted from Codex format; long tool inputs/outputs may be truncated. "
        "Environment/system boilerplate and Codex internal continuation prompts were omitted. "
        "Continue from the imported conversation below.",
    ]
    if goal_info:
        pre.append("Codex thread goal: objective=%r status=%r" % (goal_info.get("objective"), goal_info.get("status")))
    if last_turns and last_turns > 0:
        pre.append("Only the last %d user turns were imported." % last_turns)
    if no_tools:
        pre.append("Tool calls/results were omitted.")
    pre.append("</codex-session-handoff>")
    add_user("\n".join(pre), first_ts)

    last_call_uuid = None
    for it in items:
        ts = it.get("ts") or first_ts
        if it["kind"] == "user":
            add_user(it["text"], ts)
        elif it["kind"] == "assistant":
            add_assistant([{"type": "text", "text": it["text"], "citations": None}], ts)
        elif it["kind"] == "tool_call":
            last_call_uuid = add_tool_call(it["name"], it["input"], it["call_id"], ts)
        elif it["kind"] == "tool_result":
            add_tool_result(it["call_id"], it["text"], ts, last_call_uuid or state["parent"])

    title_text = title or last_user_text or sid_src or "Codex session"
    emit({"type": "ai-title", "sessionId": qid, "aiTitle": ("[Codex] " + title_text)[:80]})
    emit({"type": "last-prompt", "sessionId": qid, "lastPrompt": (last_user_text or "")[:200]})
    emit({"type": "workspace-directories", "sessionId": qid, "directories": [cwd]})
    emit({"type": "runtime-config", "sessionId": qid, "model": settings_model, "reasoningEffort": None,
          "contextWindow": None, "generation": None, "timestamp": ms(now_iso)})
    emit({"type": "active-leaf", "sessionId": qid, "leafUuid": state["parent"], "explicit": False, "timestamp": ms(now_iso)})

    slug = slug_for(cwd)
    proj_dir = qoder_root / "projects" / slug
    out_path = proj_dir / (qid + ".jsonl")
    summary = {
        "qoder_session_id": qid,
        "qoder_session_path": str(out_path),
        "slug": slug,
        "cwd": cwd,
        "source_session_id": sid_src,
        "source_path": session_path,
        "items": len(items),
        "chars": total_chars(),
        "estimated_tokens": int(total_chars() * 0.6),
        "title": title_text,
    }
    if not dry_run:
        if out_path.exists() and not force:
            raise SystemExit("refusing to overwrite existing %s (use --out-id or --force)" % out_path)
        proj_dir.mkdir(parents=True, exist_ok=True)
        out_path.write_text("\n".join(lines) + "\n")
        idx_dir = qoder_root / "codex-session-resume"
        idx_dir.mkdir(parents=True, exist_ok=True)
        index_path = idx_dir / "index.json"
        index = {}
        if index_path.exists():
            try:
                index = json.load(open(index_path))
            except Exception:
                index = {}
        index[qid] = summary
        json.dump(index, open(index_path, "w"), ensure_ascii=False, indent=2)
    return summary


def cmd_list(args):
    codex_home = Path(args.codex_home).expanduser()
    cwd_filter = None if args.all else os.path.realpath(args.cwd or os.getcwd())
    infos = []
    for p in all_sessions(codex_home):
        info = describe_session(p)
        if cwd_filter and os.path.realpath(info["cwd"]) != cwd_filter:
            continue
        infos.append(info)
    if args.json:
        print(json.dumps(infos, ensure_ascii=False, indent=2))
        return
    if not infos:
        print("No matching Codex sessions.")
        print("Paths:", json.dumps([], ensure_ascii=False))
        return
    for i, info in enumerate(infos, 1):
        print("%d. %s  turns=%d  size=%.1fMB  updated=%s" % (i, info["id"], info["turns"], info["size"] / 1e6, info["updated_at"]))
        print("   path=%s" % info["path"])
        print("   cwd=%s" % info["cwd"])
        print("   first_user=%s" % ((info["first_user"] or "")[:120]))
        if info.get("goal"):
            print("   goal=[%s] %s" % (info["goal"].get("status"), info["goal"].get("objective")))
        if info.get("compactions"):
            print("   compactions=%d" % info["compactions"])
    print("\nPaths:", json.dumps([x["path"] for x in infos], ensure_ascii=False))


def cmd_convert(args):
    codex_home = Path(args.codex_home).expanduser()
    qoder_root = Path(args.qoder_root).expanduser()
    path = find_session(args.session, codex_home, args.cwd if args.session == "latest" else None)
    summary = convert(
        path, out_id=args.out_id, cwd_override=args.cwd,
        tool_out_chars=args.tool_output_chars, tool_in_chars=args.tool_input_chars,
        last_turns=args.last_turns, max_total_chars=args.max_chars,
        no_tools=args.no_tools, include_internal=args.include_internal,
        force=args.force, dry_run=args.dry_run, codex_home=codex_home, qoder_root=qoder_root,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser(description="Convert Codex CLI sessions to resumable Qoder CLI sessions")
    sub = ap.add_subparsers(dest="cmd", required=True)

    lp = sub.add_parser("list", help="list codex sessions")
    lp.add_argument("--cwd", default=None, help="filter by workspace cwd (default: current directory)")
    lp.add_argument("--all", action="store_true", help="do not filter by cwd")
    lp.add_argument("--json", action="store_true")
    lp.add_argument("--codex-home", default=str(CODEX_HOME))
    lp.set_defaults(func=cmd_list)

    cp = sub.add_parser("convert", help="convert a codex session into a qoder session file")
    cp.add_argument("session", nargs="?", default="latest", help="codex session id, id prefix, jsonl path, or 'latest'")
    cp.add_argument("--out-id", default=None, help="qoder session uuid to use")
    cp.add_argument("--cwd", default=None, help="workspace cwd for the qoder session (default: codex session cwd)")
    cp.add_argument("--tool-output-chars", type=int, default=500)
    cp.add_argument("--tool-input-chars", type=int, default=300)
    cp.add_argument("--max-chars", type=int, default=120000, help="approximate total transcript char budget (0 = unlimited)")
    cp.add_argument("--last-turns", type=int, default=0, help="only import the last N user turns (0 = all)")
    cp.add_argument("--no-tools", action="store_true", help="omit tool calls/results")
    cp.add_argument("--include-internal", action="store_true", help="keep repeated codex internal goal continuation prompts")
    cp.add_argument("--force", action="store_true")
    cp.add_argument("--dry-run", action="store_true")
    cp.add_argument("--codex-home", default=str(CODEX_HOME))
    cp.add_argument("--qoder-root", default=str(QODER_ROOT))
    cp.set_defaults(func=cmd_convert)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
