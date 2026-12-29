@ GBA cartridge header + startup. Logo/title/checksum are filled in by tools/gbafix.py
    .section .crt0,"ax"
    .arm
    .global _start
_start:
    b start
    .space 188
start:
    mov r0,#0x12            @ IRQ mode stack
    msr cpsr_c,r0
    ldr sp,=0x03007fa0
    mov r0,#0x1f            @ system mode stack
    msr cpsr_c,r0
    ldr sp,=0x03007f00
    ldr r0,=__iw_lma
    ldr r1,=__iw_start
    ldr r2,=__iw_end
1:  cmp r1,r2
    ldrlo r3,[r0],#4
    strlo r3,[r1],#4
    blo 1b
    ldr r1,=__bss_start
    ldr r2,=__bss_end
    mov r3,#0
2:  cmp r1,r2
    strlo r3,[r1],#4
    blo 2b
    ldr r1,=__ew_start
    ldr r2,=__ew_end
3:  cmp r1,r2
    strlo r3,[r1],#4
    blo 3b
    ldr r0,=main
    bx r0
    .pool
