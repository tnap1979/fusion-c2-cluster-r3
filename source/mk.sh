set -e
G="-S -O2 -fno-tree-vectorize -fno-unroll-loops -fno-schedule-insns -mcpu=powerpc -msoft-float -mregnames -mno-multiple -mno-string -ffreestanding -fno-builtin -fno-jump-tables -fomit-frame-pointer -fno-pic -fno-pie -fno-asynchronous-unwind-tables -fno-tree-loop-distribute-patterns -fno-stack-protector -fno-ipa-cp -fno-section-anchors -mno-sdata -G0 -ffixed-r2 -ffixed-r13"
for i in 1 2 3 4 5 6 7; do G="$G -ffixed-cr$i"; done
powerpc-linux-gnu-gcc $G r3.c -o r3.s
python3 vle.py r3.s > r3v.s
powerpc-linux-gnu-as -mvle -mregnames stub.s -o stub.o
powerpc-linux-gnu-as -mvle -mregnames r3v.s -o r3v.o
powerpc-linux-gnu-ld -e rx_stub -Ttext 0xd0100 --defsym can_precopy=0x15b46 --defsym can_indicate=0x15c0e --defsym irq_off=0xac5a6 --defsym irq_on=0xac5ba --defsym ford_nm=0x7da88 stub.o r3v.o -o r3.elf
powerpc-linux-gnu-objcopy -O binary -j .text r3.elf r3.bin
powerpc-linux-gnu-nm r3.elf | sort | head -40; ls -l r3.bin
