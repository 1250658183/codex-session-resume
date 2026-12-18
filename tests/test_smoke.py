import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "codex_to_qoder.py"
SID = "0199aaaa-bbbb-7ccc-8ddd-eeeeeeeeeeee"
CWD = "/tmp/work_space/app.v1"


def row(timestamp="2026-12-14T06:36:22.000Z", **kw):
    return json.dumps({"timestamp": timestamp, **kw}, ensure_ascii=False)


def make_codex_home(root: Path):
    sess_dir = root / "sessions" / "2026" / "12" / "14"
    sess_dir.mkdir(parents=True, exist_ok=True)
    rollout = sess_dir / f"rollout-2026-12-14T10-43-08-{SID}.jsonl"
    lines = [
        row(type="session_meta", payload={"session_id": SID, "id": SID, "cwd": CWD}),
        row(type="response_item", payload={
            "type": "message", "role": "developer",
            "content": [{"type": "input_text", "text": "You are Codex developer prompt"}]}),
        row(type="response_item", payload={
            "type": "message", "role": "user",
            "content": [{"type": "input_text", "text": "<environment_context>\n<cwd>%s</cwd>\n</environment_context>" % CWD}]}),
        row(type="response_item", payload={
            "type": "message", "role": "user",
            "content": [{"type": "input_text", "text": "第一问：读文件"}]}),
        row(type="response_item", payload={
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "好的"}]}),
        row(type="response_item", payload={
            "type": "custom_tool_call", "call_id": "call_1", "name": "exec",
            "input": 'text(await tools.exec_command({cmd:"ls"}))'}),
        row(type="response_item", payload={
            "type": "custom_tool_call_output", "call_id": "call_1",
            "output": [
                {"type": "input_text", "text": "Script completed\nWall time 0.1 seconds\nOutput:\n"},
                {"type": "input_text", "text": json.dumps({"output": "fileA\nfileB\n", "exit_code": 0})},
            ]}),
        row(type="response_item", payload={
            "type": "function_call", "call_id": "call_2", "namespace": "clock",
            "name": "sleep", "arguments": '{"duration_ms": 1}'}),
        row(type="response_item", payload={
            "type": "function_call_output", "call_id": "call_2", "output": "Sleep completed."}),
        row(type="response_item", payload={
            "type": "message", "role": "user",
            "content": [{"type": "input_text", "text": "<codex_internal_context source=\"goal\"> Continue </codex_internal_context>"}]}),
        row(type="event_msg", payload={
            "type": "thread_goal_updated",
            "goal": {"objective": "完成 X", "status": "active"}}),
        row(type="response_item", payload={
            "type": "message", "role": "user",
            "content": [{"type": "input_text", "text": "第二问：继续"}]}),
        row(type="response_item", payload={
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "完成"}]}),
    ]
    rollout.write_text("\n".join(lines) + "\n")
    (root / "session_index.jsonl").write_text(
        json.dumps({"id": SID, "thread_name": "测试会话"}, ensure_ascii=False) + "\n")
    return rollout


class ConvertTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.codex_home = self.root / "codex"
        self.qoder_root = self.root / "qoder"
        self.codex_home.mkdir()
        self.qoder_root.mkdir()
        (self.qoder_root / "settings.json").write_text(json.dumps({"model": {"name": "dfmodel"}}))
        make_codex_home(self.codex_home)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        out = subprocess.check_output(
            [sys.executable, str(SCRIPT), *args,
             "--codex-home", str(self.codex_home), "--qoder-root", str(self.qoder_root)],
            text=True,
        )
        return json.loads(out)

    def convert(self, *args):
        return self.run_cli("convert", SID, "--cwd", CWD, *args)

    def load_rows(self, summary):
        path = Path(summary["qoder_session_path"])
        self.assertTrue(path.exists())
        return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

    def test_list(self):
        infos = self.run_cli("list", "--cwd", CWD, "--json") if False else json.loads(
            subprocess.check_output(
                [sys.executable, str(SCRIPT), "list", "--cwd", CWD, "--json", "--codex-home", str(self.codex_home)],
                text=True))
        self.assertEqual(len(infos), 1)
        self.assertEqual(infos[0]["id"], SID)
        self.assertEqual(infos[0]["turns"], 2)
        self.assertEqual(infos[0]["goal"]["objective"], "完成 X")

    def test_convert_basic(self):
        summary = self.convert()
        self.assertEqual(summary["slug"], "-tmp-work-space-app-v1")
        self.assertTrue(summary["qoder_session_path"].endswith(summary["qoder_session_id"] + ".jsonl"))
        rows = self.load_rows(summary)
        types = [r["type"] for r in rows]
        self.assertEqual(types[0], "workspace-directories")
        self.assertIn("ai-title", types)
        self.assertIn("last-prompt", types)

        # linear parentUuid chain over events with uuid
        prev = None
        for r in rows:
            if "uuid" in r:
                self.assertEqual(r.get("parentUuid"), prev)
                prev = r["uuid"]
        leaf = [r for r in rows if r["type"] == "active-leaf"][-1]
        self.assertEqual(leaf["leafUuid"], prev)

        user_texts = []
        for r in rows:
            if r["type"] == "user":
                for c in r["message"]["content"]:
                    if c.get("type") == "text":
                        user_texts.append(c["text"])
        self.assertIn("<codex-session-handoff>", user_texts[0])
        self.assertIn("完成 X", user_texts[0])
        self.assertIn("第一问：读文件", user_texts)
        self.assertIn("第二问：继续", user_texts)
        joined = "\n".join(user_texts)
        self.assertNotIn("environment_context", joined)
        self.assertNotIn("codex_internal_context", joined)
        self.assertNotIn("developer prompt", joined)

        tool_uses, tool_results = {}, {}
        for r in rows:
            msg = r.get("message") or {}
            if r["type"] == "assistant":
                for c in msg.get("content", []):
                    if c.get("type") == "tool_use":
                        tool_uses[c["id"]] = c
            elif r["type"] == "user":
                for c in msg.get("content", []):
                    if c.get("type") == "tool_result":
                        tool_results[c["tool_use_id"]] = c
        self.assertEqual(set(tool_uses), {"call_1", "call_2"})
        self.assertEqual(set(tool_results), {"call_1", "call_2"})
        self.assertEqual(tool_uses["call_1"]["name"], "exec")
        self.assertIn("exec_command", tool_uses["call_1"]["input"]["code"])
        self.assertEqual(tool_uses["call_2"]["name"], "clock.sleep")
        self.assertEqual(tool_uses["call_2"]["input"], {"duration_ms": 1})
        self.assertEqual(tool_results["call_1"]["content"], "fileA\nfileB")
        self.assertEqual(tool_results["call_2"]["content"], "Sleep completed.")

        title = [r for r in rows if r["type"] == "ai-title"][0]["aiTitle"]
        self.assertEqual(title, "[Codex] 测试会话")

        index = json.loads((self.qoder_root / "codex-session-resume" / "index.json").read_text())
        self.assertIn(summary["qoder_session_id"], index)

    def test_last_turns(self):
        summary = self.convert("--last-turns", "1")
        rows = self.load_rows(summary)
        texts = [c["text"] for r in rows if r["type"] == "user"
                 for c in r["message"]["content"] if c.get("type") == "text"]
        self.assertIn("Only the last 1 user turns were imported.", texts[0])
        self.assertNotIn("第一问：读文件", texts)
        self.assertIn("第二问：继续", texts)
        tool_types = [r["type"] for r in rows]
        self.assertFalse(any(
            c.get("type") in ("tool_use", "tool_result")
            for r in rows if r["type"] in ("user", "assistant")
            for c in r["message"].get("content", [])))

    def test_no_tools(self):
        summary = self.convert("--no-tools")
        rows = self.load_rows(summary)
        kinds = {c.get("type") for r in rows if r["type"] in ("user", "assistant")
                 for c in r["message"].get("content", [])}
        self.assertNotIn("tool_use", kinds)
        self.assertNotIn("tool_result", kinds)
        self.assertTrue(any(
            c.get("type") == "text" and "Tool calls/results were omitted." in c.get("text", "")
            for r in rows if r["type"] == "user"
            for c in r["message"].get("content", [])))

    def test_install_project(self):
        dest = self.root / "proj"
        dest.mkdir()
        subprocess.check_call(["bash", str(REPO / "install.sh"), "--project", str(dest)])
        target = dest / ".agents" / "skills" / "codex-session-resume"
        self.assertTrue((target / "SKILL.md").exists())
        self.assertTrue((target / "README.md").exists())
        self.assertTrue((target / "scripts" / "codex_to_qoder.py").exists())
        self.assertTrue((target / "scripts" / "resume.sh").exists())

    def install_env(self):
        env = os.environ.copy()
        env["CODEX_HOME"] = str(self.codex_home)
        env["QODER_CONFIG_DIR"] = str(self.qoder_root)
        return env

    def test_install_list_action(self):
        dest = self.root / "proj-list"
        dest.mkdir()
        out = subprocess.check_output(
            ["bash", str(REPO / "install.sh"), "--project", str(dest),
             "--list", "--cwd", CWD, "--json"],
            env=self.install_env(), text=True,
        )
        infos = json.loads(out)
        self.assertEqual(len(infos), 1)
        self.assertEqual(infos[0]["id"], SID)
        self.assertTrue((dest / ".agents" / "skills" / "codex-session-resume" / "SKILL.md").exists())

    def test_install_convert_action(self):
        dest = self.root / "proj-convert"
        dest.mkdir()
        out = subprocess.check_output(
            ["bash", str(REPO / "install.sh"), "--project", str(dest),
             "--convert", SID, "--cwd", CWD],
            env=self.install_env(), text=True,
        )
        summary = json.loads(out)
        self.assertEqual(summary["source_session_id"], SID)
        self.assertTrue(Path(summary["qoder_session_path"]).exists())


if __name__ == "__main__":
    unittest.main()
