#!/usr/bin/env python3
"""Compare the keyframe the chip shows in each video frame (log from
test/clip_tb.v) with the clip tools/gen_clip.py planned (tools/clip.json):
keyframe k from video frame keyframe_frames[k] on, and after end_frame video
frames the clip (and the song) starts again."""
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
clip = json.load(open(os.path.join(here, "..", "tools", "clip.json")))
starts, end = clip["keyframe_frames"], clip["end_frame"]

bad = frames = 0
for line in open(sys.argv[1]):
    n, kf, restart = (int(v) for v in line.split(","))
    frames += 1
    m = n % end
    want = (max(k for k, s in enumerate(starts) if s <= m), int(m == end - 1))
    if (kf, restart) != want:
        bad += 1
        if bad <= 10:
            print(f"video frame {n}: keyframe {kf} restart {restart}, want keyframe {want[0]} restart {want[1]}")
print(f"{frames} video frames ({end} in the clip, {len(starts)} keyframes), {bad} wrong")
ok = bad == 0 and frames > end
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
