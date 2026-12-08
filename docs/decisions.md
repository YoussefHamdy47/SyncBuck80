# SyncBuck-80 — Decision log (Phase 1)

Each entry records what was decided, the reason, the alternatives, and what would make
us reverse it. Entries marked **review** are the ones most worth questioning in the
winter-break review.

---

### D-01 One parameter set, two factories
**Decision:** all calculations read a frozen `Design` dataclass.

* `spec_rev11()` reproduces Rev 1.1 exactly, and the tests assert the spec's printed
  numbers against it.
* `primary_parts()` swaps in datasheet values.

**Why:** the spec check and the real-part design come from the same code. A part swap is
then a single edit, and every plot and report value updates with it.

**Reverse if:** never; extend it instead.

### D-02 DC-bias derating model fitted to the spec
**Decision:** $C(V) = C_{nom}/(1+(V/V_{half})^{1.5})$, with $V_{half}$ chosen to
reproduce the spec's 460 µF and 12 µF.

**Why:** the Murata curves were not available offline. Fitting keeps Appendix A
reproducible while still letting the effective capacitance vary with voltage (it matters
in D.1 and at low Vout).

**Reverse if:** the real Murata SimSurfing curves differ by more than about 20 %. In
that case refit `v_half` and `n`. **review**

### D-03 Fault latch gates HI/LI; driver EN is not in the fast path
**Decision:** the SN74LVC1G74 latch output feeds an SN74LVC2G08 AND gate on both HI and
LI. EN is used only for slow enable and power-up.

**Why:**

* UCC27282 $t_{DIS}$ is 1.5 µs typ (SNVSAQ5B p5).
* With EN in the fast path, the OCP peak becomes 8.48 A, above the 8 A saturation
  requirement.
* With gating, the input path takes 30 ns max and the peak is 6.70 A with the primary
  parts.

**Alternatives:**

* a driver with a fast disable pin (none verified yet);
* a larger $I_{sat}$ alone (the XAL1510 has 16.7 A, so it would survive, but the 8 A
  requirement exists for protection margin).

**Reverse if:** the chosen driver has a disable path under 100 ns. **review**

### D-04 INA296A3 instead of INA240A2
**Decision:** use the INA296A3 as the primary current-sense amplifier (CSA).

**Why:**

* 1.1 MHz bandwidth vs 400 kHz: τ drops from 398 ns to 145 ns, so the D.2 delay is
  shorter and the D.5 sampling error is smaller.
* Lower offset: 10 µV max vs 25 µV.
* In stock (4,886), while the INA240A2 and INA241A3 are at 0 stock until 2027.

**Same:** G = 50 V/V. The INA296 maximum capacitive load was not checked (**UNVERIFIED**; INA240 and INA241: 1 nF). It has a different pin-out, so this
decision affects the schematic.

**Reverse if:** INA240 stock returns and the slower response proves fine in T-20.

### D-05 ISC060N06NM6 as the 60 V FET, BSC072N08NS5 as the 80 V fallback
**Decision:** use the ISC060N06NM6 as the 60 V FET, and keep the BSC072N08NS5 as the
80 V fallback.

**Why:**

* Lowest $R_{DS(on)}$ of the candidates (6.0 mΩ max).
* Lowest $Q_g$ and $Q_{oss}$.
* $V_{th,min}$ 2.1 V, which meets the ≥ 2 V requirement.
* Active and in stock.

**Rejected:**

* CSD18563Q5A: $V_{th,min}$ is 1.7 V.
* BSC097N06NS: 9.7 mΩ, and the TATMA1 variant is obsolete.

**Watch:** $Q_{rr}$ is 45 nC at 1000 A/µs vs the spec's 25 nC, which costs about +0.1 W.

**Reverse if:**

* T-07 shows the switch node above about 50 V: go to 80 V;
* or the measured $Q_{rr}$ loss is large. **review**

### D-06 Input bulk: electrolytic, damping resistor optional
**Decision:** use a 220 µF electrolytic with ESR ≤ about 1 Ω (including at 0 °C), and fit
a series-resistor footprint that defaults to 0 Ω.

**Why:**

* The candidate EEU-FR1H221 has about 30 mΩ ESR (distributor data, **UNVERIFIED**),
  below the spec's 0.1 Ω window.
* The D.7 model shows that the window is not needed. Any ESR from 10 mΩ to about
  1.6 Ω keeps ≥ 15 dB margin. That holds with a 5 mΩ/m cable too (≈ 25 dB with 10 mΩ
  ESR), because the bulk capacitance itself keeps $|Z|$ far below $|R_{in}|$.
* The Middlebrook optimum $R_d$ is 82 mΩ (1 m) to 115 mΩ (2 m), if damping is ever
  wanted.

**Reverse if:** the T-06 measurement of the real cable and source impedance shows a
higher peak than the model. In that case populate $R_d$ ≈ 0.1 Ω. **review**

### D-07 Voltage PI every ISR, not every 4th
**Decision:** run the voltage loop at 200 kHz, or include the 4× delay if decimating.

**Why:** with decimation 4, PM is 42° (< 45°); every ISR gives 60°.

**Alternative:** decimate and drop $f_{cv}$ to about 1.2 kHz.

**Reverse if:** the ISR CPU budget (Phase 3) does not fit. **review**

### D-08 Current-loop Kp at the worst corner, or gain-scheduled
**Decision:** either design $K_p$ at $V_{in}$ = 28 V and $L$ − 20 %, or scale $K_p$ by
$1/V_{in,measured}$.

**Why:** the spec's feed-forward is additive, so loop gain still scales with
$V_{in}/L$. Designed at 24 V with nominal L, the PM at 28 V with L − 20 % is 42.5°.

**Reverse if:** the measured L (T-04) is close to nominal and $V_{in}$ is fixed at 24 V
on the bench.

### D-09 Comparator delay includes an overdrive allowance
**Decision:** budget 120 ns for the TLV3201: 50 ns max tPD, plus about 75 ns to build
20 mV of overdrive at the 0.27 V/µs amplifier ramp.

**Why:** the datasheet tPD is specified at a fixed overdrive. At slow ramps, the time to
reach that overdrive adds to the delay.

**Reverse if:** T-09 measures less.

### D-10 Nucleo pin map
**Decision:** use the pin map in `nucleo-interface.md`: PWM on PA8/PA9, FAULT on
PA12 = FLT1, analog inputs on comparator-capable pins.

**Why:** these pins reach the Morpho headers with no on-board function. PA15 (FLT2)
needs SB7.

**Reverse if:** the CubeMX check (P-1) shows an AF conflict.

### D-11 VREF+: measure first, then decide
**Decision:** treat the Nucleo VREF+ as unknown (2.5 V or 3.25 V from the TL1431, or
VDD) until it is measured. Carry the ADC full scale as a parameter (`v_adc_fs`).

**Why:** UM2505 contradicts the spec's assumption that VREF+ is the 3.3 V regulator.

### D-12 Shunt: CSS2H-2512K-5L00F
**Decision:** use the CSS2H-2512K-5L00F, with Kelvin sense pads and a hot calibration
point.

**Why:**

* 2.5 W rating.
* TC ±75 ppm/°C including terminals; no verified part met ≤ 50 ppm.
* The WSL2512 at 5 mΩ is ±110 ppm/°C.

**Reverse if:** a 4-terminal part (WSK2512, **UNVERIFIED**) meets ≤ 50 ppm.

### D-13 Spec edits limited to verified errors (Rev 1.2)
**Decision:** edit `specification.html` only where a datasheet or a calculation proves
the text wrong or replaces a "verify" value. Each change is logged in the
revision-history table. Design choices (D-03 to D-08) are recorded here and in Rev 1.2,
but they do not rewrite unrelated sections.

### D-14 Rev A fault logic: second SN74LVC2G08 as the fault OR, latch powers up set
**Decision:** combine the active-low faults with a second SN74LVC2G08. Gate 1 ANDs
OVP_N with POR_N; gate 2 ANDs OCP_N with gate 1 and drives the latch P̅R̅E̅. POR_N is the
TPS62162 power-good with a 100 kΩ / 100 nF delay (10.5 ms).

**Why:**

* The SN74LVC2G08 datasheet is already verified (4.7 ns max), so no new part is needed.
  The shortlist had left the fault OR open (1G08 or 1G11, both unverified).
* OCP crosses only one gate. The D.2 chain in `primary_parts()` now includes that gate:
  0.491 µs and 6.70 A peak.
* The latch powers up in the fault state, so the bridge cannot switch until firmware
  clears it.

**Reverse if:** the fault logic is moved into one part with a verified datasheet.

### D-15 TPS62162 (fixed 3.3 V) instead of the adjustable TPS62160
**Decision:** use the fixed 3.3 V TPS62162 in the DSG package.

**Why:** it needs no feedback divider, so there are fewer parts and no divider tolerance
on the logic rail. SLVSAM2E p4 lists the fixed 3.3 V version in DSG (WSON-8) only.

**Reverse if:** the DSG package is unavailable; then use the TPS62160 in DGK with a
divider.

### D-16 Bidirectional TVS SMBJ33CA before the ideal-diode FET
**Decision:** fit the Bourns SMBJ33CA instead of the SMBJ33A, in the same position
(after F1, before Q3).

**Why:** a reversed input must not blow the fuse. At −28 V, the unidirectional part
conducts forward; the bidirectional part blocks up to V_WM = 33 V in both directions.
The forward data is the same row of Bourns SMBJ REV 09/20 p2: V_BR 36.7 / 40.6 V and
V_C 53.3 V at 11.3 A. The clamp and the D.3 ladder are unchanged.

**Reverse if:** a reverse transient beyond −36.7 V is expected. The TVS then clamps it
before Q3, which is the intended behaviour.

### D-17 12 V aux: LMR36015-Q1 at 2.1 MHz (LMR36015FSCQRNXRQ1)
**Decision:** use the adjustable 2.1 MHz LMR36015-Q1 variant, with spread spectrum and
FPWM, and a 6.8 µH inductor.

**Why:**

* **The plain LMR36015 is ruled out.** It comes only in 400 kHz (2 × 200 kHz) and
  1 MHz (5 × 200 kHz) versions (SNVSB49D p3). It has no SYNC pin, so syncing it to
  400 kHz is impossible.
* **The 2.1 MHz centre sits between harmonics.** It is 10.5 × 200 kHz, and the ±4 %
  spread band clears the 10th and 11th harmonics by 16 kHz (SNVSAY8D p4, p9).
* **Minimum on-time holds at the TVS clamp.** At 53.3 V in, the worst-case 2.444 MHz
  (oscillator max 2.35 MHz, p8, plus 4 % spread) gives a 92 ns on-time, above
  t_ON-MIN = 83 ns max (p8).
* **Feedback reference is verified:** V_FB is 1.0 V ±1.5 % (p7), so 110 k / 10 k gives
  12.0 V.

**Limit:** the oscillator tolerance (1.95–2.35 MHz) can move the band onto the 2.0 or
2.4 MHz harmonic. Spread spectrum then sweeps across it rather than producing a
stationary beat.

**Reverse if:** T-05 or a later bench test shows aux noise in the current or voltage
sense. In that case, move to a part with a SYNC input.

### D-18 OCP trip tolerance budget 6 %, not 3 %
**Decision:** `primary_parts()` budgets `trip_tol` = 6 %, which covers the computed
worst-case stack `schematic.trip_tolerance_stack()`: 6.35 A against 5.98 A nominal.
The D.2 peak becomes 6.88 A instead of 6.70 A.

**Why:**

* VTRIP and CSA_REF are both divided from +3V3, so the TPS62162 tolerance
  (+4 % in power-save mode, SLVSAM2E p6) scales the trip directly.
* The shunt adds 1.45 %, and the offsets and dividers add 0.5 %.
* The peak still meets the 8 A requirement and the 16.7 A Isat.

**Reverse if:** the threshold dividers are fed from the REF35300 (open item S-7). The
worst trip then becomes 6.11 A and the budget can return to ≈ 2 %.

### D-19 REF35300 fitted: it sources the OCP trip and CSA reference dividers
**Decision:** fit the REF35300 (3.0 V) and feed both threshold dividers from it:

* VTRIP: 18.7 k / 64.9 k, giving 2.329 V;
* CSA_REF: 30.9 k / 11.8 k, giving 0.829 V.

Together they set I_trip = 6.00 A. `primary_parts()` now *derives* `trip_tol` from
`schematic.trip_tolerance_stack()`, rounded up to 0.1 %: 2.1 %, giving a D.2 peak of
6.65 A. It also sets `v_ref_csa` to the divider's actual 0.829 V.

**Why:**

* The ±4 % +3V3 rail dominated the trip error (D-18). The REF35300 contributes 0.11 %:
  0.05 % initial + 12 ppm/°C × 40 °C + 40 ppm long-term + 70 ppm hysteresis
  (SNAS809C p5).
* The shunt (1.45 %) is now the largest term.

**Datasheet checks (SNAS809C p4–6):**

* Divider load is 106 µA against 10 mA recommended (p4), and load regulation is 6 ppm.
* C_L = 1 µF, inside the 0.1–10 µF stable range with ESR ≤ 0.4 Ω (p6). C_IN = 100 nF,
  meeting the ≥ 0.1 µF minimum (p6).
* Supplied from +3V3A, the headroom is 65 mV at the −3.5 % rail minimum, even with the
  120 mV dropout specified at 5 mA.

**Reverse if:** the +3V3A headroom proves too small on the bench. In that case, supply
U12 from a 5 V source or choose the 2.5 V REF35250 and re-pick the dividers.

D-18 (6 % budget) is superseded.
