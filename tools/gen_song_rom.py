#!/usr/bin/env python3
# Generates tools/song_rom_full.v (the full lean song tables; tools/gen_clip.py cuts src/song_rom.v from them) from the
# verbatim TT03 tables in test/tt03_player_ref.v, and checks that every lookup
# the player can make returns exactly what the TT03 player would play.

import argparse
import re
import sys

LFSR_BITS = 11
LFSR_TAPS = (10, 8)
LFSR_END = (1 << LFSR_BITS) - 1
LENGTHS = (326, 435, 652, 1304)

# Code assignments: free choices that only change how small the logic gets
# (picked by a simulated-annealing search on GF180 synthesis area). Phrase codes
# keep bit 4 = TT03 phrase type and 0 = the silent phrase; tone codes are per type.
PHRASE_CODE = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 11, 7: 7, 8: 8, 9: 9, 10: 10, 11: 6, 12: 12, 13: 13, 16: 22, 17: 17, 18: 18, 19: 19, 20: 20, 21: 21, 22: 16, 23: 23}
TONE_CODE = [[3, 7, 2, 12, 4, 14, 6, 1, 8, 9, 10, 11, 0, 13, 15, 5],
             [0, 1, 2, 7, 4, 12, 6, 3, 8, 9, 15, 13, 10, 5, 14, 11]]
LENGTH_CODE = {326: 2, 435: 3, 652: 0, 1304: 1}


def module_text(text, name):
    return re.search(r'module ' + name + r'\s*\(.*?endmodule', text, re.S).group(0)


def load_tt03(path):
    text = open(path).read()
    phrase_id = [0] * 256
    for a, b in re.findall(r"(\d+): db_entry = 5'b([01]+);", module_text(text, 'tt03_ref_phrase_id_db')):
        phrase_id[int(a)] = int(b, 2)
    phrases = {}
    for ptype, name in ((0, 'tt03_ref_phrase_db'), (1, 'tt03_ref_phrase_db_2')):
        default = None
        for m in re.finditer(r'(\d+|default):\s*begin(.*?)end', module_text(text, name), re.S):
            body = m.group(2)
            entry = (int(re.search(r"db_entry = 32'h([0-9A-Fa-f]+)", body).group(1), 16),
                     int(re.search(r"length_entry = 8'b([01]+)", body).group(1), 2),
                     int(re.search(r"n_note = 3'b([01]+)", body).group(1), 2))
            if m.group(1) == 'default':
                default = entry
            else:
                phrases[(ptype, int(m.group(1)))] = entry
        for i in range(16):
            phrases.setdefault((ptype, i), default)
    freq = {}
    halves = module_text(text, 'tt03_ref_freq_db').split('end else begin')
    for hk in range(2):
        vals = dict((int(a), int(b, 2)) for a, b in re.findall(r"(\d+): db_entry = 8'b([01]+);", halves[hk]))
        for i in range(16):
            freq[(0, hk, i)] = vals.get(i, 0)
    vals = dict((int(a), int(b, 2)) for a, b in re.findall(r"(\d+): db_entry = 8'b([01]+);",
                                                          module_text(text, 'tt03_ref_freq_db_2')))
    for hk in range(2):
        for i in range(16):
            freq[(1, hk, i)] = vals.get(i, 0)
    return phrase_id, phrases, freq


def tt03_length(pid, length_bit):
    if pid >> 4 == 0:
        return 1304 if length_bit else 652
    if pid == 0b10111:
        return 435
    return 652 if length_bit else 326


def lfsr_next(s):
    fb = 0
    for t in LFSR_TAPS:
        fb ^= (s >> t) & 1
    return ((s << 1) & LFSR_END) | fb


def lfsr_seeds():
    seq = [LFSR_END]
    s = lfsr_next(LFSR_END)
    while s != LFSR_END:
        seq.append(s)
        s = lfsr_next(s)
    return {n: seq[(-n) % len(seq)] for n in LENGTHS}


def section_phrase(a, code):
    # Song form: a[7:4] picks the section, a[3:0] the phrase inside it
    s = a >> 4
    p = a & 15
    if s == 0:
        return code[0] if p == 0 else code[19] if p & 1 else code[20] if p & 2 else code[21]
    if s in (1, 5):
        if p == 0:
            return code[12] if s == 5 else code[19]
        return code[16] if p & 3 else code[17] if p & 4 else code[18]
    if s in (2, 6):
        if p == 0:
            return code[23]
        return code[p & 3] if p & 3 else code[4] if p & 4 else code[5]
    if s in (3, 4, 7, 8):
        if p == 0:
            return code[11] if s == 4 else code[13] if s == 8 else code[5]
        if p in (14, 15):
            return code[p - 5]
        return code[7] if p & 3 == 3 else code[8] if p & 3 == 0 else code[6]
    if s == 9:
        return code[12] if p == 0 else code[22] if p <= 8 else code[0]
    return code[0]


def phrase_rom_verilog(code):
    c = lambda pid: "5'd%d" % code[pid]
    return '''module song_phrase_rom (
    input  wire [7:0] a,
    output reg  [4:0] d
);

  // TT03 phrase_id_db folded by song section: a[7:4] = section, a[3:0] = phrase
  wire [3:0] s = a[7:4];
  wire [3:0] p = a[3:0];

  always @(*) begin
    case (s)
      4'd0: d = (p == 4'd0) ? %s : p[0] ? %s : p[1] ? %s : %s;
      4'd1, 4'd5: d = (p == 4'd0) ? (s[2] ? %s : %s) :
                      (p[1:0] != 2'd0) ? %s : p[2] ? %s : %s;
      4'd2, 4'd6: d = (p == 4'd0) ? %s : (p[1:0] == 2'd1) ? %s : (p[1:0] == 2'd2) ? %s :
                      (p[1:0] == 2'd3) ? %s : p[2] ? %s : %s;
      4'd3, 4'd4, 4'd7, 4'd8: d = (p == 4'd0) ? ((s == 4'd4) ? %s : (s == 4'd8) ? %s : %s) :
                                  (p == 4'd14) ? %s : (p == 4'd15) ? %s :
                                  (p[1:0] == 2'd3) ? %s : (p[1:0] == 2'd0) ? %s : %s;
      4'd9: d = (p == 4'd0) ? %s : (p <= 4'd8) ? %s : %s;
      default: d = %s;
    endcase
  end

endmodule
''' % (c(0), c(19), c(20), c(21), c(12), c(19), c(16), c(17), c(18), c(23), c(1), c(2), c(3), c(4), c(5),
       c(11), c(13), c(5), c(9), c(10), c(7), c(8), c(6), c(12), c(22), c(0), c(0))


def case_verilog(name, inw, outw, entries, comment):
    lines = ['module %s (' % name,
             '    input  wire [%d:0] a,' % (inw - 1),
             '    output reg  [%d:0] d' % (outw - 1),
             ');', '', '  // ' + comment, '  always @(*) begin', '    case (a)']
    for k in sorted(entries):
        lines.append("      %d'd%d: d = %d'd%d;" % (inw, k, outw, entries[k]))
    lines += ["      default: d = %d'd0;" % outw, '    endcase', '  end', '', 'endmodule', '']
    return '\n'.join(lines)


def build(phrase_id, phrases, freq):
    used = sorted(set(phrase_id))
    code = dict(PHRASE_CODE) or {p: p for p in used}
    for a in range(256):
        if section_phrase(a, {p: p for p in used}) != phrase_id[a]:
            raise ValueError('song form does not match phrase_id_db at %d' % a)
    if any((code[p] >> 4) != (p >> 4) for p in used) or len(set(code.values())) != len(used) or code[0] != 0:
        raise ValueError('bad phrase codes')
    notes = {}
    for p in used:
        data, lengths, n = phrases[(p >> 4, p & 15)]
        last = 7 - n
        for k in range(last, 8):
            nib = (data >> (4 * k)) & 15
            ln = LENGTH_CODE[tt03_length(p, (lengths >> k) & 1)]
            notes[(code[p] << 3) | k] = ((k == last) << 6) | (ln << 4) | TONE_CODE[p >> 4][nib]
    tones = {}
    for ptype in range(2):
        for nib in range(16):
            for hk in range(2):
                if freq[(ptype, hk, nib)]:
                    tones[(ptype << 5) | (hk << 4) | TONE_CODE[ptype][nib]] = freq[(ptype, hk, nib)]
    seeds = lfsr_seeds()
    lens = {LENGTH_CODE[n]: seeds[n] for n in LENGTHS}
    return code, notes, tones, lens


def check(phrase_id, phrases, freq, code, notes, tones, lens):
    # Replays every note of the song through the generated tables
    seeds = {v: k for k, v in lfsr_seeds().items()}
    for a in range(256):
        p = phrase_id[a]
        if section_phrase(a, code) != code[p]:
            raise ValueError('phrase code mismatch at %d' % a)
        data, lengths, n = phrases[(p >> 4, p & 15)]
        hk = 1 if a >= 129 else 0
        for k in range(7 - n, 8):
            v = notes[(code[p] << 3) | k]
            f = tones.get(((p >> 4) << 5) | (hk << 4) | (v & 15), 0)
            if f != freq[(p >> 4, hk, (data >> (4 * k)) & 15)]:
                raise ValueError('frequency mismatch at phrase %d note %d' % (a, k))
            if seeds[lens[(v >> 4) & 3]] != tt03_length(p, (lengths >> k) & 1):
                raise ValueError('length mismatch at phrase %d note %d' % (a, k))
            if ((v >> 6) & 1) != (k == 7 - n):
                raise ValueError('last-note mismatch at phrase %d' % a)


def emit(path, code, notes, tones, lens):
    out = ['// Generated by tools/gen_song_rom.py from the TT03 tables in test/tt03_player_ref.v.',
           '// Do not edit by hand. Full TT03 song tables; tools/gen_clip.py copies the part the clip plays into src/song_rom.v.', '',
           '`default_nettype none', '',
           phrase_rom_verilog(code),
           case_verilog('song_note_rom', 8, 7, notes,
                        "{phrase code, note index} -> {last note, length code, tone}"),
           case_verilog('song_freq_rom', 6, 8, tones,
                        '{phrase type, high key, tone} -> square-wave divider (0 = rest)'),
           case_verilog('song_len_rom', 2, LFSR_BITS, lens,
                        'length code -> note-timer LFSR seed (326, 435, 652 or 1304 steps to all-ones)'),
           '`default_nettype wire', '']
    with open(path, 'w') as f:
        f.write('\n'.join(out))


def main(argv=None):
    p = argparse.ArgumentParser(description='Generate the lean Bad Apple!! song tables.')
    p.add_argument('--ref', default='test/tt03_player_ref.v', help='TT03 reference player with the original tables')
    p.add_argument('--out', default='tools/song_rom_full.v', help='Output Verilog path')
    args = p.parse_args(argv)
    phrase_id, phrases, freq = load_tt03(args.ref)
    code, notes, tones, lens = build(phrase_id, phrases, freq)
    check(phrase_id, phrases, freq, code, notes, tones, lens)
    emit(args.out, code, notes, tones, lens)
    print('song_rom: %d phrase codes, %d note entries, %d divider entries -> %s' % (
        len(code), len(notes), len(tones), args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
