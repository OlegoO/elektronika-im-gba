ENTRY(_start)
MEMORY {
  rom (rx)  : ORIGIN = 0x08000000, LENGTH = 32M
  iw  (rwx) : ORIGIN = 0x03000000, LENGTH = 0x7c00
  ew  (rw)  : ORIGIN = 0x02000000, LENGTH = 256K
}
SECTIONS {
  .text : { KEEP(*(.crt0)) *(.text .text.* .glue_7 .glue_7t) KEEP(*(.saveid)) *(.rodata .rodata.*) . = ALIGN(4); } >rom
  .ARM.exidx : { *(.ARM.exidx*) } >rom
  .iwram : { __iw_start = .; *(.iwram .iwram.* .iwdata .data .data.*) . = ALIGN(4); __iw_end = .; } >iw AT>rom
  __iw_lma = LOADADDR(.iwram);
  .bss (NOLOAD) : { __bss_start = .; *(.bss .bss.* COMMON) . = ALIGN(4); __bss_end = .; } >iw
  .ewram (NOLOAD) : { __ew_start = .; *(.ewram) . = ALIGN(4); __ew_end = .; } >ew
  /DISCARD/ : { *(.comment) *(.note*) *(.ARM.attributes) }
}
