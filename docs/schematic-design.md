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
| CSA_REF | 0.825 V REF-buffer output |
| VTRIP | 2.321 V OCP threshold |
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

---

## 1. Input protection

| Ref | Function | Value | Part | Footprint | Basis |
|---|---|---|---|---|---|
| J1 | Input connector | 2-pin, ≥ 10 A | **UNVERIFIED** (not chosen) | TBD | — |
| F1 | Fuse | T6.3 A slow-blow | **UNVERIFIED** part / holder | 5×20 mm holder or SMD, TBD | spec §6 (fuse) |
| D1 | TVS | SMBJ33A | Bourns SMBJ33A | Diode_SMD:D_SMB | shortlist §9 |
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
| R18, R19 | CSA REF divider | 30 kΩ / 10 kΩ 0.1 % | — | R_0603 | `csa_ref()` = 0.825 V |
| C24 | REF divider filter | 100 nF C0G/X7R | — | C_0603 | **ASSUMPTION** (τ = 0.75 ms) |
| C25 | U5 decoupling | 100 nF | — | C_0402 | **ASSUMPTION** |
| R20, C26 | ISNS RC to ADC / COMP1 | 100 Ω, 220 pF C0G | — | R_0402 / C_0402 | `isns_tau()` = 22 ns ≤ 0.2 × τ_CSA (145 ns) |
| R21, C27 | Leading-edge blanking | 150 Ω, 1 nF C0G | — | R_0402 / C_0402 | `blanking_tau()` = 0.15 µs = D.2 chain value |
| U6 | OCP comparator | TLV3201 | TI TLV3201AIDBV (DBV) | SOT-23-5 | shortlist §6 |
| R22, R23 | VTRIP divider | 10 kΩ / 23.7 kΩ 0.1 % (E96) | — | R_0603 | `ocp_threshold()`: VTRIP 2.321 V → I_trip 5.98 A (target 6 A) |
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

**D.2 with the Rev A chain** (`primary_parts()`; fault-OR gate added this session):
total delay 0.491 µs, worst-case peak 6.70 A < 8 A < Isat 16.7 A (`test_schematic.py`).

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
| R33, R34 | VIN_SNS divider | 160 kΩ / 10 kΩ 0.1 % | — | R_0603 | `vin_sense()` (see below) |
| C36 | VIN_SNS filter | 1 nF C0G | — | C_0402 | pole 16.9 kHz |

**VIN_SNS divider** (`vin_sense()`):

| Input voltage | VIN_SNS |
|---|---|
| 31 V (firmware OVP) | 1.82 V |
| 32 V (COMP7 trip) | 1.88 V |
| 53.3 V (TVS clamp) | 3.14 V, still ≤ 3.3 V, so no pin injection |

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
| U10 | 24 → 12 V buck | LMR36015, 400 kHz variant | TI LMR36015 (RNX); exact ordering code **UNVERIFIED** | VQFN-HR-12 (RNX), land pattern S-10 | shortlist §10 |
| C40, C41 | U10 input | **PLACEHOLDER** 2 × 4.7 µF 50 V X7R (same part as C3) | GRM32ER71H475KA88L | C_1210 | datasheet table not read (S-6) |
| C42 | U10 BOOT | 100 nF | — | C_0402 | p4: "high-quality 100-nF capacitor" BOOT–SW |
| C43 | U10 VCC | 1 µF | — | C_0603 | p4: "high-quality 1-µF capacitor" VCC–GND |
| R40, R41 | U10 FB divider | 110 kΩ / 10 kΩ 1 % | — | R_0402 | `aux12()`: 12 V **only if V_FB = 1.0 V (UNVERIFIED)** |
| L2 | U10 inductor | 33 µH | **UNVERIFIED** part | TBD | `aux12()`: ripple 0.52 A at 28 V (35 % of 1.5 A; 38 µH for 30 %) |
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

**U10 LMR36015, RNX VQFN-HR-12.** Source: SNVSB49D Pin Functions, p4.

| Pin | Name | Net |
|---|---|---|
| 1, 11 | PGND | GND |
| 2, 10 | VIN | VIN, C40/C41 |
| 3 | NC | SW_12 (p4: connect SW to NC on the PCB) |
| 4 | BOOT | C42 to SW_12 |
| 5 | VCC | C43 to GND (no external load) |
| 6 | AGND | GND |
| 7 | FB | R40/R41 tap |
| 8 | PG | not connected (p4: "can be open or grounded") |
| 9 | EN | VIN (p4: "can be connected directly to VIN") |
| 12 | SW | SW_12 → L2 |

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
| U12 | External ADC reference, **DNP** | REF35300 (3.0 V) | TI REF35300QDBVR | SOT-23-6 | shortlist §11, C-7; drive capability **UNVERIFIED** |
| C52 | U12 VIN decoupling, DNP | **UNVERIFIED** | — | C_0402 | S-8 |
| C53 | U12 output capacitor, DNP | **UNVERIFIED** | — | C_0603 | S-8 |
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

**U12 REF35300, DBV SOT-23-6 (DNP).** Source: SNAS809C Table 5-1, p3.

| Pin | Name | Net |
|---|---|---|
| 1 | GND | GND |
| 2 | GND | GND (p3: shorted to pin 1 internally) |
| 3 | EN | +3V3A |
| 4 | VIN | +3V3A, C52 |
| 5 | NR | not connected (p3: "can be left floating") |
| 6 | VREF | VREF_EXT, C53 → R46 |

---

## 7. Open items

None of these blocks a value on this page: each has a placeholder, an UNVERIFIED mark,
or a DNP part.

| # | Item | Blocks | Action |
|---|---|---|---|
| S-1 | **Reverse polarity blows F1.** D1 (unidirectional SMBJ33A) sits before Q3, so a reversed input forward-biases D1 and blows the fuse (the block-diagram order in spec §6). | fuse life only | Accept, move D1 after Q3, or use SMBJ33CA. Decide before layout. |
| S-2 | Q3 as ISC060N06NM6: V_GS(max) and inrush SOA not checked | Q3 | Read the ISC060N06NM6 SOA page and LM74700 gate-drive voltage. |
| S-3 | LM74700 VCAP value, and which node its second terminal joins | C1 | Read the SNOSD17G application section. |
| S-4 | LATCH_CLR_N held low **during** a fault: P̅R̅E̅ = C̅L̅R̅ = 0 drives Q and Q̅ both high on a 74-type flip-flop, so EN_PWM would be high. HRTIM FLT1 still sees FAULT high. | none (firmware rule) | Firmware pulses CLR only. Optionally gate C̅L̅R̅ with PRE_N later. |
| S-5 | The ISNS RC (22 ns) is not in the D.5 sampling-lag model | none | Add τ_ISNS to the D.5 lag if the RC stays. |
| S-6 | LMR36015 / TPS62162 recommended input/output capacitors and inductors, V_FB of the LMR36015, and the 400 kHz switching frequency, which sits on the 2nd harmonic of 200 kHz (spec §6) | aux placeholders | Read the datasheet application pages; consider the 1 MHz variant or synchronising. |
| S-7 | VTRIP and CSA_REF are ratiometric to the power-board +3V3, but the Nucleo ADC uses VREF+ (D-11) | accuracy, not values | Measure VREF+ (CN10-7); rescale if it is 2.5 / 3.25 V. |
| S-8 | REF35300 drive capability into VREF+ and its capacitors | U12 (DNP) | Read SNAS809C application pages. |
| S-9 | INA296 maximum capacitive load (D-04) | none (R20, R21 isolate) | Read SBOSA04D. |
| S-10 | IC land patterns (VSON-10, VQFN-HR-12, WSON-8, SOT-23-8) not checked against the mechanical pages | layout | Check when creating the footprints. |
| S-11 | Output polymer capacitor still has no part (shortlist §8) | C15/C16 | Part search. |
| S-12 | Connectors, fuse, NTC, LEDs, ferrite bead, Schottky diodes, aux inductors: no part chosen | parts only | Choose during the KiCad entry. |
| S-13 | TPS62162 EN at 12 V: abs-max not read | U11 EN | Read SLVSAM2E abs-max; use a divider if needed. |
