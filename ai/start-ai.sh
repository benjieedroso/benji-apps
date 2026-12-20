#!/usr/bin/env bash
# ---------------------------------------------------------------------------
#  Start the local offline AI model server (llama.cpp) for all five apps.
#  Runs entirely on this machine: http://127.0.0.1:8080 (no internet, no API key).
#
#  Defaults (override with environment variables if yours live elsewhere):
#    LLAMA_SERVER = ~/ai/llama.cpp/llama-server
#    AI_MODEL     = ~/ai/models/qwen2.5-1.5b-instruct-q4_k_m.gguf
#    AI_PORT      = 8080
#    AI_THREADS   = CPU cores - 2 (at least 4)
# ---------------------------------------------------------------------------
set -euo pipefail

SERVER="${LLAMA_SERVER:-$HOME/ai/llama.cpp/llama-server}"
MODEL="${AI_MODEL:-$HOME/ai/models/qwen2.5-1.5b-instruct-q4_k_m.gguf}"
PORT="${AI_PORT:-8080}"

if [ -z "${AI_THREADS:-}" ]; then
  CORES="$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4)"
  AI_THREADS=$(( CORES - 2 ))
  [ "$AI_THREADS" -lt 4 ] && AI_THREADS=4
fi

if [ ! -x "$SERVER" ]; then
  echo "[x] llama-server was not found at: $SERVER" >&2
  echo "    Build it (https://github.com/ggml-org/llama.cpp) or set LLAMA_SERVER." >&2
  exit 1
fi

if [ ! -f "$MODEL" ]; then
  echo "[x] The model file was not found at: $MODEL" >&2
  echo "    Download qwen2.5-1.5b-instruct-q4_k_m.gguf from" >&2
  echo "    https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF" >&2
  echo "    and save it in ~/ai/models, or set AI_MODEL." >&2
  exit 1
fi

echo "Local AI starting on http://127.0.0.1:$PORT ($AI_THREADS threads)"
echo "Model: $MODEL"
echo "Press Ctrl+C to stop."
echo

exec "$SERVER" -m "$MODEL" --host 127.0.0.1 --port "$PORT" \
  -c 4096 -t "$AI_THREADS" -b 512 -ub 512 -np 1 --no-webui
