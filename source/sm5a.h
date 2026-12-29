/* SPDX-License-Identifier: BSD-3-Clause
 * Sharp SM5A / KB1013VK1-2 core. Copyright (c) hap (MAME SM510 family), 2026 nu-pogodi JS port;
 * C port for GBA: this project. Runs an unmodified 1856-byte mask ROM. */
#pragma once
typedef unsigned char u8; typedef signed char s8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32;
enum { K_DOWN_RIGHT=1, K_UP_RIGHT=2, K_DOWN_LEFT=4, K_UP_LEFT=8, K_TIME=16, K_GAME_B=32, K_GAME_A=64, K_ALARM=128,
       K_BA=256, K_BETA=512 };                           /* levels of the BA and beta pins; not part of the K matrix */
enum { SEGMENTS = 72 };
typedef struct {
    u32 pc, stack, op, prev_op, param, acc, bl, bm, carry, mx, bp, r, cb, div, gamma, wait, ticks, keys;
    u32 skip, halt, sub, bad_op;
    u8 ram[128], o[9], ox[9], decay[SEGMENTS], lit[SEGMENTS];
} Sm5a;
void sm5a_power_on(Sm5a *c);
void sm5a_reset(Sm5a *c);                                   /* ACL: RAM survives */
/* Runs n oscillator clocks (32768 Hz). r1[i] = level of the piezo pin on clock i (0/1). n: multiple of 32. */
void sm5a_run(Sm5a *c, const u8 *rom, int n, u8 *r1);
