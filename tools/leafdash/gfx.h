/* gfx.h - drawing into an RGB565 buffer, and our own display plane on top of the navigation.
 * The plane keeper follows leafmod's leafspy.c (wbielak-stack/OSM2Leaf, GPL-3.0).
 * SPDX-License-Identifier: GPL-3.0-or-later */
#include "fonts.h"
#define W 800
#define H 480
#define DU 0xfff80000u
#define R(o) (*(volatile u32 *)(DU + (o)))
#define DPPR 0x18
#define DPTSR 0x11004            /* bit n-1 set: plane n goes to the second output, not to our screen */
#define PLANE 5                  /* the only plane that reaches the panel in the car (leafmod) */
#define PL(o) R(PLANE * 0x100 + (o))
#define NSAVE 40

#define C_BLACK 0x0000
#define C_WHITE 0xffff
#define C_TEXT  0xe73c
#define C_GREY  0x9d14
#define C_DIM   0x6b6e
#define C_LINE  0x2945
#define C_BOX   0x10a3
#define C_CYAN  0x065f
#define C_GREEN 0x068d
#define C_AMBER 0xfd80
#define C_RED   0xf9c6

static volatile u16 *fb;
static u32 fbphys[2], fbva[2], g_front;
static volatile u32 g_want, g_visible, g_ready;

static void fill(int x, int y, int w, int h, u16 c)
{
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > W) w = W - x;
    if (y + h > H) h = H - y;
    if (w <= 0) return;
    for (int j = y; j < y + h; j++) { volatile u16 *p = fb + j * W + x; for (int i = 0; i < w; i++) p[i] = c; }
}
static void frame(int x, int y, int w, int h, int t, u16 c)
{ fill(x, y, w, t, c); fill(x, y + h - t, w, t, c); fill(x, y, t, h, c); fill(x + w - t, y, t, h, c); }
static u16 blend(u16 bg, u16 fg, int a)          /* a: 0..15 */
{
    int rb = (bg >> 11) & 31, gb = (bg >> 5) & 63, bb = bg & 31;
    int rf = (fg >> 11) & 31, gf = (fg >> 5) & 63, bf = fg & 31;
    return (((rb * (15 - a) + rf * a) / 15) << 11) | (((gb * (15 - a) + gf * a) / 15) << 5) | ((bb * (15 - a) + bf * a) / 15);
}
static const glyph_t *findg(const font_t *f, int cp)
{
    int lo = 0, hi = f->n - 1;
    while (lo <= hi) { int m = (lo + hi) / 2; if (f->g[m].cp == cp) return &f->g[m]; if (f->g[m].cp < cp) lo = m + 1; else hi = m - 1; }
    return 0;
}
static int utf8(const char **s)
{
    const unsigned char *p = (const unsigned char *)*s; int c = *p++;
    if (c >= 0xe0) { c = ((c & 15) << 12) | ((p[0] & 63) << 6) | (p[1] & 63); p += 2; }
    else if (c >= 0xc0) { c = ((c & 31) << 6) | (p[0] & 63); p += 1; }
    *s = (const char *)p; return c;
}
static int text(const font_t *f, int x, int y, const char *s, u16 fg, u16 bg)   /* returns x after the text */
{
    while (*s) {
        int cp = utf8(&s);
        const glyph_t *g = findg(f, cp);
        if (!g) { g = findg(f, '?'); if (!g) continue; }
        if (cp == '.') x -= g->adv / 4;                      /* the digits are monospaced: tighten the point */
        const unsigned char *d = f->data + g->off;
        int k = 0;
        for (int j = 0; j < g->h; j++) {
            int yy = y + g->yo + j;
            for (int i = 0; i < g->w; i++, k++) {
                int a = (d[k >> 1] >> ((k & 1) * 4)) & 15, xx = x + g->xo + i;
                if (!a || xx < 0 || xx >= W || yy < 0 || yy >= H) continue;
                fb[yy * W + xx] = a == 15 ? fg : blend(bg, fg, a);
            }
        }
        x += cp == '.' ? g->adv - g->adv / 4 : g->adv;
    }
    return x;
}
static int twidth(const font_t *f, const char *s)
{ int w = 0; while (*s) { int cp = utf8(&s); const glyph_t *g = findg(f, cp); if (g) w += cp == '.' ? g->adv - g->adv / 4 * 2 : g->adv; } return w; }
static void ctext(const font_t *f, int x, int w, int y, const char *s, u16 fg, u16 bg)
{ text(f, x + (w - twidth(f, s)) / 2, y, s, fg, bg); }

/* ---- numbers as text ---- */
static int scpy(char *d, const char *s) { int n = 0; while (s[n]) { d[n] = s[n]; n++; } d[n] = 0; return n; }
static int wdec(char *d, int v)
{ char t[12]; int n = 0, k = 0; u32 u = v < 0 ? -(u32)v : (u32)v; do { t[n++] = '0' + u % 10; u /= 10; } while (u); if (v < 0) d[k++] = '-'; while (n) d[k++] = t[--n]; d[k] = 0; return k; }
static int whex(char *d, u32 v, int n) { for (int i = 0; i < n; i++) d[i] = "0123456789ABCDEF"[(v >> (4 * (n - 1 - i))) & 15]; d[n] = 0; return n; }
static int wfix(char *d, int v, int dec)         /* v = value * 10^dec */
{
    int n = 0, p = 1, f; if (v < 0) { d[n++] = '-'; v = -v; }
    for (int i = 0; i < dec; i++) p *= 10;
    n += wdec(d + n, v / p); if (!dec) return n;
    d[n++] = '.'; f = v % p;
    for (p /= 10; p; p /= 10) d[n++] = '0' + f / p % 10;
    d[n] = 0; return n;
}

/* ---- plane ---- */
static u32 s_pl[NSAVE], s_dptsr;
static volatile u32 mydppr, navdppr;
#define MYNIB (0x8 | (PLANE - 1))
static u32 strip_me(u32 v)
{ u32 o = 0; int k = 0; for (int i = 0; i < 8; i++) { u32 nb = (v >> (i * 4)) & 0xf; if (nb == MYNIB) continue; o |= nb << (k * 4); k++; } return o; }
static u32 with_me(u32 nav) { return (strip_me(nav) << 4) | MYNIB; }
static void plane_regs(void)
{
    static const u16 off[] = { 0x04, 0x10, 0x14, 0x18, 0x1c, 0x30, 0x34, 0x08, 0x90 };
    static const u32 val[] = { W, W, H, 0, 0, 0, 0, 0xff, 0 };
    for (int i = 0; i < 9; i++) if (PL(off[i]) != val[i]) PL(off[i]) = val[i];
    if (PL(0x20) != g_front) PL(0x20) = g_front;
    if (PL(0x00) != 0x4001) PL(0x00) = 0x4001;
}
static void plane_show(void)
{
    for (int i = 0; i < NSAVE; i++) s_pl[i] = PL(i * 4);
    navdppr = strip_me(R(DPPR)); s_dptsr = R(DPTSR);
    plane_regs();
    R(DPTSR) = s_dptsr & ~(1u << (PLANE - 1));
    mydppr = with_me(navdppr); R(DPPR) = mydppr;
}
static void plane_hide(void)
{
    R(DPPR) = navdppr; R(DPTSR) = s_dptsr;
    for (int i = NSAVE - 1; i >= 0; i--) PL(i * 4) = s_pl[i];
}
/* The navigation reads, changes and writes DPPR; carry its change into its own order, below us. */
static u32 keeper(void *arg)
{
    CE(SetKMode, 1);
    for (;;) {
        if (g_want != g_visible) { if (g_want) { plane_show(); g_visible = 1; } else { g_visible = 0; plane_hide(); } }
        if (g_visible) {
            u32 d = R(DPPR);
            if (d != mydppr) {
                u32 mask = 0;
                for (int i = 0; i < 8; i++) if (((d ^ mydppr) >> (i * 4)) & 0xf) mask |= 0xfu << (i * 4);
                navdppr = (navdppr & ~mask) | (d & mask);
                mydppr = with_me(navdppr); R(DPPR) = mydppr;
            }
            if (R(DPTSR) & (1u << (PLANE - 1))) R(DPTSR) &= ~(1u << (PLANE - 1));
            plane_regs();
        }
        CE(Sleep, 1);
    }
    return 0;
}
static int plane_init(void)                      /* needs kernel mode */
{
    if (R(0x110) != W || R(0x114) != H || (PL(0) & 3)) return 0;
    u32 phys = 0, va = CE(AllocPhysMem, W * H * 2 * 2, 0x04 | 0x200, 0, 0, U(&phys));
    if (!va || !phys) return 0;
    for (int i = 0; i < 2; i++) { fbva[i] = va + i * W * H * 2; fbphys[i] = (phys + i * W * H * 2) & 0x1ffffff0u; }
    return 1;
}
