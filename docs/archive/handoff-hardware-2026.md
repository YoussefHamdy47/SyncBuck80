# Hardware hand-off archive (older entries; not read by default)

## 2026-12-08 — Phase 3a part 3: board set up, no routing

**What changed**
- `hardware/kicad/SyncBuck80.kicad_pcb` written by `hardware/kicad/board.py` (KiCad's
  Python; the IPC API needs a running GUI and was not used): 100 × 80 mm, 4 × M3, J3/J4
  locked on the bottom at the UM2505 positions, 4-layer stackup, 155 footprints with nets,
  fields and DNP, grouped by block. Net classes and rules in `.kicad_pro`; `.kicad_dru`
  relaxes clearance to 0.15 mm at U1, U2, U10. `board.py` refuses a board with tracks;
  re-running it discards hand placement.
- DRC: 0 errors, 0 schematic-parity issues, 339 unconnected (expected), 175 silkscreen
  warnings (74 silk_overlap, 101 silk_over_copper; tidy silk after placement).
- Render: `docs/figures/board-top.png`. Footprints checked (S-10), CN7-38 = PC0 confirmed,
  JP8/VREF+ written up (`nucleo-interface.md` §1a, §2), D-36 orientation.
- Schematic untouched; `build.py` not run.

**Open (UNVERIFIED)**
- **VREF+, before first power-up:** UM2505 p33 note says "AVDD connected to VREF+", and the
  capacitance on the Nucleo's VREF+ is not given. Needs the MB1367 schematic.
- Stackup thicknesses and fab rules (no fab page on file); J1/J2 wire-entry direction;
  socket mating height over the Nucleo's tallest parts under the shield.
- Placement is a first grouping only (`layout-plan.md` §8).

**Datasheets to download** (save in `docs/datasheets/`; none of these parts is chosen)

| Part | Manufacturer / series | Search term | Must meet |
|---|---|---|---|
| J1, J2 | Phoenix Contact MKDS 3, 2-pole 5.08 mm (the placeholder footprint) | "Phoenix MKDS 3/ 2-5,08 data sheet" | ≥ 10 A, ≥ 63 V; drawing with pin pitch, drill, body size, wire-entry side |
| C15, C16 | Panasonic OS-CON, or Nichicon / KEMET aluminium polymer | "220uF 35V aluminum polymer capacitor SMD 10mm low ESR" | 220 µF, 35 V, ESR about 15 mΩ (at least 10 mΩ keeps the D.7 margin), ripple ≥ 0.31 A rms (whole bank), size and land drawing |
| L2 | Coilcraft XAL4040 | "Coilcraft XAL4040 datasheet" | 6.8 µH, I_sat ≥ 2 A, I_rms ≥ 1.5 A, shielded, land pattern |
| L3 | Coilcraft XAL4020 | "Coilcraft XAL4020 datasheet" | 2.2 µH, I_sat ≥ 2.45 A (TPS62162 I_LIMF max), I_rms ≥ 1 A, land pattern |
| R10, R53 | Bourns CSS2H-2512 (CSS2H-2512K-5L00F) | "Bourns CSS2H-2512 datasheet" | 5 mΩ, 2.5 W; terminal dimensions and recommended (Kelvin) land |
| Nucleo (S-20) | ST MB1367 schematic | "MB1367 schematic pack NUCLEO-G474RE" | every part on VREF+ / AVDD (total ≤ 9 µF beside C53) |

C2 needs no download: `panasonic-fr-a.pdf` p5 gives EEUFR1J221L as φ10 × 25 mm, 5.0 mm
pitch, 0.6 mm lead, which the footprint matches.

**Next:** hand placement per `layout-plan.md` §3 (hot loop first), after J1/J2 and the
CSS2H land are settled.

## 2026-12-08 — Phase 3a parts 1–2: land patterns and layout plan (part 3 not started)

**What changed**
- **S-10 land patterns** in `hardware/kicad/SyncBuck80.pretty`, written by
  `hardware/kicad/footprints.py` (project `fp-lib-table`); each cites its page:
  - Q1–Q3 `Infineon_PG-TDSON-8_ISC060N06NM6` (Rev 2.1 p12 Fig. 2; the 0.8 mm notches in
    the drain/source copper are omitted, mask = copper, stencil per D–H).
  - Q4 `Nexperia_LFPAK56E_SOT1023` (p11 Fig. 20; tab = pad 5, 4 + 3×3 paste windows).
  - U1 `TI_DRR0012E_WSON-12…EP1.3x2.5mm` (SNOSD95C p44/p45, EP floating, no vias, 82 % paste).
  - F1 `Fuse_Vishay_MFU1206` (doc 28747 p3).
  - R10/R53 `R_2512_6332Metric_Kelvin`: power + sense pad per terminal. **UNVERIFIED**:
    the CSS2H datasheet is not on file; the outer land is KiCad's IPC 2512.
- Footprint fields changed on those 8 parts only (script on the `.kicad_sch` Footprint
  property; `build.py` not run). ERC 0, netlist re-exported, doc footprint column and S-10
  updated, netlist test passes.
- Input-protection sheet rendered: C64 sits cleanly on VIN_FUSED–GND.
- `calculations/syncbuck/layout.py` + `tests/test_layout.py`: worst RMS currents, IPC-2221
  widths, via current, FET/L1 thermal, 1 oz vs 2 oz loss. 143 tests pass.
- `docs/layout-plan.md` (pcb-design-review, T2): outline, stackup (L2 solid GND),
  placement order, Kelvin/ADC rules, copper table, thermal, fab rules, net classes.
  Q1 T_j 78 °C at 6 cm², Q2 56 °C at 2 cm² (SW kept small), L1 +14.7 K.

**Open (UNVERIFIED)**
- Morpho CN7/CN10 positions and Nucleo outline: UM2505 mechanical drawing not on file.
- Fab capability pages (JLCPCB/PCBWay) and the 1 oz vs 2 oz price: not looked up; the
  plan uses coarse rules (0.15/0.15 mm, 0.3/0.6 mm vias) and 1 oz.
- Still S-10: U2 DRC0010J, U4/U15 DDF0008A, U10 RNX0012C, U11 DSG0008A against their
  mechanical pages; CSS2H land; J1, J2, C15/C16, L2, L3, C2 pitch (parts not chosen).
- Q4 hot R_DS(on) factor 2 is an assumption (p7 curve not read).
- Earlier opens unchanged (C63 MPN, F1 short-circuit/I²t, inrush bench check).

**Next: Phase 3a part 3** (board setup, no routing): update the PCB from the schematic
(try KiCad 10's IPC API, else script the `.kicad_pcb`), outline 100 × 80 mm and 4 × M3
after the UM2505 positions are read, 4-layer stackup, net classes and design rules from
`layout-plan.md` §7, footprints grouped by block near their area (§1, §3).

## 2026-12-08 — D-35 closed: Q4 = PSMN4R8-100YSE; schematic FROZEN again

**What changed**
- Q4 = Nexperia PSMN4R8-100YSE (LFPAK56E, footprint LFPAK56). Q3 unchanged.
- Q4 SOA ≥ 3x at T_C 75 °C over 21.7–32.5 V, C63 at −50 %, +12 V start load 100 mA:
  6.4x at the 32.5 V start, 11.4x at U10 start-up (`q4_start_soa()`, `q4_soa_sweep()`).
  SOA from p4 Fig. 3 (DC line, read from the PDF vector path), linear derating p3 Fig. 1.
- C63 2.2 µF X7R → 100 nF 100 V C0G: inrush ≤ 0.49 A, ramp ≤ 88 ms. R59 stays 1 k
  (≤ 50 mA of the 168 mA HGATE sink). New C64 100 nF 100 V on the A pin (p4).
- `build.py` ran once (the D-35 allowance): ERC 0, netlist test and 138 tests pass,
  report rebuilt (no number in it changed). The notebook was not rebuilt.
- **Do not run `build.py` again**; edit in KiCad and keep the netlist test.

**Open (UNVERIFIED)**
- C63 MPN: candidate TDK C3225C0G2A104J230AA; the TDK page and catalog returned 403.
  Confirm 100 nF / 100 V / C0G / 1210 from a datasheet (C0G has no DC-bias loss).
- S-10: KiCad LFPAK56 is SOT669; check it against the LFPAK56E (SOT1023) land pattern.
- The input-protection sheet was not rendered: check C64's placement by eye.
- SOA graph read from vector data; bench-scope the inrush. Firmware rule (no PWM until
  VIN settled) stays.
- Earlier opens unchanged: F1 source short-circuit ≤ 50 A / hot-plug I²t; C63 GND end.

**Next:** PCB layout setup (S-10 land patterns incl. F1, Q4 LFPAK56E, U1 EP, R10/R53 Kelvin).
**Model: Sonnet 5.5 · Effort: medium · New chat: yes** (a clear spec).

## 2026-12-08 — D-34 closed; schematic FROZEN

**What changed**
- F1 = Vishay MFU1206FF06300P500. S-2 closed.
- C63 2.2 µF + new R59 1 k: inrush ≤ 27 mA. New R60/R61: U10 starts at 18.6-21.7 V.
- Q4 SOA margin at T_C = 75 °C: 2.07x at start, 2.05x at U10 start-up (`q4_start_soa()`).
- Do not run `build.py` again; edit in KiCad and keep the netlist test.

**Open (UNVERIFIED), margins are near 2x so check these**
- C63 part: choose an MPN with DC-bias loss <= 50 % at 40 V.
- +12 V load at U10 start <= 50 mA (break-even about 60 mA); scope the inrush on the bench.
- R59 value; C63's GND end; quick re-plug behaviour.
- SNOSD95C p4 asks >= 0.1 uF from A to GND: the design has none on VIN_FUSED. Check
  before layout.
- F1: source short-circuit <= 50 A; hot-plug I2t.
- Above 28 V input (up to the OV cut-off) the SOA margin is below 2x.
- Firmware: no PWM until VIN has settled. The notebook was not rebuilt.

**Next:** PCB layout setup (S-10 land patterns, now including F1), after the A-pin
capacitor question. **Model: Opus 5.5 · Effort: high · New chat: yes** for that question;
Sonnet 5.5, medium, for the layout setup.

## 2026-12-08 — D-34 STOPPED: Q4 SOA fails (not committed, schematic NOT frozen)

**S-2 (ISC060N06NM6 Rev 2.1)**
- Pin-out OK: 1-3 S, 4 G, 5-8/tab D (p1).
- V_GS ±20 V (p3) against HGATE-OUT / DGATE-A abs max 15 V (SNOSD95C): OK.
- **Q4 SOA FAILS** (p7 Diagram 3, T_C = 25 °C; read from the graph). The ramp (17-34 ms)
  is longer than 10 ms, so the DC / 10 ms line applies: ≈ 0.09 A at 28 V.
  `lm74800()` starts at V_DS 28 V with 0.41 A (fast), 0.21 A (slow): margin 0.22x-0.44x
  (2x needed). The 1 ms line (≈ 0.32 A) is exceeded too at the fast ramp.

**F1 (Vishay MFU, doc 28747, 11-Mar-13)**
- **The 5 A part fails:** continuous limit 0.7 x I_R = 3.5 A (p1), load 3.73 A.
- 6.3 A MFU1206FF06300P500 would pass: 4.41 A, needs rating factor >= 85 % (to about
  95 °C ambient, p6); 63 V DC, 50 A; I²t 0.516 A²s (p5) against 0.0027 A²s inrush.
- Land pattern (p3, reflow): G 1.5, Y 1.15, X 1.75, Z 3.8 mm.
- UNVERIFIED: source short-circuit current <= 50 A; hot-plug I²t.

**Nothing else changed:** no generator, parameter or test edits; nothing regenerated.

**Decide:**
1. Q4: slow the ramp (C63 about 470-680 nF gives 28-41 mA at 28 V; ramp up to about 0.5 s),
   or a linear-mode-rated FET. For the slow ramp, check first that the aux converters do
   not load VIN during the ramp (their current also flows in Q4), the LM74800 limits on
   C_dVdT, and T_C derating.
2. F1: accept 6.3 A.

**Model: Opus 5.5 · Effort: high · New chat: yes**, because the inrush redesign reaches
the board.

## 2026-12-08 — D-34: OV cut-off re-picked (partial; schematic NOT frozen)

**What changed**
- R56 = 3.74 k: U1 cut-off 34.1 V (32.5–35.8 V), reconnect 31.3 V. R55 senses VIN_CD
  (through SW / VSNS). Energy return reaches it but cannot trip it (30 V vs 32.5 V).
- Spec Rev 1.4 (D.1 ladder), ladder table in `calculations.md`, D-34.
- Input-protection sheet re-laid out (C1, C62, C63 drawn apart on labels). Left: the U1
  symbol's pin names A and EN/UVLO touch.
- Schematic regenerated, ERC 0. The notebook was not rebuilt.

**Blocked: put these in `docs/datasheets/`**
- `isc060n06nm6.pdf`: S-2 pin-out, V_GS(max) vs the LM74800 gate drive, Q4 SOA for the
  inrush in `lm74800()` (stop and report if margin < 2x; Opus).
- The fuse datasheet: F1 (≥ 5 A, ≥ 63 V DC, breaking capacity, I²t) and its footprint.

**Next:** close both, regenerate, then freeze (`build.py` must not run after that).
**Model: Opus 5.5 · Effort: high · New chat: yes**, because the SOA check reaches the board.

## 2026-12-08 — D-33: LM74800-Q1 input protection (Phase 2e part 3, done)

**What changed**
- U1 is now the LM74800-Q1 (project symbol `LM74800_DRR`, WSON-12). Q3 is the ideal
  diode; new Q4 (same ISC060N06NM6) is the load disconnect.
  - New net VIN_CD is the common drain.
  - C63 47 nF sets the inrush ramp: 0.41 A max, 17–34 ms.
  - R55/R56 set the OV cut-off at 31.9 V; R57/R58 set UVLO on 20.6 V / off 19.0 V.
  - C1 is now 220 nF CAP–VS; new C62 100 nF VS–GND.
- `schematic.lm74800()` and its test. `schematic-design.md` §0, §1 and the U1 pin table
  are updated. `parts-shortlist.md` §9 has the LM74800 values and the F1 requirements.
- The report's CC→CV row now reads "ramp start" instead of the 3999 mV.
- Schematic regenerated: ERC 0, netlist test passes, 136 tests pass, report rebuilt.
  The notebook was not rebuilt.

**Next:** the schematic is ready for layout. Then **freeze it: do not run `build.py`
again.**
- S-10 land patterns: U1 EP 1.3 × 2.5 mm (DRR0012E p43); R10/R53 Kelvin.
- S-2 for Q3 and Q4: V_GS(max) ≥ 15 V, and Q4 SOA (11.5 W, ≈ 0.10 J).
- Add Q4's R_DS(on) to the loss table.

**Model: Sonnet 5.5 · Effort: medium · New chat: yes** for the layout setup (a clear spec).
Use Opus for S-2 if the SOA is marginal.

**Open (UNVERIFIED):**
- F1 part (requirements in shortlist §9).
- CSS2H pulse curve; the continuous 2.5 W is used as the bound.
- C63's GND end (Fig. 9-3 read as text only).
- The input-protection sheet was not rendered and checked by eye.

**Deferred to Rev B:** remote sense.

## 2026-12-08 — Phase 2e: D-32 current limiting and loop-delay fix (parts 1-2 done, part 3 blocked)

**What changed**
- **D-32 current limit:** fixed inner $I_{ref}$ clamp 4.8 A (`i_ref_max`); the user's
  $I_{set}$ is an outer CC integrator at 200 Hz (`fc_cc`) that sets the ceiling, with
  $V_{ref}$ held 0.1 V above $V_{out}$ while limited and ramped back afterwards.
  `i_set_sim` is gone (default $I_{set}$ = `iout_max`).
  - 4 A load at $I_{set}$ = 4 A: settles in 0.62 ms, < 1 mV error (was 360 mV low).
  - CV → CC → CV (6 Ω → 2 Ω → 6 Ω): 4.00 A / 8.0 V, back to 12 V with 65 mV overshoot.
  - Clamp + worst ripple 5.51 A against the lowest trip 5.87 A (0.36 A margin).
- **loops.py delay:** the outer loop adds $(N-1)T_s/2$, not $1.5NT_s$. 12 V 5 Ω:
  PM 65.9°, GM 15.6 dB (15.8 dB without the trigger shift) against 16.1 dB simulated.
  Every 4th ISR: PM 59.9° (not 42°), so F2 / E-8 / D-07's reason are corrected.
- Spec Rev 1.3: E-10, E-11, §8.1, §13. New tests: 4 A at the CC limit, CC handover,
  clamp-vs-trip budget, decimated GM. 135 pass. Report rebuilt; the notebook was not.
- `schematic.inrush(d, slew)` (physics only): at 1 V/ms into 258 µF, 0.26 A peak,
  I²t 1.7 mA²s, 8 µJ in R53. It applies no limit, because the ratings are not on file.
- No schematic change, so the generator was not run. The netlist test passes in pytest.

**Blocked (part 3, ideal-diode controller with inrush and 32 V OV cutoff):**
- The TI datasheet could not be fetched here: the TI link returned an HTML page, and a
  retry was refused by the permission check. Put `lm74800-q1.pdf` (or the part you
  prefer) in `docs/datasheets/`. LM74800-Q1 is the candidate: it drives a back-to-back
  FET with HGATE dV/dt control and has an OV pin. Its pins and thresholds are UNVERIFIED
  until the PDF is read.
- Also needed: the F1 part number with its I²t (F1 is still UNVERIFIED), and the CSS2H
  pulse/energy curve (Bourns, REV 01/26).
- Then: add Q4 + the controller + Cdvdt + OV divider to `gen/design.py`, set the slew
  with `inrush()`, regenerate, run ERC and the netlist test, and log D-33.

**Deferred to Rev B:** remote sense (VOUT sense at the load). Rev A senses at J2
(VOUT_KS, D-29).

**Next:** part 3 as above. **Model: Opus 5.5 · Effort: high · New chat: yes**, because it is
a new circuit in the input path.

**Open:** firmware CC comparison against $I_{set}$ needs the D.4 accuracy (corner case
in D-32); the CC → CV row of the report table lists the 8 V start as "undershoot".

## 2026-12-08 — D-31: time-domain control simulation (done)

**What changed**
- `calculations/syncbuck/sim.py`, `tests/test_sim.py`, figures 12-15, a simulation part in
  the loop section of `calculations.md`; four `sim.py` parameters in `Design`.
- The controller is **cascaded current mode**, not voltage mode.
- 12/20 V load steps (1-4-1 A) deviate about 0.41 V and settle within 1 % in under 1 ms;
  startup and the 24 -> 30 V line step stay within 1 %. Overshoot and dip match the
  `loops.py` model. The notebook was not rebuilt.

**Next:** PCB layout setup, as below.

**Open:** firmware must allow I_set above the peak load for load-step tests; HRTIM 184 ps
datasheet page UNVERIFIED; I_set 5 A and 100 µs line rise are assumptions.

## 2026-12-08 — D-30: input current sensing (done)

**What changed**
- R53 (5 mΩ, as R10) between Q3 (new net VIN_RP) and VIN, ties NT4/NT5; U15 INA296A3 on
  CSA_REF, R54/C60, C61; ISNS_IN on PC0 / CN7-38. U1 CATHODE stays on the Q3 drain.
- `iin_sense()`, `input_shunt_middlebrook()`, `eta_error()`; the loss model has an
  "Input shunt" row. Full load 3.73 A (22 V) / 2.95 A (28 V); margin 26.6 dB;
  REF35250 load unchanged. Efficiency error 3.0 % RSS raw, 1.5 % calibrated.
- Schematic regenerated before layout (current_sense sheet is now A3); ERC 0, 121 tests
  pass, report rebuilt. The notebook was not.

**Next:** PCB layout setup (as below). R53 joins R10 in S-10; place U15 filtered output
away from SW, route ISNS_IN_P / ISNS_IN_N as a pair.

**Open (UNVERIFIED):** CN7-38 = PC0 against UM2505 Table 16 (P-1); INA296 REF-pin current;
R53 inrush pulse rating.

## 2026-12-08 — D-28, D-29, hot-loop drawing; schematic FROZEN

**What changed**
- **D-28:** OVP_THR from VREF_TH, 4.99 k / 20.0 k: trip 22.01 V ±1.03 %
  (`ovp_tolerance()`). REF load 3.96 mA, turn-on bound 9.24 mA.
- **D-29:** ISNS_P / ISNS_N (NT1, NT2 at R10) and VOUT_KS (NT3 at J2).
- **Drawing:** C3–C8 moved to the power-stage sheet beside Q1/Q2 with a placement note.
  Their nets are unchanged.
- ERC 0 violations, netlist test and pytest pass, report rebuilt.

**Schematic freeze:** **do not run `hardware/kicad/gen/build.py` after layout starts**
(see `hardware/kicad/gen/README.md`). The `.kicad_sch` files are then the source; keep
the netlist test.

**Next:** PCB layout setup. First: S-10 land patterns (including R10), S-2
ISC060N06NM6 pin-out; S-6, S-11, S-12, S-19, S-20 unchanged.

**Open questions:** none new. The 2026-12-08 D-28 question below is answered.

## 2026-12-08 — Phase 2d: readable KiCad schematic (done)

**What changed**
- All 8 sheets are now drawn by hand-placed layouts in `gen/sheet_layouts.py`, using the
  helpers in `gen/layout.py`.
  - The drawing style: real wires inside a block, and labels only between blocks.
    Signal flow runs left to right, with power at the top and GND at the bottom.
  - Decaps sit at their supply pins, and dividers stand vertical.
  - The power stage is drawn as the textbook buck: VIN → Q1 → SW → L1 → R10 → VOUT,
    with Q2 to GND.
- Each layout is checked against `design.py` before anything is written:
  - every unit is placed;
  - every pin is on the 50 mil grid;
  - the drawn connectivity equals the pin tables;
  - the PWR_FLAGs match;
  - local and global labels are used correctly;
  - no pin lands mid-wire.
- **Symbols:**
  - The OPA320 now has a separate supply unit (U5B, U13B), so the follower loops can be
    drawn tight above the amplifier.
  - The ISC060N06NM6 is drawn as an NMOS.
  - Fields are placed so text stays horizontal, including on rotated parts.
- **Block notes:** every number is computed from `calculations/syncbuck` when the sheets
  are built, so none is typed by hand. The trip note cites D-19/D-21 and gives 6.13 A
  worst case, matching D-26.
- The §6 sheet title is shortened to fit the title block.
- **Checks:** the netlist is identical to the Phase 2c netlist (same net partition, same
  names, same parts). ERC reports 0 violations, and 117 tests pass.

**Next**
- The `.kicad_sch` files are still generated, and title-block comment 2 still says not to
  hand-edit them. Decide whether to keep generating them or to freeze them and edit in
  KiCad. If you freeze them, keep the netlist test.
- S-10 land patterns; S-2 ISC060N06NM6 pin-out; S-6, S-11, S-12, S-19, S-20 unchanged.

**Open questions for you**
- D-28 (OVP_THR divider on VREF_TH) is not in `decisions.md` or the design, so it was
  not implemented. R30 still hangs on +3V3A. Please give the decision if it exists.
- `decisions.md` D-21 still says 6.12 A worst case. That was the value at the time, and
  D-26 superseded it with 6.13 A, so the record was left as written.

## 2026-12-08 — D-27 NTC isolation, then Phase 2c KiCad schematic (done)

**What changed**
- **D-27 (own commit):** each NTC divider top is fed from VREF_TH through R50–R52
  (1.5 kΩ 0.1 %) with C57–C59 (1 µF) to GND.
  - Wiring noise at 200 kHz reaches VREF_TH at −66 dB.
  - REF load is 3.86 mA (was 3.95). The turn-on bound into the empty caps is 8.24 mA,
    under 10 mA; that bound is why it is 1.5 kΩ, not 1 kΩ (10.7 mA).
  - NTC reads 2.07 V at 125 °C and 1.16 V at 25 °C. The firmware table must include the
    1.5 kΩ.
  - `trip_tol` stays 2.1 %, and the D.2 peak is 6.64 A. New: `ntc_isolation()` and its
    test.
- **KiCad 10.0.7 schematic** in `hardware/kicad/`, generated by `gen/build.py` from
  `gen/design.py`.
  - 8 hierarchical sheets, 134 parts.
  - **ERC: 0 violations, no waivers.** PWR_FLAGs are on 6 rails, each justified in
    `schematic-design.md` §8.
  - Exports in `out/`: netlist, BOM CSV, PDF, `erc.json`.
- **`test_kicad_netlist.py`** checks the exported netlist against every IC pin table
  (104 rows), the Morpho table (unlisted pins open), the reference list and the
  footprint column. 117 tests pass.
- **Doc updates:**
  - **S-3 closed:** C1 is 100 nF from VCAP to ANODE (SNOSD17G p5).
  - Added the missing U13 pin table.
  - The footprint column now names the chosen KiCad footprints: DRC0010J,
    DDF0008A, RNX0012C, DSG0008A, plus placeholders.
  - §8 lists every connection the doc had not spelled out (marked ASSUMPTION).

**Next**
- Hand tidy in KiCad (§8 list: wires for the power path and gate loops, decoupling next
  to its IC, power symbols). After that, the `.kicad_sch` files become the source: stop
  running `build.py`, and keep the netlist test.
- S-10: land patterns, plus the R10 Kelvin footprint.
- S-2: also check the ISC060N06NM6 pin-out, which is assumed as 1–3 S, 4 G, 5 D. The
  LM74700 limits GATE–ANODE to 15 V (SNOSD17G p5).
- S-6, S-11, S-12, S-19, S-20 are unchanged.

**Open questions for you**
- §8 assumptions to confirm:
  - U13 is on +3V3A;
  - R30 hangs on +3V3A;
  - R32 pulls up to +3V3.

## 2026-12-08 — D-26: external ADC reference fitted (done)

**What changed**
- **D-26:** R46 is fitted, so VREF+ = REF35250 = 2.5 V through CN10-7. The D.6 budget
  now gives 17 / 30 mV at 5 V and 31 / 60 mV at 20 V, and `d6_budget()` follows
  `adc_ref_external`. The ADC dividers must be 10 ppm/°C parts.
- **Sequencing fix:** VREF+ may exceed VDDA by at most 0.4 V (DS12288 Table 14, p82).
  U14's spare gate now drives REF_EN = Nucleo 3V3 (CN7-16, R48 10 k / R49 100 k) ·
  +3V3, so the REF is off whenever the Nucleo is unpowered.
- **NTCs:** now supplied from VREF_TH, so they are ratiometric and never clip.
- **ADC clip points at 2.5 V (`adc_ranges()`):**
  - ISNS: +6.71 A / −3.29 A. The 6.65 A peak reads 2.48 V, and −1 A reads 0.57 V. With
    the shunt +1.45 % it clips at 6.62 A; accepted, because the OCP is analog.
  - VOUT_SNS 25.2 V, VOUT_OVP 27.5 V, VIN_SNS 42.5 V.
- **VREF+ load (`vref_drive()`):** 3.95 mA worst case. That breaks down as 0.10 mA
  dividers, 0.28 mA from the 2 ADCs (Table 66 p139), 2.87 mA from the 3 DAC channels
  (Table 76 p159), and 0.71 mA from the NTCs. It is under the 10 mA rating and the 5 mA
  dropout point. The node has 2.1 µF (C53 + 100 nF + 1 µF per DS12288 Fig. 16 p81),
  inside 0.1–10 µF. The 237 ppm of load regulation is in the trip stack: 6.13 A worst,
  `trip_tol` still 2.1 %.
- **Closed:** S-7 (ISNS is now ratiometric) and S-8.
- **Sources:** the TDK product page and the Panasonic FR-A catalog (ABA0000C1259) now
  replace the mirror / dtsheet citations. The Panasonic model-page values (10 × 25 mm,
  1.5 A, 33 mΩ) are marked UNVERIFIED.
- 113 tests pass, and the report was regenerated. D.6 finding 4 is new. The report was
  built twice, because finding 3 would otherwise have mislabelled the external result.

**Next:** KiCad entry (S-10). On the Nucleo, S-20: remove JP8, check the MB1367
schematic for other VREF+ parts and capacitance, then measure 2.500 V at CN10-7. S-19
is still open (TDK DC-bias graph, FR-A p5 row).

## 2026-12-08 — Phase 2b follow-up: S-16, S-17, S-18 (done)

**What changed**
- **D-24 (S-16):** R11 is now 90.9 kΩ, with R12 = 10 kΩ (ratio 0.0991).
  - 22 V reads 2.18 V and 24 V reads 2.38 V, so the reading fits under any VREF+ ≥ 2.5 V.
  - `voltage_loop()` now carries the ratio explicitly. The sense pole is 17.5 kHz.
  - PM / GM: 59.9° / 12.2 dB at 12 V 5 Ω, 58.2° / 12.2 dB at 20 V no load, and
    97.7° / 13.4 dB at 1 V 0.25 Ω. Each is within 0.4° / 0.1 dB of before.
  - The output LSB is now 8.13 mV at 3.3 V, 7.39 mV at 3.0 V and 6.16 mV at 2.5 V
    (was 5.32 / 4.83 / 4.03).
  - D.6 still passes with the external reference (C-7). With the internal reference it
    now also misses at 5 V, by 0.4 mV.
  - The U9 OVP has its own divider, so it is unchanged.
- **D-25 (S-17):** C3–C8 and C40/C41 are now the TDK C3225X7S2A475K200AB (100 V).
  - C2 is now the EEU-FR1J221L (63 V): the FR-A sheet gives no surge rating, and a copy
    is in `docs/datasheets/panasonic-fr-a.pdf`.
  - The D.7 Middlebrook margin is 26.5 dB, and 26.0 dB with the ceramics at half the
    assumed capacitance, so no capacitors were added.
- **S-18 closed:** OPA320 into 1 nF through 100 Ω is stable (SBOS513F p19 §7.3.8), so R47
  stays 100 Ω.
- 110 tests pass. The report was regenerated; the notebook was not.
- Note: Appendix A of the report still reproduces the spec's 56 k / 10 k (`spec_rev11`).
  The Rev A value lives in `primary_parts()`.

**Next:** KiCad entry and footprints (S-10). Before layout, S-19: read the TDK 100 V
DC-bias graph and the FR-A p5 row (size, ESR, ripple) visually; the PDF renderer was
missing here.

## 2026-12-08 — Phase 2b: schematic-gate review (done)

**What changed** (`schematic-design.md` and its review header; D-20 to D-23)
- **S-15 closed:** C_ADC is 5 pF typ, the only value given (DS12288 Rev 6 Table 66,
  p139). No R_ADC is given; Table 67 (p141) gives R_AIN max per sampling time, which
  `adc_min_cycles()` now uses. The PDF is in `docs/datasheets/stm32g474re.pdf`
  (gitignored).
- **S-14 closed → D-20:** U13 OPA320 buffers VOUT_SNS, with R47/C55 100 Ω / 1 nF at the
  pin. Sample it for ≥ 24.5 cycles: the error falls from 35 LSB to 0.4 LSB, and the
  18.5 kHz sense pole is unchanged (`vout_adc()`).
- **Reference → D-21:** switched to the REF35250 (2.5 V). The dividers are now
  28.0 k / 13.7 k (0.821 V) and 4.99 k / 64.9 k (2.322 V), so I_trip is 6.00 A (6.12 A
  worst) and the D.2 peak is still 6.65 A. Headroom goes from 65 mV to 565 mV, which is
  above the REF35 p5 test condition (VIN = VREF + 0.5 V). Line regulation is now in
  `thr_src_tol()`.
- **Review fixes:**
  - **D-22:** R27 is 10 k and C32 1 µF. The 100 k pull-up against the UCC27282's
    250 kΩ EN pull-down gave POR_N only 1.8–2.3 V, below 2.0 V.
  - **D-23:** U14 (SN74LVC2G08) makes EN_PWM = Q̅ · PRE_N, so a stuck-low LATCH_CLR_N
    can no longer enable HI/LI during a fault (S-4 closed). D.2 is now 0.490 µs.
  - **S-13 closed:** TPS62162 EN abs-max is VIN + 0.3 V.
  - Firmware ADC sampling rules are in §6.
- 104 tests pass; the report and the notebook were regenerated.

**Next:** KiCad entry from `schematic-design.md`, footprints (S-10). Before layout:
- S-17: read the C2/C3–C8/C40–41 surge ratings (VIN reaches 53.3 V at the clamp);
- S-18: OPA320 capacitive load through 100 Ω.

**Open questions for you**
- S-16: VOUT_SNS reads 3.18 V at 21 V, so it clips with any VREF+ below 3.3 V
  (including the R46 option). Rescale R11/R12 now (ratio ≤ 0.119, which changes the
  loop's feedback gain) or wait for the D-11 VREF+ measurement?
- S-17: if the surge ratings are not found, go to 63 V electrolytic / 100 V ceramics?

## 2026-12-08 — D-19: REF35300 sources the OCP thresholds (done)

**What changed**
- U12 REF35300 is now fitted. It feeds both threshold dividers (D-19):
  - VTRIP: 18.7 k / 64.9 k, giving 2.329 V;
  - CSA_REF: 30.9 k / 11.8 k, giving 0.829 V;
  - so I_trip = 6.00 A.
- Datasheet checks (SNAS809C p4–6): 106 µA load against 10 mA allowed; C53 = 1 µF,
  inside the 0.1–10 µF stable range; C52 = 100 nF input capacitor; 65 mV headroom on
  +3V3A at its minimum.
- `primary_parts()` now derives `trip_tol` from `trip_tolerance_stack()`: 2.1 %, with
  the reference contributing 0.11 % and the shunt 1.45 %. The D.2 peak is 6.65 A,
  down from 6.88 A under D-18. The report was regenerated, and 101 tests pass.
- `v_ref_csa` in `primary_parts()` is the actual 0.829 V. R46 (U12 → Nucleo VREF+)
  stays DNP.

**Next (Phase 2b), first:**
1. **S-14:** VOUT_SNS ADC loading. 8.6 kΩ with 1 nF, sampled at 200 kHz, can give up
   to 35 LSB (≈ 0.17 V at the output) if the ADC is shared. Choose a dedicated ADC, a
   bigger C, or a buffer.
2. **S-15:** read the STM32G474 ADC sample-capacitor value (5 pF assumed) and internal
   R in DS12288, then rerun `adc_source()` for VIN_SNS (22 nF) and VOUT_SNS.

Then do the KiCad entry and the remaining open items in `schematic-design.md` §7.

## 2026-12-08 — Phase 2a follow-up: S-1, S-6 and the three checks (done)

**What changed**
- **S-1 → D-16:** D1 is now the bidirectional SMBJ33CA, in the same position. The clamp
  is 53.3 V at 11.3 A, the same row as the SMBJ33A (Bourns REV 09/20 p2). A reversed
  input no longer blows F1.
- **S-6 → D-17:** U10 is now the LMR36015FSCQRNXRQ1 (Q1, 2.1 MHz = 10.5 × 200 kHz,
  ±4 % spread, FPWM), with L2 = 6.8 µH.
  - The non-Q1 part has only 400 kHz / 1 MHz and no SYNC pin, so syncing it is
    impossible.
  - On-time at 53.3 V in is 92 ns, above the 83 ns max (an 11 % margin).
  - V_FB 1.0 V is now verified.
- **(a) VIN_SNS:**
  - The source impedance was the 9.4 kΩ Thevenin, not 170 kΩ.
  - The divider is now 16 k / 1 k (941 Ω) with a 22 nF reservoir: ≤ 0.93 LSB kick,
    0.19 LSB loading at ≤ 5 kHz.
  - 53.3 V maps to 3.14 V: clipped by a 3.0 V VREF+, but the pin is safe.
- **(b) POR on a slow ramp:** the latch holds at any ramp rate, because the TPS62162 PG
  holds POR_N low (and it is high-Z only when the rail itself is off). The RC alone
  would hold only for ramps faster than 26.6 ms.
- **(c) Trip tolerance:** the 6.70 A peak did **not** hold.
  - The worst trip is 6.35 A (+6.1 %), dominated by the +4 % rail, since both
    threshold dividers hang on +3V3.
  - `trip_tol` is now 6 % (D-18), giving a D.2 peak of 6.88 A (< 8 A).
  - Feeding the dividers from the REF35300 would give 6.11 A (S-7).
- New calculations: `trip_tolerance_stack`, `adc_source` / `vin_adc`,
  `por_rc_only_max_ramp`, `harmonic_clearance`, plus the `aux12` on-time, all with tests
  (100 pass). The report was regenerated: D.2 now reads 6.88 A.

**Next (Phase 2b):** KiCad entry. Decide **S-14 first**: VOUT_SNS (8.6 kΩ, 1 nF,
sampled at 200 kHz) can be off by up to 35 LSB, ≈ 0.17 V at the output, if its ADC is
shared. The options are a dedicated ADC, a bigger C, or a buffer.

**Open questions for you**
- S-7: derive VTRIP / CSA_REF from the REF35300 (fit it, not DNP) to tighten the trip
  to 6.11 A?
- S-14: dedicated ADC for VOUT_SNS, or change the divider network?

## 2026-12-08 — Phase 2a: Rev A schematic design (done)

**What changed**
- `docs/schematic-design.md`: every Rev A block (input protection, half-bridge + driver +
  HI/LI gating, current sense + OCP latch, OVP / input-OV, aux supplies + NTCs, Nucleo
  connector), with component, value and footprint for each, and a pin-to-net table per IC
  citing the datasheet pin page.
- `calculations/syncbuck/schematic.py` and `tests/test_schematic.py`: VTRIP (10 k / 23.7 k
  → 5.98 A), CSA REF 0.825 V, blanking 150 Ω / 1 nF, ISNS RC, 22 V OVP (100 k / 10 k,
  13 k / 20 k), VIN_SNS 160 k / 10 k, bootstrap margin, snubber R, POR delay, 12 V aux
  divider and ripple. The chosen values are new `Design` fields in `params.py`.
- `primary_parts()` D.2 chain: added the fault-OR gate (5 ns), now 0.491 µs and still
  6.70 A. The report was regenerated.
- Decisions D-14 (fault OR via a second LVC2G08, latch powers up set) and D-15
  (TPS62162 fixed 3.3 V).
- `parts-shortlist.md` §12 records the part, package and pin page of each datasheet.
  The PDFs are in `docs/datasheets/` (gitignored; download again from ti.com
  `lit/ds/symlink/<part>.pdf`).

**Next (Phase 2b)**
- Enter the schematic in KiCad from `schematic-design.md`; build footprints (S-10).
- Close the open items S-1 to S-13 in `schematic-design.md` §7. Priority: S-1
  (TVS/reverse polarity), S-3 (VCAP), S-6 (aux passives from the datasheet tables).

**Open questions for you**
- S-1: accept that a reversed input blows the fuse, or move the TVS / use SMBJ33CA?
- S-6: the LMR36015 at 400 kHz sits on the 2nd harmonic of 200 kHz. Switch to 1 MHz, or
  synchronise?
- Note: the Read tool could not render PDF pages here (no pdftoppm), so pin tables come
  from the extracted text of the cited pages. Spot-check the overbars on LVC1G74 pins 3, 6
  and 7.

## 2026-12-12 - Phase 3b: placement (done, no routing)

**What changed**
- Parts: J1/J2 = Phoenix 1711725; L2 = Coilcraft XAL4030-682MEC (the earlier "XAL4040" was
  wrong: it starts at 8.2 uH); L3 = XAL4020-222MEC; R10/R53 = CSS2H-2512K-5L00F on the
  Bourns Kelvin land. New footprints in `footprints.py` (pages in `parts-shortlist.md`).
  Schematic fields, `design.py`, doc table, netlist and BOM updated; ERC 0.
- `board.py` places the board per `layout-plan.md` section 3 and tidies the silkscreen.
  Result and measured distances: `layout-plan.md` section 8. DRC 0 errors, 330 unconnected.
- Render: `docs/figures/board-top.png`.

**Open (UNVERIFIED)**
- **C15/C16 has no datasheet.** `c15-polymer-220u35v.pdf` is Rubycon THV (ESR 0.2 ohm), not
  the KEMET A785MW227M1HLAS015 named for it. Stock 10 x 10.5 footprint kept.
- CSS2H-2512K-5L00F is "available upon request" (data sheet p1): confirm stock.
- J1/J2 wire-entry side is read from the side view; check before ordering.
- Hot loop is about 17 x 10 mm against a 15 x 10 mm target.
- Earlier opens unchanged (VREF+ before first power-up, C63 MPN, fab rules, S-20).

**Next:** add the KEMET datasheet and close S-11, review the placement, then route.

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
