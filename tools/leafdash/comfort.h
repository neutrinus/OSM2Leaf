/* comfort.h - Light Off Delay, the Comfort item for which the EU skin has no row. We use the unit's
 * own way: Vehicle.exe reads the value from the body computer at start and keeps it in the block of
 * memory it shares with ComfortCC.dll; "one step down / up" are the messages 0x406 / 0x407 that
 * ComfortCC sends for this item (EXP-2026-12-24-M1.70). Vehicle.exe then writes 3B 39 value to
 * 0x71E and updates the block when the car has accepted it.
 * tools/ze0_leafdash.py lets the EU Vehicle.exe keep the "supported" flag, which it clears itself.
 * SPDX-License-Identifier: GPL-3.0-or-later */
static struct { volatile unsigned char *shm; u32 send; volatile int step, sent; int tried; } F;

static void comfort_init(void)
{
    /* the block's name is the C++ name of its type, as the runtime of the unit spells it */
    static struct { u32 vt, cache; char name[32]; } ti = { 0, 0, ".?AUtagCOMFORT_SHARED_DATA@@" };
    static u32 obj[32]; u32 mem = CE(LoadLibraryW, U(L"HCXMemory.dll")), core = CE(LoadLibraryW, U(L"coredll.dll")), wrap = CE(LoadLibraryW, U(L"VehicleCCWrapper.dll"));
    if (!mem || !core || !wrap) return;
    u32 ctor = CE(GetProcAddressW, mem, 24), open = CE(GetProcAddressW, mem, 23), name = CE(GetProcAddressW, core, 1566);
    F.send = CE(GetProcAddressW, wrap, U(L"VCL_WRAP_sendVehicleIpcMessage"));
    if (!ctor || !open || !name) return;
    u32 a[4] = { U(obj), 0, 0, 0 }; ce_call((void *)ctor, 2, a);
    a[0] = U(&ti); a[1] = ce_call((void *)name, 1, a); a[0] = U(obj); a[2] = 15;
    if (a[1]) F.shm = (volatile unsigned char *)ce_call((void *)open, 3, a);
}
static void comfort_step(int up)
{
    const u32 a[8] = { 0xa3000007u, 0xa1000001u, up ? 0x407 : 0x406, 0, 0, 0, 0, 0 };
    if (F.send) { ce_call((void *)F.send, 5, a); F.sent++; }
}
static void comfort_page(void)
{
    int val = F.shm ? F.shm[11] : 0;
    ctext(&f22b, 0, W, 84, "Light Off Delay", C_TEXT, C_BLACK);
    ctext(&f15, 0, W, 116, "How long the headlights stay on after you leave the car.", C_GREY, C_BLACK);
    if (F.shm && F.shm[3] == 1) {
        /* the unit sorts the car's codes 1, 2, 0, 3...7 into steps 0...7; in the service manual's list
         * (BCM, "ILL DELAY SET", mode = code + 1) that is off, 30, 45, 60, 90, 120, 150, 180 s */
        static const char *const sec[8] = { "OFF", "30", "45", "60", "90", "120", "150", "180" };
        for (int i = 0; i < 8; i++) { fill(236 + i * 42, 182, 36, 64, i <= val ? C_CYAN : C_BOX); ctext(&f15, 236 + i * 42, 36, 252, sec[i], i == val ? C_WHITE : C_GREY, C_BLACK); }
        button(140, 178, 80, 72, "-", 0); button(580, 178, 80, 72, "+", 0);
        ctext(&f15, 0, W, 290, "seconds, with all doors closed", C_GREY, C_BLACK);
        ctext(&f15, 0, W, 340, "The step moves only after the car has accepted the change.", C_GREY, C_BLACK);
    } else {
        ctext(&f22b, 0, W, 200, !F.shm ? "The unit's settings memory was not found." : "The car has not reported this setting.", C_AMBER, C_BLACK);
        ctext(&f15, 0, W, 240, "The other settings are in Settings > Comfort.", C_GREY, C_BLACK);
    }
}
