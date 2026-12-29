/* SPDX-License-Identifier: BSD-3-Clause -- see sm5a.h */
#include "sm5a.h"
#ifdef GBA
#define IWRAM __attribute__((section(".iwram"), long_call, target("arm"), noinline))
#define IWDATA __attribute__((section(".iwdata")))
#else
#define IWRAM
#define IWDATA
#endif
static const u8 DIGITS[32] IWDATA = {14,0,12,8,2,10,14,2,14,10,0,0,2,10,2,2, 11,9,7,15,13,14,14,11,15,15,4,0,13,14,4,0};

void sm5a_reset(Sm5a *c) {
    c->pc = c->stack = 0x3c0; c->op = c->prev_op = c->param = 0; c->skip = c->halt = c->sub = 0;
    c->bp = 1; c->r = 15; c->cb = 0; c->div &= 0x3f; c->gamma = 1; c->wait = 0;
}
void sm5a_power_on(Sm5a *c) {
    for (u32 i = 0; i < sizeof *c; i++) ((volatile u8 *)c)[i] = 0;
    sm5a_reset(c);
}
static inline u32 rom_read(const u8 *rom, u32 a) { return rom[a >= 0x700 ? a & 0x73f : a]; } /* last page mirrored */
static inline u8 *cell(Sm5a *c) {
    u32 a = (c->bm << 4 | c->bl) & 0x7f;
    if ((a & 15) > 12) a &= 0x7c;
    if (a >= 0x50) a &= 0x4f;
    return &c->ram[a];
}
static inline void next_pc(Sm5a *c) {                       /* 6-bit LFSR program counter */
    u32 p = c->pc, feed = ((p >> 1 ^ p) & 1) ? 0 : 0x20;
    c->pc = feed | (p >> 1 & 0x1f) | (p & ~0x3fu);
}
static inline void branch(Sm5a *c, u32 u, u32 m, u32 l) { c->pc = (u << 10 | (m << 6 & 0x3c0) | (l & 63)) & 0x7ff; }
static inline void shift(Sm5a *c) { for (int i = 0; i < 8; i++) c->ox[i] = c->ox[i+1]; }
static inline u32 digit(Sm5a *c) { u32 s = c->bp >> 3 & 1; return DIGITS[s << 4 | c->acc] | (~s & c->mx); }
static inline void inc_b(Sm5a *c) { c->bl = (c->bl + 1) & 15; c->skip = c->bl == 8; }
static inline void dec_b(Sm5a *c) { c->bl = (c->bl - 1) & 15; c->skip = c->bl == 15; }
static inline void exchange(Sm5a *c) { u8 *p = cell(c); u32 v = *p & 15; *p = c->acc; c->acc = v; c->bm ^= c->op & 3; }

static IWRAM void execute(Sm5a *c) {
    u32 op = c->op, t; u8 *p;
    switch (op >> 4) {
    case 2: if ((c->prev_op & ~15u) != 0x20) c->acc = op & 15; return;
    case 3: t = c->acc + (op & 15); c->skip = (op & 15) != 10 && (t & 16); c->acc = t & 15; return;
    case 4: c->bm = op & 3; c->bl = (op >> 2 & 3) | ((op & 12) ? 8 : 0); return;
    case 7: c->stack = (c->stack & ~0x3c0u) | (op << 6 & 0x3c0); return;
    case 8: case 9: case 10: case 11:
        if (c->sub) c->pc = (c->pc & ~63u) | (op & 63);
        else branch(c, c->cb, c->stack >> 6 & 15, op);
        return;
    case 12: case 13: case 14: case 15:
        if (!c->sub) {
            u32 up = c->stack >> 6 & 15;
            c->sub = 1; c->stack = c->pc; branch(c, 1, 0, op);
            if ((c->prev_op & 0xf0) == 0x70) branch(c, c->cb, up, c->pc);
        } else c->pc = (c->pc & ~255u) | (op << 2 & 0xc0) | (op & 15);
        return;
    }
    switch (op) {
    case 0x00: break;
    case 0x01: c->r = c->acc; break;
    case 0x02: c->bm |= 4; break;
    case 0x03: c->bp = c->acc; break;
    case 0x04: case 0x05: case 0x06: case 0x07: *cell(c) &= ~(1 << (op & 3)); break;
    case 0x08: c->acc = (c->acc + *cell(c)) & 15; break;
    case 0x09: t = c->acc + *cell(c) + c->carry; c->carry = c->skip = t >> 4 & 1; c->acc = t & 15; break;
    case 0x0a: c->acc ^= 15; break;
    case 0x0b: t = c->acc; c->acc = c->bl; c->bl = t; break;
    case 0x0c: case 0x0d: case 0x0e: case 0x0f: p = cell(c); *p |= 1 << (op & 3); break;
    case 0x10: case 0x11: case 0x12: case 0x13: exchange(c); break;
    case 0x14: case 0x15: case 0x16: case 0x17: exchange(c); inc_b(c); break;
    case 0x18: case 0x19: case 0x1a: case 0x1b: c->acc = *cell(c); c->bm ^= op & 3; break;
    case 0x1c: case 0x1d: case 0x1e: case 0x1f: exchange(c); dec_b(c); break;
    case 0x50: c->skip = c->keys >> 8 & 1; break;           /* TAL: BA pin */
    case 0x51: c->skip = c->keys >> 9 & 1; break;           /* TB: beta pin */
    case 0x52: c->skip = !c->carry; break;
    case 0x53: c->skip = c->acc == *cell(c); break;
    case 0x54: case 0x55: case 0x56: case 0x57: c->skip = *cell(c) >> (op & 3) & 1; break;
    case 0x58: c->skip = !c->gamma; c->gamma = 0; break;
    case 0x59: c->o[7] = c->ox[7]; c->o[8] = c->ox[8]; break;
    case 0x5a: c->skip = !c->acc; break;
    case 0x5b: c->skip = c->acc == c->bl; break;
    case 0x5c: for (t = 0; t < 9; t++) c->o[t] = c->ox[t]; break;
    case 0x5d: t = digit(c); shift(c); c->ox[8] = t; break;
    case 0x5e:
        c->op = op << 8 | c->param;
        if (c->param == 0) c->halt = 1;
        else if (c->param == 4) c->acc = c->div >> 11 & 15;
        else c->bad_op = c->op;
        break;
    case 0x5f: c->bl = c->param & 15; c->bm = c->param >> 4 & 7; break;
    case 0x60: c->bp ^= 8; break;
    case 0x61: c->ox[7] = c->ox[8]; c->ox[8] = digit(c); break;
    case 0x62: shift(c); c->ox[8] = c->acc & 7; break;
    case 0x63: shift(c); c->ox[8] = c->acc | 8; break;
    case 0x64: inc_b(c); break;
    case 0x65: c->div &= 63; break;
    case 0x66: c->carry = 0; break;
    case 0x67: c->carry = 1; break;
    case 0x68: c->mx = c->acc = 0; break;
    case 0x69: c->mx = 1; break;
    case 0x6a: c->acc = ((c->r & 4) ? 0 : c->keys & 15) | ((c->r & 8) ? 0 : c->keys >> 4 & 15); break;
    case 0x6b: c->bm &= ~4u; break;
    case 0x6c: dec_b(c); break;
    case 0x6d: c->cb ^= 1; break;
    case 0x6e: case 0x6f: c->pc = c->stack & 0x7ff; c->sub = 0; if (op == 0x6f) c->skip = 1; break;
    default: c->bad_op = op;
    }
}
static inline int instruction(Sm5a *c, const u8 *rom) {
    int clk = 2;
    if (c->halt) {
        if ((c->keys & 255) || c->gamma) { c->halt = 0; c->cb = 0; c->pc = 0; }
        return 2;
    }
    c->prev_op = c->op; c->op = rom_read(rom, c->pc); next_pc(c);
    if (c->op == 0x5e || c->op == 0x5f) { c->param = rom_read(rom, c->pc); next_pc(c); clk = 4; }
    if (c->skip) { c->skip = 0; c->op = 0; } else execute(c);
    return clk;
}
static IWRAM void update_lcd(Sm5a *c) {                     /* MAME deflicker: 1024 Hz, on >= 8 of 25 */
    u8 *d = c->decay, *l = c->lit; u32 en = c->bp & 1;
    for (int g = 0; g < 9; g++) {
        u32 a = en ? c->o[g] : 0, b = en ? c->ox[g] : 0;
        for (int i = 0; i < 4; i++, a >>= 1, b >>= 1) {
            u32 v = *d; if (a & 1) { if (v < 25) v++; } else if (v) v--;
            *d++ = v; *l++ = v >= 8;
            v = *d; if (b & 1) { if (v < 25) v++; } else if (v) v--;
            *d++ = v; *l++ = v >= 8;
        }
    }
}
IWRAM void sm5a_run(Sm5a *c, const u8 *rom, int n, u8 *r1) {
    u32 wait = c->wait;
    for (int i = 0; i < n; i++) {
        if (!wait) wait = instruction(c, rom);
        wait--;
        c->div = (c->div + 1) & 0x7fff;
        if (!c->div) c->gamma = 1;
        if (!(++c->ticks & 31)) update_lcd(c);
        r1[i] = ~c->r & 1;
    }
    c->wait = wait;
}
