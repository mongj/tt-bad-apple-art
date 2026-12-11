<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

Ten seconds of the *Bad Apple!!* PV (55 s to 65 s) at 64x48, with the matching stretch of the TT03 chiptune, looped, from a 1x2 GF180 tile with no memory: the 44 pictures, their hold times and the melody are all logic gates.

![Source (left) and chip output (right), in real time](preview.gif)

### When a new picture is pushed

There is no fixed frame rate. `tools/gen_clip.py` walks the clip one source frame (1/30 s) at a time and compares the frame with the picture on screen, on the chip's own 64x48 dot grid. When they differ on more than a threshold fraction of the dots, a new keyframe is pushed at that frame. The threshold is the smallest for which the keyframes fit on the tile: 13.9% gives 44 keyframes for the 300 video frames of the clip. Still moments are held for up to a second; scene cuts and fast motion get a new picture every 1/30 s. On average that is 4.4 new pictures a second, against 0.8 on `main`.

Each picture is then fitted to the frames it stands for: the cell majority over its run, then single cells flipped wherever that lowers the error through Scale2x by more than 12 dot-frames (smaller gains cost more gates than they are worth). Against the 80x60 source, 7.2% of the screen differs on average and never more than 12.2%.

| Hold (video frames of 1/30 s) | 1 | 2-3 | 4-8 | 10-16 | 29-30 |
|---|---|---|---|---|---|
| Keyframes | 4 | 11 | 19 | 8 | 2 |

### Drawing

* **Scale2x.** Each keyframe is 32x24 cells. Each cell is drawn as 2x2 dots of 10x10 pixels with EPX corner rounding (a dot takes its horizontal, vertical and diagonal neighbours' value when all three agree), giving 64x48 dots with rounded silhouettes that fill the 640x480 screen.
* **One row register.** EPX needs the cell row above or below. A 32-bit register holds the previous cell row and the ROM is addressed half a cell ahead, so register and ROM always hold rows r and r+1.
* **ROM address in blanking.** The dot-row counter steps at pixel 700 of each line, in horizontal blanking, so the ROM output has 100+ clocks to settle before the next visible pixel, and keyframes change at the start of vertical blanking.
* **Hold times.** The chip counts video frames (two VGA frames = 1050 lines = exactly 400 song ticks) and moves to the next keyframe after its stored hold. After the last keyframe it starts again at keyframe 0 and resets the song to its first tick.

### Song

The lean rewrite of shadow1229's TT03 player (33 flip-flops), with its tables cut down to the clip: phrases 48 to 54, 23 notes. The clip starts at 55.000 s, in the middle of a note; reset (and every loop) loads the original player's whole state at that moment, so the speaker bitstream is identical, tick for tick, to the original over all 120,000 ticks of the clip (`test/run_checks.sh`). The song tick is taken from the VGA line rate, 8 ticks every 21 lines (11,988 Hz, 0.1% under TT03's 12 kHz), which keeps it locked to the video.

### What fits

The picture table decides everything, and on this tile Metal3, the only horizontal routing layer, binds first. Global-routing Metal3 usage with the build recipe in `src/config.json`:

| Clip | Picture table (synthesis) | Metal3 | Result |
|---|---|---|---|
| 56 keyframes, `&deepsyn` | 31.8k um2 | 109.8% | detailed routing stuck at 9,979 violations |
| 56 keyframes, plain table | 36.4k um2 | 117.0% | not routed |
| 48 keyframes, `&deepsyn` | 28.0k um2 | 101.7% | not routed |
| 46 keyframes, `&deepsyn` (15 min) | 26.1k um2 | 99.6% | not routed |
| **44 keyframes, `&deepsyn`** | **25.7k um2** | **92.0%** | routed at placement density 66: 0 DRC, LVS and antenna errors |

At the same table area, 20x15 cells reach about 80 keyframes over 15 s and 40x30 under 40; 32x24 is the best error for the area that still gives several new pictures a second. `tools/optimize_rom.py` runs ABC's `&deepsyn` on the table for 10 minutes and checks the netlist against the readable tables on every address the chip reads; it is 12% smaller than the plain table and routes better (110% against 117% Metal3 at 56 keyframes). `SYNTH_HIERARCHY_MODE = deferred_flatten` keeps the flow from re-optimising it into the top level.

Global-routing estimates are only a guide at this fill: the 44-keyframe design left 2 shorts after 43 detailed-routing passes at placement density 68 (92.0% Metal3), and routed cleanly at both 66 and 70 (97.2% and 98.8%). Local build at density 66 (LibreLane 3.0.14, Tiny Tapeout GF flow): 0 routing DRC, Magic DRC, LVS and antenna errors, 66.2% of the core in cells, 7,316 instances. The Tiny Tapeout precheck has not been run on it yet.

Timing at 25.175 MHz: +10.5 ns setup slack at the typical corner (25 C, 3.3 V); the slow corner (125 C, 3.0 V) misses by 17.7 ns (21.1 ns with maximum wire RC). Every failing path starts at the dot-row counter and runs through the picture ROM to the pixel or row register. That counter changes only at pixel 700, in horizontal blanking, and the ROM output is not used before the next line's first visible pixel 100 clocks later, so these are multicycle paths that STA without multicycle constraints counts as single-cycle.

## Pinout

| Pin | Direction | Function |
|---|---|---|
| `ui[0]` | Input | `pause` (1 freezes song and video together; VGA sync keeps running) |
| `ui[7:1]` | Input | Unused |
| `uo[0]` | Output | Tiny VGA `R1` |
| `uo[1]` | Output | Tiny VGA `G1` |
| `uo[2]` | Output | Tiny VGA `B1` |
| `uo[3]` | Output | Tiny VGA `VSYNC` (active low) |
| `uo[4]` | Output | Tiny VGA `R0` |
| `uo[5]` | Output | Tiny VGA `G0` |
| `uo[6]` | Output | Tiny VGA `B0` |
| `uo[7]` | Output | Tiny VGA `HSYNC` (active low) |
| `uio[7]` | Output | 1-bit audio square wave (`audio +`, TT Audio PMOD) |
| `uio[6]` | Output | Inverted 1-bit audio (`audio -`, differential piezo/speaker) |
| `uio[5:0]` | Input (Hi-Z) | Unused (`uio_oe = 8'b1100_0000`) |

All six colour bits (`R1, G1, B1, R0, G0, B0`) are driven identically to produce high-contrast black-and-white silhouettes.

## How to test

1. Plug a **Tiny VGA PMOD** into the `uo` output header and connect a 640x480 VGA monitor.
2. Plug a **TT Audio PMOD** into the `uio` header (uses `uio[7]`), or connect a piezo across `uio[7]` (`audio +`) and `uio[6]` (`audio -`).
3. Set the clock to **25.175 MHz**, set `ui[0] = 0`, and release `rst_n`.
4. The clip plays with its song and loops every 10 s. `ui[0] = 1` pauses both (the monitor stays synced); pulsing `rst_n` restarts the clip.

## External hardware

- [Tiny VGA PMOD](https://github.com/mole99/tiny-vga) on `uo[7:0]`
- [Tiny Tapeout Audio PMOD](https://github.com/MichaelBell/tt-audio-pmod) on `uio[7]` (or a piezo transducer across `uio[7]` and `uio[6]`)

## Credits

- **Song player**: [shadow1229/tt03-bad-apple](https://github.com/shadow1229/tt03-bad-apple) (Apache-2.0), in the lean rewrite on this repository's `main`.
- **Clip machinery**: the clip song, hold-time sequencer, EPX row pipeline and `&deepsyn` ROM step from [mongj/tiny-apple](https://github.com/mongj/tiny-apple).
- **Source frames**: 80x60 1-bit Bad Apple frames from [shadow1229/tt07-vga-player](https://github.com/shadow1229/tt07-vga-player) (Apache-2.0); not in git.
- **Original work**: *Bad Apple!!* shadow-art PV by Anira; song by Alstroemeria Records feat. nomico, from the original by ZUN / Team Shanghai Alice.
