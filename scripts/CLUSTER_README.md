# Running the 8x8 compose on a different server

## What to copy

`rsync`/`scp` the repo root (everything except `.git/`, `.venv/`,
`__pycache__/`, and `_cache/` if you want to rebuild). Concretely:

```
rsync -av --exclude='.git' --exclude='.venv' --exclude='.venv-cluster' \
         --exclude='__pycache__' --exclude='_cache' \
         ./ user@cluster:~/knightstour/
```

If you already have the 400 MB half-aggregation pickle locally, copy it
too — it saves ~28 min of rebuild on first run:

```
rsync -av _cache/half_lower_8x8.pkl user@cluster:~/knightstour/_cache/
```

## Launching

On the server:

```
cd ~/knightstour
./scripts/run_8x8_cluster.sh --workers 16
```

First invocation creates `.venv-cluster/`, `pip install`s
`graphillion==2.1`, then runs the compose with checkpointing. Progress
is tee'd to `scripts/run_8x8_cluster_log.txt`.

## Resume after crash / reboot / kill

Just run the same command again:

```
./scripts/run_8x8_cluster.sh --workers 16
```

The driver reads `_cache/ckpt_8x8.pkl`, restores `(done_profiles,
partial_sum)`, and only dispatches the profiles that weren't completed.
Checkpoints flush every 60 s, so worst-case loss from an abrupt kill
is about a minute of compute.

## Running under nohup / systemd / tmux

```
nohup ./scripts/run_8x8_cluster.sh --workers 16 > /dev/null 2>&1 &
```

or a simple systemd unit:

```ini
[Service]
ExecStart=/home/user/knightstour/scripts/run_8x8_cluster.sh --workers 16
WorkingDirectory=/home/user/knightstour
Restart=on-failure
User=user
```

Because the script is idempotent, systemd's `Restart=on-failure` and
the checkpoint combine to survive crashes automatically.

## Watching progress

```
tail -f scripts/run_8x8_cluster_log.txt
```

Expected lines look like:

```
  resuming from checkpoint: done=203,147/716,176 partial=4,107,891,233,...
  compose over 513,029 prof_L tasks (of 716,176), workers=16
    [1,024/513,029] (0.2%) elapsed=83s eta=41543s partial=...
```

## Success signal

The driver exits 0 and prints:

```
  count = 13,267,364,410,532
  OK: matches expected = 13,267,364,410,532
```

on success, or returns 1 with a `FAIL:` line on mismatch.

## Manual cache rebuild

If you don't copy the cache and want to keep the 28-min rebuild
separate from the compose run, preload it with:

```
./.venv-cluster/bin/python - <<'PY'
import sys; sys.path.insert(0, '.')
from cache_half import get_lower_counter
get_lower_counter(8, 8)
PY
```

Then launch the main script.

## Environment knobs

| var            | default                                   |
|----------------|-------------------------------------------|
| `PYTHON`       | `python3` (seeds the venv)                |
| `WORKERS`      | unset (uses `os.cpu_count()`)             |
| `CKPT_PATH`    | `_cache/ckpt_8x8.pkl`                     |
| `LOG_PATH`     | `scripts/run_8x8_cluster_log.txt`         |

All can be overridden with shell env vars, e.g.
`CKPT_PATH=/scratch/ckpt.pkl WORKERS=32 ./scripts/run_8x8_cluster.sh`.
