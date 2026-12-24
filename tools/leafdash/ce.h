/* minimal WinCE (SH-4, CE5) helpers for gcc-built DLLs */
typedef unsigned int  u32; typedef unsigned short u16; typedef unsigned short WCHAR;
extern u32 ce_call(void *fn, int n, const u32 *args);
#define IMPORT(name) extern void *__imp_##name
#define CE(name, ...) ({ const u32 _a[] = {__VA_ARGS__, 0,0,0,0}; ce_call(__imp_##name, (int)(sizeof((u32[]){__VA_ARGS__})/4), _a); })
#define CE0(name) ({ const u32 _a[4]={0}; ce_call(__imp_##name, 0, _a); })
#define U(x) ((u32)(x))
