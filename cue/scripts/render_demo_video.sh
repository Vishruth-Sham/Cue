#!/bin/zsh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/../outputs"
CDP_PORT=$((9300 + RANDOM % 400))
PROFILE_DIR="/private/tmp/cue-demo-chrome-$$"
RAW_VIDEO="$OUTPUT_DIR/cue-demo-raw.mov"
FINAL_VIDEO="$OUTPUT_DIR/cue-demo-1280x720.m4v"
WEB_VIDEO="$OUTPUT_DIR/cue-demo-web.m4v"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
NODE="/Users/vishruth/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
BACKEND_PID=""
CHROME_PID=""

mkdir -p "$OUTPUT_DIR"
rm -rf "$PROFILE_DIR"
rm -f "$RAW_VIDEO" "$FINAL_VIDEO" "$WEB_VIDEO"

cleanup() {
  if [[ -n "$CHROME_PID" ]]; then
    kill "$CHROME_PID" 2>/dev/null || true
  fi
  pkill -f "$PROFILE_DIR" 2>/dev/null || true
  if [[ -n "$BACKEND_PID" ]]; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

if ! curl -fsS --max-time 2 http://127.0.0.1:4173/api/config/status >/dev/null 2>&1; then
  (
    cd "$ROOT_DIR"
    ./.venv/bin/python backend/server.py
  ) >/private/tmp/cue-demo-backend.log 2>&1 &
  BACKEND_PID=$!

  for _ in {1..40}; do
    if curl -fsS --max-time 2 http://127.0.0.1:4173/api/config/status >/dev/null 2>&1; then
      break
    fi
    sleep .25
  done
fi

curl -fsS --max-time 2 http://127.0.0.1:4173/api/config/status >/dev/null

"$CHROME" \
  --user-data-dir="$PROFILE_DIR" \
  --remote-debugging-port="$CDP_PORT" \
  --app="http://127.0.0.1:4173/" \
  --window-position=95,80 \
  --window-size=1280,720 \
  --no-first-run \
  --disable-session-crashed-bubble \
  --autoplay-policy=no-user-gesture-required \
  >/private/tmp/cue-demo-chrome.log 2>&1 &
CHROME_PID=$!

sleep 2

# screencapture accepts logical screen points and emits a Retina-resolution file.
screencapture -x -v -V58 -R95,80,1280,720 "$RAW_VIDEO" &
CAPTURE_PID=$!

sleep 1
CUE_DEMO_CDP_PORT="$CDP_PORT" "$NODE" "$ROOT_DIR/scripts/record_showcase_demo.mjs"

wait "$CAPTURE_PID"

avconvert \
  --source "$RAW_VIDEO" \
  --preset Preset1280x720 \
  --output "$FINAL_VIDEO" \
  --replace \
  --disableMetadataFilter

avconvert \
  --source "$RAW_VIDEO" \
  --preset PresetAppleM4V720pHD \
  --output "$WEB_VIDEO" \
  --replace \
  --disableMetadataFilter

echo "$FINAL_VIDEO"
echo "$WEB_VIDEO"
