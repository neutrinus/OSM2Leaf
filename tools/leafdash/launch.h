/* launch.h - acceleration run: arms at standstill, starts by itself, stops the clock at 60 and
 * 100 km/h. Speed: broadcast 0x280 (0.01 km/h, one frame each 20 ms or so). The GPS speed is shown
 * beside it as a check; it comes once a second, too slow for the clock.
 * SPDX-License-Identifier: GPL-3.0-or-later */
#define NTR 392                                  /* trace: one point per 50 ms, 19.6 s */
enum { L_NOCAN, L_WAIT, L_ARMED, L_RUN, L_DONE };
static struct {
    volatile int st, kmh100, g1000, gpeak, vmax, kwpeak; int t60, t100, t0, dist_cm, n;
    int best60, best100, gps10, gps_ok;
    u16 v[NTR]; short a[NTR];
} L = { .st = L_NOCAN };
static u32 obj_id, fn_getid, fn_read;

static void gps_poll(void)                       /* 44-byte object: speed in 0.1 km/h at +28 */
{
    static u32 o[16]; static int tried;
    if (!tried) {
        u32 m = CE(LoadLibraryW, U(L"OBJDLL.dll")); tried = 1;
        if (m) { fn_getid = CE(GetProcAddressW, m, U(L"OBJ_GpsInfo_getObjID")); fn_read = CE(GetProcAddressW, m, U(L"OBJ_GpsInfo_read")); }
    }
    L.gps_ok = 0;
    if (!fn_getid || !fn_read) return;
    u32 a[4] = { U(&obj_id), 0, 0, 0 };
    if (!obj_id && ce_call((void *)fn_getid, 2, a)) return;
    if (!obj_id) return;
    a[0] = obj_id; a[1] = U(o);
    if (ce_call((void *)fn_read, 2, a)) return;
    L.gps10 = o[7]; L.gps_ok = 1;
}
static void launch_reset(void) { L.n = 0; L.t60 = L.t100 = L.dist_cm = L.gpeak = L.vmax = L.kwpeak = 0; }

/* speed samples with their times; acceleration = slope over the last 0.3 s or so */
#define NS 32
static struct { u32 t; int v; } S[NS]; static u32 s_n;
static void launch_sample(u32 now)
{
    unsigned char d[8];
    if (!can(0x280, d)) { L.st = L_NOCAN; return; }
    int v = be16(d + 4), pv = L.kmh100; if (v == 0xffff) return;
    static u32 pt, tr;
    if (L.st == L_NOCAN) { L.st = L_WAIT; pt = now; pv = v; }
    u32 dt = now - pt; if (dt > 1000) dt = 1000;
    S[s_n % NS].t = now; S[s_n % NS].v = v; s_n++;
    int k = s_n > 15 ? 15 : (int)s_n - 1;
    if (k > 2) {
        int dv = v - S[(s_n - 1 - k) % NS].v, ms = now - S[(s_n - 1 - k) % NS].t;
        if (ms > 50) L.g1000 = dv * 2833 / (ms * 10);            /* 0.01 km/h per ms -> 0.001 g: 1000/360/9.807*10 */
    }
    if (v == 0 && L.st != L_ARMED) {
        static u32 still; if (pv) still = now;
        if (now - still > 1500) L.st = L_ARMED;
    } else if (v > 0 && L.st == L_ARMED) { launch_reset(); L.t0 = pt; tr = pt; L.st = L_RUN; }
    if (L.st == L_RUN) {
        int run = now - L.t0;
        L.dist_cm += (v + pv) / 2 * (int)dt / 3600;
        if (v > L.vmax) L.vmax = v;
        if (L.g1000 > L.gpeak) L.gpeak = L.g1000;
        if (can(0x260, d)) { int kw10 = (d[2] << 4 | d[3] >> 4) / 2 - 1000; if (kw10 > L.kwpeak) L.kwpeak = kw10; }
        /* the moment of crossing, between two samples */
        if (!L.t60 && v >= 6000)   { L.t60 = run - (v > pv ? (int)dt * (v - 6000) / (v - pv) : 0);   if (!L.best60 || L.t60 < L.best60) L.best60 = L.t60; }
        if (!L.t100 && v >= 10000) { L.t100 = run - (v > pv ? (int)dt * (v - 10000) / (v - pv) : 0); if (!L.best100 || L.t100 < L.best100) L.best100 = L.t100; }
        while ((int)(now - tr) >= 50 && L.n < NTR) { L.v[L.n] = v; L.a[L.n] = L.g1000; L.n++; tr += 50; }
        if (L.t100 || run > 60000) L.st = L_DONE;
    }
    L.kmh100 = v; pt = now;
}
static void wsec(char *b, int ms) { if (ms) wfix(b, (ms + 5) / 10, 2); else scpy(b, NOVAL); }

static void launch_page(u32 now)
{
    static const char *const st[] = { "NO SPEED FROM THE CAR", "STOP TO ARM", "READY - GO", "RUNNING", "FINISHED - STOP TO ARM AGAIN" };
    char b[32]; int n; u16 sc = L.st == L_ARMED ? C_GREEN : L.st == L_RUN ? C_AMBER : C_GREY;
    ctext(&f22b, 200, 400, 12, st[L.st], sc, C_BLACK);
    /* speed */
    wdec(b, L.kmh100 / 100); text(&f100, 236 - twidth(&f100, b), 52, b, C_WHITE, C_BLACK); text(&f15, 242, 128, "km/h", C_GREY, C_BLACK);
    n = scpy(b, "GPS "); if (L.gps_ok) wfix(b + n, L.gps10, 1); else scpy(b + n, NOVAL);
    text(&f20m, 20, 160, b, L.gps_ok ? C_CYAN : C_DIM, C_BLACK);
    /* clocks */
    struct { const char *l; int v; } ck[4] = { { "0-60 km/h", L.t60 }, { "0-100 km/h", L.t100 }, { "BEST 0-60", L.best60 }, { "BEST 0-100", L.best100 } };
    int live = L.st == L_RUN ? (int)(now - L.t0) : 0;
    for (int i = 0; i < 4; i++) {
        int v = ck[i].v, run = i < 2 && !v && live; wsec(b, run ? live : v);
        tile(296 + (i & 1) * 126, 56 + (i >> 1) * 62, 120, ck[i].l, b, "s", run ? C_AMBER : i < 2 ? C_WHITE : C_GREEN);
    }
    /* g */
    int g = L.g1000; wfix(b, (g < 0 ? g - 5 : g + 5) / 10, 2);  tile(556, 56, 114, "ACCELERATION", b, "g", C_WHITE);
    wfix(b, (L.gpeak + 5) / 10, 2);  tile(676, 56, 116, "PEAK", b, "g", C_TEXT);
    wfix(b, L.kwpeak, 1);            tile(556, 118, 114, "MOTOR PEAK", b, "kW", C_TEXT);
    wdec(b, L.dist_cm / 100);        tile(676, 118, 116, "DISTANCE", b, "m", C_TEXT);
    /* trace: speed 0-120 km/h, acceleration 0-0.6 g, 2 s grid */
    int x0 = 40, y0 = 412, h = 210; char *p = b;
    for (int s = 0; s <= 18; s += 2) { fill(x0 + s * 38, y0 - h, 1, h, C_LINE); wdec(p, s); ctext(&f13, x0 + s * 38 - 15, 30, y0 + 2, p, C_GREY, C_BLACK); }
    for (int v = 0; v <= 120; v += 20) { int y = y0 - v * h / 120; fill(x0, y, 700, 1, v == 60 || v == 100 ? C_DIM : C_LINE); wdec(p, v); text(&f13, x0 - 6 - twidth(&f13, p), y - 8, p, C_GREY, C_BLACK);
        wfix(p, v / 2 / 10, 1); if (v % 40 == 0) text(&f13, x0 + 706, y - 8, p, C_AMBER, C_BLACK); }
    int px = 0, pvy = y0, pay = y0;
    for (int i = 0; i < L.n; i++) {
        int x = x0 + i * 19 / 10, vy = y0 - L.v[i] * h / 12000, ay = y0 - L.a[i] * h / 600;
        if (vy < y0 - h) vy = y0 - h;
        if (ay < y0 - h) ay = y0 - h;
        if (ay > y0) ay = y0;
        if (i) { int a = ay < pay ? ay : pay, c = ay < pay ? pay : ay; fill(px, a, x - px + 1, c - a + 2, C_AMBER); a = vy < pvy ? vy : pvy; c = vy < pvy ? pvy : vy; fill(px, a, x - px + 1, c - a + 3, C_CYAN); }
        px = x; pvy = vy; pay = ay;
    }
    text(&f13, x0 + 6, y0 - h + 2, "km/h", C_CYAN, C_BLACK); text(&f13, x0 + 48, y0 - h + 2, "g", C_AMBER, C_BLACK);
}
