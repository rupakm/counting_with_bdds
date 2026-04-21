"""Atomic checkpoint persistence for long-running composes.

A checkpoint captures enough state to resume after a crash or reboot:

  * ``done`` — set of task keys already processed
  * ``partial`` — running sum contributed by the done tasks
  * ``meta`` — arbitrary JSON-ish dict (rows/cols/method/etc.) used to
    detect stale checkpoints that belong to a different run.

Writes go to ``<path>.tmp`` first, then ``os.replace`` swaps it into
place atomically on POSIX, so an interrupted save never corrupts the
last good checkpoint.
"""
from __future__ import annotations

import os
import pickle
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Checkpoint:
    done: set
    partial: int
    meta: dict


def save_checkpoint(path: str, done: set, partial: int, meta: dict) -> None:
    tmp = path + ".tmp"
    payload = {"done": set(done), "partial": int(partial), "meta": dict(meta)}
    with open(tmp, "wb") as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(tmp, path)
    except OSError:
        # Leave the old checkpoint intact; clean up tmp if it exists.
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_checkpoint(path: str) -> Checkpoint | None:
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        p: dict[str, Any] = pickle.load(f)
    return Checkpoint(done=p["done"], partial=p["partial"], meta=p["meta"])
