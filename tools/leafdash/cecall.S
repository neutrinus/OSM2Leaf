/* ce_call(fn, nargs, args*) : call a WinCE (Microsoft SH-4 ABI) function.
   MS ABI: r4-r7 = args 0..3, caller reserves 16-byte home area at sp, args 4.. at sp+16.. */
    .text
    .align 2
    .global _ce_call
    .global ce_call
ce_call:
_ce_call:
    mov.l   r8,@-r15
    mov.l   r9,@-r15
    mov.l   r10,@-r15
    sts.l   pr,@-r15
    mov     r4,r8          /* fn */
    mov     r5,r9          /* n */
    mov     r6,r10         /* args */
    /* frame size = 16 + max(n-4,0)*4, rounded to 8 */
    mov     r9,r0
    add     #-4,r0
    cmp/pz  r0
    bt      1f
    mov     #0,r0
1:  shll2   r0
    add     #23,r0
    mov     #-8,r1
    and     r1,r0
    sub     r0,r15
    mov     r0,r9          /* keep frame size in r9 */
    /* copy args[4..n-1] to sp+16.. ; count = (frame-16)/4 upper bound, we copy up to 8 extra */
    mov     r10,r1
    add     #16,r1         /* &args[4] */
    mov     r15,r2
    add     #16,r2
    mov     r9,r3
    add     #-16,r3
    shlr2   r3
    tst     r3,r3
    bt      3f
2:  mov.l   @r1+,r0
    mov.l   r0,@r2
    add     #4,r2
    dt      r3
    bf      2b
3:  mov.l   @r10,r4
    mov.l   @(4,r10),r5
    mov.l   @(8,r10),r6
    jsr     @r8
    mov.l   @(12,r10),r7
    add     r9,r15
    lds.l   @r15+,pr
    mov.l   @r15+,r10
    mov.l   @r15+,r9
    rts
    mov.l   @r15+,r8
