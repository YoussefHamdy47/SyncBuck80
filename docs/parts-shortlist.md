# SyncBuck-80 — Critical parts shortlist (Phase 1)

Each value below was read from the datasheet named in the **Source** column. A page
number is given wherever the extracted text showed one. Values that could not be
checked against a datasheet are marked **UNVERIFIED**; values derived by us are marked
**ASSUMPTION**. No part numbers or values are invented: where nothing suitable was
found, the gap is listed rather than filled.

**Stock and lifecycle.** Checked on DigiKey on 2026-12-07. Mouser (timeout), LCSC (empty
page) and Octopart (HTTP 403) could not be queried, so any part without a DigiKey line
is **NOT CHECKED**. Recheck everything before ordering.

The primary of each group feeds `primary_parts()` in
`calculations/syncbuck/params.py`.

---

## 1. Power MOSFETs (high and low side)

Requirements (spec §4.5): $V_{DS}$ ≥ 60 V (80 V fallback), $R_{DS(on)}$ ≤ 7 mΩ at 10 V,
low $Q_g$ and $Q_{rr}$, $V_{GS(th),min}$ ≥ 2 V (Miller turn-on margin), 5×6 mm package.

| Part | $V_{DS}$ | $R_{DS(on)}$ typ/max @10 V | $Q_g$ typ/max | $C_{oss}$ typ/max | $Q_{oss}$ | $Q_{rr}$ | $V_{GS(th)}$ min/typ/max | Source | Stock / lifecycle | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| **Infineon ISC060N06NM6** | 60 V | 5.1 / 6.0 mΩ | 12.4 / 15.5 nC | 330 / 430 pF @30 V | 20 / 27 nC | 10/20 nC @100 A/µs; 45/90 nC @1000 A/µs | 2.1 / 2.7 / 3.3 V | DS Rev 2.1, PG-TDSON-8, p5–6 | DigiKey 3,882, Active | **Primary** |
| TI CSD18563Q5A | 60 V | 5.7 / 6.8 mΩ | 15 / 20 nC | 280 / 364 pF | 36 nC | 63 nC | 1.7 / 2.0 / 2.4 V | SLPS444C p3 | NOT CHECKED | Alternate: $V_{th,min}$ 1.7 V < 2 V |
| Infineon BSC097N06NS | 60 V | 8.0 / 9.7 mΩ | 12 / 15 nC | 210 / 263 pF | — | 30 nC | — | DS Rev 2.3 | TATMA1 **obsolete**; ATMA1 0 stock | Rejected: > 7 mΩ |
| **Infineon BSC072N08NS5** (80 V fallback) | 80 V | 6.2 / 7.2 mΩ | 24 / 29 nC | 280 / 360 pF @40 V | 29 / 39 nC | 37 / 73 nC | 2.2 / 3.0 / 3.8 V | DS Rev 2.1 (2019-11-13) p4–5 | DigiKey 53,041 | **80 V primary** |
| TI CSD19534Q5A | 100 V | 12.6 / 15.1 mΩ | 17 / 22 nC | — | — | 134 nC | — | datasheet | NOT CHECKED | Rejected: $R_{DS}$, $Q_{rr}$ |

* **60 V vs 80 V.** D.3 gives 53.3 V TVS clamp + ≈11 V ring = 64 V of dynamic stress.
  The 60 V part relies on the ring being smaller in practice (T-07). The 80 V
  BSC072N08NS5 costs ≈ +0.1 W (Qg 29 vs 15.5 nC; Qrr) and 7.2 mΩ max is right at the
  limit. Keep both footprints-compatible (both are 5×6 SuperSO8/TDSON-8 class).
* $R_{DS(on)}$ at temperature: the package uses 1.5 × 6.0 mΩ = 9.0 mΩ (**ASSUMPTION**:
  read the normalised $R_{DS(on)}(T_j)$ diagram).

## 2. Gate driver

| Part | Key values | Source | Stock | Verdict |
|---|---|---|---|---|
| **TI UCC27282** (DRC VSON-10 for EN) | Prop. delay 16 / 30 ns typ/max; matching 1 / 7 ns; tR 12 ns, tF 10 ns @1.8 nF; min pulse 20 ns; **EN→disable $t_{DIS}$ 1.5 µs typ, $t_{EN}$ 18 µs**; EN thresholds 1.54/2.0 V rising, 0.7/1.21 V falling, 250 kΩ pulldown; boot diode VF 0.88/1.0 V @80 mA, RD 1.5/2.5 Ω; IHB 0.2/0.4 mA; VDD UVLO rising 4.7/5.0/5.4 V; VDD 5.5–16 V; HS slew 50 V/ns; input interlock | SNVSAQ5B (May 2022) p5–6 | UCC27282DRCR **0 stock**, lead date 27 Jan 2027 | **Primary**, but stock is a risk |
| Other 100 V half-bridge drivers (e.g. TI LM5108, UCC27211A) | — | **UNVERIFIED** (datasheets not read) | NOT CHECKED | Check in winter break as second source |

**Consequence for D.2:** EN is too slow for overcurrent shutdown. The fault latch gates
HI and LI through an SN74LVC2G08 (§6 below), so turn-off uses the 30 ns input path.
EN stays useful for a slow, safe enable at power-up.

## 3. Inductor (33 µH, $I_{sat}$ ≥ 8 A, DCR ≤ 25 mΩ)

| Part | L | DCR typ/max | $I_{sat}$ | $I_{rms}$ | SRF | Source | Stock | Verdict |
|---|---|---|---|---|---|---|---|---|
| **Coilcraft XAL1510-333** | 33 µH ±20 % | 18.7 / 20.0 mΩ | 16.7 A | 8.6 A (20 °C rise), 12 A (40 °C) | 5.8 MHz | Doc 947, rev 05/04/26, p1 | NOT CHECKED | **Primary** |
| Bourns SRP1770TA-330M | 33 µH | 38 / 44 mΩ | 15 / 20 A | 10.7 A | — | REV 06/24 | 112 | Rejected: DCR |

Core and AC loss for the XAL1510 should come from the Coilcraft loss calculator. The
package scales the spec's 0.15 W (**ASSUMPTION**).

## 4. Current-sense shunt (5 mΩ, ≥ 1 W, TC ≤ 50 ppm/°C target)

| Part | Power | TCR | Notes | Source | Verdict |
|---|---|---|---|---|---|
| **Isabellenhütte BVT-I-R005-1.0** | 2.5 W at 70 °C, 1.5 W at 100 °C | 0 ± 50 ppm/K (20–60 °C) | < 2 nH, ISAOHM, AEC-Q200; land = CSS2H land | Nov-2025 p1, p3 (ratings), p2 (land), p5 (pulse) | **Primary** (D-39; Digi-Key ~9.6k in stock per search snapshot 2026-12-12, confirm at order) |
| Thin Film Tech D1MPAC2512QR005FA-T4 | 3 W | ±50 ppm/°C (code 'Q', UNVERIFIED) | 2-terminal metal strip; land not checked | not on file | Alternate (Digi-Key ~11k per search snapshot) |
| Bourns CSS2H-2512K-5L00F | 2.5 W | ±75 ppm/°C incl. terminals | < 5 nH | REV 01/26 p1 | Was primary: Digi-Key out of stock, no backorders (2026-12-12) |
| Vishay WSL2512 5 mΩ | 1 W | ±110 ppm/°C component (5–6.9 mΩ); element < 20 ppm/°C | 2-terminal; element TC only with Kelvin pads | doc 30100 | Alternate |
| Vishay WSK2512 (4-terminal) | — | — | — | **UNVERIFIED** | Candidate to read |

Neither verified part meets ≤ 50 ppm/°C. D.6 shunt drift becomes 0.45 % (CSS2H, 60 °C
rise) instead of 0.30 %. Mitigation: Kelvin footprint plus a hot calibration point, or a
4-terminal part.

## 5. Current-sense amplifier (G = 50 V/V, bidirectional, REF 0.825 V)

| Part | BW | $V_{OS}$ typ/max | Gain error | Swing to VS typ/max | Other | Source | Stock | Verdict |
|---|---|---|---|---|---|---|---|---|
| **TI INA296A3** | 1.1 MHz | ±3 / ±10 µV | ±0.015 % max | VS−0.07 / VS−0.2 V | | SBOSA04D p5–6 | DigiKey 4,886 | **Primary** |
| TI INA241A3 | 1.1 MHz | ±3 / ±10 µV | ±0.015 % max | VS−0.07 / VS−0.2 V | SR 8 V/µs, settle 1 µs, Cload ≤ 1 nF, VCM −5…110 V | SBOSA30D p5–6 | 0 (lead date 25 Jan 2027) | Alternate |
| TI INA240A2 (spec part) | **400 kHz typ** (no min) | ±5 / ±25 µV; drift ±50/±250 nV/°C | ±0.05 / ±0.20 % | VS−0.05 / **VS−0.2 V** | SR 2 V/µs, settle (0.5 %) 9.6 µs, Cload ≤ 1 nF, VCM −4…80 V, REF needs low-Z source | SBOS662C p5, p12–15 | INA240A2PWR 0 (lead date 15 Apr 2027) | Rejected: stock, slower |

The INA240 REF pins must be driven from a low-impedance source; a plain divider is not
recommended for single-ended output (SBOS662C p12–15). Hence the REF buffer below.

## 6. OCP comparator, fault latch, gating

| Function | Part | Key value | Source | Verdict |
|---|---|---|---|---|
| OCP comparator | **TI TLV3201** | push-pull, tPD 40 / 50 ns typ/max @20 mV overdrive | SBOS561C | **Primary** |
| OCP comparator | TI TLV3501 | push-pull, 4.5 ns | SBOS321E | Alternate (faster, more power, layout-sensitive) |
| OVP comparator (22 V output) | TI LMV7235 | open-drain, 75 ns (87 ns @50 mV) | SNOS532O | Fine for OVP; too slow for OCP |
| Fault latch | **TI SN74LVC1G74** | tpd ≤ 5.9 ns @3.3 V | SCES794G | **Primary** |
| HI/LI gating | **TI SN74LVC2G08** | tpd ≤ 4.7 ns @3.3 V | SCES198N | **Primary** |
| Fault OR | SN74LVC1G08 / 1G11 | — | **UNVERIFIED** | To choose with schematic |

STM32G474 internal comparators (16.7 / 31 ns typ/max, DS12288 Table 79 p163) feed HRTIM
faults directly (analog COMP→output 16/31 ns, Table 60 p135). They act as the second,
independent OCP path.

## 7. REF buffer (0.825 V for the CSA)

| Part | Key values | Source | Verdict |
|---|---|---|---|
| **TI OPA320** | 20 MHz GBW, $V_{OS}$ 40 / 150 µV | SBOS513F | **Primary** |
| TI TLV9061 | 10 MHz, ±0.3 mV | SBOS839N | Alternate (cheaper; 0.3 mV = 1.2 mA at 0.25 V/A) |

## 8. Capacitors

| Position | Candidate | Values | Source | Verdict |
|---|---|---|---|---|
| Input bulk 220 µF ≥ 35 V, ESR 0.1–0.5 Ω | Panasonic **EEU-FR1J221L (63 V)**, was EEU-FR1H221 (50 V) | Panasonic FR-A catalog ABA0000C1259 (industrial.panasonic.com/cdbs/www-data/pdf/RDF0000/ABA0000C1259.pdf): no surge rating (p1); model page (industrial.panasonic.com/sa/products/pt/aluminum-cap-lead/models/EEUFR1J221L): 10 × 25 mm, 1.5 A @100 kHz, 33 mΩ (**UNVERIFIED**, from search summary) | — | D-25: rated ≥ 53.3 V clamp; fit an $R_d$ footprint (0 Ω default) |
| Input ceramics 6 × 4.7 µF **100 V** X7S 1210 (also C40/C41) | TDK C3225X7S2A475K200AB (was Murata GRM32ER71H475KA88L, 50 V) | TDK product page (product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=C3225X7S2A475K200AB): 4.7 µF ±10 %, 100 V, X7S, 3.2 × 2.5 × 2.0 mm, not AEC-Q200; DC-bias graph **not read**, model kept at 2 µF @24 V (ASSUMPTION, S-19) | — | D-25 |
| Output ceramics 4 × 10 µF 50 V X7R 1210 | Murata GRM32ER71H106KA12L | derating curve **UNVERIFIED** (model: 5 µF @20 V) | — | Primary pending curve check |
| Output polymer 2 × 220 µF 35 V, 15 mΩ | KEMET **A785MN227M1VLAS023** | `c15-kemet-a785.pdf` p7: 220 µF, 35 V, 23 mΩ (100 kHz 20 °C), 3.0 A rms at 125 °C, 10 × 10.2 mm; land p11. A785MW227M1HLAS015 is 50 V, 10 × 16.5 mm | — | D-38 (H1) |

ESR window check (D.7, 1 m and 2 m cable, 30 mΩ/m): every ESR from 10 mΩ to about
1.6 Ω keeps ≥ 15 dB margin. Even with a 5 mΩ/m cable a 10 mΩ bulk part keeps ≈ 25 dB.
In this model the 220 µF capacitance, not its ESR, keeps the impedance far below
$|R_{in}|$, so the spec's 0.1–0.5 Ω window is conservative rather than required. The
upper limit (≈ 1.6 Ω, e.g. a cold electrolytic) is the one to respect.

## 9. Input protection

| Function | Part | Values | Source | Verdict |
|---|---|---|---|---|
| TVS | **Bourns SMBJ33CA** (bidirectional; D-16) | VWM 33 V; VBR 36.7 / 40.6 V @1 mA; IR 1 µA; VC 53.3 V @11.3 A (same row as SMBJ33A) | REV 09/20 p2 | **Primary** |
| TVS | Bourns SMBJ33A (unidirectional) | same values | REV 09/20 p2 | Replaced: a reversed input would blow F1 |
| Ideal-diode controller | TI LM74700-Q1 | 3.2–65 V operating, −65 V reverse | SNOSD17G | Replaced by LM74800-Q1 (D-33): no inrush control, no OV cut-off |
| Ideal diode + load disconnect | **TI LM74800-Q1** (DRR WSON-12) | A to GND −60…65 V (ROC p4); V(OVR) / V(UVLOR) 1.195 / 1.231 / 1.267 V, V(OVF) 1.13 V, V(UVLOF) 1.132 V (p5); OV / EN leakage 200 nA max (p5–6); HGATE source 39 / 55 / 75 µA, sink 168 mA min (p6); gate drive 10–14.5 V, FET V_GS ≥ 15 V (p6, p24); CAP ≥ 0.1 µF and ≥ 10 × ΣC_iss (p4, p23); inrush C_dVdT = I_HGATE × C_out / I_inrush (Eq. 2 p16) | SNOSD95C (Dec 2020), `docs/datasheets/lm7480-q1.pdf` | **Primary** |
| Load-disconnect FET Q4 (D-35) | **Nexperia PSMN4R8-100YSE** (LFPAK56E, SOT1023) | 100 V, V_GS ±20 V (p3); pins 1–3 S, 4 G, mb D (p2); DC SOA at T_mb 25 °C: 19.2 A at 10 V, 4.71 A at 32.5 V, I ∝ V^−1.19 (p4 Fig. 3, from the PDF vector path); P_der linear to 0 at 175 °C (p3 Fig. 1); R_th(j-mb) 0.51 K/W max (p5); V_GS(th) 2–3.6 V, C_iss 8.29 nF max (p6) | Nexperia data sheet 25 June 2021, `docs/datasheets/q4-psmn4r8-100yse.pdf` | **Primary** |
| C_dVdT C63 (D-35) | 100 nF 100 V C0G ±5 % 1210 (candidate TDK C3225C0G2A104J230AA) | class-1 dielectric: no DC-bias loss; check computed with −50 % anyway | **UNVERIFIED**: product page and catalog returned 403 | candidate |
| Fuse F1 | **Vishay MFU1206FF06300P500** | 6.3 A very quick acting, 63 V DC, 50 A breaking (p1, p5); continuous 0.7 × I_R (p1), rating factor 100 % to 85 °C (p6); I²t 0.516 A²s (p5); land pattern p3. The 5 A part fails (3.5 A < 3.73 A) | Vishay doc 28747 (11-Mar-13), `docs/datasheets/fuse-vishay-mfu.pdf` | **Primary** (D-34); source short-circuit current ≤ 50 A and hot-plug I²t UNVERIFIED |

## 10. Auxiliary supplies

| Function | Part | Values | Source | Verdict |
|---|---|---|---|---|
| 24 V → 12 V (driver VDD) | **TI LMR36015FSCQRNXRQ1** (LMR36015-Q1, D-17) | 2.1 MHz (1.95–2.35), ±4 % spread spectrum, FPWM, t_ON-MIN 55 / 83 ns, V_FB 0.985 / 1 / 1.015 V | SNVSAY8D p4, p7–9 | **Primary** |
| 24 V → 12 V | TI LMR36015 (non-Q1) | 400 kHz / 1 MHz only, no SYNC pin | SNVSB49D p3–4 | Replaced: both frequencies are 200 kHz harmonics |
| 24 V → 12 V | TI LM5164 | 100 V in, 1 A, COT up to 1 MHz | SNVSAU4D | Alternate (more headroom on input) |
| 12 V → 3.3 V | **TI TPS62162** (fixed 3.3 V, DSG; D-15) | 3–17 V in, 1 A; VOUT ±3 % PWM, −3.5 / +4 % power save; PG 92 / 95 / 98 % rising | SLVSAM2E p4, p6, p10 | **Primary** |

## 11. Voltage reference (external ADC reference, C-7)

| Part | Values | Source | Verdict |
|---|---|---|---|
| **TI REF35250** (was REF35300) | 2.5 V ±0.05 %, 12 ppm/°C max (SOT-23), 650 nA; I_L −5…+10 mA (p4); load reg 60 ppm/mA max; line reg 120 ppm/V max (VREF ≥ 2.5 V); VDO 120 mV @5 mA; C_L 0.1–10 µF, ESR ≤ 0.4 Ω (p5–6); all specs at VIN = VREF + 0.5 V (p5) | SNAS809C | **Fitted** (D-19, D-21) as the OCP-trip / CSA-REF threshold source. REF35250QDBVR listed in the p3 device table. VREF+ transient drive still unchecked (S-8) |
| TI REF5030, TI REF3430, ADI ADR4530 | — | **UNVERIFIED** (datasheet downloads failed) | Read in winter break |

Note: on the Nucleo-G474RE, VREF+ comes by default from an on-board TL1431 through JP8
(UM2505 Rev 7 §7.6.3 p24). See `nucleo-interface.md`.

---

## Primary-part summary (fed into `primary_parts()`)

| Group | Primary |
|---|---|
| FETs | ISC060N06NM6 (80 V fallback BSC072N08NS5) |
| Driver | UCC27282 DRC (stock risk) |
| Inductor | XAL1510-333 |
| Shunt | BVT-I-R005-1.0 (D-39) |
| CSA | INA296A3 |
| REF buffer | OPA320 |
| OCP comparator / OVP comparator | TLV3201 / LMV7235 |
| Latch / gating | SN74LVC1G74 / SN74LVC2G08 |
| TVS / ideal diode | SMBJ33A / LM74700-Q1 |
| Aux | LMR36015 + TPS62160 |
| Reference | REF35250 (D-21) |
| Input bulk | 220 µF electrolytic (ESR ≤ ≈ 1 Ω), optional $R_d$ footprint |
| Output polymer | KEMET A785MN227M1VLAS023 (D-38) |

---

## 12. Pin-out pages read (Rev A schematic)

PDFs downloaded from ti.com on 2026-12-08 into `docs/datasheets/` (gitignored). The pin
tables used in `schematic-design.md` came from these pages only. The package is the one
chosen for Rev A; pin numbers differ between packages.

| Part | Document | Package used | Pin page | Matches shortlist? |
|---|---|---|---|---|
| UCC27282 | SNVSAQ5B | DRC VSON-10 (EN pin 6) | p3 | yes (DRC for EN) |
| INA296A3 | SBOSA04D | DDF SOT-23-8 (D/DGK have the same pin-out) | pp. 2–3 | package not set before |
| TLV3201 | SBOS561C | DBV SOT-23-5 (DCK SC70 the same) | p3 | package not set before |
| SN74LVC1G74 | SCES794G | DCU VSSOP-8 (DCT the same) | p4 | package not set before |
| SN74LVC2G08 | SCES198N | DCU VSSOP-8 (DCT the same; YZP DSBGA differs) | p3 | package not set before |
| LMV7235 | SNOS532O | DBV SOT-23-5 | p3 | package not set before |
| OPA320 | SBOS513F | DBV SOT-23-5 (not OPA320S) | p4 | package not set before |
| LM74700-Q1 | SNOSD17G | DBV SOT-23-6 (DDF SOT-23-8 differs, p4) | p3 | replaced (D-33) |
| LM74800-Q1 | SNOSD95C | DRR WSON-12 (only package; DRR0012E outline p43) | p3 | yes (D-33) |
| LMR36015 | SNVSB49D | RNX VQFN-HR-12 (only package on p4) | p4 | package not set before |
| TPS62162 (3.3 V fixed TPS6216x) | SLVSAM2E | DSG WSON-8 (fixed 3.3 V exists in DSG only, p4) | p4 | shortlist named TPS62160 (adjustable); Rev A uses the fixed 3.3 V TPS62162 |
| REF35250 | SNAS809C | DBV SOT-23-6 (YBH WCSP differs) | p3 | D-21 (was REF35300, same pin-out) |
| STM32G474 ADC | DS12288 Rev 6 (st.com stm32g474re.pdf) | — | Table 66 pp. 138–140 (C_ADC 5 pF typ p139, VREF+ current p139), Table 67 p141 (R_AIN max) | S-15 |
| LMR36015-Q1 (FSCQ, 2.1 MHz) | SNVSAY8D | RNX VQFN-HR-12 | p5 (same pin-out as LMR36015) | D-17 |
| SMBJ33CA | Bourns SMBJ REV 09/20 | SMB (DO-214AA) | p2 (electrical table) | D-16 |

Other values read for the Rev A checks: TPS62162 accuracy and PG (SLVSAM2E p6, p10),
TLV3201 V_IO 3 / 4 mV and hysteresis 1.2 mV (SBOS561C p5), UCC27282 V_HIT 2.4 V max,
EN 2.0 V max, R_EN 250 kΩ typ (SNVSAQ5B p5), TPS62162 EN abs-max VIN + 0.3 V (SLVSAM2E
p5), SN74LVC2G08 V_IH 2.0 V at 3–3.6 V (SCES198N p5), OPA320 V_OS 150 µV (SBOS513F
p7), LMR36015-Q1 oscillator, t_ON-MIN, spread spectrum and V_FB (SNVSAY8D p7–9).

Values taken from these pages: UCC27282 HB 0.1 µF typ, VDD 1 µF typ, EN 1 nF filter (p3);
LMR36015 BOOT 100 nF, VCC 1 µF (p4).

## Phase 3b datasheet page record (2026-12-12)

| Ref | Part | File in docs/datasheets | Pages |
|---|---|---|---|
| J1, J2 | Phoenix Contact 1711725 (MKDS 3/ 2-5,08), 24 A, 400 V | j-phoenix-mkds3.pdf | ratings p2, pins p4, drawing p6 (wire entry on the 5.3 mm face), drilling p7 |
| L2 | Coilcraft XAL4030-682MEC, 6.8 uH, Isat 3.6 A | l2-xal4040.pdf (XAL40xx family) | table p1, land p4 |
| L3 | Coilcraft XAL4020-222MEC, 2.2 uH, Isat 5.6 A | l3-xal4020.pdf (same file) | table p1, land p4 |
| R10, R53 | Isabellenhütte BVT-I-R005-1.0 (D-39; CSS2H-2512K-5L00F out of stock) | r10-isa-bvt.pdf (CSS2H: r10-css2h.pdf) | ordering code and range p1, dimensions and land p2, TCR and P70/P100 p3, derating p4, pulse p5 |
| C15, C16 | KEMET A785MN227M1VLAS023 | c15-kemet-a785.pdf (c15-polymer-220u35v.pdf is Rubycon THV: not used) | ratings p7, dimensions p3, land p11 |

