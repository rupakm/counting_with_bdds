#!/usr/bin/env bash
# Portable entrypoint for running the 8x8 closed knight's-tour count on a
# fresh server.
#
# Idempotent: re-run after a crash / reboot and the compose picks up from
# the last checkpoint. The venv, cache, and checkpoint all live under the
# repo root so the whole thing is self-contained — you can rsync the
# directory to another machine and it just works.
#
# Usage:
#     scripts/run_8x8_cluster.sh [--workers N] [--rows R --cols C]
#
# Environment overrides:
#     PYTHON       python binary to seed the venv (default: python3)
#     CKPT_PATH    checkpoint file (default: _cache/ckpt_{R}x{C}.pkl)
#     LOG_PATH     log file (default: scripts/run_{R}x{C}_cluster_log.txt)
#     WORKERS      default worker count if --workers not passed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

ROWS=8
COLS=8
WORKERS="${WORKERS:-}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --rows) ROWS="$2"; shift 2 ;;
        --cols) COLS="$2"; shift 2 ;;
        --workers) WORKERS="$2"; shift 2 ;;
        -h|--help)
            sed -n '2,20p' "$0"; exit 0 ;;
        *)
            echo "unknown arg: $1" >&2; exit 2 ;;
    esac
done

PYTHON="${PYTHON:-python3}"
VENV_DIR="${REPO_ROOT}/.venv-cluster"
CKPT_PATH="${CKPT_PATH:-${REPO_ROOT}/_cache/ckpt_${ROWS}x${COLS}.pkl}"
LOG_PATH="${LOG_PATH:-${REPO_ROOT}/scripts/run_${ROWS}x${COLS}_cluster_log.txt}"

mkdir -p "${REPO_ROOT}/_cache"

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
    echo "[bootstrap] creating venv at ${VENV_DIR}"
    "${PYTHON}" -m venv "${VENV_DIR}"
    "${VENV_DIR}/bin/pip" install --upgrade pip >/dev/null
    "${VENV_DIR}/bin/pip" install -r "${REPO_ROOT}/requirements.txt"
fi

WORKER_FLAGS=()
if [[ -n "${WORKERS}" ]]; then
    WORKER_FLAGS+=(--workers "${WORKERS}")
fi

echo "[run] board=${ROWS}x${COLS} ckpt=${CKPT_PATH} log=${LOG_PATH}"
echo "[run] tail -f ${LOG_PATH}  # to watch progress"

exec "${VENV_DIR}/bin/python" -u "${REPO_ROOT}/scripts/run_8x8_resumable.py" \
    --rows "${ROWS}" --cols "${COLS}" \
    --checkpoint "${CKPT_PATH}" \
    "${WORKER_FLAGS[@]}" 2>&1 | tee -a "${LOG_PATH}"
