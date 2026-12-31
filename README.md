# Fusion R3: Escape C2 cluster in a 2017 Fusion Sport, no canbox

Firmware changes that let a Ford Escape cluster (NV4T-14C026-AE) read a 2017 Fusion Sport's
network directly: wheel buttons, Sport mode, boost on the needle in S.

Run in ONE car so far. Cruise control and a fault scan had not been checked with this build
when this was written. A bad or interrupted flash can kill a cluster. Your car, your risk.

This kit contains no Ford firmware. You need your own stock NV4T-14C026-AE.VBF.

Full write-up: [docs/WRITEUP.md](docs/WRITEUP.md)

## Build

    python3 make_r3.py NV4T-14C026-AE.VBF FUSION_R3

It refuses any other input, and any result that differs from the build that ran in the car.

## Source

- source/r3.c       all the logic
- source/stub.s     entry points called from Ford's code
- source/vle.py     turns GCC PowerPC output into VLE instructions
- source/mk.sh      build (Linux: gcc-powerpc-linux-gnu, binutils). Built with GCC 13.2;
                    another version may give different but equivalent code.
- source/needle_display.txt  listing of the boost display code at 0xD0040

After changing code: put it at 0xD0100, set the word at 0xD00F0 so the 32-bit big-endian sum of
0x10000-0x1FFFFF is zero, then redo the block CRC-16 and file CRC-32 (see make_r3.py).

## Tests (Linux, same packages)

    cd tests
    python3 extract.py /path/to/stock/NV4T-14C026-AE.VBF stock.bin
    python3 extract.py ../FUSION_R3/NV4T-14C026-AE.VBF r3.bin
    python3 t2.py     buttons and Sport, stock against R3
    python3 t5.py     edge cases
    python3 t3.py drive.csv 1 60     replay a recording (seconds from - to)
    python3 t6.py     compare with stock, 44-60 s of drive.csv

drive.csv lines are ms,bus,id,dlc,data with bus G = from the car, C = from the cluster,
T = sent to the cluster by a bridge. No recording is included.

## License

MIT, see [LICENSE](LICENSE). It covers the code and text in this repository only.
Ford's firmware is not included and is not covered. Not affiliated with Ford.
