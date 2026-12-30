/* ============================================================================
 * PipeGuard-RV — Bare-Metal RV32I Startup (crt0.S)
 *
 * - Sets stack pointer sp = 0x3F0 (top of usable 1 KB DMEM below mailbox)
 * - Calls main()
 * - Writes main() return value (a0) to RESULT_ADDR (0x3F0)
 * - Writes 1 to DONE_ADDR (0x3F4)
 * - Halts in an aligned self-loop (jal x0, .)
 * ============================================================================ */

    .section .text.start, "ax", @progbits
    .global _start
_start:
    addi sp, x0, 0x3F0      /* sp = 0x0000_03F0 */
    jal  ra, main           /* a0 = main() */
    sw   a0, 0(sp)          /* DMEM[0x3F0] = return value */
    addi t0, x0, 1
    sw   t0, 4(sp)          /* DMEM[0x3F4] = done flag (1) */
_halt:
    jal  x0, _halt          /* stay on a valid aligned PC */
