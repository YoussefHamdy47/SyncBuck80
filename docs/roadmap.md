# SyncBuck-80 roadmap (from placement to a working board)

One task = one session = one commit. Each ends with its hand-off note. The reviewer
session gives the exact prompt for each task when it is next; this file is the order.

Hardware and firmware run as two tracks with separate hand-off files
(`docs/handoff.md` for hardware, `firmware/HANDOFF.md` for firmware), so two sessions
can run at once without overwriting each other. Never two sessions in the same track.

## Done

Spec Rev 1.4 · calculations package (143 tests) · decisions D-01…D-36 · KiCad schematic
(8 sheets, ERC 0, frozen) · land patterns · layout plan · board setup · first placement · kq.py.

## Hardware track

| # | Task | Model · effort | You |
|---|---|---|---|
| H1 | Placement review gate: hot loop, gate loops, aux converter vs ADC pins, analog corridors, thermal copper, C15/C16 part | Opus · high | Before: R10 stock check, KEMET A785 datasheet, J1/J2 3D check |
| H2 | Power routing: hot loop, SW node, VIN/VOUT paths and pours, GND plane, input chain, thermal vias | Sonnet · high | Look at the cropped renders |
| H3 | Sensitive routing: gate drive, Kelvin pairs, ISNS/OCP/VOUT_SNS, reference, ADC lines | Sonnet · high | — |
| H4 | Remaining routing: aux supplies, logic, Morpho signals (Freerouting allowed for logic only), silkscreen | Sonnet · medium | — |
| H5 | Layout review gate: DRC, current and return paths, thermal, clearances at 53 V, manufacturability | Opus · high | — |
| H6 | Fab package: Gerbers, drill, BOM, pick-and-place, assembly drawing, fab notes | Sonnet · medium | Upload to PCBWay/JLCPCB for a quote; send the unmatched-parts list |
| H7 | Part swaps from the quote (if any), then re-check H5 items they touch | Sonnet · medium | — |
| H8 | Order PCB + assembly + Nucleo-G474RE | — | **You** |

## Firmware track (can start now, in parallel with H1–H7)

| # | Task | Model · effort |
|---|---|---|
| F1 | Firmware architecture doc: ISR timing budget, peripherals (HRTIM, ADC triggers, COMP/DAC), state machine, protection layers, the 1 s input-stable rule | Opus · high |
| F2 | Project skeleton that builds (arm-none-eabi-gcc, CMake): clocks, HRTIM 200 kHz with dead time, triggered ADC, fault-latch clear, outputs off by default | Sonnet · medium |
| F3 | Control loop in C (cascaded current mode, clamp, CC loop, feedforward, gain scheduling), host-compiled tests against sim.py | Sonnet · high |
| F4 | State machine and protections: soft-start, UVLO, OVP/OCP handling, foldback, fault reporting | Sonnet · high |
| F5 | UART/SCPI commands and a PC script with live plots | Sonnet · medium |
| F6 | Firmware review gate against the spec (safety paths first) | Opus · high |

## Before and after the boards arrive

| # | Task | Model · effort |
|---|---|---|
| B1 | Bring-up plan: step-by-step power-up with expected values (includes S-19, S-20) | Sonnet · low |
| B2 | Bench bring-up, with the reviewer reading your measurements | You + reviewer |
| B3 | Rev A findings and the Rev B list (remote sense, anything the bench finds) | Opus · high |
| B4 | README and portfolio write-up | Sonnet · low |
