#!/usr/bin/env python3
"""Offline unit tests for lab_session.py (no docker, no network, no rclone)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_session  # noqa: E402


class FakeResult:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class SessionTests(unittest.TestCase):
    def make_session(self, tmp: str) -> lab_session.Session:
        env = {
            "RCLONE_CONFIG": "/tmp/fake-rclone.conf",
            "LAB_AGE_KEY": "/tmp/fake-age.key",
            "LAB_AGE_RECIPIENT": "age1mock",
            "LAB_DRIVE_REMOTE": "drive:",
        }
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        oldcwd = os.getcwd()
        os.chdir(tmp)
        try:
            return lab_session.Session("11111111-1111-4111-8111-111111111111", "static", 5)
        finally:
            os.chdir(oldcwd)
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = self.make_session(tmp)
            out = s._truncate("a" * (lab_session.MAX_STREAM + 50))
            self.assertTrue(out.endswith(lab_session.TERMINAL_MSG))
            self.assertEqual(len(out), lab_session.MAX_STREAM + len(lab_session.TERMINAL_MSG))

    def test_fresh_state_when_no_latest(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = self.make_session(tmp)
            calls = []

            def fake_rclone(*args, check=True, capture=True):
                calls.append(args)
                if args[0] == "copyto" and args[2].endswith("latest.txt"):
                    return FakeResult(returncode=3, stderr="object not found")
                return FakeResult()

            s.rclone = fake_rclone
            s.restore_state()
            self.assertTrue((Path(tmp) / "state").is_dir())
            self.assertEqual(calls[0][0], "copyto")

    def test_commands_processed_in_order_and_outputs_uploaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = self.make_session(tmp)
            remote = {}
            cmds = {
                "000002.json": {"seq": 2, "command": "echo two", "timeout_s": 10},
                "000001.json": {"seq": 1, "command": "echo one", "timeout_s": 10},
            }

            def fake_rclone(*args, check=True, capture=True):
                cmd = args[0]
                if cmd == "lsf":
                    return FakeResult(stdout="\n".join(sorted(cmds)) + "\n")
                if cmd == "copyto":
                    src, dst = args[1], args[2]
                    if "/out/" in dst:
                        remote[dst.rsplit("/", 1)[1]] = Path(src).read_text()
                    elif "/cmd/" in src and src.endswith(".json"):
                        name = src.rsplit("/", 1)[1]
                        Path(dst).write_text(json.dumps(cmds[name]))
                    return FakeResult()
                if cmd == "sync":
                    return FakeResult()
                return FakeResult()

            s.rclone = fake_rclone
            s.execute = lambda command, timeout_s: {
                "seq": 0, "exit": 0, "stdout": command, "stderr": "",
                "started_at": "t0", "finished_at": "t1",
            }
            s.write_status = lambda *a, **k: None
            self.assertTrue(s.process_commands())
            self.assertEqual(list(remote.keys()), ["000001.json", "000002.json"])
            self.assertEqual(json.loads(remote["000001.json"])["stdout"], "echo one")
            self.assertEqual(json.loads(remote["000002.json"])["stdout"], "echo two")
            self.assertEqual(s.last_seq, 2)

    def test_checkpoint_markers_trigger_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = self.make_session(tmp)
            calls = []

            def fake_rclone(*args, check=True, capture=True):
                calls.append(args)
                if args[0] == "lsf":
                    return FakeResult(stdout="marker-1\n")
                return FakeResult()

            s.rclone = fake_rclone
            saved = []
            s.save_state = lambda: saved.append(1) or 'x'
            s.process_checkpoints()
            self.assertEqual(saved, [1])
            self.assertTrue(any(a[0] == "deletefile" for a in calls))


if __name__ == "__main__":
    unittest.main()
