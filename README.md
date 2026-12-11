![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# Bad Apple!! clip in gates: 64x48, variable frame rate

This repo is a modified fork of https://github.com/pcider/tt-bad-apple-art

A Tiny Tapeout chip (GF180, 1x2 tile) that plays ten seconds of the _Bad Apple!!_ shadow-art PV (55 s to 65 s) at 64x48 on a VGA monitor, with the matching stretch of the melody, looped. Pictures and song are stored entirely in standard-cell logic: no flash, no RAM, nothing external but a monitor and a speaker.

This branch trades length for picture: `main` spreads 175 pictures of 32x24 evenly over the whole 219 s song (one every 1.25 s). Here 44 pictures of 64x48, four times the pixels, cover 10 s, and each is shown for as long as the source stays close to it, from 1/30 s to 1 s (4.4 new pictures a second on average).

![Source (left) and chip (right), in real time](docs/preview.gif)

- [Datasheet: how it works, pinout, how to test](docs/info.md)

## How it works

- **When a new picture is pushed:** `tools/gen_clip.py` walks the clip frame by frame and compares each source frame with the picture on screen. When they differ on more than a threshold fraction of the screen, it pushes a new keyframe at that frame. Still moments cost one keyframe; cuts and fast motion get one every frame. The threshold is the smallest whose keyframes fit on the tile: 13.9% for 44 keyframes. The chip stores each keyframe's hold time (1 to 30 video frames of 1/30 s).
- **Pictures:** 32x24 cells, drawn with Scale2x/EPX corner rounding as 64x48 dots of 10x10 pixels. Each picture is fitted to every source frame it stands for. Against the 80x60 source, 7.2% of the screen differs on average, and never more than 12.2% in any frame. The picture table is optimised by ABC's `&deepsyn` (`tools/optimize_rom.py`) and checked against the readable tables.
- **Song:** the lean TT03 player cut down to the clip (phrases 48 to 54). Reset loads the original player's whole state at 55.000 s, mid-note, so the speaker bitstream is identical tick for tick to the original over the clip. When the last keyframe ends, picture and song start again together.
- **Sync:** one 25.175 MHz clock. The song ticks 8 times every 21 VGA lines (11,988 Hz), and a video frame is exactly two VGA frames = 400 song ticks, so picture and music cannot drift. `ui[0]` pauses both.

## How to test

1. Tiny VGA PMOD on the output header, TT Audio PMOD (or a piezo across `uio[7]` and `uio[6]`) on the bidirectional header.
2. Set the demo board clock to 25.175 MHz, `ui[0] = 0`, and release `rst_n`.
3. The clip and its song play and loop; `ui[0] = 1` pauses, `rst_n` restarts.

Simulation (see [test/README.md](test/README.md)):

```sh
make -C test                      # cocotb: VGA timing, pictures dot by dot, audio, pause, loop
bash test/run_checks.sh           # song against TT03 on every tick; keyframe schedule over two loops
bash tools/sim_video/run.sh       # Verilator: MP4 with sound, frames checked pixel for pixel
```

## Building the clip

Needs `badapple80x60.bin` from [shadow1229/tt07-vga-player](https://github.com/shadow1229/tt07-vga-player) (not included), numpy, Pillow, iverilog and yosys:

```sh
python3 tools/gen_clip.py --frames badapple80x60.bin --start 55 --end 65 --cells 32x24 --keyframes 44
python3 tools/optimize_rom.py --time 600 --seed 1      # tools/video_rom_table.v -> src/video_rom.v
```

`--threshold` fixes the change threshold instead of fitting it to `--keyframes`; `--placement dp` places exactly `--keyframes` keyframes by dynamic programming instead (the method of mongj/tiny-apple), for comparison. The generator checks that `src/project.v`'s geometry, counter widths and song reset state match the tables.

## How much fits

The picture table is the largest block, and Metal3 (the only horizontal routing layer) decides how big it can be. Global-routing Metal3 usage on this tile, with the build recipe in `src/config.json`:

| Clip                         | Picture table (synthesis) | Metal3    | Result                                                            |
| ---------------------------- | ------------------------- | --------- | ----------------------------------------------------------------- |
| 56 keyframes, `&deepsyn`     | 31.8k um2                 | 109.8%    | Detailed routing stuck at 9,979 violations                        |
| 56 keyframes, plain table    | 36.4k um2                 | 117.0%    | Not routed                                                        |
| 48 keyframes, `&deepsyn`     | 28.0k um2                 | 101.7%    | Not routed                                                        |
| 46 keyframes, `&deepsyn`     | 26.1k um2                 | 99.6%     | Not routed                                                        |
| **44 keyframes, `&deepsyn`** | **25.7k um2**             | **92.0%** | **Routed at placement density 66: 0 DRC, LVS and antenna errors** |

The 44-keyframe design left 2 shorts at placement density 68 and routed cleanly at 66, which `src/config.json` now uses. Timing: +10.5 ns setup slack at the typical corner; the slow-corner misses are ROM paths that have 100+ clocks by construction (see the datasheet). The Tiny Tapeout precheck has not been run on this layout yet.

How resolution trades against keyframes, for the same picture-table area (plain synthesis, 55 s to 70 s): 20x15 cells reach 80 keyframes, 32x24 about 50, and 40x30 under 40. 32x24 gave the lowest error that still allows several new pictures a second.

## Experiments

`main` is the full-song design (175 keyframes of 32x24, TTGF26G). Every other design tried is kept on its own branch: more keyframes (165, and 175 with its development history), cut-timed and interlaced keyframes, transform-coded video (256 to 768 real frames), segment reuse, short clips, 1x1 song and Metal4 art tiles, routing experiments and 2x2 capacity builds. [EXPERIMENTS.md](EXPERIMENTS.md) lists them with what each one tries and how its build ended.

## Credits and NOTICE

The song player is a port of [shadow1229/tt03-bad-apple](https://github.com/shadow1229/tt03-bad-apple), originally written by **shadow1229** for Tiny Tapeout TT03. The original design and its Verilog sources are licensed under the **Apache License 2.0**; the ported sources in `src/` retain that licence. See the repository's [LICENSE](LICENSE) file for the full Apache-2.0 text.

Source frames come from [shadow1229/tt07-vga-player](https://github.com/shadow1229/tt07-vga-player). The clip song, the hold-time sequencer, the EPX row pipeline and the `&deepsyn` ROM step come from [mongj/tiny-apple](https://github.com/mongj/tiny-apple), a 1x1 version of this idea. Prior art for video in gates: [spherule-dev/ttihp-bad-apple](https://github.com/spherule-dev/ttihp-bad-apple). _Bad Apple!!_ shadow-art PV by Anira; song by Alstroemeria Records feat. nomico, from the original by ZUN / Team Shanghai Alice.

Learn more about Tiny Tapeout at https://tinytapeout.com.
