#!/usr/bin/env bash
# Plays the chip in Verilator: two passes of the clip, as a monitor and a
# speaker would see them. Writes .scratch/sim/clip_sim.mp4 (with sound) and
# checks every keyframe held for 4 or more video frames pixel for pixel.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT_DIR"

VERILATOR="${VERILATOR:-$(command -v verilator)}"
FFMPEG="${FFMPEG:-$(command -v ffmpeg)}"
OUT_DIR=".scratch/sim"
BUILD_DIR="$OUT_DIR/build"
BIN="$BUILD_DIR/sim_vga"
SECONDS_SIM=$(python3 -c 'import json; c = json.load(open("tools/clip.json")); print(round(2 * c["end_frame"] * 840000 / 25175000 + 0.5, 2))')

mkdir -p "$BUILD_DIR" "$OUT_DIR/frames"

echo "=== 1. Build Verilator simulator ==="
"$VERILATOR" --cc --exe --build -j 8 \
    -O3 --x-assign fast --x-initial fast -Wno-fatal --threads 1 \
    -CFLAGS "-std=c++17 -O3" \
    --top-module tt_um_pcider_bad_apple_vga \
    -Mdir "$BUILD_DIR" \
    -o sim_vga \
    src/project.v src/song.v src/song_rom.v src/video_rom.v \
    tools/sim_video/sim_main.cpp

echo "=== 2. Simulate $SECONDS_SIM s (two passes of the clip) ==="
DUMPS=()
SPECS=()
for t in $(python3 tools/sim_video/verify.py times); do
    f="$OUT_DIR/frames/t$t.rgb"
    DUMPS+=(--dump-frame "$t:$f")
    SPECS+=("$t:$f")
done
VIDEO_CMD="$FFMPEG -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 640x480 -framerate 5035/84 -i - -c:v libx264 -pix_fmt yuv420p -crf 23 -preset fast $OUT_DIR/video_only.mp4"
"$BIN" --quiet --seconds "$SECONDS_SIM" --frame-stride 1 --video-cmd "$VIDEO_CMD" \
    --wav "$OUT_DIR/clip_audio.wav" "${DUMPS[@]}"

echo "=== 3. Mux video and audio ==="
"$FFMPEG" -y -loglevel error -i "$OUT_DIR/video_only.mp4" -i "$OUT_DIR/clip_audio.wav" \
    -c:v copy -c:a aac -b:a 128k -movflags +faststart "$OUT_DIR/clip_sim.mp4"

echo "=== 4. Check ${#SPECS[@]} frames pixel for pixel ==="
python3 tools/sim_video/verify.py check "${SPECS[@]}" | tail -4

echo "=== 5. Pause test (ui[0] = 1 for 2 s at 3 s) ==="
"$BIN" --quiet --pause-test 3.0 2.0 1.0

ls -lh "$OUT_DIR/clip_sim.mp4"
