# Experiments

`main` is the design for TTGF26G (GF180, 1x2 tile): the whole *Bad Apple!!* song from a lean 33-flip-flop song engine and 175 evenly spaced keyframes of 16x12 video smoothed with Scale2x to 32x24 and drawn on VGA. Its layout is the local build `ls64p-k175-noguard` (precheck 13/13, worst setup slack -10.9 ns at the slow corner), submitted unchanged as a custom GDS.

Tag `ttgf26f` (d3af3a0) is what TTGF26F taped out as project 7467: 131 keyframes from the local build `ls64-recipe-pad` (precheck 13/13, worst setup slack -3.9 ns at the slow corner), 575 small Bad Apple frames drawn in Metal4 after place and route, and an art viewer that reads them back out of the GDS. That custom GDS with the art passed the precheck job in GitHub Actions.

Everything else that was tried on the way is kept on its own branch, listed below by family.

## How to look at a branch

Click a branch name below, or:

```sh
git clone https://github.com/pcider/tt-bad-apple-art
cd tt-bad-apple-art
git switch bad-apple-video-ls64-k175
```

Each branch has its own README and datasheet (`docs/info.md`); on a few of the prototype branches these still describe the design the branch started from, so the commit messages are the better guide there. The `bad-apple`, `bad-apple-art*`, `bad-apple-1x1-art` and `bad-apple-video-*` branches come from the development repository and share no history with `main`, so compare them with each other rather than with `main`.

Chip-simulation and preview videos were made for many of these builds, but they are not in the repository.

## Reading the tables

- **Result** comes from local LibreLane runs of the Tiny Tapeout GF180 flow; the name in the cell is the local build. "Precheck 13/13" means all 13 Tiny Tapeout prechecks passed. Worst setup slack is at 25.175 MHz and is set by the slow corner (125 C, 3.0 V); every passing build here has positive slack at the typical corner.
- **Verdict**: *main* is what `main` ships or its direct history; *alternative* is a complete design that passed precheck (or routed cleanly) and could stand in for `main`; *dropped* did not fit or was abandoned; *research* is a prototype, a study or a capacity probe that was not meant to ship as it is.
- **Art test**: Bad Apple film-strip art drawn into the free Metal4 of the branch's routed layout after place and route (at least 0.31 um from existing Metal4, inside the macro's Metal4 obstruction, at least 4.5 um from every tile edge), then the 13 prechecks rerun on the new GDS. "pass: 176 frames (15 whole), 6,501 um2" means precheck 13/13 with 176 frames drawn, 15 of them not cut by wiring, covering 6,501 um2. Every layout tested passed; the art GDS files are not on these branches.

## 1x1 song and Metal4 art tiles

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple) | 1x1 | GF180 port of shadow1229's TT03 Bad Apple song player, song only | none (song only) | `bad-apple-e656857`: precheck 13/13 | alternative | pass: 57 frames (44 whole), 11,826 um2; 1x1 song-only tile |
| [`bad-apple-art`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-art) | 1x1 | Lean song engine plus a Metal4 art cover macro of film-strip frames over the logic | 105 frames of 48x36 on Metal4 (default); 234 frames of 32x24 on Metal3 + Metal4 (preset) | `art-dense40` and `art-m3m4-split`: precheck 13/13 (the earlier 160-frame `art-d24bb56` too); 320 frames on Metal3 + Metal4 (`art-m3m4`) failed detailed routing with 7,537 violations | alternative | has its own art macro |
| [`bad-apple-art-32x24`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-art-32x24) | 1x1 | The same art macro redrawn at 32x24 to fit more frames | 207 frames of 32x24 on Metal4 | `art32-dense40`: precheck 13/13 | alternative | has its own art macro |
| [`bad-apple-1x1-art`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-1x1-art) | 1x1 | Custom GDS: the `art32-dense40` layout plus floating Metal4 frames drawn after routing in the free band along the top edge | 207 + 42 frames (18 of 16x12, 24 of 12x9) | Base layout precheck 13/13; added art passes local width, spacing, keep-out and read-back checks (0 errors); no precheck record for the final GDS | alternative | has its own art macro |

## 16x12 frame ROM (keyframes as gates, Scale2x, `ls64` family)

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple-video`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video) | 1x2 | First song + video: keyframes as a Boolean function of frame and position, synthesised into gates, Scale2x, VGA racing the beam | 106 keyframes of 16x12 (32x24 after Scale2x) | `video-52`: precheck 13/13; 122 keyframes and more failed placement or routing (`video-60` to `video-100`) | alternative | pass: 120 frames (9 whole), 13,379 um2; `vga-a4f30b5` |
| [`bad-apple-video-edges`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-edges) | 1x2 | Smooth silhouette edges: signed-distance edges with a 2x2 frame-inverted Bayer dither on the PMOD's grey levels | 106 keyframes of 16x12 | `bad-apple-edges-s52`: precheck 13/13 | alternative | pass: 159 frames (23 whole), 14,486 um2 |
| [`bad-apple-video-leansong`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-leansong) | 1x2 | Lean song engine (33 flip-flops instead of 175) to make room for more keyframes | 131 keyframes of 16x12 | `leansong-64`: precheck 13/13; 139 to 204 keyframes failed detailed placement (`leansong-68` to `leansong-100`) | alternative | pass: 159 frames (14 whole), 10,697 um2 |
| [`bad-apple-video-ls64`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-ls64) | 1x2 | Main's video design with its full development history: 131 keyframes and the transform-build recipe with cell padding | 131 keyframes of 16x12 | `ls64-recipe-pad`: precheck 13/13, worst setup slack -3.9 ns | main | pass: 165 frames (19 whole), 14,225 um2 |
| [`bad-apple-vga-ls64`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-vga-ls64) | 1x2 | The same design in this repository's history, before the art | 131 keyframes of 16x12 | `ls64-recipe-pad`: precheck 13/13 | main | pass: 165 frames (19 whole), 14,225 um2 |
| [`bad-apple-vga-ls64-art`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-vga-ls64-art) | 1x2 | Custom GDS: 575 Bad Apple frames drawn in Metal4 around the routed wires | 131 keyframes + 575 art frames of 32x24 | Precheck passed in GitHub Actions | main | has art: 575 frames, about 25,000 um2 (some of it outside the Metal4 obstruction) |
| `bad-apple-vga-art-viewer` | 1x2 | Same commit as tag `ttgf26f` (d3af3a0), the TTGF26F tapeout; not published separately | | | main | same as `ttgf26f` |
| [`bad-apple-video-ls64-k165`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-ls64-k165) | 1x2 | More evenly spaced keyframes with main's look (a new picture every 1.33 s) | 165 keyframes of 16x12 | `ls64p-k165-full`: precheck 13/13, worst setup slack -12.2 ns | alternative | pass: 122 frames (0 whole), 10,777 um2 |
| [`bad-apple-video-ls64-k175`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-ls64-k175) | 1x2 | 175 evenly spaced keyframes (a new picture every 1.25 s) | 175 keyframes of 16x12 | `ls64p-k175-noguard`: precheck 13/13, worst setup slack -10.9 ns (`ttgf26f`: -3.9 ns); routing already uses 30% of the tile's Metal4 (20% at 131 keyframes), so much less room is left for art like main's | main | pass: 176 frames (15 whole), 6,501 um2; routing already fills 30% of Metal4 |
| [`bad-apple-video-ls64cut`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-ls64cut) | 1x2 | Cut-timed keyframes: real consensus frames switched on scene cuts through a duration table, Scale2x kept | 112 keyframes of 16x12 | `cut112`: precheck 13/13, worst setup slack -7.2 ns | alternative | pass: 120 frames (8 whole), 13,616 um2; `cut112` |
| [`bad-apple-video-16x12`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-16x12) | 1x2 | Cut-timed schedule with one duration per frame in 1/30 s units and a vsync-gated ROM address | 214 keyframes of 16x12 | `x16-c214`: failed detailed placement (DPL-0036); a 200-keyframe schedule (`x16-c200`) failed the same way | dropped | not tested (no routed layout) |
| [`bad-apple-video-checker`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-checker) | 1x2 | Checkerboard interlace: alternate pixels show consecutive half-frames, so the picture changes twice as often from the same ROM bits | 262 half-frames from 131 keyframes | Not built | research | not tested (no routed layout) |
| [`bad-apple-video-hero`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-hero) | 1x2 | 14 short "hero" pictures at the worst scene cuts and flashes, on top of the regular keyframes | 131 keyframes + 14 hero frames of 16x12 | Not built; in the model, mean accuracy 85.4% to 86.9% and the worst moment 4.0% to 19.0% | research | not tested (no routed layout) |
| [`bad-apple-video-grey`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-grey) | 1x2 | Grey anti-aliased edges drawn at display time from the same row buffers; `ui[1]` selects the hard Scale2x picture | 131 keyframes of 16x12 | Not built | research | not tested (no routed layout) |
| [`bad-apple-video-delta`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-delta) | 1x2 | Prototype generator for a key/delta stream ROM read into a rotating frame buffer | 131 keyframes of 16x12 | Generator only, not built | research | not tested (no routed layout) |

Builds without a branch of their own: 185 evenly spaced keyframes (`ls64p-k185`) was stopped at global routing (Metal3 93.7%), and 214 and 298 (`ls64-k214`, `ls64-k298`) at Metal3 122.7% and 135.1%. A Metal4 art band placed as a macro before routing over the 131-keyframe video passed precheck 13/13 at 25% and 50% of the tile (`v131-art-band-25`, `v131-art-band-50`); over the whole tile (`v131-art-full`) detailed routing stalled at 163 violations after 40 passes. Main draws its art after routing instead.

## Transform codecs

These replace the keyframe ROM with a transform-coded decoder: a whole-frame shift-add DCT with a short Walsh-Hadamard transform across frames, evaluated while racing the beam with no frame buffer and no multipliers, drawn as 64x48 cells.

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple-video-transform`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-transform) | 1x2 | S2: 6x5 `sa4` DCT basis plus a 4-frame WHT | 512 real frames (2.34 fps), 64x48 cells | `tr-s2`: failed detailed placement (DPL-0036) | dropped | not tested (no routed layout) |
| [`bad-apple-video-transform-l2b`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-transform-l2b) | 1x2 | L2b: 6x4 power-of-two basis, 4-frame WHT | 512 frames | `tr-l2b`: failed detailed placement (DPL-0036) | dropped | not tested (no routed layout) |
| [`bad-apple-video-transform-l2e`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-transform-l2e) | 1x2 | L2e: 6x4 power-of-two basis, 2-frame WHT | 256 frames (1.17 fps) | `tr-l2e`: precheck 13/13, worst setup slack -17.3 ns | alternative | pass: 120 frames (12 whole), 17,410 um2; `tr-l2e` |
| [`bad-apple-vga`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-vga) | 1x2 | L2e in this repository's history, with the synth audio mode | 256 frames | `tr-l2e`: precheck 13/13 | alternative | pass: 120 frames (12 whole), 17,410 um2; `tr-l2e` |
| [`bad-apple-video-l2e-opt`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2e-opt) | 1x2 | L2e with hard black and white as the default and GF180 delay cells excluded | 256 frames | `x-l2e-opt-a`: precheck 13/13, worst setup slack -23.8 ns | alternative | pass: 120 frames (6 whole), 16,106 um2; `x-l2e-opt-a`; control build 120 (0 whole) |
| [`bad-apple-video-l2b-dly`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2b-dly) | 1x2 | L2b with flow changes: no delay cells, lower placement density, no clock NDR, tighter slew limits | 512 frames | `x-l2b-b2`: precheck 13/13, worst setup slack -36.9 ns; the first step (`x-l2b-a`) failed detailed placement | alternative | pass: 120 frames (22 whole), 18,230 um2; `x-l2b-b2` |
| [`bad-apple-video-l2b-quality`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2b-quality) | 1x2 | All-corner electrical repair after global routing, then L2bq: a perceptual coordinate-descent encoder for the same decoder | 512 frames | L2bq not built; the earlier commits built as `more-l2b-safe` and `more-l2b-grt`, both precheck 13/13 | research | not tested (no routed layout) |
| `bad-apple-video-l2b-xfade` | 1x2 | No commits of its own: its tip (d3a54f4) is the electrical-repair commit of `bad-apple-video-l2b-quality`; not published separately | | | | same as `bad-apple-video-l2b-quality` |
| [`bad-apple-video-l2-more`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2-more) | 1x2 | L2b with the electrical repair, documented with measured timing margins | 512 frames | `more-l2b-safe`: precheck 13/13, worst setup slack -13.6 ns | alternative | pass: 159 frames (29 whole), 17,555 um2; `more-l2b-safe`; `more-l2b-grt` 159 (14 whole) |
| [`bad-apple-vga-l2b`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-vga-l2b) | 1x2 | L2b in this repository's history | 512 frames | `more-l2b-grt`: precheck 13/13 | alternative | pass: 159 frames (14 whole), 16,122 um2; `more-l2b-grt` |
| [`bad-apple-video-l2b-acc`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2b-acc) | 1x2 | L2bopt: encoder-optimised coefficients for the same decoder (1,180 non-zeros) | 512 frames | `x-l2bopt`: precheck 13/13, worst setup slack -9.7 ns | alternative | pass: 120 frames (16 whole), 16,409 um2; `x-l2bopt` |
| [`bad-apple-video-l2b-sched`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2b-sched) | 1x2 | Scene-cut-aware schedule: a 3-bit duration code per 4-frame group | 512 frames | `x-l2b-sched`: precheck 13/13, worst setup slack -26.8 ns | alternative | pass: 120 frames (6 whole), 15,179 um2; `x-l2b-sched` |
| [`bad-apple-video-l2-576`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-l2-576) | 1x2 | 576 frames; cell padding (GPL 2, DPL 1) makes it route | 576 frames | `s576-pad2`: precheck 13/13, worst setup slack -13.1 ns; unpadded (`more-l2i-grt`) failed detailed routing | alternative | pass: 120 frames (5 whole), 13,611 um2; `s576-pad2` |
| [`bad-apple-video-576opt`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-576opt) | 1x2 | 576 frames with the optimised encoder (L2iopt) | 576 frames | `r576-opt` and `r576-opt-pad`: precheck 13/13 | alternative | pass: 120 frames (14 whole), 12,901 um2; `r576-opt-pad`; `r576-opt` 120 (1 whole) |
| [`bad-apple-video-640`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-640) | 1x2 | 640 real frames with cell padding | 640 frames | `s640-pad`: precheck 13/13, worst setup slack -13.3 ns | alternative | pass: 166 frames (18 whole), 14,922 um2 |
| [`bad-apple-video-768`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-768) | 1x2 | 768 real frames with cell padding | 768 frames | `s768-pad`: precheck 13/13, worst setup slack -20.4 ns | alternative | pass: 159 frames (4 whole), 8,714 um2 |
| [`bad-apple-video-t1`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-t1) | 1x2 | T=1: every frame coded on its own and cut-timed on 1/30 s moments with a duration table | 346 frames | `t1`: routed with 0 DRC, LVS and antenna errors; precheck not run | research | pass: 168 frames (11 whole), 11,432 um2; the unmodified `t1` also passes 13/13 |

## Segment reuse

A small set of stored frames reused over timed segments, chosen so that no moment of the video falls below 75% pixel accuracy. These were dropped after reviewing the chip-simulation videos.

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple-video-seg56`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-seg56) | 1x2 | 56 stored frames over 237 timed segments; boundaries fire 300 song ticks early so the vertical-blank latch shows each segment on time | 56 frames of 16x12, 237 segments | `seg56` and `seg56b` (with the 300-tick lead): precheck 13/13 | dropped | pass: 120 frames (48 whole), 19,801 um2 |
| [`bad-apple-video-seg56b-artfull`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-seg56b-artfull) | 1x2 | `seg56` plus a full-tile Metal4 art band macro placed before routing | 56 frames + 483 art frames of 32x24 | `seg56b-artfull`: precheck 13/13 | dropped | has its own art band; base `seg56b` pass: 120 frames (36 whole), 19,966 um2 |
| [`bad-apple-video-segN`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-segN) | 1x2 | Generator and widths sized from the data for any frame and segment count; optional horizontal-delta frame ROM | 56 frames, 237 segments (committed ROM) | Not built | dropped | not tested (no routed layout) |
| `bad-apple-video-floor75` | 1x2 | Same commit as `bad-apple-video-640`; the 75%-floor video is on `bad-apple-video-seg56`. Not published separately | | | | same as `bad-apple-video-640` |

## Clips

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple-video-clip`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-clip) | 1x2 | Clip mode: one chorus played on a song-locked loop at a higher frame rate (work in progress, continued on `bad-apple-video-final`) | 120 keyframes (15 s at 8 fps) | `clip-s56-l15-f8`: precheck 13/13 | research | pass: 120 frames (19 whole), 14,108 um2 |
| [`bad-apple-video-final`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-final) | 1x2 | Integrated design (lean song engine, smooth edges, synth audio, clip mode) with a clip ROM | 100 keyframes (10 s at 10 fps) | `final-clip-10s-10fps`: precheck 13/13; the full-song 106-keyframe mode (`final-full-106`) also 13/13; 15 s clips at 6, 8 and 10 fps failed routing and 10 s at 15 fps failed placement | alternative | pass: 175 frames (5 whole), 10,090 um2; `final-full-106` 120 (1 whole) |
| `bad-apple-clip-hires` | 1x2 | Higher resolution and variable frame rate for a short clip: 32x24 cells (64x48 after Scale2x), a new keyframe pushed whenever the source changes by more than a threshold (13.9%), each held for a stored 1-30 video frames; clip song with the original player's reset state, looped; `&deepsyn`-optimised ROM (method from mongj/tiny-apple) | 44 keyframes of 32x24 over 10 s (55-65 s, 4.4 per second on average) | `k44d66`: 0 routing DRC, Magic DRC, LVS and antenna errors, worst setup slack -17.7 ns (slow corner, ROM multicycle paths); precheck not run; 46, 48 and 56 keyframes over Metal3 capacity | research | not tested |

## Electrical and routing experiments

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple-video-fanout`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-fanout) | 1x2 | Why 131 keyframes is the ceiling: a vsync-gated ROM address plus `AREA 3` synthesis to cut the resizer's fanout buffering; the tip returns to 131 and documents the numbers | 150 to 220 keyframes tried | Placement then passes up to 220 keyframes (`fanout-rtl-g-a3d65-220`), but global routing puts Metal3 at 109% at 150 keyframes (`fanout-rtl-g-a3d76-150`) | dropped | not tested (no routed layout) |
| [`bad-apple-video-kf150-a0`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-kf150-a0) | 1x2 | The gated 150-keyframe ROM with `AREA 0` synthesis | 150 keyframes of 16x12 | `x-kf150-a`: failed detailed routing (10,070 violations) | dropped | not tested (no routed layout) |
| [`bad-apple-video-macro`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-macro) | 1x2 | `video_core` (L2b decoder) hardened on its own as a GF180 macro | 512 frames (L2b) | Macro run: 240.8 x 305.76 um, 0 DRC, 0 LVS; not integrated into a tile | research | not tested (macro only, not a tile) |
| [`bad-apple-video-synth`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-video-synth) | 1x2 | Synth audio mode on `ui[2]`: 25% pulse, per-note decay and a sigma-delta DAC; `ui[2] = 0` stays bit-exact with TT03 | 106 keyframes of 16x12 | `synth-s52`: precheck 13/13 | alternative | pass: 127 frames (17 whole), 13,335 um2 |

## 2x2 capacity research

How far keyframes scale on a 2x2 tile with main's design and build recipe.

| Branch | Tiles | What it tries | Frames / resolution | Result | Verdict | Art test |
|---|---|---|---|---|---|---|
| [`bad-apple-2x2-k262`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-2x2-k262) | 2x2 | Twice main's keyframes | 262 keyframes of 16x12 | `2x2-k262`: Metal3 96.8% at global routing; detailed routing stalled after 33 passes (best 2,660 violations) | research | not tested (routing failed) |
| [`bad-apple-2x2-k290`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-2x2-k290) | 2x2 | Midpoint between 262 and 340 keyframes | 290 keyframes of 16x12 | Prepared, not built | research | not tested (not built) |
| [`bad-apple-2x2-k340`](https://github.com/pcider/tt-bad-apple-art/tree/bad-apple-2x2-k340) | 2x2 | Upper probe | 340 keyframes of 16x12 | `2x2-k340-grt`: stopped at global routing, Metal3 109.6% | research | not tested (routing failed) |
