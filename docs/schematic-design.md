# SyncBuck-80 Rev A power board — schematic design (Phase 2a)

This is the input for drawing the Rev A schematic in KiCad. For each block it lists every
component with value and footprint, and for each IC a pin-to-net table read from its
datasheet's *Pin Configuration and Functions* page.

**Where the numbers come from.** Component values that are not a part's own rating come
from `calculations/syncbuck/schematic.py`, using `primary_parts()` from
`calculations/syncbuck/params.py`. `calculations/tests/test_schematic.py` checks them
against their targets. To change a value, change the `Design` field, rerun the tests,
then update this file.

**Phase 2b schematic-gate review (2026-12-08).** Power tree, ratings, fault states, pin
mapping and HI/LI fail-safe polarity were reviewed against this page. Changes: D-20
(VOUT_SNS buffer U13), D-21 (REF35250), D-22 (POR_N pull-up 10 k) and D-23 (EN gate
U14), then D-24 (VOUT_SNS rescale), D-25 (VIN capacitor ratings) and D-27 (NTC isolation RC). The findings and the checks
and the items still open are in §7.

**Markings**

* **UNVERIFIED**: not checked against a datasheet. Check before layout.
* **ASSUMPTION**: our own engineering choice, not from a datasheet.
* **DNP**: footprint only, do not populate.

**Pin pages.** The text of each pin page was extracted with pypdf, because the PDF
renderer was not available. The datasheet PDFs are in `docs/datasheets/` (gitignored).
Their part, package and page are recorded in `parts-shortlist.md` §12.

**Footprints** use KiCad library names. IC land patterns (exposed-pad size, pitch) were
**not** checked against the datasheets' mechanical pages. That check is open item S-10.

---

## 0. Nets and rails

| Net | Meaning |
|---|---|
| VIN_CONN | Input connector + |
| VIN_FUSED | After F1; TVS and ideal-diode FET Q3 source (LM74800 A) |
| VIN_CD | Q3 / Q4 common drain (LM74800 C, VS, VSNS; UVLO ladder top) (D-33) |
| VIN_RP | Q4 source (LM74800 OUT), before the input shunt R53 (D-30, D-33) |
| Q3_GATE / Q4_GATE | LM74800 DGATE / HGATE (R59 + C63 dV/dt on Q4_GATE) |
| C63_R | R59 / C63 junction (D-34) |
| U10_EN | U10 enable, R60 / R61 from VIN (D-34) |
| LM_VCAP, LM_SW, LM_OV, LM_EN | LM74800 CAP, SW, OV, EN/UVLO nodes (D-33) |
| VIN | After R53; power-stage input, 22–28 V |
| ISNS_IN_P / ISNS_IN_N | U15 sense lines, tied to VIN_RP / VIN only at R53's pads by NT4 / NT5 (D-30) |
| ISNS_IN_RAW / ISNS_IN | U15 OUT / ADC-side RC (D-30) |
| SW | Half-bridge switch node |
| HB | Bootstrap supply (UCC27282 HB) |
| L_SH | Inductor → shunt node (power path) |
| ISNS_P / ISNS_N | U4 sense lines, tied to L_SH / VOUT only at R10's pads by NT1 / NT2 (D-29) |
| VOUT_KS | VOUT sense line to R11, tied to VOUT only at the J2 post by NT3 (D-29) |
| VOUT | Output, 1–20 V (INA296 IN− Kelvin at the shunt) |
| +12V | Gate-driver supply (LMR36015) |
| +3V3 | Logic rail (TPS62162) |
| +3V3A | +3V3 through a ferrite bead: CSA, REF buffer, comparators |
| GND | Single ground plane (power and signal). AGND to the Nucleo goes to CN10-32. |
| PWM_H_IN / PWM_L_IN | From the Nucleo, after the 33 Ω series resistors |
| LATCH_QN | Latch Q̅ (U8 pin 3) → U14 1A |
| EN_PWM | U14 1Y = Q̅ · PRE_N: high = run, low = fault or preset (gates HI/LI, D-23) |
| FAULT | Latch Q: high = fault → HRTIM FLT1, FAULT LED |
| OCP_N, OVP_N | Active-low comparator outputs |
| POR_N | Power-on preset, active low (TPS62162 PG + RC) |
| NUC_3V3_SNS | Nucleo 3V3 (CN7-16) through R48, sense only (D-26) |
| REF_EN | U14 2Y → U12 EN: reference on only while the Nucleo is powered (D-26) |
| PRE_N | Fault OR → latch P̅R̅E̅ |
| LATCH_CLR_N | From the Nucleo; latch C̅L̅R̅, pulled up |
| VREF_TH | 2.500 V REF35250 output: feeds the CSA_REF, VTRIP and OVP_THR dividers (D-19, D-21, D-28) |
| CSA_REF | 0.821 V REF-buffer output |
| VTRIP | 2.322 V OCP threshold |
| ISNS_RAW / ISNS / ISNS_BLK | INA296 OUT / ADC-side RC / blanking RC to the comparator |
| VOUT_SNS_F | VOUT divider tap after R13/C21, U13 input |
| VOUT_SNS | U13 output via R47, C55 at the ADC pin (D-20) |
| VOUT_OVP, VIN_SNS, OVP_THR | Divider taps |
| NTC_HS, NTC_LS, NTC_L | NTC divider taps |
| NTC_TOP_HS, NTC_TOP_LS, NTC_TOP_L | NTC divider tops: VREF_TH through R50–R52, C57–C59 to GND (D-27) |

### Fault-logic polarity (all from the pin tables below)

* **TLV3201 (OCP).** IN+ = VTRIP and IN− = ISNS_BLK, so OUT is high in normal operation
  and goes **low** on overcurrent (OCP_N).
* **LMV7235 (fixed OVP).** Open drain. IN+ = OVP_THR (2.0 V) and IN− = VOUT_OVP, so the
  output is released in normal operation and pulls OVP_N **low** above 22 V.
* **Fault OR.** U7 is an SN74LVC2G08: an AND of active-low signals is an OR of the
  faults.
  * Gate 1 = OVP_N · POR_N (the slow faults).
  * Gate 2 = OCP_N · (gate 1), which drives PRE_N. OCP crosses only **one** gate
    (4.7 ns), and that gate is now in the D.2 chain (`primary_parts()`).
* **SN74LVC1G74 latch.** P̅R̅E̅ low → Q = 1 (FAULT) and Q̅ = 0 (LATCH_QN low). CLK and D
  are tied to GND, so only P̅R̅E̅ and C̅L̅R̅ act.
* **EN gate (U14, D-23).** EN_PWM = LATCH_QN · PRE_N. A fault pulls EN_PWM low through
  one gate (4.7 ns), whatever the latch does; the latch only *holds* it low afterwards.
  This closes S-4: with P̅R̅E̅ = C̅L̅R̅ = 0 the '74 drives Q̅ high, but PRE_N is low, so
  EN_PWM stays low. A LATCH_CLR_N stuck low can no longer enable the bridge during a
  fault; it only re-arms the latch once every fault input has cleared.
* **SN74LVC2G08 gating (U3).** HI = PWM_H_IN · EN_PWM and LI = PWM_L_IN · EN_PWM.
  The UCC27282 also has input interlock (SNVSAQ5B p1): HI = LI = 1 turns both outputs off.
* **Power-up.** POR_N stays low for the TPS62162 power-good time plus 10.8 ms, so the
  latch powers up **set**. Firmware must pulse LATCH_CLR_N to arm it.
* **POR_N high level (D-22).** POR_N also drives the UCC27282 EN pin, which has a 250 kΩ
  typ internal pull-down with no min given (SNVSAQ5B p5). R27 (10 kΩ) and R_EN form a
  divider: POR_N high is 3.06 V at the −3.5 % rail (2.95 V if R_EN were half its typ
  value), against 2.0 V for both the EN threshold (p5) and the LVC V_IH (SCES198N p5).
  The old 100 kΩ pull-up gave 2.28 V, or 1.77 V with R_EN at half: that fails both
  thresholds (`por_node()`).
* **Slow 3.3 V ramp.** POR_N holds whatever the ramp rate, because the TPS62162 PG
  holds it, not the RC:
  * PG pulls low while V_FB is below V_TH_PG. That threshold is 92 / 95 / 98 % of VOUT
    rising, and V_OL is 0.3 V max at 2 mA (SLVSAM2E p6, p10).
  * When the TPS62162 is off (EN, UVLO, thermal), PG is high-Z (p10). R27 then pulls
    up to +3V3, which is the same regulator's dead output, so POR_N stays low.
  * The RC adds its 10.8 ms only after PG releases.
  * The RC alone would hold P̅R̅E̅ only for ramps faster than 28.1 ms
    (`por_rc_only_max_ramp()`), so the PG connection is essential: do not replace it
    with a plain pull-up.

---

## 1. Input protection

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| J1 | Input connector | 2-pin, ≥ 10 A | Phoenix Contact 1711725, MKDS 3/ 2-5,08 (24 A, 400 V) | SyncBuck80:Phoenix_MKDS3-2-5.08 (data sheet p4-p6; pad 2.6 mm is a choice; wire-entry side UNVERIFIED) | — |
| F1 | Fuse, very quick acting | 6.3 A, 63 V DC, 50 A breaking, I²t 0.516 A²s | Vishay MFU1206FF06300P500 | SyncBuck80:Fuse_Vishay_MFU1206 (MFU p3: G 1.5, Y 1.15, X 1.75, Z 3.8 mm) | D-34; MFU doc 28747 p1, p5, p6; continuous 0.7 × I_R = 4.41 A ≥ 3.73 A |
| D1 | TVS, **bidirectional** | SMBJ33CA: V_WM 33 V, V_BR 36.7 / 40.6 V, V_C 53.3 V @ 11.3 A | Bourns SMBJ33CA | Diode_SMD:D_SMB (no polarity band) | Bourns SMBJ REV 09/20 p2; D-16 |
| U1 | Ideal-diode + load-disconnect controller (back-to-back FETs, inrush, OV, UVLO) | LM74800-Q1 | TI LM74800QDRRRQ1 (DRR WSON-12) | SyncBuck80:TI_DRR0012E_WSON-12_3x3mm_P0.5mm_EP1.3x2.5mm (SNOSD95C p44 land, p45 stencil 82 %; EP = RTN, floating, no vias, p3) | D-33; shortlist §9 |
| Q3 | Ideal-diode FET (DGATE), source at VIN_FUSED | 60 V, 6.0 mΩ max | Infineon ISC060N06NM6 (V_GS ±20 V p3; pins 1–3 S, 4 G, 5–8 D p1) | SyncBuck80:Infineon_PG-TDSON-8_ISC060N06NM6 (DS Rev 2.1 p12 Fig. 2) | `r_revpol` = 5 mΩ in the loss model |
| Q4 | Load-disconnect FET (HGATE), drain at VIN_CD, source at VIN_RP | 100 V, 4.8 mΩ max, linear-mode SOA | Nexperia PSMN4R8-100YSE (25 Jun 2021): 1-3 S, 4 G, mb D (p2) | SyncBuck80:Nexperia_LFPAK56E_SOT1023 (data sheet p11 Fig. 20) | D-35; carries the inrush: SOA margin 6.4× at T_C = 75 °C, 32.5 V start, 3× required (`q4_start_soa()`, `q4_soa_sweep()`; p4 Fig. 3 DC line, p3 Fig. 1 derating) |
| C1 | LM74800 charge pump, CAP to VS | 220 nF 25 V X7R | — | Capacitor_SMD:C_0603_1608Metric | SNOSD95C p4 (CAP to VS ≤ 15 V; ≥ 0.1 µF) and p23 (≥ 10 × (C_iss,Q3 + C_iss,Q4)); C_iss max 1.0 nF (Q3, Rev 2.1 p5) + 8.29 nF (Q4, p6) → ≥ 93 nF |
| C62 | LM74800 VS decoupling, VS to GND | 100 nF 100 V X7R | — | Capacitor_SMD:C_0805_2012Metric | SNOSD95C p3 (100 nF VS to GND); 100 V for the 53.3 V clamp |
| C63 | Inrush dV/dt, R59 to GND | 100 nF 100 V C0G ±5 % | TDK C3225C0G2A104J230AA (**UNVERIFIED**: maker page not readable here) | Capacitor_SMD:C_1210_3225Metric | D-35. SNOSD95C Eq. 2 p16: 550 V/s typ; worst-case inrush 0.49 A with C63 at −50 %; ramp ≤ 88 ms. C0G: no DC-bias loss (class 1), so the −50 % is margin; GND end **ASSUMPTION** (Fig. 9-3 is a drawing) |
| R59 | In series with C63, from Q4_GATE | 1 kΩ 1 % | — | Resistor_SMD:R_0603_1608Metric | SNOSD95C p16: improves turn-off; ≤ 50 mA from C63 (35.8 V + 14.5 V gate) against the 168 mA min HGATE sink (p6) |
| C64 | LM74800 A pin to GND, on VIN_FUSED | 100 nF 100 V X7R | — | Capacitor_SMD:C_0805_2012Metric | D-35: SNOSD95C p4 asks ≥ 0.1 µF from A to GND; 100 V for the 53.3 V clamp |
| R55, R56 | OV ladder SW → OV → GND | 100 kΩ / 3.74 kΩ 1 % | — | Resistor_SMD:R_0603_1608Metric | V(OVR) 1.231 V (1.195–1.267, p5): cut-off 34.1 V (32.5–35.8 V), recovery 31.3 V (typ); SW taps VSNS = VIN_CD (D-34) |
| R57, R58 | UVLO ladder VIN_CD → EN/UVLO → GND | 100 kΩ / 6.34 kΩ 1 % | — | Resistor_SMD:R_0603_1608Metric | V(UVLOR) 1.231 V, V(UVLOF) 1.132 V (p5): on 20.6 V (19.7–21.7 V), off 19.0 V |
| R53 | Input-current shunt, Q3 drain → VIN, upstream of every VIN capacitor | 5 mΩ 2.5 W | Isabellenhütte BVT-I-R005-1.0 (D-39) | SyncBuck80:R_2512_6332Metric_Kelvin (Bourns CSS2H land = BVT land, r10-isa-bvt.pdf p2; sense strips join the pads, net tie at the strip tips) | D-30; same part as R10 |
| NT4, NT5 | Kelvin net ties at R53's pads: VIN_RP → ISNS_IN_P, VIN → ISNS_IN_N | net tie | — | NetTie:NetTie-2_SMD_Pad0.5mm | D-30, as D-29 |
| C2 | Input bulk | 220 µF **63 V** electrolytic | Panasonic EEU-FR1J221L (Panasonic FR-A catalog ABA0000C1259 (industrial.panasonic.com/cdbs/www-data/pdf/RDF0000/ABA0000C1259.pdf); model page lists 10 × 25 mm, S-19) | Capacitor_THT:CP_Radial_D10.0mm_P5.00mm (pitch **UNVERIFIED**, S-19) | D-06, D-25: FR-A gives no surge rating (p1), so rated ≥ the 53.3 V clamp |
| R1 | Bulk damping R_d | 0 Ω (option ≈ 0.1 Ω) | — | Resistor_SMD:R_2512_6332Metric | D-06 |
| C3–C8 | Input ceramics | 6 × 4.7 µF **100 V** X7S | TDK C3225X7S2A475K200AB | Capacitor_SMD:C_1210_3225Metric | D-25; `n_cin_cer`, `cin_cer` (derating **ASSUMPTION**: as the 50 V model, S-19) |

C3–C8 sit at the half-bridge drain/PGND (spec §6.2 loop) and are listed here because
they sit on VIN. They are drawn on the `power_stage` sheet beside Q1/Q2: place them
directly against Q1 drain and Q2 source, with minimum loop area.

**U1 LM74800-Q1, DRR WSON-12.** Source: SNOSD95C Table 6-1, p3 (common-drain topology, §10.2 p19).

| Pin | Name | Net |
|---|---|---|
| 1 | DGATE | Q3_GATE |
| 2 | A | VIN_FUSED (Q3 source) |
| 3 | VSNS | VIN_CD (switch input; SW is the ladder top) |
| 4 | SW | LM_SW: R55 top |
| 5 | OV | LM_OV: R55 / R56 |
| 6 | EN/UVLO | LM_EN: R57 / R58 |
| 7 | GND | GND |
| 8 | HGATE | Q4_GATE (R59, C63) |
| 9 | OUT | VIN_RP (Q4 source; ahead of R53, so the shunt drop is outside the ideal-diode regulation) |
| 10 | VS | VIN_CD (common drain), C62 to GND |
| 11 | CAP | LM_VCAP: C1, other end to VS |
| 12 | C | VIN_CD (Q3 drain) |
| 13 | RTN (EP) | not connected: "leave exposed pad floating" (p3) |

## 2. Half-bridge, gate driver, HI/LI gating

### 2.1 Power stage

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| Q1 | High-side FET | 60 V, 6.0 mΩ max | Infineon ISC060N06NM6 | SyncBuck80:Infineon_PG-TDSON-8_ISC060N06NM6 (DS Rev 2.1 p12; 80 V fallback BSC072N08NS5 shares the class) | D-05 |
| Q2 | Low-side FET | same | ISC060N06NM6 | SyncBuck80:Infineon_PG-TDSON-8_ISC060N06NM6 | D-05 |
| L1 | Inductor | 33 µH ±20 %, Isat 16.7 A | Coilcraft XAL1510-333 | XAL1510 (15×15 mm), from Coilcraft | `L`, `isat` |
| R10 | Shunt | 5 mΩ 2.5 W | Isabellenhütte BVT-I-R005-1.0 (D-39; CSS2H out of stock) | SyncBuck80:R_2512_6332Metric_Kelvin (as R53) | D-12 |
| C15, C16 | Output polymer | 2 × 220 µF 35 V, 23 mΩ, 3.0 A rms at 125 °C | KEMET A785MN227M1VLAS023 (S-11 closed, H1): `c15-kemet-a785.pdf` p7; A785MW227M1HLAS015 is 50 V, 10 × 16.5 mm | SyncBuck80:KEMET_A785_MN_10x10.2 (land p11) | `cout_bulk`, `cout_bulk_esr` |
| C17–C20 | Output ceramics | 4 × 10 µF 50 V X7R | Murata GRM32ER71H106KA12L | Capacitor_SMD:C_1210_3225Metric | `cout_cer` |
| R9, C13 | SW-node RC snubber, **DNP** | 2.7 Ω (Z₀ = 2.64 Ω), 1.2 nF 100 V C0G | — | R_1206 / C_0805 | `snubber_r()`, `c_snubber`; `snubber_fitted = False` |
| J2 | Output connector | 2-pin, ≥ 10 A | Phoenix Contact 1711725, MKDS 3/ 2-5,08 (24 A, 400 V) | SyncBuck80:Phoenix_MKDS3-2-5.08 (data sheet p4-p6; pad 2.6 mm is a choice; wire-entry side UNVERIFIED) | — |
| NT1, NT2 | Kelvin net ties at R10's pads: L_SH → ISNS_P, VOUT → ISNS_N | net tie | — | NetTie:NetTie-2_SMD_Pad0.5mm | D-29 |
| NT3 | Kelvin net tie at the J2 output post: VOUT → VOUT_KS (R11 top) | net tie | — | NetTie:NetTie-2_SMD_Pad0.5mm | D-29 |
| R11, R12 | VOUT_SNS divider | 90.9 kΩ / 10 kΩ 0.1 % | — | R_0603 | D-24: ratio 0.0991; 22 V → 2.18 V, 24 V → 2.38 V (< 2.4 V for VDDA, 3.0 V or 2.5 V VREF+) |
| R13, C21 | VOUT_SNS_F filter | 100 Ω, 1 nF C0G | — | R_0603 / C_0603 | `r_filt`, `c_filt`; pole 17.5 kHz with the D-24 divider (sense pole in the loop model) |
| U13 | VOUT_SNS buffer, unity gain | OPA320 | TI OPA320AIDBV (DBV) | SOT-23-5 | D-20; same part as U5 |
| C54 | U13 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R47, C55 | ADC-pin RC after U13 | 100 Ω, 1 nF C0G | — | R_0402 / C_0402 | `vout_adc()`: pole 1.6 MHz; kick settles in 22.4 cycles |

The VOUT_SNS divider takes its Kelvin connection at the output posts (spec §7.2): NT3
at J2, then VOUT_KS to R11 (D-29).

**VOUT_SNS ADC loading** (S-14 → D-20, `vout_adc()`, DS12288 Rev 6 Tables 66–67
pp. 139–141):

* **As found.** The ADC sees 8.58 kΩ (56 k ∥ 10 k + 100 Ω) with 1 nF.
  * Table 67 needs ≥ 247.5 cycles at 8.58 kΩ: 4.33 µs per conversion out of the 5 µs
    control period.
  * With a shared sample capacitor the kick is 20 LSB and the average-current error
    35 LSB (21 mV at the pin, 0.14 V at the output).
* **Fix.** U13 (OPA320 follower) buffers VOUT_SNS_F, and R47 / C55 (100 Ω / 1 nF) sit
  at the pin.
  * The 20 LSB kick settles to ½ LSB in 22.4 cycles: sample VOUT_SNS for **24.5 cycles**
    (408 ns).
  * The average-current error drops to 0.41 LSB, because the op-amp supplies the charge.
  * The R47/C55 pole is at 1.6 MHz, 91× the 17.5 kHz sense pole, so the loop model is
    unchanged.
* **Not chosen.**
  * A dedicated ADC: PA0 reaches only ADC1/ADC2, which also carry ISNS, VOUT_OVP and
    NTC_L, and 247.5 cycles still fill 87 % of the period.
  * A larger C: 22 nF moves the sense pole to 0.8 kHz.
* The OPA320 offset (0.15 mV max, SBOS513F p7) is 0.25 LSB. The 1 nF load through
  100 Ω passes: SBOS513F p19 (§7.3.8) gives unity-gain stability up to ≈ 1 nF of pure
  capacitive load and suggests 10–20 Ω of series R beyond that; R47 = 100 Ω isolates it (S-18).

**U13 OPA320, DBV SOT-23-5 (D-20).** Source: SBOS513F Pin Functions, p4 (same pin-out as U5).

| Pin | Name | Net |
|---|---|---|
| 1 | OUT | U13_OUT → R47 → VOUT_SNS |
| 2 | V− | GND |
| 3 | +IN | VOUT_SNS_F (R13/C21 node) |
| 4 | −IN | U13_OUT (unity-gain follower) |
| 5 | V+ | +3V3A, C54 (**ASSUMPTION**: the supply was not stated; same rail as U5, Phase 2c) |

### 2.2 Gate driver

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| U2 | Half-bridge driver | UCC27282 | TI UCC27282DRCR (DRC, for EN) | Package_SON:Texas_DRC0010J (VSON-10 3×3 with EP; land pattern S-10) | D-03 |
| C9 | Bootstrap | 220 nF 25 V X7R | — | C_0603 | `c_bst`: C_min 6.7 nF → 33× margin; droop 0.09 V per cycle at D 0.94 |
| C10 | VDD decoupling | 2.2 µF 25 V X7R | — | C_0805 | `c_vdd_ratio`: 10 × C_BST (**ASSUMPTION**). p3 gives 1 µF typ, so 2.2 µF ≥ both. |
| C12 | EN filter | 1 nF | — | C_0603 | p3: "1 nF filter capacitor is recommended for high-noise systems" |
| R2, R4 | HO / LO turn-on resistors | 4.7 Ω | — | R_0603 | `rg_on`; ≤ 2.6 A gate current |
| R3, R5 | Turn-off resistors | 1 Ω, in series with D2 / D3 across R2 / R4 | — | R_0603 | `rg_off` |
| D2, D3 | Turn-off diodes | small Schottky, ≥ 30 V | **UNVERIFIED** (spec: "small Schottky") | SOD-323 | spec §4.6 |
| R6, R7 | Gate–source pull-downs | 10 kΩ | — | R_0603 | **ASSUMPTION**: gates held off when the driver is unpowered |

**U2 UCC27282, DRC VSON-10.** Source: SNVSAQ5B Table 5-1, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | VDD | +12V, C10 to VSS |
| 2 | NC | not connected |
| 3 | HB | HB, C9 to HS |
| 4 | HO | R2 → Q1 gate (R3 + D2 turn-off path) |
| 5 | HS | SW (Q1 source); C9 return |
| 6 | EN | POR_N, C12 to GND (driver enabled after power-up; internal 250 kΩ typ pull-down, SNVSAQ5B p5: see D-22) |
| 7 | HI | HI (U3 1Y) |
| 8 | LI | LI (U3 2Y) |
| 9 | VSS | GND (at the Q2 source / PGND) |
| 10 | LO | R4 → Q2 gate (R5 + D3) |
| EP | Thermal pad | GND (p3: connect to the IC ground plane) |

### 2.3 HI/LI gating and the PWM inputs

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| U3 | HI/LI AND gate | SN74LVC2G08 | TI SN74LVC2G08DCUR (DCU) | Package_SO:VSSOP-8_2.3x2mm_P0.5mm | D-03 |
| C22 | U3 decoupling | 100 nF X7R | — | C_0402 | **ASSUMPTION** |
| R14, R15 | PWM series resistors | 33 Ω | — | R_0402 | `nucleo-interface.md` §3 (22–47 Ω) |
| R16, R17 | PWM pull-downs at U3 inputs | 10 kΩ | — | R_0402 | **ASSUMPTION**: HI/LI low with the Nucleo absent or in reset |

**U3 SN74LVC2G08, DCU VSSOP-8.** Source: SCES198N Pin Functions, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | 1A | PWM_H_IN |
| 2 | 1B | EN_PWM |
| 3 | 2Y | LI |
| 4 | GND | GND |
| 5 | 2A | PWM_L_IN |
| 6 | 2B | EN_PWM |
| 7 | 1Y | HI |
| 8 | VCC | +3V3 |

## 3. Current sense, OCP comparator, fault latch

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| U4 | Current-sense amplifier | G = 50 V/V | TI INA296A3 (DDF) | Package_TO_SOT_SMD:Texas_DDF0008A_SOT-8_1.6x2.9mm_P0.65mm (DDF; land pattern S-10) | D-04 |
| C23 | U4 VS decoupling | 100 nF X7R | — | C_0402 | **ASSUMPTION** (p2/p3 give no value) |
| U5 | REF buffer | OPA320, unity gain | TI OPA320AIDBV (DBV) | SOT-23-5 | shortlist §7 |
| R18, R19 | CSA REF divider from VREF_TH | 28.0 kΩ / 13.7 kΩ 0.1 % (E96) | — | R_0603 | `csa_ref()` = 0.821 V (D.4 uses this value; D-21) |
| C24 | REF divider filter | 100 nF C0G/X7R | — | C_0603 | **ASSUMPTION** (τ = 0.92 ms) |
| C25 | U5 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R20, C26 | ISNS RC to ADC / COMP1 | 100 Ω, 220 pF C0G | — | R_0402 / C_0402 | `isns_tau()` = 22 ns ≤ 0.2 × τ_CSA (145 ns) |
| R21, C27 | Leading-edge blanking | 150 Ω, 1 nF C0G | — | R_0402 / C_0402 | `blanking_tau()` = 0.15 µs = D.2 chain value |
| U6 | OCP comparator | TLV3201 | TI TLV3201AIDBV (DBV) | SOT-23-5 | shortlist §6 |
| R22, R23 | VTRIP divider from VREF_TH | 4.99 kΩ / 64.9 kΩ 0.1 % (E96) | — | R_0603 | `ocp_threshold()`: VTRIP 2.322 V → I_trip 6.00 A (D-21) |
| C28 | VTRIP filter | 100 nF | — | C_0603 | **ASSUMPTION** |
| C29 | U6 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| U15 | Input-current-sense amplifier (D-30) | G = 50 V/V | TI INA296A3 (DDF) | Package_TO_SOT_SMD:Texas_DDF0008A_SOT-8_1.6x2.9mm_P0.65mm (DDF; land pattern S-10) | same part as U4 |
| C61 | U15 VS decoupling | 100 nF X7R | — | C_0402 | as C23 (**ASSUMPTION**) |
| R54, C60 | ISNS_IN RC to the ADC | 100 Ω, 220 pF C0G | — | R_0402 / C_0402 | `r_isns`, `c_isns` (as R20/C26) |
| U7 | Fault OR | SN74LVC2G08 | TI SN74LVC2G08DCUR | VSSOP-8 | resolves the shortlist §6 "Fault OR" item; tpd 4.7 ns (SCES198N) |
| C30 | U7 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| U8 | Fault latch | SN74LVC1G74 | TI SN74LVC1G74DCUR (DCU) | VSSOP-8 | D-03 |
| C31 | U8 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| U14 | EN gate (gate 1: EN_PWM = Q̅ · PRE_N) and REF_EN gate (gate 2, D-26) | SN74LVC2G08 | TI SN74LVC2G08DCUR | VSSOP-8 | D-23, D-26; same part as U3 and U7 |
| R48, R49 | NUC_3V3_SNS series / pull-down | 10 kΩ / 100 kΩ | — | R_0402 | D-26: U14 2A low with the Nucleo absent; LVC inputs tolerate 3.3 V at VCC = 0 (I_off, SCES198N p1) |
| C56 | U14 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R24 | LATCH_CLR_N pull-up | 10 kΩ | — | R_0402 | `r_pullup` |
| R25 | FAULT series to the connector | 33 Ω | — | R_0402 | `nucleo-interface.md` §3 |
| D4, R26 | FAULT LED (red) | LED + 1 kΩ (≈ 1.3 mA) | LED **UNVERIFIED** | LED_0603 / R_0402 | spec §11 indicators |
| R27, C32 | POR_N delay | 10 kΩ to +3V3 (PG pull-up), 1 µF X7R | — | R_0402 / C_0603 | D-22: `por_node()` high ≥ 3.06 V with R_EN; `por_delay()` = 10.8 ms to 0.65 × 3.3 V |

**D.2 with the Rev A chain** (`primary_parts()`, D-19):

* Total delay is 0.490 µs. The latch stage (5.9 ns) is replaced by the U14 gate (4.7 ns),
  which PRE_N drives directly (D-23).
* `trip_tol` is derived from the stack below: 2.1 %, rounded up from 2.10 %.
* The worst-case peak is **6.65 A**. That is below the 8 A requirement and the 16.7 A
  Isat.
* For comparison: 6.88 A when the thresholds came from +3V3 (D-18), and 6.70 A with the
  spec's assumed 3 %.

**OCP trip tolerance stack** (`trip_tolerance_stack()`, worst case high, nominal 6.00 A):

| Contribution | Value | Source |
|---|---|---|
| Shunt: tolerance + TC × 60 °C rise | +1.45 % | 1 % (**UNVERIFIED**, "F" suffix), 75 ppm/°C (shortlist §4) |
| Offsets: TLV3201 4 mV + ½ × 1.2 mV hysteresis, OPA320 0.15 mV, INA296 10 µV × 50 | +0.35 % | SBOS561C p5, SBOS513F p7, SBOSA04D p5–6 |
| 0.1 % divider resistors | +0.10 % | — |
| REF35250: 0.05 % + 12 ppm/°C × 40 °C + 40 ppm long-term + 70 ppm hysteresis + 238 ppm load regulation (3.96 mA, D-28) + 52 ppm line regulation (120 ppm/V × 0.43 V from the p5 test point VREF + 0.5 V) | +0.14 % | SNAS809C p5 |
| INA296 gain error | +0.015 % | SBOSA04D |
| **Worst-case trip** | **6.13 A (+2.1 %)** | D.2 budgets 2.1 % on 6 A = 6.13 A |

**REF35250 loading** (`thr_src_load()`, SNAS809C p4–6):

| Check | Value | Limit |
|---|---|---|
| Output current, worst case (D-26 to D-28) | 3.96 mA: three dividers 0.20 mA, ADC1+ADC2 VREF+ 0.28 mA (2 × 140 µA at 4 Msps, DS12288 Table 66 p139), 3 DAC channels 2.87 mA (3 × 955 µA max, Table 76 p159), NTCs at 125 °C through R50–R52 0.62 mA | 10 mA (p4): 2.5× margin; below the 5 mA dropout test point |
| Turn-on current bound (D-27, D-28) | 9.24 mA: static load without NTCs 3.34 mA + 0.90 mA into the empty C24, C28, C34 + 3 × 2.5 V / 1.5 kΩ into the empty C57–C59 | 10 mA (p4) |
| Load regulation | 238 ppm at 3.96 mA (in the trip stack; ratiometric, so it shifts VTRIP, CSA_REF and the ADC together) | 60 ppm/mA max (p5) |
| Output capacitance | C53 1 µF here + 1.1 µF at the MCU VREF+ (100 nF + 1 µF, DS12288 Figure 16 p81) = 2.1 µF, plus whatever MB1367 fits on VREF+ (S-20) | 0.1–10 µF stable, ESR ≤ 0.4 Ω (p6) |
| Input headroom on +3V3A | 3.185 V min (TPS62162 −3.5 %, device only) − 2.5 V − 0.12 V dropout = 565 mV | > 0.5 V, so VIN ≥ VREF + 0.5 V, the p5 test condition of every accuracy spec (D-21) |

The divider filter capacitors C24 and C28 sit behind 4.6–9.2 kΩ (Thevenin), and C57–C59
behind 1.5 kΩ each, so the reference does not see them as output capacitance.

**U4 INA296A3, DDF SOT-23-8.** Source: SBOSA04D Table 5-1, pp. 2–3.

| Pin | Name | Net |
|---|---|---|
| 1 | IN− | ISNS_N (NT2 at R10, output-side pad, D-29) |
| 2 | GND | GND |
| 3 | REF2 | CSA_REF |
| 4 | NC | GND (p2: "Reserved. Connect to ground.") |
| 5 | OUT | ISNS_RAW → R20 (ISNS) and R21 (ISNS_BLK) |
| 6 | VS | +3V3A, C23 |
| 7 | REF1 | CSA_REF (REF1 = REF2 = 0.821 V sets the zero-current output) |
| 8 | IN+ | ISNS_P (NT1 at R10, inductor-side pad, D-29). The p2 rule is "bus-voltage side" for high-side use: current from L to VOUT reads positive. |

**U15 INA296A3 (input current, D-30), DDF SOT-23-8.** Source: SBOSA04D Table 5-1, pp. 2–3.

| Pin | Name | Net |
|---|---|---|
| 1 | IN− | ISNS_IN_N (NT5 at R53, VIN-side pad) |
| 2 | GND | GND |
| 3 | REF2 | CSA_REF |
| 4 | NC | GND |
| 5 | OUT | ISNS_IN_RAW → R54 (ISNS_IN) |
| 6 | VS | +3V3A, C61 |
| 7 | REF1 | CSA_REF |
| 8 | IN+ | ISNS_IN_P (NT4 at R53, Q3-side pad): input current reads positive |

**Input current** (`iin_sense()`): ISNS_IN = 0.821 V + 0.25 V/A × I_in. Full load (80 W out)
draws 3.73 A at 22 V (1.75 V) and 2.95 A at 28 V (1.56 V). CSA_REF now drives U4 and U15
from U5 (low-impedance source, SBOSA04D p19). The REF35250 load is unchanged. The REF-pin
current is not in the electrical table (**UNVERIFIED**).

**U5 OPA320, DBV SOT-23-5.** Source: SBOS513F Pin Functions, p4.

| Pin | Name | Net |
|---|---|---|
| 1 | OUT | CSA_REF |
| 2 | V− | GND |
| 3 | +IN | R18/R19 tap, C24 |
| 4 | −IN | CSA_REF (unity-gain follower) |
| 5 | V+ | +3V3A, C25 |

**U6 TLV3201, DBV SOT-23-5.** Source: SBOS561C Pin Functions, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | OUT | OCP_N |
| 2 | GND | GND |
| 3 | IN+ | VTRIP |
| 4 | IN− | ISNS_BLK (R21/C27 node) |
| 5 | VCC | +3V3A, C29 |

**U7 SN74LVC2G08 (fault OR), DCU.** Source: SCES198N p3.

| Pin | Name | Net |
|---|---|---|
| 1 | 1A | OVP_N |
| 2 | 1B | POR_N |
| 3 | 2Y | PRE_N |
| 4 | GND | GND |
| 5 | 2A | OCP_N |
| 6 | 2B | SLOW_FLT_N (= 1Y) |
| 7 | 1Y | SLOW_FLT_N |
| 8 | VCC | +3V3 |

**U8 SN74LVC1G74, DCU VSSOP-8.** Source: SCES794G Pin Functions, p4. The extracted text
lost the overbars; the table lists pin 3 as "inverted output", i.e. Q̅.

| Pin | Name | Net |
|---|---|---|
| 1 | CLK | GND |
| 2 | D | GND |
| 3 | Q̅ | LATCH_QN (U14 1A) |
| 4 | GND | GND |
| 5 | Q | FAULT (R25 → connector, D4/R26) |
| 6 | C̅L̅R̅ | LATCH_CLR_N (R24 pull-up) |
| 7 | P̅R̅E̅ | PRE_N |
| 8 | VCC | +3V3, C31 |

**U14 SN74LVC2G08 (EN gate + REF_EN), DCU.** Source: SCES198N p3.


| Pin | Name | Net |
|---|---|---|
| 1 | 1A | LATCH_QN |
| 2 | 1B | PRE_N |
| 3 | 2Y | REF_EN → U12 pin 3 |
| 4 | GND | GND |
| 5 | 2A | NUC_3V3_SNS (R48 from CN7-16, R49 to GND) |
| 6 | 2B | +3V3 |
| 7 | 1Y | EN_PWM (U3 pins 2 and 6) |
| 8 | VCC | +3V3, C56 |

## 4. Output OVP and input-OV sensing

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| R28, R29 | VOUT_OVP divider (separate from the control divider) | 100 kΩ / 10 kΩ 0.1 % | — | R_0603 | ratio 1/11; 21 V (V_set,max + 1 V) → 1.91 V |
| C33 | VOUT_OVP filter | 1 nF C0G | — | C_0402 | **ASSUMPTION**; 9.1 kΩ Thevenin → 17.5 kHz |
| U9 | Fixed 22 V OVP comparator | LMV7235 (open drain) | TI LMV7235 (DBV) | SOT-23-5 | shortlist §6 |
| R30, R31 | OVP_THR divider from VREF_TH (D-28) | 4.99 kΩ / 20.0 kΩ 0.1 % (E96) | — | R_0603 | `ovp_fixed()`: 2.001 V → trip 22.01 V |
| C34 | OVP_THR filter | 100 nF | — | C_0603 | **ASSUMPTION** |
| R32 | OVP_N pull-up | 10 kΩ | — | R_0402 | `r_pullup` |
| C35 | U9 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R33 | VIN_SNS divider top | 16 kΩ 0.1 % | — | R_1206 (0.17 W at the 53.3 V clamp) | `vin_sense()` (see below) |
| R34 | VIN_SNS divider bottom | 1 kΩ 0.1 % | — | R_0603 | 941 Ω Thevenin |
| C36 | VIN_SNS pin reservoir | 22 nF C0G/X7R | — | C_0603 | `vin_adc()`: ≥ C_sh × 2¹² for ≤ 1 LSB charge-share error; pole 7.7 kHz |

**Fixed OVP trip tolerance** (`ovp_tolerance()`, D-28): 22.01 V ±1.03 %, 21.78–22.24 V.

| Term | Contribution | Basis |
|---|---|---|
| REF35250 (VREF_TH) | 0.14 % | `thr_src_tol()` |
| R30/R31, 0.1 % | 0.04 % | ratio 0.800 |
| R28/R29, 0.1 % | 0.18 % | ratio 1/11 |
| LMV7235 V_OS 8 mV + I_B 600 nA × 9.1 kΩ, at 2.0 V | 0.67 % | SNOS532O p5–6, over temperature |

Resistor TC is not included, as in the OCP stack.

**VIN_SNS divider** (`vin_sense()`):

| Input voltage | VIN_SNS |
|---|---|
| 31 V (firmware OVP) | 1.82 V |
| 32 V (COMP7 trip) | 1.88 V |
| 42.5 V | 2.5 V: ADC full scale, VREF+ = REF35250 (R46 fitted, D-26) |
| 53.3 V (TVS clamp) | 3.14 V: above a 2.5 V or 3.0 V VREF+, so the reading **clips**; still ≤ 3.3 V, so the pin is safe with no injection |

**ADC source impedance** (`adc_source()`, `vin_adc()`):

* The ADC does not see the 170 kΩ series total of the first divider; it sees the
  Thevenin resistance. That was 9.4 kΩ before and is 941 Ω after scaling the divider
  10× down.
* The 22 nF pin capacitor is a charge reservoir. The worst full-scale kick from the
  sample capacitor is 0.57 mV (0.93 LSB at 2.5 V VREF), so the sampling time only has
  to settle the ADC's internal resistance.
* The average-current error is 0.06 mV (0.10 LSB) at the 5 kHz VIN_SNS rate limit.
  The RC recovers between conversions: 5τ = 104 µs < 200 µs.
* Firmware must sample VIN_SNS at ≤ 5 kHz (`f_vin_sample_max`).
* C_ADC = 5 pF is the only value DS12288 gives (Rev 6 Table 66, p139, typ, guaranteed by
  design); S-15 closed. No internal R_ADC value is given: Table 67 (p141) lists the
  maximum external R_AIN per sampling time instead, and `adc_min_cycles()` uses it.
  941 Ω would need ≥ 24.5 cycles even without C36.

The tracking OVP (COMP2 + DAC at V_set + 1 V) and the 32 V input-OV trip (COMP7 + DAC)
are inside the STM32G474. They need no external comparator, only these dividers
(`nucleo-interface.md`).

**U9 LMV7235, DBV SOT-23-5.** Source: SNOS532O Pin Functions, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | VOUT | OVP_N (R32 pull-up) |
| 2 | V− | GND |
| 3 | IN+ | OVP_THR |
| 4 | IN− | VOUT_OVP |
| 5 | V+ | +3V3A, C35 |

## 5. Auxiliary supplies, NTCs, indicators

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| U10 | 24 → 12 V buck | LMR36015-Q1, 2.1 MHz, adjustable, spread spectrum ±4 %, FPWM | TI LMR36015FSCQRNXRQ1 | Package_DFN_QFN:Texas_RNX0012C_VQFN-14-11-1EP_2x3mm_P0.5mm_EP0.25x1.825mm (RNX 2 × 3 mm; pads 1–12 match SNVSAY8D p51 by text, land pattern S-10) | SNVSAY8D p4; D-17 |
| C40, C41 | U10 input | **PLACEHOLDER** 2 × 4.7 µF **100 V** X7S (same part as C3) | TDK C3225X7S2A475K200AB | C_1210 | D-25 rating; count from the datasheet table still open (S-6) |
| R60, R61 | U10 EN divider, VIN → EN → GND | 154 kΩ / 10 kΩ 1 % | — | R60 Resistor_SMD:R_0603_1608Metric, R61 Resistor_SMD:R_0402_1005Metric | D-34, `u10_en()`: on 20.2 V (18.6–21.7 V), off 18.4 V typ; V_EN 1.157 / 1.231 / 1.3 V, 110 mV hysteresis (SNVSAY8D) |
| C42 | U10 BOOT | 100 nF | — | C_0402 | p4: "high-quality 100-nF capacitor" BOOT–SW |
| C43 | U10 VCC | 1 µF | — | C_0603 | p4: "high-quality 1-µF capacitor" VCC–GND |
| R40, R41 | U10 FB divider | 110 kΩ / 10 kΩ 1 % | — | R_0402 | `aux12()`: 12.0 V; V_FB 0.985 / 1 / 1.015 V (SNVSAY8D p7) |
| L2 | U10 inductor | 6.8 µH, I_sat ≥ 2 A | Coilcraft XAL4030-682MEC (6.8 µH, I_sat 3.6 A, I_rms 3.0 A; XAL4040 starts at 8.2 µH) | SyncBuck80:Coilcraft_XAL40xx_4.0x4.0mm (Doc 806-4 land) | `aux12()`: 7.26 µH for 30 % of 1.5 A; 6.8 µH gives 0.48 A at 28 V, 0.65 A at 53.3 V |
| C44, C45 | U10 output | **PLACEHOLDER** 2 × 22 µF 25 V X7R | **UNVERIFIED** | C_1210 | S-6 |
| U11 | 12 → 3.3 V buck | TPS62162 (fixed 3.3 V) | TI TPS62162DSG (DSG) | Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm (land pattern S-10) | SLVSAM2E p4: the fixed 3.3 V option exists in DSG only |
| C46 | U11 input | **PLACEHOLDER** 10 µF 25 V X7R | — | C_0805 | S-6 |
| L3 | U11 inductor | 2.2 µH | Coilcraft XAL4020-222MEC (I_sat 5.6 A, I_rms 4.0 A) | SyncBuck80:Coilcraft_XAL40xx_4.0x4.0mm (Doc 806-4 land) | S-6 |
| C47 | U11 output | **PLACEHOLDER** 22 µF 10 V X7R | — | C_0805 | S-6 |
| FB1, C48 | +3V3A filter | ferrite bead + 10 µF | bead **UNVERIFIED** | 0603 / C_0805 | spec §11 (analog-supply filter) |
| D5, R42 | PWR LED (green) on +3V3 | LED + 1 kΩ | LED **UNVERIFIED** | LED_0603 / R_0402 | spec §11 |
| RT1–RT3 | NTC_HS, NTC_LS, NTC_L | 10 kΩ NTC, to NTC_TOP_x (D-26, D-27) | **UNVERIFIED** (B value not chosen; checks use B = 3435, ASSUMPTION) | R_0603 | spec §11 |
| R43–R45 | NTC fixed resistors | 10 kΩ 0.1 % | — | R_0603 | `r_ntc_fix`: 1.16 V at 25 °C, 2.07 V at 125 °C (VREF_TH → R5x → NTC → tap, fixed R to GND: ratiometric, never above the 2.5 V full scale) |
| R50–R52 | NTC isolation R, VREF_TH → NTC_TOP_HS / _LS / _L | 1.5 kΩ 0.1 % | — | R_0603 | D-27, `ntc_isolation()`: in series with the NTC, so part of the divider |
| C57–C59 | NTC isolation C at each divider top | 1 µF X7R | — | C_0603 | D-27: corner 106 Hz; wiring noise at 200 kHz reaches VREF_TH at 5.3 × 10⁻⁴ (−66 dB) |
| C49–C51 | NTC filters at the connector | 100 nF | — | C_0402 | `nucleo-interface.md` §3 |

**U10 LMR36015-Q1, RNX VQFN-HR-12.** Source: SNVSAY8D Pin Functions, p5. The
pin-out is the same as the LMR36015 (SNVSB49D p4), whose page is quoted below.

| Pin | Name | Net |
|---|---|---|
| 1, 11 | PGND | GND |
| 2, 10 | VIN | VIN, C40/C41 |
| 3 | NC | SW_12 (connect SW to NC on the PCB) |
| 4 | BOOT | C42 to SW_12 |
| 5 | VCC | C43 to GND (no external load) |
| 6 | AGND | GND |
| 7 | FB | R40/R41 tap |
| 8 | PG | not connected ("can be open or grounded") |
| 9 | EN | U10_EN: R60 / R61 (D-34) |
| 12 | SW | SW_12 → L2 |

**U10 operating point** (`aux12()`, D-17):

* **Frequency vs. 200 kHz harmonics.** The 2.1 MHz nominal is 10.5 × 200 kHz. The
  ±4 % spread band (2.016–2.184 MHz) clears the 10th and 11th harmonics by 16 kHz.
* **Oscillator tolerance.** The oscillator is 1.95–2.35 MHz (SNVSAY8D p8). At its
  extremes the spread band (1.87–2.44 MHz) can cross 2.0 or 2.4 MHz. The triangular
  spread at 16 kHz (p9) then sweeps through the harmonic instead of sitting on it.
* **Minimum on-time at 53.3 V in.** At 2.35 MHz × 1.04, 12/53.3 ideal duty gives a
  92 ns on-time, above t_ON-MIN = 83 ns max (p8): an 11 % margin. At the nominal
  2.1 MHz it is 107 ns. If the margin is ever lost, the part folds back its frequency
  (p19).
* **Syncing instead.** Syncing the LMR36015 to 400 kHz is not possible: the RNX package
  has no SYNC pin (pinout above).

**U11 TPS62162, DSG WSON-8.** Source: SLVSAM2E Pin Functions, p4.

| Pin | Name | Net |
|---|---|---|
| 1 | PGND | GND |
| 2 | VIN | +12V, C46 |
| 3 | EN | +12V (**UNVERIFIED**: check the EN abs-max for 12 V; otherwise use a divider) |
| 4 | AGND | GND |
| 5 | FB | AGND (p4: recommended on fixed-output versions) |
| 6 | VOS | +3V3 |
| 7 | SW | SW_3V3 → L3 |
| 8 | PG | POR_N (R27 pull-up, C32) |
| EP | Thermal pad | AGND/GND (p4: must connect to AGND) |

## 6. Nucleo-G474RE connector (Morpho CN7 / CN10)

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| J3 | Mates with CN7 | 2 × 19 female, 2.54 mm | **UNVERIFIED** part | PinSocket_2x19_P2.54mm_Vertical | UM2505 Table 16 pp. 32–33 (via `nucleo-interface.md`) |
| J4 | Mates with CN10 | 2 × 19 female, 2.54 mm | **UNVERIFIED** | PinSocket_2x19_P2.54mm_Vertical | same |
| U12 | Threshold reference **and ADC VREF+** (D-19, D-26) | REF35250 (2.5 V) | TI REF35250QDBVR (SNAS809C p3 device table) | SOT-23-6 | D-21, D-26; loading checked in §3 |
| C52 | U12 VIN decoupling | 100 nF X7R | — | C_0402 | SNAS809C p6: C_IN ≥ 0.1 µF |
| C53 | U12 output capacitor | 1 µF X7R (ESR ≤ 0.4 Ω) | — | C_0603 | SNAS809C p6: 0.1–10 µF stable |
| R46 | U12 → CN10-7 (VREF+) link, **fitted** | 0 Ω | — | R_0603 | D-26: needs JP8 removed on the Nucleo (S-20) |

**J3 / J4 pin-to-net.** MCU pins and Morpho positions are from `nucleo-interface.md` §1
(UM2505 Table 16; AF numbers still to be checked, P-1). Pins not listed are left
unconnected.

| Connector pin | Net | MCU pin / function | Board-side source |
|---|---|---|---|
| CN10-23 | PWM_H (R14 → PWM_H_IN) | PA8 HRTIM1_CHA1 | — |
| CN10-21 | PWM_L (R15 → PWM_L_IN) | PA9 HRTIM1_CHA2 | — |
| CN10-12 | FAULT (via R25) | PA12 HRTIM1_FLT1 | U8 Q |
| CN10-2 | LATCH_CLR_N | PC8 GPIO | → U8 C̅L̅R̅ |
| CN7-30 | ISNS | PA1 ADC12_IN2 + COMP1_INP | R20/C26 |
| CN7-38 | ISNS_IN | PC0 ADC12_IN6 | R54/C60 (D-30) |
| CN7-28 | VOUT_SNS | PA0 ADC12_IN1 | U13 via R47/C55 (D-20) |
| CN10-15 | VOUT_OVP | PA7 COMP2_INP + ADC2_IN4 | R28/R29/C33 |
| CN10-28 | VIN_SNS | PB14 COMP7_INP + ADC1_IN5 | R33/R34/C36 |
| CN7-35 | NTC_HS | PC2 ADC12_IN8 | RT1/R43/C49 |
| CN7-37 | NTC_LS | PC3 ADC12_IN9 | RT2/R44/C50 |
| CN7-32 | NTC_L | PA4 ADC2_IN17 | RT3/R45/C51 |
| CN10-7 | VREF_EXT (R46 fitted) | VREF+ | U12 |
| CN10-9, CN10-20, CN7-8, CN7-19, CN7-20, CN7-22 | GND | — | ground plane |
| CN10-32 | GND (AGND) | — | ground plane at the analog group |
| CN7-16 (3V3) | NUC_3V3_SNS, **sense only** through R48 (10 kΩ) into U14 2A | — | no current path between the two 3.3 V regulators |

U12 is placed on the analog side next to U5 and R22; R46 and the CN10-7 trace run on the
analog side to the connector.

**ADC full scale 2.5 V (D-26, `adc_ranges()`).** Every channel is ratiometric to the
REF35250, which also sets CSA_REF and VTRIP, so S-7 is closed.

| Channel | Largest signal | Pin | Clip point |
|---|---|---|---|
| ISNS (PA1) | 6.65 A D.2 peak; −1 A | 2.48 V; 0.57 V | +6.71 A (+6.62 A with the shunt 1.45 % high, so the fault peak can clip by ≤ 0.03 A; the OCP is analog and does not use the ADC); −3.29 A |
| ISNS_IN (PC0) | 3.73 A full load at 22 V in | 1.75 V | +6.71 A (+6.62 A with the shunt 1.45 % high); −3.29 A |
| VOUT_SNS (PA0) | 22 V fixed OVP; 21 V tracking limit | 2.18 V; 2.08 V | 25.2 V |
| VOUT_OVP (PA7) | 22 V | 2.00 V | 27.5 V (COMP2 DAC max 2.5 V: tracking OVP up to 27.5 V) |
| VIN_SNS (PB14) | 32 V COMP7 trip; 53.3 V clamp | 1.88 V; 3.14 V | 42.5 V (clamp reading clips; pin ≤ VDDA) |
| NTC_x | 125 °C (B 3435 ASSUMPTION) | 2.07 V (D-27) | never: ratiometric, below 2.5 V at any temperature |

**REF35250 driving VREF+ (D-26).** Load 3.96 mA worst case and 2.1 µF on the node: see
the loading table in §3. Firmware keeps the internal VREFBUF off: DS12288 §3.20 (p34)
allows an external VREF+ only with the buffer off. **Power sequencing:** VREF+ may
exceed VDDA by at most 0.4 V (DS12288 Table 14, p82). U14 gate 2 therefore enables the
REF35250 only while the Nucleo's 3V3 is present (REF_EN). With the Nucleo off, VREF_TH,
CSA_REF and VTRIP are 0 V; the HI/LI pull-downs and the latch preset keep the bridge off.
REF_EN is ≤ +3V3 = U12 VIN, inside the EN abs-max of VIN + 0.3 V (SNAS809C p4), and the
EN threshold is 0.7 × VIN (p5).

**Firmware start-up rule** (D-34): do not enable PWM until VIN_SNS has been above the
input UVLO for ≥ 1 s and has stopped rising. Q4 is still in its linear region while VIN
ramps (390–750 V/s, ≤ 88 ms worst case, D-35); the SOA check covers only the U10
start-up load, not converter load.

**Firmware ADC rules** (DS12288 Rev 6 Table 67, p141, 12-bit, f_ADC = 60 MHz):

| Pin | Source seen by the ADC | Minimum sampling time |
|---|---|---|
| VOUT_SNS (PA0) | U13 + 100 Ω / 1 nF | 24.5 cycles (settles the 20 LSB kick) |
| ISNS (PA1) | INA296 + 100 Ω / 220 pF | 12.5 cycles (R_AIN ≤ 680 Ω) |
| ISNS_IN (PC0) | INA296 + 100 Ω / 220 pF | 12.5 cycles; average over many switching periods |
| VIN_SNS (PB14) | 941 Ω + 22 nF | 24.5 cycles; ≤ 5 kHz rate |
| VOUT_OVP (PA7) | 9.1 kΩ + 1 nF | 247.5 cycles, or do not convert it at all: it is COMP2's input, and each conversion kicks it by up to 12 mV (0.14 V at the output, inside the 1 V tracking margin) |
| NTC_x | ≤ 9.6 kΩ (−40 °C) + 100 nF | 247.5 cycles (slow channels: R_AIN ≤ 10 kΩ) |

**U12 REF35250, DBV SOT-23-6.** Source: SNAS809C Table 5-1, p3 (same pin-out for every REF35 voltage).

| Pin | Name | Net |
|---|---|---|
| 1 | GND | GND |
| 2 | GND | GND (p3: shorted to pin 1 internally) |
| 3 | EN | REF_EN (U14 2Y, D-26) |
| 4 | VIN | +3V3A, C52 |
| 5 | NR | not connected (p3: "can be left floating") |
| 6 | VREF | VREF_TH: R18, R22, C53, R50–R52 (NTC isolation, D-27), and R46 (fitted) → VREF_EXT / VREF+ |

---

## 7. Open items

None of these blocks a value on this page: each has a placeholder, an UNVERIFIED mark,
or a DNP part. The table says which items are closed.

| # | Item | Blocks | Action |
|---|---|---|---|
| S-1 | ~~Reverse polarity blows F1~~ **closed**: SMBJ33CA (bidirectional, V_WM 33 V) does not conduct at −28 V; same clamp 53.3 V. VIN_SNS and U10 sit after Q3, so they never see the reversed input. | — | D-16 |
| S-2 | ~~Q3 / Q4 pin-out, V_GS(max), Q4 inrush SOA~~ **closed** (D-34): pins as drawn; ±20 V against 15 V abs max gate drive; SOA margin 2.05× at T_C = 75 °C with the 2.2 µF ramp. | — | Bench: scope the inrush and VIN ramp, including a quick re-plug. |
| S-3 | ~~LM74700 VCAP value and node~~ **closed** (Phase 2c): C1 = 100 nF from VCAP to ANODE, SNOSD17G p5 (≥ 0.1 µF). | — | — |
| S-4 | ~~LATCH_CLR_N held low during a fault enables EN_PWM~~ **closed** (D-23): EN_PWM = Q̅ · PRE_N, so a fault holds EN_PWM low whatever C̅L̅R̅ does. | — | Firmware still pulses CLR only: a stuck-low CLR re-arms the latch as soon as the fault clears. |
| S-5 | The ISNS RC (22 ns) is not in the D.5 sampling-lag model | none | Add τ_ISNS to the D.5 lag if the RC stays. |
| S-6 | Frequency, V_FB and min on-time **closed** (D-17). Still open: recommended input/output capacitors for U10 and U11, and U11's inductor | aux placeholders | Read SNVSAY8D / SLVSAM2E application pages (U10 example: 2 × 15 µF, 3.3 µH at 5 V / 2.1 MHz, p32). |
| S-7 | ~~ISNS not ratiometric to CSA_REF~~ **closed** (D-26): VREF+ = REF35250 = CSA_REF source. | — | Firmware still calibrates the zero-current offset (INA296 and OPA320 offsets). |
| S-8 | ~~REF35250 driving VREF+~~ **closed** (D-26): 3.95 mA worst case (< 10 mA), 2.1 µF (in 0.1–10 µF). Bench check remains: VREF+ ripple during conversions. | — | Measure VREF+ at CN10-7 during 200 kHz conversions. |
| S-9 | INA296 maximum capacitive load (D-04) | none (R20, R21 isolate) | Read SBOSA04D. |
| S-10 | **Partly closed**: project footprints (`footprints.py`) for Q1–Q3, Q4, U1, F1, R10/R53. KiCad library footprints checked against the datasheets: U2 DRC0010J (UCC27282 p42), U4/U15 DDF0008A (INA296A p38) and U10 RNX0012C (LMR36015-Q1 p51) match; U11 DSG0008A (TPS62160 p40) has 0.6 mm pads against TI's 0.5 mm (0.05 mm more at each end, gap to the EP 0.2 mm): accepted. C2 matches (FR-A p5: φ10 × 25, 5.0 mm). Still open: CSS2H land, J1, J2, C15/C16, L2, L3 | layout | `handoff.md` lists the datasheets needed. |
| S-11 | Output polymer capacitor still has no part (shortlist §8) | C15/C16 | Part search. |
| S-12 | Connectors, fuse, NTC, LEDs, ferrite bead, Schottky diodes, aux inductors: no part chosen | parts only | Choose during the KiCad entry. |
| S-13 | ~~TPS62162 EN at 12 V~~ **closed**: EN abs-max is VIN + 0.3 V (SLVSAM2E p5), so EN tied to VIN is within rating. | — | — |
| S-14 | ~~VOUT_SNS ADC loading~~ **closed** (D-20): U13 OPA320 buffer, R47/C55 100 Ω / 1 nF, sample ≥ 24.5 cycles. VOUT_OVP: see the firmware ADC rules in §6. | — | — |
| S-15 | ~~STM32G474 C_ADC~~ **closed**: 5 pF typ (DS12288 Rev 6 Table 66, p139); R_AIN limits from Table 67 (p141). | — | — |
| S-16 | ~~VOUT_SNS full scale vs VREF+~~ **closed** (D-24): 90.9 k / 10 k, 24 V → 2.38 V, fits any VREF+ ≥ 2.5 V. Loop PM/GM unchanged within 0.4° / 0.1 dB. | — | — |
| S-17 | ~~50 V capacitors at the 53.3 V clamp~~ **closed** (D-25): C3–C8, C40/C41 → 100 V; C2 → 63 V (no surge rating in the FR-A sheet). Middlebrook margin 26.5 dB. | — | — |
| S-18 | ~~OPA320 into 1 nF via 100 Ω~~ **closed**: stable (SBOS513F p19 §7.3.8: ≈ 1 nF unaided, 10–20 Ω R_S suggested beyond). R47 stays 100 Ω. | — | — |
| S-19 | DC-bias curve of C3225X7S2A475K200AB not read (TDK publishes it only as a graph); EEU-FR1J221L: the Panasonic model page gives 10 × 25 mm, 1.5 A at 100 kHz, 33 mΩ (manufacturer page, values via search summary: **UNVERIFIED** until read from the catalog PDF) | C3–C8, C40/C41 count; C2 footprint | Read the TDK graph and the Panasonic FR-A catalog ABA0000C1259 (industrial.panasonic.com/cdbs/www-data/pdf/RDF0000/ABA0000C1259.pdf) row. D.7 keeps ≥ 15 dB even with the ceramics at half the assumed C. |
| S-20 | Nucleo change for D-26: **remove the JP8 jumper** (UM2505 §7.6.3 p24). Still open: capacitance MB1367 fits on VREF+ (≤ 9 µF allowed beside C53) and the p33 note "AVDD connected to VREF+" (`nucleo-interface.md` §2) | Nucleo rework | Read the MB1367 schematic; ohm CN10-7 to VDDA/3V3 with JP8 removed (open); then measure VREF+ = 2.500 V powered, 0 V with the Nucleo off. |

---

## 8. KiCad entry (Phase 2c, 2026-12-08)

**Tool.** KiCad 10.0.7 and kicad-cli 10.0.7 (user install under
`%LOCALAPPDATA%\Programs\KiCad\10.0`). The schematic is generated, not drawn:

```powershell
.venv\Scripts\python hardware/kicad/gen/build.py
```

It writes `hardware/kicad/` (root `SyncBuck80.kicad_sch`, one sheet per block below,
`SyncBuck80.kicad_sym`, `sym-lib-table`) and `hardware/kicad/out/` (`erc.json`,
`SyncBuck80.net`, `SyncBuck80_bom.csv`, `SyncBuck80.pdf`). Connectivity lives in
`gen/design.py`; change it there and regenerate, never in the `.kicad_sch` files.

| Sheet | Doc section | Parts |
|---|---|---|
| `input_protection` | §1 | J1, F1, D1, U1, Q3, Q4, C1, C2, C62, C63, R1, R53, R55–R59, NT4, NT5 |
| `power_stage` | §2.1 | Q1, Q2, L1, R10, NT1–NT3, C3–C8, C15–C21, R9/C13 (DNP), J2, R11–R13, U13, C54, R47, C55 |
| `gate_driver` | §2.2–2.3 | U2, U3, C9, C10, C12, C22, R2–R7, R14–R17, D2, D3 |
| `current_sense` | §3 | U4, U5, U6, U15, C23–C29, C60, C61, R18–R23, R54 |
| `fault_logic` | §3 | U7, U8, U14, C30–C32, C56, R24–R27, R48, R49, D4 |
| `ovp_sense` | §4 | U9, R28–R34, C33–C36 |
| `aux_supplies` | §5 | U10, U11, L2, L3, FB1, C40–C51, C57–C59, R40–R45, R50–R52, R60, R61, RT1–RT3, D5 |
| `nucleo` | §6 | J3, J4, U12, C52, C53, R46 |

**Symbols.** KiCad library symbols are used where their pin numbers match the cited pin
page: `74xGxx:74LVC2G08` for U3/U7/U14
(SCES198N p3), `Regulator_Switching:TPS62162DSG` (SLVSAM2E p4),
`Reference_Voltage:REF35250QDBVR` (SNAS809C p3), and the generic `Device` /
`Connector_Generic` parts. Project symbols (`SyncBuck80.kicad_sym`, pin numbers from this
page's tables) cover UCC27282 (DRC), INA296A3 (DDF), OPA320 (U5, U13), TLV3201,
LMV7235, SN74LVC1G74 (KiCad has only the AUC/AUP '1G74), LMR36015 (RNX) and
ISC060N06NM6. Stacked duplicate pins (LMR36015 VIN/PGND, FET source) are hidden and
passive, so they make no implicit nets.

**ERC: 0 errors, 0 warnings, no waivers** (`kicad-cli sch erc --severity-all`). Six nets
carry a PWR_FLAG because their power-input pins are fed through a passive part or a
connector, which ERC cannot see as a driver: GND (J1/J2, plane), VIN_FUSED (J1 via F1),
VIN (Q3 drain via R53), +12V (U10 via L2), +3V3 (U11 via L3; VOS is a sense input), +3V3A
(+3V3 via FB1). VREF_TH is driven by the REF35250 power output and needs none.

**Netlist test.** `calculations/tests/test_kicad_netlist.py` reads the exported netlist
and checks it against this page: every IC pin row (§1–§6 pin tables, including the
U13 table added in this phase), the Morpho rows plus "pins not listed are
unconnected", the reference list of every component table, and each footprint cell.

**Connections this page did not spell out** (chosen in Phase 2c; **ASSUMPTION** unless cited):

* C1 from VCAP to ANODE, 100 nF (SNOSD17G p5): closes S-3.
* R1 in series with C2: VIN → R1 → C2(+) → GND.
* Turn-off paths: Q1 gate → R3 → D2 anode, D2 cathode → HO (same for R5/D3 to LO).
  R6 is gate–source (Q1_G to SW), R7 is Q2_G to GND.
* U13 supply +3V3A with C54 (same rail as U5; §2.1 gave none).
* R32 (OVP_N pull-up) goes to +3V3, because OVP_N drives a U7 LVC input.
* Net names added for unnamed nodes: LM_VCAP, Q3_GATE, C2_RD, Q1_G/Q2_G, Q1_OFF/Q2_OFF,
  HO/LO, SNUB, VOUT_DIV, U13_OUT, CSA_REF_DIV, FAULT_LED, PWR_LED, U10_BOOT, U10_VCC,
  U10_FB, SW_3V3. CN10-12 is FAULT_NUC (the connector side of R25) and CN7-16 is
  NUC_3V3 (the connector side of R48).
* U11 FB and AGND go to GND (single ground plane, §0).
* ISC060N06NM6 pads: 1–3 source, 4 gate, 5 drain tab of
  `Infineon_PG-TDSON-8_6.15x5.15mm`. The FET datasheet is not in the repo, so this
  pin-out is **UNVERIFIED** (add it to S-2).

**Footprints.** Every part has a KiCad library footprint whose pads cover the symbol's
pins (checked by the generator). Placeholders are marked in the component tables and in
each part's `Status` field: J1, J2, F1, C15/C16, L2, L3 and the C2 pitch. R10 and R53 use
the Kelvin footprint `R_2512_6332Metric_Kelvin` (Phase 3a). The remaining IC land
patterns are still S-10.

**Hand tidying (not blocking).** The sheets connect every pin by a short stub and a net
label; there are no drawn wires between parts. Rails are global labels rather than power
symbols, and the root sheet symbols have no hierarchical pins. Placement is a flow
layout in table order. Before review, in KiCad:

1. Draw the power path (Q1/Q2/L1/R10/C17–C20) and the gate-drive loops as wires.
2. Move each decoupling capacitor next to its IC.
3. Replace the rail labels (GND, +3V3, +3V3A, +12V) with power symbols.
4. Optionally use hierarchical pins for the few inter-sheet signals.

Editing the drawing in KiCad does not regenerate `design.py`. After hand tidying, treat
the `.kicad_sch` files as the source, keep the netlist test, and stop running `build.py`
(it overwrites the sheets).
