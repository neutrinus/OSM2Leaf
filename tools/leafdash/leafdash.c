/* leafdash.c - LEAFDASH.DLL: diagnostic screens for the QY7 unit (Leaf ZE0), EU 2011 firmware X210ECNI.158.
 *
 * tools/ze0_leafdash.py makes ScreenStateCC load this DLL at the first screen event after start.
 * The DLL then watches the screen events: a tap on "Vehicle Signals" in the hidden service menu
 * shows our screens on top of that page, on our own display plane. BACK sits on the page's own
 * BACK button, and that tap goes through, so the unit returns to the service menu by itself. Any
 * hardware key, the rear camera event and gear R (0x421) hide us too.
 *
 * Broadcast values come from the RAM table "last frame of each registered id" (method of leafmod's
 * leafspy.c, wbielak-stack/OSM2Leaf, GPL-3.0); our own channels get a record in it too. Cell voltages need read requests to the
 * battery controller; they are sent only while the owner has switched them on, on this screen.
 *
 * SPDX-License-Identifier: GPL-3.0-or-later */
#include "ce.h"
IMPORT(CreateThread); IMPORT(CloseHandle); IMPORT(Sleep); IMPORT(OutputDebugStringW); IMPORT(SetKMode);
IMPORT(GetTickCount); IMPORT(GlobalMemoryStatus); IMPORT(CreateFileW); IMPORT(WriteFile); IMPORT(SetFilePointer);
IMPORT(GetLocalTime); IMPORT(AllocPhysMem); IMPORT(VirtualProtect); IMPORT(LoadLibraryW); IMPORT(GetProcAddressW);
IMPORT(CreateEventW); IMPORT(EventModify); IMPORT(WaitForSingleObject); IMPORT(CeSetThreadPriority);
IMPORT(DeviceIoControl); IMPORT(FindWindowW); IMPORT(SetWindowLongW); IMPORT(CallWindowProcW);
#include "gfx.h"
#include "candrv.h"
#include "lbc.h"

/* X210ECNI.158; the hook is refused when the slot does not hold StateContext::EventHandler */
#define IAT_EVENTHANDLER ((volatile u32 *)0x01cda1e4)
#define EV_OPEN      0x0c03      /* SK_SCT_VEHICLE_SIGNALS_CLICK */
#define EV_HWK_FIRST 0x0865      /* SK_HWK_*: the keys on the bezel and the steering wheel */
#define EV_HWK_LAST  0x0873
#define EV_CAMERA    0x0068      /* CAMERA_CC_ITR_VIDEO_SCREEN_ON_REAR */

enum { TAB_BATTERY, TAB_CAR, TAB_LAUNCH, TAB_COMFORT, TAB_RAW, NTAB };
static const char *const tabname[NTAB] = { "BATTERY", "CAR", "LAUNCH", "COMFORT", "RAW" };
static volatile u32 g_tab, g_tap, g_tapx, g_tapy;
static u32 g_wake, orig_evh, g_wndold;

static void say(const char *s)
{ WCHAR w[128]; int k = 0; while (s[k] && k < 120) { w[k] = (unsigned char)s[k]; k++; } w[k++] = '\r'; w[k++] = '\n'; w[k] = 0; CE(OutputDebugStringW, U(w)); }
static void sayx(const char *s, u32 v) { char b[96]; int n = scpy(b, "LEAFDASH "); n += scpy(b + n, s); whex(b + n, v, 8); say(b); }

/* ---- last broadcast frames ---- */
#define STRIDE 0x5c
#define TAB_N 27                                 /* 25 received ids and room for a neighbour */
static u32 tab_lo;                               /* physical address of the record of 0x260 */
static u32 rd32(u32 phys) { return *(volatile u32 *)(0xa0000000u | phys); }
static u32 find_table(void)
{
    u32 ms[8] = { 32 }, sz = 0x01000000; CE(GlobalMemoryStatus, U(ms));
    while (sz < ms[2] && sz < 0x10000000u) sz <<= 1;
    for (u32 p = 0x08000000u; p < 0x08000000u + sz - 0x800; p += 4)
        if (*(volatile u32 *)(0x80000000u | p) == 0x260 && rd32(p + STRIDE) == 0x280 && rd32(p + 2 * STRIDE) == 0x2de
            && rd32(p + 5 * STRIDE) == 0x50d && rd32(p + 10 * STRIDE) == 0x5c5) return p;
    return 0;
}
static int can(u32 id, unsigned char *d)         /* 1 = received at least once */
{
    if (tab_lo) for (int r = 0; r < TAB_N; r++) {
        u32 a = tab_lo + r * STRIDE;
        if (rd32(a) != id) continue;
        if (!rd32(a + 4)) return 0;
        u32 *q = (u32 *)d; q[0] = rd32(a + 8); q[1] = rd32(a + 12); return 1;
    }
    return 0;
}

/* ---- parts of a page ---- */
static void tile(int x, int y, int w, const char *label, const char *val, const char *unit, u16 c)
{
    fill(x, y, w, 58, C_BOX);
    text(&f13, x + 8, y + 5, label, C_GREY, C_BOX);
    int e = text(&f26m, x + 8, y + 22, val, c, C_BOX);
    text(&f15, e + 5, y + 32, unit, C_GREY, C_BOX);
}
static void button(int x, int y, int w, int h, const char *s, int on)
{ fill(x, y, w, h, on ? C_CYAN : C_BOX); frame(x, y, w, h, 2, on ? C_CYAN : C_DIM); ctext(&f22b, x, w, y + (h - 26) / 2, s, on ? C_BLACK : C_TEXT, on ? C_CYAN : C_BOX); }
#define NOVAL "--"

#include "car.h"
#include "launch.h"
#include "comfort.h"

/* ---- battery ---- */
#define CH_X 52
#define CH_Y 176
#define CH_H 216
static void battery_page(void)
{
    unsigned char d[8]; char b[80]; int n, ok, have = B.rounds > 0;
    ok = can(0x5b3, d) && !(d[0] == 0xff && d[1] == 0xff);
    int soh = d[1] >> 1, gids = (d[4] & 1) << 8 | d[5];
    wfix(b, B.soc10000 / 1000, 1); tile(8, 56, 124, "SOC", have ? b : NOVAL, "%", C_WHITE);
    wdec(b, soh);                  tile(136, 56, 90, "SOH", ok ? b : NOVAL, "%", C_TEXT);
    wdec(b, gids);                 tile(230, 56, 100, "GIDS", ok ? b : NOVAL, "", C_TEXT);
    wfix(b, B.ah10000 / 100, 2);   tile(334, 56, 130, "CAPACITY", have ? b : NOVAL, "Ah", C_TEXT);
    wfix(b, B.hx100 / 10, 1);      tile(468, 56, 104, "HX", have ? b : NOVAL, "%", C_TEXT);
    wfix(b, B.pack10mv / 10, 1);   tile(576, 56, 106, "PACK", have ? b : NOVAL, "V", C_TEXT);
    int amp10 = B.ma_div / 1024 * 10 + B.ma_div % 1024 * 10 / 1024;
    wfix(b, amp10, 1);             tile(686, 56, 106, "CURRENT", have ? b : NOVAL, "A", C_TEXT);

    if (!have) {
        frame(8, 124, 784, 268, 2, C_LINE);
        ctext(&f22b, 8, 784, 170, "Cell voltages are not broadcast by the car.", C_TEXT, C_BLACK);
        ctext(&f15, 8, 784, 212, "READ CELLS asks the battery controller for them (read requests 21 01, 02, 04, 06 on 79B).", C_GREY, C_BLACK);
        ctext(&f15, 8, 784, 236, "Nothing is written to the car. First try: standing still.", C_GREY, C_BLACK);
        if (B.state == ST_ASKING) ctext(&f22b, 8, 784, 300, "Asking...", C_CYAN, C_BLACK);
        if (B.state == ST_SILENT) ctext(&f22b, 8, 784, 300, "No answer from the battery controller (7BB).", C_AMBER, C_BLACK);
        if (B.state == ST_REFUSED) ctext(&f22b, 8, 784, 300, "The battery controller refused the request.", C_AMBER, C_BLACK);
        if (B.state == ST_NODRV) { n = scpy(b, "CAN driver call failed, step "); wdec(b + n, can_step); ctext(&f22b, 8, 784, 300, b, C_RED, C_BLACK); }
        return;
    }
    /* summary line */
    int x = 8, avg = B.csum / 96;
    struct { const char *l; int v, cell; u16 c; } s[4] = { { "MIN ", B.cmin, B.imin, C_RED }, { "AVG ", avg, -1, C_TEXT }, { "MAX ", B.cmax, B.imax, C_GREEN }, { "DIFF ", B.cmax - B.cmin, -1, C_WHITE } };
    for (int i = 0; i < 4; i++) {
        x = text(&f15, x, 137, s[i].l, C_GREY, C_BLACK); wdec(b, s[i].v); x = text(&f22b, x, 130, b, s[i].c, C_BLACK);
        x = text(&f13, x + 3, 139, "mV", C_GREY, C_BLACK);
        if (s[i].cell >= 0) { n = scpy(b, " #"); wdec(b + n, s[i].cell + 1); x = text(&f15, x, 137, b, C_GREY, C_BLACK); }
        x += 16;
    }
    n = scpy(b, "");
    for (int i = 0; i < 4; i++) if (B.n[4] && B.t[i] != -99) { n += wdec(b + n, B.t[i]); n += scpy(b + n, "°C  "); }
    text(&f15, 792 - twidth(&f15, b), 137, b, C_TEXT, C_BLACK);
    /* chart: the scale covers the cells, at least 40 mV, in round steps */
    int lo = B.cmin, hi = B.cmax, step = 10;
    if (hi - lo < 40) { lo -= (40 - (hi - lo)) / 2; hi = lo + 40; }
    while ((hi - lo) / step > 6) step = step == 10 ? 20 : step == 20 ? 50 : step * 2;
    lo = (lo - step / 2) / step * step; hi = (hi + step) / step * step;
    if (lo < 0) lo = 0;
    int span = hi - lo;
    for (int v = lo; v <= hi; v += step) {
        int y = CH_Y + CH_H - (v - lo) * CH_H / span;
        fill(CH_X, y, 740, 1, C_LINE); wdec(b, v); text(&f13, CH_X - 6 - twidth(&f13, b), y - 8, b, C_GREY, C_BLACK);
    }
    int bars = 0;
    for (int i = 0; i < 96; i++) {
        int h = (B.cell[i] - lo) * CH_H / span, bx = CH_X + 4 + i * 23 / 3;
        int bal = B.n[6] && (B.shunt[i >> 5] >> (i & 31) & 1);
        if (h < 1) h = 1;
        if (h > CH_H) h = CH_H;
        fill(bx, CH_Y + CH_H - h, 6, h, i == B.imin ? C_RED : i == B.imax ? C_GREEN : bal ? C_AMBER : C_CYAN); bars += bal;
        if (i % 8 == 7 || !i) { wdec(b, i + 1); ctext(&f13, bx - 10, 26, CH_Y + CH_H + 2, b, C_GREY, C_BLACK); }
    }
    int ay = CH_Y + CH_H - (avg - lo) * CH_H / span; fill(CH_X, ay, 740, 1, C_WHITE);
    if (bars) { n = scpy(b, "amber: shunt on, "); wdec(b + n, bars); text(&f13, CH_X, 158, b, C_AMBER, C_BLACK); }
}

/* ---- every received frame, for checking the meanings on a real car ---- */
static void raw_page(void)
{
    static unsigned char old[28][8]; char b[8]; int k = 0;
    for (int r = 0; tab_lo && r < TAB_N && k < 26; r++) {
        u32 a = tab_lo + r * STRIDE, id = rd32(a); unsigned char d[8];
        if (id < 0x100 || id > 0x7ff) continue;
        int ok = can(id, d), x = 8 + (k / 13) * 396, y = 58 + (k % 13) * 27;
        whex(b, id, 3); text(&f20m, x, y, b, ok ? C_CYAN : C_DIM, C_BLACK);
        for (int i = 0; i < 8; i++) { whex(b, d[i], 2); text(&f20m, x + 56 + i * 40, y, ok ? b : "--", !ok ? C_DIM : d[i] != old[k][i] ? C_AMBER : C_TEXT, C_BLACK); old[k][i] = d[i]; }
        k++;
    }
    int x = 8 + (k / 13) * 396, y = 58 + (k % 13) * 27;
    if (k < 26) { text(&f20m, x, y, "385", tp_ok ? C_CYAN : C_DIM, C_BLACK); for (int i = 0; i < 8; i++) { whex(b, tp[i], 2); text(&f20m, x + 56 + i * 40, y, tp_ok ? b : "--", tp_ok ? C_TEXT : C_DIM, C_BLACK); } }
}

/* ---- log on the card, only after a tap: the first round of a read, or SAVE on the RAW page ---- */
static char lb[2048]; static volatile u32 g_save, g_saved;
static void log_write(int n)
{
    u32 h = CE(CreateFileW, U(L"\\SystemSD\\LEAFDASH.TXT"), 0x40000000, 1, 0, 4, 0x80, 0), done = 0;
    if (h == 0xffffffff) { g_saved = 2; return; }
    lb[n++] = '\r'; lb[n++] = '\n';
    CE(SetFilePointer, h, 0, 0, 2); g_saved = CE(WriteFile, h, U(lb), n, U(&done), 0) && done == (u32)n ? 1 : 2;
    CE(CloseHandle, h);
}
static int log_head(const char *what, int state)
{
    u16 t[8] = { 0 }; CE(GetLocalTime, U(t)); int n = 0; static const char sep[6] = "-- ::";
    static const unsigned char f[6] = { 0, 1, 3, 4, 5, 6 };
    for (int i = 0; i < 6; i++) { if (t[f[i]] < 10) lb[n++] = '0'; n += wdec(lb + n, t[f[i]]); lb[n++] = sep[i] ? sep[i] : ' '; }
    n += scpy(lb + n, what); lb[n++] = ' '; n += wdec(lb + n, state); return n;
}
static void log_battery(void)
{
    int n = log_head("battery state", B.state);
    const struct { const char *k; int v; } f[] = { { " len", B.n[1] }, { "/", B.n[2] }, { "/", B.n[4] }, { "/", B.n[6] }, { " cur1024", B.ma_div },
        { " pack10mV", B.pack10mv }, { " hx100", B.hx100 }, { " soc10000", B.soc10000 }, { " ah10000", B.ah10000 }, { " t", B.t[0] }, { ",", B.t[1] }, { ",", B.t[2] }, { ",", B.t[3] } };
    if (B.state == ST_OK) {
        for (u32 i = 0; i < sizeof f / sizeof *f; i++) { n += scpy(lb + n, f[i].k); if (f[i].k[0] == ' ') lb[n++] = '='; n += wdec(lb + n, f[i].v); }
        n += scpy(lb + n, " mV="); for (int i = 0; i < 96; i++) { n += wdec(lb + n, B.cell[i]); lb[n++] = i < 95 ? ',' : ' '; }
        n += scpy(lb + n, "shunt="); for (int i = 0; i < 3; i++) n += whex(lb + n, B.shunt[i], 8);
    }
    log_write(n);
}
static void log_car(void)
{
    int n = log_head("car state", A.state);
    for (int i = 0; i < NQ; i++) { n += scpy(lb + n, qdef[i].inv ? " inv" : " vcm"); n += whex(lb + n, qdef[i].hi << 8 | qdef[i].lo, 4); lb[n++] = '='; n += A.ok[i] ? wdec(lb + n, A.val[i]) : scpy(lb + n, "none"); }
    log_write(n);
}
static int log_raw(void)                         /* kernel mode: reads the frame table */
{
    int n = log_head("frames", 0); unsigned char d[8];
    for (int r = 0; tab_lo && r < TAB_N; r++) {
        u32 id = rd32(tab_lo + r * STRIDE); if (id < 0x100 || id > 0x7ff || !can(id, d)) continue;
        lb[n++] = ' '; n += whex(lb + n, id, 3); lb[n++] = '='; for (int i = 0; i < 8; i++) n += whex(lb + n, d[i], 2);
    }
    if (tp_ok) { n += scpy(lb + n, " 385="); for (int i = 0; i < 8; i++) n += whex(lb + n, tp[i], 2); }
    return n;
}

static const char *const st_name[] = { "", "asking...", "", "last request: no answer", "last request refused", "CAN driver error" };
static void render(void)
{
    fill(0, 0, W, H, C_BLACK);
    text(&f22b, 14, 12, tabname[g_tab], C_CYAN, C_BLACK);
    button(672, 6, 112, 42, "BACK", 0);
    u32 st = g_tab == TAB_BATTERY && B.rounds ? B.state : g_tab == TAB_CAR ? A.state : 0;
    text(&f15, 200, 18, st_name[st], st > ST_OK ? C_AMBER : C_GREY, C_BLACK);
    switch (g_tab) {
    case TAB_BATTERY: battery_page(); button(560, 432, 232, 42, B.poll ? "STOP READING" : "READ CELLS", B.poll); break;
    case TAB_CAR:     car_page();     button(560, 432, 232, 42, A.poll ? "STOP READING" : "READ CAR", A.poll); break;
    case TAB_LAUNCH:  launch_page(CE0(GetTickCount)); button(560, 432, 232, 42, "CLEAR", 0); break;
    case TAB_COMFORT: comfort_page(); break;
    case TAB_RAW:     raw_page();     button(560, 432, 232, 42, g_saved == 1 ? "SAVED" : g_saved == 2 ? "NOT SAVED" : "SAVE TO CARD", 0); break;
    }
    for (int i = 0; i < NTAB; i++) {
        int on = (int)g_tab == i, x = 8 + i * 108; fill(x, 432, 104, 42, on ? C_CYAN : C_BOX);
        ctext(&f15, x, 104, 445, tabname[i], on ? C_BLACK : C_TEXT, on ? C_CYAN : C_BOX);
    }
}

/* ---- touch: the unit's one window for touch and keys belongs to this process ---- */
static u32 wndhook(u32 hwnd, u32 msg, u32 wp, u32 lp)
{
    if (g_visible && msg >= 0x200 && msg <= 0x202) {
        int x = (short)(lp & 0xffff), y = (short)(lp >> 16);
        static u32 back;
        if (msg == 0x201) { back = x >= 660 && y < 60; if (!back) { g_tapx = x; g_tapy = y; g_tap = 1; CE(EventModify, g_wake, 3); } }
        if (!back) return 0;
        if (msg == 0x202) { back = 0; g_want = 0; }          /* the page below gets the whole tap */
    }
    return CE(CallWindowProcW, g_wndold, hwnd, msg, wp, lp);
}
static void on_tap(int x, int y)
{
    if (y >= 426 && x < 548) { u32 t = (x - 4) / 108; if (t < NTAB && t != g_tab) { g_tab = t; g_saved = 0; } return; }
    if (y >= 426) {
        if (g_tab == TAB_BATTERY) B.poll ^= 1;
        if (g_tab == TAB_CAR) A.poll ^= 1;
        if (g_tab == TAB_LAUNCH) { launch_reset(); L.best60 = L.best100 = 0; L.st = L_WAIT; }
        if (g_tab == TAB_RAW) g_save = 1;
        return;
    }
    if (g_tab == TAB_COMFORT && F.shm && F.shm[3] == 1 && y > 160 && y < 270) {
        if (x > 130 && x < 236 && F.shm[11] > 0) F.step = -1;
        if (x > 564 && x < 670 && F.shm[11] < 7) F.step = 1;
    }
}

/* ---- screen events ---- */
static void hook_evh(u32 ctx, u32 id)
{
    if (id == EV_OPEN && g_ready) { g_want = 1; CE(EventModify, g_wake, 3); }
    else if (g_want && ((id >= EV_HWK_FIRST && id <= EV_HWK_LAST) || id == EV_CAMERA)) g_want = 0;
    const u32 a[4] = { ctx, id, 0, 0 };
    ce_call((void *)orig_evh, 2, a);
}
static int install_hooks(void)
{
    u32 ss = CE(LoadLibraryW, U(L"ScreenState.dll")), old = 0;
    u32 evh = ss ? CE(GetProcAddressW, ss, U(L"?EventHandler@StateContext@ScreenState@HCXFC@@QAAXH@Z")) : 0;
    CE(VirtualProtect, U(IAT_EVENTHANDLER), 4, 0x04, U(&old));
    if (!evh || *IAT_EVENTHANDLER != evh) { sayx("hook refused, slot holds ", *IAT_EVENTHANDLER); return 0; }
    orig_evh = evh;
    u32 wnd = CE(FindWindowW, U(L"AUIAPP"), 0);
    if (wnd) g_wndold = CE(SetWindowLongW, wnd, (u32)-4, U(wndhook));
    if (!g_wndold) { sayx("no touch window ", wnd); return 0; }
    *IAT_EVENTHANDLER = U(hook_evh);
    return 1;
}

#define REDRAW() CE(EventModify, g_wake, 3)
/* All CAN driver work, one request at a time. Requests go out only for a switch the owner turned on
 * on this screen, and stop when the screen closes or a control unit does not answer. */
static u32 can_thread(void *arg)                 /* user mode, like the unit's own CAN clients */
{
    u32 tb = 0, ta = 0, wasb = 0, wasa = 0, tpms_tried = 0;
    for (;;) {
        CE(Sleep, 100);
        if (!g_visible) { wasb = wasa = 0; continue; }
        u32 now = CE0(GetTickCount);
        if (g_tab == TAB_CAR || g_tab == TAB_RAW) {      /* listening only */
            unsigned char d[8];
            if (!tpms_tried) { tpms_tried = 1; chan_open(&tpms); sayx("TPMS channel, failed step ", can_step); }
            while (tpms.open && chan_recv(&tpms, d, 8, 0) == 8) { for (int i = 0; i < 8; i++) tp[i] = d[i]; tp_ok = 1; }
        }
        if (g_save) { g_save = 0; CE(SetKMode, 1); int n = log_raw(); CE(SetKMode, 0); log_write(n); REDRAW(); }
        if (B.poll && (!wasb || now - tb > 5000)) {
            B.state = ST_ASKING; REDRAW();
            B.state = lbc_round(); tb = CE0(GetTickCount);
            sayx("battery state ", B.state); sayx("cells min/max ", B.cmin << 16 | B.cmax);
            if (B.state != ST_OK) B.poll = 0;
            if (!wasb) log_battery();
            wasb = 1; REDRAW();
        }
        if (!B.poll) wasb = 0;
        if (A.poll && (!wasa || now - ta > 2000)) {
            if (!wasa) { A.state = ST_ASKING; REDRAW(); }
            A.state = car_round(); ta = CE0(GetTickCount);
            if (A.state != ST_OK) A.poll = 0;
            if (!wasa) { sayx("car state ", A.state); log_car(); }
            wasa = 1; REDRAW();
        }
        if (!A.poll) wasa = 0;
        if (g_tab == TAB_COMFORT) {
            if (!F.tried) { F.tried = 1; comfort_init(); sayx("settings block ", U(F.shm)); REDRAW(); }
            if (F.step) { int up = F.step > 0; F.step = 0; comfort_step(up); REDRAW(); }
        }
    }
    return 0;
}
static u32 launch_thread(void *arg)
{
    u32 tg = 0;
    CE(SetKMode, 1);                             /* reads the frame table */
    for (;;) {
        if (!g_visible || g_tab != TAB_LAUNCH) { CE(Sleep, 200); continue; }
        u32 now = CE0(GetTickCount); launch_sample(now);
        if (now - tg > 300) { tg = now; gps_poll(); }
        CE(Sleep, 10);
    }
    return 0;
}
static void start(u32 (*fn)(void *), int prio)
{ u32 h = CE(CreateThread, 0, 0, U(fn), 0, 0, 0); if (h) { if (prio) CE(CeSetThreadPriority, h, prio); CE(CloseHandle, h); } }

static u32 worker(void *arg)
{
    u32 cur = 0;
    CE(SetKMode, 1);
    CE(Sleep, 3000);                             /* let the start-up finish first */
    g_wake = CE(CreateEventW, 0, 0, 0, 0);
    if (!plane_init()) { say("LEAFDASH display plane not free"); return 0; }
    if (!install_hooks()) return 0;
    tab_lo = find_table(); sayx("frame table ", tab_lo);
    start(keeper, 150); start(can_thread, 0); start(launch_thread, 200);
    g_ready = 1; say("LEAFDASH ready");
    u32 seen = 0;
    for (;;) {
        CE(WaitForSingleObject, g_wake, !g_want ? 1000 : g_tab == TAB_LAUNCH ? 80 : 500);
        if (!g_want) { seen = 0; B.poll = A.poll = 0; continue; }
        unsigned char d[8];                      /* R: the picture belongs to the rear camera */
        if (can(0x421, d) && (d[0] >> 3 & 7) == 2) { g_want = 0; continue; }
        if (g_tap) { g_tap = 0; on_tap(g_tapx, g_tapy); }
        fb = (volatile u16 *)fbva[cur]; render(); g_front = fbphys[cur]; cur ^= 1;
        if (!seen) { seen = 1; say("LEAFDASH shown"); }
    }
    return 0;
}

int DllMain(void *hinst, u32 reason, void *reserved)
{
    static u32 started;
    if (reason == 1 && !started) { started = 1; start(worker, 0); }
    return 1;
}
