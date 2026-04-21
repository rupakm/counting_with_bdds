"""Smoke-level integration tests for the resumable 8x8 driver.

We exercise the driver on 6x6 (which finishes in seconds and has a
known answer of 9862) through two paths:

  (a) fresh run writing a checkpoint,
  (b) resume-from-complete-checkpoint skipping all tasks.

The goal here is not to re-validate the algorithm (compose_v6 tests do
that) but to guard the CLI surface and make sure checkpointing survives
a full subprocess round-trip.
"""
from __future__ import annotations

import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
DRIVER = os.path.join(REPO_ROOT, "scripts", "run_8x8_resumable.py")


def _run(tmp_path, extra_args):
    ckpt = tmp_path / "ck.pkl"
    args = [
        sys.executable,
        "-u",
        DRIVER,
        "--rows",
        "6",
        "--cols",
        "6",
        "--workers",
        "2",
        "--checkpoint",
        str(ckpt),
        *extra_args,
    ]
    env = dict(os.environ)
    env["PYTHONPATH"] = REPO_ROOT
    proc = subprocess.run(
        args, capture_output=True, text=True, env=env, cwd=REPO_ROOT
    )
    return proc, ckpt


def test_driver_6x6_fresh_run_emits_ok(tmp_path):
    proc, ckpt = _run(tmp_path, [])
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "9,862" in proc.stdout
    assert "OK:" in proc.stdout
    assert os.path.exists(ckpt)


def test_driver_6x6_resume_from_completed_checkpoint(tmp_path):
    proc1, ckpt = _run(tmp_path, [])
    assert proc1.returncode == 0, proc1.stderr + proc1.stdout

    proc2, _ = _run(tmp_path, [])
    assert proc2.returncode == 0, proc2.stderr + proc2.stdout
    assert "resuming from checkpoint" in proc2.stdout
    assert "9,862" in proc2.stdout
