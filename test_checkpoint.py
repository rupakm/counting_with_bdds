"""Tests for compose checkpoint persistence."""
from __future__ import annotations

import os

import pytest

from checkpoint import load_checkpoint, save_checkpoint


def test_load_missing_returns_none(tmp_path):
    path = tmp_path / "none.pkl"
    assert load_checkpoint(str(path)) is None


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "ckpt.pkl"
    done = {(1, 2, 3), (4, 5, 6)}
    partial = 12345
    meta = {"rows": 8, "cols": 8, "method": "v6"}
    save_checkpoint(str(path), done, partial, meta)
    got = load_checkpoint(str(path))
    assert got is not None
    assert got.done == done
    assert got.partial == partial
    assert got.meta == meta


def test_save_overwrites_previous(tmp_path):
    path = tmp_path / "ckpt.pkl"
    save_checkpoint(str(path), {(1,)}, 1, {})
    save_checkpoint(str(path), {(1,), (2,)}, 42, {"v": 2})
    got = load_checkpoint(str(path))
    assert got.done == {(1,), (2,)}
    assert got.partial == 42
    assert got.meta == {"v": 2}


def test_save_is_atomic_no_tmp_leftover(tmp_path):
    path = tmp_path / "ckpt.pkl"
    save_checkpoint(str(path), {(7,)}, 99, {})
    entries = os.listdir(tmp_path)
    assert entries == ["ckpt.pkl"], f"unexpected files: {entries}"


def test_save_does_not_corrupt_on_interrupt(tmp_path, monkeypatch):
    """If rename step is interrupted, the prior checkpoint survives intact."""
    import checkpoint as ckpt_mod

    path = tmp_path / "ckpt.pkl"
    save_checkpoint(str(path), {(1,)}, 100, {"gen": 1})

    orig_replace = os.replace

    def failing_replace(src, dst):
        raise OSError("simulated crash during rename")

    monkeypatch.setattr(ckpt_mod.os, "replace", failing_replace)
    with pytest.raises(OSError):
        save_checkpoint(str(path), {(1,), (2,)}, 200, {"gen": 2})

    monkeypatch.setattr(ckpt_mod.os, "replace", orig_replace)
    got = load_checkpoint(str(path))
    assert got.partial == 100
    assert got.meta == {"gen": 1}
