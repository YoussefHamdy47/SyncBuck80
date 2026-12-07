# Winter-break review checklist

The goal is to redo the important derivations by hand, check every number that came
from a datasheet, and decide whether to keep the Phase 1 decisions. Work through the
list top to bottom. Each item says what to do, where the result is, and what "done"
looks like.

The calculations live in `docs/calculations.md` (rendered: `docs/calculations.html`).
The code that produced them is in `calculations/syncbuck/`, and
`calculations/tests/` asserts every number. If your hand result differs from a test,
one of the two is wrong, and either way it is worth finding out which.

```powershell
.venv\Scripts\python -m pytest calculations/tests -q
```

---

## 1. Derivations to redo by hand (priority order)

### Appendix D first

| # | Derivation | Redo | Check against | Why it matters |
|---|---|---|---|---|
| H-1 | **D.2 OCP delay and peak** | Build the delay chain yourself from datasheet values. Redo $I_{pk} = I_{trip}(1+tol) + \frac{V_{in}-V_o}{L_{min}} t$. Then redo it with EN = 1.5 µs. | calculations.md D.2; `test_d2_*` | The only **major** finding (8.48 A > 8 A). The fix (D-03) changes the schematic. |
| H-2 | **D.1 energy return** | $E = \frac12 C(V_1^2 - V_2^2)$; $V_{in} = \sqrt{V_0^2 + 2E/C_{in}}$; the buffer energy to 29 V. Then reason through why foldback holds $V_{in}$ at ≈ 30 V. | D.1 table; `test_d1_*` | Sets the foldback thresholds and the OVP ladder. |
| H-3 | **D.5 sampling error** | The first-order result $\varepsilon = -m\tau$. Then derive the exact response of a first-order lag to one triangle period: exponential segments, and the steady state from the periodic condition. Check the 2.6τ case (24 → 5 V on-time). | D.5 table; `review._filtered_triangle` | Explains why 0.23 A became 0.15 A and why 0.17 A is the right Rev 1.1 figure. |
| H-4 | **D.7 Middlebrook** | $R_{in} = -V^2/P$. Write $Z_{out}$ of cable + ceramics + damped bulk by hand at a few frequencies. Derive the Erickson $R_{d,opt}$ formula (Fundamentals of Power Electronics §10.4.1), or at least check it numerically. | D.7 table; `test_d7_*` | Decides the damping resistor (D-06) and how much the cable model matters. |
| H-5 | **D.6 ADC budget** | Derive the divider sensitivity $\delta k/k = (1-k)(\delta R_2 - \delta R_1)$, then the RSS. | D.6 table | Shows the internal-reference miss is only ~1 mV; decides whether C-7 (external reference) is needed for Rev A. |
| H-6 | D.4 range table | Five lines of arithmetic. | D.4 table | Quick win; checks the REF and gain choice. |
| H-7 | D.3 ring timing | Undamped LC step $v = V_s + \Delta V(1-\cos\omega t)$; time from 32 to 37 V. | D.3 | Decide which $V_{start}$ the spec meant. |

### Then the power stage and the loops

| # | Derivation | Notes |
|---|---|---|
| H-8 | Ripple, peak, RMS currents (§3.2–3.4) | Derive $\Delta I_L$ and the $I_{C_{in},rms}$ formula with ripple. |
| H-9 | Loss table (§4) | Redo every spec row. Then work out why the refined Coss/Qrr terms go to zero in forced CCM at light load (soft turn-on). |
| H-10 | Current-loop PI | $K_p = \omega_c L / V_{in}$. Phase budget at 10 kHz; check PM 54°. Then 28 V with L −20 %: PM 42.5° (D-08). |
| H-11 | Voltage-loop PI | $K_v = \omega_c C_{out}$; check PM 60° at 5 Ω, then 42° with decimation 4 (D-07). |
| H-12 | Bootstrap $C_{min}$ | SLUA618A eq. 31 with UCC27282 IHB and the ISC060N06NM6 $Q_g$. |

---

## 2. Datasheet numbers to confirm (page by page)

| # | Number | Value used | Datasheet / page |
|---|---|---|---|
| P-1 | **HRTIM and COMP pin mapping, alternate-function numbers** | PA8 CHA1, PA9 CHA2, PA12 FLT1; COMP1_INP PA1, COMP2_INP PA7, COMP7_INP PB14 | DS12288 Rev 6 pin table pp. 59–68, AF table p73. **The extracted text was jumbled; check in the PDF and in CubeMX.** |
| P-2 | UCC27282 EN-to-disable, prop. delay | 1.5 µs typ; 16/30 ns | SNVSAQ5B p5, p6 |
| P-3 | INA240 BW, offset, swing | 400 kHz typ; ±25 µV max; VS − 0.2 V max | SBOS662C p5 |
| P-4 | INA296A3 BW, offset, swing | 1.1 MHz; ±10 µV; VS − 0.2 V | SBOSA04D p5–6 |
| P-5 | VREFINT drift | 30 / 50 ppm/°C | DS12288 Table 20 p87 |
| P-6 | Comparator / HRTIM fault latency | 16.7/31 ns; FLT 9/20 ns; COMP→out 16/31 ns | DS12288 Table 79 p163, Table 60 p135 |
| P-7 | **Nucleo VREF+**: default SB14 state, TL1431 tolerance, whether VREF+ can be driven from CN10-7 | 2.5 V or 3.25 V | UM2505 Rev 7 §7.6.3 p24, Table 4 p7, board schematic. Measure on the board. |
| P-8 | Nucleo Morpho pins | see nucleo-interface.md | UM2505 Table 16 pp. 32–33 |
| P-9 | ISC060N06NM6 $R_{DS(on)}$ vs $T_j$ | 1.5× assumed | datasheet diagram (normalised RDS(on)) |
| P-10 | ISC060N06NM6 $Q_{rr}$ condition | 45 nC @1000 A/µs | DS p6 |
| P-11 | XAL1510-333 DCR, $I_{sat}$, core loss | 20 mΩ max, 16.7 A | Doc 947 p1, Coilcraft loss calculator |
| P-12 | Murata 4.7 µF and 10 µF DC-bias curves | model: 2 µF @24 V, 5 µF @20 V | Murata SimSurfing for GRM32ER71H475KA88L / GRM32ER71H106KA12L |
| P-13 | Input bulk ESR at 100 kHz and at 0 °C | ≈ 30 mΩ (distributor) | Panasonic FR series datasheet |
| P-14 | TLV3201 tPD vs overdrive | 50 ns max @20 mV | SBOS561C typical-characteristics plots |
| P-15 | SMBJ33A VBR and VC | 36.7 V min; 53.3 V @11.3 A | Bourns REV 09/20 p2 |

---

## 3. Decisions you might reverse

1. **D-03 HI/LI gating instead of EN.** Alternative: a driver with a fast disable pin.
   Check the LM5108 and UCC27211A, which were **not verified**. Also check how the
   UCC27282 behaves with HI and LI both low while EN is high.
2. **D-05 60 V FETs.** Decide after T-07 measures the real ring. The 80 V
   BSC072N08NS5 is ready as the fallback.
3. **D-04 INA296A3.** Check its pin-out, its REF behaviour (does it also need a
   low-impedance REF source?), and its PWM rejection, which does not matter here.
4. **D-06 bulk ESR.** The model says the spec's 0.1–0.5 Ω window is not needed (any
   ESR up to ≈ 1.6 Ω passes). Check this by hand (H-4) and with a T-06 measurement
   before dropping the window from the spec; spec C-9 was left unchanged.
5. **D-07 / D-08 loop structure.** Decide whether to gain-schedule $K_p$ by $V_{in}$ or
   design for the worst corner.
6. **D-02 derating fit.** Refit once the Murata curves are in. D.1 and the low-V loop
   results move slightly.

## 4. Open questions

* No 220 µF 35 V 15 mΩ polymer part number was found: choose one and check ESR, ripple
  current and lifetime.
* The UCC27282DRCR has **0 stock** until about 27 Jan 2027. Order early, or qualify a
  second driver.
* REF5030, REF3430 and ADR4530 datasheets could not be downloaded. Compare them with the
  REF35300, and check whether the REF35 can drive VREF+ directly.
* The INA240's 9.6 µs settling to 0.5 % does not match a single 400 kHz pole. What
  does the INA296 really do? Measure τ in T-20; D.5 compensation depends on it.
* Stock and lifecycle were checked only at DigiKey; Mouser, LCSC and Octopart failed.
* Is 1 µH/m and 30 mΩ/m right for your bench leads? Measure both (D.7 and D.3 depend on them).
* Fault OR gate part (SN74LVC1G08 / 1G11): choose it when the schematic is drawn.
* Does running the voltage PI every ISR fit in the ≤ 2 µs budget? Phase 3 will show.
