# Escape C2 digital cluster in a Fusion Sport, no canbox

Dec 31, 2026

A 2022 Ford Escape (C2) 12.3-inch cluster runs in a 2017 Fusion Sport with nothing between it and the car. Modified cluster firmware, called Fusion R3, reads the Fusion’s own messages, so there is no canbox, Teensy or ESP32.

The firmware was built from the stock file NV4T-14C026-AE. It was first run in the car on December 31, 2026.

## Status

| Function | Result |
| --- | --- |
| Steering wheel buttons, both pads | Works in the car, no delay noticed |
| Red Sport theme with the shifter in S | Works in the car |
| Boost on the temperature needle in S | Works in the car |
| Engine temperature in every other gear | Works in the car |
| Audio page fixes for SYNC 4 | Passed in emulation, not separately confirmed in the car |
| Front parking aid reported as enabled | Passed in emulation, no visible effect confirmed |
| Cruise control with R3 | Not tested yet |
| Fault code scan with R3 | Not done yet |
| Blind spot alerts in this car | Unresolved, see Open problems |

## Before you try it

Only one car and one cluster have run this. A failed or interrupted flash can leave a cluster dead, and this one shows safety warnings.

- **Exact file only.** Every address here belongs to NV4T-14C026-AE. Another part number or suffix needs its own analysis.
- **Donor car.** 2017 Fusion Sport 2.7 AWD with the CGEA 1.3 network. Other trims and years may send different messages.
- **A way back.** Keep the stock file and your original cluster until everything is proven.
- **Flashing.** You need a tool that already flashes VBF files to this cluster. Park the car and use a battery charger.
- **Cruise and driver aids.** Treat them as not working until you have tested each one somewhere quiet.
- **Mileage.** The Escape cluster shows its own stored mileage. Record the change and follow your local odometer rules.

## How it works

The two clusters already speak almost the same language. The Fusion cluster listens for 146 message IDs, the Escape cluster for 186, and 133 are shared. Only the differences need translating.

![R3 sits inside the cluster, before the ID lookup and after the send copy](r3-in-the-cluster.png)

The cluster’s receive hardware accepts every standard ID, so nothing on the bus is hidden from it. Ford’s driver then looks up each ID and drops the ones it does not know. R3 hooks in just before that lookup.

Copying the whole Fusion ID table across would not work. The table only says which IDs to accept. Separate code decodes each message, and it is built around the Escape’s own list.

## Message reference

Byte and bit numbers count from 0, and bit 7 is the highest bit.

### Steering wheel buttons

The Escape cluster scans all its keys on 0x082 and has no left or right key. Left is mapped to Back and right to Menu.

| Button | Left pad, 0x081 byte 0 | Right pad, 0x2A1 byte 0 | Sent to the cluster as 0x082 |
| --- | --- | --- | --- |
| OK | 0x10 | 0x28 | byte 0 = 0x10 |
| Up | 0x08 | 0x2B | byte 0 = 0x08 |
| Down | 0x01 | 0x2C | byte 0 = 0x01 |
| Left | 0x02 | 0x29 | byte 1 = 0x40 (Back) |
| Right | 0x04 | 0x2A | byte 2 = 0x40 (Menu) |

- The left pad sends one frame per press or release, so R3 repeats the state every 20 ms.
- A press shows for at most 170 ms, then resumes at 350 ms if still held. The cluster treats about 249 ms as a second press.
- A stuck left button is released after 3 s, and a stuck right button after 0.6 s.

### Gear and Sport mode

The shifter is 0x171, byte 1 bits 7-5: 0 P, 1 R, 2 N, 3 D, 4 S. R3 gives the cluster these two messages every 100 ms:

| Message | Normal | Sport |
| --- | --- | --- |
| 0x420 | 00 00 00 03 01 00 00 00 | 00 00 00 0B 01 00 02 08 |
| 0x44E | 00 BF FF FF FF FF FF FF | same |

For 1.8 s after a change, byte 2 of 0x420 is 01, which shows the mode popup.

### Boost

The car sends 0x43E on this bus with the pressure field always empty, so the cluster asks the engine computer.

1. **Ask for the gateway’s ticket.** The gateway passes engine requests from this bus only while it is serving a module. R3 sets byte 4 of the cluster’s own 0x591 message to 0x91, and the gateway answers in 0x59E byte 4.
2. **Ask for pressure.** Request `02 01 0B` goes to 0x7E0 every 100 ms, and the reply comes back on 0x7E8. Request `02 01 33` occasionally reads outside air pressure.
3. **Show it.** Boost is manifold pressure minus outside pressure. The internal value is 3081 at 0 psi, in steps of 0.1 kPa.
4. **Release it.** The needle returns to engine temperature about 2 s after the last fresh value, so leaving S is enough.

R3 gives the ticket back when another module wants it. It stays quiet for 15 s when a scan tool is active.

### Messages the cluster sends

| ID | Change | Reason |
| --- | --- | --- |
| 0x591 | byte 4 from FF to 91 | Requests the gateway ticket |
| 0x30A | byte 0 bits 5-4 from 0 to 1 | Front parking aid enabled, the Fusion cluster’s start-up value |
| 0x7E0 or 0x7DF | New | Pressure requests |

### Audio page with SYNC 4

The cluster asks SYNC for a list on 0x195, and SYNC answers on 0x2B7. SYNC 4 never answers list type 5, which causes a 6 s wait. R3 supplies that answer and replaces the placeholder title “{Media Root List}” with readable text.

## Inside the firmware

The CAN processor is a big-endian PowerPC that runs the compact VLE instruction set. Its flash block runs from 0x10000 to 0x1FFFFF. All addresses below are for NV4T-14C026-AE.

### Ford driver map

| Address | What it is |
| --- | --- |
| 0xFFFC0000 | CAN controller: slots 0-36 fixed IDs, 37-38 accept all, 39-63 send |
| 0x15876 | Receive code for the accept-all slots |
| 0x15A32 | Receive code for the fixed-ID slots |
| 0x15B46 and 0x15C0E | Accept a message, then flag it as received |
| 0x1560E and 0x15736 | Queue a send, then copy it to a send slot |
| 0x15C5A | Send complete |
| 0xAE884 | Receive ID lookup table, 269 entries |
| 0xAEAA0 | Fixed-ID list, 37 entries |
| 0xAE618 | Send ID list, 44 entries |
| 0xFFF3C004 | Free-running 1 MHz clock |

### Changes R3 makes

| Address | Change |
| --- | --- |
| 0x15996 | Receive hook: calls R3 with the message ID, uses the ID it returns |
| 0x1597A | Hook for network management messages, 0x580-0x5FF |
| 0x157F8 | Send hook: runs after the copy, before release |
| 0xB8B49 | Points the needle at the boost display code |
| 0xD0040 | Boost display code |
| 0xD00F0 | Compensation word for the flash self-check |
| 0xD0100 | Main R3 code, 7,024 bytes |
| 0xD2000 | Text for the audio page |
| 0xAE192 | Start-up clears 0x110 more bytes of memory |
| Seven places from 0x45F5C to 0x464F0 | Stack starts 256 bytes higher |

The area from 0xC829E upward is empty in the stock file, about 1.2 MB.

### Three details that matter

1. **Flash self-check.** The 32-bit big-endian sum of the whole flash block must be zero. If it is not, the cluster stores U3000:04 and blocks cruise control. An early boost-only build did exactly that.
2. **Memory.** Ford’s variables end at 0x4000A7D0 and the stack begins at 0x4000A7E0. R3 moves the stack boundary to 0x4000A8E0 in every place that uses it, including the memory protection setup.
3. **Sending its own request.** R3 borrows send slot 39 only when Ford’s code is not using it. It marks the slot 0xFFFE so completion runs no Ford callback.

## Build it from your own stock file

The source kit, FUSION\_R3\_SOURCE, holds the patch tool, the R3 source and the tests. It contains no Ford firmware, so you supply your own stock NV4T-14C026-AE.VBF.

1. Install Python 3.
2. Put your stock file beside `make_r3.py`.
3. Run the command below.
4. Look for “OK, identical to the tested R3 file”.

```
python3 make_r3.py NV4T-14C026-AE.VBF FUSION_R3
```

The tool stops without writing anything if the input is not the exact stock file, or if the result differs from the build that ran in the car.

### Changing the code

`source/mk.sh` rebuilds the main code on Linux with the powerpc-linux-gnu GCC and binutils packages. GCC cannot produce VLE code, so `vle.py` translates its output and then assembles it. It stops on any instruction it has no translation for.

| File | Contents |
| --- | --- |
| source/r3.c | All R3 logic |
| source/stub.s | The three entry points called from Ford’s code |
| source/vle.py | Translator from GCC output to VLE |
| source/needle\_display.txt | Listing of the boost display code |
| tests/ | Processor emulator and test scripts |

Changed code also needs a new compensation word, a new block CRC-16 and a new file checksum. `make_r3.py` shows how the last two are calculated.

## Wiring and install

Eight wires connect the Fusion cluster plug to the Escape cluster. Check each one against the wiring diagrams for your own cars before applying power.

| Signal | Fusion plug pin | Escape cluster pin |
| --- | --- | --- |
| Battery power | 21 | 8 |
| Ground | 5 | 3 |
| HS3 CAN high | 25 | 12 |
| HS3 CAN low | 26 | 13 |
| Fuel sender 1 signal | 15 | 10 |
| Fuel sender 1 return | 2 | 2 |
| Fuel sender 2 signal (saddle tank) | 14 | 9 |
| Fuel sender 2 return | 1 | 1 |

**Check the ground pin yourself.** The Ford wiring diagram shows the Escape cluster's ground on pin 3. Older project notes said pin 5, and that has not been settled on this car.

### As-built settings for fuel

Save your cluster’s as-built before changing anything. Change only the digits named here, then recalculate that line’s checksum.

| Setting | Where | Value for this car |
| --- | --- | --- |
| Fuel source: the cluster’s own sender pins | 720-09-01, digit 3 | 0 (was 4) |
| Tank size 68.2 L | 720-03-01, digits 4-6 | 2AA (was 271, 62.5 L) |
| Two senders, AWD | 720-01-01, digit 1 | C (already set) |
| One tank | 720-03-02, digit 2 | 8 (already set) |

### Order of work

1. Flash the R3 file. Keep the car parked, with a battery charger connected.
2. Disconnect the battery and connect the eight wires.
3. Measure the resistance between CAN high and CAN low with the cluster plugged in. About 60 ohms is right. About 120 ohms means one terminating resistor is missing.
4. Reconnect the battery and test parked: warning lights, every wheel button, then D and S with your foot on the brake.
5. Scan for codes. Stop if the cluster shows U3000:04 as current.
6. Take a short drive, then test cruise somewhere quiet.

## How it was tested

R3 ran in a processor emulator before it touched the cluster. The emulator executes Ford’s CAN driver together with the R3 code, and replays traffic recorded in the car.

| Test | Result |
| --- | --- |
| Everything else received, compared with stock over 16 s of driving | 15,743 snapshots, 0 differences |
| Everything else sent, same 16 s | 1,255 messages, identical |
| Boost compared with the earlier Teensy bridge, 1-60 s of a drive | 232 of 232 values identical |
| Longest run inside one interrupt | 1,984 instructions |
| Edge cases: key off, scan tool active, no engine reply, stuck button, clock roll-over, busy send slot | 19 of 19 checks passed |
| 12,000 random messages, part of those 19 checks | No crash, no write outside R3’s own memory |

In two later sections of that drive, some boost values differed by up to 1 kPa (0.15 psi). The replay started partway through the drive, before an outside pressure reading was available.

The emulator covers only the CAN code. It does not model the display, the rest of the start-up sequence or real bus timing.

## Open problems

- **Blind spot.** No left alert appears in any recording checked so far. Both clusters use the same blind spot messages, so no translation error has been found. The cause is unknown.
- **Cruise radar code U0423.** Seen before R3. Cause unknown.
- **U0253 in the airbag and body modules, U0121 in SYNC.** Seen before R3 in a car that also has a SYNC 4 retrofit. The working theory is that SYNC 4 lacks the HS1 connection that SYNC 3 had.
- **Fusion message 0x188.** The Fusion cluster reads about 25 on/off flags from it. The Escape ignores it, and the meaning of the flags is unknown.
- **Gear letter.** With an earlier bridge the cluster showed M instead of S. The letter comes from the display firmware, which R3 does not touch.

## Porting to another cluster file

The method carries over, but none of the addresses do.

1. Extract the flash block and disassemble it as VLE code.
2. Find the CAN driver by its use of 0xFFFC0000.
3. Find the receive and send ID tables by searching for IDs seen in a recording from the car.
4. Compare both clusters’ lists to get the real differences.
5. Find the end of Ford’s variables and the start of the stack.
6. Prove each translation on a removable bridge first, then move it into firmware.
7. Keep the flash sum at zero, and compare against stock in an emulator before flashing.
