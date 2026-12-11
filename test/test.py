# SPDX-License-Identifier: Apache-2.0
#
# Chip-level tests for the Bad Apple!! clip (cocotb, Icarus).
#   test_vga_sync      640x480 @ 60 Hz hsync/vsync timing
#   test_keyframes     the picture drawn for several keyframes matches the
#                      Scale2x model of tools/clip.json, dot by dot (64x48)
#                      (RTL only beyond keyframe 0: forces the keyframe counter)
#   test_audio_pause   the speaker toggles, and ui[0] freezes it
#   test_clip_loop     after the last keyframe's hold, the clip starts again:
#                      keyframe 0 and the song's first note (RTL only)
#
# The song is checked tick for tick against the TT03 player by test/song_tb.v,
# and the keyframe schedule over the whole clip by test/clip_tb.v.

import json
import os

import cocotb
from cocotb.clock import Clock
from cocotb.handle import Force, Release
from cocotb.triggers import ClockCycles, ReadOnly, RisingEdge

H_TOTAL, V_TOTAL = 800, 525
GL = os.environ.get("GATES") == "yes"
HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(HERE, "..", "tools", "clip.json")) as f:
    CLIP = json.load(f)
CW, CH = CLIP["cells_w"], CLIP["cells_h"]   # cells; the chip draws 2CW x 2CH dots of DOT px
DOT = 640 // (2 * CW)
KEYFRAMES = [[[int(c) for c in kf[CW * y:CW * y + CW]] for y in range(CH)] for kf in CLIP["keyframes_cells"]]


def scale2x(kf):
    """Dots as the chip draws them: EPX with edge replication."""
    h, w = len(kf), len(kf[0])

    def at(y, x):
        return kf[min(max(y, 0), h - 1)][min(max(x, 0), w - 1)]

    out = [[0] * (2 * w) for _ in range(2 * h)]
    for y in range(h):
        for x in range(w):
            for dy in (0, 1):
                for dx in (0, 1):
                    hn = at(y, x + (1 if dx else -1))
                    vn = at(y + (1 if dy else -1), x)
                    dn = at(y + (1 if dy else -1), x + (1 if dx else -1))
                    out[2 * y + dy][2 * x + dx] = hn if (hn == vn == dn) else kf[y][x]
    return out


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 40, unit="ns").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1


def hsync(dut):
    return int(dut.uo_out.value) >> 7 & 1


def vsync(dut):
    return int(dut.uo_out.value) >> 3 & 1


def pixel(dut):
    v = int(dut.uo_out.value)
    return v & 0x77  # all six colour bits


async def sync_to_vsync(dut):
    """Return once the output shows position (0, 490): the first vsync-low pixel."""
    await RisingEdge(dut.clk)
    await ReadOnly()
    while vsync(dut) == 0:
        await RisingEdge(dut.clk)
        await ReadOnly()
    while vsync(dut) == 1:
        await RisingEdge(dut.clk)
        await ReadOnly()


class Beam:
    """Steps the simulation to given (x, y) positions of the outgoing picture."""

    def __init__(self, dut):
        self.dut = dut
        self.pos = 490 * H_TOTAL  # after sync_to_vsync

    async def goto(self, x, y, frames_ahead=0):
        target = (y * H_TOTAL + x) + frames_ahead * H_TOTAL * V_TOTAL
        while target <= self.pos:
            target += H_TOTAL * V_TOTAL
        await ClockCycles(self.dut.clk, target - self.pos)
        await ReadOnly()
        self.pos = target % (H_TOTAL * V_TOTAL)


@cocotb.test()
async def test_vga_sync(dut):
    await start(dut)
    await sync_to_vsync(dut)
    beam = Beam(dut)
    for x, want in [(0, 1), (655, 1), (656, 0), (751, 0), (752, 1), (799, 1)]:
        await beam.goto(x, 100)
        assert hsync(dut) == want, f"hsync at x={x} is {hsync(dut)}, want {want}"
    for y, want in [(489, 1), (490, 0), (491, 0), (492, 1), (524, 1), (0, 1)]:
        await beam.goto(10, y)
        assert vsync(dut) == want, f"vsync at y={y} is {vsync(dut)}, want {want}"
    for x, y in [(640, 100), (799, 300), (100, 480), (300, 524)]:
        await beam.goto(x, y)
        assert pixel(dut) == 0, f"pixel lit in blanking at ({x}, {y})"


async def check_picture(dut, beam, k):
    want = scale2x(KEYFRAMES[k])
    bad = 0
    for dy in range(2 * CH):
        for dx in range(2 * CW):
            await beam.goto(dx * DOT + DOT // 2, dy * DOT + DOT // 2)
            got = 1 if pixel(dut) == 0x77 else 0
            assert pixel(dut) in (0, 0x77), "colour bits disagree"
            if got != want[dy][dx]:
                bad += 1
    rows = ["".join("#" if c else "." for c in r) for r in want]
    assert bad == 0, f"keyframe {k}: {bad} dots differ; expected\n" + "\n".join(rows)
    dut._log.info(f"keyframe {k}: all {4 * CW * CH} dots match")


@cocotb.test()
async def test_keyframes(dut):
    await start(dut)
    await sync_to_vsync(dut)
    beam = Beam(dut)
    # keyframe 0 straight after reset
    await beam.goto(0, 0, frames_ahead=1)
    await check_picture(dut, beam, 0)
    if GL:
        return
    n = len(KEYFRAMES)
    for k in sorted({1, n // 4, n // 2, (3 * n) // 4, n - 1}):
        await RisingEdge(dut.clk)
        beam.pos = (beam.pos + 1) % (H_TOTAL * V_TOTAL)
        dut.user_project.kf.value = Force(k)
        # let a whole frame pass so the row register holds the new picture
        await beam.goto(0, 0, frames_ahead=1)
        await check_picture(dut, beam, k)
    await RisingEdge(dut.clk)
    dut.user_project.kf.value = Release()


@cocotb.test()
async def test_audio_pause(dut):
    await start(dut)
    assert (int(dut.uio_oe.value) & 0xC0) == 0xC0, "audio pins not driven"

    async def toggles(cycles):
        n = 0
        await RisingEdge(dut.clk)
        await ReadOnly()
        last = int(dut.uio_out.value) >> 7 & 1
        for _ in range(cycles // 100):
            await ClockCycles(dut.clk, 100)
            await ReadOnly()
            out = int(dut.uio_out.value)
            assert (out >> 7 & 1) != (out >> 6 & 1), "uio[6] is not the inverse of uio[7]"
            if (out >> 7 & 1) != last:
                n += 1
                last = out >> 7 & 1
        return n

    playing = await toggles(3_000_000)  # 0.12 s of song
    assert playing > 10, f"speaker toggled only {playing} times"
    await RisingEdge(dut.clk)
    dut.ui_in.value = 1
    paused = await toggles(200_000)
    assert paused == 0, f"speaker toggled {paused} times while paused"
    dut._log.info(f"speaker toggled {playing} times playing, {paused} paused")


@cocotb.test(skip=GL)
async def test_clip_loop(dut):
    await start(dut)
    await sync_to_vsync(dut)
    beam = Beam(dut)
    top = dut.user_project
    last = len(KEYFRAMES) - 1
    # let the song move on from its reset position, then jump to the final
    # video frame of the last keyframe
    await beam.goto(0, 0, frames_ahead=1)
    await RisingEdge(dut.clk)
    beam.pos = (beam.pos + 1) % (H_TOTAL * V_TOTAL)
    top.kf.value = last
    top.shown.value = CLIP["holds"][-1] - 1
    top.song_i.phrase.value = CLIP["last_phrase"]
    # two VGA frames: the last video frame ends and the clip starts again
    await beam.goto(0, 0, frames_ahead=2)
    assert int(top.kf.value) == 0, "clip did not restart after the last keyframe"
    assert int(top.shown.value) == 0
    assert int(top.song_i.phrase.value) == 0, "song did not restart with the clip"
    assert int(top.song_i.note.value) == CLIP["params"]["SONG_NOTE0"]
    await check_picture(dut, beam, 0)
