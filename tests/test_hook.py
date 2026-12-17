"""Run gjd_hook.py the way Claude Code does: JSON on stdin, decision on stdout/exit code."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import EXAMPLES, SCRIPTS, plan, profile

HOOK = SCRIPTS / "gjd_hook.py"


def run(mode, payload):
    env = dict(os.environ, PYTHONUTF8="1")
    proc = subprocess.run([sys.executable, str(HOOK), mode], input=json.dumps(payload),
                          capture_output=True, text=True, encoding="utf-8", env=env)
    out = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc.returncode, out, proc.stderr


class HookTest(unittest.TestCase):
    def setUp(self):
        self.project = Path(tempfile.mkdtemp())
        self.gjd = self.project / ".gjd"
        (self.gjd / "jobs" / "sa-261217").mkdir(parents=True)

    def write(self, rel, data):
        path = self.gjd / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def post(self, path):
        return run("post-write", {"cwd": str(self.project), "tool_name": "Write",
                                  "tool_input": {"file_path": str(path)}})

    # post-write
    def test_ignores_files_outside_gjd(self):
        other = self.project / "src" / "config.json"
        other.parent.mkdir()
        other.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.post(other), (0, None, ""))

    def test_valid_profile_passes(self):
        rc, out, _ = self.post(self.write("profile.json", profile()))
        self.assertEqual((rc, out), (0, None))

    def test_invalid_plan_is_blocked(self):
        bad = plan()
        bad["items"][0]["weight"] = 7
        rc, out, _ = self.post(self.write("plans/sa-261217-p1.json", bad))
        self.assertEqual(out["decision"], "block")
        self.assertIn("weight", out["reason"])

    def test_contact_details_in_profile_are_blocked(self):
        p = profile()
        p["headline"] = "Architect, call +84 900 123 456"
        rc, out, _ = self.post(self.write("profile.json", p))
        self.assertEqual(out["decision"], "block")
        self.assertIn("phone", out["reason"])

    def test_jd_raw_is_scanned(self):
        text = (EXAMPLES / "jd-data-engineer-injection.md").read_text(encoding="utf-8")
        rc, out, _ = self.post(self.write("jobs/sa-261217/jd.raw.md", text))
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("injection scan found", context)
        flags = json.loads((self.gjd / "jobs/sa-261217/jd.flags.json").read_text(encoding="utf-8"))
        self.assertTrue(flags["flags"])

    # pre-read
    def pre(self, agent, path):
        payload = {"cwd": str(self.project), "tool_name": "Read", "tool_input": {"file_path": str(path)}}
        if agent:
            payload["agent_type"] = agent
        return run("pre-read", payload)

    def test_main_thread_reads_are_untouched(self):
        self.assertEqual(self.pre(None, "/etc/passwd")[1], None)

    def test_extractor_limited_to_raw_jd(self):
        _, out, _ = self.pre("gjd:jd-extractor", self.gjd / "profile.json")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        _, out, _ = self.pre("gjd:jd-extractor", self.gjd / "jobs/sa-261217/jd.raw.md")
        self.assertIsNone(out)

    def test_fit_assessor_stays_in_gjd(self):
        _, out, _ = self.pre("gjd:fit-assessor", self.project / "secrets.env")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_resume_parser_may_read_resume_anywhere(self):
        self.assertIsNone(self.pre("gjd:resume-parser", EXAMPLES / "resume.md")[1])

    # subagent-stop
    def stop(self, agent, message, active=False):
        return run("subagent-stop", {"cwd": str(self.project), "agent_type": agent,
                                     "last_assistant_message": message, "stop_hook_active": active})

    def test_subagent_must_return_valid_json(self):
        rc, _, err = self.stop("gjd:plan-builder", "Here is your plan!")
        self.assertEqual(rc, 2)
        self.assertIn("JSON", err)
        rc, _, _ = self.stop("gjd:plan-builder", "```json\n" + json.dumps(plan()) + "\n```")
        self.assertEqual(rc, 0)

    def test_subagent_retry_loop_is_bounded(self):
        self.assertEqual(self.stop("gjd:plan-builder", "no json", active=True)[0], 0)

    def test_other_agents_ignored(self):
        self.assertEqual(self.stop("Explore", "no json")[0], 0)

    # session-start
    def test_session_start_silent_without_profile(self):
        self.assertEqual(run("session-start", {"cwd": str(self.project)})[1], None)

    def test_session_start_summarizes(self):
        self.write("profile.json", profile())
        self.write("plans/sa-261217-p1.json", plan())
        _, out, _ = run("session-start", {"cwd": str(self.project)})
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Plan sa-261217-p1: 0/3 items passing", context)


if __name__ == "__main__":
    unittest.main()
