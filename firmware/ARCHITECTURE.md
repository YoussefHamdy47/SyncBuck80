# SyncBuck-80 Rev A firmware architecture (F1)

Target: NUCLEO-G474RE (STM32G474RE, Cortex-M4F at 170 MHz) under the Rev A power board.
Pins come from `docs/nucleo-interface.md` §1. Numbers come from
`calculations/syncbuck` (`primary_parts()`). Where this document proposes a new number,
it is marked **FD-xx** (firmware decision). F2 adds it to `Design` and logs it in
`docs/decisions.md`. Firmware never hard-codes a design value (see §7.3).

**Sources**

* DS12288 Rev 6: Table 59 p134 (HRTIM), Table 60 p135 (fault latency), Table 66 p138
  (ADC clock), Table 67 p141 (R_AIN against sampling time, already in
  `schematic.ADC_RAIN_MAX_12B`), Table 79 p163 (COMP). The extracted text of Tables 60
  and 79 is jumbled. Only the values given below were read with confidence.
* **RM0440 Rev 9** (March 2025) is `docs/datasheets/rm0440.pdf`. Page numbers are the
  printed ones (PDF page − 1). All register-level claims were checked in F2a (§8.1). One
  change came out of it: COMP2 and COMP7 reach the HRTIM through EEV-sourced fault
  channels (§1.1). No pin moves.

---

## 1. Peripheral plan

| Function | Peripheral | Pin | Notes |
|---|---|---|---|
| PWM_H / PWM_L | HRTIM1 Timer A, CHA1 / CHA2, complementary | PA8 / PA9 | 200 kHz, dead time in the HRTIM |
| Timing reference for ADC triggers | HRTIM1 Timer A compares (CMP3, CMP4) | — | §1.2 |
| External fault latch (OCP, fixed OVP, POR) | HRTIM1 FLT1 (FLT1SRC = pin), active high | PA12 | FAULT = U8 Q |
| Second OCP | COMP1 (INP = ISNS) with DAC3_CH1 → FLT4 (FLT4SRC = COMP1) | PA1 | FD-01 |
| Tracking OVP | COMP2 (INP = VOUT_OVP) with DAC3_CH2 → EEV6 → FLT6 | PA7 | Vset + 1 V |
| Input OV 32 V | COMP7 (INP = VIN_SNS) with DAC4_CH1 → EEV5 → FLT5 | PB14 | |
| Control samples | ADC1 (ISNS, IN2), ADC2 (VOUT_SNS, IN1), triggered together by HRTIM | PA1, PA0 | regular group |
| Slow samples | ADC1/ADC2 injected group, HRTIM-triggered, half a period away from the control sample | PB14, PC0, PC2, PC3, PA4, PA7 | §1.3 |
| LATCH_CLR_N | GPIO, open-drain, idle released (R24 10 k pull-up to the power board +3V3) | PC8 | §4.3 |
| Supervisor tick | TIM6, 1 kHz | — | |
| Watchdog | IWDG, about 10 ms | — | §5 |
| Host link | LPUART1 to the ST-LINK VCP, DMA | PA2 / PA3 | F5 |
| Cycle counter | DWT CYCCNT | — | ISR timing, always compiled in |

Open-drain on PC8: the Nucleo 3V3 and the power-board +3V3 are separate rails
(`nucleo-interface.md` §3). A push-pull high would back-feed a power board that is
off.

### 1.1 HRTIM: 200 kHz complementary PWM with dead time

* f_HRTIM = 170 MHz. With the DLL (×32) the resolution is t_RES = 184 ps (DS12288
  Table 59 p134, `Design.t_pwm_res`). Period: 5 µs / 184 ps = **27 200 counts**. This
  fits the 16-bit period register with CKPSC = 000 (×32, 184 ps, minimum PWM frequency
  83.0 kHz; RM0440 Table 231 p889). Period and compare limits at CKPSC = 0 are
  0x0060 … 0xFFDF (Table 232 p893); 27 200 = 0x6A40 is inside.
* **Symmetric pulse in up-counting mode.** CHA1 is set on CMP1 = (1 − D)·PER/2 and reset
  on CMP2 = (1 + D)·PER/2. The on-time is then centred on PER/2 and the off-time on the
  period rollover, for any D. This needs only set/reset on compare, which every HRTIM
  timer has. The up-down counting mode would do the same; it is not needed.
* Preload on, with update at the Timer A rollover (repetition event). CMP1 and CMP2 always
  change together, so the pulse stays symmetric.
* CHA2 is the complement of CHA1, made by the HRTIM dead-time generator. Rising and
  falling dead time are both **50 ns** (`Design.t_deadtime`, spec §4.7). The DTG step
  is t_HRTIM/8 = 0.735 ns (Table 59), so 50 ns is 68 steps. Dead time is tuned on the
  scope (spec §4.7). It is a `Design` parameter, not a constant in C.
* Duty clamp: D ≤ `d_max_fw` = 0.94. This gives 300 ns of low-side time per period for the
  bootstrap. The lower end is 0. The minimum on-time at 1 V / 28 V (D = 0.036, 180 ns) is
  far above the HRTIM resolution. Very short pulses that the driver cannot pass show up at
  bring-up (B1).
* Idle / fault state of both outputs: inactive (low). R16/R17 on the power board pull PWM_H and PWM_L low
  when the pins are high-Z (reset, no Nucleo).
* **Fault inputs:** FLT1 is the digital PA12 input, polarity high, no digital filter. The
  latch output is clean, and every filter step adds latency. Digital fault latency is
  9 ns typ / 20 ns max (Table 60 p135). The three comparators enter as internal fault
  sources, with analog fault latency 16 ns typ from COMPx_INP to the output (Table 60;
  max not read cleanly). Fault lock bits (FLTxLCK) are set after configuration; they make
  FLTxE, FLTxP, FLTxSRC and FLTxF read-only (RM0440 p967).
* **Fault-channel routing (settled in F2a).** Each FLTx takes exactly one of three
  sources, chosen by FLTxSRC[1:0]: 00 its pin, 01 one fixed comparator, 10 EEVx_muxout;
  11 is reserved (RM0440 Table 228 p888, Table 84 p395, FLTxSRC description p1120).
  Fixed pairs: FLT1 PA12/COMP2, FLT2 PA15/COMP4, FLT3 PB10/COMP6, FLT4 PB11/COMP1,
  FLT5 PB0 (or PC7)/COMP3, FLT6 PC10/COMP5. So FLT1 cannot take PA12 *and* COMP2, and
  COMP7 has no fixed fault channel. EEVx_muxout is taken right after the EExSRC input
  multiplexer (p964), and the EEV multiplexer reaches comp2_out on EEV1 (EExSRC = 1) and
  EEV6 (EExSRC = 1), comp7_out on EEV5 (EExSRC = 2) and EEV10 (Table 83 p395). Routing:

  | Fault | FLTxSRC | Source | Signal |
  |---|---|---|---|
  | FLT1 | 00 | PA12 pin | external latch, U8 Q |
  | FLT4 | 01 | COMP1 | second OCP (FD-01) |
  | FLT5 | 10 | EEV5_muxout, EE5SRC = 2 → comp7_out | input OV 32 V |
  | FLT6 | 10 | EEV6_muxout, EE6SRC = 1 → comp2_out | tracking OVP |

  No pin change. EEV5 and EEV6 are used only as fault sources (their pins stay free).
  All four: polarity high, FLTxF = 0000, so the fault acts asynchronously, without the
  f_HRTIM clock (p964). DS12288 Table 60 gives no latency for the EEV-sourced fault
  path; the expectation is the analog-fault figure plus the multiplexer. It is measured
  at B1 (COMP7 and COMP2 trip to PWM_H low).

### 1.2 ADC trigger timing (spec §7.1, §13; D.5)

**Sample points.** The inductor current at the middle of the on-time or the off-time
equals its average. We sample in the longer interval (spec §7.1):

| Region | Sample at | Update at | Effective delay | Time left for the ISR |
|---|---|---|---|---|
| D ≥ 0.5 (on-time sample) | PER/2 + offset | next rollover | ≈ 1.0 T_s | ≈ 1.75 µs after end of conversion |
| D < 0.5 (off-time sample) | rollover + offset | next rollover | ≈ 1.5 T_s | ≈ 4.2 µs |

The region switches with hysteresis: to on-time sampling at D > 0.52, back at D < 0.48
(**FD-02**). Both points stay at least T_s/4 (1.25 µs) away from any edge near D = 0.5.

**τ-delayed current sample.** The CSA delays a ramp by τ = 1/(2π·BW) =
**145 ns** (INA296A3, 1.1 MHz; `review.csa_tau`). The ISNS RC adds 22 ns
(`schematic.isns_tau`), so the total is 167 ns. The SAR holds the value at the *end* of the sampling window. The trigger
therefore fires at

  t_trig = t_mid + τ_total − t_samp(ISNS) − t_LATR

where t_samp(ISNS) = 12.5 cycles (`adc_min_cycles` for 100 Ω: 7.0 cycles → 12.5).
At 42.5 MHz (below) that is 294 ns, so the trigger fires about 130 ns *before* the
interval midpoint. The τ value is a `Design` parameter. It is re-measured at T-20 and
updated there. **Source: HRTIM ADC trigger 1 on Timer A CMP3** (ADC1TAC3, RM0440
p1108), which ADC1 and ADC2 take as regular trigger hrtim_adc_trg1 (EXTSEL 10101, p618).
CMP3 always marks the control sample; the ISR moves its *value* between the on-time and
off-time point as the region changes, so the trigger source is never switched. The
injected triggers (hrtim_adc_trg2/4, and the even triggers 6/8/10) offer Timer A CMP2,
CMP4 or period but not CMP3 (p1111, p1115, p1125). So the slow samples use **trigger 2
on Timer A CMP4** (ADC2TAC4), placed half a period from CMP3.

**ADC clock: synchronous HCLK/4 = 42.5 MHz** (f_ADC max 60 MHz, Table 66 p138). We use the
synchronous clock because it gives a fixed trigger-to-sample latency, with no ±1-cycle
jitter from an asynchronous clock. The sampling cycle counts below come from the
60 MHz table. At 42.5 MHz each cycle is longer, so the same count is conservative.

| Channel | ADC | Source impedance | Sampling | Conversion total | Time |
|---|---|---|---|---|---|
| ISNS | ADC1 IN2 | 100 Ω (INA296 RC) | 12.5 cyc | 25 cyc | 0.59 µs |
| VOUT_SNS | ADC2 IN1 | OPA320 buffer, 100 Ω / 1 nF | 24.5 cyc (`vout_adc` → 22.4) | 37 cyc | 0.87 µs |

ADC1 and ADC2 start on the same HRTIM trigger, so the two samples are taken at the same
moment. The control ISR is the **ADC2 end-of-conversion** (the later one). It reads both
data registers.

### 1.3 Slow channels

| Signal | Pin / ADC | Rate | Why |
|---|---|---|---|
| VIN_SNS | PB14, ADC1 IN5 | **5 kHz** (`f_vin_sample_max`) | 22 nF pin reservoir recovers between samples (`vin_adc`: 0.93 LSB charge share) |
| ISNS_IN | PC0, ADC12 IN6 | 1 kHz | efficiency / input power (D-30) |
| VOUT_OVP | PA7, ADC2 IN4 | 1 kHz | plausibility check of the OVP divider against VOUT_SNS |
| NTC_HS / NTC_LS / NTC_L | PC2, PC3 (ADC12), PA4 (ADC2 IN17) | 1 kHz, round robin | thermal derating |
| VREFINT, die temperature | internal | 10 Hz | self-test of VREF+ (§3.1) |

These run in the injected groups, triggered by HRTIM trigger 2 (Timer A CMP4) half a
period away from the control sample. **Rates:** the post-scaler ADCxPSC[4:0] divides by
at most 32 (RM0440 p975, HRTIM_ADCPS1 p1128), so the slowest trigger is 6.25 kHz; it
cannot give 5 kHz or 1 kHz alone. Plan: ADC2PSC = 19 (÷20, 10 kHz) and injected
discontinuous mode (JDISCEN = 1: one channel of the JSQR sequence per trigger, p624).
ADC1 JSQR = VIN, ISNS_IN, VIN, NTC_HS gives VIN exactly 5 kHz (`f_vin_sample_max`) and
the others 2.5 kHz; the supervisor reads the latest value at 1 kHz. ADC2 does the same
for VOUT_OVP, NTC_LS, NTC_L. **Rule: an injected conversion must end before the next control
trigger.** If one is still running, the control conversion waits, and the sample
moves. Each slow conversion is ≤ 47.5 + 12.5 cycles = 1.4 µs, which fits in the free half-period.
Because of the pin reservoirs (22 nF on VIN_SNS, 100 nF at the NTC pins per
`nucleo-interface.md` §3), short sampling times are fine. **Check in H3/H4 that the
100 nF NTC pin capacitors are in the schematic.**

The control ISR uses VIN at 5 kHz. 1/V_in is computed once per VIN sample and used for
the feed-forward and for Kp_i = ω_ci·L/V_in. This matches `sim.py` (`n_vin`).

### 1.4 COMP and DAC thresholds

The DACs are internal channels with no output pin, which avoids PA4 (NTC_L), the DAC1 pin. The
reference is VREF+ = 2.5 V, so a code is V / 2.5 × 4096.

| Comparator | Input | DAC | Threshold | Pin voltage | Code | Source |
|---|---|---|---|---|---|---|
| COMP1 | ISNS | DAC3_CH1 | **6.4 A** (FD-01) | 0.821 + 6.4 × 0.25 = 2.421 V | 3967 | see below |
| COMP2 | VOUT_OVP | DAC3_CH2 | V_set + 1 V, held on downward steps | (V_set + 1) × 0.0909 | 298 … 3128 (2 … 21 V) | spec §9.1, §9.3 |
| COMP7 | VIN_SNS | DAC4_CH1 | 32 V (`v_ovp_hw`) | 1.882 V (`vin_sense`) | 3084 | spec §9.4 |

* **DAC → COMP mapping:** INMSEL = 000 selects DAC3_CH1 for COMP1, DAC3_CH2 for COMP2
  and DAC4_CH1 for COMP7 (RM0440 Table 200 p769).
* **FD-01, COMP1 = 6.4 A.** The external OCP trips at 6.00 A ± 2.1 % (`trip_tol`), so at
  most 6.13 A. The ISNS ADC clips at 6.62 A with the shunt 1.45 % high (`adc_ranges`). A
  COMP1 threshold of 6.4 A stays above the external trip, so the external path normally
  acts first and the cause is unambiguous. It stays below the clip, so COMP1 still sees
  the current. It is the backup path, not a second, racing primary.
* Hysteresis: a medium HYST setting (Table 79 p163 gives 9 mV typ at HYST = 2) on all
  three. Blanking: none in Rev A. The INA296 bandwidth and the 22 ns RC already filter
  the recovery spike (spec §9.2). COMP blanking from an HRTIM compare is available if
  bring-up shows false trips (T-09).
* COMP propagation delay 16.7 ns typ / 31 ns max to the output pin, with 50 pF (Table 79).
* **Tracking OVP update rule (spec §9.3).** When V_set rises, the threshold rises at
  once. When V_set falls, the old threshold is held until the measured V_out is within
  0.5 V of the new setpoint, then it steps down. The supervisor runs this rule at 1 kHz.
  A DAC write is atomic. Ceiling: 21 V (V_set,max + 1). The external 22 V comparator is
  independent of firmware.

### 1.5 VREF+ (D-26)

VREF+ is the external REF35250 2.5 V through R46. JP8 must be removed (S-20). **VREFBUF
stays off:** VREFBUF_CSR has ENVR = 0 and HIZ = 1, so the VREF+ pin is an input. This is
written explicitly at boot. That is also the reset state: VREFBUF_CSR resets to
0x0000 0002, HIZ = 1, ENVR = 0 (RM0440 §23.4.1 p766). Nothing else
in the code may touch VREFBUF. A unit test checks the generated register image.

---

## 2. Control ISR timing budget

### 2.1 What runs (cascaded average current mode, as in `loops.py` and `sim.py`)

The ISR runs once per period, at 200 kHz. It is split so that the duty update happens
first. This is the **critical path**. It must be done before the next rollover. In the D ≥ 0.5
region only ≈ 1.75 µs are available.

**Critical path**

1. Read ISNS and VOUT_SNS from the ADC data registers. Scale them with the calibration
   gain and offset.
2. CC integrator: I_cc ← clamp(I_cc + k_cc (I_set − I_L) T_s, 0, I_ref,max).
3. Voltage PI (every ISR, N = `v_loop_decimation` = 1). Steps: V_ref recovery ramp,
   conditional integration, integrator ≤ I_cc, clamp I_ref to
   [I_neg(V_in), min(I_cc, 4.8 A)], and the CC hold V_ref ≤ V_out + 0.1 V.
4. Current PI with Kp_i = ω_ci L / V_in, feed-forward V_out/V_in, clamp to
   [0, 0.94], and conditional integration.
5. Duty → CMP1/CMP2 counts. Write both with preload.

**Non-critical part**

6. Firmware OVP: V_out > V_set + 1 V for 10 consecutive samples (50 µs) → software fault.
   Spec target 100 µs.
7. Change the ADC trigger source if D crossed the hysteresis band.
8. Log: decimated ring buffer for the host link.
9. Heartbeat counter for the watchdog (§5).

### 2.2 Cycles

At 170 MHz one period is **850 cycles**. Spec §13 gives the ISR a budget of **2 µs
(340 cycles)**. The hard deadline is about 1.75 µs (≈ 300 cycles) for the critical
path in the on-time region, and the next EOC (≈ 700 cycles) for everything else.

| Item | Estimate (cycles) | Basis |
|---|---|---|
| Exception entry + exit, FPU context (lazy stacking) | 40–60 | Cortex-M4 12-cycle entry, plus FP stacking |
| Read 2 ADC registers, scale to float | 15–20 | APB/AHB reads plus VFMA |
| CC integrator + clamps | 10–15 | the M4 FPU has no VMAXNM, so clamps are compare + branch |
| Voltage PI, ramp, anti-windup, clamps | 40–60 | |
| Current PI, Kp(V_in), feed-forward | 25–35 | 1/V_in precomputed, so no VDIV in the ISR |
| Duty → counts, 2 compare writes | 10–15 | |
| **Critical path subtotal** | **140–205 (0.8–1.2 µs)** | target ≤ 300 |
| OVP check, trigger switch, log, heartbeat | 30–50 | |
| **Total** | **170–255 (1.0–1.5 µs)** | spec budget 340 |

These are estimates, not measurements. F3 measures them with DWT CYCCNT on every ISR
(minimum, maximum, and a histogram over the host link), then confirms them on the scope
with a GPIO toggle (T-20). That leaves the CPU 55–70 % for the supervisor, UI and comms.

**What makes the estimate hold:**

* The ISR code and its data are in **CCM SRAM**, with zero wait states. Flash at 170 MHz
  needs wait states, and the ART cache only helps code that loops.
* Single-precision float only. `-mfloat-abi=hard -mfpu=fpv4-sp-d16`, `-fsingle-precision-constant`, no
  `double` anywhere (a compiler warning is set as an error). There are no divisions in the ISR.
* No calls into HAL, no `printf`, no locks. The ISR shares data only through
  single-writer variables and a lock-free ring buffer.

**If the critical path misses the on-time-region deadline**, update at the *second*
rollover. The delay becomes 2.0 T_s. `loops.py` at 2.0 T_s gives the current loop
PM 47.1° / GM 7.5 dB (10 kHz crossover). It still meets the ≥ 45° / 6 dB targets, but
with little margin. The 1.5 T_s model gives 56.1° / 9.9 dB, and 1.0 T_s gives 65.2° / 13.4 dB.
The voltage loop is ≈ 66° in all three cases. **`Design.delay_periods` = 1.5 is the
off-time-region value. In the on-time region it is 1.0, which only adds margin.** F3
checks both values in the host tests.

### 2.3 Interrupt priorities

| Priority | Source | Work |
|---|---|---|
| 0 | HRTIM fault (FLT1, COMPs) | Outputs are already off in silicon. Set state = FAULT, record the cause and a snapshot (I_L, V_out, V_in, D). |
| 1 | ADC2 EOC: control ISR | §2.1. Returns at once if state ∉ {SOFTSTART, RUN}. |
| 2 | TIM6 1 kHz: supervisor | state machine, slow channels, derating, OVP tracking, watchdog |
| 3 | LPUART DMA | comms |
| — | main loop | UI, command parser, flash writes (only while the output is off) |

---

## 3. State machine

```
        reset
          │
        INIT ──► SELFTEST ──fail──► LOCKOUT (code 7)
                    │ok
                    ▼
   ┌──────────►  OFF  ◄──────────────── user Output-Off, or Vin < 19.5 V
   │              │ Vin ≥ 20.5 V
   │              ▼
   │        INPUT_WAIT ── Vin < 19.5 V ──► OFF
   │              │ input stable for 1 s (§3.2)
   │              ▼
   │          READY (output off, stable input) ── user Output-Enable
   │              ▼
   │         SOFTSTART ── ramp done ──► RUN {CV ⇄ CC}
   │              │                        │
   │              └──────── any fault ─────┴──► FAULT
   │                                             │
   │                         retry rule (§4.3) ──┤──► SOFTSTART (hiccup)
   └────────── auto-recover causes (UV, input OV, OT) once clear: OFF → INPUT_WAIT
                                                 └──► LOCKOUT (user reset)
```

* **Only one function enables the PWM outputs:** `pwm_outputs_enable()`, called only
  when SOFTSTART is entered. Every other path can only disable them.
* **OFF / INPUT_WAIT / READY:** the HRTIM outputs are disabled, the latch is left as it is
  (set at power-up by POR, D-14), and the control ISR is idle.
* **SOFTSTART** (spec §8.4):
  * V_ref ramps from the *measured* V_out to V_set over `t_softstart` (10 ms default,
    1–50 ms).
  * The integrators start from the pre-biased state: current integrator = V_out/V_in
    duty, so the first period draws no current, and voltage integrator = 0.
  * I_neg is held at 0 during the ramp, so a pre-charged output is not pulled down.
  * The first period runs with the high side held off, as low-side-only bootstrap
    pre-charge (FD-03). Its length is checked at B1.
* **RUN:** CV and CC are not separate states. The clamp and the outer CC loop do the
  handover (D-32). The state records which limit is active, for the LED and the log.
* Setpoint changes in RUN: a downward step ramps V_ref at the soft-start slew. The
  energy-return clamp I_neg(V_in) limits the reverse current (spec §8.1, D.1). OVP
  tracking follows §1.4.

### 3.1 SELFTEST (at boot, spec §13)

The self-test runs with the outputs off and the latch still set.

* **VREF+ = 2.5 V ± 2 %**, measured through VREFINT: VREF+ = 3.0 V × VREFINT_CAL /
  VREFINT_DATA. This catches JP8 left in (3.25 V) or R46 open.
* The latch reads set. FAULT is high at boot, because POR presets it. If it reads clear,
  the latch or the wiring is suspect → LOCKOUT.
* I_L offset: ISNS ≈ V_ref,CSA (0.821 V) ± 10 LSB with the output off.
* NTCs are plausible: each one is between the open-circuit and the short-circuit codes.
* V_out ≈ 0 or plausible against VOUT_OVP, so the two dividers agree.
* The reset cause is read. A watchdog reset → OFF with code 6, and the output stays off
  until the user enables it.

### 3.2 The 1 s input-stable rule (D-34)

The LM74800 ramps VIN with C63 (D-35: ≤ 88 ms worst). The 12 V aux starts near the end
of that ramp. Switching into a still-rising input would add converter inrush to Q4
during its linear phase. INPUT_WAIT → READY needs **all** of these for 1 s without a
break:

* V_in ≥ 20.5 V (`vin_uvlo_rise`) on every 5 kHz sample;
* **not rising:** V_in,avg(last 100 ms) − V_in,avg(the 100 ms before) < 0.1 V (**FD-04**:
  < 1 V/s. The inrush ramp is 390–1600 V/s, `lm74800()["soa"]`, so a ramp cannot pass);
* V_in < 30 V (below the input-OV restart threshold).

Any break restarts the 1 s count. The rule applies at power-up and after every UVLO or
input-OV event.

---

## 4. Protection layers

### 4.1 Hardware: works with dead firmware

| Threat | Path | Threshold | Speed |
|---|---|---|---|
| Overcurrent | INA296 → blanking RC → TLV3201 → fault OR → U8 latch + U14 EN_PWM gate | 6.00 A ± 2.1 % | 0.49 µs chain (D.2, D-23) |
| Output OV, fixed | LMV7235 → fault OR → latch | 22 V (`ovp_tolerance`) | < 1 µs |
| Power-on | POR_N presets the latch and disables the driver EN | 10.8 ms after PG (`por_delay`) | — |
| Input OV | LM74800 cut-off | 34.1 V (32.5–35.8 V) | µs |
| Input UV | LM74800 | on 20.6 V, off 19.0 V | — |
| Reverse polarity | LM74800 ideal diode | — | instant |
| Shoot-through | UCC27282 interlock (HI = LI = 1 blocked) | — | — |
| Last resort | F1 6.3 A | — | ms–s |

### 4.2 MCU hardware: needs configuration, not running code

| Threat | Path | Threshold | Speed |
|---|---|---|---|
| External latch | FLT1 → HRTIM outputs off | — | 9 / 20 ns (Table 60) |
| Second OCP | COMP1 + DAC3 → FLT4 | 6.4 A (FD-01) | ≈ 16 ns + COMP |
| Tracking OVP | COMP2 + DAC3 → EEV6 → FLT6 | V_set + 1 V | < 1 µs (B1 measures) |
| Input OV | COMP7 + DAC4 → EEV5 → FLT5 | 32 V | < 1 µs, before the TVS at 36.7 V (D.3) |
| Shoot-through | HRTIM dead time | 50 ns | — |
| Hang | IWDG reset → pins high-Z → R16/R17 hold the FETs off | ≈ 10 ms | — |

### 4.3 Firmware: needs running code

| Threat | Detection | Threshold | Action | Code (App. B) |
|---|---|---|---|---|
| Sustained overload | the CC loop | I_set | regulate (not a fault) | — |
| Output OV | control ISR | V_set + 1 V, 50 µs | FAULT, latched, user reset | 2 |
| Input UV | VIN at 5 kHz | < 19.5 V off, > 20.5 V + 1 s stable on | OFF → INPUT_WAIT | 3 |
| Input OV | VIN at 5 kHz | > 31 V off, restart < 30 V + 1 s stable | FAULT → INPUT_WAIT | 4 |
| Energy return | I_ref lower clamp | −1 A below 29 V → 0 A at 30 V (`i_neg_limit`) | clamp | — |
| Over-temperature | NTCs at 1 kHz | derate I_ref,max linearly 85 → 100 °C, off at 100 °C, restart < 75 °C | derate / FAULT | 5 |
| Sensor fault | self-test, plus supervisor plausibility | open or short NTC, VOUT_SNS vs VOUT_OVP disagree > 1 V (**FD-05**) | FAULT, user reset | 7 |
| HW OCP | latch or COMP1 | — | hiccup: 100 ms off, then soft-start; LOCKOUT after 10 in a row | 1 |

**Firmware input-protection speed.** At the 5 kHz VIN rate the firmware UVLO/OV response
is 200–400 µs, not the ~50 µs of spec §9.1. The fast cases are covered in hardware:
COMP7 for OV, and the LM74800 at 19.0 V for UV. The 5 kHz limit comes from the 22 nF
reservoir. Logged as **FD-06**. The reviewer decides whether the spec line needs a
note.

**NTC thresholds** are ratiometric to VREF+, so they do not depend on the reference value.
The ADC voltages for 75 / 85 / 100 °C (1.864 / 1.930 / 2.002 V) rest on the
**assumed** B = 3435 (S-12, `ntc_b`). The firmware takes its table from `Design` (§7.3),
so choosing the NTC part changes one parameter.

**Latch-clear rule.** LATCH_CLR_N is active low and **pulse-only** (D-23). The firmware
may pulse it only when all of these hold:

1. state = FAULT (or READY → SOFTSTART at the first enable after boot), and the HRTIM
   outputs are disabled;
2. the retry delay has passed (100 ms for OCP; for the other causes, once their own
   recovery condition is met);
3. the MCU-side causes are clear: COMP1, COMP2 and COMP7 outputs low, V_in in range,
   temperatures below the restart limit;
4. fewer than 10 consecutive OCP retries (otherwise LOCKOUT).

Pulse: drive low for 10 µs, then release (R24 pulls it high). Then read FAULT. If it is
still high, a hardware cause is present (PRE_N low): stay in FAULT and do not pulse
again until the next retry time. Only after FAULT reads low does the firmware clear the
HRTIM fault flags and enter SOFTSTART. CLR is never held low. A stuck-low CLR is covered
in hardware by U14, which gates EN_PWM with PRE_N (D-23). The rule still prevents a
latch that re-arms silently.

---

## 5. Watchdog and fail-safe code paths

* The IWDG (LSI) times out in about 10 ms. The supervisor refreshes it **only if** the
  control-ISR heartbeat moved since the last tick while in SOFTSTART/RUN. A stalled
  control ISR therefore causes a reset.
* HardFault, NMI and the default handler first disable the HRTIM outputs (write the
  output-disable register), then wait for the watchdog. No recovery attempt.
* Flash writes (setpoints, calibration) are allowed only in OFF/READY. A flash write
  stalls the bus, and the control ISR must never wait on it.

---

## 6. Toolchain

| Choice | Reason |
|---|---|
| **arm-none-eabi-gcc** (Arm GNU Toolchain, pinned version) | free, scriptable, same compiler on any machine; CubeIDE is not needed |
| **CMake + Ninja**, one toolchain file | the same CMake tree builds the target and the host tests (§7) |
| **CMSIS device headers + STM32CubeG4 LL drivers**, vendored at a pinned tag | register-level and deterministic. LL inlines to a few stores, with no hidden callbacks or locking |
| **No HAL** | HAL_HRTIM and HAL_ADC are large, callback-driven, and hide the register order that the timing in §1.2 depends on. Nothing in Rev A needs HAL's abstraction. If UART needs it later, LL and DMA are enough |
| STM32CubeMX | used only to check pins/AF, the clock tree and the fault routing (§1.1). The `.ioc` is kept as a reference. It does not generate code |
| Flash/debug | Nucleo ST-LINK V3 with STM32CubeProgrammer CLI or OpenOCD. VS Code + Cortex-Debug |
| Flags | `-mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard -O2 -ffunction-sections -fdata-sections -Wall -Wextra -Wdouble-promotion -Werror`, newlib-nano, linker script with a `.ccmram` section for the ISR |
| Clock | HSE from the ST-LINK MCO or the Nucleo crystal → PLL 170 MHz, boost mode (range 1). Check the MB1367 HSE source in UM2505 at F2 |

**Build flag `OPEN_LOOP`** (spec §13): fixed duty from the host, with every hardware and
MCU-hardware protection still active and the CC integrator unused. This is for the first
switching tests at B2.

---

## 7. Host-test strategy against `sim.py`

### 7.1 Code split

```
firmware/
  core/      pure C99, no registers: ctrl.c (PIs, clamps, CC, feed-forward, I_neg),
             sm.c (state machine), prot.c (thresholds, latch-clear rule), params.h (generated)
  bsp/       registers only: hrtim.c, adc.c, comp_dac.c, gpio.c, clock.c, isr.c
  app/       main.c, supervisor.c, comms.c
  tests/     host tests (pytest + ctypes, and plain C unit tests)
```

`core/` is compiled twice: for the target, and for the host as a shared library
(`ctrl.dll` / `.so`). The host build uses `float` and `-ffp-contract=off`.
`-fsingle-precision-constant` is used on both builds, so the arithmetic matches the target.

### 7.2 Tests

1. **Parameter export.** `firmware/tools/gen_params.py` writes `core/params.h` from
   `primary_parts()`. It contains gains, clamps, thresholds, ADC scale factors, DAC
   codes, the NTC table, and timing in counts. A pytest checks that the committed header
   matches what the script generates, so no number drifts from `calculations/syncbuck`.
2. **Co-simulation.** `sim.simulate` has the controller inline. F3 moves that block into a
   `controller` callable. The default stays the current Python code, so the existing
   tests and the report do not change. A second callable wraps the C `ctrl_step()`
   through ctypes. The same scenarios run with both controllers on the same plant
   (`_matrices`): `startup`, `load_step` (12 V and 20 V), `line_step`, `cc_handover`,
   `ref_step`, and the D-1 down-programming case. They must agree within ±1 mV for V_out
   and ±1 mA for I_L at every step, and the Python version is the reference. The Python
   controller is float64, so expect float32 rounding. If ±1 mV is too tight, the tolerance
   is set from a measured float32 run, not by guessing.
3. **Unit tests in C** (Unity or a minimal assert harness, host-built):
   * PI anti-windup at both clamps;
   * I_neg foldback at 28.9, 29.5 and 30.1 V;
   * CC → CV recovery ramp;
   * the tracking-OVP hold rule;
   * every state transition with a fake clock, including the 1 s input-stable rule with a
     550 V/s ramp, a 0.5 V/s drift and a dropout;
   * the latch-clear preconditions, and the 10-retry lockout.
4. **Timing tests** on target only: DWT histogram over the host link (§2.2).

The host tests need a host C compiler on Windows: MSYS2 MinGW-w64 gcc, or LLVM clang.
**Not checked yet** whether one is installed (see `HANDOFF.md`).

---

## 8. RM0440 checks and open items

### 8.1 RM0440 checks (done, F2a, 2026-12-12)

RM0440 Rev 9, printed page numbers. Nothing in this file is UNVERIFIED against RM0440
any more.

| Claim (F1) | Result | RM0440 |
|---|---|---|
| FLT1 takes PA12 *or* COMP2, not both | **Confirmed.** FLTxSRC: 00 pin, 01 comparator, 10 EEVx_muxout, 11 reserved | Table 228 p888, Table 84 p395, p1120 |
| Fixed pairs FLT1…6 ↔ COMP2/4/6/1/3/5; COMP7 has none | **Confirmed** | Table 228 p888 |
| Option 1 of F1 (fault from an external event) exists | **Yes:** FLTxSRC = 10 takes EEVx_muxout. COMP2 → EEV6 → FLT6, COMP7 → EEV5 → FLT5; no pin change | Table 83 p395, p964 |
| DAC3/DAC4 → COMP1/2/7 inverting inputs | DAC3_CH1, DAC3_CH2, DAC4_CH1 at INMSEL = 000 | Table 200 p769 |
| Timer A CMP3/CMP4 as ADC triggers | Trigger 1 (regular): TAC3, TAC4, TAPER. Triggers 2/4/6/8/10 (injected): TA CMP2/CMP4/period, not CMP3. Design: regular on CMP3, injected on CMP4 | p1108, p1111, p1115, p1125, p618–619 |
| Post-scaler sets the slow rates | Only ÷1…÷32 (≥ 6.25 kHz at 200 kHz). Design: ÷20 plus injected discontinuous mode | p975, p1128, p624 |
| VREFBUF reset state | 0x0000 0002: HIZ = 1, ENVR = 0 (off, pin high-Z) | §23.4.1 p766 |
| HRTIM prescaler at 184 ps | CKPSC = 000; min PWM 83.0 kHz; PER 0x0060…0xFFDF | Table 231 p889, Table 232 p893 |

### 8.2 Open items for F2

1. **B1 measurement:** latency of the EEV-sourced faults (COMP2 → FLT6, COMP7 → FLT5)
   to PWM_H low. DS12288 Table 60 does not give it.
2. FD-01 … FD-06 are now `Design` fields and decision D-37. FD-03 (pre-charge length)
   and FD-01 (COMP1 margin) are re-checked at B1.
3. `Design.v_adc_fs` default is 3.3 V. `primary_parts()` overrides it to 2.5 V. The
   firmware generator must use `primary_parts()` only.
