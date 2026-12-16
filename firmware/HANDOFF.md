# Firmware track hand-off

This file is the firmware track's hand-off. `docs/handoff.md` belongs to the hardware
track. Never run two firmware sessions at once. Earlier entries: `docs/archive/`.

## F2a: RM0440 checks and FD-01 … FD-06 (done, 2026-12-12)

**What changed**
* `firmware/ARCHITECTURE.md`: every RM0440 claim checked, with printed page numbers
  (§8.1 table). §1.1 fault routing, §1.2/§1.3 ADC triggers and rates, §1.4 DAC mapping,
  §1.5 VREFBUF reset now cite RM0440 Rev 9.
* **Fault routing:** FLT1 = PA12 pin; FLT4 = COMP1; FLT5 = EEV5 (COMP7); FLT6 = EEV6
  (COMP2). The claim "FLT1 takes PA12 or COMP2, not both" is confirmed. **No pin moves.**
* **ADC:** regular trigger 1 on Timer A CMP3 (value moves with the sample region);
  injected trigger 2 on CMP4. Post-scaler max ÷32, so VIN 5 kHz = ÷20 + injected
  discontinuous mode.
* `Design` gains FD-01 … FD-06 fields; `docs/decisions.md` D-37; tests in
  `calculations/tests/test_firmware_params.py`.
* FD-06 (400 µs firmware input UV/OV response) is accepted and logged.

## Open items
* B1: measure the EEV-sourced fault latency (COMP2/COMP7 → PWM_H low); DS12288 Table 60
  has no figure for it.
* B1: FD-03 pre-charge length and FD-01 COMP1 margin.
* Host C compiler: confirmed. WinLibs gcc 16.2 (UCRT), cmake and ninja are on PATH.
  arm-none-eabi-gcc is not installed: F2 installs it with winget.
* Spec §9.1 says ~50 µs input UV/OV; D-37 accepts 400 µs in firmware. Reviewer: no spec
  edit (not an error in the spec; a deliberate relaxation). D-37 is the record.
* Next: F2 project skeleton (CMake + LL, register images generated from `primary_parts()`).
