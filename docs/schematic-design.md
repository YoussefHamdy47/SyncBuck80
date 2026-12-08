# SyncBuck-80 Rev A power board — schematic design (Phase 2a)

This is the input for drawing the Rev A schematic in KiCad. For each block it lists every
component with value and footprint, and for each IC a pin-to-net table read from its
datasheet's *Pin Configuration and Functions* page.

**Where the numbers come from.** Component values that are not a part's own rating come
from `calculations/syncbuck/schematic.py`, using `primary_parts()` from
`calculations/syncbuck/params.py`. `calculations/tests/test_schematic.py` checks them
against their targets. To change a value, change the `Design` field, rerun the tests,
then update this file.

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
| VIN_FUSED | After F1; TVS and ideal-diode FET source (LM74700 ANODE) |
| VIN | After the ideal-diode FET; power-stage input, 22–28 V |
| SW | Half-bridge switch node |
| HB | Bootstrap supply (UCC27282 HB) |
| L_SH | Inductor → shunt node (INA296 IN+ Kelvin) |
| VOUT | Output, 1–20 V (INA296 IN− Kelvin at the shunt) |
| +12V | Gate-driver supply (LMR36015) |
| +3V3 | Logic rail (TPS62162) |
| +3V3A | +3V3 through a ferrite bead: CSA, REF buffer, comparators |
| GND | Single ground plane (power and signal). AGND to the Nucleo goes to CN10-32. |
| PWM_H_IN / PWM_L_IN | From the Nucleo, after the 33 Ω series resistors |
| EN_PWM | Latch Q̅: high = run, low = fault (gates HI/LI) |
| FAULT | Latch Q: high = fault → HRTIM FLT1, FAULT LED |
| OCP_N, OVP_N | Active-low comparator outputs |
| POR_N | Power-on preset, active low (TPS62162 PG + RC) |
| PRE_N | Fault OR → latch P̅R̅E̅ |
| LATCH_CLR_N | From the Nucleo; latch C̅L̅R̅, pulled up |
| VREF3 | 3.000 V REF35300 output: feeds the CSA_REF and VTRIP dividers (D-19) |
| CSA_REF | 0.829 V REF-buffer output |
| VTRIP | 2.329 V OCP threshold |
| ISNS_RAW / ISNS / ISNS_BLK | INA296 OUT / ADC-side RC / blanking RC to the comparator |
| VOUT_SNS, VOUT_OVP, VIN_SNS, OVP_THR | Divider taps |
| NTC_HS, NTC_LS, NTC_L | NTC divider taps |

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
* **SN74LVC1G74 latch.** P̅R̅E̅ low → Q = 1 (FAULT) and Q̅ = 0 (EN_PWM low). CLK and D
  are tied to GND, so only P̅R̅E̅ and C̅L̅R̅ act.
* **SN74LVC2G08 gating (U3).** HI = PWM_H_IN · EN_PWM and LI = PWM_L_IN · EN_PWM.
* **Power-up.** POR_N stays low for the TPS62162 power-good time plus 10.5 ms, so the
  latch powers up **set**. Firmware must pulse LATCH_CLR_N to arm it.
* **Slow 3.3 V ramp.** POR_N holds whatever the ramp rate, because the TPS62162 PG
  holds it, not the RC:
  * PG pulls low while V_FB is below V_TH_PG. That threshold is 92 / 95 / 98 % of VOUT
    rising, and V_OL is 0.3 V max at 2 mA (SLVSAM2E p6, p10).
  * When the TPS62162 is off (EN, UVLO, thermal), PG is high-Z (p10). R27 then pulls
    up to +3V3, which is the same regulator's dead output, so POR_N stays low.
  * The RC adds its 10.5 ms only after PG releases.
  * The RC alone would hold P̅R̅E̅ only for ramps faster than 26.6 ms
    (`por_rc_only_max_ramp()`), so the PG connection is essential: do not replace it
    with a plain pull-up.

---

## 1. Input protection

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| J1 | Input connector | 2-pin, ≥ 10 A | **UNVERIFIED** (not chosen) | TBD | — |
| F1 | Fuse | T6.3 A slow-blow | **UNVERIFIED** part / holder | 5×20 mm holder or SMD, TBD | spec §6 (fuse) |
| D1 | TVS, **bidirectional** | SMBJ33CA: V_WM 33 V, V_BR 36.7 / 40.6 V, V_C 53.3 V @ 11.3 A | Bourns SMBJ33CA | Diode_SMD:D_SMB (no polarity band) | Bourns SMBJ REV 09/20 p2; D-16 |
| U1 | Ideal-diode controller | LM74700-Q1 | TI LM74700QDBVRQ1 (DBV) | Package_TO_SOT_SMD:SOT-23-6 | shortlist §9 |
| Q3 | Reverse-polarity FET | 60 V, 6.0 mΩ max | Infineon ISC060N06NM6 (**ASSUMPTION**: reuse the power FET; check V_GS(max) and inrush SOA) | PG-TDSON-8 (5×6) | `r_revpol` = 5 mΩ in the loss model |
| C1 | LM74700 VCAP | **UNVERIFIED** (datasheet application page not read) | X7R 0603 | Capacitor_SMD:C_0603_1608Metric | open item S-3 |
| C2 | Input bulk | 220 µF 50 V electrolytic | Panasonic EEU-FR1H221 (**UNVERIFIED**, distributor data) | radial 10 mm, TBD | D-06, `cin_bulk` |
| R1 | Bulk damping R_d | 0 Ω (option ≈ 0.1 Ω) | — | Resistor_SMD:R_2512_6332Metric | D-06 |
| C3–C8 | Input ceramics | 6 × 4.7 µF 50 V X7R | Murata GRM32ER71H475KA88L | Capacitor_SMD:C_1210_3225Metric | `n_cin_cer`, `cin_cer` |

C3–C8 sit at the half-bridge drain/PGND (spec §6.2 loop) and are listed here because
they sit on VIN.

**U1 LM74700-Q1, DBV SOT-23-6.** Source: SNOSD17G Table 5-1, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | VCAP | C1 (other end: **UNVERIFIED**, see S-3) |
| 2 | GND | GND |
| 3 | EN | VIN_FUSED. The table says EN "can be connected to ANODE for always ON operation". |
| 4 | CATHODE | VIN (Q3 drain) |
| 5 | GATE | Q3 gate |
| 6 | ANODE | VIN_FUSED (Q3 source) |

## 2. Half-bridge, gate driver, HI/LI gating

### 2.1 Power stage

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| Q1 | High-side FET | 60 V, 6.0 mΩ max | Infineon ISC060N06NM6 | PG-TDSON-8 (5×6; 80 V fallback BSC072N08NS5 shares the class) | D-05 |
| Q2 | Low-side FET | same | ISC060N06NM6 | PG-TDSON-8 | D-05 |
| L1 | Inductor | 33 µH ±20 %, Isat 16.7 A | Coilcraft XAL1510-333 | XAL1510 (15×15 mm), from Coilcraft | `L`, `isat` |
| R10 | Shunt | 5 mΩ 2.5 W | Bourns CSS2H-2512K-5L00F | 2512 with Kelvin sense pads (custom) | D-12 |
| C15, C16 | Output polymer | 2 × 220 µF 35 V, 15 mΩ | **open: no part found** (shortlist §8) | TBD | `cout_bulk` |
| C17–C20 | Output ceramics | 4 × 10 µF 50 V X7R | Murata GRM32ER71H106KA12L | Capacitor_SMD:C_1210_3225Metric | `cout_cer` |
| R9, C13 | SW-node RC snubber, **DNP** | 2.7 Ω (Z₀ = 2.64 Ω), 1.2 nF 100 V C0G | — | R_1206 / C_0805 | `snubber_r()`, `c_snubber`; `snubber_fitted = False` |
| J2 | Output connector | 2-pin, ≥ 10 A | **UNVERIFIED** | TBD | — |
| R11, R12 | VOUT_SNS divider | 56 kΩ / 10 kΩ 0.1 % | — | R_0603 | `r_div_top/bot`; ratio 0.1515 |
| R13, C21 | VOUT_SNS filter | 100 Ω, 1 nF C0G | — | R_0603 / C_0603 | `r_filt`, `c_filt`; pole 18.5 kHz |

The VOUT_SNS divider takes its Kelvin connection at the output posts (spec §7.2).

### 2.2 Gate driver

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| U2 | Half-bridge driver | UCC27282 | TI UCC27282DRCR (DRC, for EN) | VSON-10 3×3 with EP (land pattern S-10) | D-03 |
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
| 6 | EN | POR_N, C12 to GND (driver enabled after power-up; internal 250 kΩ pull-down per shortlist) |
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
| U4 | Current-sense amplifier | G = 50 V/V | TI INA296A3 (DDF) | Package_TO_SOT_SMD:SOT-23-8 | D-04 |
| C23 | U4 VS decoupling | 100 nF X7R | — | C_0402 | **ASSUMPTION** (p2/p3 give no value) |
| U5 | REF buffer | OPA320, unity gain | TI OPA320AIDBV (DBV) | SOT-23-5 | shortlist §7 |
| R18, R19 | CSA REF divider from VREF3 | 30.9 kΩ / 11.8 kΩ 0.1 % (E96) | — | R_0603 | `csa_ref()` = 0.829 V (D.4 uses this value) |
| C24 | REF divider filter | 100 nF C0G/X7R | — | C_0603 | **ASSUMPTION** (τ = 0.75 ms) |
| C25 | U5 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R20, C26 | ISNS RC to ADC / COMP1 | 100 Ω, 220 pF C0G | — | R_0402 / C_0402 | `isns_tau()` = 22 ns ≤ 0.2 × τ_CSA (145 ns) |
| R21, C27 | Leading-edge blanking | 150 Ω, 1 nF C0G | — | R_0402 / C_0402 | `blanking_tau()` = 0.15 µs = D.2 chain value |
| U6 | OCP comparator | TLV3201 | TI TLV3201AIDBV (DBV) | SOT-23-5 | shortlist §6 |
| R22, R23 | VTRIP divider from VREF3 | 18.7 kΩ / 64.9 kΩ 0.1 % (E96) | — | R_0603 | `ocp_threshold()`: VTRIP 2.329 V → I_trip 6.00 A |
| C28 | VTRIP filter | 100 nF | — | C_0603 | **ASSUMPTION** |
| C29 | U6 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| U7 | Fault OR | SN74LVC2G08 | TI SN74LVC2G08DCUR | VSSOP-8 | resolves the shortlist §6 "Fault OR" item; tpd 4.7 ns (SCES198N) |
| C30 | U7 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| U8 | Fault latch | SN74LVC1G74 | TI SN74LVC1G74DCUR (DCU) | VSSOP-8 | D-03 |
| C31 | U8 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R24 | LATCH_CLR_N pull-up | 10 kΩ | — | R_0402 | `r_pullup` |
| R25 | FAULT series to the connector | 33 Ω | — | R_0402 | `nucleo-interface.md` §3 |
| D4, R26 | FAULT LED (red) | LED + 1 kΩ (≈ 1.3 mA) | LED **UNVERIFIED** | LED_0603 / R_0402 | spec §11 indicators |
| R27, C32 | POR_N delay | 100 kΩ to +3V3 (PG pull-up), 100 nF | — | R_0402 / C_0402 | `por_delay()` = 10.5 ms to V_IH ≈ 0.65 × 3.3 V |

**D.2 with the Rev A chain** (`primary_parts()`, D-19):

* Total delay is 0.491 µs.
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
| 0.1 % divider resistors | +0.15 % | — |
| REF35300: 0.05 % + 12 ppm/°C × 40 °C + 40 ppm long-term + 70 ppm hysteresis + 6 ppm load regulation | +0.11 % | SNAS809C p5 |
| INA296 gain error | +0.015 % | SBOSA04D |
| **Worst-case trip** | **6.13 A (+2.1 %)** | D.2 budgets 2.1 % on 6 A = 6.13 A |

**REF35300 loading** (`thr_src_load()`, SNAS809C p4–6):

| Check | Value | Limit |
|---|---|---|
| Output current | 106 µA (70 µA + 36 µA through the two dividers) | 10 mA recommended (p4): 94× margin |
| Load regulation | 6 ppm | 60 ppm/mA max (p5) |
| Output capacitor C53 | 1 µF X7R | 0.1–10 µF stable, ESR ≤ 0.4 Ω (p6) |
| Input headroom on +3V3A | 3.185 V min (TPS62162 −3.5 %) − 3.0 V − 0.12 V dropout = 65 mV | > 0; the 0.12 V dropout is specified at 5 mA (p5), and the actual load is 0.1 mA |

The divider filter capacitors C24 and C28 sit behind 22–31 kΩ, so the reference does not
see them as output capacitance.

**U4 INA296A3, DDF SOT-23-8.** Source: SBOSA04D Table 5-1, pp. 2–3.

| Pin | Name | Net |
|---|---|---|
| 1 | IN− | VOUT (Kelvin at R10, output side) |
| 2 | GND | GND |
| 3 | REF2 | CSA_REF |
| 4 | NC | GND (p2: "Reserved. Connect to ground.") |
| 5 | OUT | ISNS_RAW → R20 (ISNS) and R21 (ISNS_BLK) |
| 6 | VS | +3V3A, C23 |
| 7 | REF1 | CSA_REF (REF1 = REF2 = 0.825 V sets the zero-current output) |
| 8 | IN+ | L_SH (Kelvin at R10, inductor side). The p2 rule is "bus-voltage side" for high-side use: current from L to VOUT reads positive. |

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
| 3 | Q̅ | EN_PWM (U3 1B, 2B) |
| 4 | GND | GND |
| 5 | Q | FAULT (R25 → connector, D4/R26) |
| 6 | C̅L̅R̅ | LATCH_CLR_N (R24 pull-up) |
| 7 | P̅R̅E̅ | PRE_N |
| 8 | VCC | +3V3, C31 |

## 4. Output OVP and input-OV sensing

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| R28, R29 | VOUT_OVP divider (separate from the control divider) | 100 kΩ / 10 kΩ 0.1 % | — | R_0603 | ratio 1/11; 21 V (V_set,max + 1 V) → 1.91 V |
| C33 | VOUT_OVP filter | 1 nF C0G | — | C_0402 | **ASSUMPTION**; 9.1 kΩ Thevenin → 17.5 kHz |
| U9 | Fixed 22 V OVP comparator | LMV7235 (open drain) | TI LMV7235 (DBV) | SOT-23-5 | shortlist §6 |
| R30, R31 | OVP_THR divider | 13 kΩ / 20 kΩ 0.1 % | — | R_0603 | `ovp_fixed()`: 2.000 V → trip 22.0 V |
| C34 | OVP_THR filter | 100 nF | — | C_0603 | **ASSUMPTION** |
| R32 | OVP_N pull-up | 10 kΩ | — | R_0402 | `r_pullup` |
| C35 | U9 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R33 | VIN_SNS divider top | 16 kΩ 0.1 % | — | R_1206 (0.17 W at the 53.3 V clamp) | `vin_sense()` (see below) |
| R34 | VIN_SNS divider bottom | 1 kΩ 0.1 % | — | R_0603 | 941 Ω Thevenin |
| C36 | VIN_SNS pin reservoir | 22 nF C0G/X7R | — | C_0603 | `vin_adc()`: ≥ C_sh × 2¹² for ≤ 1 LSB charge-share error; pole 7.7 kHz |

**VIN_SNS divider** (`vin_sense()`):

| Input voltage | VIN_SNS |
|---|---|
| 31 V (firmware OVP) | 1.82 V |
| 32 V (COMP7 trip) | 1.88 V |
| 51 V | 3.0 V: ADC full scale with a 3.0 V VREF+ (REF35300) |
| 53.3 V (TVS clamp) | 3.14 V: above a 3.0 V VREF+, so the reading **clips**; still ≤ 3.3 V, so the pin is safe with no injection |

**ADC source impedance** (`adc_source()`, `vin_adc()`):

* The ADC does not see the 170 kΩ series total of the first divider; it sees the
  Thevenin resistance. That was 9.4 kΩ before and is 941 Ω after scaling the divider
  10× down.
* The 22 nF pin capacitor is a charge reservoir. The worst full-scale kick from the
  sample capacitor is 0.68 mV (0.93 LSB at 3.0 V VREF), so the sampling time only has
  to settle the ADC's internal resistance.
* The average-current error is 0.14 mV (0.19 LSB) at the 5 kHz VIN_SNS rate limit.
  The RC recovers between conversions: 5τ = 104 µs < 200 µs.
* Firmware must sample VIN_SNS at ≤ 5 kHz (`f_vin_sample_max`).
* C_sh = 5 pF is **UNVERIFIED** (DS12288 ADC table, S-15).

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
| U10 | 24 → 12 V buck | LMR36015-Q1, 2.1 MHz, adjustable, spread spectrum ±4 %, FPWM | TI LMR36015FSCQRNXRQ1 | VQFN-HR-12 (RNX), land pattern S-10 | SNVSAY8D p4; D-17 |
| C40, C41 | U10 input | **PLACEHOLDER** 2 × 4.7 µF 50 V X7R (same part as C3) | GRM32ER71H475KA88L | C_1210 | datasheet table not read (S-6) |
| C42 | U10 BOOT | 100 nF | — | C_0402 | p4: "high-quality 100-nF capacitor" BOOT–SW |
| C43 | U10 VCC | 1 µF | — | C_0603 | p4: "high-quality 1-µF capacitor" VCC–GND |
| R40, R41 | U10 FB divider | 110 kΩ / 10 kΩ 1 % | — | R_0402 | `aux12()`: 12.0 V; V_FB 0.985 / 1 / 1.015 V (SNVSAY8D p7) |
| L2 | U10 inductor | 6.8 µH, I_sat ≥ 2 A | **UNVERIFIED** part | TBD | `aux12()`: 7.26 µH for 30 % of 1.5 A; 6.8 µH gives 0.48 A at 28 V, 0.65 A at 53.3 V |
| C44, C45 | U10 output | **PLACEHOLDER** 2 × 22 µF 25 V X7R | **UNVERIFIED** | C_1210 | S-6 |
| U11 | 12 → 3.3 V buck | TPS62162 (fixed 3.3 V) | TI TPS62162DSG (DSG) | WSON-8 2×2 with EP, land pattern S-10 | SLVSAM2E p4: the fixed 3.3 V option exists in DSG only |
| C46 | U11 input | **PLACEHOLDER** 10 µF 25 V X7R | — | C_0805 | S-6 |
| L3 | U11 inductor | **PLACEHOLDER** 2.2 µH | **UNVERIFIED** | TBD | S-6 |
| C47 | U11 output | **PLACEHOLDER** 22 µF 10 V X7R | — | C_0805 | S-6 |
| FB1, C48 | +3V3A filter | ferrite bead + 10 µF | bead **UNVERIFIED** | 0603 / C_0805 | spec §11 (analog-supply filter) |
| D5, R42 | PWR LED (green) on +3V3 | LED + 1 kΩ | LED **UNVERIFIED** | LED_0603 / R_0402 | spec §11 |
| RT1–RT3 | NTC_HS, NTC_LS, NTC_L | 10 kΩ NTC | **UNVERIFIED** (B value not chosen) | R_0603 | spec §11 |
| R43–R45 | NTC fixed resistors | 10 kΩ 0.1 % | — | R_0603 | `r_ntc_fix`: 1.65 V at 25 °C (NTC to +3V3A, fixed R to GND) |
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
| 9 | EN | VIN ("can be connected directly to VIN") |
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
| U12 | Threshold reference (fitted, D-19); optional ADC reference | REF35300 (3.0 V) | TI REF35300QDBVR | SOT-23-6 | shortlist §11; loading checked in §3 |
| C52 | U12 VIN decoupling | 100 nF X7R | — | C_0402 | SNAS809C p6: C_IN ≥ 0.1 µF |
| C53 | U12 output capacitor | 1 µF X7R (ESR ≤ 0.4 Ω) | — | C_0603 | SNAS809C p6: 0.1–10 µF stable |
| R46 | U12 → CN10-7 (VREF+) link, **DNP** | 0 Ω | — | R_0603 | D-11: needs JP8 removed on the Nucleo |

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
| CN7-28 | VOUT_SNS | PA0 ADC12_IN1 | R13/C21 |
| CN10-15 | VOUT_OVP | PA7 COMP2_INP + ADC2_IN4 | R28/R29/C33 |
| CN10-28 | VIN_SNS | PB14 COMP7_INP + ADC1_IN5 | R33/R34/C36 |
| CN7-35 | NTC_HS | PC2 ADC12_IN8 | RT1/R43/C49 |
| CN7-37 | NTC_LS | PC3 ADC12_IN9 | RT2/R44/C50 |
| CN7-32 | NTC_L | PA4 ADC2_IN17 | RT3/R45/C51 |
| CN10-7 | VREF_EXT (DNP R46) | VREF+ | U12 |
| CN10-9, CN10-20, CN7-8, CN7-19, CN7-20, CN7-22 | GND | — | ground plane |
| CN10-32 | GND (AGND) | — | ground plane at the analog group |
| CN7-16 (3V3) | **not connected** | — | the two 3.3 V regulators must not fight |

U12 is placed on the analog side next to U5 and R22. It is listed here only because of
the optional VREF+ link.

**U12 REF35300, DBV SOT-23-6.** Source: SNAS809C Table 5-1, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | GND | GND |
| 2 | GND | GND (p3: shorted to pin 1 internally) |
| 3 | EN | +3V3A |
| 4 | VIN | +3V3A, C52 |
| 5 | NR | not connected (p3: "can be left floating") |
| 6 | VREF | VREF3: R18, R22, C53, and R46 (DNP) → VREF_EXT |

---

## 7. Open items

None of these blocks a value on this page: each has a placeholder, an UNVERIFIED mark,
or a DNP part. The table says which items are closed.

| # | Item | Blocks | Action |
|---|---|---|---|
| S-1 | ~~Reverse polarity blows F1~~ **closed**: SMBJ33CA (bidirectional, V_WM 33 V) does not conduct at −28 V; same clamp 53.3 V. VIN_SNS and U10 sit after Q3, so they never see the reversed input. | — | D-16 |
| S-2 | Q3 as ISC060N06NM6: V_GS(max) and inrush SOA not checked | Q3 | Read the ISC060N06NM6 SOA page and LM74700 gate-drive voltage. |
| S-3 | LM74700 VCAP value, and which node its second terminal joins | C1 | Read the SNOSD17G application section. |
| S-4 | LATCH_CLR_N held low **during** a fault: P̅R̅E̅ = C̅L̅R̅ = 0 drives Q and Q̅ both high on a 74-type flip-flop, so EN_PWM would be high. HRTIM FLT1 still sees FAULT high. | none (firmware rule) | Firmware pulses CLR only. Optionally gate C̅L̅R̅ with PRE_N later. |
| S-5 | The ISNS RC (22 ns) is not in the D.5 sampling-lag model | none | Add τ_ISNS to the D.5 lag if the RC stays. |
| S-6 | Frequency, V_FB and min on-time **closed** (D-17). Still open: recommended input/output capacitors for U10 and U11, and U11's inductor | aux placeholders | Read SNVSAY8D / SLVSAM2E application pages (U10 example: 2 × 15 µF, 3.3 µH at 5 V / 2.1 MHz, p32). |
| S-7 | Thresholds **closed** (D-19): VTRIP and CSA_REF now come from the REF35300 (trip 6.13 A worst). Still open: the Nucleo ADC uses its own VREF+ (D-11), so ISNS is not ratiometric to CSA_REF | offset calibration only | Measure VREF+ (CN10-7); firmware calibrates the zero-current offset. |
| S-8 | REF35300 capacitors and divider loading **closed** (D-19). Still open: driving the Nucleo VREF+ through R46 adds the ADC's dynamic reference load, not checked | R46 (DNP) | Check against the DS12288 VREF+ current before fitting R46. |
| S-9 | INA296 maximum capacitive load (D-04) | none (R20, R21 isolate) | Read SBOSA04D. |
| S-10 | IC land patterns (VSON-10, VQFN-HR-12, WSON-8, SOT-23-8) not checked against the mechanical pages | layout | Check when creating the footprints. |
| S-11 | Output polymer capacitor still has no part (shortlist §8) | C15/C16 | Part search. |
| S-12 | Connectors, fuse, NTC, LEDs, ferrite bead, Schottky diodes, aux inductors: no part chosen | parts only | Choose during the KiCad entry. |
| S-13 | TPS62162 EN at 12 V: abs-max not read | U11 EN | Read SLVSAM2E abs-max; use a divider if needed. |
| S-14 | **VOUT_SNS ADC loading** (spec values 56 k / 10 k + 100 Ω / 1 nF, 8.6 kΩ source): sampled at 200 kHz, the worst full-scale kick is 20 LSB and the average-current error is 35 LSB (≈ 26 mV at the pin, 0.17 V at the output), if the ADC sample capacitor is shared with other channels. VOUT_OVP (1 nF, 9.1 kΩ) has the same 20 LSB kick. | control accuracy | Give VOUT_SNS a dedicated ADC (sample capacitor stays near its voltage), or increase C to ≥ 22 nF and recheck the 18.5 kHz loop pole (§8 model), or buffer. Decide in Phase 2b. |
| S-15 | STM32G474 ADC sample capacitor 5 pF and internal R not read (DS12288 ADC table) | none | Read DS12288; rerun `adc_source()`. |
