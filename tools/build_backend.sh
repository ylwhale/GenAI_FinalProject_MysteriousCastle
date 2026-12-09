#!/usr/bin/env bash
# Freeze the Python backend (rules engine + LangGraph AI layer + llama.cpp) into
# a self-contained directory with PyInstaller: build/backend_dist/castle_backend/
# The game content (world, knowledge base, prompts) is bundled; the GGUF model is not.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
"$PY" -m PyInstaller --version
rm -rf build/pyinstaller build/backend_dist
"$PY" -m PyInstaller --noconfirm --clean --log-level WARN \
  --name castle_backend --onedir \
  --distpath build/backend_dist --workpath build/pyinstaller --specpath build/pyinstaller \
  --paths "$ROOT" \
  --add-data "$ROOT/content:content" \
  --collect-all llama_cpp \
  --collect-all faiss \
  --collect-submodules langgraph \
  --collect-submodules langchain_core \
  --exclude-module tkinter --exclude-module matplotlib --exclude-module IPython \
  --exclude-module pytest --exclude-module hypothesis \
  --exclude-module streamlit --exclude-module torch --exclude-module transformers \
  backend/server.py
# Smoke test: the frozen backend must start, answer /health and shut down without a model.
TOKEN=$(openssl rand -hex 16)
DATA=$(mktemp -d)
MC_TOKEN=$TOKEN build/backend_dist/castle_backend/castle_backend --port 47999 --no-model --data-dir "$DATA" > "$DATA/out.txt" 2>&1 &
PID=$!
for i in $(seq 1 60); do
  if grep -q CASTLE_BACKEND_READY "$DATA/out.txt" 2>/dev/null; then break; fi
  sleep 0.5
done
curl -s http://127.0.0.1:47999/health; echo
curl -s -X POST -H "X-Session-Token: $TOKEN" http://127.0.0.1:47999/new_game | head -c 120; echo
curl -s -X POST -H "X-Session-Token: $TOKEN" http://127.0.0.1:47999/shutdown; echo
wait $PID || true
rm -rf "$DATA"
du -sh build/backend_dist/castle_backend
echo "backend frozen -> build/backend_dist/castle_backend"
