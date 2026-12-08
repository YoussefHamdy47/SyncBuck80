# SyncBuck-80 Rev A ↔ Nucleo-G474RE interface

Rev A is the power board only. It plugs onto a NUCLEO-G474RE (board MB1367) through its
ST Morpho headers CN7 and CN10. Spec §3 lists the signals that may cross the connector:

> PWM_H, PWM_L, LATCH_CLR, FAULT, ISNS, VOUT_SNS, VOUT_OVP, VIN_SNS, three NTCs and
> ground.

Only buffered, low-impedance signals cross. The millivolt shunt signals and the gate
signals stay on the power board.

**Sources**

* STM32G474 datasheet DS12288 Rev 6: pin table pp. 59–68, Table 59/60 (HRTIM) pp. 134–135,
  Table 79 (COMP) p163.
* UM2505 Rev 7 (Nucleo-64 MB1367): Table 16 (Morpho pinout) pp. 32–33, §7.6.3 / Table 4
  (VREF+) pp. 7 and 24.

The pin-table text extracted from DS12288 was jumbled, and the alternate-function
numbers (DS12288 Table 13, p73, rotated) could not be read. **Recheck every row below
against the PDF** (`WINTER-BREAK-REVIEW.md` item P-1) and in STM32CubeMX before the
layout is frozen.

## 1. Pin assignment

| Signal | Direction (from Nucleo) | MCU pin | Peripheral function | Morpho pin | Notes |
|---|---|---|---|---|---|
| PWM_H | out | PA8 | HRTIM1_CHA1 | CN10-23 | Also Arduino D7. No on-board function (UM2505 Table 17). |
| PWM_L | out | PA9 | HRTIM1_CHA2 | CN10-21 | Also Arduino D8. No on-board function. |
| FAULT | in | PA12 | HRTIM1_FLT1 | CN10-12 | External latch Q; digital FLT → outputs off 9 / 20 ns typ/max (Table 60). |
| ISNS | in (analog) | PA1 | ADC12_IN2 + COMP1_INP | CN7-30 | ADC sampling; COMP1 with DAC3 threshold is the 2nd, independent OCP → HRTIM fault. |
| ISNS_IN | in (analog) | PC0 | ADC12_IN6 | CN7-38 | Input current (D-30). **Checked:** UM2505 Table 16 p33; default SB36 ON (PC0 to CN7-38), SB37 OFF (PA15 not), p27. |
| VOUT_SNS | in (analog) | PA0 | ADC12_IN1 | CN7-28 | PA0 can also be the user button via SB21 (default is PC13 via SB16): leave SB21 open. |
| VOUT_OVP | in (analog) | PA7 | COMP2_INP + ADC2_IN4 | CN10-15 | Tracking OVP (DAC threshold Vset + 1 V) → HRTIM fault. |
| VIN_SNS | in (analog) | PB14 | COMP7_INP + ADC1_IN5 | CN10-28 | Input-OV 32 V trip (COMP7) and feed-forward / foldback ADC. |
| NTC_HS | in (analog) | PC2 | ADC12_IN8 | CN7-35 | |
| NTC_LS | in (analog) | PC3 | ADC12_IN9 | CN7-37 | |
| NTC_L | in (analog) | PA4 | ADC2_IN17 | CN7-32 | |
| LATCH_CLR | out | PC8 | GPIO | CN10-2 | Any free GPIO works; slow signal, needs no ground neighbour. |
| GND | — | — | — | CN10-9, CN10-20, CN7-8, CN7-19, CN7-20, CN7-22 | Digital/power ground. |
| AGND | — | — | — | CN10-32 | Analog ground, beside the analog group. |

### Pins avoided on purpose

* PA2/PA3: LPUART1 virtual COM port to the ST-LINK (SB17/SB23).
* PA5: LD2 green LED (SB6).
* PC13: user button (SB16).
* PA13/PA14: SWD.
* PA15 (HRTIM FLT2): reaches the Morpho only through SB7.

## 2. Analog front end and VREF+

**As shipped** (UM2505 Rev 7): JP8 on [1-2], so VREF+ comes from the on-board TL1431
(Table 4 p7, §7.6.3 p24). SB14 is OFF by default (p26), so that reference is **3.25 V**.

**D-26 change (do before plugging the shield on):**

1. **Remove the JP8 jumper completely** (neither [1-2] nor [2-3]). This disconnects both
   the TL1431 and VDD from VREF+. Do not move it to the other position.
2. Leave SB10 OFF (default, p25): ferrite L2 stays in series with VREF+.
3. R46 on the shield feeds REF35250 2.5 V to CN10-7 (VREFP, Table 16 p32). Firmware keeps
   VREFBUF off.

**What else is on the VREF+ node** (S-20):

| Item | Source | Status |
|---|---|---|
| MCU pin 28 (VREF+), through L2 | p25 SB10, p34 | known |
| CN10-7 (VREFP) | p32 | known |
| Arduino CN5 "VREFP" position (AREF) | p32 Figure 19 silk | known, leave unconnected |
| JP8 common pin | p24 | known |
| AVDD | p33 note 3: "AVDD connected to VREF+" | **UNVERIFIED, blocking for first power-up**: it conflicts with p25 SB8 (VDDA fed from VDD through L1) |
| Decoupling capacitors fitted on VREF+ | not given in UM2505 | **UNVERIFIED**: needs the MB1367 schematic |

The REF35250 limit is 10 µF total (SNAS809C p6). The shield's C53 is 1 µF, so the Nucleo
may carry up to 9 µF. Before first power-up: read the MB1367 schematic, and with JP8
removed and the Nucleo unpowered, ohm CN10-7 against VDDA and 3V3. It must be open.

The 3.3 V full-scale assumption in spec D.4/§7 was replaced by 2.5 V in D-26.

### 1a. Mechanics (UM2505 Figure 6, p11)

Nucleo frame: u across (0–70 mm), v down from the USB end (0–82.5 mm).

| Item | Position (mm) |
|---|---|
| Outline | 70.00 × 82.50; the bottom 2 mm is a 33 mm wide centre tab |
| CN7 odd / even column | u = 3.25 / 5.79 |
| CN10 odd / even column | u = 64.21 / 66.75 (63.50 mm from CN7 pin 1 to the CN10 even column) |
| Pin 1 row / pin 37 row | v = 31.74 / 77.46 (5.04 mm from the far end, 18 × 2.54 mm) |
| Mounting holes | (10.87, 27.93) and (59.13, 29.20); a third at u = 43.89 near the far end (v not dimensioned) |

On the shield (D-36, `hardware/kicad/board.py`): x = v − 27.74, y = 75 − u. CN10 (J4) pin 1
at (4.00, 10.79), CN7 (J3) pin 1 at (4.00, 71.75). `board.py` asserts all 76 pad positions.

## 3. Board-to-board signal list and ground interleaving

The spec asks for a ground pin beside every fast signal. The Morpho pinout fixes where
the grounds are, so full interleaving is not possible. This table shows what the chosen
pins have as neighbours. CN10 odd and even pins form two rows.

| Fast signal | Pin | Nearest ground |
|---|---|---|
| PWM_H | CN10-23 | CN10-20 GND (one row over, offset by 3) |
| PWM_L | CN10-21 | CN10-20 GND (adjacent row) |
| FAULT | CN10-12 | CN10-9 GND (3 positions away) |

The honest summary: PWM_L and PWM_H are within two positions of CN10-20, FAULT is not
right beside a ground. The plan:

* On the **power board**, the mating connector carries a ground plane directly under the
  pins, and each fast signal gets a series resistor (22–47 Ω) at the source to slow the edges.
* PWM lines also go through the SN74LVC2G08 gate, which acts as a buffer on the power board.
* If the T-05 bring-up test shows coupling, move FAULT to a pin closer to GND. PB10
  (FLT3, CN10-25) is one option; check what its neighbours are first.

The analog signals (ISNS, VOUT_SNS, VOUT_OVP, VIN_SNS, NTCs) are grouped on CN7 28–38 and
CN10-15/-28, away from the PWM pins. Each is driven by a buffer or a low-impedance
filter (RC with R ≤ 1 kΩ) on the power board:

* NTC dividers are 10 kΩ, so add 100 nF at the connector, since they are not buffered;
* ISNS comes from the INA296 output through its RC;
* VOUT_SNS has an 8.5 kΩ Thevenin source with 100 Ω + 1 nF. A 1 nF charge reservoir
  needs an ADC sample time long enough to settle, which needs checking.

| # | Signal | Type | Source on power board | Max edge / bandwidth |
|---|---|---|---|---|
| 1 | PWM_H | digital 3.3 V | → LVC2G08 → UCC27282 HI | 200 kHz, ns edges |
| 2 | PWM_L | digital 3.3 V | → LVC2G08 → UCC27282 LI | 200 kHz |
| 3 | FAULT | digital 3.3 V | LVC1G74 Q (buffered) | single event |
| 4 | LATCH_CLR | digital 3.3 V | → LVC1G74 CLR (with RC power-on preset) | slow |
| 5 | ISNS | analog 0–3.3 V | INA296A3 OUT via RC | ~1 MHz |
| 5a | ISNS_IN | analog 0–2.5 V | second INA296A3 OUT via RC (D-30) | DC (averaged) |
| 6 | VOUT_SNS | analog | 56 k/10 k divider + 100 Ω/1 nF | 18.5 kHz |
| 7 | VOUT_OVP | analog | separate divider | — |
| 8 | VIN_SNS | analog | divider | — |
| 9–11 | NTC_HS / NTC_LS / NTC_L | analog | 10 kΩ NTC + 0.1 % divider | DC |
| — | GND / AGND | ground | ground plane | — |

The Nucleo is powered from its own USB. The power board's 3.3 V rail is **not**
connected to the Nucleo's 3V3 (CN7-16), so two regulators never fight. Logic levels
share only ground.
