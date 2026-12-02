.syntax unified
.arm
.text
.global _start
_start:
    str r0, saved_r0
    str r1, saved_r1
    ldr r0, =0xf8001800
    mov r1, #1
    strb r1, [r0, #153]
    strb r1, [r0, #150]
    strb r1, [r0, #76]
    dsb sy
    ldr r0, saved_r0
    ldr r1, saved_r1
    ldr pc, =0x00108000
saved_r0:
    .word 0
saved_r1:
    .word 0
