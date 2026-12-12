# Hand-off note

## 2026-12-13 - H2 power routing (D-40, done)

**What changed**
- `hardware/kicad/route_power.py` (KiCad Python, rerunnable after `board.py`): all its items sit in
  PCB group `H2_power`, deleted and rebuilt on each run. Pours are rectangle unions in `POURS`,
  stitching vias in `VIAS`, thin branches by a 0.05 mm grid A* (`BRANCHES`), GND fan-out automatic.
- L1: input chain J1-F1-Q3/Q4-R53 as pours; VIN R53 pad 2 down x 46.4-54 to the C3-C8 row and
  Q1's tab; hot-loop PGND pour under the row to Q2's sources (no vias in the loop); SW band
  y 27.0-32.4 (5.4 mm) Q1/Q2 -> L1:1; L1:2 -> R10; VOUT R10 -> C17-C20 -> J2 and C15/C16.
  R53/R10 sense pads stay off the pours.
- L2 solid GND; L3 GND with VIN x 47-72, y 5.5-31.5: **6.32 cm2** filled (L1 VIN 2.86 cm2),
  18 VIN vias at Q1, 8 at R53's end. 12 PGND vias along the row, output-cap GND vias,
  91 GND pads fanned out (EP vias in pad).
- Checks: `kq drc` 0 errors (1 silk warning), 178 unconnected, parity 0. Hot loop unchanged:
  C3:1-Q1:5 4.59 mm, C3:2-Q2:1 2.43 mm, all on L1. pytest 147 passed.
- Unconnected nets left: power-net pads kept for H3/H4: U2:5, C9:2, R6:2 (SW, gate drive),
  R28:1 (VOUT tap), R33:1 (VIN tap); rails +12V, +3V3, +3V3A, SW_12, SW_3V3 and U10_* (aux
  supply, H4); all gate, Kelvin, sense and logic nets.

**Next:** H3 gate loops and Kelvin pairs. HO/HS cross the SW band on L4 (B.Cu kept free at
x 72.5-81.5, y 22-37); HS joins the SW pour's lower edge at y 32.4 above U2.

## Open items (running list)

- Confirm BVT-I-R005-1.0 stock at order (counts from search snapshots; Digi-Key/Mouser block
  automated access). Alternate: Thin Film Tech D1MPAC2512QR005FA-T4 (not checked).
- H3/H4: ISNS_IN on L4 at x < 46 (route_power keeps B.Cu clear there and at y 44.5-49.5).
  ISNS_IN leaves U15 under the L3 VIN pour (x 47-55) before reaching x < 46.
- H3/H4 add their own items outside group `H2_power`; rerunning route_power.py after them
  re-routes around what is there, but check its GND fan-out vias did not block their escapes.
- VIN neck at R53 pad 2 is pad-limited (2.0 mm over 3.6 mm, ~0.7 mOhm); aux VIN branch (1 mm)
  runs under C2's body between its pads.
- U4 is 5.6 mm from L1's body edge (kept at R10 for Kelvin): watch INA296 drift at the bench.
- VREF+ before first power-up / S-20: check total cap on VREF+/AVDD (<= 9 uF beside C53).
- C63 MPN; fab rules and stackup thicknesses (no fab page on file).

Older entries: `docs/archive/handoff-hardware-2026.md`.
