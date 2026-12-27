"""Offline protocol regressions. Every write goes to a disposable repository."""
from collections import Counter
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/rs-handoff/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "scripts"))
import generate_snapshot as g
import install_skills
import manage_work_state as m
import publish_onetool
import snapshot_protocol as protocol
import work_state_lib as w


class HandoffTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "接手 repo"
        self.root.mkdir()
        self.state = self.root / w.DEFAULT_STATE_PATH
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        self.git("init", "-q")
        (self.root / ".gitignore").write_text("/project/\n")
        self.doc = self.root / "a file.txt"
        self.doc.write_text("000\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.prefix = []
        self.i = 0
        self.manifest = json.dumps({"code": [self.doc.name]})

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=Offline", "-c", "user.email=test@example.invalid",
                               *args], cwd=self.root, check=True, capture_output=True)

    def start(self, *args, scripts=SCRIPTS):
        return subprocess.Popen([sys.executable, "-B", str(scripts / "manage_work_state.py"),
                                 *self.prefix, *map(str, args)], cwd=self.root, env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")

    def cli(self, *args, error=None, scripts=SCRIPTS):
        p = self.start(*args, scripts=scripts)
        stdout, stderr = p.communicate(timeout=40)
        if error:
            self.assertNotEqual(p.returncode, 0, stdout)
            self.assertIn(error, stderr + stdout)
            return stdout
        self.assertEqual(p.returncode, 0, stderr)
        return json.loads(stdout)

    def init(self):
        self.cli("init", "--stage", "design", "--owner", "A", "--next-action", "implement",
                 "--work-id", "job", "--manifest", self.manifest)

    def snapshot(self, *args):
        self.i += 1
        params = g.parser().parse_args([
            *map(str, self.prefix), "--task", "T", "--timestamp", str(self.i),
            "--blocker", w.MISSING, "--needs-confirmation", w.MISSING,
            "--goal", "fix", "--next-step", "implement", "--next-file", self.doc.name,
            "--validation", "verify result", "--done-when", "expected output", *args,
        ])
        return g.write_snapshot(params, self.root)

    def test_isolated_install_and_staging(self):
        self.prefix = ["--personal-root", self.base / "personal"]
        self.init()
        path = self.snapshot()
        self.assertFalse(self.state.exists())
        self.assertTrue(path.is_relative_to(self.base / "personal"))
        for name in ["installed", "staged"]:
            dest = self.base / name / "skills"
            if name == "installed":
                skill = next(s for s in install_skills.discover_skills(ROOT) if s.name == "rs-handoff")
                install_skills.install_skills([skill], dest, False)
            else:
                publish_onetool.stage_skill("rs-handoff", dest, None)
            scripts = dest / "rs-handoff/scripts"
            view = self.cli("inspect", path, "--section", "9", "--changes-since", "HEAD", scripts=scripts)
            self.assertEqual(view["committed_changes_in_manifest"], [])
            self.assertIn("verify result", view["body"])
            self.assertEqual(view["facts"]["next_file"], [self.doc.name])
            data = self.cli("continue", path, "--claimed-by", "A", scripts=scripts)
            self.assertEqual(data["state"]["validation"], "verify result")

    def test_parallel_claim_transfer_and_close(self):
        self.init()
        snap = self.snapshot()
        processes = [self.start("continue", snap, "--claimed-by", actor) for actor in "AB"]
        results = [p.communicate(timeout=30) for p in processes]
        self.assertEqual(sorted(p.returncode for p in processes), [0, 1], results)
        loser = next(i for i, p in enumerate(processes) if p.returncode)
        self.assertIn("state conflict", results[loser][1])
        who, other = "AB"[1-loser], "AB"[loser]
        old = self.state.read_bytes()
        self.cli("continue", snap, "--claimed-by", who)
        self.assertEqual(old, self.state.read_bytes())
        self.cli("finish", snap, "--claimed-by", other, "--verified", "ok", error="already claimed")
        self.cli("transfer", "--claimed-by", who, "--to", other)
        self.cli("continue", snap, "--claimed-by", other, error="revision changed")
        new = self.snapshot()
        self.cli("finish", new, "--claimed-by", other, error="--verified")
        closed = self.cli("finish", new, "--claimed-by", other, "--verified", "test passed")
        self.assertEqual(closed["state"]["closed_by"], other)
        self.cli("continue", new, "--claimed-by", other, error="已结束")
        self.cli("init", "--stage", "design", "--owner", "A", "--next-action", "fix",
                 "--work-id", "job", "--manifest", self.manifest, error="refusing to overwrite")

    def test_evidence_and_revision(self):
        self.init()
        s = self.snapshot()
        self.assertTrue(protocol.check(self.root, s)["fresh"])
        self.doc.write_text("111\n")
        self.assertFalse(protocol.check(self.root, s)["fresh"])
        stale = self.snapshot()
        self.cli("continue", stale, "--claimed-by", "A", error="stale live")
        self.cli("refresh", "--claimed-by", "A", "--note", "reviewed")
        s = self.snapshot()
        self.doc.write_text("222\n")
        self.assertFalse(protocol.check(self.root, s)["fresh"])
        self.git("add", ".")
        staged = self.snapshot()
        self.doc.write_text("333\n")
        self.git("add", ".")
        self.assertFalse(protocol.check(self.root, staged)["fresh"])
        self.git("commit", "-qm", "different")
        clean = self.snapshot()
        self.git("commit", "--allow-empty", "-qm", "new head")
        self.assertFalse(protocol.check(self.root, clean)["fresh"])
        new = self.root / "新文件.txt"
        new.write_text("abc")
        s = self.snapshot()
        new.write_text("xyz")
        self.assertFalse(protocol.check(self.root, s)["fresh"])
        self.cli("refresh", "--claimed-by", "A")
        s = self.snapshot()
        live = w.load_current_work_state(self.root).data
        live["next_action"] = "accept"
        w.write_current_work_state(self.state, live)
        self.cli("continue", s, "--claimed-by", "A", error="revision changed")
        self.assertEqual(w.load_current_work_state(self.root).data["next_action"], "accept")

    def test_missing_and_changed_snapshot(self):
        self.init()
        s = self.snapshot()
        previous = self.state.read_bytes()
        self.i -= 1
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.snapshot()
        s.write_text(s.read_text(encoding="utf-8").replace("verify result", "changed"), encoding="utf-8")
        self.cli("continue", s, "--claimed-by", "A", error="snapshot fields or body changed")
        self.assertEqual(self.state.read_bytes(), previous)
        with patch.object(protocol, "workspace", side_effect=AssertionError):
            self.assertEqual(protocol.check(self.root, self.base / "absent")["status"], "missing_snapshot")
        self.assertEqual(protocol.check(self.root, s)["status"], "malformed_snapshot")
        self.assertEqual(protocol.check(self.base, self.snapshot())["status"], "unavailable")

    def test_decision_information(self):
        ev = g.collect_evidence(self.root)
        parser = g.parser()
        observed = set()
        routes = Counter()
        sample = self.base / "rendered.md"
        for bits in itertools.product("01", repeat=8):
            values = [w.MISSING if bit == "0" else "wait" for bit in bits[:2]] + list(bits[2:])
            args = parser.parse_args([item for flag, value in zip(
                ["--blocker", "--needs-confirmation", "--next-file", "--validation",
                 "--done-when", "--why", "--risk", "--unfinished"], values) for item in (flag, value)])
            sample.write_text(g.render(args, ev, [], {}), encoding="utf-8")
            q, body = protocol.read_snapshot(sample)
            record = q["manual_fields"]
            observed.add(json.dumps(record, sort_keys=True))
            self.assertIn("阻塞：" + record["blocker"], body)
            self.assertIn("需要用户确认：" + record["needs_confirmation"], body)
            self.assertIn("触达文件：" + record["next_file"][0], body)
            self.assertIn("验证命令：" + record["validation"], body)
            expected = [flag for flag, bit in zip(("blocker", "needs_confirmation"), bits) if bit == "1"]
            reasons = protocol.holds(q)
            self.assertEqual(reasons, expected)
            route = reasons[0] if reasons else record["next_file"][0] + record["validation"]
            routes[route] += 1
        self.assertEqual(len(observed), 256)
        self.assertEqual(routes, {"blocker": 128, "needs_confirmation": 64,
                                  "00": 16, "01": 16, "10": 16, "11": 16})
        for value in ("false", False):
            with self.assertRaises(SystemExit):
                m.validate_live_state(dict(work_id="T", active=value, status="active"), "input")
        with self.assertRaisesRegex(SystemExit, "context manifest"):
            m.validate_live_state(dict(work_id="T", next_action="fix", status="active",
                                       context_manifest_present=True, context_manifest={"code": []}), "input")

    def test_holds_and_approval(self):
        self.init()
        contract = json.dumps({"actions": ["echo action"], "validation": ["echo ok"]})
        for name in ("--blocker", "--needs-confirmation"):
            s = self.snapshot(name, "wait", "--execution-contract", contract)
            result = self.cli("continue", s, "--claimed-by", "A")
            self.assertTrue(result["holds"])
            self.cli("execute", s, "--claimed-by", "A", "--execution-contract", contract, error="blocked")
            self.cli("finish", s, "--claimed-by", "A", "--verified", "ok", error="resolve")
        self.assertEqual(set(protocol.holds({})), {"blocker", "needs_confirmation"})
        s = self.snapshot("--execution-contract", contract)
        self.cli("execute", s, "--claimed-by", "A", error="--approve")
        self.cli("execute", s, "--claimed-by", "A", "--execution-contract",
                 '{"actions":["echo missing"]}', error="independent validation")
        view = self.cli("inspect", s, "--section", "all")
        result = self.cli("execute", s, "--claimed-by", "A", "--approve", view["snapshot_digest"])
        self.assertTrue(result["success"])
        self.assertEqual(result["state"]["status"], "finished")
        self.assertEqual(result["execution"]["attempts"][0]["validation"][0]["returncode"], 0)

    def test_execution_failure_and_recovery(self):
        self.init()
        contract = json.dumps({"actions": ["exit 4", "echo unreachable"], "validation": ["echo unused"],
                               "rollback": ["exit 5"], "retry": 1})
        s = self.snapshot()
        self.cli("continue", s, "--claimed-by", "A")
        cmd = ("execute", s, "--claimed-by", "A", "--execution-contract", contract)
        self.cli(*cmd, error="--retry-safe")
        result = json.loads(self.cli(*cmd, "--retry-safe", error='"success": false'))
        self.assertEqual(result["state"]["status"], "failed")
        self.assertEqual(result["execution"]["rollback"][0]["returncode"], 5)
        self.assertEqual(len(result["execution"]["attempts"]), 2)
        for attempt in result["execution"]["attempts"]:
            self.assertEqual(len(attempt["actions"]), 1)
            self.assertFalse(attempt["validation"])
        self.cli("finish", s, "--claimed-by", "A", "--verified", "ok", error="recover")
        self.cli("recover", "--claimed-by", "A", "--reviewed", "rollback checked")
        self.cli("continue", s, "--claimed-by", "A", error="revision changed")
        next_snapshot = self.snapshot()
        self.cli("finish", next_snapshot, "--claimed-by", "A", "--verified", "manual recovery verified")

    def test_timeout_and_unavailable_shell(self):
        for exc in [subprocess.TimeoutExpired("test", 1), FileNotFoundError("no shell")]:
            with patch.object(subprocess, "run", side_effect=exc):
                step = m._contract_command(self.root, "test")
                self.assertFalse(step["ok"])
                self.assertIsNone(step["returncode"])

    def test_route_and_required_file(self):
        self.init()
        for description in ("验收修复结果", "继续实现已批准的设计", "根据分析进行修复", "交接验收结果"):
            self.assertEqual(w.recommended_phase(description, "implement"), "unknown")
        self.cli("refresh", "--claimed-by", "A", "--next-action", "验收修复结果")
        s = self.snapshot()
        self.assertIn("ambiguous_route", self.cli("inspect", s)["holds"])
        self.cli("refresh", "--claimed-by", "A", "--next-action", "fix", "--manifest",
                 json.dumps({"code": ["absent.txt"]}))
        s = self.snapshot()
        self.cli("continue", s, "--claimed-by", "A")
        self.cli("execute", s, "--claimed-by", "A", "--execution-contract",
                 '{"actions":["echo ok"],"validation":["echo verify"]}', error="unavailable required")

    def test_legacy_archives_and_cli(self):
        for s in (ROOT / "reports/handoff-quality-evidence").glob("*.md"):
            view = self.cli("inspect", s)
            self.assertEqual(view["schema_version"], 1)
            self.assertTrue(view["preview_only"])
        s = self.snapshot()
        checker = ROOT / "scripts/check_snapshot_freshness.py"
        p = subprocess.run([sys.executable, "-B", str(checker), str(s), "--root", str(self.root)],
                           env=self.env, cwd=self.root, capture_output=True, encoding="utf-8", check=True)
        self.assertTrue(json.loads(p.stdout)["fresh"])
        self.cli("continue", s, "--claimed-by", "A", error="非活动状态")

    def test_standalone_snapshot_and_prompt_budget(self):
        sys.path.insert(0, str(ROOT / "runners"))
        self.addCleanup(sys.path.remove, str(ROOT / "runners"))
        import _runner

        task = ROOT / "tasks/task-001"
        note = (task / "handoff.md").read_text(encoding="utf-8").strip()
        prompt, snapshot, _, _ = _runner.build_prompt(task, self.root, self.base / "archive", "rs_handoff")
        self.assertEqual(prompt.count(note), 1)
        self.assertNotIn(json.dumps(note, ensure_ascii=False), prompt)
        with patch.object(g, "workspace", side_effect=AssertionError):
            classic = self.snapshot()
        for path in (snapshot, classic):
            self.assertEqual(protocol.quality_block(path)["schema_version"], 1)
            self.assertTrue(protocol.check(self.root, path)["fresh"])
        strong = self.snapshot("--v2")
        self.assertEqual(protocol.quality_block(strong)["schema_version"], 2)
        view = self.cli("inspect", strong)
        self.assertFalse(view["state"]["present"])
        self.assertNotIn("ambiguous_route", view["holds"])
        self.assertTrue(protocol.check(self.root, strong)["fresh"])
        self.assertFalse(self.state.exists())

    def test_scope_aliases(self):
        records = [g.record_from_data({"agent": name, "write_scope": [scope]}, Path("record.json"))
                   for name, scope in [("A", "src/"), ("B", "./src/a.py"),
                                       ("C", "src\\a.py"), ("D", "src2/a.py")]]
        self.assertEqual(g.overlapping_scopes(records), ["src/a.py：A, B, C"])

    def test_blind_runner_separates_test_and_agent_outcomes(self):
        import run_continuation_blind_packets as blind

        task = self.base / "task-001"
        initial = task / "initial-repo"
        initial.mkdir(parents=True)
        (initial / "file.txt").write_text("old\n")
        (task / "task.md").write_text("repair")
        packet = {"task": task.name, "packet_id": "p", "snapshot": "task.md", "upstream_task": "task.md"}

        def fake_agent(command, cwd, env):
            (cwd / "file.txt").write_text("new\n")
            (cwd / "added.txt").write_text("new file\n")
            Path(env["RS_CONTINUATION_METRICS"]).write_text(
                json.dumps({"continued_from_snapshot": True, "validation_passed": True}))
            return subprocess.CompletedProcess(command, 1, "interrupted")

        real_run = blind.run

        def test_only(command, cwd, env=None):
            if command[0] == "bash":
                return subprocess.CompletedProcess(command, 0, "test ok")
            return real_run(command, cwd, env)

        with patch.object(blind, "run_shell", fake_agent), patch.object(blind, "run", test_only):
            result = blind.run_packet(packet, task, self.base, "fake", self.base, False)
        self.assertTrue(result["passed"])
        self.assertFalse(result["continuation_success"])
        diff = (self.base / "runs/p/diff.patch").read_text()
        self.assertIn("file.txt", diff)
        self.assertIn("added.txt", diff)
        self.assertNotIn("continuation-metrics.json", diff)


if __name__ == "__main__":
    unittest.main()
