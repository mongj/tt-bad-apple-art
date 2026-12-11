`default_nettype none
`timescale 1ns / 1ps

// Keyframe schedule check over two passes of the clip. The video frame tick
// is forced to every 16th clock (instead of every 840,000), and the
// keyframe and the song position are logged on each tick.
// test/check_clip.py compares the log with tools/clip.json.
// Run: iverilog -g2005 -o clip.vvp test/clip_tb.v src/project.v src/song.v src/song_rom.v src/video_rom.v
//      vvp clip.vvp +out=clip.csv && python3 test/check_clip.py clip.csv
module clip_tb;
  reg clk = 1'b0;
  reg rst_n = 1'b0;
  always #5 clk = ~clk;

  wire [7:0] uo_out, uio_out, uio_oe;
  tt_um_pcider_bad_apple_vga dut (
      .ui_in(8'b0), .uo_out(uo_out), .uio_in(8'b0), .uio_out(uio_out), .uio_oe(uio_oe),
      .ena(1'b1), .clk(clk), .rst_n(rst_n));

  reg [3:0] div = 4'd0;
  always @(posedge clk) div <= div + 4'd1;
  wire tick = rst_n && (div == 4'd15);
  initial force dut.vid_tick = tick;

  integer fd, n = 0, frames;
  reg [8*256-1:0] out;
  initial begin
    if (!$value$plusargs("out=%s", out)) out = "clip.csv";
    if (!$value$plusargs("frames=%d", frames)) frames = 700;
    fd = $fopen(out, "w");
    repeat (4) @(posedge clk);
    rst_n = 1'b1;
  end

  // log the state of each video frame on the clock edge that ends it (values
  // read here are from before the tick: frame n is logged after n ticks).
  // restart: this tick ends the clip and resets the song.
  always @(posedge clk) if (rst_n && div == 4'd15) begin
    $fdisplay(fd, "%0d,%0d,%0d", n, dut.kf, dut.restart);
    n = n + 1;
    if (n == frames) begin $fclose(fd); $finish; end
  end
endmodule
