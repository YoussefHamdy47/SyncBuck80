# SyncBuck-80 Rev A: layout plan (Phase 3a)

Stage: **placement planning** (schematic frozen, footprints assigned, no copper yet).
Every number below comes from `calculations/syncbuck/layout.py` (tests in
`calculations/tests/test_layout.py`) on `primary_parts()`, unless it cites a datasheet page.
Evidence marks: I inspection, C calculation, M measurement (still to come).

**Tier: T2.** 80 W from a 22–28 V source (clamp 53.3 V); a fault damages the board and the
load, and a bench supply limits the energy. No mains, no hazardous voltage.

| Block | Triggers (§1.3) | Profile |
|---|---|---|
| Power stage Q1/Q2/U2/L1 | hard-switched 200 kHz, 6.65 A peak, bootstrapped high side | P1 (P1-1, -2, -3, -5, -11, -14) |
| Input chain J1–F1–D1–Q3–Q4–R53 | power entry, inrush, OV cut-off, linear-mode Q4 | P9, P1-4 |
| Current sense R10/U4, R53/U15, OCP comparators, ADC lines | Kelvin, 5 mΩ, mV-level signals near SW | P2, RET-7 |
| Nucleo interface | 3.3 V logic, HRTIM PWM, ADC inputs | P5 (pin map only) |

## 1. Board outline and connectors

- **Shield on the Nucleo-G474RE**, mating on the ST Morpho headers CN7 and CN10 (2 × 19,
  2.54 mm). The shield carries female 2 × 19 sockets on its **bottom** side (J3 = CN7,
  J4 = CN10) and sits on top of the Nucleo, components on top.
  - Positions are from UM2505 Figure 6 (`nucleo-interface.md` §1a).
- **Outline: 100 × 80 mm**, 4 × M3 holes at (3.2, 3), (96.8, 3), (3.2, 77), (96.8, 77).
- **Orientation (D-36):** the Nucleo is turned 90°, USB to the left and clear of the shield.
  CN10 runs along the top, CN7 along the bottom, both ending near x = 50. Everything right of
  x ≈ 55 overhangs the Nucleo: that is the power area.
- **J1 (input) and J2 (output)** on the same board edge as each other, at the power end, far
  from the Morpho headers: power enters, flows across the power stage and leaves without
  crossing the analog area (PLC-2). J1 and J2 are still placeholders (S-12): reserve
  20 × 15 mm each for a 5.08 mm 2-pin terminal block.
- Floorplan (D-36): J1 top right → input chain leftwards along the top → input ceramics and
  Q1/Q2 down the left of the power area → L1 → R10 → output caps → J2 bottom right.
  Analog and logic between the two headers; aux supplies in the bottom of the x 50–65 strip;
  C2 at (55, 51), ≥ 10 mm from L1 and Q1.

## 2. Stackup and copper weight

4 layers, 1.6 mm, FR-4, the fab's standard 4-layer stack (thin prepreg between L1 and L2).

| Layer | Function | Reference for signals on it |
|---|---|---|
| L1 (top) | all parts; power pours (VIN, SW, VOUT, VIN_CD, PGND islands); short signals | L2 |
| L2 | **solid GND plane**, no splits, no traces | — |
| L3 | GND fill in the analog/logic area; VIN and VOUT pours paralleling L1 in the power area only | L2 / L4 |
| L4 (bottom) | Morpho sockets; analog and ADC routing **only under the L3 GND fill**; GND fill elsewhere | L3 (GND there) |

- One ground (spec §0: single plane). Power and analog are separated **by placement**, not
  by a split: the hot-loop return stays in the L1/L2 region under the power stage, and no
  power return path runs under the analog island (RET-6).
- **Copper weight: 1 oz outer, 1 oz inner (0.5 oz inner is acceptable).**
  - The narrowest main power path (60 mm long, 4 mm pour) loses 0.15 W at 1 oz and 0.07 W
    at 2 oz (80 °C copper, `oz_compare()`). The 0.07 W saving is 0.1 % of 80 W, and the
    loss budget already carries `p_pcb` = 0.10 W.
  - 2 oz halves every outer width in §5 but raises the minimum track/space and slows the
    fine-pitch pads (DRR, DDF, RNX at 0.5–0.65 mm pitch).
  - **Cost of 2 oz outer: UNVERIFIED.** The fab price pages are not on file. Get both
    quotes (100 × 80 mm, 4 layers, 1.6 mm, 5 pcs, 1 oz vs 2 oz outer) from the JLCPCB and
    PCBWay quote pages and record them here. The decision does not depend on it unless
    2 oz costs less than the copper loss is worth: it stays 1 oz.

## 3. Placement order

1. **Fixed items:** outline, holes, J3/J4 Morpho sockets (bottom), J1, J2. Lock them.
2. **Hot loop (P1-11, PLC-4):** for a buck the commutating loop is C3–C8 → Q1 (drain) →
   SW → Q2 → PGND → back to C3–C8. Place Q1 and Q2 side by side, with their source/drain
   ends facing, and C3–C8 (1210) in a row directly across Q1 drain (VIN) and Q2 source
   (PGND), on the **top** layer. Return on L1 copper under the capacitors, and stitch PGND
   to L2 with ≥ 7 vias right at the capacitor ground pads (§5) so the loop closes through
   the thin L1–L2 dielectric. Target: loop outline under 15 × 10 mm. C40/C41 sit at the
   other end of the same VIN pour; C2 (bulk) beside them.
3. **Gate drive (P1-2, P1-14):** U2 (UCC27282) within 10 mm of Q1/Q2 gates. HO and HS run
   as a pair to Q1 gate/source; LO runs over its own PGND return to Q2. The bootstrap
   capacitor at U2 HB–HS, the VDD capacitor at VDD–VSS, both on the U2 side, loops < 3 mm.
4. **L1 and output:** L1 (XAL1510, 15 × 15 mm) from the SW node straight to R10, then the
   output ceramics C17–C20 and C15/C16, then J2. Keep the SW copper only as large as
   Q2's heat needs (§6, P1-3), and keep it off the board edge.
5. **Input chain** in current order from J1: F1 → D1 (to GND at J1) → Q3 → Q4 (common
   drain VIN_CD) → R53 → VIN. U1 (LM74800) between Q3 and Q4 gates, its C1 (CAP–VS),
   C62 (VS), C63/R59 (HGATE dV/dt) and **C64 at the A pin** within 3 mm of U1.
6. **Analog/sensing island** next to the Morpho sockets, at least 15 mm from the SW
   copper and L1: U4, U15 (INA296), U12 (REF35), comparators, U9, U13, fault logic, the
   NTC filters and every ADC RC. Their GND is the L2 plane under the island, which no
   power return crosses.
7. Aux supplies U10/U11 in their own corner, input from VIN near C40/C41, with their own
   hot loops placed per the TI layouts (S-6 still open for their passives).

## 4. Kelvin and ADC routing rules

- **R10 Kelvin:** `R_2512_6332Metric_Kelvin` has a power pad and a small sense pad per
  terminal (same pad number). NT1 sits at R10's pad-1 sense pad and NT2 at its pad-2
  sense pad; ISNS_P and ISNS_N leave from those ties as a **pair** (0.2 mm, 0.2 mm
  apart) to U4 pins 8/1, on L1 or L4 over continuous GND, never under L1 or the SW pour.
  The power current must not enter the sense pads (RET-7, P1-5).
- **R53 Kelvin:** the same with NT4/NT5 to U15 pins 8/1 (ISNS_IN_P/N).
- **VOUT_KS:** NT3 at J2 pin 1, routed alone to the VOUT divider.
- **ADC lines** (ISNS, ISNS_IN, VOUT_SNS, VOUT_OVP, VIN_SNS, NTCs): the RC capacitor sits
  at the Morpho pin it feeds; routed on L4 under L3 GND, with a GND pin of the Morpho
  next to each where the pinout allows (nucleo-interface.md).
- **HRTIM PWM (HI/LI)** from the Morpho to U14/U2: short, over GND, away from the sense pair.
- Routing order (RTE-1): hot loop and gate loops → Kelvin pairs → PWM → power pours →
  the rest → pours and stitching.

## 5. Copper widths and vias

Each path is sized for its worst RMS current at 10 K rise and for the D.2 peak
(6.65 A) treated as DC at 20 K (a stuck CC limit sits at 6.13 A); the wider result
is used. IPC-2221 fit, 1 oz (`copper_table()`):

| Path | I_rms worst (A) | Outer 1 oz (mm) | Inner 1 oz (mm) | Vias per layer change |
|---|---|---|---|---|
| SW / L1 / R10 / VOUT to J2 | 4.01 | 2.7 | 7.0 | 7 |
| VIN at Q1 drain | 3.83 | 2.7 | 7.0 | 7 |
| Q2 source / PGND | 3.92 | 2.7 | 7.0 | 7 |
| Input J1–F1–Q3–Q4–R53–VIN (F1 6.3 A) | 3.73 | 2.5 | 6.5 | 7 |

- The worst currents: inductor 4.01 A rms, Q1 3.83 A, Q2 3.92 A, input ceramics 2.01 A,
  input 3.73 A DC at 22 V (`currents()`).
- Via: 0.3 mm drill, 20 µm plating (UNVERIFIED fab value): 0.76 A at 10 K, 1.04 A at 20 K
  (`via_current()`). Every power layer change gets the table count, minimum 2 everywhere.
- Power paths are pours, so these are minimum neck widths (PWR-2). Inner widths are
  large, so the inner layers only parallel the outer pours; they never carry a power path
  alone.
- The input ceramics' 2.01 A rms is shared by six capacitors; each pad gets 2 vias to L2.

## 6. Thermal

T_amb 40 °C (ASSUMPTION: open bench, margin over the 25 °C acceptance test), T_j design
limit 125 °C. R_th,JA is scaled as A^−0.5 from the datasheet point (ISC060N06NM6: 50 K/W
at 6 cm², 70 µm, p4 Table 3; PSMN4R8-100YSE: 42 K/W at 6.45 cm², p5 Table 6). Both points
are single-layer boards; the inner planes here spread more, so these are upper bounds
(`thermal()`).

| Part | Worst loss (W) | Drain copper (cm²) | R_th,JA (K/W) | T_j (°C) |
|---|---|---|---|---|
| Q1 (VIN tab) | 0.76 | 6.0 | 50 | 78 |
| Q2 (SW tab) | 0.19 | 2.0 | 87 | 56 |
| Q3 (VIN_CD tab) | 0.07 | 4.0 | 61 | 44 |
| Q4 (VIN_CD tab) | 0.13 | 4.0 | 53 | 47 |

- Q1's loss is conduction + switching + Coss + Qrr at the worst corner; its 6 cm² is the
  VIN pour (shared with C3–C8), with thermal vias to the L3 VIN pour.
- Q2's tab is the SW node, so its copper stays at 2 cm² (P1-3): 56 °C is enough.
- Q3 and Q4 share the VIN_CD pour (8 cm² together). Q4's loss uses R_DS(on) 4.8 mΩ × 2
  (hot factor ASSUMPTION; the p7 curve is not read). Q4's inrush SOA is D-35, not this table.
- **L1:** 1.09 W worst (DCR + core at 28 V), 14.7 K rise using the part's own
  20 K at 8.6 A rating (Coilcraft doc 947). Keep the analog parts and C2 at least 10 mm
  from L1 and Q1 (PLC-7).
- R10/R53 (0.08 W / 0.07 W) need no extra copper beyond the power pours.

## 7. Fab rules (JLCPCB / PCBWay standard 4-layer)

**UNVERIFIED:** neither fab's capability page is on file (no web lookup in this session).
The rules below are deliberately coarser than both fabs' advertised standard 4-layer
process; confirm them against the capability pages before ordering, and record the page
and date here (STK-2).

| Rule | Value used | Note |
|---|---|---|
| Min track / space | 0.15 / 0.15 mm | default class; fine-pitch fan-out at 0.15 mm |
| Min via drill / pad | 0.3 / 0.6 mm | annular ring 0.15 mm |
| Min PTH drill | 0.3 mm | |
| Copper to board edge | 0.5 mm | |
| Hole to hole | 0.5 mm | |
| Solder-mask web | 0.1 mm | DRR/DDF pads at 0.5/0.65 mm pitch need it |
| Silk width / height | 0.15 / 1.0 mm | |

Net classes for Part 3 (widths from §5):

| Class | Nets | Track | Clearance | Via |
|---|---|---|---|---|
| Default | everything else | 0.2 mm | 0.15 mm | 0.3/0.6 |
| Power | VIN, VOUT, SW, PGND paths, VIN_FUSED, VIN_CD, VIN_RP, L_SH, J1/J2 nets | 2.7 mm | 0.3 mm (53.3 V clamp; ≥ 0.25 mm is ample at this voltage) | 0.3/0.6 |
| Gate | HO, HS, LO, HB, Q3/Q4 gates | 0.4 mm | 0.2 mm | 0.3/0.6 |
| Kelvin | ISNS_P/N, ISNS_IN_P/N, VOUT_KS | 0.2 mm, pair gap 0.2 mm | 0.2 mm | 0.3/0.6 |

## 8. Placement result and open items (Phase 3b, H1 review)

Placed by `hardware/kicad/board.py` (positions in its `ANCHORS`, copper keep-outs in
`KEEPOUT`), DRC 0 errors, no tracks. H1 placement review 2026-12-12 (pcb-design-review,
evidence I = inspection with `kq`, C = calculation). Distances are pad centre to pad centre
unless stated.

| Check | Criterion | Before H1 | Result | |
|---|---|---|---|---|
| Hot loop | C3-C8 across Q1 drain / Q2 source on L1, outline ≤ 15 × 10 mm (§3.2) | two columns; C3/C5/C7 VIN or GND pads faced the wrong way and needed vias; ~17 × 10 | C3-C8 upright in one row on the VIN/PGND line (y 31.4), VIN pad up, PGND pad down, all on L1. C3 loop 8.0 × 9.4 mm; C3-C5 group 14.5 × 9.4 mm (C5 VIN pad to Q1/Q2 pins). C6-C8 extend the row to x 48 | **fix** (I) |
| SW path | Q1 sources / Q2 tab to L1 pad 1 on L1, ≥ 2.7 mm (§7 Power) | **U2 sat between the FETs and L1**: no SW path | U2 moved below the band; band x 72.9-80.8, y 26.8-32.7 kept free (`KEEPOUT`), 5.9 mm wide, 8 mm long. L1 moved 1.2 mm right | **fix** (I) |
| Gate drive | U2 ≤ 10 mm from both gates; boot and VDD caps < 3 mm (§3.3) | HO 7.2, LO 9.9 (LO had to cross the SW copper) | HO 9.2 mm (HO/HS pair crosses the SW band on L4 or along its edge; HS 7.7 mm to Q1 source), LO 7.3 mm on L1 under Q2 over PGND. C9 1.6/1.7 mm, C10 2.1/2.5 mm | **fix** (I) |
| Aux vs ADC | LMR36015 SW_12 (2.1 MHz) and L2 ≥ 15 mm from ADC pins and RCs (§3.6) | L2 4.7 mm from CN7-38 (ISNS_IN); C21/C55 (VOUT_SNS RC) 3-5 mm from U10 | U10/L2/U11/L3 at x 68-75, y 66-77: L2 16.8 mm, U10 SW 18.7 mm from CN7-38; C55 at CN7-28 (2.8 mm), C21 at U13 (2.1 mm), 22-32 mm from SW_12 | **fix** (I) |
| Analog island | ≥ 15 mm from SW copper and L1 (§3.6); ≥ 10 mm from L1/Q1 (§6, PLC-7) | — | U5 36 mm from Q2 SW; U15 16.7 mm from Q1; C2 26-33 mm. U4 13.5 mm from L1 pad 2 but 5.6 mm from L1's body edge: kept at R10 for the Kelvin pair (§4), L1 rise 14.7 K | **pass** (I), U4 accepted |
| Analog corridors | ADC lines on L4 under L3 GND (§4) | — | ISNS_IN (U15 → CN7-38) must pass left of C8 (x < 46): the row covers x 46.4-66, y 29-34. ISNS (U4 → CN7-30) along y 46-48, then down at x ≈ 40: ≥ 20 mm from L2. Keep L3 VIN pour to x ≥ 47 | **pass**, routing rule (I) |
| Thermal copper | §6: Q1 6 cm² VIN, Q2 2 cm² SW | — | Q1: L1 VIN area kept free above the row (`KEEPOUT` 19.6 × 5.6 mm ≈ 1.1 cm² plus the cap pads): needs ≥ 5 cm² on L3 VIN with thermal vias at routing. Q2: SW band + tab ≈ 0.7 cm² on L1: R_th,JA 50 · (6/0.7)^0.5 ≈ 146 K/W, 0.19 W → T_j ≈ 68 °C at 40 °C | **pass** (C), L3 area at routing |

- C15/C16 = KEMET A785MN227M1VLAS023 (220 µF 35 V, 23 mΩ, 3.0 A rms at 125 °C each,
  10 × 10.2 mm; `c15-kemet-a785.pdf` p7, land p11 → `KEMET_A785_MN_10x10.2`). The part
  named earlier, A785MW227M1HLAS015, is 50 V and 10 × 16.5 mm tall. Ripple 0.31 A rms
  needed vs 6 A for the pair; ESR 23 mΩ ≥ 10 mΩ keeps the D.7 margin
  (`parts-shortlist.md`). Effect: ESR ripple 12.2 mV p-p (spec 8 mV at 15 mΩ), ESR zero
  31 kHz (spec 48 kHz); loop tests pass. D-38.
- J1/J2 wire entry: data sheet p6 side view is open (unhatched) at the clamp on the 5.3 mm
  face and walled on the 5.9 mm face, so the entry is the 5.3 mm side, as the footprint
  draws it (-y): at rot 270 both open to the right board edge (face at x 99.5). Verified (I).
- R10/R53 CSS2H-2512K-5L00F: Digi-Key out of stock, no backorders; "F" tolerance is on
  request (data sheet p1). **Open**: pick a stocked 5 mΩ Kelvin 2512 before ordering.
- Small passives are packed by the script near their nets and not individually reviewed.
  About 28 references are on F.Fab only (no silkscreen room).
- Open: fab capability pages, stack thicknesses, 1 oz/2 oz quote.
- Bench (M): switch-node ringing, Kelvin offset at 0 A, Q1/L1 temperature at 20 V/4 A
  (spec acceptance: 25 C ambient, 30 min).
