/* car.h - the car seen from above. Doors, lights, gear, temperatures and power come from frames the
 * car broadcasts; tyre pressures from 0x385, which we register ourselves. Motor temperature, heater,
 * compressor and the 12 V battery need read requests (READ CAR). Sources: OVMS vehicle_nissanleaf.cpp,
 * dalathegreat/leaf_can_bus_messages (CAR-can_AZE0.dbc) and its list of ZE1 requests; a 2011 car may
 * not know every request, the tile then stays empty.
 * SPDX-License-Identifier: GPL-3.0-or-later */
enum { Q_12V, Q_12A, Q_AC, Q_PTC, Q_AUX, Q_PLUG, Q_CHGMODE, Q_OBC, Q_MOTT, NQ };
static const struct { unsigned char inv, hi, lo; } qdef[NQ] = {
    { 0, 0x11, 0x03 }, { 0, 0x11, 0x83 }, { 0, 0x12, 0x61 }, { 0, 0x12, 0x62 }, { 0, 0x11, 0x52 },
    { 0, 0x12, 0x34 }, { 0, 0x11, 0x4e }, { 0, 0x12, 0x36 }, { 1, 0x11, 0x21 } };
static struct { volatile u32 poll, state, rounds; int val[NQ], ok[NQ]; } A;
static chan vcm = { 0x797, 0x79a, L"LEAFDASH_VCM" }, inv = { 0x784, 0x78c, L"LEAFDASH_INV" };
static chan tpms = { 0, 0x385, L"LEAFDASH_TPMS" };
static unsigned char tp[8]; static volatile u32 tp_ok;

static int car_round(void)
{
    static unsigned char b[256]; int any = ST_SILENT, dead[2] = { 0, 0 };
    for (int i = 0; i < NQ; i++) {
        int w = qdef[i].inv; unsigned char q[3] = { 0x22, qdef[i].hi, qdef[i].lo };
        A.ok[i] = 0;
        if (dead[w]) continue;                   /* a unit that stays silent is not asked again this round */
        int n = ask(w ? &inv : &vcm, q, 3, 2, b);
        if (n == ASK_NODRV) return ST_NODRV;
        if (n == ASK_SILENT) dead[w] = 1;
        if (n == ASK_REFUSED && any == ST_SILENT) any = ST_REFUSED;
        if (n < 1) continue;
        any = ST_OK; A.ok[i] = 1;
        A.val[i] = i == Q_12A ? (short)be16(b) : i == Q_OBC ? be16(b) : b[0];
    }
    if (any == ST_OK) A.rounds++;
    return any;
}

/* one wheel's pressure: tyre byte = psi * 4; shown in bar and psi */
static void wheel(int x, int y, int tx, int right, int raw)
{
    char b[24]; int psi10 = raw * 10 / 4, bar100 = raw * 1724 / 1000, low = raw && psi10 < 300;
    u16 c = !raw ? C_DIM : low ? C_RED : C_TEXT;
    fill(x, y, 16, 54, low ? C_RED : 0x4208); frame(x, y, 16, 54, 2, C_DIM);
    int n = wfix(b, bar100 / 10, 1); if (!raw) n = scpy(b, "--");
    text(&f26m, right ? tx : tx - twidth(&f26m, b), y + 2, b, c, C_BLACK);
    n = wdec(b, (psi10 + 5) / 10); if (!raw) n = scpy(b, "--"); scpy(b + n, " psi");
    text(&f13, right ? tx : tx - twidth(&f13, b), y + 34, b, C_GREY, C_BLACK);
}
/* filled shape with rounded corners */
static void rrect(int x, int y, int w, int h, int r, u16 c)
{
    for (int j = 0; j < h; j++) {
        int d = j < r ? r - j : j >= h - r ? j - (h - r) + 1 : 0, in = 0;
        while (d && (r - in) * (r - in) + d * d > r * r + r) in++;
        fill(x + in, y + j, w - 2 * in, 1, c);
    }
}
static void beam(int x, int y, int len, int spread, u16 c)       /* light cone upwards */
{ for (int j = 0; j < len; j++) fill(x - 5 - j * spread / len, y - j, 10 + 2 * j * spread / len, 1, blend(c, C_BLACK, j * 15 / len)); }

#define BX 338                                   /* car body */
#define BY 92
#define BW 124
#define BH 288
static void car_page(void)
{
    unsigned char d[8]; char b[40]; int n, ok;
    static const char *const gears[8] = { "-", "P", "R", "N", "D", "-", "-", "B" };
    static const char *const plugs[3] = { "NO", "PARTLY", "YES" };
#define TL(i) 8, 56 + (i) * 62, 172
#define TR(i) 620, 56 + (i) * 62, 172
    /* left column: temperatures and climate */
    ok = can(0x510, d); wfix(b, d[7] * 5 - 400, 1); tile(TL(0), "OUTSIDE", ok && d[7] != 0xff ? b : NOVAL, "°C", C_TEXT);
    int clim = (d[3] >> 1 & 0x3f) * 25;
    wfix(b, clim / 10, 1);                     tile(TL(5), "CLIMATE, TOTAL", ok ? b : NOVAL, "kW", C_TEXT);
    ok = can(0x5b3, d); wfix(b, d[0] * 10 / 4, 1); tile(TL(1), "HV BATTERY", ok && d[0] != 0xff ? b : NOVAL, "°C", C_TEXT);
    wdec(b, A.val[Q_MOTT] - 40);               tile(TL(2), "MOTOR", A.ok[Q_MOTT] ? b : NOVAL, "°C", C_TEXT);
    wdec(b, A.val[Q_AC] * 50);                 tile(TL(3), "A/C COMPRESSOR", A.ok[Q_AC] ? b : NOVAL, "W", C_TEXT);
    wdec(b, A.val[Q_PTC] * 250);               tile(TL(4), "PTC HEATER", A.ok[Q_PTC] ? b : NOVAL, "W", C_TEXT);
    /* right column: drive and charging */
    ok = can(0x260, d); int mr = d[2] << 4 | d[3] >> 4;
    wfix(b, mr / 2 - 1000, 1);                 tile(TR(0), "MOTOR POWER", ok ? b : NOVAL, "kW", C_TEXT);
    n = wfix(b, A.val[Q_12V] * 8 / 10, 1); 
    tile(TR(1), "12 V BATTERY", A.ok[Q_12V] ? b : NOVAL, "V", C_TEXT);
    if (A.ok[Q_12A]) { n = wfix(b, A.val[Q_12A] * 10 / 256, 1); scpy(b + n, " A"); text(&f15, 784 - twidth(&f15, b), 56 + 62 + 32, b, C_GREY, C_BOX); }
    wfix(b, A.val[Q_OBC], 1);                  tile(TR(2), "CHARGER OUTPUT", A.ok[Q_OBC] ? b : NOVAL, "kW", C_TEXT);
    tile(TR(3), "CHARGE PLUG", A.ok[Q_PLUG] && A.val[Q_PLUG] < 3 ? plugs[A.val[Q_PLUG]] : NOVAL, "", C_TEXT);
    ok = can(0x50a, d); wfix(b, d[3] * 2, 2);  tile(TR(4), "A/C PRESSURE SENSOR", ok && d[3] != 0xff ? b : NOVAL, "V", C_TEXT);
    ok = can(0x5c5, d); wdec(b, be24(d + 1));  tile(TR(5), "ODOMETER", ok ? b : NOVAL, "", C_TEXT);
    int brake = ok && (d[0] & 4);

    /* the car */
    unsigned char g[8]; int body = can(0x60d, g);
    int park = body && (g[0] & 6), low = body && (g[0] & 2), high = body && (g[1] & 0x88), fog = body && (g[1] & 1);
    int left = body && (g[1] & 0x20), right = body && (g[1] & 0x40), locked = body && (g[2] & 0x10);
    int door_fl = body && (g[0] & 0x10), door_fr = body && (g[0] & 8), door_rl = body && (g[0] & 0x20), door_rr = body && (g[0] & 0x40), hatch = body && (g[0] & 0x80);
    if (low || high) { u16 c = high ? 0x9e9f : 0xffb0; beam(BX + 22, BY + 4, high ? 34 : 22, 16, c); beam(BX + BW - 22, BY + 4, high ? 34 : 22, 16, c); }
    rrect(BX, BY, BW, BH, 34, 0x8c71); rrect(BX + 3, BY + 3, BW - 6, BH - 6, 32, 0xdefb);
    rrect(BX + 12, BY + 78, BW - 24, 46, 14, 0x2965);                /* windscreen */
    rrect(BX + 16, BY + 112, BW - 32, 104, 10, 0xbdf7);              /* roof */
    rrect(BX + 16, BY + 222, BW - 32, 30, 10, 0x2965);               /* rear window */
    fill(BX + 7, BY + 126, 5, 88, 0x2965); fill(BX + BW - 12, BY + 126, 5, 88, 0x2965);
    fill(BX - 9, BY + 92, 9, 10, 0x8c71); fill(BX + BW, BY + 92, 9, 10, 0x8c71);         /* mirrors */
    u16 lamp = low || high ? C_WHITE : park ? 0xffb0 : 0x8c71;
    rrect(BX + 12, BY + 12, 22, 12, 5, lamp); rrect(BX + BW - 34, BY + 12, 22, 12, 5, lamp);
    if (fog) { fill(BX + 38, BY + 4, 10, 5, C_AMBER); fill(BX + BW - 48, BY + 4, 10, 5, C_AMBER); }
    fill(BX + 8, BY + BH - 34, 8, 22, park ? C_RED : 0xa1a6); fill(BX + BW - 16, BY + BH - 34, 8, 22, park ? C_RED : 0xa1a6);
    if (left)  { fill(BX + 4, BY + 26, 8, 12, C_AMBER); fill(BX + 8, BY + BH - 12, 14, 6, C_AMBER); }
    if (right) { fill(BX + BW - 12, BY + 26, 8, 12, C_AMBER); fill(BX + BW - 22, BY + BH - 12, 14, 6, C_AMBER); }
    /* open doors stand out from the body, hinged at the front */
    static const short dy[2] = { 108, 164 };
    for (int k = 0; k < 4; k++) {
        int open = k == 0 ? door_fl : k == 1 ? door_fr : k == 2 ? door_rl : door_rr, y = BY + dy[k >> 1];
        if (open) for (int j = 0; j < 48; j++) { int o = j * 26 / 48; fill(k & 1 ? BX + BW - 2 + o : BX - 5 - o, y + j, 7, 1, C_RED); }
        else fill(k & 1 ? BX + BW - 3 : BX, y, 3, 48, 0x8c71);
    }
    if (hatch) { fill(BX + 14, BY + BH - 2, BW - 28, 12, C_RED); }
    ctext(&f15, BX, BW, BY + 138, !body ? "" : locked ? "LOCKED" : "UNLOCKED", 0x2965, 0xbdf7);
    ok = can(0x421, d);
    ctext(&f30m, BX, BW, BY + 162, ok ? gears[d[0] >> 3 & 7] : "-", C_BLACK, 0xbdf7);
    if (brake) ctext(&f13, BX, BW, BY + 198, "PARK BRAKE", 0xa000, 0xbdf7);
    /* wheels */
    int t = tp_ok;
    wheel(BX - 20, BY + 36, BX - 32, 0, t ? tp[2] : 0); wheel(BX + BW + 4, BY + 36, BX + BW + 32, 1, t ? tp[3] : 0);
    wheel(BX - 20, BY + 226, BX - 32, 0, t ? tp[5] : 0); wheel(BX + BW + 4, BY + 226, BX + BW + 32, 1, t ? tp[4] : 0);
    if (!body) ctext(&f15, 200, 400, 400, "no frames from the body computer yet", C_AMBER, C_BLACK);
    else if (door_fl || door_fr || door_rl || door_rr || hatch) ctext(&f15, 200, 400, 400, hatch && !(door_fl || door_fr || door_rl || door_rr) ? "TAILGATE OPEN" : "DOOR OPEN", C_RED, C_BLACK);
}
