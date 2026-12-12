# Hand-off note

## 2026-12-12 - H1 placement review gate (done, no routing)

**What changed**
- Review findings with numbers: `layout-plan.md` section 8 (table); decision D-38.
- Hot loop: C3-C8 upright in one row across the VIN/PGND line (C3-C5 loop 14.5 x 9.4 mm).
- U2 moved below the SW band (it blocked Q1/Q2 -> L1); gate network re-placed; HO 9.2 mm,
  LO 7.3 mm; L1 +1.2 mm right. `KEEPOUT` in `board.py` keeps the SW band and Q1's L1 VIN
  area free of packed parts.
- Aux U10/L2/U11/L3 moved to x 68-75, y 66-77 (L2 was 4.7 mm from CN7-38 ISNS_IN, now 16.8).
  VOUT_SNS RC chain moved into the analog island (C55 at CN7-28).
- C15/C16 = KEMET A785MN227M1VLAS023 (23 mOhm, 10 x 10.2): datasheet
  `c15-kemet-a785.pdf`, footprint `KEMET_A785_MN_10x10.2`, schematic fields, BOM, netlist,
  `Design.cout_bulk_esr` = 23 mOhm. S-11 closed.
- J1/J2 wire entry verified from p6: the 5.3 mm face, facing the right board edge.
- DRC 0 errors (330 unconnected, no tracks), ERC 0, pytest 147 passed.

## Open items (running list)

- R10/R53 CSS2H-2512K-5L00F: Digi-Key out of stock, no backorders (2026-12-12). Pick a stocked 5 mOhm
  Kelvin 2512 (Digi-Key suggests BVT-I-R005-1.0, UNVERIFIED) and check its land before routing.
- Routing rules from H1: ISNS_IN passes left of C8 (x < 46) on L4; L3 VIN pour >= 5 cm2 with thermal
  vias at Q1 and kept to x >= 47; HO/HS pair crosses the SW band.
- U4 is 5.6 mm from L1's body edge (kept at R10 for Kelvin): watch INA296 drift at the bench.
- VREF+ before first power-up / S-20: `mb1367-schematic.pdf` is now on file; check total cap on VREF+/AVDD (≤ 9 uF beside C53).
- C63 MPN; fab rules and stackup thicknesses (no fab page on file).
- Firmware fault routing settled with no pin change (e3907dc, D-37).

Older entries: `docs/archive/handoff-hardware-2026.md`.
