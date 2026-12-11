#!/usr/bin/env python3
"""Checks for tools/sim_video/run.sh.

  times                  print dump times (seconds after reset), one per keyframe
                         with a hold of at least 4 video frames, mid-hold, in
                         both passes of the clip
  check T:PATH ...       each dumped frame (raw rgb24 640x480) must be the
                         keyframe tools/clip.json schedules at time T, drawn
                         with Scale2x, pixel for pixel
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from gen_clip import scale2x  # noqa: E402

F_CLK = 25175000
VIDEO_FRAME_S = 2 * 800 * 525 / F_CLK  # one video frame = two VGA frames
CLIP = json.load(open(os.path.join(ROOT, "tools", "clip.json")))
W, H, DOT = CLIP["cells_w"], CLIP["cells_h"], CLIP["dot_px"]
STARTS, END = CLIP["keyframe_frames"], CLIP["end_frame"]


def keyframe_at(t):
    m = int(t / VIDEO_FRAME_S) % END
    return max(k for k, s in enumerate(STARTS) if s <= m)


def picture(k):
    c = np.array([int(v) for v in CLIP["keyframes_cells"][k]], np.uint8).reshape(H, W)
    return np.kron(scale2x(c), np.ones((DOT, DOT), np.uint8)) * 255


def times():
    out = []
    for p in range(2):
        for s, h in zip(STARTS, CLIP["holds"]):
            if h >= 4:
                out.append((p * END + s + h / 2) * VIDEO_FRAME_S)
    return out


def check(specs):
    bad = 0
    for spec in specs:
        t, path = spec.split(":", 1)
        t = float(t)
        k = keyframe_at(t)
        rgb = np.fromfile(path, np.uint8).reshape(480, 640, 3)
        grey = rgb[..., 0]
        n = int(np.count_nonzero(grey != picture(k))) + int(np.count_nonzero((rgb != grey[..., None]).any(-1)))
        print(f"t={t:6.3f} s keyframe {k:2d}: {n} pixels differ")
        bad += n
    print("PIXEL_CHECK_RESULT:", "PASS" if bad == 0 else "FAIL")
    return bad == 0


if __name__ == "__main__":
    if sys.argv[1] == "times":
        print(" ".join(f"{t:.4f}" for t in times()))
    else:
        sys.exit(0 if check(sys.argv[2:]) else 1)
