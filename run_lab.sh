#!/usr/bin/env bash
# Helper script for the ArguMate security lab.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

usage() {
  echo "Usage: ./run_lab.sh {setup|attack [args]|undo [args]|test|real [args]|serve vulnerable|fixed|reset}"
  echo "Set USE_OLLAMA=1 with serve to use local Ollama instead of the simulator."
}

cmd="${1:-}"
shift || true

case "$cmd" in
  setup)
    [ -d ".venv" ] || python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    ;;
  attack)
    .venv/bin/python attacks/run_attacks.py "$@"
    ;;
  undo)
    # Remove one fix at a time in a temp copy to check each fix blocks its attack.
    .venv/bin/python attacks/undo_fixes.py "$@"
    ;;
  test)
    # Run the test files at the same time and fail if either one fails.
    shopt -s nullglob
    files=(tests/test_*.py)
    [ "${#files[@]}" -gt 0 ] || { echo "No test files found." >&2; exit 1; }
    pids=()
    for f in "${files[@]}"; do
      .venv/bin/pytest -p no:cacheprovider "$f" &
      pids+=("$!")
    done
    status=0
    for pid in "${pids[@]}"; do wait "$pid" || status=1; done
    exit "$status"
    ;;
  real)
    .venv/bin/python attacks/run_real_model.py "$@"
    ;;
  serve)
    version="${1:-}"
    if [ "$version" = "vulnerable" ]; then
      port=5101
      sim_port=5100
      echo "Deliberately unsafe. Local use only."
    elif [ "$version" = "fixed" ]; then
      port=5102
      sim_port=5103
      export FLASK_SECRET_KEY="$("$ROOT/.venv/bin/python" -c "import secrets; print(secrets.token_hex(32))")"
    else
      usage; exit 1
    fi
    # Stop the simulator when this script exits (no exec below so the trap runs).
    sim_pid=""
    trap '[ -z "$sim_pid" ] || kill "$sim_pid" 2>/dev/null || true' EXIT
    if [ "${USE_OLLAMA:-0}" = "1" ]; then
      url="http://127.0.0.1:11434/v1/chat/completions"
      export OPENROUTER_MODEL="qwen2.5:1.5b"
    else
      url="http://127.0.0.1:${sim_port}/v1/chat/completions"
      .venv/bin/python attacks/simulator.py --port "$sim_port" &
      sim_pid="$!"
    fi
    mkdir -p ".lab-data/$version" && cd ".lab-data/$version"
    echo "Open http://127.0.0.1:${port}"
    OPENROUTER_URL="$url" OPENROUTER_API_KEY="dummy" PYTHON_DOTENV_DISABLED="1" \
      PORT="$port" "$ROOT/.venv/bin/python" "$ROOT/$version/app.py"
    ;;
  reset) rm -rf .lab-data ;;
  *) usage; exit 1 ;;
esac
