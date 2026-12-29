/* Elektronika IM for Game Boy Advance (SP): menu, LCD, piezo, saves. The games themselves live in the firmware. */
#include "sm5a.h"
#include "../build/assets.h"
#include "../build/strings.h"
#define R16(a) (*(volatile u16 *)(0x04000000 + (a)))
#define R32(a) (*(volatile u32 *)(0x04000000 + (a)))
#define VRAM ((volatile u16 *)0x06000000)
#define SRAM ((volatile u8 *)0x0E000000)
#define IWRAM __attribute__((section(".iwram"), long_call, target("arm"), noinline))
#define EWRAM __attribute__((section(".ewram"), aligned(4)))
enum { A=1, B=2, SELECT=4, START=8, RIGHT=16, LEFT=32, UP=64, DOWN=128, R=256, L=512 };
enum { BLOCK=512, BLOCKS=16, QUEUE=2, LEVELS=8 };           /* 15.6 ms audio blocks; 31 ms of latency */
__attribute__((section(".saveid"), used, aligned(4))) static const char save_id[] = "SRAM_V113";

void *memset(void *d, int v, u32 n) { volatile u8 *p = d; while (n--) *p++ = v; return d; }
void *memcpy(void *d, const void *s, u32 n) { volatile u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }

static Sm5a cpu;
static const Game *game;
static int current, volume = 2, lang;
static volatile u32 frames, played;
static u32 written;
static u8 level[SEGMENTS], r1[BLOCK];
EWRAM static s8 ring[BLOCK*BLOCKS];
EWRAM static u8 cover[240*160];                             /* ink per pixel: sum of alpha*level, 0..248 */

/* ---- piezo: one PCM sample per SM5A oscillator clock, 32768 Hz exactly = 512 GBA cycles ---- */
static void dma_start(void) {
    R32(0xC4) = 0;                                          /* DMA1 off */
    R16(0x82) = 0x0B04;                                     /* FIFO A 100%, L+R, timer 0, clear FIFO */
    for (int i = 0; i < 4; i++) R32(0xA0) = ((u32 *)ring)[i];
    R32(0xBC) = (u32)ring + 16; R32(0xC0) = 0x040000A0; R32(0xC4) = 0xB6400004;
}
static IWRAM void irq(void) {
    u16 f = R16(0x202) & R16(0x200);
    if (f & 1) frames++;
    if (f & 16) if (!(++played % BLOCKS)) dma_start();      /* timer 1: a block has been played */
    R16(0x202) = f; *(volatile u16 *)0x03007FF8 |= f;
}
static void hw_init(void) {
    R16(0x204) = 0x4317;                                    /* fast ROM + prefetch, 8-cycle SRAM */
    *(void (**)(void))0x03007FFC = irq;
    R16(0x84) = 0x80; R16(0x88) = 0x4200;                   /* sound on; 8 bit / 65 kHz PWM */
    dma_start();
    R16(0x104) = 0xFFFF & -BLOCK; R16(0x106) = 0xC4;        /* timer 1 counts samples, IRQ per block */
    R16(0x100) = 0xFFFF & -512;
    R16(0x04) = 8; R16(0x200) = 1 | 16; R16(0x208) = 1; R16(0x102) = 0x80;
}
/* The piezo is AC coupled: a 20 Hz high-pass removes the DC level of the pin, edges stay untouched. */
static IWRAM void mix(s8 *out, const u8 *pin, int amp) {
    static s32 y, prev; s32 yy = y, p = prev;
    for (int i = 0; i < BLOCK; i++) {
        s32 x = pin[i] ? amp : 0;
        yy += x - p - (yy >> 8); p = x;
        s32 v = yy >> 8; out[i] = v > 127 ? 127 : v < -128 ? -128 : v;
    }
    y = yy; prev = p;
}
static const u16 AMP[3] = {0, 40 << 8, 100 << 8};
static int pump(int run) {                                  /* emulates one audio block if there is room */
    if ((s32)(written - played) >= QUEUE + 1) return 0;
    if ((s32)(written - played) < 1) written = played + 1;  /* never write behind the DMA */
    if (run) sm5a_run(&cpu, game->rom, BLOCK, r1);
    else for (int i = 0; i < BLOCK; i++) r1[i] = 0;
    mix(ring + written % BLOCKS * BLOCK, r1, AMP[volume]);
    written++; return 1;
}

/* Long redraws starve the queue and the DMA would replay old blocks: let it loop over silence instead. */
static void hush(void) { u32 *p = (u32 *)ring; for (int i = 0; i < BLOCK*BLOCKS/4; i++) p[i] = 0; }

/* ---- LCD ---- */
static inline u32 blend(u32 bg, u32 cov) {                  /* cov 0..31 */
    u32 b = (bg | bg << 16) & 0x03E07C1F, i = (INK_COLOR | INK_COLOR << 16) & 0x03E07C1F;
    b = (b + ((i - b) * cov >> 5)) & 0x03E07C1F;
    return (b | b >> 16) & 0x7FFF;
}
static IWRAM void lcd_update(int draw) {                    /* liquid crystal inertia: ~50 ms on, ~70 ms off */
    const u16 *bg = game->bg;
    for (int s = 0; s < SEGMENTS; s++) {
        int l = level[s], t = cpu.lit[s] ? (l + 3 > LEVELS ? LEVELS : l + 3) : (l < 2 ? 0 : l - 2), d = t - l;
        if (!d) continue;
        level[s] = t;
        const u32 *p = game->px + game->start[s], *e = game->px + game->start[s+1];
        for (; p < e; p++) {
            u32 q = *p, i = q & 0xFFFF, c = cover[i] + (q >> 16)*d;
            cover[i] = c;
            if (draw) VRAM[i] = blend(bg[i], (c & 255) >> 3);
        }
    }
}
static IWRAM void lcd_redraw(int dim) {
    const u16 *bg = game->bg;
    for (int i = 0; i < 240*160; i++) {
        u32 c = blend(bg[i], cover[i] >> 3);
        VRAM[i] = dim ? c >> 2 & 0x1CE7 : c;
    }
}
static void picture(const u16 *p) { for (int i = 0; i < 240*160; i++) VRAM[i] = p[i]; }

/* ---- text ---- */
static int glyph(const char **s) {                          /* encoding: see tools/gen_strings.py */
    int c = (u8)*(*s)++;
    if (c < 127) return c - 32;
    if (c < 224) return c - 33;
    return 191 + (c - 224)*255 + (u8)*(*s)++ - 1;
}
static int text(int x, int y, const char *s, u32 col) {
    while (*s) {
        int c = glyph(&s); const u16 *g = font_rows + c*15;
        for (int j = 0; j < 15; j++) for (int b = g[j], k = 0; b; b >>= 1, k++)
            if ((b & 1) && x + k < 240) VRAM[(y+j)*240 + x + k] = col;
        x += font_width[c];
    }
    return x;
}
static int width(const char *s) { int w = 0; while (*s) w += font_width[glyph(&s)]; return w; }
static void rect(int x, int y, int w, int h, u32 c) { for (int j = y; j < y+h; j++) for (int i = x; i < x+w; i++) VRAM[j*240+i] = c; }

/* ---- input ---- */
static u32 now, hit;
static void keys_scan(void) { u32 k = ~R16(0x130) & 0x3FF; hit = k & ~now; now = k; }
static void wait_frame(void) {
    u32 f = frames; while (f == frames) if (!pump(0)) __asm__ volatile("swi 0x02" ::: "r0","r1","r2","r3");
}
typedef struct { u16 idle; u16 map[8][2]; } Keys;
#define COMMON {START, K_GAME_A}, {SELECT, K_GAME_B}, {R, K_TIME}, {0, K_ALARM}
static const Keys KEYS[4] = {                               /* console buttons -> KB1013VK1-2 pins; order as in build_assets.py */
    {K_BA|K_BETA, {COMMON, {UP|LEFT, K_UP_LEFT}, {DOWN, K_DOWN_LEFT}, {A|RIGHT, K_UP_RIGHT}, {B, K_DOWN_RIGHT}}},
    {0,           {COMMON, {LEFT|UP|DOWN, K_BETA}, {RIGHT|A|B, K_BA}}},            /* IM-03, IM-09: left/right on beta/BA */
    {K_BA|K_BETA, {COMMON, {LEFT|UP|DOWN, 8}, {RIGHT|A|B, 4}}},                    /* IM-04 */
    {K_BA|K_BETA, {COMMON, {LEFT, 4}, {RIGHT, 1}, {A|UP, 2}, {B|DOWN, 8}}} };      /* IM-23: left, right, start, speed */
enum { ALARM_KEY = 3 };
static u8 hold[8];
static void keys_feed(u32 k) {                              /* short taps last 78 ms: the firmware polls slowly */
    const Keys *t = &KEYS[game->keys]; u32 m = t->idle;
    for (int i = 0; i < 8; i++) {
        if (k & t->map[i][0]) hold[i] = 5;
        if (hold[i]) { hold[i]--; m |= t->map[i][1]; }
    }
    cpu.keys = m;
}

/* ---- saves: the whole processor state survives power-off, as if the unit kept its batteries ---- */
enum { SLOT = 512, SLOTS = 63 };
_Static_assert(sizeof(Sm5a) + 8 <= SLOT, "save slot too small");
static u32 id_hash(const Game *g) { u32 h = 2166136261u; for (const char *p = g->id; *p; p++) h = (h ^ (u8)*p)*16777619u; return h; }
static u32 get32(volatile u8 *p) { return p[0] | p[1] << 8 | p[2] << 16 | (u32)p[3] << 24; }
static void put32(volatile u8 *p, u32 v) { for (int i = 0; i < 4; i++) p[i] = v >> i*8; }
static int slot_of(const Game *g, int create) {             /* slots are keyed by game id: adding games keeps saves */
    u32 h = id_hash(g);
    for (int s = 0; s < SLOTS; s++) {
        u32 v = get32(SRAM + s*SLOT);
        if (v == h) return s;
        if ((v == 0xFFFFFFFF || v == 0) && create) return s;
    }
    return -1;
}
static void save(void) {
    int s = slot_of(game, 1); if (s < 0) return;
    volatile u8 *p = SRAM + s*SLOT; const u8 *q = (const u8 *)&cpu; u32 sum = sizeof cpu;
    put32(p + 4, 0);
    for (u32 i = 0; i < sizeof cpu; i++) { p[8+i] = q[i]; sum = sum*33 + q[i]; }
    put32(p, id_hash(game)); put32(p + 4, sum);
}
static int load(void) {
    int s = slot_of(game, 0); if (s < 0) return 0;
    volatile u8 *p = SRAM + s*SLOT; u8 *q = (u8 *)&cpu; u32 sum = sizeof cpu;
    for (u32 i = 0; i < sizeof cpu; i++) sum = sum*33 + (q[i] = p[8+i]);
    return sum == get32(p + 4);
}

/* ---- screens ---- */
#define WHITE 0x7FFF
#define GREY 0x4A52
#define RED 0x211F
static int boot(void) {                                     /* returns 1 when a saved unit was resumed */
    int resumed = load();
    for (int i = 0; i < SEGMENTS; i++) level[i] = 0;
    for (int i = 0; i < 240*160; i++) cover[i] = 0;
    for (int i = 0; i < 8; i++) hold[i] = 0;
    if (!resumed) {                                         /* insert the batteries, press "Time" */
        u32 idle = KEYS[game->keys].idle;
        sm5a_power_on(&cpu); cpu.keys = idle;
        for (int i = 0; i < 16; i++) sm5a_run(&cpu, game->rom, BLOCK, r1);
        cpu.keys = idle | K_TIME; for (int i = 0; i < 8; i++) sm5a_run(&cpu, game->rom, BLOCK, r1);
        cpu.keys = idle;
    }
    for (int i = 0; i < LEVELS; i++) lcd_update(0);
    return resumed;
}
#define T (&TEXT[lang])
static const char *const *title(const Game *g) {            /* model and name in the chosen language */
    for (int i = 0; i < NAMES; i++) { const char *a = NAME[i].id, *b = g->id; while (*a && *a == *b) a++, b++; if (*a == *b) return NAME[i].t[lang]; }
    return NAME[0].t[lang];
}
static void centre(int y, const char *s, u32 col) { text(120 - width(s)/2, y, s, col); }
enum { LANG_BYTE = 32766, LANG_KEY = 0x5A };                /* behind the save slots, next to the last game */
static int lang_saved(void) { int l = SRAM[LANG_BYTE] ^ LANG_KEY; return l < LANGS ? l : -1; }
static void lang_line(int i, int sel) {
    rect(60, 26 + i*18, 120, 17, sel ? RED : 0x1CA5); centre(27 + i*18, TEXT[i].name, WHITE);
}
static void choose_language(void) {                         /* first start, SELECT in the game list, the L menu */
    int asked = lang_saved() >= 0, old = lang;
    rect(0, 0, 240, 160, 0x1CA5); centre(6, "Language", 0x5F7F);
    for (int i = 0; i < LANGS; i++) lang_line(i, i == lang);
    centre(141, T->later, GREY);
    for (;;) {
        wait_frame(); keys_scan(); int was = lang;
        if (hit & UP) lang = (lang + LANGS - 1) % LANGS;
        if (hit & DOWN) lang = (lang + 1) % LANGS;
        if (was != lang) { lang_line(was, 0); lang_line(lang, 1); rect(0, 141, 240, 16, 0x1CA5); centre(141, T->later, GREY); }
        if (hit & (A|START)) break;
        if (asked && (hit & B)) { lang = old; return; }
    }
    SRAM[LANG_BYTE] = lang ^ LANG_KEY;
}
static void about(void) {                                   /* START in the game list, the L menu; data: about.json */
    enum { M = 3, X = 136, Y = 24 };                        /* QR module, corner; white margin of 4 modules */
    rect(0, 0, 240, 160, 0x1CA5); centre(5, T->about[0], 0x5F7F);
    rect(X, Y, (QR + 8)*M, (QR + 8)*M, WHITE);
    for (int j = 0; j < QR; j++) for (int i = 0; i < QR; i++) if (qr_rows[j] >> i & 1) rect(X + (i+4)*M, Y + (j+4)*M, M, M, 0);
    text(text(8, 32, T->about[1], WHITE) + 4, 32, ABOUT_VERSION, WHITE);
    text(8, 56, T->about[2], GREY); text(8, 72, ABOUT_AUTHOR, 0x5F7F); text(8, 98, ABOUT_URL, WHITE);
    centre(126, T->about[3], WHITE); centre(142, T->about[4], WHITE);
    do { wait_frame(); keys_scan(); } while (!hit);
}
/* Start-up picture; any button skips it. */
static int show(int n, int from, int to) {                  /* n frames, darkness going from..to of 16; 1 = skipped */
    for (int i = 0; i < n; i++) {
        R16(0x54) = from + (to - from)*i/n; wait_frame(); keys_scan(); if (hit) return 1;
    }
    R16(0x54) = to; return 0;
}
static void splash(void) {
    R16(0x54) = 16; R16(0x50) = 0xC4;                       /* fade BG2 to black */
    picture(splash_art);
    for (int j = 0; j < 13; j++) for (int i = 0; i < 240; i++) if (splash_line[lang][j][i >> 5] >> (i & 31) & 1) VRAM[(147+j)*240 + i] = WHITE;
    if (!show(20, 16, 0) && !show(210, 0, 0)) show(16, 0, 16);
    rect(0, 0, 240, 160, 0); R16(0x50) = 0; R16(0x54) = 0;
}
static char *number(char *p, int v) { if (v > 9) *p++ = '0' + v/10; *p++ = '0' + v % 10; return p; }
static void count_text(char *p) { p = number(p, current + 1); *p++ = '/'; *number(p, GAME_COUNT) = 0; }
static void select_game(void) {
    for (int dirty = 1;; ) {
        if (dirty) {
            const Game *g = &games[current]; char n[8]; count_text(n);
            picture(g->pic);
            text(4, 145, "<", RED); text(230, 145, ">", RED);
            text(18, 145, n, GREY);
            const char *t = title(g)[1]; int own = !*T->choose, w = own ? width("A - ") + width(t) : width(T->choose);
            int x = 130 - w/2; if (x < 57) x = 57;          /* the case carries the Russian name: other languages get theirs here */
            x = text(x, 145, own ? "A - " : T->choose, WHITE); if (own) text(x, 145, t, WHITE);
            dirty = 0;
        }
        wait_frame(); keys_scan();
        if (hit & (LEFT|L|UP)) { current = (current + GAME_COUNT - 1) % GAME_COUNT; dirty = 1; }
        if (hit & (RIGHT|R|DOWN)) { current = (current + 1) % GAME_COUNT; dirty = 1; }
        if (hit & SELECT) { choose_language(); dirty = 1; continue; }   /* that A must not start the game */
        if (hit & START) { about(); dirty = 1; continue; }
        if (hit & A) break;
    }
    game = &games[current];
    SRAM[32767] = current ^ 0xA5;
}
enum { M_RESUME, M_ALARM, M_CLOCK, M_SOUND, M_LANG, M_ABOUT, M_HELP, M_GAMES, M_ITEMS };
static void panel_line(int i, int sel) {
    const char *s = T->menu[i]; int y = 19 + i*15;
    rect(34, y, 172, 15, sel ? RED : 0x1CA5);
    int x = text(42, y, s, WHITE);
    if (i == M_SOUND) text(x + 6, y, T->vol[volume], WHITE);
}
static void menu_draw(int sel) {
    const char *const *t = title(game); int x = 120 - (width(t[0]) + width(t[1]))/2;
    lcd_redraw(1); rect(20, 2, 200, 139, 0x1CA5); x = text(x, 3, t[0], 0x5F7F); text(x, 3, t[1], 0x5F7F);
    for (int i = 0; i < M_ITEMS; i++) panel_line(i, i == sel);
    centre(142, T->menuhint, GREY);
}
static int menu(void) {                                     /* returns 1 when another game was requested */
    int sel = 0, res = -1;
    hush(); save(); menu_draw(sel);
    while (res < 0) {
        wait_frame(); keys_scan(); int old = sel;
        if (hit & UP) sel = (sel + M_ITEMS - 1) % M_ITEMS;
        if (hit & DOWN) sel = (sel + 1) % M_ITEMS;
        if (old != sel) { panel_line(old, 0); panel_line(sel, 1); }
        if (hit & (L|B)) res = 0;
        if (sel == M_SOUND && (hit & (A|RIGHT))) { volume = (volume + 1) % 3; panel_line(sel, 1); }
        else if (sel == M_SOUND && (hit & LEFT)) { volume = (volume + 2) % 3; panel_line(sel, 1); }
        else if (hit & (A|START)) switch (sel) {
            case M_RESUME: res = 0; break;
            case M_ALARM: hold[ALARM_KEY] = 6; res = 0; break;
            case M_CLOCK: sm5a_reset(&cpu); res = 0; break;
            case M_GAMES: res = 1; break;
            case M_LANG: choose_language(); menu_draw(sel); break;
            case M_ABOUT: about(); menu_draw(sel); break;
            case M_HELP:
                rect(0, 0, 240, 160, 0x1CA5);
                for (int i = 0; i < 10; i++) text(8, 4 + i*15, i == 1 || i == 2 ? T->keyhelp[game->keys*2 + i - 1] : T->help[i], i ? WHITE : 0x5F7F);
                do { wait_frame(); keys_scan(); } while (!hit);
                res = 0;
        }
    }
    do { wait_frame(); keys_scan(); } while (now & (A|B|START|L));   /* do not leak the press into the game */
    if (!res) { hush(); lcd_redraw(0); }
    return res;
}
int main(void) {
    hw_init();
    current = SRAM[32767] ^ 0xA5; if (current >= GAME_COUNT) current = 0;
    R16(0) = 0x0403;                                        /* mode 3 */
    lang = lang_saved(); int first = lang < 0; if (first) lang = 0;
    splash(); if (first) choose_language();
    for (;;) {
        select_game(); hush();
        if (boot()) { if (menu()) continue; } else lcd_redraw(0);
        u32 f = frames, last_save = frames, latched = 0;
        do { wait_frame(); keys_scan(); } while (now & (A|START));
        for (;;) {
            latched |= ~R16(0x130) & 0x3FF;
            if ((s32)(written - played) < QUEUE + 1) { keys_feed(latched); latched = 0; pump(1); continue; }
            if (f != frames) {
                f = frames; lcd_update(1); keys_scan();
                if ((hit & L) && menu()) break;
                if (frames - last_save > 60*10) { last_save = frames; save(); }
                continue;
            }
            __asm__ volatile("swi 0x02" ::: "r0","r1","r2","r3");
        }
    }
}
