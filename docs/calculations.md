# SyncBuck-80 — Phase 1 calculations

> **Generated file.** Do not edit by hand: change `calculations/syncbuck/params.py`
> (or a model) and run `python calculations/build_report.py`. Every number below is
> computed by the `syncbuck` package from one parameter set, and the same values are
> asserted by `calculations/tests/`.
>
> Two parameter sets are used:
> * **spec** — `spec_rev11()`: the values assumed in specification Rev 1.1. Used to
>   reproduce Appendix A and D.
> * **primary** — `primary_parts()`: datasheet values of the primary parts in
>   `docs/parts-shortlist.md`.
>
> Notation: $V_{in}$ input, $V_o$ output, $D$ duty, $f_s = 200$ kHz, $T_s = 1/f_s = 5$ µs,
> $L = 33$ µH, $I_o$ load current. A rendered copy with the same content is in
> `docs/calculations.html`.

## Contents

1. [Circuits](#1-circuits)
2. [Capacitor DC-bias derating](#2-capacitor-dc-bias-derating)
3. [Power stage (Appendix A)](#3-power-stage-appendix-a)
4. [Losses and efficiency (§5.1)](#4-losses-and-efficiency-51)
5. [Review D.1 – D.7](#5-review-d1--d7)
6. [Control loops (§8)](#6-control-loops-8)
7. [Findings](#7-findings)
8. [Assumptions and unverified inputs](#8-assumptions-and-unverified-inputs)

---

## 1. Circuits

**Power stage.** Bench supply → fuse → TVS → ideal-diode reverse-polarity FET → input
bulk (damped electrolytic) and ceramics → synchronous half-bridge → 33 µH inductor →
5 mΩ shunt → polymer + ceramic output capacitors.

![Power stage](figures/power_stage.svg)

**Overcurrent path (D.2).** Shunt → INA296A3 (50 V/V, REF 0.825 V) → blanking RC →
TLV3201 comparator (output low above $V_{trip}$) → SN74LVC1G74 latch via active-low
PRE → SN74LVC2G08 AND gates that force HI and LI of the UCC27282 low. The driver EN pin
is **not** in the fast path (see D.2).

![OCP path](figures/ocp_path.svg)

**Output voltage sense (§7.2).**

![Feedback divider](figures/feedback_divider.svg)

**Input network seen by the converter (D.7).**

![Input network](figures/input_network.svg)

**Cascaded control (§8).** Outer voltage PI sets the inductor-current reference,
clamped between the foldback limit $I_{neg}(V_{in})$ and the ceiling
$\min(I_{cc}, I_{ref,max})$, where $I_{cc}$ comes from the slower CC loop on the user's
$I_{set}$ (D-32); inner current PI drives the duty.

![Control loops](figures/control_loops.svg)

---

## 2. Capacitor DC-bias derating

Class-II ceramics lose capacitance with DC bias. The package models one part as

$$C(V) = \frac{C_{nom}}{1 + \left(V / V_{half}\right)^{n}}, \qquad n = 1.5$$

$V_{half}$ is the bias at which half the nominal value is left. It was fitted so the
model reproduces the spec's own effective values (**UNVERIFIED** against the Murata
SimSurfing / TDK curves — see `WINTER-BREAK-REVIEW.md`):

| Part | $V_{half}$ | Effective at bias | Spec assumption |
|---|---|---|---|
| 10 µF 50 V X7R 1210 (output) | 20 V | 5 µF at 20 V | 5 µF each → 460 µF total |
| 4.7 µF 50 V X7R 1210 (input) | 19.7 V | 2 µF at 24 V | ≈2 µF each → ≈12 µF |

Results: $C_{out,eff}$ = 460 µF at 20 V, 476 µF at 5 V, 480 µF at 1 V;
$C_{in,cer}$ = 12 µF and $C_{in}$ = 232 µF (with the 220 µF bulk) at 24 V.
The polymer and electrolytic parts are not derated.

---

## 3. Power stage (Appendix A)

Each row: formula → inputs → result (spec value). Source: specification Rev 1.1 §4 and
Appendix A unless noted.

### 3.1 Duty cycle and timing

$$D = \frac{V_o}{V_{in}} \quad\text{(ideal)}, \qquad
D_{real} = \frac{V_o + I_o\,(R_{DS,hot} + R_{DCR} + R_{sh})}{V_{in}}$$

* Maximum duty, 22 → 20 V: $D$ = 0.909 (0.91). With conduction drops at 4 A:
  0.915 (spec parts), 0.915 (primary parts). The firmware cap is 0.94.
* Minimum duty, 28 → 1 V: $D$ = 0.0357; $t_{on} = D\,T_s$ = 179 ns (≈180 ns).
  This is the HRTIM minimum pulse requirement; at 184 ps resolution it is ≈ 970 counts.
* Minimum off-time, 22 → 20 V: $(1-D)\,T_s$ = 0.455 µs ideal, 423 ns with
  drops. It must cover bootstrap refresh and the ADC sample window.

![Duty and min on/off time](../results/phase1/02_duty_and_min_on_off_time.svg)

### 3.2 Inductor

$$\Delta I_L = \frac{V_o\,(1 - V_o/V_{in})}{f_s\,L}, \qquad
L_{req} = \frac{V_o\,(1 - V_o/V_{in})}{f_s\,\Delta I_{target}}$$

The ripple is largest where $V_o(1 - V_o/V_{in})$ peaks, i.e. at $V_o = V_{in}/2$ with the
highest $V_{in}$: 28 → 14 V.

* $L_{req}$ for 30 % of 4 A at 28 → 14 V: 29.2 µH (29 µH) → 33 µH chosen.
* $\Delta I_L$(28 → 14 V) = 1.06 A (1.06 A, 26.5 % of 4 A); with $L$ at −20 %
  tolerance: 1.33 A.
* $I_{pk} = I_o + \Delta I_L/2$ = 4.53 A (4.53 A). Inductor RMS
  $\sqrt{I_o^2 + \Delta I_L^2/12}$ = 4.01 A.
* §4.2 table: 24 → 20 V: 0.505 A / 4.25 A; 22 → 20 V: 0.275 A / 4.14 A.

Saturation requirement (spec): $I_{sat} \ge 8$ A, above the worst OCP peak (D.2).
Primary XAL1510-333: $I_{sat}$ = 16.7 A, DCR 18.7/20.0 mΩ typ/max (Coilcraft Doc 947 p1).

![Ripple and peak current](../results/phase1/01_ripple_and_peak_current.svg)

### 3.3 Output capacitors

$$\Delta V_C = \frac{\Delta I_L}{8 f_s C_{out}}, \qquad \Delta V_{ESR} = \Delta I_L\,ESR_\parallel,
\qquad f_{LC} = \frac{1}{2\pi\sqrt{L C_{out}}}, \qquad f_{ESR} = \frac{1}{2\pi\,ESR\,C}$$

* $ESR_\parallel$ = 15 mΩ / 2 = 11.5 mΩ (two 220 µF polymers).
* At 28 → 14 V with 460 µF: $\Delta V_C$ = 1.44 mV (1.4 mV), $\Delta V_{ESR}$ = 12.2 mV (8 mV).
  With the derated value at 14 V (465 µF): 1.42 mV. ESR dominates.
* $f_{LC}$ = 1.29e+03 Hz (1.3 kHz) at 460 µF; 1.27e+03 Hz at 1 V (more ceramic capacitance).
* $f_{ESR}$ = 31.5 kHz (48 kHz), above the 2 kHz voltage-loop crossover.
* Load step 2.5 A with the voltage loop at $f_c$ = 2 kHz:
  $\Delta V \approx \Delta I / (2\pi f_c C)$ = 0.432 V (0.43 V).
* Stored energy at 20 V: $\tfrac12 C V^2$ = 92 mJ (92 mJ).

### 3.4 Input capacitors

$$I_{C_{in},rms} = \sqrt{D\left(I_o^2 + \frac{\Delta I_L^2}{12}\right) - (D I_o)^2}
\;\xrightarrow{\Delta I_L \to 0}\; I_o\sqrt{D(1-D)}, \qquad
\Delta V_{in} = \frac{I_o\,D(1-D)}{f_s\,C_{in}}$$

* Worst case at $D$ = 0.5, 4 A: 2 A (2.0 A); including ripple at 24 → 12 V: 2.01 A.
  Envelope maximum over the full sweep: 2.01 A.
* Ripple on 12 µF ceramics: 0.417 V (0.42 V) — the ceramics carry the switching current;
  the bulk part is there for damping (D.7) and energy (D.1).

![Cin RMS current](../results/phase1/03_input_cap_rms_current.svg)

### 3.5 Switch node, bootstrap and miscellany

$$f_{ring} = \frac{1}{2\pi\sqrt{L_{loop} C_{oss}}}, \qquad Z_0 = \sqrt{L_{loop}/C_{oss}},
\qquad \Delta V_{ring} \approx I\,Z_0, \qquad P_{snub} = C_{snub}\,V_{in}^2 f_s$$

* $L_{loop}$ = 3 nH (layout target), $C_{oss}$ = 400 pF: $f_{ring}$ = 145 MHz (145 MHz),
  $Z_0$ = 2.74 Ω, overshoot ≈ 11 V at 4 A (11 V). Primary FET ($C_{oss}$ 430 pF
  max): 140 MHz, 11.9 V at 4.5 A.
* RC snubber 1.2 nF at 24 V: 0.138 W (0.14 W), fitted only if T-07 shows ringing.
* Bootstrap (TI SLUA618A eq. 31):
  $C_{bst,min} = \dfrac{Q_g + I_{HB}\,t_{on,max}}{\Delta V_{bst}}$ with 3 V droop:
  8.23 nF (≈8 nF) spec, 6.73 nF primary → 100 nF fitted (> 10×).
* Short-circuit $di/dt = V_{in}/L$ = 0.727 A/µs at 24 V into a shorted output.
* Full-load input current $P_o / (V_{in,min}\,\eta)$ = 3.87 A (3.9 A).
* Converter input resistance $R_{in} = -V_{in}^2/P_{in}$ = -5.69 Ω at 22 V, 85 W.
* Feedback divider 56 k / 10 k: ratio 0.1515, 3.03 V at 20 V, Thevenin 8.48 kΩ;
  with 100 Ω + 1 nF the filter pole is $1/(2\pi (R_{th}+R_f) C_f)$ = 18.5 kHz
  (18.5 kHz), costing 6.16° at 2 kHz.
* Digital delay $1.5\,T_s$: $360° \cdot f_c \cdot 1.5 T_s$ = 27° at 10 kHz.

---

## 4. Losses and efficiency (§5.1)

The **spec** column is the §5.1 table exactly as written ($I = I_o$, no ripple,
$D = V_o/V_{in}$, $R_{DS}$ hot = 10 mΩ). The **refined** column, used for the maps,
changes four things:

1. RMS currents include ripple: $I_{HS,rms}^2 = D\,(I_o^2 + \Delta I^2/12)$.
2. Switching overlap uses the actual edge currents: $\tfrac12 V_{in}\,t_{r/f}\,f_s\,(I_{pk} + \max(I_{vl},0))$.
3. Coss and $Q_{rr}$ losses count only if the valley current is positive. In forced CCM
   at light load the current reverses, so the high-side FET turns on into a body
   diode of its own — soft turn-on.
4. Core + AC loss scales as $(\Delta I / \Delta I_{ref})^{2.2}$ from the spec's 0.15 W at
   24 → 20 V (exponent is an **ASSUMPTION**; replace with the Coilcraft loss calculator).

All at 24 → 20 V, 4 A, snubber included, in W:

| Loss | spec (table) | refined (spec parts) | refined (primary parts) |
|---|---|---|---|
| HS conduction | 0.133 | 0.134 | 0.121 |
| LS conduction | 0.027 | 0.026 | 0.023 |
| HS switching overlap | 0.288 | 0.288 | 0.288 |
| Coss | 0.046 | 0.046 | 0.050 |
| Body diode | 0.051 | 0.051 | 0.051 |
| Reverse recovery | 0.120 | 0.120 | 0.216 |
| Gate drive | 0.096 | 0.096 | 0.074 |
| Inductor DCR | 0.320 | 0.320 | 0.320 |
| Inductor core + AC | 0.150 | 0.150 | 0.150 |
| Shunt | 0.080 | 0.080 | 0.080 |
| Input cap ESR | 0.011 | 0.011 | 0.011 |
| Reverse-polarity FET | 0.065 | 0.059 | 0.059 |
| Input shunt | 0.000 | 0.000 | 0.059 |
| PCB copper | 0.100 | 0.100 | 0.100 |
| Auxiliary | 0.600 | 0.600 | 0.600 |
| Snubber | 0.138 | 0.138 | 0.138 |
| **Total** | **2.23** | **2.22** | **2.34** |
| **Efficiency at 80 W** | **97.29 %** | **97.30 %** | **97.16 %** |

Without the optional snubber: refined η = 97.46 % (spec parts), 97.32 % (primary,
2.20 W). Other points (primary): 24 → 5 V, 1 A: 79.5 %; 28 → 1 V, 4 A: 66.2 %.
The ≥ 94 % full-load target holds with margin; the 1 V corner is dominated by fixed
losses (0.6 W auxiliary).

![Loss breakdown](../results/phase1/04_loss_breakdown_primary.svg)

![Efficiency map](../results/phase1/05_efficiency_map_primary.svg)

---

## 5. Review D.1 – D.7

Each subsection gives the spec's derivation, an independent re-derivation, and the
finding. Values printed in the spec are in parentheses.

### D.1 Energy return during down-programming

A 20 → 5 V step at no load in forced CCM moves the output energy back to the input:

$$E = \tfrac12 C_{out}\left(V_1^2 - V_2^2\right) = \tfrac12 \cdot 460\,\mu\text{F}\,(20^2 - 5^2)
= 86.3\ \text{mJ}\ (86\ \text{mJ})$$

Using the derated $C(V)$ instead: $E = \int_{5}^{20} C(v)\,v\,dv$ = 87.3 mJ (more
ceramic capacitance at low voltage).

If nothing limits the return, it all lands in $C_{in}$ = 232 µF:

$$V_{in,final} = \sqrt{V_0^2 + 2E/C_{in}}$$

→ 36.3 V from 24 V (36.3 V) and 39.1 V from 28 V (39.1 V). Both exceed the 32 V
hardware OVP and approach the TVS breakdown (36.7 V min), so the fix (C-2) is needed.

**Fix in Rev 1.1:** limit the negative inductor current to −1 A and fold it back to 0 A
as $V_{in}$ goes from 29 → 30 V:

$$I_{neg}(V_{in}) = -1\,\text{A}\cdot \operatorname{clip}\!\left(\frac{30 - V_{in}}{30 - 29}, 0, 1\right)$$

Buffer energy between $V_0$ and 29 V: $\tfrac12 C_{in}(29^2 - V_0^2)$ = 30.7 mJ from
24 V (31 mJ), 6.57 mJ from 28 V (6.6 mJ). Slew at −1 A: $I/C$ = 2.17 V/ms
(2.2 V/ms). Drain-time bound $E / P_{aux}$ = 144 ms (144 ms).

**Time-domain check (independent).** An average model, solved with `scipy.solve_ivp`
(LSODA), with these assumptions:

* ideal current loop, $I_L = I_{ref}$;
* $I_{ref} = C\,\dot V_{ref} + K_v (V_{ref} - V_o)$, clamped to $[I_{neg}(V_{in}), I_{out,max}]$;
* 10 ms reference ramp;
* the bench supply sources but cannot sink;
* aux load 0.6 W plus the converter's own losses;
* derated capacitances.

| Start $V_{in}$ | Foldback | Peak $V_{in}$ | Time to 5 V |
|---|---|---|---|
| 24 V | yes | 29.95 V | 65.8 ms |
| 28 V | yes | 29.96 V | 96.7 ms |
| 24 V | no (−4 A) | 35.6 V | 10 ms |
| 28 V | no (−4 A) | 38.4 V | — |

**Finding:** with foldback, $V_{in}$ is held just under 30 V. That is below the 31 V firmware
OVP, so the ladder in §2.1 holds.

**Input-voltage ladder** (D-34):

| Level | V |
|---|---|
| Maximum operating input | 28 |
| Energy-return foldback | 29 → 30 |
| Firmware input OVP | 31 |
| MCU comparator trip (COMP7) | 32 |
| U1 disconnect, R55/R56 (worst low / nominal / worst high) | 32.5 / 34.1 / 35.8 |
| U1 reconnect (typ) | 31.3 |
| TVS minimum breakdown | 36.7 |

U1 senses VIN_CD (SW taps VSNS), which board-side energy return reaches through Q4. Its
worst-case low stays above the 30 V foldback end.
 The step completes within the 200 ms target
(T-19). Without foldback, the model reproduces the spec's ≈36 / 39 V (slightly lower
because of losses).

![D.1](../results/phase1/06_D1_down_programming.svg)

### D.2 Overcurrent delay and worst-case peak

$$I_{pk} = I_{trip}(1 + \text{tol}) + \frac{V_{in,max} - V_o}{L_{min}}\,t_{total}, \qquad
\tau_{amp} = \frac{1}{2\pi\,BW}$$

With $I_{trip}$ = 6 A + 3 % = 6.18 A. The steepest current rise is 28 V into a 14 V
output with $L$ at −20 % = 1.06 A/µs. The amplifier lag is a first-order
approximation, which is acceptable because the 0.27 V/µs ramp (=0.265 V/µs) is far
below the 2 V/µs slew rate.

Spec chain ($\tau$ = 398 ns for 400 kHz):

| Stage | Delay (ns) | Basis |
|---|---|---|
| Current-sense amplifier lag | 398 | tau = 1/(2 pi BW) (computed) |
| Blanking RC | 150 | design value |
| Comparator | 80 | propagation + low overdrive |
| Latch | 10 | 74LVC1G74 class |
| Driver enable -> outputs low | 50 | spec assumption (verify) |
| FET turn-off | 30 | gate discharge |
| **Total** | **718** | |

→ $t$ = 0.718 µs, $I_{pk}$ = 6.94 A (0.72 µs, 7.0 A). A time-domain simulation of
the same chain (two cascaded lags plus fixed delays) gives 6.94 A at 0.716 µs.

**Finding (major):** the spec assumes 50 ns for "driver enable → outputs low". The
UCC27282 datasheet (SNVSAQ5B, p5, Electrical Characteristics) gives
$t_{DIS}$ = **1.5 µs typ** from EN low to outputs disabled (EN exists only on the
DRC/VSON-10 package). With that value, the chain is 2.17 µs and $I_{pk}$ =
**8.48 A > 8 A**: the inductor saturation requirement is violated.

**Fix (decision D-03):** the latch gates HI and LI through an SN74LVC2G08. The driver
then turns off through its normal input path, $t_{DHFF}$ 30 ns max (p6). Primary chain
(INA296A3, $\tau$ = 145 ns):

| Stage | Delay (ns) | Basis |
|---|---|---|
| Current-sense amplifier lag | 145 | INA296A3: tau = 1/(2 pi 1.1 MHz) |
| Blanking RC | 150 | design value, may shrink after T-09 |
| Comparator (TLV3201) incl. overdrive | 120 | 50 ns max tPD + 20 mV overdrive at 0.27 V/us (~75 ns) |
| EN gate PRE_N -> EN_PWM (U14 SN74LVC2G08) | 5 | 4.7 ns max at 3.3 V; D-23: PRE_N gates EN_PWM directly, the latch (5.9 ns) only holds it |
| Fault-OR gate OCP_N -> PRE (SN74LVC2G08) | 5 | 4.7 ns max at 3.3 V; Rev A schematic, OVP and POR enter the other gate |
| AND gate on HI/LI (SN74LVC2G08) | 5 | 4.7 ns max at 3.3 V |
| Driver HI->HO off (UCC27282) | 30 | tDHFF 30 ns max |
| FET turn-off | 30 | gate discharge (spec value) |
| **Total** | **490** | |

→ $t$ = 0.49 µs, $I_{pk}$ = 6.65 A. The HRTIM also gets the fault on FLT1
(9/20 ns typ/max, DS12288 Table 60 p135) as a second, independent turn-off path.

![D.2](../results/phase1/07_D2_ocp_delay.svg)

### D.3 Hot-plug ringing and TVS timing

Plugging the cable onto the ceramics ($L$ = 1 µH, $C$ = 12 µF) gives an undamped LC step
response:

$$v(t) = V_{start} + V_{step}\,(1 - \cos\omega t), \qquad \omega = 1/\sqrt{LC}$$

$f_0$ = 45.9 kHz. The time spent between 32 V (OVP) and 37 V (TVS) is 0.879 µs for a
24 V step on 24 V (spec ≈0.9 µs), or 0.806 µs for a true hot-plug from 0 V.
**Finding:** the spec's formula label is ambiguous about $V_{start}$; both cases are
under 1 µs, so the conclusion stands that the TVS, not firmware, must handle this.
Static margin $(60 - 53.3)/60$ = 11.2 % (≈12 %). Dynamic stress
53.3 + 11 = 64.3 V, which is why the 80 V fallback FET is kept (§4.5).

### D.4 Current-sense gain and reference

$$k = G\,R_{sh},\quad I_{min} = -\frac{V_{REF}}{k},\quad
I_{max} = \frac{V_{FS} - V_{hr} - V_{REF}}{k},\quad
\text{LSB} = \frac{V_{FS}}{2^{12} k},\quad V_{trip} = V_{REF} + I_{trip}\,k$$

| | Rev 1.0 (G = 20, REF 1.65 V) | Rev 1.1 (G = 50, REF 0.825 V) |
|---|---|---|
| $k$ (V/A) | 0.1 | 0.25 |
| Range (A) | -16.5 … 16 | -3.3 … 9.7 |
| LSB (mA) | 8.06 | 3.22 |
| $V_{trip}$ at 6 A (V) | 2.25 | 2.325 |
| Swing used to 6 A (V) | 0.6 | 1.5 |

**Findings.** (1) C-6 says Rev 1.0 used "≈0.7 V of swing"; the swing to the 6 A trip is
0.6 V (0.7 V corresponds to the 7 A peak). This is wording only. (2) The INA240/INA296
output swing to VS is 50 mV typ but **200 mV max** (SBOS662C p5): the worst-case range
becomes 9.1 A, still above the 7 A peak. (3) Offset ±25 µV max → 5 mA
(spec), ±10 µV (INA296A3) → 2 mA.

### D.5 Current-sampling error

A first-order lag $\tau$ follows a ramp of slope $m$ with a delay $\tau$:
$y(t) \approx x(t - \tau)$, so sampling at the midpoint of a segment reads

$$\varepsilon \approx -m\,\tau, \qquad m_{on} = \frac{V_{in} - V_o}{L},\quad m_{off} = -\frac{V_o}{L}$$

Rev 1.1 samples at the middle of the **longer** interval and delays the trigger by
$\tau$ (compensation). The package also computes the **exact** steady-state response
of the lag to the triangle: piecewise exponentials, iterated six periods. That matters
when an interval is only a few $\tau$ long (24 → 5 V on-time = 2.6 $\tau$).

Error in mA at 2 A, $\tau$ = 398 ns:

| Point | Sampled in | first-order | exact | exact, compensated |
|---|---|---|---|---|
| 28 → 14 V | longer (on-time) | -169 | -154 | +5.4 |
| 24 → 12 V | longer (on-time) | -145 | -132 | +4.6 |
| 24 → 20 V | longer (on-time) | -48 | -47 | +0.5 |
| 24 → 5 V | longer (off-time) | +60 | +58 | -0.7 |
| 24 → 5 V | on (on-time) | -229 | -151 | +28.8 |

Full range (Vin 22–28 V × Vout 1–20 V), maximum |error|:

* Rev 1.0 rule (mid on-time), uncompensated: 185 mA
* Rev 1.1 rule, uncompensated: 154 mA exact (169 mA first-order)
* Rev 1.1 rule, compensated: 5.4 mA (edge-transient residual)
* Compensated with $\tau$ mis-measured by +10 %: 22 mA; the spec's
  bound $m\,0.1\tau$ = 17 mA (≤ 17 mA)

Budget: ±(0.5 % + 10 mA) = ±30 mA at 4 A.

**Findings.** (1) §7.1 says "up to ≈0.23 A" for the uncompensated Rev 1.1 rule. That
0.23 A is the **Rev 1.0** (mid on-time, 24 → 5 V) number; under Rev 1.1 the maximum is
≈169 mA first-order / 154 mA exact. (2) The exact response is smaller
than the first-order estimate when the interval is short. (3) Compensation works:
the residual is well inside the budget, but it depends on measuring $\tau$ (T-20). The
INA240 datasheet's 9.6 µs settling time does not fit a pure 400 kHz single pole.

![D.5](../results/phase1/08_D5_sampling_error.svg)

### D.6 ADC accuracy budget

$$\varepsilon_{div} = 2\,TC_R\,\Delta T, \qquad \varepsilon_{ref} = TC_{ref}\,\Delta T, \qquad
\varepsilon_{ADC} = \frac{\text{INL}\cdot V_{FS}/2^{12}}{k_{div}}, \qquad
\varepsilon_{tot} = \sqrt{\varepsilon_{div}^2 + \varepsilon_{ref}^2}\cdot V_o + \varepsilon_{ADC}$$

$\Delta T$ = 40 °C, INL 2 LSB, $k_{div}$ = 0.1515.

| | Internal (VREFINT, 25 ppm R) | External (10 ppm ref, 10 ppm R) |
|---|---|---|
| Divider | 0.2 % | 0.08 % |
| Reference | 0.15 % | 0.04 % |
| RSS | 0.25 % | 0.0894 % |
| ADC (INL) | 10.6 mV | 10.6 mV |
| Total at 20 V vs ±60 mV | 60.6 mV | 28.5 mV |

**Findings.**

1. With internal VREFINT the budget misses by about 1 mV, and only at the top of the
   range: 60.6 mV against 60 mV at 20 V. At 5 V it meets the target
   (23.1 mV against 30 mV).
2. The exact divider sensitivity is $(1-k)(\delta R_2 - \delta R_1)$, which gives
   0.17 %, not 0.20 %.
3. DS12288 Table 20 (p87) gives VREFINT TCoeff 30 typ / **50 max** ppm/°C. At 50 ppm
   the reference term is 0.2 % and the total at 20 V is 68.9 mV. The external
   reference (C-7) is therefore justified.
4. Rev A (D-24, D-26): VOUT_SNS ratio 0.0991 and VREF+ = REF35250 (12 ppm/°C max), 2.5 V
   full scale. ADC term 12.3 mV; total 17 mV at 5 V (vs 30) and 31 mV
   at 20 V (vs 60). The external reference is fitted, not optional.

Shunt drift: 0.3 % at 50 ppm/°C and 60 °C rise (spec). The fitted BVT-I-R005-1.0
(D-39) is 0 ± 50 ppm/K but only over 20–60 °C, so the model keeps ±75 ppm/°C →
0.45 %; calibrate hot.

### D.7 Input-filter stability (Middlebrook)

The converter's negative incremental input resistance is

$$R_{in} = -\frac{V_{in}^2}{P_{in}} = -5.69\ \Omega \quad (22\ \text{V}, 85\ \text{W})$$

The filter output impedance must stay well below $|R_{in}|$ (spec: ≥ 15 dB margin). The
model is

$$Z_{out} = (R_c + sL_c)\ \|\ \left(ESR_{cer} + \tfrac{1}{sC_{cer}}\right)\ \|\
\left(ESR_b + sESL_b + \tfrac{1}{sC_b}\right)$$

with 1 µH/m and 30 mΩ/m per metre of cable (both **ASSUMPTIONS**; measure the bench
leads in T-06).

Spec method, ceramics only: $f_0$ = 45.9 kHz, $Z_0 = \sqrt{L/C}$ = 0.289 Ω,
$Q = Z_0/R$ = 9.62, peak ≈ $Z_0 Q$ = 2.78 Ω. With the 220 µF bulk:
$f_0$ = 10.4 kHz, $Z_0$ = 0.0657 Ω.

Full impedance, peak and margin $20\log_{10}(|R_{in}|/|Z|_{pk})$:

| Case | 1 m cable | margin | 2 m cable | margin |
|---|---|---|---|---|
| ceramics only | 2.612 Ω @ 46 kHz | 6.8 dB | 2.711 Ω @ 32 kHz | 6.4 dB |
| bulk, ESR 10 mΩ | 0.121 Ω @ 10 kHz | 33.4 dB | 0.150 Ω @ 7 kHz | 31.6 dB |
| bulk, ESR 0.1 Ω | 0.097 Ω @ 41 kHz | 35.4 dB | 0.103 Ω @ 12 kHz | 34.8 dB |
| bulk, ESR 0.3 Ω | 0.270 Ω @ 47 kHz | 26.5 dB | 0.271 Ω @ 34 kHz | 26.4 dB |
| bulk, ESR 0.5 Ω | 0.421 Ω @ 47 kHz | 22.6 dB | 0.424 Ω @ 34 kHz | 22.6 dB |
| bulk, ESR 1.5 Ω | 0.955 Ω @ 46 kHz | 15.5 dB | 0.971 Ω @ 33 kHz | 15.4 dB |

Optimum damping (Erickson & Maksimović, *Fundamentals of Power Electronics*, 2nd ed.,
§10.4.1), with a series $R_d$–$C_d$ branch, $n = C_d/C$ = 18.3:

$$R_{d,opt} = R_0\sqrt{\frac{(2+n)(4+3n)}{2n^2(4+n)}}, \qquad
\lVert Z_o\rVert_{mm} = R_0\sqrt{\frac{2(2+n)}{n^2}}, \qquad R_0 = \sqrt{L/C}$$

→ $R_{d,opt}$ = 81.6 mΩ, $\lVert Z\rVert_{mm}$ = 100 mΩ (1 m); 115 mΩ /
142 mΩ (2 m).

**Findings.**

1. Ceramics only, the margin is ≈ 6 dB. The bulk part is required, as the spec says.
2. With bulk ESR in the 0.1–0.5 Ω window, the peak is the ceramic resonance
   (≈ 47 kHz with 1 m, ≈ 34 kHz with 2 m), damped by the bulk branch. It is not the
   10 kHz cable–bulk resonance; that one only dominates with a very low-ESR bulk part.
3. The whole 0.1–0.5 Ω window passes with ≥ 20 dB margin.
4. The spec's warning not to fit low-ESR polymer is **not supported by this model**.
   With 30 mΩ/m a 10 mΩ part passes with > 30 dB. Even with a 5 mΩ/m cable the peak is
   0.308 Ω with 10 mΩ ESR (25.3 dB) against 0.293 Ω with 0.3 Ω ESR;
   ceramics alone reach 11.9 Ω. The 220 µF bulk *capacitance* is what keeps
   $|Z|$ far below $|R_{in}|$; its ESR hardly matters below ≈ 1 Ω. A damping resistor
   is therefore optional: fit a footprint and decide after T-06.
5. Above ≈ 1.6 Ω ESR the 15 dB margin is lost. A cold electrolytic has a much
   higher ESR, so check the ESR at 0 °C.

![D.7](../results/phase1/09_D7_input_filter_impedance.svg)

### Input current sensing (D-30, Rev A parts)

R53 (5 mΩ) sits after Q3 and ahead of every VIN capacitor:
ISNS_IN = 0.821 V + 0.25 V/A × I_in. Range -3.29 to +6.71 A at 2.5 V full
scale (+6.62 A with the shunt high).

* Full load (20 V, 4 A): 3.73 A at 22 V in (1.75 V at the pin), 2.95 A at
  28 V in (1.56 V). No clipping.
* Middlebrook, 1 m cable: 26.62 dB with the shunt in the source path, 26.49 dB without.
* REF35250 load: unchanged at 3.96 mA (CSA_REF is driven by U5).

Measured efficiency = (V_OUT I_OUT) / (V_IN I_IN) at 24 V → 20 V, 4 A. The reference
cancels in the ratio. Pin is taken at VIN, so F1, Q3 and R53 losses are outside it.

| Channel | Uncalibrated | Gain and zero calibrated |
|---|---|---|
| V_OUT | 0.46 % | 0.28 % |
| I_OUT | 2.04 % | 0.95 % |
| V_IN | 0.55 % | 0.36 % |
| I_IN | 2.14 % | 1.04 % |
| **Efficiency, RSS** | **3.0 %** | **1.5 %** |
| Efficiency, worst-case sum | 5.2 % | 2.6 % |

Errors are relative to the reading. The ADC term uses the datasheet total unadjusted
error (6.6 LSB) in both columns. This is a trend indicator; quote efficiency from bench meters.

---

## 6. Control loops (§8)

**Current loop.** Inductor current to duty: $G_{id}(s) = V_{in}/(sL)$ (an integrator
above the LC pole, because the output impedance is low compared with $sL$ at 10 kHz).
The loop includes:

$$T_i(s) = \underbrace{K_p\left(1 + \frac{\omega_z}{s}\right)}_{PI}\cdot
\frac{V_{in}}{sL}\cdot\underbrace{\frac{1}{1 + s\tau_a}}_{\text{amplifier}}\cdot
\underbrace{e^{-s(1.5T_s + \tau_a)}}_{\text{delay + trigger comp.}}$$

$K_p = \omega_c L / V_{in}$ = 0.0864 (duty/A) for $f_c$ = 10 kHz, $\omega_z = \omega_c/10$
→ $K_i = K_p\omega_z$ = 543 /s. Analytic phase budget at 10 kHz:

| Term | Lag |
|---|---|
| integrator plant | 90.0° |
| PI zero (fc/10) | 5.7° |
| digital delay 1.5 Ts | 27.0° |
| amplifier pole | 1.4° |
| trigger compensation delay | 1.4° |
| **Total** | **126°** → PM ≈ 54.4° |

**Voltage loop.** The closed current loop drives the output impedance:

$$T_v(s) = K_v\left(1 + \frac{\omega_{zv}}{s}\right)\cdot \frac{T_i}{1 + T_i}\cdot Z_o(s)\cdot
\frac{1}{1 + s/\omega_{fb}}\cdot e^{-s\,(N-1)T_s/2}$$

Here $Z_o = R \parallel (ESR + 1/sC_b) \parallel 1/(sC_{cer})$ and
$K_v = \omega_{cv} C_{out}$ = 5.87 A/V for $f_{cv}$ = 2 kHz, with $\omega_{zv} = \omega_{cv}/5$.
$N$ is the decimation (1 = the voltage PI runs every ISR). Both PIs run in the same
ISR, so the 1.5 $T_s$ sample-compute-PWM delay is already inside $T_i$; decimation adds
only the hold of $I_{ref}$ over $N$ periods (D-32; the model used to add 1.5 $N T_s$).
Margins are found
numerically (`loops.margins`, first unity crossing, first −180° crossing above it):

| Loop | $f_c$ | PM | GM |
|---|---|---|---|
| current, spec (trigger compensation on) | 10.05 kHz | 54.3° | 9.4 dB |
| current, no trigger compensation | 10.05 kHz | 55.8° | 9.8 dB |
| current, L −20 %, Vin 28 V (Kp designed at 24 V, nominal L) | 14.61 kHz | 42.5° | 6.1 dB |
| current, primary parts (INA296) | 10.05 kHz | 56.1° | 9.9 dB |
| voltage, 12 V, 5 Ω | 2.21 kHz | 67.6° | 15.7 dB |
| voltage, 20 V, no load | 2.22 kHz | 65.9° | 15.7 dB |
| voltage, 1 V, 0.25 Ω | 1.71 kHz | 103.6° | 16.8 dB |
| voltage, 12 V, 5 Ω, PI every 4th ISR (spec §13) | 2.21 kHz | **61.6°** | 12.4 dB |

**Finding (current loop):** the §8.2 feed-forward is *additive*
($D_{ff} = V_o/V_{in}$); it does not normalise the loop gain. The loop gain therefore
scales with $V_{in}/L$. If the loop is designed at 24 V with nominal $L$, then at 28 V
with $L$ at −20 % the crossover moves to 14.6 kHz and the PM falls to
42.5° (< 45°). Fix: design $K_p$ at $V_{in,max}$, $L_{min}$, or scale $K_p$ by
$1/V_{in}$ measured (gain scheduling, one multiply per ISR).

**Finding (voltage loop), corrected by D-32:** running the voltage PI every 4th ISR (as
spec Rev 1.0 §13 did) adds only the 1.5 $T_s$ hold of $I_{ref}$: PM 61.6°, not
42°. The PI still runs every ISR (a few multiply-adds); the decimated option is
acceptable.

![Current loop Bode](../results/phase1/10_bode_current_loop.svg)

![Voltage loop Bode](../results/phase1/11_bode_voltage_loop.svg)

### Time-domain simulation (primary parts)

`syncbuck.sim` is a cycle-averaged simulation of the controller `loops.py` models:
**cascaded average current mode** (not voltage mode), both PIs every ISR, one period of
computation plus the PWM hold, ADC quantisation (12 bit, 2.5 V), PWM resolution
184 ps (HRTIM; datasheet page UNVERIFIED), $K_{p,i} \propto 1/V_{in}$ measured and
$K_v \propto C_{out}(V_{set})$ (D-08), plus the spec §8.1 feed-forward, current clamp and
anti-windup, and the D-32 current limiting (inner clamp 4.8 A, CC loop at
200 Hz, $V_{ref}$ held 0.1 V above $V_{out}$ while limited, then ramped
back at the soft-start slew). Assumptions: $I_{set}$ = 4 A, ideal load edges, 100 µs
input rise time. Switching ripple, dead time, ADC noise and INL are not modelled, so the
steady-state error shows only quantisation, not accuracy (see D.6). Settling is to ±1 %.

| Event | Overshoot | Undershoot | Settling | Steady-state error | Limit cycle p-p |
|---|---|---|---|---|---|
| soft start to 12 V (after the ramp) | 71 mV | 1 mV | in band | -0.2 mV | 1.5 mV |
| 12 V, 1 → 4 A | 1 mV | 407 mV | 0.62 ms | -0.2 mV | 1.6 mV |
| 12 V, 4 → 1 A | 407 mV | 1 mV | 0.63 ms | -0.2 mV | 1.5 mV |
| 20 V, 1 → 4 A | 0 mV | 413 mV | 0.46 ms | -0.3 mV | 1.5 mV |
| 20 V, 4 → 1 A | 413 mV | 1 mV | 0.46 ms | -0.4 mV | 1.5 mV |
| 12 V, 2 A, Vin 24 → 30 V | 100 mV | 102 mV | in band | -0.2 mV | 1.6 mV |
| CV → CC: 6 Ω → 2 Ω at I_set 4 A (to 8 V, from 5 ms after) | 60 mV | 0 mV | in band | +1.2 mV | 0.3 mV |
| CC → CV: 2 Ω → 6 Ω, V_ref ramps 8 → 12 V (settling = ramp) | 64 mV | — (ramp start) | 3.15 ms | -0.2 mV | 1.6 mV |

Against the linear model (12 V): `loops.py` gives PM 67.2°, GM 16.2 dB at
2.21 kHz.

| Check | Simulation | `loops.py` model |
|---|---|---|
| 100 mV reference-step overshoot, 5 Ω | 9.8 % | 9.1 % |
| 1 → 4 A dip | 407 mV | 405 mV |
| Gain margin | 16.7 dB | 16.2 dB (16.4 dB without the trigger shift, which the simulation does not model) |

The overshoot (unquantised; 0.1 V is only 12 ADC LSBs) is what ≈ 66° of phase margin
with a PI zero at $f_c/5$ gives. Before D-32 `loops.voltage_loop` added a second 1.5 $T_s$
delay to the outer loop and gave 12.2 dB; with it removed the two agree within 0.5 dB,
also with the voltage PI every 4th ISR.

**Current limit (D-32).** Before D-32 the $I_{ref}$ clamp was $I_{set}$ itself: with
$I_{set}$ = 4 A and a 4 A load, no current was left to recharge $C_{out}$ after a step
and $V_{out}$ stayed ≈ 360 mV low. Now the clamp is fixed at 4.8 A and
$I_{set}$ acts through the CC loop: the same 1 → 4 A step at $I_{set}$ = 4 A settles in
0.62 ms with -0.2 mV steady-state error, and the CC ceiling dips
only to 4.56 A. Clamp against the OCP trip: peak average $I_L$ in the CV → CC
transient 4.85 A + half the worst ripple 0.66 A (28 V, D = 0.5, L −20 %)
= 5.52 A, against the lowest trip 5.87 A: margin 0.36 A.

![Soft start](../results/phase1/12_sim_startup.svg)

![Load steps](../results/phase1/13_sim_load_step.svg)

![Line step](../results/phase1/14_sim_line_step.svg)

![Simulation against the linear model](../results/phase1/15_sim_vs_linear.svg)

---

## 7. Findings

| # | Item | Spec says | Independent result | Severity |
|---|---|---|---|---|
| F1 | D.2 driver EN delay | 0.05 µs | 1.5 µs typ (UCC27282 p5) → 8.48 A > 8 A | **major**, fixed by gating HI/LI |
| F2 | §13 voltage-PI decimation | every 4th ISR | PM 61.6° (corrected by D-32; was 42.4°) | none |
| F3 | §7.1 uncompensated sampling error | ≈0.23 A | ≈169 mA (Rev 1.1 rule) | wording |
| F4 | D.6 internal reference | fails the target | misses only at 20 V by ~1 mV; VREFINT 50 ppm max → 68.9 mV | low, keeps C-7 |
| F5 | D.6 divider term | 0.20 % | 0.17 % exact | low |
| F6 | D.4 C-6 wording | ≈0.7 V | 0.6 V to the 6 A trip | wording |
| F7 | D.4 swing | VS − 50 mV | VS − 200 mV max → 9.1 A | low |
| F8 | D.7 peak location | ≈10 kHz | ≈34–47 kHz (ceramic resonance) for ESR in the window | low |
| F9 | D.3 formula label | — | 0.88 µs (24 V on 24 V) vs 0.81 µs (from 0 V) | wording |
| F10 | Nucleo VREF+ | 3.3 V regulator | JP8 default: TL1431 shunt reference (UM2505 §7.6.3 p24) | medium |
| F11 | Bulk cap ESR window | 0.1–0.5 Ω needed | any ESR from 10 mΩ to ≈ 1.6 Ω keeps ≥ 15 dB (model); window not required, $R_d$ optional | low |
| F13 | §8.2 current-loop gain vs $V_{in}$, $L$ tolerance | PM ≥ 45° | 42.5° at 28 V, $L$ −20 % (designed at 24 V) | medium |
| F12 | Shunt TC | ≤ 50 ppm/°C | BVT-I-R005 0 ± 50 ppm/K (20–60 °C only), 75 ppm modelled (D-39) | low |

---

## 8. Assumptions and unverified inputs

* Ceramic derating parameters ($V_{half}$, $n$): fitted to the spec's assumptions — **UNVERIFIED**.
* $R_{DS(on)}$ hot = 1.5 × max at 25 °C for the primary FET — **ASSUMPTION** (read the
  datasheet's normalised $R_{DS(on)}$ vs $T_j$ diagram).
* Core-loss exponent 2.2 on ripple — **ASSUMPTION**.
* Cable 1 µH/m, 30 mΩ/m — **ASSUMPTION**, measure.
* Bulk electrolytic ESL 15 nH — **ASSUMPTION**.
* Current loop treated as ideal in D.1 (10 kHz ≫ 10–100 ms events).
* Amplifier modelled as a single pole of the datasheet bandwidth (typ, no min given).
* Comparator delay includes ~75 ns for 20 mV overdrive at 0.27 V/µs — **ASSUMPTION**,
  measure in T-09.
* Every datasheet value and page is in `docs/parts-shortlist.md`.
