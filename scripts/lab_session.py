#!/usr/bin/env python3
"""Persistent analysis-lab session worker (runs on the Artex-Lab Actions runner).

Drive layout (all paths relative to LAB_DRIVE_REMOTE, default "gdrive:"):
  artex_labs/sessions/<session_id>/input/          sample / input files
  artex_labs/sessions/<session_id>/cmd/<seq>.json   {"seq":N,"command":"...","timeout_s":120}
  artex_labs/sessions/<session_id>/out/<seq>.json   {"seq":N,"exit":0,"stdout":"...","stderr":"...",...}
  artex_labs/sessions/<session_id>/status.json      lifecycle heartbeat
  artex_labs/sessions/<session_id>/stop             stop marker
  artex_labs/sessions/<session_id>/done.json        final marker
  artex_labs/sessions/<session_id>/checkpoint/<id>  checkpoint request markers
  artex_labs/state/<lab>/state-<stamp>.tar.zst.age  encrypted persistent /state
  artex_labs/state/<lab>/latest.txt                 newest state object name

Only stdout/stderr/exit status and /session files flow back. Samples, evidence and
state never go into the public repo or public Actions artifacts.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

MAX_STREAM = 200_000
TERMINAL_MSG = "...[truncated]"
STATE_KEEP = 3


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Session:
    def __init__(self, session_id: str, lab: str, minutes: int):
        self.sid = session_id
        self.lab = lab
        self.minutes = minutes
        self.remote = os.environ.get("LAB_DRIVE_REMOTE", "gdrive:").rstrip("/")
        self.rclone_cfg = os.environ["RCLONE_CONFIG"]
        self.age_key = os.environ["LAB_AGE_KEY"]
        self.age_recipient = os.environ["LAB_AGE_RECIPIENT"]
        self.ghcr_token = os.environ.get("LAB_GHCR_TOKEN", "")
        self.root = Path.cwd()
        self.sess_dir = self.root / "sessions" / session_id
        for sub in ("cmd", "out", "input", "session", "state"):
            (self.sess_dir if sub in ("cmd", "out") else self.root / sub).mkdir(
                parents=True, exist_ok=True
            )
        self.remote_sess = f"{self.remote}/artex_labs/sessions/{session_id}"
        self.remote_state = f"{self.remote}/artex_labs/state/{lab}"
        self.last_seq = 0
        self.started = time.time()
        self.deadline = self.started + max(1, minutes) * 60
        self.container = "lab"
        self.docker_gone = False

    # ---------------------------------------------------------------- helpers
    def rclone(self, *args: str, check: bool = True, capture: bool = True):
        cmd = ["rclone", "--config", self.rclone_cfg, *args]
        res = subprocess.run(cmd, capture_output=capture, text=True)
        if check and res.returncode != 0:
            raise RuntimeError(
                f"rclone {' '.join(args[:2])} failed ({res.returncode}): "
                f"{(res.stderr or '').strip()[:400]}"
            )
        return res

    def sh(self, cmd: list[str], check: bool = True, capture: bool = True):
        res = subprocess.run(cmd, capture_output=capture, text=True)
        if check and res.returncode != 0:
            raise RuntimeError(
                f"{cmd[0]} failed ({res.returncode}): {(res.stderr or '').strip()[:400]}"
            )
        return res

    def write_status(self, state: str, message: str = "") -> None:
        payload = {
            "session_id": self.sid,
            "lab": self.lab,
            "state": state,
            "message": message,
            "updated_at": utcnow(),
        }
        tmp = self.root / "status.json"
        tmp.write_text(json.dumps(payload) + "\n")
        try:
            self.rclone("copyto", str(tmp), f"{self.remote_sess}/status.json", check=False)
        except Exception as exc:  # pragma: no cover - best effort heartbeat
            print(f"[lab] status upload failed: {exc}", file=sys.stderr)

    def remote_exists(self, path: str) -> bool:
        res = self.rclone("lsf", path, "--files-only", check=False)
        return res.returncode == 0 and bool((res.stdout or "").strip())

    # ------------------------------------------------------------------ state
    def restore_state(self) -> None:
        state_dir = self.root / "state"
        local_key = self.age_key
        tmp_dir = self.root / ".restore"
        shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True)
        res = self.rclone(
            "copyto", f"{self.remote_state}/latest.txt", str(tmp_dir / "latest.txt"), check=False
        )
        if res.returncode != 0 or not (tmp_dir / "latest.txt").is_file():
            print("[lab] no prior state; starting fresh", file=sys.stderr)
            return
        name = (tmp_dir / "latest.txt").read_text().strip()
        if not name or "/" in name or "\\" in name or ".." in name:
            print(f"[lab] invalid latest.txt pointer {name!r}; starting fresh", file=sys.stderr)
            return
        obj = tmp_dir / name
        res = self.rclone("copyto", f"{self.remote_state}/{name}", str(obj), check=False)
        if res.returncode != 0 or not obj.is_file():
            print(f"[lab] state object {name} missing; starting fresh", file=sys.stderr)
            return
        enc = tmp_dir / "state.tar.zst"
        arc = tmp_dir / "state.tar.age"
        obj.replace(arc)
        self.sh(["age", "-d", "-i", local_key, "-o", str(enc), str(arc)])
        shutil.rmtree(state_dir, ignore_errors=True)
        state_dir.mkdir(parents=True)
        self.sh(["tar", "-I", "zstd", "-xf", str(enc), "-C", str(state_dir)])
        print(f"[lab] restored state {name}", file=sys.stderr)

    def save_state(self) -> str:
        state_dir = self.root / "state"
        state_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        name = f"state-{stamp}.tar.zst.age"
        tmp = self.root / ".save"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        raw = tmp / "state.tar"
        self.sh(["tar", "-I", "zstd", "-cf", str(raw), "-C", str(state_dir), "."])
        enc = tmp / name
        self.sh(["age", "-r", self.age_recipient, "-o", str(enc), str(raw)])
        self.rclone("copyto", str(enc), f"{self.remote_state}/{name}")
        ptr = tmp / "latest.txt"
        ptr.write_text(name + "\n")
        self.rclone("copyto", str(ptr), f"{self.remote_state}/latest.txt")
        self.prune_state()
        print(f"[lab] saved state {name}", file=sys.stderr)
        return name

    def prune_state(self) -> None:
        res = self.rclone("lsf", self.remote_state, "--files-only", check=False)
        names = sorted(
            n for n in (res.stdout or "").splitlines() if n.startswith("state-") and n.endswith(".age")
        )
        for old in names[:-STATE_KEEP]:
            self.rclone("deletefile", f"{self.remote_state}/{old}", check=False)

    # ----------------------------------------------------------------- inputs
    def sync_inputs(self) -> None:
        inp = self.root / "input"
        inp.mkdir(parents=True, exist_ok=True)
        self.rclone("sync", f"{self.remote_sess}/input", str(inp), check=False)

    # --------------------------------------------------------------- container
    def start_container(self) -> None:
        image = f"ghcr.io/sgpt1906-ui/artex-lab-{self.lab}:latest"
        if self.ghcr_token:
            login = subprocess.run(
                ["docker", "login", "ghcr.io", "-u", os.environ.get("GITHUB_ACTOR", "artex"), "--password-stdin"],
                input=self.ghcr_token,
                text=True,
                capture_output=True,
            )
            if login.returncode != 0:
                raise RuntimeError(f"ghcr login failed: {(login.stderr or '').strip()[:300]}")
        self.sh(["docker", "pull", image])
        self.sh(["docker", "rm", "-f", self.container], check=False)
        args = [
            "docker", "run", "-d", "--name", self.container, "--hostname", "lab",
            "--workdir", "/session",
            "-v", f"{self.root / 'session'}:/session",
            "-v", f"{self.root / 'state'}:/state",
            "-v", f"{self.root / 'input'}:/input:ro",
            "--cap-add", "SYS_PTRACE",
        ]
        if self.lab == "android":
            args += ["--shm-size=2g"]
            if Path("/dev/kvm").exists():
                args += ["--device", "/dev/kvm"]
        args += [image]
        res = self.sh(args)
        cid = (res.stdout or "").strip()
        print(f"[lab] container started {cid[:12]}", file=sys.stderr)

    def container_ready(self) -> bool:
        res = subprocess.run(
            ["docker", "exec", self.container, "/usr/local/bin/lab-ready"],
            capture_output=True, text=True,
        )
        return res.returncode == 0

    def wait_ready(self, timeout_s: int = 180) -> bool:
        end = time.time() + timeout_s
        while time.time() < end:
            if self.container_ready():
                return True
            time.sleep(2)
        return False

    # ---------------------------------------------------------------- commands
    def _truncate(self, text: str) -> str:
        if len(text) > MAX_STREAM:
            return text[:MAX_STREAM] + TERMINAL_MSG
        return text

    def execute(self, command: str, timeout_s: int) -> dict:
        timeout_s = max(1, int(timeout_s))
        env = os.environ.copy()
        env["CMD"] = command
        env["TIMEOUT_S"] = str(timeout_s)
        started = utcnow()
        try:
            proc = subprocess.run(
                [
                    "docker", "exec", "-e", "CMD", "-e", "TIMEOUT_S", self.container,
                    "bash", "-lc", 'timeout --kill-after=5s "${TIMEOUT_S}s" bash -lc "$CMD"',
                ],
                env=env, capture_output=True, text=True, timeout=timeout_s + 30,
            )
            code, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            code = 124
            out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            err = ((exc.stderr or "") if isinstance(exc.stderr, str) else "") + "\n[outer timeout]"
        return {
            "seq": 0,
            "exit": code,
            "stdout": self._truncate(out or ""),
            "stderr": self._truncate(err or ""),
            "started_at": started,
            "finished_at": utcnow(),
        }

    def process_commands(self) -> bool:
        cmd_dir = self.root / "cmd"
        cmd_dir.mkdir(parents=True, exist_ok=True)
        res = self.rclone("lsf", f"{self.remote_sess}/cmd", "--files-only", check=False)
        names = sorted(n for n in (res.stdout or "").splitlines() if n.endswith(".json"))
        pending: list[tuple[int, str]] = []
        for name in names:
            try:
                seq = int(Path(name).stem)
            except ValueError:
                continue
            if seq > self.last_seq:
                pending.append((seq, name))
        for seq, name in sorted(pending):
            local = cmd_dir / name
            r = self.rclone("copyto", f"{self.remote_sess}/cmd/{name}", str(local), check=False)
            if r.returncode != 0 or not local.is_file():
                continue
            try:
                spec = json.loads(local.read_text())
                command = str(spec["command"])
                timeout_s = int(spec.get("timeout_s", 120))
            except Exception as exc:
                payload = {
                    "seq": seq, "exit": 2, "stdout": "",
                    "stderr": f"invalid command JSON: {exc}",
                    "started_at": utcnow(), "finished_at": utcnow(),
                }
            else:
                self.sync_inputs()
                self.write_status("running", f"exec {seq}")
                payload = self.execute(command, timeout_s)
                payload["seq"] = seq
            out_local = cmd_dir / "out.json"
            out_local.write_text(json.dumps(payload))
            self.rclone("copyto", str(out_local), f"{self.remote_sess}/out/{seq:06d}.json")
            self.last_seq = max(self.last_seq, seq)
            self.write_status("ready", f"done exec {seq}")
        return bool(pending)

    def process_checkpoints(self) -> None:
        res = self.rclone("lsf", f"{self.remote_sess}/checkpoint", "--files-only", check=False)
        markers = [m for m in (res.stdout or "").splitlines() if m.strip()]
        if not markers:
            return
        for marker in markers:
            self.rclone("deletefile", f"{self.remote_sess}/checkpoint/{marker}", check=False)
        try:
            self.save_state()
        except Exception as exc:
            print(f"[lab] checkpoint save failed: {exc}", file=sys.stderr)

    def stop_requested(self) -> bool:
        return self.remote_exists(f"{self.remote_sess}/stop")

    # -------------------------------------------------------------------- main
    def run(self) -> int:
        self.write_status("starting", "restoring state")
        try:
            self.restore_state()
        except Exception as exc:
            print(f"[lab] state restore failed: {exc}", file=sys.stderr)
            (self.root / "state").mkdir(exist_ok=True)
        try:
            self.sync_inputs()
            self.start_container()
            ready = self.wait_ready(240)
        except Exception as exc:
            self.write_status("failed", f"startup: {exc}")
            (self.root / "done.json").write_text(
                json.dumps({"state": "failed", "error": str(exc)}) + "\n"
            )
            try:
                self.rclone("copyto", str(self.root / "done.json"), f"{self.remote_sess}/done.json")
            except Exception:
                pass
            return 1
        if not ready:
            self.write_status("failed", "lab container never became ready")
            (self.root / "done.json").write_text(json.dumps({"state": "failed", "error": "not ready"}) + "\n")
            self.rclone("copyto", str(self.root / "done.json"), f"{self.remote_sess}/done.json", check=False)
            return 1
        self.write_status("ready", "lab ready")

        last_state = time.time()
        try:
            while time.time() < self.deadline:
                if self.stop_requested():
                    print("[lab] stop requested", file=sys.stderr)
                    break
                try:
                    self.process_checkpoints()
                    self.process_commands()
                except Exception as exc:
                    print(f"[lab] loop error: {exc}", file=sys.stderr)
                if time.time() - last_state >= 180:
                    try:
                        self.save_state()
                    except Exception as exc:
                        print(f"[lab] periodic state save failed: {exc}", file=sys.stderr)
                    last_state = time.time()
                self.write_status("ready", "polling")
                time.sleep(3)
        finally:
            subprocess.run(["docker", "exec", self.container, "sync"], capture_output=True)
            subprocess.run(["docker", "stop", "-t", "20", self.container], capture_output=True)
            try:
                self.save_state()
            except Exception as exc:
                print(f"[lab] final state save failed: {exc}", file=sys.stderr)
            done = {"state": "done", "exit": 0, "finished_at": utcnow()}
            (self.root / "done.json").write_text(json.dumps(done) + "\n")
            try:
                self.rclone("copyto", str(self.root / "done.json"), f"{self.remote_sess}/done.json")
            except Exception as exc:
                print(f"[lab] done.json upload failed: {exc}", file=sys.stderr)
            self.write_status("done", "session finished")
        return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Persistent analysis-lab session worker")
    ap.add_argument("--session-id", required=True)
    ap.add_argument("--lab", required=True, choices=["static", "android", "windows"])
    ap.add_argument("--minutes", type=int, default=330)
    args = ap.parse_args(argv)
    # validate uuid but keep caller canonical form
    uuid.UUID(args.session_id)
    return Session(args.session_id, args.lab, args.minutes).run()


if __name__ == "__main__":
    raise SystemExit(main())
