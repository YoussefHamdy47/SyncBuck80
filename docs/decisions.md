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

### D-20 VOUT_SNS gets an OPA320 buffer (S-14)
**Decision:** U13 (OPA320, unity gain) buffers the VOUT_SNS_F tap after R13/C21. R47
and C55 (100 Ω / 1 nF C0G) sit at the ADC pin. Firmware samples VOUT_SNS for at least
24.5 cycles at 60 MHz.

**Why (`vout_adc()`, DS12288 Rev 6 Tables 66–67, pp. 139–141):**

* Unbuffered, the ADC sees 8.58 kΩ. Table 67 needs 247.5 cycles for that, which is
  4.33 µs of the 5 µs control period. With a shared sample capacitor the error is 35 LSB
  (0.14 V at the output).
* Buffered, the 20 LSB kick settles in 22.4 cycles, and the average-current error is
  0.41 LSB.
* The spec's 18.5 kHz sense pole is unchanged: R47/C55 adds a pole at 1.6 MHz.
* The other options are worse:
  * A dedicated ADC is not free: PA0 reaches only ADC1/ADC2, which also carry ISNS,
    VOUT_OVP and NTC_L.
  * A 22 nF pin capacitor would move the sense pole to 0.8 kHz.

**Open:** OPA320 stability into 1 nF through 100 Ω is not read (S-18).

### D-21 Threshold reference: REF35250 (2.5 V) instead of REF35300
**Decision:** U12 becomes the REF35250QDBVR (same SOT-23-6 pin-out, SNAS809C p3).

* CSA_REF: 28.0 k / 13.7 k, giving 0.821 V.
* VTRIP: 4.99 k / 64.9 k, giving 2.322 V.
* I_trip is 6.00 A nominal and 6.12 A worst case. `trip_tol` stays 2.1 %, and the D.2
  peak stays 6.65 A.

**Why:**

* Every SNAS809C p5 accuracy spec is stated at VIN = VREF + 0.5 V. A 3.0 V part on
  +3V3A never reaches that: it gets 0.185–0.43 V.
* The 65 mV dropout margin was thinner than the TPS62162 figures it relied on.
  * The −3.5 % is device accuracy without line and load regulation (SLVSAM2E p6, note 5).
  * The PSM ripple and the FB1 drop were not counted.
  * The 120 mV dropout is specified only at 5 mA.
* The REF35250 has 565 mV headroom. VIN stays above VREF + 0.5 V, so the p5 specs apply
  directly. Line regulation (120 ppm/V × 0.43 V = 52 ppm) is now in `thr_src_tol()`.
* Re-picking the dividers now costs nothing. After layout it would mean new resistor
  values and a new tolerance stack.
* If the reference sags, both thresholds scale together, so the trip moves *down* (the
  fail-safe direction). This holds with either part.

**Cost:** the optional VREF+ link (R46, DNP) would now give a 2.5 V full scale. VIN_SNS
reads to 42.5 V, still above the 32 V trip. VOUT_SNS clips; it already clipped at 3.0 V
(S-16).

**Reverse if:** a 5 V analog rail is added, in which case a 3.0 V or 4.096 V REF35 gains
range.

D-19's "reverse if" (headroom) is taken here. The rest of D-19 stands with the new values.

### D-22 POR_N pull-up R27 = 10 kΩ, C32 = 1 µF
**Decision:** R27 goes from 100 kΩ to 10 kΩ and C32 from 100 nF to 1 µF (τ about the
same). The delay after PG is 10.8 ms (`por_delay()`).

**Why:** POR_N also drives the UCC27282 EN pin, which has a 250 kΩ typ pull-down with
no min given (SNVSAQ5B p5).

* With 100 kΩ, POR_N high was 2.28 V at the −3.5 % rail, and 1.77 V if R_EN is half its
  typ value. That is below the 2.0 V EN threshold (p5) and the 2.0 V LVC V_IH
  (SCES198N p5).
* The driver could then stay disabled, or U7 could see POR_N as a permanent fault. Both
  are safe failures, but they stop the board from working.
* With 10 kΩ, POR_N high is 3.06 V (2.95 V at half R_EN).
* PG sinks 0.33 mA, against 2 mA at 0.3 V (SLVSAM2E p6).

### D-23 PRE_N gates EN_PWM directly (U14, closes S-4)
**Decision:** add U14, a second SN74LVC2G08 (the same part as U3 and U7), with
EN_PWM = Q̅ · PRE_N. U8 Q̅ now drives only LATCH_QN.

**Why:**

* With P̅R̅E̅ = C̅L̅R̅ = 0, the '74 drives Q̅ high. A LATCH_CLR_N stuck low (firmware bug,
  or an MCU fault state) used to enable HI/LI *during* a fault, defeating the hardware
  OCP/OVP. The firmware rule alone was not fail-safe.
* With U14, a fault forces EN_PWM low through one gate, whatever the latch does.
* This is also faster: PRE_N to EN_PWM is 4.7 ns, against 5.9 ns through the latch. The
  D.2 chain is now 0.490 µs.
* It needs no new part type and no Nucleo pin or polarity change.

**Remaining behaviour:** a stuck-low CLR re-arms the latch as soon as every fault input
has cleared. HRTIM FLT1 still sees FAULT. Firmware keeps the pulse-only rule.

**Schematic-gate checks that passed (I = inspection, C = calculation):**

* **Fail-safe states:**
  * +3V3 absent while +12 V is up: PG is high-Z and R27 goes to the dead rail, so
    POR_N = 0, driver EN is low and the latch is preset (I).
  * Nucleo absent or in reset: R16 and R17 pull the PWM inputs low, and R24 holds CLR
    inactive (I).
  * U6 unpowered: OCP_N reads low, which is a fault (I).
  * U12 output lost: VTRIP drops to 0 and OCP trips (I).
  * The UCC27282 input interlock blocks HI = LI = 1 (SNVSAQ5B p1).
* **Ratings:**
  * UCC27282 HI/LI: V_HIT 2.4 V max against the LVC output at 3.3 V (SNVSAQ5B p5).
  * TPS62162 EN at 12 V is within VIN + 0.3 V (SLVSAM2E p5; S-13 closed).
  * VIN_SNS stays ≤ 3.3 V at the TVS clamp (C).
* **Not fail-safe:**
  * Losing +3V3A alone (FB1 open) releases the LMV7235 open-drain output, so OVP_N reads
    "no fault". The firmware COMP2 OVP still covers it. Recorded; no change.
  * The 50 V capacitors at the 53.3 V clamp are open as S-17.

### D-24 VOUT_SNS divider rescaled to 90.9 kΩ / 10 kΩ (closes S-16)
**Decision:** R11 goes from 56 kΩ to 90.9 kΩ (0.1 %), and R12 stays at 10 kΩ. That
gives a ratio of 0.0991:

* 22 V (fixed OVP) reads 2.18 V at the pin;
* 24 V (22 V + 2 V margin) reads 2.38 V, below the 2.4 V ceiling.

So the ADC reads past the OVP level with VDDA, a 3.0 V or a 2.5 V VREF+, and the D-11
measurement no longer matters for range. R13/C21 stay at 100 Ω / 1 nF, which puts the
sense pole at 17.5 kHz (was 18.5 kHz).

**Loop model:** `voltage_loop()` now carries the ratio explicitly. The sense gain is ×
ratio, and the firmware gain K_v is per pin-volt (÷ ratio), so the loop gain is
unchanged and only the pole moves. Margins for `primary_parts()`:

| Operating point | Before (56 k) | After (90.9 k) |
|---|---|---|
| 12 V, 5 Ω | f_c 2.21 kHz, PM 60.3°, GM 12.3 dB | 2.20 kHz, 59.9°, 12.2 dB |
| 20 V, no load | 2.21 kHz, 58.6°, 12.3 dB | 2.21 kHz, 58.2°, 12.2 dB |
| 1 V, 0.25 Ω | 1.73 kHz, 98.0°, 13.5 dB | 1.73 kHz, 97.7°, 13.4 dB |

**Cost: a larger output LSB.**

| VREF+ | Before | After |
|---|---|---|
| 3.3 V | 5.32 mV | 8.13 mV |
| 3.0 V | 4.83 mV | 7.39 mV |
| 2.5 V | 4.03 mV | 6.16 mV |

* The D.6 INL term (2 LSB) grows from 10.6 to 16.3 mV at 3.3 V.
* With the external reference and 10 ppm dividers (C-7), the D.6 budget still meets
  the target with room: 20.7 / 30 mV at 5 V and 34.1 / 60 mV at 20 V.
* With the internal reference it now also misses at 5 V, by 0.4 mV. It already missed at
  20 V (F4).

**OVP:** the hardware OVP comparator (U9) has its own divider (R28/R29, 100 k / 10 k,
2.0 V at 22 V), so its threshold does not change.

The spec §7.2 divider (56 k / 10 k) is a design value, not a verified error (D-13), so
the spec text is not edited.

### D-25 Every capacitor on VIN is rated at or above the 53.3 V clamp (closes S-17)
**Decision:** do not rely on surge ratings.

* **C3–C8 and C40/C41:** TDK C3225X7S2A475K200AB (4.7 µF, 100 V, X7S, 1210; TDK product page
  product.tdk.com part_no=C3225X7S2A475K200AB).
* **C2:** Panasonic EEU-FR1J221L (220 µF, 63 V). The FR-A specification (28-Feb-20; read from a CERN mirror, manufacturer copy: Panasonic ABA0000C1259)
  gives no surge voltage on p1. It only says that DC plus ripple peak must not exceed the
  rated voltage. By the D-25 rule, the 50 V part is therefore up-rated. The EEU-FR1J221L
  is listed on p5.

**Middlebrook (D.7, `primary_parts()`, 1 m cable, |R_in| = 5.7 Ω):**

* With the bulk capacitor the peak is 0.27 Ω, a 26.5 dB margin (≥ 15 dB).
* With the ceramics at half the assumed capacitance the margin is 26.0 dB, so no extra
  capacitors are needed.
* Ceramics alone give 6.8 dB, unchanged; that is not the fitted configuration (D-06).

**ASSUMPTION / open (S-19):**

* The 100 V part's DC-bias derating is modelled the same as the 50 V model (2.0 µF each
  at 24 V). TDK publishes that curve only as a graph, which was not read.
* The EEU-FR1J221L size, ESR and ripple row on p5 did not extract cleanly. The D.7 model
  keeps the 0.3 Ω design-window ESR.

**S-18 (same session):** SBOS513F p19 §7.3.8 says the unity-gain OPA320 is stable with
up to about 1 nF of pure capacitive load, and suggests a 10–20 Ω series R beyond that.
U13 drives 1 nF through R47 = 100 Ω, so R47 stays.

### D-26 External ADC reference is mandatory: R46 fitted, VREF+ = REF35250
**Decision:** fit R46 (0 Ω). This makes U12 the Nucleo VREF+ through CN10-7, giving a
2.5 V full scale (`v_adc_fs`). The rest follows from that:

* **NTCs:** RT1–RT3 now go to VREF_TH instead of +3V3A, so they are ratiometric.
* **REF enable:** U14 gate 2 (spare) drives U12 EN = NUC_3V3_SNS · +3V3. R48 (10 kΩ)
  brings the sense in from CN7-16, and R49 (100 kΩ) pulls it down.
* **Nucleo:** remove JP8 (S-20).
* **Firmware:** keep VREFBUF off.

**Why:** D.6 meets the target only with the external reference.

* With 12 ppm/°C (REF35250 max, SNAS809C p5) and 10 ppm dividers it gives 13.2 / 22 mV
  at 1 V, 17.0 / 30 mV at 5 V and 31.0 / 60 mV at 20 V.
* With the internal VREFINT it fails at 5 V and 20 V (D-24).
* `d6_budget()` now follows `adc_ref_external`.
* R11/R12 (and the other ADC dividers) must therefore be 10 ppm/°C parts.

**Checks:**

* **ADC ranges at 2.5 V (`adc_ranges()`):**
  * ISNS clips at +6.71 A and −3.29 A. The 6.65 A fault peak reads 2.48 V, and −1 A
    reads 0.57 V.
  * With the shunt 1.45 % high, the clip moves to 6.62 A. The fault peak can then clip
    by up to 0.03 A, which is accepted: the OCP path is analog.
  * VOUT_SNS clips at 25.2 V, VOUT_OVP at 27.5 V, and VIN_SNS at 42.5 V (the 53.3 V
    clamp reading clips; the pin stays ≤ VDDA).
  * The NTCs never clip: 2.37 V at 125 °C with B = 3435 (ASSUMPTION).
* **VREF+ drive (`vref_drive()`):** the load is 3.95 mA worst case.
  * Dividers: 0.10 mA.
  * ADC1 + ADC2: 0.28 mA (140 µA max each at 4 Msps, DS12288 Table 66 p139).
  * Three 15 MSPS DAC channels for COMP1, COMP2 and COMP7: 2.87 mA (955 µA max each,
    Table 76 p159).
  * NTCs at 125 °C: 0.71 mA.
  * That is below the 10 mA rating (p4) and the 5 mA dropout test point (p5).
  * Load regulation of 237 ppm is now in the trip stack: worst trip 6.13 A, and
    `trip_tol` stays 2.1 %.
  * Capacitance is 1 µF (C53) + 1.1 µF (MCU VREF+ 100 nF + 1 µF, DS12288 Figure 16
    p81) = 2.1 µF, inside 0.1–10 µF (p6). Any MB1367 VREF+ capacitor adds to this (S-20).
* **Sequencing:** VREF+ − VDDA must stay ≤ 0.4 V (DS12288 Table 14, p82). With a
  free-running REF35250, an unpowered Nucleo (VDDA = 0) would see 2.5 V on VREF+.
  * REF_EN therefore follows the Nucleo 3V3.
  * The LVC inputs accept 3.3 V while U14 is unpowered (I_off).
  * REF_EN never exceeds U12 VIN (EN abs-max VIN + 0.3 V, SNAS809C p4).
  * Nucleo off: the thresholds are 0 V, but the bridge is already off (HI/LI
    pull-downs, POR preset, no PWM).
  * Nucleo powered later: the threshold ramp may glitch OCP_N and set the latch, which
    is safe; firmware clears it.
* **Nucleo change:** remove JP8 at both positions, so neither the TL1431 (2.5 V/3.25 V)
  nor VDD drives VREF+ (UM2505 §7.6.3 p24). Checking that MB1367 has no other source on
  VREF+ is open (S-20).

Closes S-7 (ISNS is now ratiometric to CSA_REF) and S-8. Supersedes the "VREF+ option"
wording of D-11; the bench measurement of VREF+ stays as a check.

### D-27 NTC dividers isolated from VREF_TH by 1.5 kΩ / 1 µF each
**Decision:** each NTC divider top is fed from VREF_TH through its own R50–R52
(1.5 kΩ 0.1 %), with C57–C59 (1 µF X7R) to GND at the divider top (nets NTC_TOP_HS,
NTC_TOP_LS, NTC_TOP_L). The NTC sits between that node and its tap; R43–R45 and
C49–C51 are unchanged.

**Why:** the REF35250 output (VREF_TH) sets the OCP trip, CSA_REF and the ADC VREF+. The
NTCs connect to it directly through off-board wiring, so noise coupled into that wiring
went straight onto the reference, and every NTC loaded it.

**Checks (`ntc_isolation()`, `thr_src_load()`, `adc_ranges()`):**

* **Isolation:** corner 106 Hz. A noise current coupled into the wiring reaches VREF_TH
  at 5.3 × 10⁻⁴ of its value at 200 kHz (−66 dB) and 1.1 × 10⁻⁴ at 1 MHz; the rest goes
  to GND through C57–C59. Each channel is also isolated from the other two.
* **Reference load:** the NTCs now draw 0.62 mA at 125 °C (was 0.71 mA), so the worst
  case is 3.86 mA (was 3.95 mA): 2.6× below the 10 mA rating (SNAS809C p4) and below the
  5 mA dropout point. Load regulation is 232 ppm (was 237); worst trip 6.13 A,
  `trip_tol` stays 2.1 %, D.2 peak 6.64 A.
* **Turn-on:** with C57–C59 empty, the REF sources at most 3.24 mA + 3 × 2.5 V / 1.5 kΩ =
  8.24 mA, under 10 mA. This sets R ≥ 1.11 kΩ, which is why 1.5 kΩ was chosen over 1 kΩ
  (10.7 mA).
* **Output capacitance:** C57–C59 sit behind 1.5 kΩ, far above the 0.4 Ω ESR bound, so
  they do not count toward the 0.1–10 µF stability window (p6). Still 2.1 µF.
* **NTC clip point:** 2.07 V at 125 °C (was 2.37 V) and 1.16 V at 25 °C (B = 3435,
  ASSUMPTION). Still ratiometric (the divider is R_iso + NTC over 10 kΩ), never clips.
  Firmware's temperature table must include the 1.5 kΩ.
* **ADC source:** ≤ 9.6 kΩ Thevenin at −40 °C, inside the R_AIN ≤ 10 kΩ row for
  247.5 cycles (DS12288 Table 67 p141).
* **Accuracy:** a 0.1 % R_iso is 1.5 Ω against 553 Ω of NTC at 125 °C, about 0.1 °C.

### D-28 OVP_THR comes from VREF_TH, not +3V3A
**Decision:** R30 hangs on VREF_TH. R30 / R31 = 4.99 kΩ / 20.0 kΩ 0.1 % (E96, ratio
0.2495), so OVP_THR = 2.001 V and the fixed trip is 22.01 V.

**Why:** from +3V3A the trip moved with the TPS62162 tolerance (+4 / −3.5 %).

**Checks:**
* `ovp_tolerance()`: ±1.03 % (21.78–22.24 V), dominated by the LMV7235 offset (0.67 %).
  Above the 21 V tracking limit and inside the 25.2 V VOUT_SNS range.
* REF35250 load: +0.10 mA, now 3.96 mA worst case; load regulation 238 ppm; worst OCP
  trip 6.13 A and `trip_tol` 2.1 % unchanged; D.2 peak 6.65 A.
* Turn-on bound: 9.24 mA, under 10 mA. It now also counts the current into the empty
  C24, C28 and C34; D-27's 8.24 mA left out C24 and C28.
* Sequencing: with the Nucleo off, VREF_TH and OVP_THR are 0 V. The bridge is already
  off (D-26); the latch may be set at power-up and firmware clears it.

### D-29 Kelvin sense lines are separate nets, joined by net ties
**Decision:**
* U4 IN+ / IN− are ISNS_P / ISNS_N. NT1 and NT2 (KiCad `NetTie_2`) join them to L_SH and
  VOUT at R10's pads.
* R11's top is VOUT_KS. NT3 joins it to VOUT at the J2 output post.
* The ties are on the board only (not in the BOM).

**Why:** as one net with the power path, the router could tap the sense lines anywhere
along the copper, adding IR drop to the current reading and the regulated voltage.

**Not chosen:** a 4-terminal shunt symbol and footprint; the R10 land pattern is still
open (S-10), and net ties work with any 2512 footprint.

**Layout rule:** each tie sits at the inner edge of its R10 pad (NT3 at the J2 pin);
route ISNS_P / ISNS_N as a pair. R28 (OVP divider) stays on VOUT.

### D-30 Input current sensing: second 5 mΩ shunt and INA296A3
**Decision:**
* R53 (CSS2H-2512K-5L00F, as R10) sits between the Q3 drain (new net VIN_RP) and VIN,
  upstream of C2, C3–C8, C40/C41 and the VIN_SNS divider. NT4 / NT5 are its Kelvin ties.
* U1 CATHODE stays on the Q3 drain, so the shunt drop is outside the ideal-diode loop.
* U15 (INA296A3) uses the existing CSA_REF: ISNS_IN = 0.821 V + 0.25 V/A × I_in,
  −3.29 to +6.71 A. R54/C60 = 100 Ω / 220 pF, C61 100 nF; ADC pin PC0 (CN7-38).

**Why:** measures efficiency on the board. Ahead of all the capacitors the shunt carries
DC input current, not the switched current.

**Checks:** full load 3.73 A (22 V) / 2.95 A (28 V), 1.75 V max at the pin. Middlebrook
margin 26.6 dB (26.5 dB without the shunt; 1 m cable). REF35250 load unchanged.
Efficiency error (RSS, 24 V → 20 V 4 A): 3.0 % uncalibrated, 1.5 % after a gain and zero
calibration, so quote efficiency from bench meters, not from this reading.

**Limits:** the measured Pin is taken at VIN, so it excludes F1, Q3 and R53 losses.
Reverse current is blocked by Q3, so the negative range is unused. Hot-plug inrush flows
through R53; its pulse rating is **UNVERIFIED**.

### D-31 Time-domain simulation of the control loop (`syncbuck.sim`)
**Decision:** simulate the controller that `loops.py` models, which is cascaded average
current mode (spec 8.1), not voltage mode. Gain scheduling is $K_{p,i} \propto 1/V_{in}$
measured (the D-08 option `loops.py` assumes by default) and $K_v \propto C_{out}(V_{set})$.
Spec 8.1 supplies the feed-forward, the current clamp and anti-windup.

**Result:** at 12 V the reference-step overshoot and the load-step dip agree with the
`loops.py` linear model. The simulated gain margin is higher, because `loops.py` counts
the 1.5 $T_s$ delay twice in the outer loop; its margins are therefore conservative.
Numbers are in `docs/calculations.md`.

**Assumptions:** $I_{set}$ = 5 A for the load steps (`i_set_sim`); 100 µs input rise
(`t_vin_step`); HRTIM step 184 ps (datasheet page **UNVERIFIED**).

**Reverse if:** the firmware runs the voltage PI decimated (D-07), uses a fixed
$K_{p,i}$ (D-08), or bench load steps disagree. **review**


### D-32 Current limiting: fixed inner clamp plus an outer CC loop; outer-loop delay counted once
**Decision:**
1. The $I_{ref}$ clamp is no longer the user's $I_{set}$. It is a fixed inner clamp
   $I_{ref,max}$ = 4.8 A (`i_ref_max`, rated 4 A + 20 %).
2. $I_{set}$ is a separate outer CC loop: an integrator at 200 Hz (`fc_cc`, $f_{cv}$/10)
   on ($I_{set}$ − $I_L$ measured), whose output $I_{cc}$ ∈ [0, $I_{ref,max}$] is the
   $I_{ref}$ ceiling. With the current loop closed its plant is ≈ 1, independent of load.
3. Handover: conditional integration, voltage integrator held ≤ $I_{cc}$; while $I_{ref}$
   is limited, $V_{ref}$ is held 0.1 V (`v_cc_track`) above $V_{out}$, then ramps back to
   $V_{set}$ at the soft-start slew.
4. `loops.voltage_loop`: the outer delay is $(N-1)T_s/2$ (the $I_{ref}$ hold), not
   $1.5\,N\,T_s$; the 1.5 $T_s$ is already inside the closed current loop.

**Why:** with the clamp at $I_{set}$ = 4 A, a 4 A load left no recharge current and
$V_{out}$ stayed ≈ 360 mV low (D-31). `loops.py` counted the 1.5 $T_s$ twice.

**Checks (`sim.py`, `tests/test_sim.py`):** 1 → 4 A at $I_{set}$ = 4 A settles in 0.62 ms,
steady-state error < 1 mV, ceiling dips to 4.56 A. 12 V, 6 Ω → 2 Ω → 6 Ω: CC at
4.00 A / 8.0 V, back to 12 V with 65 mV overshoot. Peak average $I_L$ 4.85 A + half the
worst ripple (28 V, D = 0.5, L −20 %) 0.66 A = 5.51 A against the lowest trip 5.87 A
(6.00 A − 2.1 %): 0.36 A margin. GM at 12 V, 5 Ω: `loops.py` 15.6 dB (15.8 dB without
the trigger shift) against 16.1 dB simulated; PM 65.9°. Every 4th ISR: PM 59.9°,
GM 12.2 dB, simulated 12.7 dB.

**Consequences:** spec Rev 1.3 (E-10, E-11). D-07's reason (PM 42° at decimation 4) was
this modelling error; running the voltage PI every ISR stays, but is no longer required.
A load at exactly $I_{set}$ sits on the CV/CC corner: the CC integrator only moves on
the measurement error, so firmware should compare against $I_{set}$ with the D.4
accuracy in mind.

**Reverse if:** bench CC transitions ring or overshoot, or the OCP trips at the clamp.

### D-33 LM74800-Q1 with back-to-back FETs: ideal diode, inrush ramp, 32 V OV cut-off, UVLO
**Decision:** U1 is the TI LM74800-Q1 (DRR WSON-12, SNOSD95C) in the common-drain
topology (§10.2 p19). Q3 (DGATE) is the ideal diode from VIN_FUSED to VIN_CD. Q4
(HGATE) is a second ISC060N06NM6 from VIN_CD to VIN_RP, ahead of R53.
- **Inrush:** C63 = 47 nF from HGATE to GND. dV/dt = I_HGATE / C63 = 0.83 / 1.17 / 1.60 V/ms
  (39 / 55 / 75 µA, p6; Eq. 2 p16). Into 258 µF on VIN (bulk + 8 ceramics at 0 V bias),
  that is at most 0.41 A, with a 17–34 ms ramp at 28 V.
- **OV:** R55 / R56 = 100 k / 4.02 k from SW. Cut-off 31.9 V (30.3–33.4 V worst case),
  recovery 29.2 V.
- **UVLO:** R57 / R58 = 100 k / 6.34 k from VIN_CD. On at 20.6 V (19.7–21.7 V), off at
  19.0 V, so the firmware 19.5 V UVLO acts first, and the converter is always on at 22 V.
- **Other parts:** C1 = 220 nF CAP–VS; C62 = 100 nF 100 V VS–GND. RTN (EP) is floating.

**Why:** the LM74700 has no inrush control and no OV disconnect. The datasheet values
are from SNOSD95C pp3–6, 16, 19, 23–24 and 43, read as extracted text.

**Checks (`schematic.lm74800()`, `test_lm74800_d33`):**
- R53 peak 0.84 mW against its 2.5 W continuous rating. The CSS2H pulse curve is not on
  file, so the continuous rating is used as the bound.
- F1 sees an I²t of 2.7 mA²s.
- Ladder current is over 900 × the 200 nA input leakage.

ERC 0, the netlist test passes, and 136 tests pass.

**Assumptions / UNVERIFIED:**
- C63's GND end (Fig. 9-3 is a drawing). It is consistent with Eq. 2.
- No series R with C63. It is optional (p16); OV turn-off discharges 47 nF at ≥ 168 mA.
- ISC060N06NM6 V_GS(max) ≥ 15 V and Q4 SOA for 11.5 W falling over 17–34 ms (0.10 J) (S-2).
- C_iss for the C1 rule.
- WSON-12 footprint EP 1.5 × 2.5 mm against DRR0012E 1.3 × 2.5 mm nominal (S-10).
- F1 part (requirements in `parts-shortlist.md` §9).

**Consequences:**
- The spec §9.4 reverse-polarity line ("LM74700-Q1 class") is not changed; it is not an
  error. The 32 V MCU comparator trip (C-4) stays: it stops switching in < 1 µs, while U1
  disconnects the source.
- `primary_parts()` loss model: Q4 adds one more `r_revpol` in series. That is not yet in
  the loss table.

**Reverse if:** Q4 SOA fails at the fastest ramp (then raise C63), or a bench hot-plug
shows OV chatter.

### D-34 LM74800 OV cut-off moved above the 32 V firmware trip
**Decision:** R56 = 3.74 k (was 4.02 k); R55 stays 100 k. Cut-off 34.1 V nominal,
32.5–35.8 V worst case (threshold min/max, 1 % resistors); reconnect 31.3 V (typ).
Supersedes the OV values in D-33.

**Why:** the 32 V in the D-33 task was an error: 32 V is the MCU comparator trip (C-4),
and U1 could act below it (30.3 V worst case). The window is now 32 V to the TVS minimum
breakdown of 36.7 V, with 0.5 V and 0.9 V margin.

**Where R55 senses:** R55 top is LM_SW, an internal switch to VSNS (SNOSD95C p3), and
VSNS is on VIN_CD, the common drain: input side of Q4, board side of the ideal diode Q3.
Board-side energy return therefore does reach it (through Q4 or its body diode). It cannot
trip it: foldback ends at 30 V, 2.5 V below the worst-case threshold.

**Closed the same day (S-2, F1):**

- **F1 = Vishay MFU1206FF06300P500** (6.3 A, 63 V DC, 50 A). The 5 A part allows only
  0.7 × 5 = 3.5 A continuous against 3.73 A.
- **Inrush slowed for Q4's SOA.** The D-33 ramp (0.41 A at V_DS = 28 V) was far above the
  DC line (≈ 0.09 A, ISC060N06NM6 p7; 0.06 A at T_C = 75 °C). C63 is now 2.2 µF with
  R59 = 1 kΩ in series, so the HGATE turn-off (OV, UVLO) stays fast. Worst-case inrush
  27 mA; total 29 mA at the start, margin 2.07×. Ramp about 1.1 s typ, 2.0 s worst.
- **U10 starts late:** EN divider R60 / R61 = 154 k / 10 k (18.6–21.7 V). Its soft-start
  current (≤ 0.23 A) flows through Q4 at V_DS ≤ 9.4 V: margin 2.05×.
- **Firmware:** no PWM until VIN has settled (≥ 1 s above UVLO).
- Both margins are close to 2×. They rest on these assumptions: C63 DC-bias loss ≤ 50 %,
  C2 +20 %, +12 V load at start ≤ 50 mA at 80 % efficiency, and V_DS from V_in = 28 V.

### D-35 Q4 is a linear-mode ASFET; faster inrush ramp; A-pin capacitor

- **Q4 = Nexperia PSMN4R8-100YSE** (LFPAK56E). Q3 stays ISC060N06NM6 (it never runs
  linear). DC SOA line from p4 Fig. 3, derated linearly to 0 W at 175 °C (p3 Fig. 1;
  below the sheet's own 125 °C curve): 3.14 A at 32.5 V, T_C 75 °C (was 0.045 A).
- **Requirement:** margin ≥ 3× at T_C 75 °C from UVLO-on (21.7 V) to the lowest OV
  cut-off (32.5 V), with C63 at −50 % (and −5 % tol, −1 % temp), all VIN capacitors at
  +tolerance, and the +12 V start-up load at 100 mA (was 50).
- **C63 = 100 nF 100 V C0G** (was 2.2 µF X7R): 550 V/s typ, worst inrush 0.49 A, ramp
  ≤ 88 ms (< 100 ms, so the DC line is conservative). Margins 6.4× at the 32.5 V start,
  11.4× at U10 start-up (V_DS 13.9 V, 0.76 A); the 21.7–32.5 V sweep's minimum is the
  32.5 V start. 68 nF would give 4.4×, 47 nF 3.0×: 100 nF keeps room for the graph
  reading. C0G removes the DC-bias question; MPN candidate TDK C3225C0G2A104J230AA is
  UNVERIFIED (maker page 403).
- **R59 stays 1 kΩ:** C63 discharge ≤ 50 mA (35.8 V + 14.5 V gate) against the 168 mA
  min HGATE sink (SNOSD95C p6).
- **C64 100 nF 100 V** from A (VIN_FUSED) to GND (SNOSD95C p4).
- C1 220 nF ≥ 10 × (1.0 + 8.29 nF) = 93 nF (p23) still holds.
- Energy in Q4 per start 0.14 J; F1 I²t 0.004 A²s against 0.516 A²s.
- `q4_soa_limit()`, `q4_start_soa(vin)`, `q4_soa_sweep()`, `q4_turnoff()`, `lm_ladder()`.
  `build.py` ran once more for this, then the schematic is frozen again.

## D-36: shield orientation over the Nucleo (2026-12-08)

The Nucleo sits turned 90° under the 100 × 80 mm shield, USB end to the left. UM2505
Figure 6: the headers are 63.5 mm apart and 45.7 mm long. In this orientation they take the
left half, leaving a 45 × 80 mm power area on the right that overhangs the Nucleo, and the
USB connector stays outside the shield. Aligned (unturned), only about 30 mm would remain
beside CN10. Cost: the Nucleo's mounting holes fall on the shield's left edge (not used),
and its two buttons are at that edge, partly under the shield.

## D-37: HRTIM fault routing and firmware parameters FD-01 … FD-06 (2026-12-12)

**Fault routing (RM0440 Rev 9 Table 228 p888, Table 83/84 p395, p964, p1120).** Each
HRTIM fault channel takes one source: its pin, one fixed comparator, or EEVx_muxout.
FLT1 is PA12 *or* COMP2, so COMP2 cannot use FLT1, and COMP7 has no fixed channel.
Decision: FLT1 = PA12 pin (external latch), FLT4 = COMP1 (direct), FLT5 = EEV5_muxout
with EE5SRC = 2 (COMP7, input OV), FLT6 = EEV6_muxout with EE6SRC = 1 (COMP2, tracking
OVP). No pin change. The EEV-path latency is not in DS12288 Table 60: measured at B1.
DAC mapping at INMSEL = 000: COMP1 DAC3_CH1, COMP2 DAC3_CH2, COMP7 DAC4_CH1 (Table 200
p769).

**Firmware parameters (now `Design` fields; firmware/ARCHITECTURE.md):**

| ID | Field | Value | Why |
|---|---|---|---|
| FD-01 | `i_comp1_trip` | 6.4 A | above the external trip max 6.13 A, below the ISNS clip 6.62 A (shunt +1.45 %): a backup, not a racing primary |
| FD-02 | `d_sample_on_enter` / `d_sample_on_exit` | 0.52 / 0.48 | sample-region hysteresis; both points ≥ T_s/4 from any edge |
| FD-03 | `n_precharge_periods` | 1 | low-side-only bootstrap pre-charge at soft-start; length checked at B1 |
| FD-04 | `vin_rise_slope_max` | 1 V/s (0.1 V between 100 ms averages) | input-stable "not rising"; the inrush ramp is ≥ 390 V/s |
| FD-05 | `v_ovp_sns_disagree` | 1 V | VOUT_SNS vs VOUT_OVP plausibility → sensor fault |
| FD-06 | `t_fw_vin_response_max` | 400 µs | firmware input UV/OV at the 5 kHz VIN rate (22 nF reservoir). **Accepted** instead of the spec's ~50 µs: COMP7 (OV) and the LM74800 (UV, 19.0 V) cover the fast cases |

**Slow ADC rates:** the HRTIM ADC post-scaler divides by at most 32 (p975), so the 5 kHz
VIN rate uses ÷20 (10 kHz) plus injected discontinuous mode (p624) with VIN in every
second slot.

## D-38: H1 placement review fixes and C15/C16 part (2026-12-12)

- **C15/C16 = KEMET A785MN227M1VLAS023** (A785 data sheet p7): 220 µF, 35 V, 23 mΩ,
  3.0 A rms at 125 °C, 10 × 10.2 mm, land p11. The 15 mΩ parts of the series are 10 × 16.5 mm
  tall (A785MW227M1HLAS015 is also 50 V). `Design.cout_bulk_esr` = 23 mΩ: ESR ripple
  12.2 mV p-p at 28 → 14 V, ESR zero 31 kHz; ≥ 10 mΩ keeps the D.7 margin. The Appendix A
  tests keep the spec's 15 mΩ numbers explicitly.
- **Hot loop:** C3-C8 upright in one row across the Q1-tab / Q2-source line, so every
  capacitor closes on L1 without vias; C3-C5 next to the FETs set the loop (14.5 × 9.4 mm).
- **Gate driver below the SW band:** U2 had blocked the only SW path to L1. The SW band
  (Q1 sources, Q2 tab → L1) is now a keep-out; LO runs under Q2 over PGND (7.3 mm), the
  HO/HS pair crosses the band (9.2 mm). L1 moved 1.2 mm right.
- **Aux supplies moved to x 68-75, y 66-77**, ≥ 15 mm from the CN7 ADC pins; the VOUT_SNS
  RC chain (C21, R47, C55) packed in the analog island, C55 at CN7-28.

## D-39: R10/R53 = Isabellenhütte BVT-I-R005-1.0 (2026-12-12)

**Why:** the CSS2H-2512K-5L00F (D-12, D-30) is out of stock at Digi-Key with no backorders.

| Candidate | R, tol | Power | TCR | Stock (search snapshot 2026-12-12) | Verdict |
|---|---|---|---|---|---|
| **Isabellenhütte BVT-I-R005-1.0** (ISAOHM, AEC-Q200) | 5 mΩ, 1 % (p1) | 2.5 W at 70 °C, 1.5 W at 100 °C terminal (p3) | 0 ± 50 ppm/K, 20–60 °C (p3) | Digi-Key ~9.6k | **Chosen** |
| Thin Film Tech D1MPAC2512QR005FA-T4 | 5 mΩ, 1 % | 3 W | ±50 ppm/°C (code, UNVERIFIED) | Digi-Key ~11k | Alternate; land and datasheet not checked |
| Bourns CSS2H-2512K-5L00F | 5 mΩ, 1 % | 2.5 W | ±75 ppm/°C | 0, no backorder | Dropped |

- **Land:** BVT p2 pcb-layout proposal: l 7.0, w 3.4, a 1.8 mm → 1.8 × 3.4 pads, 3.4 mm
  inner gap, with a sense tab per pad turning toward one long side. Same power pads as the
  CSS2H land, so `R_2512_6332Metric_Kelvin` and both placements stay (U4:2 → R10:1
  4.97 mm before and after). The BVT drawing does not dimension the sense tabs; the CSS2H
  strips are kept.
- **Design:** dissipation is 0.08 W (R10, 4 A) and 0.06 W (R53), far below 1.5 W at 100 °C.
  `r53_p_rated` = 2.5 W (P70) unchanged. `shunt_tc` stays 75 ppm/K as an envelope: the
  BVT's ±50 ppm/K is specified for 20–60 °C only and the model assumes a 60 °C rise.
  `shunt_tol` 1 % now verified (ordering code "-1.0").
- **Not verified:** stock counts come from search snapshots (Digi-Key and Mouser block
  automated access); confirm at order. The p5 pulse curve has no R005 line (R53 inrush
  peak 0.84 mW, D-34, so not limiting).
- Datasheet: `docs/datasheets/r10-isa-bvt.pdf` (issue 06-Nov-2025).

## D-40: H2 power routing by script (2026-12-13)

- **Choice:** power copper is generated by `hardware/kicad/route_power.py`, not drawn by hand,
  so a placement change reruns it. Pours carry every power path; inner layers parallel them.
- **L3:** GND except Q1's VIN copper (x 47-72, y 5.5-31.5, 6.32 cm2 filled, >= 5 cm2 of §6/§8),
  joined by 18 vias above/left of Q1's tab and 8 at R53. The vias stay outside the C3 loop.
- **SW:** only the band and Q2's tab (1.11 cm2 with L1 pad 1); stops at y 32.4 so HS can join
  at U2's top edge; HO crosses on L4.
- **Hot loop:** C3-C8 VIN pads to Q1's tab and PGND pads to Q2's sources on L1 only; the
  12 PGND vias to L2 sit on the row's outer edge (y 34.25).
- **Left for H3/H4:** SW pads of U2/C9/R6, the VOUT/VIN divider taps (R28, R33) and the aux rails.

