#!/usr/bin/env bash
# Build the standalone macOS app: build/MysteriousCastle.app
#   1. freeze the Python backend (tools/build_backend.sh)
#   2. export the Godot project with the macOS release template
#   3. embed backend + quantized model in Contents/Resources
#   4. ad-hoc code-sign the whole bundle and verify the signature
# Usage: tools/build_app.sh [--skip-backend] [--no-model]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
GODOT="${GODOT:-godot}"
MODEL="$ROOT/models/Qwen_Qwen3.5-4B-Q4_K_M.gguf"
APP="$ROOT/build/MysteriousCastle.app"
SKIP_BACKEND=0; EMBED_MODEL=1
for a in "$@"; do
  case "$a" in --skip-backend) SKIP_BACKEND=1 ;; --no-model) EMBED_MODEL=0 ;; esac
done

[ "$SKIP_BACKEND" = 1 ] || tools/build_backend.sh
[ -x build/backend_dist/castle_backend/castle_backend ] || { echo "frozen backend missing"; exit 1; }

rm -rf "$APP"
mkdir -p build
"$GODOT" --headless --path godot --export-release "macOS" "$APP"
[ -d "$APP/Contents/MacOS" ] || { echo "Godot export failed"; exit 1; }

RES="$APP/Contents/Resources"
mkdir -p "$RES/backend"
cp -R build/backend_dist/castle_backend/. "$RES/backend/"
if [ "$EMBED_MODEL" = 1 ]; then
  [ -f "$MODEL" ] || { echo "model not found: $MODEL (see models/README.md)"; exit 1; }
  mkdir -p "$RES/models"
  cp -c "$MODEL" "$RES/models/" 2>/dev/null || cp "$MODEL" "$RES/models/"   # APFS clone when possible
  cp models/README.md "$RES/models/MODEL_README.md"
fi
cp ASSET_CREDITS.md "$RES/" 2>/dev/null || true

codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
echo "signature ok"
du -sh "$APP"
echo "built $APP"
