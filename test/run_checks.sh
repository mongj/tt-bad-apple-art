#!/usr/bin/env bash
# Whole-clip checks that are too long for cocotb, from the repository root:
#   1. song: src/song.v with the clip's tables plays the same bitstream as the
#      verbatim TT03 player (test/tt03_player_ref.v) on every tick of the clip
#   2. schedule: the keyframe shown in every video frame over two passes of the
#      clip, and the restart, match tools/clip.json
# Needs iverilog and python3.
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT

clip_args() {
  python3 -c '
import json
c = json.load(open("tools/clip.json"))
p = c["params"]
names = {"PHRASE_BITS": "PHRASE_BITS", "NOTE0": "SONG_NOTE0", "HIGHKEY_FROM": "HIGHKEY_FROM", "CYCLE0": "SONG_CYCLE0",
         "TICKS0": "SONG_TICKS0", "COUNTER0": "SONG_COUNTER0", "SPEAKER0": "SONG_SPEAKER0"}
print(",".join(f"-D{k}={p[v]}" for k, v in names.items()), c["song_start_tick"], c["end_tick"])'
}
read -r defs skip end <<< "$(clip_args)"

echo "== song: ticks $skip..$((skip + end)) of the original against TT03"
iverilog -g2005 ${defs//,/ } -o "$out/song.vvp" test/song_tb.v test/tt03_player_ref.v src/song.v src/song_rom.v
vvp -n "$out/song.vvp" +skip="$skip" +end="$end" | tee "$out/song.log" | grep -E "song:|PASS|FAIL"
grep -q '^PASS' "$out/song.log"

echo "== keyframe schedule"
iverilog -g2005 -o "$out/clip.vvp" test/clip_tb.v src/project.v src/song.v src/song_rom.v src/video_rom.v
vvp -n "$out/clip.vvp" +out="$out/clip.csv" > /dev/null
python3 test/check_clip.py "$out/clip.csv"
