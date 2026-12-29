/* Host/GBA-independent trace: scripted keys, prints a state hash every 1/16 s. Compared with the JS reference. */
#include <stdio.h>
#include "../source/sm5a.h"
int main(int ac, char **av) {
    static u8 rom[0x740], au[2048]; Sm5a c; FILE *f = fopen(av[1], "rb"); u32 rnd = 12345, h = 2166136261u;
    if (!f || fread(rom, 1, 0x740, f) != 0x740) return 1;
    for (int op = 0x50; op < 0x52; op++) for (int lv = 0; lv < 4; lv++) {   /* TAL and TB follow their own pins */
        static u8 t[0x740]; for (int i = 0; i < 0x740; i++) t[i] = op;
        sm5a_power_on(&c); c.keys = lv << 8; sm5a_run(&c, t, 2, au);
        if (c.skip != (u32)(lv >> (op & 1) & 1)) { printf("PIN TEST FAILED\n"); return 2; }
    }
    sm5a_power_on(&c);
    for (int k = 0; k < 16*600; k++) {
        rnd = rnd*1103515245u + 12345u; c.keys = (rnd >> 28) < 9 ? 1u << (rnd >> 16 & 7) : 0; c.keys |= K_BA | K_BETA;
        if (k == 8000) sm5a_reset(&c);
        sm5a_run(&c, rom, 2048, au);
        #define H(x) h = (h ^ (u8)(x))*16777619u
        for (int i = 0; i < 2048; i++) H(au[i]);
        for (int i = 0; i < 128; i++) H(c.ram[i]);
        for (int i = 0; i < 72; i++) H(c.lit[i]);
        H(c.pc); H(c.acc); H(c.div);
        printf("%08x\n", h);
    }
    printf("bad %x\n", c.bad_op); return 0;
}
