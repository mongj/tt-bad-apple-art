# Tests

From the repository root unless noted. Needs iverilog and, for cocotb, `pip install -r test/requirements.txt`.

| Command | What it checks |
|---|---|
| `cd test && make -B` | cocotb on the chip: VGA sync timing; six keyframes drawn dot by dot (all 64x48 dots) against the Scale2x model of `tools/clip.json`; audio toggles, `uio[6]` is its inverse, and `ui[0]` pauses it; after the last keyframe the clip and the song start again |
| `bash test/run_checks.sh` | The whole clip: the song bitstream against the verbatim TT03 player (`test/tt03_player_ref.v`) on every tick, and the keyframe shown in every video frame over two passes against `tools/clip.json` |
| `bash tools/sim_video/run.sh` | Plays two passes in Verilator, writes `.scratch/sim/clip_sim.mp4` with sound, checks every keyframe held for 4 or more video frames pixel for pixel, and a pause test |

Gate-level: copy the hardened netlist to `test/gate_level_netlist.v` and run `make -B GATES=yes` (keyframe 0 and audio only; the other tests force internal registers).
