/* candrv.h - our own client of the unit's CAN driver (CAN1:), next to the factory programs'.
 * The calls and the settings block are those of Consult.exe and Vehicle.exe
 * (EXP-2026-12-24-M1.70). Two kinds of channel:
 *   diagnostic: whole ISO 15765-2 messages; the driver splits, joins and sends flow control;
 *   broadcast:  the last frames of one id that the factory programs do not receive.
 * SPDX-License-Identifier: GPL-3.0-or-later */
typedef struct { u16 tx, rx; const WCHAR *evt; unsigned char dev, open; u32 ev; } chan;
static u32 can_h = 0xffffffff;
static volatile u32 can_step;                    /* the driver call that failed, 0 = none */

static u32 ioctl(u32 code, const void *in, u32 nin, void *out, u32 nout, u32 *ret)
{ u32 r = 0, ok = CE(DeviceIoControl, can_h, code, U(in), nin, U(out), nout, U(&r), 0); if (ret) *ret = r; return ok; }

/* c->tx = 0: broadcast id c->rx */
static int chan_open(chan *c)
{
    static unsigned char dcb[60], ntf[0x90]; u32 res = 0, *d = (u32 *)dcb, *t = (u32 *)ntf; unsigned char type = c->tx ? 2 : 1;
    if (c->open) return 1;
    can_step = 1;
    if (can_h == 0xffffffff) can_h = CE(CreateFileW, U(L"CAN1:"), 0xC0000000, 3, 0, 3, 0, 0);
    if (can_h == 0xffffffff) return 0;
    can_step = 2; if (!ioctl(0x80202000, &type, 1, dcb, 60, 0)) return 0;    /* default settings */
    if (c->tx) { dcb[4] = 1; d[2] = c->tx; d[3] = c->rx; dcb[16] = 1; dcb[17] = 0; d[8] = 0; d[9] = d[10] = d[11] = d[12] = 0x100; }
    else { dcb[0] = 1; d[3] = c->rx; d[5] = 1; dcb[24] = 4; d[7] = 10; dcb[32] = 0; for (int i = 33; i < 41; i++) dcb[i] = 0xff; dcb[41] = 0; }
    can_step = 3; if (!ioctl(0x80202004, dcb, 60, &c->dev, 1, 0) || c->dev == 0xff) return 0;
    can_step = 4; c->ev = CE(CreateEventW, 0, 0, 0, U(c->evt)); if (!c->ev) return 0;
    int n = 0; while (c->evt[n]) n++;
    ntf[0] = c->dev; t[4] = U(c->evt); t[5] = (n + 1) * 2;
    can_step = 5; if (!ioctl(0x80202008, ntf, 0x90, &res, 4, 0)) return 0;
    can_step = 6; if (!ioctl(0x8020200C, &c->dev, 1, &res, 4, 0)) return 0;
    can_step = 0; c->open = 1; return 1;
}
static int chan_send(chan *c, const unsigned char *p, u32 n)
{
    struct { unsigned char dev, pad[3]; const unsigned char *buf; u32 len; } w = { c->dev, {0}, p, n }; u32 res = 0;
    return ioctl(0x80202018, &w, 12, &res, 4, 0) != 0;
}
static int chan_recv(chan *c, unsigned char *p, u32 max, u32 ms)     /* one message or frame; its length or 0 */
{
    for (int i = 0; i < 2; i++) {
        u32 n = 0;
        if (ioctl(0x80202014, &c->dev, 1, p, max, &n) && n > 1) return n;
        if (i || !ms || CE(WaitForSingleObject, c->ev, ms)) break;
    }
    return 0;
}
/* One request; returns the length of the answer after its SID and echoed identifier bytes,
 * ASK_SILENT, ASK_REFUSED or ASK_NODRV. */
enum { ASK_SILENT = -1, ASK_REFUSED = -2, ASK_NODRV = -3 };
static int ask(chan *c, const unsigned char *q, int nq, int echo, unsigned char *out)
{
    static unsigned char m[256]; int n;
    if (!chan_open(c)) return ASK_NODRV;
    while (chan_recv(c, m, 256, 0)) ;            /* drop leftovers */
    if (!chan_send(c, q, nq)) return ASK_SILENT;
    for (int tries = 0; tries < 8; tries++) {
        n = chan_recv(c, m, 256, 1500);
        if (!n) return ASK_SILENT;
        if (m[0] == 0x7f && m[2] == 0x78) continue;      /* "wait" */
        if (m[0] == 0x7f) return ASK_REFUSED;
        if (m[0] != (q[0] | 0x40)) continue;
        int same = 1; for (int i = 1; i <= echo; i++) if (m[i] != q[i]) same = 0;
        if (!same) continue;
        for (int i = echo + 1; i < n; i++) out[i - echo - 1] = m[i];
        return n - echo - 1;
    }
    return ASK_SILENT;
}
