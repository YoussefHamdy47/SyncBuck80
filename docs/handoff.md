# Hand-off note

## 2026-12-12 - R10/R53 replacement (D-39, done, no routing)

**What changed**
- R10/R53 = Isabellenhütte BVT-I-R005-1.0 (5 mOhm 1 %, 2.5 W at 70 C, 0 +-50 ppm/K 20-60 C);
  CSS2H-2512K-5L00F was out of stock. Datasheet `r10-isa-bvt.pdf` (land p2, ratings p3).
- BVT land = CSS2H land (1.8 x 3.4 pads, 3.4 gap): footprint and placement unchanged,
  U4:2 -> R10:1 4.97 mm before and after.
- MPN/Status fields edited in `input_protection` / `power_stage` .kicad_sch (build.py is
  frozen), netlist and BOM re-exported, board fields refreshed by `board.py`.
- `Design` comments updated; `shunt_tc` kept at 75 ppm/K (BVT TCR only specified 20-60 C).
- `calculations.md` regenerated: also picks up D-38's 23 mOhm ESR numbers (first rebuild since).
- ERC 0, DRC 0 errors (330 unconnected, no tracks), parity 0, pytest 147 passed.

## Open items (running list)

- Confirm BVT-I-R005-1.0 stock at order (counts from search snapshots; Digi-Key/Mouser block
  automated access). Alternate: Thin Film Tech D1MPAC2512QR005FA-T4 (not checked).
- H2 routing: ISNS_IN routed at x < 46, left of C8 (L4).
- H2 routing: Q1 needs >= 5 cm2 VIN copper on the third layer (L3), thermal vias at Q1, kept
  to x >= 47. HO/HS pair crosses the SW band.
- Report text bug: D.7 line prints "15 mOhm / 2 = 11.5 mOhm" (label hard-coded to the spec's 15).
- U4 is 5.6 mm from L1's body edge (kept at R10 for Kelvin): watch INA296 drift at the bench.
- VREF+ before first power-up / S-20: check total cap on VREF+/AVDD (<= 9 uF beside C53).
- C63 MPN; fab rules and stackup thicknesses (no fab page on file).

Older entries: `docs/archive/handoff-hardware-2026.md`.
