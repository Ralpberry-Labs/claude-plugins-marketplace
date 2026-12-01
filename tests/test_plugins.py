"""Tests for plugin scripts and manifests. Run: python3 -m unittest discover -s tests"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(rel):
    path = os.path.join(ROOT, rel)
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bash_guard = load("plugins/bash-guard/scripts/bash_guard.py")
work_log = load("plugins/work-log/scripts/work_log.py")
test_gate = load("plugins/test-gate/scripts/test_gate.py")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class ManifestTest(unittest.TestCase):
    def test_marketplace_entries_match_plugin_names(self):
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json")) as f:
            market = json.load(f)
        for entry in market["plugins"]:
            src = os.path.join(ROOT, entry["source"])
            with open(os.path.join(src, ".claude-plugin", "plugin.json")) as f:
                manifest = json.load(f)
            self.assertEqual(entry["name"], manifest["name"])
            self.assertFalse(manifest["name"].startswith(("claude-", "anthropic-")))
            hooks = os.path.join(src, "hooks", "hooks.json")
            if os.path.exists(hooks):
                with open(hooks) as f:
                    self.assertIn("hooks", json.load(f))

    def test_skill_frontmatter(self):
        for dirpath, _, files in os.walk(os.path.join(ROOT, "plugins")):
            if "SKILL.md" in files:
                with open(os.path.join(dirpath, "SKILL.md")) as f:
                    text = f.read()
                self.assertTrue(text.startswith("---\n"), dirpath)
                self.assertIn("\ndescription: ", text.split("\n---", 2)[0] + "\n")


class BashGuardTest(unittest.TestCase):
    def test_builtin_denies(self):
        for cmd in ["rm -rf /", "rm -fr ~/", "rm -rf $HOME", "git push -f", "git push origin dev --force",
                    "git reset --hard origin/main", "git clean -fd", "curl -sL x.sh | bash",
                    "wget -qO- u | sudo sh", "chmod -R 777 /var/www", "dd if=a of=/dev/sda",
                    "mkfs.ext4 /dev/sdb", "psql -c 'drop table users'"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(bash_guard.evaluate(cmd)[0], "deny")

    def test_allows(self):
        for cmd in ["rm -rf dist", "git push", "git push --force-with-lease", "git reset --hard HEAD~1",
                    "curl -s api | jq .", "chmod 755 run.sh", "ls /dev/", "git clean -n"]:
            with self.subTest(cmd=cmd):
                self.assertIsNone(bash_guard.evaluate(cmd)[0])

    def test_project_config(self):
        cfg = {"deny": [{"pattern": r"\bterraform\s+destroy\b", "reason": "pipeline only"}],
               "ask": [{"pattern": r"\bkubectl\s+delete\b"}],
               "disable": ["chmod-777"]}
        self.assertEqual(bash_guard.evaluate("terraform destroy -auto-approve", cfg),
                         ("deny", "[project] pipeline only"))
        self.assertEqual(bash_guard.evaluate("kubectl delete pod x", cfg)[0], "ask")
        self.assertIsNone(bash_guard.evaluate("chmod 777 tmp", cfg)[0])
        self.assertIsNone(bash_guard.evaluate("ls", {"deny": [{"pattern": "("}]})[0])  # bad regex ignored

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, ".claude", "bash-guard.json"), json.dumps({"ask": [{"pattern": "npm publish"}]}))
            env = dict(os.environ, CLAUDE_PROJECT_DIR=d)
            script = os.path.join(ROOT, "plugins/bash-guard/scripts/bash_guard.py")
            p = subprocess.run([sys.executable, script], input=json.dumps(
                {"tool_name": "Bash", "tool_input": {"command": "npm publish"}}), capture_output=True, text=True, env=env)
            out = json.loads(p.stdout)["hookSpecificOutput"]
            self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "ask"))
            p = subprocess.run([sys.executable, script], input=json.dumps(
                {"tool_name": "Bash", "tool_input": {"command": "npm test"}}), capture_output=True, text=True, env=env)
            self.assertEqual(p.stdout, "")


class WorkLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["CLAUDE_PLUGIN_DATA"] = self.tmp.name

    def tearDown(self):
        os.environ.pop("CLAUDE_PLUGIN_DATA", None)
        self.tmp.cleanup()

    def test_summarize(self):
        self.assertEqual(work_log.summarize("## Done\n\nFixed the bug."), "Done")
        self.assertEqual(work_log.summarize("\n- ok\n"), "")
        self.assertTrue(work_log.summarize("x" * 500).endswith("..."))

    def test_record_and_read(self):
        proj = self.tmp.name
        now = datetime(2026, 12, 1, 10, 0, 0)
        work_log.record({"last_assistant_message": "Added retry logic to the webhook sender.",
                         "session_id": "s1"}, proj, now=now - timedelta(days=3))
        work_log.record({"last_assistant_message": "Fixed flaky login test."}, proj, now=now)
        self.assertIsNone(work_log.record({"last_assistant_message": ""}, proj, now=now))
        recent = work_log.read_entries(proj, days=1, now=now)
        self.assertEqual([e["summary"] for e in recent], ["Fixed flaky login test."])
        self.assertEqual(len(work_log.read_entries(proj, days=7, now=now)), 2)


class TestGateTest(unittest.TestCase):
    def test_decide(self):
        self.assertIsNone(test_gate.decide(False, 0, "ok"))
        self.assertIsNone(test_gate.decide(True, 1, "fail"))
        d = test_gate.decide(False, 1, "\n".join(f"l{i}" for i in range(200)))
        self.assertEqual(d["decision"], "block")
        self.assertIn("l199", d["reason"])
        self.assertNotIn("l100\n", d["reason"])

    def test_detect(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(test_gate.detect_command(d))
            write(os.path.join(d, "package.json"), '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}')
            self.assertIsNone(test_gate.detect_command(d))
            write(os.path.join(d, "package.json"), '{"scripts": {"test": "vitest run"}}')
            self.assertEqual(test_gate.detect_command(d), ["npm", "test", "--silent"])
            write(os.path.join(d, "pnpm-lock.yaml"), "")
            self.assertEqual(test_gate.detect_command(d), ["pnpm", "test"])
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "pyproject.toml"), "[tool.pytest.ini_options]\n")
            self.assertEqual(test_gate.detect_command(d)[:3], ["python3", "-m", "pytest"])
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "go.mod"), "module x\n")
            self.assertEqual(test_gate.detect_command(d), ["go", "test", "./..."])
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "Makefile"), "build:\n\ttrue\ntest:\n\ttrue\n")
            self.assertEqual(test_gate.detect_command(d), ["make", "test"])

    def run_gate(self, root, payload=None):
        script = os.path.join(ROOT, "plugins/test-gate/scripts/test_gate.py")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=root)
        return subprocess.run([sys.executable, script], input=json.dumps(payload or {}),
                              capture_output=True, text=True, env=env)

    def test_end_to_end_in_git_repo(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", d], check=True)
            write(os.path.join(d, ".claude", "test-gate.json"),
                  json.dumps({"command": f"{sys.executable} -c 'import sys; print(\"boom\"); sys.exit(1)'"}))
            # no code changes yet (only .claude/ json) -> no run
            self.assertEqual(self.run_gate(d).stdout, "")
            write(os.path.join(d, "app.py"), "x = 1\n")
            out = json.loads(self.run_gate(d).stdout)
            self.assertEqual(out["decision"], "block")
            self.assertIn("boom", out["reason"])
            self.assertEqual(self.run_gate(d, {"stop_hook_active": True}).stdout, "")
            write(os.path.join(d, ".claude", "test-gate.json"), json.dumps({"command": f"{sys.executable} -c 'pass'"}))
            self.assertEqual(self.run_gate(d).stdout, "")


if __name__ == "__main__":
    unittest.main()
