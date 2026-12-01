/*
 * Linker script for STM32L433RCT6 — HHKB Studio (PD-ID100B)
 *
 * The stock flash-resident bootloader occupies 0x08000000..0x08008400 (33 KiB).
 * DMK is the application and lives at 0x08008400, matching the stock MAIN
 * image's vector-base/startup evidence. The bootloader region is never written.
 *
 * SRAM: 64 KB at 0x20000000. The stock 0B 02 handoff markers live in the top
 * 8 bytes (0x2000FFF8 and 0x2000FFFC); _estack is lowered to reserve them so a
 * future compatible handoff can write them without a live stack overwriting.
 */

ENTRY(Reset_Handler)

_estack = 0x2000FFF8; /* reserve 0x2000FFF8..0x2000FFFF for the 0B 02 handoff */

_Min_Heap_Size = 0;      /* FreeRTOS owns its separate heap; no libc heap. */
_Min_Stack_Size = 0x800; /* 2 KB */

MEMORY
{
    FLASH (rx)      : ORIGIN = 0x08008400, LENGTH = 227K
    RAM   (xrw)     : ORIGIN = 0x20000000, LENGTH = 64K
}

SECTIONS
{
    .isr_vector :
    {
        . = ALIGN(4);
        KEEP(*(.isr_vector))
        . = ALIGN(4);
    } >FLASH

    .text :
    {
        . = ALIGN(4);
        *(.text)
        *(.text*)
        *(.glue_7)
        *(.glue_7t)
        *(.eh_frame)

        KEEP (*(.init))
        KEEP (*(.fini))

        . = ALIGN(4);
        _etext = .;
    } >FLASH

    .rodata :
    {
        . = ALIGN(4);
        *(.rodata)
        *(.rodata*)
        . = ALIGN(4);
    } >FLASH

    .ARM.extab :
    {
        *(.ARM.extab* .gnu.linkonce.armextab.*)
    } >FLASH

    .ARM :
    {
        __exidx_start = .;
        *(.ARM.exidx*)
        __exidx_end = .;
    } >FLASH

    .preinit_array :
    {
        PROVIDE_HIDDEN (__preinit_array_start = .);
        KEEP (*(.preinit_array*))
        PROVIDE_HIDDEN (__preinit_array_end = .);
    } >FLASH

    .init_array :
    {
        PROVIDE_HIDDEN (__init_array_start = .);
        KEEP (*(SORT(.init_array.*)))
        KEEP (*(.init_array*))
        PROVIDE_HIDDEN (__init_array_end = .);
    } >FLASH

    .fini_array :
    {
        PROVIDE_HIDDEN (__fini_array_start = .);
        KEEP (*(SORT(.fini_array.*)))
        KEEP (*(.fini_array*))
        PROVIDE_HIDDEN (__fini_array_end = .);
    } >FLASH

    .dmk_hooks :
    {
        . = ALIGN(4);
        __dmk_hooks_start = .;
        KEEP(*(.dmk_hooks*))
        __dmk_hooks_end = .;
    } >FLASH

    _sidata = LOADADDR(.data);

    .data :
    {
        . = ALIGN(4);
        _sdata = .;
        *(.data)
        *(.data*)
        *(.RamFunc)
        *(.RamFunc*)
        . = ALIGN(4);
        _edata = .;
    } >RAM AT> FLASH

    . = ALIGN(4);
    .bss :
    {
        _sbss = .;
        __bss_start__ = _sbss;
        *(.bss)
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
        __bss_end__ = _ebss;
    } >RAM

    ._user_heap_stack :
    {
        . = ALIGN(8);
        PROVIDE ( end = . );
        PROVIDE ( _end = . );
        . = . + _Min_Heap_Size;
        . = . + _Min_Stack_Size;
        . = ALIGN(8);
    } >RAM

    /DISCARD/ :
    {
        libc.a ( * )
        libm.a ( * )
        libgcc.a ( * )
    }
}
