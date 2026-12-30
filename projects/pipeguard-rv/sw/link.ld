/* ============================================================================
 * PipeGuard-RV — Bare-Metal Harvard RV32I Linker Script
 *
 * Both instruction_memory (256 words = 1024 B) and data_memory (1024 B)
 * live in [0x0000_0000, 0x0000_03FF]. To avoid VMA overlap in GNU ld while
 * keeping all addresses < 1024:
 *   - IMEM (.text)             : 0x0000_0000 .. 0x0000_027F (640 B = 160 insns)
 *   - DMEM (.rodata/.data/.bss): 0x0000_0280 .. 0x0000_03EF (368 B + stack)
 *   - Mailbox (RESULT / DONE)  : 0x0000_03F0 .. 0x0000_03FF (16 B)
 * ============================================================================ */

ENTRY(_start)

MEMORY
{
    IMEM (rx)  : ORIGIN = 0x00000000, LENGTH = 0x280
    DMEM (rwx) : ORIGIN = 0x00000280, LENGTH = 0x170
}

SECTIONS
{
    .text : {
        *(.text.start)
        *(.text*)
    } > IMEM

    .rodata : ALIGN(4) {
        *(.rodata*)
        *(.srodata*)
    } > DMEM

    .data : ALIGN(4) {
        *(.data*)
        *(.sdata*)
    } > DMEM

    .bss : ALIGN(4) {
        *(.bss*)
        *(.sbss*)
        *(COMMON)
    } > DMEM

    /DISCARD/ : {
        *(.comment*)
        *(.eh_frame*)
        *(.riscv.attributes*)
    }
}
