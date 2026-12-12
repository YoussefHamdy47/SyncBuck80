"""SyncBuck-80 Rev A schematic content, transcribed from docs/schematic-design.md.

One entry per component: reference, symbol, value, footprint and pin -> net.  IC pin
maps follow the doc's pin-to-net tables (the test in calculations/tests compares the
exported netlist with those tables).  Passive topology follows the doc's function
column; where the doc leaves a node open the choice is marked in ``status``.

Values are copied from the doc, which takes them from calculations/syncbuck.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ------------------------------------------------------------------ footprints
R0402, R0603, R1206, R2512 = (f"Resistor_SMD:R_{s}" for s in
                              ("0402_1005Metric", "0603_1608Metric", "1206_3216Metric", "2512_6332Metric"))
C0402, C0603, C0805, C1210 = (f"Capacitor_SMD:C_{s}" for s in
                              ("0402_1005Metric", "0603_1608Metric", "0805_2012Metric", "1210_3225Metric"))
SOT23_5, SOT23_6 = "Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-6"
VSSOP8 = "Package_SO:VSSOP-8_2.3x2mm_P0.5mm"
TDSON8 = "Package_SON:Infineon_PG-TDSON-8_6.15x5.15mm"
WSON12 = "Package_SON:WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm"
LED0603 = "LED_SMD:LED_0603_1608Metric"
TERM2 = "SyncBuck80:Phoenix_MKDS3-2-5.08"
MORPHO = "Connector_PinSocket_2.54mm:PinSocket_2x19_P2.54mm_Vertical"

PROJ = "SyncBuck80"   # project symbol library


@dataclass
class Part:
    ref: str
    symbol: str
    value: str
    footprint: str
    pins: dict            # pin number -> net name, or None for no-connect
    mpn: str = ""
    status: str = ""      # UNVERIFIED / PLACEHOLDER / ASSUMPTION notes
    dnp: bool = False
    rot: int = 0


@dataclass
class Sheet:
    name: str
    file: str
    title: str
    parts: list = field(default_factory=list)


def two(ref, sym, value, fp, n1, n2, **kw):
    return Part(ref, sym, value, fp, {"1": n1, "2": n2}, rot=90, **kw)


def R(ref, value, fp, n1, n2, **kw):
    return two(ref, "Device:R", value, fp, n1, n2, **kw)


def C(ref, value, fp, n1, n2, **kw):
    return two(ref, "Device:C", value, fp, n1, n2, **kw)


def CP(ref, value, fp, pos, neg, **kw):
    return two(ref, "Device:C_Polarized", value, fp, pos, neg, **kw)


def NETTIE(ref, n1, n2, **kw):
    return Part(ref, "Device:NetTie_2", "NetTie", "NetTie:NetTie-2_SMD_Pad0.5mm", {"1": n1, "2": n2}, **kw)


def LED(ref, value, anode, cathode, **kw):
    return Part(ref, "Device:LED", value, LED0603, {"1": cathode, "2": anode}, **kw)


def SCHOTTKY(ref, value, fp, anode, cathode, **kw):
    return Part(ref, "Device:D_Schottky", value, fp, {"1": cathode, "2": anode}, **kw)


def FET(ref, d, g, s, **kw):
    # PG-TDSON-8: pads 1-3 source, 4 gate, 5 drain tab (Infineon SuperSO8 convention; UNVERIFIED, no PDF in repo)
    return Part(ref, f"{PROJ}:ISC060N06NM6", "ISC060N06NM6", TDSON8,
                {"1": s, "2": s, "3": s, "4": g, "5": d}, mpn="Infineon ISC060N06NM6",
                status="pinout UNVERIFIED (ISC060N06NM6 datasheet not in repo)", **kw)


def LVC2G08(ref, a1, b1, y1, a2, b2, y2, mpn="TI SN74LVC2G08DCUR"):
    return Part(ref, "74xGxx:74LVC2G08", "SN74LVC2G08DCU", VSSOP8,
                {"1": a1, "2": b1, "7": y1, "5": a2, "6": b2, "3": y2, "4": "GND", "8": "+3V3"}, mpn=mpn)


def OPA320(ref, out, inp, inn, vp="+3V3A", **kw):
    return Part(ref, f"{PROJ}:OPA320xDBV", "OPA320", SOT23_5,
                {"1": out, "2": "GND", "3": inp, "4": inn, "5": vp}, mpn="TI OPA320AIDBVR", **kw)


# ======================================================================= sheets
input_protection = Sheet("Input protection", "input_protection.kicad_sch", "§1 Input protection", [
    Part("J1", "Connector_Generic:Conn_01x02", "VIN 22-28 V", TERM2, {"1": "VIN_CONN", "2": "GND"},
         mpn="Phoenix Contact 1711725 (MKDS 3/ 2-5,08)", status="24 A / 400 V (data sheet p2); wire-entry side UNVERIFIED (p5)"),
    Part("F1", "Device:Fuse", "6.3A FF 63V", "Fuse:Fuse_1206_3216Metric",
         {"1": "VIN_CONN", "2": "VIN_FUSED"}, rot=90, mpn="Vishay MFU1206FF06300P500",
         status="D-34; land pattern to MFU p3 (G 1.5, Y 1.15, X 1.75, Z 3.8), S-10"),
    Part("D1", "Device:D_TVS", "SMBJ33CA", "Diode_SMD:D_SMB", {"1": "VIN_FUSED", "2": "GND"},
         mpn="Bourns SMBJ33CA", rot=90),
    Part("U1", f"{PROJ}:LM74800_DRR", "LM74800-Q1", WSON12,
         {"1": "Q3_GATE", "2": "VIN_FUSED", "3": "VIN_CD", "4": "LM_SW", "5": "LM_OV", "6": "LM_EN",
          "7": "GND", "8": "Q4_GATE", "9": "VIN_RP", "10": "VIN_CD", "11": "LM_VCAP", "12": "VIN_CD",
          "13": None},
         mpn="TI LM74800QDRRRQ1",
         status="D-33; EP (13) = RTN, floating (SNOSD95C p3); PLACEHOLDER footprint EP 1.5x2.5 vs DRR0012E 1.3x2.5 nom (p43), S-10"),
    FET("Q3", d="VIN_CD", g="Q3_GATE", s="VIN_FUSED"),
    Part("Q4", f"{PROJ}:PSMN4R8-100YSE", "PSMN4R8-100YSE", "Package_TO_SOT_SMD:LFPAK56",
         {"1": "VIN_RP", "2": "VIN_RP", "3": "VIN_RP", "4": "Q4_GATE", "5": "VIN_CD"},
         mpn="Nexperia PSMN4R8-100YSE",
         status="D-35: linear-mode ASFET, SOA >= 3x at T_C 75 C; footprint is LFPAK56 (SOT669), check against SOT1023 (S-10)"),
    C("C1", "220n 25V X7R", C0603, "LM_VCAP", "VIN_CD",
      status="D-33: CAP to VS, >= 0.1 uF and >= 10 x (Ciss3 + Ciss4) (SNOSD95C p4, p23)"),
    C("C62", "100n 100V X7R", C0805, "VIN_CD", "GND", status="D-33: VS to GND 100 nF (SNOSD95C p3)"),
    C("C63", "100n 100V C0G", C1210, "C63_R", "GND",
      status="D-35: CdVdT, C0G (no DC-bias loss); candidate TDK C3225C0G2A104J230AA, MPN UNVERIFIED"),
    R("R59", "1k 1%", R0603, "Q4_GATE", "C63_R",
      status="D-35: isolates C63, takes <= 50 mA of the 168 mA HGATE sink (SNOSD95C p6, p16)"),
    C("C64", "100n 100V X7R", C0805, "VIN_FUSED", "GND",
      status="D-35: A pin to GND >= 0.1 uF (SNOSD95C p4)"),
    R("R55", "100k 1%", R0603, "LM_SW", "LM_OV", status="D-33: OV ladder top (SW to OV)"),
    R("R56", "3.74k 1%", R0603, "LM_OV", "GND", status="D-34: OV ladder bottom, cut-off 34.1 V (32.5-35.8 V)"),
    R("R57", "100k 1%", R0603, "VIN_CD", "LM_EN", status="D-33: UVLO ladder top (VS node)"),
    R("R58", "6.34k 1%", R0603, "LM_EN", "GND", status="D-33: UVLO ladder bottom, on 20.6 V / off 19.0 V"),
    R("R53", "5m 2.5W 1%", R2512, "VIN_RP", "VIN", mpn="Bourns CSS2H-2512K-5L00F",
      status="D-30 input shunt; Bourns CSS2H land p2; the 5L00F is 'available upon request' (p1): confirm stock"),
    NETTIE("NT4", "VIN_RP", "ISNS_IN_P", status="D-30: join at the R53 Q3-side pad"),
    NETTIE("NT5", "VIN", "ISNS_IN_N", status="D-30: join at the R53 VIN-side pad"),
    R("R1", "0R", R2512, "VIN", "C2_RD", status="bulk damping option ~0.1 Ohm (D-06)"),
    CP("C2", "220u 63V", "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm", "C2_RD", "GND",
       mpn="Panasonic EEU-FR1J221L", status="footprint 10 mm / P5.0 UNVERIFIED (S-19)"),
])

power_stage = Sheet("Power stage", "power_stage.kicad_sch", "§2.1 Half-bridge, output, VOUT_SNS", [
    FET("Q1", d="VIN", g="Q1_G", s="SW"),
    FET("Q2", d="SW", g="Q2_G", s="GND"),
    *[C(f"C{i}", "4.7u 100V X7S", C1210, "VIN", "GND", mpn="TDK C3225X7S2A475K200AB") for i in range(3, 9)],
    Part("L1", "Device:L", "33u 16.7A", "Inductor_SMD:L_Coilcraft_XAL1510-333", {"1": "SW", "2": "L_SH"},
         mpn="Coilcraft XAL1510-333", rot=90),
    R("R10", "5m 2.5W 1%", R2512, "L_SH", "VOUT", mpn="Bourns CSS2H-2512K-5L00F",
      status="Bourns CSS2H land p2; the 5L00F is 'available upon request' (p1): confirm stock"),
    NETTIE("NT1", "L_SH", "ISNS_P", status="D-29: join at the R10 inductor-side pad"),
    NETTIE("NT2", "VOUT", "ISNS_N", status="D-29: join at the R10 output-side pad"),
    *[CP(f"C{i}", "220u 35V polymer", "SyncBuck80:KEMET_A785_MN_10x10.2", "VOUT", "GND",
         mpn="KEMET A785MN227M1VLAS023",
         status="S-11: 23 mOhm, 3.0 A rms at 125 C (c15-kemet-a785.pdf p7)") for i in (15, 16)],
    *[C(f"C{i}", "10u 50V X7R", C1210, "VOUT", "GND", mpn="Murata GRM32ER71H106KA12L") for i in range(17, 21)],
    R("R9", "2.7R", R1206, "SW", "SNUB", dnp=True),
    C("C13", "1.2n 100V C0G", C0805, "SNUB", "GND", dnp=True),
    Part("J2", "Connector_Generic:Conn_01x02", "VOUT 1-20 V", TERM2, {"1": "VOUT", "2": "GND"},
         mpn="Phoenix Contact 1711725 (MKDS 3/ 2-5,08)", status="24 A / 400 V (data sheet p2); wire-entry side UNVERIFIED (p5)"),
    NETTIE("NT3", "VOUT", "VOUT_KS", status="D-29: place at the J2 output post"),
    R("R11", "90.9k 0.1%", R0603, "VOUT_KS", "VOUT_DIV", status="10 ppm/C (D-26)"),
    R("R12", "10k 0.1%", R0603, "VOUT_DIV", "GND", status="10 ppm/C (D-26)"),
    R("R13", "100R", R0603, "VOUT_DIV", "VOUT_SNS_F"),
    C("C21", "1n C0G", C0603, "VOUT_SNS_F", "GND"),
    OPA320("U13", out="U13_OUT", inp="VOUT_SNS_F", inn="U13_OUT",
           status="ASSUMPTION: U13 supply +3V3A (doc gives none; same as U5)"),
    C("C54", "100n", C0402, "+3V3A", "GND"),
    R("R47", "100R", R0402, "U13_OUT", "VOUT_SNS"),
    C("C55", "1n C0G", C0402, "VOUT_SNS", "GND"),
])

gate_driver = Sheet("Gate driver", "gate_driver.kicad_sch", "§2.2-2.3 Gate driver and HI/LI gating", [
    Part("U2", f"{PROJ}:UCC27282_DRC", "UCC27282", "Package_SON:Texas_DRC0010J",
         {"1": "+12V", "2": None, "3": "HB", "4": "HO", "5": "SW", "6": "POR_N", "7": "HI", "8": "LI",
          "9": "GND", "10": "LO", "11": "GND"}, mpn="TI UCC27282DRCR", status="land pattern S-10"),
    C("C9", "220n 25V X7R", C0603, "HB", "SW"),
    C("C10", "2.2u 25V X7R", C0805, "+12V", "GND"),
    C("C12", "1n", C0603, "POR_N", "GND"),
    R("R2", "4.7R", R0603, "HO", "Q1_G"),
    R("R3", "1R", R0603, "Q1_OFF", "Q1_G"),
    SCHOTTKY("D2", "Schottky >=30V", "Diode_SMD:D_SOD-323", anode="Q1_OFF", cathode="HO",
             status="part UNVERIFIED (S-12)"),
    R("R4", "4.7R", R0603, "LO", "Q2_G"),
    R("R5", "1R", R0603, "Q2_OFF", "Q2_G"),
    SCHOTTKY("D3", "Schottky >=30V", "Diode_SMD:D_SOD-323", anode="Q2_OFF", cathode="LO",
             status="part UNVERIFIED (S-12)"),
    R("R6", "10k", R0603, "Q1_G", "SW"),
    R("R7", "10k", R0603, "Q2_G", "GND"),
    LVC2G08("U3", "PWM_H_IN", "EN_PWM", "HI", "PWM_L_IN", "EN_PWM", "LI"),
    C("C22", "100n X7R", C0402, "+3V3", "GND"),
    R("R14", "33R", R0402, "PWM_H", "PWM_H_IN"),
    R("R15", "33R", R0402, "PWM_L", "PWM_L_IN"),
    R("R16", "10k", R0402, "PWM_H_IN", "GND"),
    R("R17", "10k", R0402, "PWM_L_IN", "GND"),
])

current_sense = Sheet("Current sense and OCP", "current_sense.kicad_sch", "§3 Current sense and OCP comparator", [
    Part("U4", f"{PROJ}:INA296A3_DDF", "INA296A3", "Package_TO_SOT_SMD:Texas_DDF0008A_SOT-8_1.6x2.9mm_P0.65mm",
         {"1": "ISNS_N", "2": "GND", "3": "CSA_REF", "4": "GND", "5": "ISNS_RAW", "6": "+3V3A", "7": "CSA_REF",
          "8": "ISNS_P"}, mpn="TI INA296A3IDDFR", status="land pattern S-10"),
    C("C23", "100n X7R", C0402, "+3V3A", "GND"),
    OPA320("U5", out="CSA_REF", inp="CSA_REF_DIV", inn="CSA_REF"),
    R("R18", "28.0k 0.1%", R0603, "VREF_TH", "CSA_REF_DIV"),
    R("R19", "13.7k 0.1%", R0603, "CSA_REF_DIV", "GND"),
    C("C24", "100n", C0603, "CSA_REF_DIV", "GND"),
    C("C25", "100n", C0402, "+3V3A", "GND"),
    R("R20", "100R", R0402, "ISNS_RAW", "ISNS"),
    C("C26", "220p C0G", C0402, "ISNS", "GND"),
    R("R21", "150R", R0402, "ISNS_RAW", "ISNS_BLK"),
    C("C27", "1n C0G", C0402, "ISNS_BLK", "GND"),
    Part("U6", f"{PROJ}:TLV3201xDBV", "TLV3201", SOT23_5,
         {"1": "OCP_N", "2": "GND", "3": "VTRIP", "4": "ISNS_BLK", "5": "+3V3A"}, mpn="TI TLV3201AIDBVR"),
    R("R22", "4.99k 0.1%", R0603, "VREF_TH", "VTRIP"),
    R("R23", "64.9k 0.1%", R0603, "VTRIP", "GND"),
    C("C28", "100n", C0603, "VTRIP", "GND"),
    C("C29", "100n", C0402, "+3V3A", "GND"),
    Part("U15", f"{PROJ}:INA296A3_DDF", "INA296A3", "Package_TO_SOT_SMD:Texas_DDF0008A_SOT-8_1.6x2.9mm_P0.65mm",
         {"1": "ISNS_IN_N", "2": "GND", "3": "CSA_REF", "4": "GND", "5": "ISNS_IN_RAW", "6": "+3V3A",
          "7": "CSA_REF", "8": "ISNS_IN_P"}, mpn="TI INA296A3IDDFR", status="D-30; land pattern S-10"),
    C("C61", "100n X7R", C0402, "+3V3A", "GND"),
    R("R54", "100R", R0402, "ISNS_IN_RAW", "ISNS_IN"),
    C("C60", "220p C0G", C0402, "ISNS_IN", "GND"),
])

fault_logic = Sheet("Fault logic", "fault_logic.kicad_sch", "§3 Fault OR, latch, EN gate, POR", [
    LVC2G08("U7", "OVP_N", "POR_N", "SLOW_FLT_N", "OCP_N", "SLOW_FLT_N", "PRE_N"),
    C("C30", "100n", C0402, "+3V3", "GND"),
    Part("U8", f"{PROJ}:SN74LVC1G74_DCU", "SN74LVC1G74", VSSOP8,
         {"1": "GND", "2": "GND", "3": "LATCH_QN", "4": "GND", "5": "FAULT", "6": "LATCH_CLR_N", "7": "PRE_N",
          "8": "+3V3"}, mpn="TI SN74LVC1G74DCUR"),
    C("C31", "100n", C0402, "+3V3", "GND"),
    LVC2G08("U14", "LATCH_QN", "PRE_N", "EN_PWM", "NUC_3V3_SNS", "+3V3", "REF_EN"),
    R("R48", "10k", R0402, "NUC_3V3", "NUC_3V3_SNS"),
    R("R49", "100k", R0402, "NUC_3V3_SNS", "GND"),
    C("C56", "100n", C0402, "+3V3", "GND"),
    R("R24", "10k", R0402, "+3V3", "LATCH_CLR_N"),
    R("R25", "33R", R0402, "FAULT", "FAULT_NUC"),
    R("R26", "1k", R0402, "FAULT", "FAULT_LED"),
    LED("D4", "red", anode="FAULT_LED", cathode="GND", status="LED part UNVERIFIED (S-12)"),
    R("R27", "10k", R0402, "+3V3", "POR_N"),
    C("C32", "1u X7R", C0603, "POR_N", "GND"),
])

ovp_sense = Sheet("OVP and VIN sense", "ovp_sense.kicad_sch", "§4 Output OVP and input-OV sensing", [
    R("R28", "100k 0.1%", R0603, "VOUT", "VOUT_OVP", status="10 ppm/C (D-26)"),
    R("R29", "10k 0.1%", R0603, "VOUT_OVP", "GND", status="10 ppm/C (D-26)"),
    C("C33", "1n C0G", C0402, "VOUT_OVP", "GND"),
    Part("U9", f"{PROJ}:LMV7235xDBV", "LMV7235", SOT23_5,
         {"1": "OVP_N", "2": "GND", "3": "OVP_THR", "4": "VOUT_OVP", "5": "+3V3A"}, mpn="TI LMV7235M5"),
    R("R30", "4.99k 0.1%", R0603, "VREF_TH", "OVP_THR", status="D-28"),
    R("R31", "20.0k 0.1%", R0603, "OVP_THR", "GND"),
    C("C34", "100n", C0603, "OVP_THR", "GND"),
    R("R32", "10k", R0402, "+3V3", "OVP_N", status="ASSUMPTION: pull-up to +3V3 (drives U7 LVC input)"),
    C("C35", "100n", C0402, "+3V3A", "GND"),
    R("R33", "16k 0.1%", R1206, "VIN", "VIN_SNS", status="10 ppm/C (D-26)"),
    R("R34", "1k 0.1%", R0603, "VIN_SNS", "GND", status="10 ppm/C (D-26)"),
    C("C36", "22n C0G/X7R", C0603, "VIN_SNS", "GND"),
])


def _ntc(i, tag, rt, rfix, cfil, riso, ciso):
    top, tap = f"NTC_TOP_{tag}", f"NTC_{tag}"
    return [R(riso, "1.5k 0.1%", R0603, "VREF_TH", top, status="D-27"),
            C(ciso, "1u X7R", C0603, top, "GND", status="D-27"),
            two(rt, "Device:Thermistor_NTC", "10k NTC", R0603, top, tap,
                status="part UNVERIFIED (B 3435 ASSUMPTION, S-12)"),
            R(rfix, "10k 0.1%", R0603, tap, "GND"),
            C(cfil, "100n", C0402, tap, "GND")]


aux_supplies = Sheet("Aux supplies and NTCs", "aux_supplies.kicad_sch", "§5 Auxiliary supplies, NTCs, indicators", [
    Part("U10", f"{PROJ}:LMR36015_RNX", "LMR36015-Q1 2.1MHz",
         "Package_DFN_QFN:Texas_RNX0012C_VQFN-14-11-1EP_2x3mm_P0.5mm_EP0.25x1.825mm",
         {"1": "GND", "2": "VIN", "3": "SW_12", "4": "U10_BOOT", "5": "U10_VCC", "6": "GND", "7": "U10_FB",
          "8": None, "9": "U10_EN", "10": "VIN", "11": "GND", "12": "SW_12"},
         mpn="TI LMR36015FSCQRNXRQ1", status="land pattern S-10 (RNX0012C, SNVSAY8D p51)"),
    *[C(f"C{i}", "4.7u 100V X7S", C1210, "VIN", "GND", mpn="TDK C3225X7S2A475K200AB",
        status="PLACEHOLDER count (S-6)") for i in (40, 41)],
    R("R60", "154k 1%", R0603, "VIN", "U10_EN", status="D-34: EN divider, on 20.2 V (18.6-21.7 V)"),
    R("R61", "10k 1%", R0402, "U10_EN", "GND", status="D-34: EN divider bottom"),
    C("C42", "100n", C0402, "U10_BOOT", "SW_12"),
    C("C43", "1u", C0603, "U10_VCC", "GND"),
    R("R40", "110k 1%", R0402, "+12V", "U10_FB"),
    R("R41", "10k 1%", R0402, "U10_FB", "GND"),
    Part("L2", "Device:L", "6.8u Isat>=2A", "SyncBuck80:Coilcraft_XAL40xx_4.0x4.0mm", {"1": "SW_12", "2": "+12V"},
         rot=90, mpn='Coilcraft XAL4030-682MEC', status='6.8 uH, Isat 3.6 A, Irms 3.0 A (20 K), DCR 74.1 mOhm max (Doc 806-1); XAL4040 starts at 8.2 uH'),
    *[C(f"C{i}", "22u 25V X7R", C1210, "+12V", "GND", status="PLACEHOLDER (S-6)") for i in (44, 45)],
    Part("U11", "Regulator_Switching:TPS62162DSG", "TPS62162", "Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm",
         {"1": "GND", "2": "+12V", "3": "+12V", "4": "GND", "5": "GND", "6": "+3V3", "7": "SW_3V3", "8": "POR_N",
          "9": "GND"}, mpn="TI TPS62162DSGR", status="land pattern S-10"),
    C("C46", "10u 25V X7R", C0805, "+12V", "GND", status="PLACEHOLDER (S-6)"),
    Part("L3", "Device:L", "2.2u", "SyncBuck80:Coilcraft_XAL40xx_4.0x4.0mm", {"1": "SW_3V3", "2": "+3V3"},
         rot=90, mpn='Coilcraft XAL4020-222MEC', status='2.2 uH, Isat 5.6 A, Irms 4.0 A (20 K), DCR 38.7 mOhm max (Doc 806-1)'),
    C("C47", "22u 10V X7R", C0805, "+3V3", "GND", status="PLACEHOLDER (S-6)"),
    two("FB1", "Device:FerriteBead_Small", "bead", "Inductor_SMD:L_0603_1608Metric", "+3V3", "+3V3A",
        status="part UNVERIFIED (S-12)"),
    C("C48", "10u", C0805, "+3V3A", "GND"),
    R("R42", "1k", R0402, "+3V3", "PWR_LED"),
    LED("D5", "green", anode="PWR_LED", cathode="GND", status="LED part UNVERIFIED (S-12)"),
    *_ntc(1, "HS", "RT1", "R43", "C49", "R50", "C57"),
    *_ntc(2, "LS", "RT2", "R44", "C50", "R51", "C58"),
    *_ntc(3, "L", "RT3", "R45", "C51", "R52", "C59"),
])

CN7 = {28: "VOUT_SNS", 30: "ISNS", 32: "NTC_L", 35: "NTC_HS", 37: "NTC_LS", 38: "ISNS_IN", 16: "NUC_3V3",
       8: "GND", 19: "GND", 20: "GND", 22: "GND"}
CN10 = {2: "LATCH_CLR_N", 7: "VREF_EXT", 12: "FAULT_NUC", 15: "VOUT_OVP", 21: "PWM_L", 23: "PWM_H",
        28: "VIN_SNS", 9: "GND", 20: "GND", 32: "GND"}

nucleo = Sheet("Nucleo interface", "nucleo.kicad_sch", "§6 Nucleo-G474RE Morpho and reference", [
    Part("J3", "Connector_Generic:Conn_02x19_Odd_Even", "Morpho CN7", MORPHO,
         {str(i): CN7.get(i) for i in range(1, 39)}, status="part UNVERIFIED (2x19 female)"),
    Part("J4", "Connector_Generic:Conn_02x19_Odd_Even", "Morpho CN10", MORPHO,
         {str(i): CN10.get(i) for i in range(1, 39)}, status="part UNVERIFIED (2x19 female)"),
    Part("U12", "Reference_Voltage:REF35250QDBVR", "REF35250", SOT23_6,
         {"1": "GND", "2": "GND", "3": "REF_EN", "4": "+3V3A", "5": None, "6": "VREF_TH"}, mpn="TI REF35250QDBVR"),
    C("C52", "100n X7R", C0402, "+3V3A", "GND"),
    C("C53", "1u X7R", C0603, "VREF_TH", "GND"),
    R("R46", "0R", R0603, "VREF_TH", "VREF_EXT", status="fitted (D-26)"),
])

SHEETS = [input_protection, power_stage, gate_driver, current_sense, fault_logic, ovp_sense, aux_supplies, nucleo]

# Nets with power-input pins but no power-output pin: their source is a connector or a
# passive (inductor / bead / FET), so ERC needs a PWR_FLAG.  Justified in schematic-design.md §8.
PWR_FLAG_NETS = {
    "GND": "return via J1/J2 and the plane",
    "VIN_FUSED": "J1 through F1",
    "VIN": "Q4 source (FET, passive pin) through R53",
    "+12V": "U10 through L2",
    "+3V3": "U11 through L3 (VOS is a sense input)",
    "+3V3A": "+3V3 through FB1",
}
