`default_nettype none
`timescale 1ns / 1ps

// Song check, one clock per 12 kHz tick (ce = 1): src/song.v with the clip's
// tables (src/song_rom.v) plays the same bitstream as the verbatim TT03 player
// (test/tt03_player_ref.v) on every tick of the clip. The reference starts
// from the top of the song; the DUT leaves reset +skip ticks later, at the
// song position its reset state stands for (the whole player state there,
// so every tick is compared, the first included).
//
//   +skip=<ticks>   song_start_tick from tools/clip.json (default 0)
//   +end=<ticks>    ticks to compare: end_tick from tools/clip.json
//   +notes=<file>   also write the tick at which each (phrase, note) starts
//                   (tools/song_notes.csv; build with the full tables,
//                   tools/song_rom_full.v, and -DPHRASE_BITS=8 for the whole song)
//
// Run (values: the params and ticks in tools/clip.json):
//      iverilog -g2005 -DPHRASE_BITS=4 -DNOTE0=5 -DHIGHKEY_FROM=81 -DCYCLE0=0 -DTICKS0=1555 \
//        -DCOUNTER0=37 -DSPEAKER0=1 -o song.vvp test/song_tb.v test/tt03_player_ref.v src/song.v src/song_rom.v
//      vvp song.vvp +skip=660000 +end=180000
`ifndef PHRASE_BITS
`define PHRASE_BITS 5
`endif
`ifndef NOTE0
`define NOTE0 0
`endif
`ifndef HIGHKEY_FROM
`define HIGHKEY_FROM 129
`endif
`ifndef CYCLE0
`define CYCLE0 0
`endif
`ifndef TICKS0
`define TICKS0 2047
`endif
`ifndef COUNTER0
`define COUNTER0 0
`endif
`ifndef SPEAKER0
`define SPEAKER0 0
`endif
module song_tb;
  localparam integer PB = `PHRASE_BITS;
  reg clk = 1'b0;
  reg rst = 1'b1;      // reference
  reg dut_rst = 1'b1;
  always #5 clk = ~clk;

  wire [7:0] ref_out;
  tt03_ref_player ref_i (.io_in({6'b0, rst, clk}), .io_out(ref_out));

  wire          speaker;
  wire [PB-1:0] phrase;
  wire [2:0]    note;
  bad_apple_song #(.PHRASE_BITS(PB), .NOTE0(`NOTE0), .HIGHKEY_FROM(`HIGHKEY_FROM), .CYCLE0(`CYCLE0),
                 .TICKS0(`TICKS0), .COUNTER0(`COUNTER0), .SPEAKER0(`SPEAKER0)) dut (
      .clk(clk), .rst(dut_rst), .ce(1'b1), .speaker(speaker), .phrase(phrase), .note(note));

  integer t = 0, mism = 0, toggles = 0, fd = 0, end_t, skip, i;
  reg [PB+2:0] last_pos = {(PB+3){1'b1}};
  reg prev = 1'b0;
  reg [8*256-1:0] notes_file;

  initial begin
    if (!$value$plusargs("end=%d", end_t)) end_t = 212000;
    if (!$value$plusargs("skip=%d", skip)) skip = 0;
    if ($value$plusargs("notes=%s", notes_file)) begin
      fd = $fopen(notes_file, "w");
      $fdisplay(fd, "# phrase,note,tick  (song tick at which each song position starts; written by test/song_tb.v)");
    end
    repeat (3) @(posedge clk);
    #1 rst = 1'b0;
    for (i = 0; i < skip; i = i + 1) @(posedge clk);
    dut_rst = 1'b0;
  end

  always @(posedge clk) if (!dut_rst) begin
    if ({phrase, note} != last_pos) begin
      if (fd != 0) $fdisplay(fd, "%0d,%0d,%0d", phrase, note, t);
      last_pos <= {phrase, note};
    end
    if (speaker !== ref_out[0]) begin mism = mism + 1; if (mism <= 5) $display("mismatch at tick %0d: dut %b ref %b", t, speaker, ref_out[0]); end
    if (speaker != prev) toggles = toggles + 1;
    prev = speaker;
    t = t + 1;
    if (t == end_t) begin
      $display("song: %0d ticks, %0d toggles, %0d mismatches vs TT03", t, toggles, mism);
      if (fd != 0) $fclose(fd);
      if (mism == 0 && toggles > 1000) $display("PASS");
      else $display("FAIL");
      $finish;
    end
  end
endmodule
