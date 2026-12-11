#!/usr/bin/env python3
"""Generate the chip's clip: the keyframe pictures, when each is shown, and
the part of the song that plays alongside them.

The clip runs from --start to --end seconds of the video (to the nearest
1/30 s video frame). Each keyframe is a picture of WxH cells (--cells), drawn
by the chip with Scale2x/EPX as 2Wx2H dots filling the 640x480 screen.

When a new keyframe is pushed: not at a fixed rate. The generator walks the
clip frame by frame and compares each source frame with the keyframe on
screen; when they differ on more than a threshold fraction of the screen, a
new keyframe is pushed at that frame (--placement trigger, the default).
Still scenes therefore cost one keyframe, fast motion and cuts get many. The
threshold is the smallest one whose keyframes fit in --keyframes (the
picture table's area is what limits the chip); --threshold fixes it instead.

  trigger  frame f is compared with keyframe k (the picture shown since frame
           a_k): the fraction of the 2Wx2H dots where the Scale2x picture of
           frame f's own cell majority differs from keyframe k's. Above the
           threshold, keyframe k+1 starts at f.
  dp       for comparison: dynamic programming over every way to cut the
           clip into exactly --keyframes runs, minimising the summed error
           with no frame above --cap (tiny-apple's method).

Each run's picture is then fitted to its frames: the cell majority over the
run, then single cells flipped wherever that lowers the run's error through
EPX by more than --margin dot-frames (smaller gains are not worth the gates
they cost in the picture table).

The song: reset loads the original player's whole state at the clip's start,
which may be in the middle of a note (note SONG_NOTE0 of the phrase the chip
calls 0 and the SONG_*0 register values), so from the first tick the chip
plays exactly what the original plays from there. One video frame is two
VGA frames = 1050 lines = 400 song ticks (8 ticks every 21 lines), so chip
song tick c is original tick 400 * start_frame + c, in step with the video.

Writes:
  tools/video_rom_table.v  pictures and hold times as readable tables;
                           tools/optimize_rom.py turns them into src/video_rom.v
  src/song_rom.v           the song tables cut down to the clip
  tools/clip.json          the clip, for tests and previews
  docs/keyframes.png       every keyframe as the chip draws it
  docs/preview.gif         source (left) and chip (right) in real time

Needs numpy, Pillow and iverilog. Source frames: badapple80x60.bin from
shadow1229/tt07-vga-player (6562 frames, 30 fps, 80x60, 1 bit, MSB first).

    python3 tools/gen_clip.py --frames badapple80x60.bin
"""
import argparse
import json
import os
import re
import subprocess
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC_W, SRC_H = 80, 60
VIDEO_FPS = 30
TICKS_PER_FRAME = 400


def load_frames(path):
    b = np.fromfile(path, dtype=np.uint8)
    return np.unpackbits(b).reshape(-1, SRC_H, SRC_W).astype(np.int32)


def scale2x(c):
    """Symmetric EPX as the chip draws it: a dot takes its horizontal,
    vertical and diagonal neighbours' value if all three agree, else the
    cell's. Edges replicate."""
    h, w = c.shape[-2:]
    p = np.pad(c, [(0, 0)] * (c.ndim - 2) + [(1, 1), (1, 1)], mode="edge")
    o = np.zeros(c.shape[:-2] + (2 * h, 2 * w), c.dtype)
    P = p[..., 1:-1, 1:-1]
    for dy in (0, 1):
        for dx in (0, 1):
            rs = slice(2, h + 2) if dy else slice(0, h)
            cs = slice(2, w + 2) if dx else slice(0, w)
            hn = p[..., 1:-1, cs]
            vn = p[..., rs, 1:-1]
            dn = p[..., rs, cs]
            o[..., dy::2, dx::2] = np.where((hn == vn) & (hn == dn), hn, P)
    return o


# ------------------------------------------------------------------ song --
def full_song_tables():
    """Every entry of the four song ROMs in tools/song_rom_full.v."""
    tb = r"""
module dump;
  reg [7:0] a8; reg [5:0] a6; reg [1:0] a2;
  wire [4:0] ph; wire [6:0] nt; wire [7:0] fq; wire [10:0] ln;
  song_phrase_rom p(.a(a8), .d(ph));
  song_note_rom   n(.a(a8), .d(nt));
  song_freq_rom   f(.a(a6), .d(fq));
  song_len_rom    l(.a(a2), .d(ln));
  integer i;
  initial begin
    for (i = 0; i < 256; i = i + 1) begin a8 = i; #1 $display("P %0d %0d", i, ph); $display("N %0d %0d", i, nt); end
    for (i = 0; i < 64; i = i + 1)  begin a6 = i; #1 $display("F %0d %0d", i, fq); end
    for (i = 0; i < 4; i = i + 1)   begin a2 = i; #1 $display("L %0d %0d", i, ln); end
  end
endmodule
"""
    with tempfile.TemporaryDirectory() as d:
        src, exe = os.path.join(d, "dump.v"), os.path.join(d, "dump.vvp")
        open(src, "w").write(tb)
        subprocess.run(["iverilog", "-g2005", "-o", exe, src, os.path.join(HERE, "song_rom_full.v")], check=True)
        out = subprocess.run(["vvp", exe], check=True, capture_output=True, text=True).stdout
    t = {"P": {}, "N": {}, "F": {}, "L": {}}
    for line in out.splitlines():
        k, a, v = line.split()
        t[k][int(a)] = int(v)
    return t


def load_positions():
    """(phrase, note, start tick) of every song position, from tools/song_notes.csv."""
    ev = []
    for line in open(os.path.join(HERE, "song_notes.csv")):
        if line.startswith("#") or not line.strip():
            continue
        ev.append(tuple(int(v) for v in line.split(",")))
    return ev


def song_state(tick):
    """The original player's state after tick song ticks (src/song.v with the
    full tables and default parameters is that player)."""
    tb = r"""
module state;
  reg clk = 1'b0, rst = 1'b1;
  always #5 clk = ~clk;
  wire speaker; wire [7:0] phrase; wire [2:0] note;
  bad_apple_song #(.PHRASE_BITS(8)) p (.clk(clk), .rst(rst), .ce(1'b1), .speaker(speaker), .phrase(phrase), .note(note));
  integer i;
  initial begin
    repeat (3) @(posedge clk);
    #1 rst = 1'b0;
    for (i = 0; i < %d; i = i + 1) @(posedge clk);
    #1 $display("%%0d %%0d %%0d %%0d %%0d %%0d", phrase, note, p.cycle, p.ticks, p.counter, speaker);
    $finish;
  end
endmodule
""" % tick
    with tempfile.TemporaryDirectory() as d:
        src, exe = os.path.join(d, "state.v"), os.path.join(d, "state.vvp")
        open(src, "w").write(tb)
        subprocess.run(["iverilog", "-g2005", "-o", exe, src, os.path.join(ROOT, "src", "song.v"),
                        os.path.join(HERE, "song_rom_full.v")], check=True)
        out = subprocess.run(["vvp", exe], check=True, capture_output=True, text=True).stdout
    phrase, note, cycle, ticks, counter, speaker = (int(v) for v in out.split()[:6])
    return {"phrase": phrase, "note": note, "SONG_CYCLE0": cycle, "SONG_TICKS0": ticks,
            "SONG_COUNTER0": counter, "SONG_SPEAKER0": speaker}


def write_song_rom(path, tables, first, end_tick):
    """The song tables restricted to the positions from index first (the reset
    position) up to the last that starts before original tick end_tick."""
    ev = load_positions()
    pos = [(p, n) for p, n, t in ev[first:] if t < end_tick]
    base = pos[0][0]
    rel = [(p - base, n) for p, n in pos]
    last_phrase = max(p for p, _ in rel)
    pw = max(1, last_phrase.bit_length())
    codes = {p: tables["P"][p + base] for p in range(last_phrase + 1)}
    notes = sorted({(codes[p] << 3) | n for p, n in rel})
    # freq ROM address {code[4], is_highkey, tone[3:0]}; is_highkey: absolute phrase >= 129
    freqs = sorted({(((codes[p] << 3 | n) >> 7) << 5) | (int(p + base >= 129) << 4)
                    | (tables["N"][codes[p] << 3 | n] & 0xF) for p, n in rel})

    L = ["// Generated by tools/gen_clip.py from tools/song_rom_full.v - do not edit by hand.",
         f"// The song tables cut down to the clip: phrases {base}..{base + last_phrase} (here 0..{last_phrase}),",
         f"// the {len(notes)} notes that start between original song ticks {ev[first][2]} and {end_tick}.",
         "// Entries the clip never reads are x (don't care), which lets synthesis share more logic.",
         "// Tables: shadow1229/tt03-bad-apple (Apache-2.0).",
         "",
         "`default_nettype none",
         "",
         f"// phrase - {base} -> phrase code",
         "module song_phrase_rom (",
         f"    input  wire [{pw - 1}:0] a,",
         "    output reg  [4:0] d",
         ");",
         "  always @(*) begin",
         "    case (a)"]
    for p in range(last_phrase + 1):
        L.append(f"      {pw}'d{p}: d = 5'd{codes[p]};")
    L += ["      default: d = 5'bx;", "    endcase", "  end", "endmodule", "",
          "// {phrase code, note index} -> {last note, length code, tone}",
          "module song_note_rom (",
          "    input  wire [7:0] a,",
          "    output reg  [6:0] d",
          ");",
          "  always @(*) begin",
          "    case (a)"]
    for a in notes:
        L.append(f"      8'd{a}: d = 7'd{tables['N'][a]};")
    L += ["      default: d = 7'bx;", "    endcase", "  end", "endmodule", "",
          "// {code[4], high key, tone} -> square-wave divider",
          "module song_freq_rom (",
          "    input  wire [5:0] a,",
          "    output reg  [7:0] d",
          ");",
          "  always @(*) begin",
          "    case (a)"]
    for a in freqs:
        L.append(f"      6'd{a}: d = 8'd{tables['F'][a]};")
    L += ["      default: d = 8'bx;", "    endcase", "  end", "endmodule", "",
          "// note length code -> LFSR seed",
          "module song_len_rom (",
          "    input  wire [1:0] a,",
          "    output reg  [10:0] d",
          ");",
          "  always @(*) begin",
          "    case (a)"]
    for a in range(4):
        L.append(f"      2'd{a}: d = 11'd{tables['L'][a]};")
    L += ["      default: d = 11'd0;", "    endcase", "  end", "endmodule", "", "`default_nettype wire", ""]
    open(path, "w").write("\n".join(L))
    return {"PHRASE_BITS": pw, "SONG_NOTE0": pos[0][1], "HIGHKEY_FROM": 129 - base}, base, last_phrase, len(notes)


def check_params(want):
    """src/project.v states the clip's geometry, song position and counter
    widths by hand; they must match the generated tables."""
    src = open(os.path.join(ROOT, "src", "project.v")).read()
    bad = []
    for k, v in want.items():
        m = re.search(rf"localparam\s+(?:integer\s+)?{k}\s*=\s*(\d+)", src)
        if not m or int(m.group(1)) != v:
            bad.append(f"  localparam {k} = {v};  (found {m.group(1) if m else 'none'})")
    if bad:
        raise SystemExit("set in src/project.v:\n" + "\n".join(bad))


# ----------------------------------------------------------------- video --
def overlap(n_src, n_dot, length):
    """A[d, s]: fraction of dot d (1-D) covered by source pixel s."""
    A = np.zeros((n_dot, n_src))
    for d in range(n_dot):
        a, b = d * length / n_dot, (d + 1) * length / n_dot
        for s in range(n_src):
            lo, hi = max(a, s * length / n_src), min(b, (s + 1) * length / n_src)
            if hi > lo:
                A[d, s] = (hi - lo) * n_dot / length
    return A


class Clip:
    def __init__(self, frames, W, H):
        self.W, self.H = W, H
        Ay = overlap(frames.shape[1], 2 * H, 480)
        Ax = overlap(frames.shape[2], 2 * W, 640)
        # P[f, y, x]: fraction of chip dot (x, y) that is white in source frame f
        self.P = np.einsum("ys,fst,xt->fyx", Ay, frames.astype(float), Ax)
        self.dots = 4 * W * H

    def majority(self, S, n):
        """Cells lit where at least half of their four dots are white over the run."""
        H, W = self.H, self.W
        c = S.reshape(S.shape[:-2] + (H, 2, W, 2)).sum(axis=(-3, -1))
        return (2 * c >= 4 * n).astype(np.uint8)

    @staticmethod
    def cost(dots, P):
        """Per-frame screen area (in dots) where the picture differs from the source."""
        return np.where(dots == 1, 1 - P, P).sum(axis=(-1, -2))

    # -- when to push a new keyframe --
    def trigger(self, t):
        """Push a new keyframe when a frame differs from the one on screen on more than t of the dots."""
        nF = len(self.P)
        D = scale2x(self.majority(self.P, 1)).reshape(nF, -1)
        b, ref = [0], D[0]
        for i in range(1, nF):
            if np.count_nonzero(D[i] != ref) > t * D.shape[1]:
                b.append(i)
                ref = D[i]
        return b + [nF]

    def fit_trigger(self, K):
        """The smallest threshold (to 1/4096) whose keyframes fit in K."""
        lo, hi = 0.0, 1.0
        for _ in range(12):
            mid = (lo + hi) / 2
            if len(self.trigger(mid)) - 1 <= K:
                hi = mid
            else:
                lo = mid
        return hi, self.trigger(hi)

    def dp(self, K, cap):
        """Exactly K runs with the least summed error (majority pictures), no frame above cap dots."""
        P = self.P
        nF = len(P)
        flat = P.reshape(nF, -1)
        cum = np.concatenate([np.zeros((1,) + P.shape[1:]), np.cumsum(P, 0)])
        C = np.full((nF + 1, nF + 1), np.inf)
        for i in range(nF):
            S = cum[i + 1:] - cum[i]
            n = np.arange(1, nF - i + 1)[:, None, None]
            dots = scale2x(self.majority(S, n))
            D = dots.reshape(nF - i, -1).astype(float)
            E = flat[i:].sum(1)[None] + D @ (1 - 2 * flat[i:]).T
            worst = np.where(np.tril(np.ones_like(E, bool)), E, 0).max(1)
            run = np.where(dots == 1, n - S, S).sum(axis=(-1, -2))
            C[i, i + 1:] = np.where(worst <= cap, run, np.inf)
        best = np.full(nF + 1, np.inf)
        best[0] = 0
        args = []
        for _ in range(K):
            tot = best[:, None] + C
            args.append(tot.argmin(0))
            best = tot.min(0)
        if not np.isfinite(best[nF]):
            raise SystemExit(f"{K} keyframes cannot keep every frame within the cap; raise one of them")
        b = [nF]
        for arg in reversed(args):
            b.append(int(arg[b[-1]]))
        return b[::-1]

    # -- what each keyframe shows --
    def refine(self, c, Pr, margin):
        """Flip single cells while that lowers the run's error by more than margin dot-frames."""
        c = c.copy()
        e = self.cost(scale2x(c), Pr).sum()
        better = True
        while better:
            better = False
            for y in range(self.H):
                for x in range(self.W):
                    c[y, x] ^= 1
                    f = self.cost(scale2x(c), Pr).sum()
                    if f < e - margin:
                        e, better = f, True
                    else:
                        c[y, x] ^= 1
        return c

    def pictures(self, b, margin):
        P = self.P
        return [self.refine(self.majority(P[a:z].sum(0), z - a), P[a:z], margin)
                for a, z in zip(b[:-1], b[1:])]

    def errors(self, b, cells):
        """Per-frame fraction of the screen that differs from the source."""
        e = [self.cost(scale2x(c), self.P[a:z]) for c, a, z in zip(cells, b[:-1], b[1:])]
        return np.concatenate(e) / self.dots


def write_video_rom(path, cells, holds, W, H, info):
    n = len(cells)
    KF_BITS = max(1, (n - 1).bit_length())
    HOLD_BITS = max(1, (max(holds) - 1).bit_length())
    ROW_BITS = max(1, (H - 1).bit_length())
    L = ["/*",
         " * Generated by tools/gen_clip.py - do not edit by hand. The chip uses the",
         " * gate-level form of these tables, src/video_rom.v, made by tools/optimize_rom.py.",
         f" * {n} keyframes of {W}x{H} cells (Scale2x -> {2 * W}x{2 * H} dots), {info}.",
         " * Source frames: shadow1229/tt07-vga-player (Bad Apple!! PV by Anira).",
         " * SPDX-License-Identifier: Apache-2.0",
         " */",
         "",
         "`default_nettype none",
         "",
         "// How long keyframe k is shown: hold + 1 video frames (1/30 s each). last: no keyframe follows.",
         "module video_hold (",
         f"    input  wire [{KF_BITS - 1}:0] k,",
         f"    output reg  [{HOLD_BITS - 1}:0] hold,",
         "    output wire       last",
         ");",
         f"  assign last = (k == {KF_BITS}'d{n - 1});",
         "  always @(*) begin",
         "    case (k)"]
    for k, h in enumerate(holds):
        L.append(f"      {KF_BITS}'d{k}: hold = {HOLD_BITS}'d{h - 1};")
    L += [f"      default: hold = {HOLD_BITS}'bx;  // never addressed: the counter stops at the last keyframe",
          "    endcase", "  end", "endmodule", "",
          f"// Keyframe rows: bit i is cell column i, 1 = white. Rows {H} and up and keyframes",
          "// past the last are never addressed: x (don't care) lets synthesis share more logic.",
          "module video_rom (",
          f"    input  wire [{KF_BITS - 1}:0] k,",
          f"    input  wire [{ROW_BITS - 1}:0] row,",
          f"    output reg  [{W - 1}:0] bits",
          ");",
          "  always @(*) begin",
          "    case ({k, row})"]
    for k, c in enumerate(cells):
        for y in range(H):
            v = int("".join(str(int(x)) for x in c[y][::-1]), 2)
            L.append(f"      {{{KF_BITS}'d{k}, {ROW_BITS}'d{y}}}: bits = {W}'h{v:0{(W + 3) // 4}x};")
    L += [f"      default: bits = {W}'b{'x' * W};", "    endcase", "  end", "endmodule", "",
          "`default_nettype wire", ""]
    open(path, "w").write("\n".join(L))
    return KF_BITS, HOLD_BITS, ROW_BITS


def write_sheet(path, cells, W, H):
    from PIL import Image
    cols = 10
    rows = (len(cells) + cols - 1) // cols
    ch, cw = 2 * H + 2, 2 * W + 2
    sheet = np.full((rows * ch, cols * cw), 128, np.uint8)
    for i, c in enumerate(cells):
        y, x = divmod(i, cols)
        sheet[y * ch + 1:y * ch + ch - 1, x * cw + 1:x * cw + cw - 1] = scale2x(c) * 255
    Image.fromarray(sheet).resize((sheet.shape[1] * 2, sheet.shape[0] * 2), Image.NEAREST).save(path)


def render_gif(path, frames, b, cells, W, H, step=2):
    """Real-time GIF: source (left) and chip (right), 160x120 each; every step-th video frame."""
    from PIL import Image
    images = []
    for c, a, z in zip(cells, b[:-1], b[1:]):
        chip = np.array(Image.fromarray(scale2x(c) * 255).resize((160, 120), Image.NEAREST))
        for f in range(a, z):
            if f % step:
                continue
            pic = np.full((120, 328), 128, np.uint8)
            pic[:, :160] = np.kron(frames[f], np.ones((2, 2), np.uint8)) * 255
            pic[:, 168:] = chip
            images.append(Image.fromarray(pic))
    images[0].save(path, save_all=True, append_images=images[1:],
                   duration=int(1000 * step / VIDEO_FPS), loop=0, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", required=True, help="badapple80x60.bin (1-bit, 80x60, 30 fps)")
    ap.add_argument("--start", type=float, default=55.0, help="clip start in seconds (default 55)")
    ap.add_argument("--end", type=float, default=65.0, help="clip end in seconds (default 65)")
    ap.add_argument("--cells", default="32x24", help="keyframe cells WxH; 640/2W = 480/2H px per dot (default 32x24)")
    ap.add_argument("--keyframes", type=int, default=44, help="most keyframes the picture table may hold")
    ap.add_argument("--placement", choices=["trigger", "dp"], default="trigger")
    ap.add_argument("--threshold", type=float,
                    help="trigger: push a keyframe when the picture changes on more than this fraction of the "
                         "screen (default: the smallest that fits --keyframes)")
    ap.add_argument("--cap", type=float, default=0.14, help="dp: worst frame error allowed (default 0.14)")
    ap.add_argument("--margin", type=float, default=12.0,
                    help="least error gain (dot-frames) for a cell flip (default 12)")
    ap.add_argument("--table-only", action="store_true",
                    help="write only tools/video_rom_table.v and tools/clip.json (no song, images or checks)")
    ap.add_argument("--no-gif", action="store_true", help="skip docs/preview.gif")
    args = ap.parse_args()

    W, H = (int(v) for v in args.cells.lower().split("x"))
    if 640 % (2 * W) or 480 % (2 * H) or 640 // (2 * W) != 480 // (2 * H):
        raise SystemExit("cells must give square dots that divide 640x480")
    dot_px = 640 // (2 * W)

    f0 = int(round(args.start * VIDEO_FPS))
    nF = int(round(args.end * VIDEO_FPS)) - f0
    frames = load_frames(args.frames)[f0:f0 + nF]
    clip = Clip(frames, W, H)

    if args.placement == "trigger":
        if args.threshold is None:
            thr, b = clip.fit_trigger(args.keyframes)
        else:
            thr, b = args.threshold, clip.trigger(args.threshold)
        how = f"new keyframe at {100 * thr:.2f}% change"
    else:
        thr = None
        b = clip.dp(args.keyframes, args.cap * clip.dots)
        how = f"keyframes placed by DP, cap {100 * args.cap:.0f}%"
    cells = clip.pictures(b, args.margin)
    err = clip.errors(b, cells)
    holds = [int(h) for h in np.diff(b)]
    end_tick = nF * TICKS_PER_FRAME
    info = (f"{f0 / VIDEO_FPS:.2f} s to {(f0 + nF) / VIDEO_FPS:.2f} s of the video, {how}, "
            f"error against the source {100 * err.mean():.2f}% mean, {100 * err.max():.2f}% max")
    print(f"{len(cells)} keyframes of {W}x{H}, holds {min(holds)}..{max(holds)} frames "
          f"({len(cells) * VIDEO_FPS / nF:.2f} keyframes/s on average): {info}")

    kf_bits, hold_bits, row_bits = write_video_rom(os.path.join(HERE, "video_rom_table.v"), cells, holds, W, H, info)
    params = {"CELLS_W": W, "CELLS_H": H, "DOT_PX": dot_px,
              "KF_BITS": kf_bits, "HOLD_BITS": hold_bits, "ROW_BITS": row_bits}
    out = {"keyframes": len(cells), "cells_w": W, "cells_h": H, "dot_px": dot_px,
           "placement": args.placement, "threshold": thr, "margin": args.margin,
           "error_mean": float(err.mean()), "error_max": float(err.max()),
           "start_frame": f0, "end_frame": int(nF), "end_tick": int(end_tick),
           "keyframe_frames": [int(k) for k in b[:-1]], "holds": holds,
           "keyframes_cells": ["".join(map(str, c.flatten())) for c in cells]}

    if not args.table_only:
        song_start = f0 * TICKS_PER_FRAME
        state = song_state(song_start)
        ev = load_positions()
        first = max(i for i, (p, n, t) in enumerate(ev) if t <= song_start)
        assert ev[first][:2] == (state["phrase"], state["note"]), (ev[first], state)
        sp, base, last_phrase, n_notes = write_song_rom(
            os.path.join(ROOT, "src", "song_rom.v"), full_song_tables(), first, song_start + end_tick)
        params.update(sp)
        params.update({k: v for k, v in state.items() if k.startswith("SONG_")})
        print(f"song: phrases {base}..{base + last_phrase} ({params['PHRASE_BITS']}-bit counter), {n_notes} notes, "
              f"original ticks {song_start}..{song_start + end_tick}")
        out.update({"song_start_tick": song_start, "phrase_base": base, "last_phrase": last_phrase})
        out["params"] = params
        check_params(params)
        write_sheet(os.path.join(ROOT, "docs", "keyframes.png"), cells, W, H)
        if not args.no_gif:
            gif = os.path.join(ROOT, "docs", "preview.gif")
            render_gif(gif, frames, b, cells, W, H)
            print(f"{gif}: {os.path.getsize(gif)} bytes")
    else:
        out["params"] = params
    json.dump(out, open(os.path.join(HERE, "clip.json"), "w"), indent=1)
    if not args.table_only:
        print("now run tools/optimize_rom.py to rebuild src/video_rom.v from tools/video_rom_table.v")


if __name__ == "__main__":
    main()
