/*
 * Copyright (c) 2023 shadow1229, 2026 cider, 2026 mongj
 * SPDX-License-Identifier: Apache-2.0
 *
 * Bad Apple!! melody: the lean 33-flip-flop rewrite of shadow1229's TT03
 * player (the full-song version is src/player.v on main), as adapted for
 * clips in mongj/tiny-apple. Tables: src/song_rom.v, cut down from
 * tools/song_rom_full.v by tools/gen_clip.py.
 *
 * Changes from the full-song player:
 *   - plain clk/rst/ce ports;
 *   - the chip plays one stretch of the song, which may start in the middle
 *     of a note. Reset loads the original player's whole state at the start
 *     of the stretch (note NOTE0 of the phrase that the counter calls 0, and
 *     CYCLE0, TICKS0, COUNTER0, SPEAKER0), so from the first tick on the
 *     player runs exactly as the original does from that point. The phrase
 *     counter is relative to that phrase and PHRASE_BITS wide; src/song_rom.v
 *     holds just those phrases. The top level resets the player again when
 *     the clip loops.
 *   - HIGHKEY_FROM is the relative phrase where the original's high key
 *     section (absolute phrase 129) begins.
 * Over the clip the speaker bitstream is identical to the original from the
 * same point on (checked by test/song_tb.v).
 */

`default_nettype none

module bad_apple_song #(
    parameter integer PHRASE_BITS  = 8,
    parameter integer NOTE0        = 0,
    parameter integer HIGHKEY_FROM = 129,
    parameter integer CYCLE0       = 0,
    parameter integer TICKS0       = 2047,
    parameter integer COUNTER0     = 0,
    parameter integer SPEAKER0     = 0
) (
    input  wire       clk,
    input  wire       rst,
    input  wire       ce,        // 12 kHz song tick
    output reg        speaker,
    output reg  [PHRASE_BITS-1:0] phrase,  // song position, relative to the reset phrase
    output reg  [2:0]             note     // note of the phrase, counts down from 7
);

  reg [1:0]  cycle;
  reg [10:0] ticks;
  reg [7:0]  counter;

  wire [4:0]  phrase_code;
  wire [6:0]  tone;
  wire [7:0]  freq;
  wire [10:0] seed;

  wire is_highkey = ({{(32-PHRASE_BITS){1'b0}}, phrase} >= HIGHKEY_FROM);
  wire last_note  = tone[6];

  song_phrase_rom phrase_rom_i (.a(phrase), .d(phrase_code));
  song_note_rom   note_rom_i   (.a({phrase_code, note}), .d(tone));
  song_freq_rom   freq_rom_i   (.a({phrase_code[4], is_highkey, tone[3:0]}), .d(freq));
  song_len_rom    len_rom_i    (.a(tone[5:4]), .d(seed));

  wire gap         = (ticks == 11'h7ff);
  wire step        = ce && gap && (cycle == 2'd0);
  wire next_phrase = step && last_note;

  always @(posedge clk) begin
    if (rst) begin
      phrase  <= {PHRASE_BITS{1'b0}};
      note    <= NOTE0[2:0];
      cycle   <= CYCLE0[1:0];
      ticks   <= TICKS0[10:0];
      counter <= COUNTER0[7:0];
      speaker <= SPEAKER0[0];
    end else begin
      phrase  <= phrase + {{(PHRASE_BITS-1){1'b0}}, next_phrase};
      note    <= next_phrase ? 3'd7 : (note - {2'd0, step});
      cycle   <= cycle + {1'b0, ce};
      counter <= (ce && (gap || (counter == 8'd0))) ? freq : (counter - {7'd0, ce});
      if (ce) begin
        if (cycle == 2'd3) begin
          ticks <= gap ? seed : {ticks[9:0], ticks[10] ^ ticks[8]};
        end
        speaker <= !gap && (counter != 8'd0) && (counter >= {1'b0, freq[7:1]});
      end
    end
  end

endmodule

`default_nettype wire
