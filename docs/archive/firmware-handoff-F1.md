# Firmware track hand-off

This file is the firmware track's hand-off. `docs/handoff.md` belongs to the hardware
track. Never run two firmware sessions at once.

## F1: architecture (done, 2026-12-12)

**What changed:** added `firmware/ARCHITECTURE.md`. It covers:

* the peripheral plan: HRTIM symmetric-pulse PWM, ADC trigger timing with the τ offset,
  the COMP/DAC thresholds and codes, VREFBUF off;
* the ISR budget: a 0.8–1.2 µs critical path, 1.0–1.5 µs in total, against the 2 µs
  budget;
* the state machine, including the 1 s input-stable rule and the latch-clear rule;
* the three protection layers, with their thresholds;
* the toolchain: gcc + CMake + LL, no HAL;
* the host-test plan against `sim.py`.

No code was written.

**Key choices:**

* **Symmetric pulse.** The on-time is centred on mid-period and the off-time on the
  rollover, so the two sample points are fixed.
* **Effective delay.** It is 1.0 T_s in the on-time region and 1.5 T_s in the off-time
  region. If the critical path misses its deadline, the fallback is 2.0 T_s, where
  `loops.py` gives a current-loop PM of 47.1° and a GM of 7.5 dB.
* **ADC clock** is synchronous at HCLK/4 = 42.5 MHz. The ISR runs on ADC2 EOC.

**New numbers, FD-01 … FD-06:** they are proposed in ARCHITECTURE.md §8. They are not yet
in `Design` or in `docs/decisions.md`. I did not edit `decisions.md`, because a hardware
session may be running.

## Next: F2 (project skeleton)

Before writing any code:

1. **RM0440 is not in the repo.** Get it and check the items in ARCHITECTURE.md §8.1.
   The most important one is whether COMP2 (tracking OVP) and COMP7 (input OV) can reach
   an HRTIM fault channel while FLT1 is the PA12 pin. If they cannot, it may mean a pin
   change, which the **hardware track** has to know about before H3 routes the analog
   lines.
2. Move FD-01 … FD-06 into `Design` and `decisions.md`, in a session that owns
   `decisions.md`.

## Open questions for you

* Is there a host C compiler on this PC (MSYS2 MinGW-w64 gcc, or LLVM clang)? The host
  tests (§7) need one.
* Is it OK that the firmware input UV/OV response is 200–400 µs (5 kHz VIN rate) instead
  of the spec's ~50 µs? COMP7 and the LM74800 cover the fast cases (FD-06).
