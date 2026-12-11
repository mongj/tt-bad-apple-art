/*
 * Copyright (c) 2026 cider
 * SPDX-License-Identifier: Apache-2.0
 *
 * Bad Apple!! clip, song + video in gates, for Tiny Tapeout GF180 (1x2 tile).
 * Ten seconds of the PV at 64x48 with the matching stretch of the song,
 * looped. No memory: the pictures and the melody are logic gates.
 *
 *   clk        25.175 MHz (VGA pixel clock)
 *   ui[0]      pause (1 = freeze song and video; VGA keeps running)
 *   uo[7:0]    Tiny VGA PMOD {HSYNC, B0, G0, R0, VSYNC, B1, G1, R1}
 *   uio[7]     1-bit audio (TT Audio PMOD), uio[6] inverted copy
 *
 * Video: keyframes of CELLS_W x CELLS_H cells, drawn with Scale2x/EPX corner
 * rounding as 2W x 2H dots of DOT_PX x DOT_PX pixels (64x48 dots of 10 px).
 * A keyframe is not shown for a fixed time: tools/gen_clip.py pushes a new
 * one whenever the source has changed by more than a threshold since the
 * last, and stores how many video frames (1/30 s = 2 VGA frames = 400 song
 * ticks) each is held. Music and picture share that one time base. After
 * the last keyframe the clip starts again, song included.
 *
 * Song: the lean rewrite of shadow1229's TT03 player (src/song.v); reset
 * loads the original player's state at the clip's first tick, so the chip
 * plays exactly what the original plays from there.
 */

`default_nettype none

module tt_um_pcider_bad_apple_vga (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs (Tiny VGA PMOD)
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path (audio on [7:6])
    output wire [7:0] uio_oe,   // IOs: Enable path (1 = output)
    input  wire       ena,      // always 1 when the design is powered
    input  wire       clk,      // 25.175 MHz system / VGA pixel clock
    input  wire       rst_n     // active-low reset
);

  wire rst   = ~rst_n;
  wire pause = ui_in[0];

  // ------------------------------------------------ clip (tools/gen_clip.py) --
  // tools/gen_clip.py writes the tables and checks every value here.
  localparam integer CELLS_W       = 32;   // keyframe cells
  localparam integer CELLS_H       = 24;
  localparam integer DOT_PX        = 10;   // px per dot; a cell is 2x2 dots
  localparam integer KF_BITS       = 6;
  localparam integer HOLD_BITS     = 5;
  localparam integer ROW_BITS      = 5;
  localparam integer PHRASE_BITS   = 3;
  localparam integer SONG_NOTE0    = 5;
  localparam integer HIGHKEY_FROM  = 81;
  localparam integer SONG_CYCLE0   = 0;
  localparam integer SONG_TICKS0   = 1555;
  localparam integer SONG_COUNTER0 = 37;
  localparam integer SONG_SPEAKER0 = 1;

  localparam integer DOTS_W = 2 * CELLS_W;
  localparam integer DOTS_H = 2 * CELLS_H;
  localparam integer DX_BITS = $clog2(DOTS_W + 1);
  localparam integer DY_BITS = $clog2(DOTS_H + 1);
  localparam integer SUB_BITS = $clog2(DOT_PX);
  localparam integer LX_BITS = $clog2(CELLS_W);

  // ----------------------------------------------------------- VGA timing --
  // 640x480 @ 60 Hz: 800 x 525 pixel clocks.
  reg [9:0] hx;  // 0..799
  reg [9:0] vy;  // 0..524

  wire line_end  = (hx == 10'd799);
  wire frame_end = (vy == 10'd524);

  always @(posedge clk or posedge rst) begin
    if (rst) begin
      hx <= 10'd0;
      vy <= 10'd0;
    end else begin
      hx <= line_end ? 10'd0 : hx + 10'd1;
      if (line_end) vy <= frame_end ? 10'd0 : vy + 10'd1;
    end
  end

  wire hsync   = !((hx >= 10'd656) && (hx < 10'd752));
  wire vsync   = !((vy == 10'd490) || (vy == 10'd491));
  wire visible = (hx < 10'd640) && (vy < 10'd480);

  // ---------------------------------------------------------------- song --
  // Song tick from the VGA line rate: 8 ticks every 21 lines,
  // 31,468.75 * 8 / 21 = 11,988 Hz (0.1% under the TT03 player's 12 kHz).
  // 1050 lines (two VGA frames, one video frame) are exactly 400 ticks.
  wire       run;       // not paused
  wire       restart;   // the last keyframe has been shown: play the clip again
  reg  [4:0] song_acc;
  wire [4:0] acc_sum = song_acc + 5'd8;
  wire       acc_hit = (acc_sum >= 5'd21);
  wire       song_ce = run && line_end && acc_hit;

  always @(posedge clk) begin
    if (rst || restart)       song_acc <= 5'd0;
    else if (run && line_end) song_acc <= acc_hit ? acc_sum - 5'd21 : acc_sum;
  end

  wire                   speaker;
  wire [PHRASE_BITS-1:0] phrase;
  wire [2:0]             note;

  bad_apple_song #(
      .PHRASE_BITS (PHRASE_BITS),
      .NOTE0       (SONG_NOTE0),
      .HIGHKEY_FROM(HIGHKEY_FROM),
      .CYCLE0      (SONG_CYCLE0),
      .TICKS0      (SONG_TICKS0),
      .COUNTER0    (SONG_COUNTER0),
      .SPEAKER0    (SONG_SPEAKER0)
  ) song_i (
      .clk    (clk),
      .rst    (rst || restart),
      .ce     (song_ce),
      .speaker(speaker),
      .phrase (phrase),
      .note   (note)
  );

  // ------------------------------------------------------------ keyframe --
  // A video frame is two VGA frames. vid_tick marks the end of each, at the
  // start of vertical blanking, so a new keyframe is in place long before
  // the next frame's first row is fetched. Keyframe kf is shown for
  // hold(kf) + 1 video frames; after the last one the clip restarts.
  reg                  vid_half;  // second VGA frame of the video frame
  reg  [KF_BITS-1:0]   kf;
  reg  [HOLD_BITS-1:0] shown;     // video frames of this keyframe already shown
  wire [HOLD_BITS-1:0] kf_hold;
  wire                 kf_last;

  assign run = !pause;
  wire vblank_start = line_end && (vy == 10'd479);
  wire vid_tick     = run && vblank_start && vid_half;
  wire kf_done      = vid_tick && (shown == kf_hold);
  assign restart    = kf_done && kf_last;

  video_hold hold_i (.k(kf), .hold(kf_hold), .last(kf_last));

  always @(posedge clk) begin
    if (rst) begin
      vid_half <= 1'b0;
      kf       <= {KF_BITS{1'b0}};
      shown    <= {HOLD_BITS{1'b0}};
    end else begin
      if (run && vblank_start) vid_half <= !vid_half;
      if (kf_done) begin
        kf    <= kf_last ? {KF_BITS{1'b0}} : kf + 1'b1;
        shown <= {HOLD_BITS{1'b0}};
      end else if (vid_tick) begin
        shown <= shown + 1'b1;
      end
    end
  end

  // ---------------------------------------------------- dot coordinates --
  // dx: dot column (hx / DOT_PX) while visible. dy: dot row of the *next*
  // line from hx = 700 on, of this line before that; DOTS_H in vertical
  // blanking. Advancing dy in horizontal blanking moves the ROM address
  // there, so the ROM output is settled long before the next visible pixel.
  reg [SUB_BITS-1:0] xs, ys;
  reg [DX_BITS-1:0]  dx;
  reg [DY_BITS-1:0]  dy;
  wire row_step = (hx == 10'd700);

  always @(posedge clk) begin
    if (rst) begin
      xs <= 0;
      dx <= 0;
      ys <= 0;
      dy <= 0;
    end else begin
      if (line_end) begin
        xs <= 0;
        dx <= 0;
      end else if (hx < 10'd640) begin
        if (xs == DOT_PX - 1) begin
          xs <= 0;
          dx <= dx + 1'b1;
        end else begin
          xs <= xs + 1'b1;
        end
      end
      if (row_step) begin
        if (frame_end) begin                 // next line is line 0
          ys <= 0;
          dy <= 0;
        end else if (vy >= 10'd479) begin    // next line is in vertical blanking
          ys <= 0;
          dy <= DOTS_H[DY_BITS-1:0];
        end else if (ys == DOT_PX - 1) begin
          ys <= 0;
          dy <= dy + 1'b1;
        end else begin
          ys <= ys + 1'b1;
        end
      end
    end
  end

  // ------------------------------------------------------------ picture --
  // EPX needs the cell row above or below as well as the current one. One
  // register holds the previous cell row, and the ROM is addressed half a
  // cell ahead, so the pair (register, ROM) is always (r, r+1):
  //   top half of cell row r+1  : centre = ROM (r+1), vertical neighbour = reg (r)
  //   bottom half of cell row r : centre = reg (r),   vertical neighbour = ROM (r+1)
  // Row 0's top half and the last row's bottom half see their own row as
  // the neighbour (edges replicate). In vertical blanking the ROM reads row 0.
  wire [DY_BITS-1:0]  dy1     = dy + 1'b1;
  wire [ROW_BITS-1:0] rom_row = (dy == DOTS_H)     ? {ROW_BITS{1'b0}} :
                                (dy == DOTS_H - 1) ? CELLS_H[ROW_BITS-1:0] - 1'b1 :
                                                     dy1[ROW_BITS:1];
  wire [CELLS_W-1:0]  rom_bits;

  video_rom rom_i (
      .k   (kf),
      .row (rom_row),
      .bits(rom_bits)
  );

  // Latch row r just before the address moves on to r+1 (at the last line
  // of the top half of row r), and row 0 just before line 0.
  reg [CELLS_W-1:0] prev_row;
  wire top_half_ends = (ys == DOT_PX - 1) && !dy[0] && (dy < DOTS_H);
  always @(posedge clk) begin
    if (rst || ((hx == 10'd699) && (top_half_ends || frame_end))) prev_row <= rom_bits;
  end

  // EPX on the four cells around this dot: the centre, its horizontal
  // neighbour, its vertical neighbour and the diagonal. If the three
  // neighbours agree the dot takes their value, else the centre's.
  wire               y_half  = dy[0];
  wire               x_half  = dx[0];
  wire [LX_BITS-1:0] lx      = dx[LX_BITS:1];
  // rows shifted by one cell towards this dot's side (edge replicated)
  wire [CELLS_W-1:0] prev_sh = x_half ? {prev_row[CELLS_W-1], prev_row[CELLS_W-1:1]}
                                      : {prev_row[CELLS_W-2:0], prev_row[0]};
  wire [CELLS_W-1:0] rom_sh  = x_half ? {rom_bits[CELLS_W-1], rom_bits[CELLS_W-1:1]}
                                      : {rom_bits[CELLS_W-2:0], rom_bits[0]};
  wire p_c = prev_row[lx];  // previous row, this column
  wire p_n = prev_sh[lx];   // previous row, neighbour column
  wire r_c = rom_bits[lx];  // ROM row, this column
  wire r_n = rom_sh[lx];    // ROM row, neighbour column
  // y_half: centre is p_c (neighbours p_n, r_c, r_n); else centre is r_c
  wire c_px  = y_half ? p_c : r_c;
  wire agree = (p_n == r_n) && (y_half ? (r_c == r_n) : (p_c == p_n));
  wire dot   = agree ? r_n : c_px;

  // ------------------------------------------------------------- outputs --
  reg px_o, hs_o, vs_o;
  always @(posedge clk) begin
    px_o <= visible && dot;
    hs_o <= hsync;
    vs_o <= vsync;
  end

  assign uo_out  = {hs_o, px_o, px_o, px_o, vs_o, px_o, px_o, px_o};
  assign uio_out = {speaker, ~speaker, 6'b0};
  assign uio_oe  = 8'b1100_0000;

  wire _unused = &{ena, ui_in[7:1], uio_in, phrase, note, 1'b0};

endmodule

`default_nettype wire
