// MapCardLock: a self-locking map card for the Nissan Leaf ZE0 head unit
// (Clarion QY7XXX, Windows CE 5.0, SH-4).
//
// It replaces PRGUpdate.exe in both image-B banks of a map card. Image B runs
// only in Software Update mode, so the card works normally afterwards. On
// start it locks the card it booted from (DSK1:, map slot B) with the
// password stored in this unit's PROD block (+0x100, 16 bytes), the same
// thing stock PRGUpdate.exe SecurityLock does on a unit without a PIN
// (EXP-2026-12-21-M2.31). Then it leaves update mode.
//
// The password is never shown, logged or written anywhere.
//
// Built against LeafSDTools (GPL-3.0, github.com/developerfromjokela/
// leafsdtools): its display, touch, flash and logger code. See build.sh.
//
// SPDX-License-Identifier: GPL-3.0-or-later

#include "stdafx.h"
#include "Display.h"
#include "Touch.h"
#include "Flash.h"
#include "Logger.h"

#define MCL_VERSION "1"

// SD driver IOCTLs (SDHC.dll, C-1951): CMD42 flag in brackets.
#define IOCTL_SD_SET_PWD 0x80032014 // 0x01
#define IOCTL_SD_LOCK    0x80032018 // 0x04
#define IOCTL_SD_UNLOCK  0x8003201C // 0x00
#define IOCTL_SD_CLR_PWD 0x80032020 // 0x02

#define AUTO_LOCK_SECONDS 10
#define IDLE_EXIT_SECONDS 120

enum { BTN_LOCK = 0, BTN_UNLOCK = 1, BTN_EXIT = 2, BTN_COUNT = 3 };
static const char* kLabels[BTN_COUNT] = {"LOCK", "UNLOCK", "EXIT"};
static const int kBtnRight = 780, kBtnTop = 20, kBtnW = 180, kBtnH = 45, kBtnGap = 20;

static BOOL SdIoctl(DWORD code, BYTE* pwd) {
	HANDLE h = CreateFileW(SD1_DISK, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
	                       NULL, OPEN_EXISTING, 0, NULL);
	if (h == INVALID_HANDLE_VALUE) {
		LogError(L"MCL: open DSK1 failed", GetLastError());
		return FALSE;
	}
	DWORD ret = 0;
	BOOL ok = DeviceIoControl(h, code, pwd, 0x10, NULL, 0, &ret, NULL);
	DWORD err = ok ? 0 : GetLastError();
	CloseHandle(h);
	LogError(L"MCL: ioctl result (code, ok)", code);
	LogError(L"MCL: ioctl ok / error", ok ? 1 : (HRESULT)err);
	return ok;
}

// TRUE when the card already carries this unit's password: LOCK only succeeds
// with a password set and matching (SD spec CMD42). Unlock again at once.
static BOOL HasOurPassword(BYTE* pwd) {
	if (!SdIoctl(IOCTL_SD_LOCK, pwd))
		return FALSE;
	SdIoctl(IOCTL_SD_UNLOCK, pwd);
	return TRUE;
}

typedef int (WINAPI *LPCAPISetBootMode)(int);

static BOOL LeaveUpdateMode() {
	HINSTANCE dll = LoadLibrary(TEXT("COMMONDLL.DLL"));
	if (dll == NULL) {
		LogError(L"MCL: COMMONDLL.DLL not loaded", GetLastError());
		return FALSE;
	}
	LPCAPISetBootMode setBootMode =
		(LPCAPISetBootMode)GetProcAddress(dll, TEXT("CApi_SetBootMode"));
	if (setBootMode == NULL) {
		LogError(L"MCL: CApi_SetBootMode missing", GetLastError());
		FreeLibrary(dll);
		return FALSE;
	}
	setBootMode(0);
	FreeLibrary(dll);
	LogError(L"MCL: boot mode 0", 0);
	return TRUE;
}

static void Banner() {
	ResetTextRenderer();
	DrawBackground(0x0010);
	AdjustBoundaries(560);
	Sleep(50);
	PrintToScreen(2, "MAP CARD LOCK");
	PrintToScreen(1, "\n\nversion %s\n\n", MCL_VERSION);
}

static void RenderButtons() {
	int y = kBtnTop;
	for (int i = 0; i < BTN_COUNT; i++) {
		if (RenderButtonWithState(kBtnRight, y, kBtnW, kBtnH, kLabels[i], true) != 0)
			break;
		y += kBtnH + kBtnGap;
	}
}

static int ButtonAt(int x, int y) {
	int left = kBtnRight - kBtnW, top = kBtnTop;
	for (int i = 0; i < BTN_COUNT; i++) {
		if (x >= left && x < left + kBtnW && y >= top && y < top + kBtnH)
			return i;
		top += kBtnH + kBtnGap;
	}
	return -1;
}

// Waits for a button. A card with no password locks itself after
// AUTO_LOCK_SECONDS (the first-use path needs no touch). A card that already
// carries this car's password is never changed without a touch: the screen
// waits up to IDLE_EXIT_SECONDS for UNLOCK (or LOCK/EXIT), then exits with no
// change, so a driver who came here only to unlock has time to read.
static int ChooseAction(BOOL alreadyOurs) {
	int seconds = alreadyOurs ? IDLE_EXIT_SECONDS : AUTO_LOCK_SECONDS;
	if (alreadyOurs) {
		PrintToScreen(1, "This card is locked to this car.\n");
		PrintToScreen(1, "Karta jest zablokowana do tego auta.\n\n");
		PrintToScreen(1, "UNLOCK frees it for another use.\n");
		PrintToScreen(1, "UNLOCK odblokuje ja do innego uzycia.\n");
		PrintToScreen(1, "No touch in %d s: no change / bez zmian\n", seconds);
	} else {
		PrintToScreen(1, "This card locks itself to this car.\n");
		PrintToScreen(1, "Karta zablokuje sie do tego auta.\n\n");
		PrintToScreen(1, "LOCK starts in %d s / start za %d s\n", seconds, seconds);
	}
	RenderButtons();
	int chosen = -1;
	for (int s = 0; s < seconds * 10 && chosen < 0; s++) {
		LCDTouchEvent* evt = WaitForTouch(100);
		if (evt != NULL)
			chosen = ButtonAt(evt->xCoord, evt->yCoord);
		if (s % 10 == 9)
			PrintToScreen(1, ".");
	}
	WaitForScreenUntouch();
	Sleep(100);
	if (chosen >= 0)
		return chosen;
	return alreadyOurs ? BTN_EXIT : BTN_LOCK;
}

static BOOL DoLock(BYTE* pwd) {
	PrintToScreen(1, "\nLocking / blokuje");
	if (HasOurPassword(pwd)) {
		PrintToScreen(1, " - already locked to this car / juz zablokowana\n");
		return TRUE;
	}
	for (int i = 0; i < 5; i++) {
		PrintToScreen(1, ".");
		if (SdIoctl(IOCTL_SD_SET_PWD, pwd) && HasOurPassword(pwd)) {
			PrintToScreen(1, " OK\n");
			return TRUE;
		}
		Sleep(1000);
	}
	PrintToScreen(1, " FAIL\n");
	PrintToScreen(1, "Card not locked. Put the old card back.\n");
	PrintToScreen(1, "Nie zablokowano. Wloz stara karte.\n");
	return FALSE;
}

static BOOL DoUnlock(BYTE* pwd) {
	PrintToScreen(1, "\nUnlocking / odblokowuje");
	for (int i = 0; i < 5; i++) {
		PrintToScreen(1, ".");
		if (SdIoctl(IOCTL_SD_CLR_PWD, pwd)) {
			PrintToScreen(1, " OK\n");
			PrintToScreen(1, "Card is free for another car.\n");
			PrintToScreen(1, "Karta wolna dla innego auta.\n");
			return TRUE;
		}
		Sleep(1000);
	}
	PrintToScreen(1, " FAIL (locked to another car? / inne auto?)\n");
	return FALSE;
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrev, LPTSTR cmdLine, int show) {
	if (InitGraphic() != 0) {
		SerialLog((char*)"MCL: display init failed\r\n");
		LeaveUpdateMode(); // never trap the unit in update mode
		return 1;
	}
	InitSDCards();
	__try {
		Banner();
		if (InitLogFile(L"\\SystemSD\\mapcardlock.log") == 0)
			LogError(L"MCL: start", 0);

		BYTE pwd[0x10] = {0};
		BOOL havePwd = (ReadFullSDPin(pwd) == 0);
		if (!havePwd) {
			PrintToScreen(1, "Cannot read the unit password.\n");
			PrintToScreen(1, "Brak hasla jednostki.\n");
		} else {
			switch (ChooseAction(HasOurPassword(pwd))) {
			case BTN_LOCK:
				DoLock(pwd);
				break;
			case BTN_UNLOCK:
				DoUnlock(pwd);
				break;
			default:
				PrintToScreen(1, "\nNo change / bez zmian\n");
				break;
			}
		}
		for (volatile BYTE* p = pwd; p < pwd + sizeof(pwd); p++)
			*p = 0;

		BOOL left = LeaveUpdateMode();
		PrintToScreen(1, "\n%s\n", left ? "Update mode off." : "Update mode still on!");
		PrintToScreen(2, "\nTURN THE CAR OFF AND ON\n");
		PrintToScreen(1, "Wylacz i wlacz auto.\n");
	} __except (EXCEPTION_EXECUTE_HANDLER) {
		LeaveUpdateMode();
		DrawBackground(0xF000);
		AdjustTextPosition(0, 0);
		PrintToScreen(2, "ERROR 0x%08X\n", GetExceptionCode());
		PrintToScreen(1, "Turn the car off and on. Wylacz i wlacz auto.\n");
		LogError(L"MCL: exception", GetExceptionCode());
	}
	CleanupLog();
	while (TRUE)
		Sleep(500);
	return 0;
}
