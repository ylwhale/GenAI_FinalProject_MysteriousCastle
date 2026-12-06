#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
MODEL=${MODEL_PATH:-"$ROOT/models/Qwen3.5-4B-Q4_K_M.gguf"}
if ! command -v llama-server >/dev/null 2>&1; then
  echo "llama-server is not on PATH. Install/build llama.cpp first." >&2
  exit 1
fi
if [ ! -f "$MODEL" ]; then
  echo "GGUF model not found at: $MODEL" >&2
  echo "Set MODEL_PATH=/full/path/to/your/model.gguf and retry." >&2
  exit 1
fi
exec llama-server --model "$MODEL" --host 127.0.0.1 --port 8765 --ctx-size 2048 --n-gpu-layers 99 --reasoning off
