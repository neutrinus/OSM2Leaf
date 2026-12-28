/* lbc.h - the battery controller's data: read requests 21 01, 02, 04 and 06 on 0x79B, answers on 0x7BB.
 * Answer layouts: OVMS vehicle_nissanleaf.cpp (39, 196, 14 and 24 bytes on a 24 kWh car).
 * SPDX-License-Identifier: GPL-3.0-or-later */
enum { ST_IDLE, ST_ASKING, ST_OK, ST_SILENT, ST_REFUSED, ST_NODRV };
static int st_of(int n) { return n >= 0 ? ST_OK : n == ASK_SILENT ? ST_SILENT : n == ASK_REFUSED ? ST_REFUSED : ST_NODRV; }
static struct {
    volatile u32 poll, state, rounds;
    int n[7];                                    /* length of the last answer per group */
    u16 cell[96]; int cmin, cmax, imin, imax, csum;
    u32 shunt[3];
    int pack10mv, ma_div, soc10000, ah10000, hx100, t[4];
} B;
static chan lbc = { 0x79b, 0x7bb, L"LEAFDASH_LBC" };
static int lbc_read(int group, unsigned char *out) { unsigned char q[2] = { 0x21, group }; return ask(&lbc, q, 2, 1, out); }
static int be16(const unsigned char *p) { return p[0] << 8 | p[1]; }
static int be24(const unsigned char *p) { return p[0] << 16 | p[1] << 8 | p[2]; }
static int lbc_round(void)
{
    static unsigned char b[256]; int n;
    n = lbc_read(1, b); if (n < 0) return st_of(n);
    B.n[1] = n;
    if (n == 39 || n == 41) {
        B.ma_div = (int)((u32)be16(b) << 16 | be16(b + 2));          /* 1/1024 A */
        B.pack10mv = be16(b + 18); B.hx100 = be16(b + 26); B.soc10000 = be24(b + 29); B.ah10000 = be24(b + 33);
    }
    n = lbc_read(2, b); if (n < 0) return st_of(n);
    if (n == 196) {
        int lo = 99999, hi = 0, s = 0;
        for (int i = 0; i < 96; i++) { int v = be16(b + 2 * i); B.cell[i] = v; s += v; if (v < lo) { lo = v; B.imin = i; } if (v > hi) { hi = v; B.imax = i; } }
        B.cmin = lo; B.cmax = hi; B.csum = s;
    }
    B.n[2] = n;
    n = lbc_read(4, b); if (n < 0) n = 0;
    if (n >= 14) for (int i = 0; i < 4; i++) B.t[i] = b[3 * i] == 0xff ? -99 : (signed char)b[3 * i + 2];
    B.n[4] = n;
    n = lbc_read(6, b); if (n < 0) n = 0;
    if (n >= 24) { B.shunt[0] = B.shunt[1] = B.shunt[2] = 0; for (int i = 0; i < 96; i++) if (b[i >> 2] >> (3 - (i & 3)) & 1) B.shunt[i >> 5] |= 1u << (i & 31); }
    B.n[6] = n;
    B.rounds++; return ST_OK;
}
