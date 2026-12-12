"""Project footprints for S-10 (layout), written to SyncBuck80.pretty.

Run once after a change here:  .venv\\Scripts\\python hardware/kicad/footprints.py
Every dimension cites the datasheet page in docs/datasheets/. Datasheet drawings show the
pins at the bottom; the footprints follow KiCad's library orientation (pins on the left,
pin 1 at the top), so a drawing point (x, y) is placed at (-y, x).
This is not build.py: it writes footprints only and never touches the schematic.
"""
from __future__ import annotations

from pathlib import Path

LIB = Path(__file__).resolve().parent / "SyncBuck80.pretty"


def rot(x, y, w, h):
    """Drawing (centre x, y, width w, height h) -> footprint (x, y, sx, sy)."""
    return -y, x, h, w


def pad(num, x, y, sx, sy, *, layers='"F.Cu" "F.Mask" "F.Paste"', shape="rect", extra=""):
    return (f'\t(pad "{num}" smd {shape} (at {x:g} {y:g}) (size {sx:g} {sy:g}) '
            f'(layers {layers}){extra})\n')


def paste(x, y, sx, sy):
    """Stencil aperture without copper (KiCad: an unnumbered paste-only pad)."""
    return pad("", x, y, sx, sy, layers='"F.Paste"')


CU_MASK = '"F.Cu" "F.Mask"'


def box(layer, x0, y0, x1, y1, width):
    return (f'\t(fp_rect (start {x0:g} {y0:g}) (end {x1:g} {y1:g}) '
            f'(stroke (width {width:g}) (type solid)) (fill no) (layer "{layer}"))\n')


def footprint(name, descr, pads, body, court, attr="smd"):
    bx, by = body
    cx, cy = court
    return (f'(footprint "{name}"\n\t(version 20260206)\n\t(generator "syncbuck80_footprints")\n'
            f'\t(layer "F.Cu")\n\t(descr "{descr}")\n\t(attr {attr})\n'
            f'\t(property "Reference" "REF**" (at 0 {-cy - 1:g} 0) (layer "F.SilkS") '
            f'(effects (font (size 1 1) (thickness 0.15))))\n'
            f'\t(property "Value" "{name}" (at 0 {cy + 1:g} 0) (layer "F.Fab") '
            f'(effects (font (size 1 1) (thickness 0.15))))\n'
            + box("F.Fab", -bx, -by, bx, by, 0.1)
            + box("F.CrtYd", -cx, -cy, cx, cy, 0.05)
            + f'\t(fp_circle (center {-cx - 0.4:g} {-by + 0.3:g}) (end {-cx - 0.25:g} {-by + 0.3:g}) '
              f'(stroke (width 0.15) (type solid)) (fill yes) (layer "F.SilkS"))\n'
            + "".join(pads) + ")\n")


def lfpak56e():
    """Nexperia LFPAK56E (SOT1023), PSMN4R8-100YSE data sheet 25 Jun 2021 p11 Fig. 20.

    Pins 1-3 S, 4 G (0.7 x 1.15, pitch 1.27, 2.15-3.3 below the datum); mb = pad 5:
    4.7 wide from 3.45 to 2.0 above the datum, 4.2 wide from 2.0 above to 1.1 below.
    Paste: pins Cu - 0.05; tab as 4 + 3x3 apertures (0.6 x 0.9 / 0.9 x 0.6, 0.25 gaps).
    Solder resist Cu + 0.075 (read as the opening size, so 0.0375 per side).
    """
    m = " (solder_mask_margin 0.0375)"
    p = [pad(n, *rot(x, 2.725, 0.7, 1.15), extra=m + " (solder_paste_margin -0.025)")
         for n, x in zip("1234", (-1.905, -0.635, 0.635, 1.905))]
    p.append(pad("5", *rot(0, -2.725, 4.7, 1.45), layers=CU_MASK, extra=m))
    p.append(pad("5", *rot(0, -0.45, 4.2, 3.1), layers=CU_MASK, extra=m))
    p += [paste(*rot(x, -3.0, 0.6, 0.9)) for x in (-1.905, -0.635, 0.635, 1.905)]
    p += [paste(*rot(x, y, 0.9, 0.6)) for x in (-1.15, 0, 1.15) for y in (-1.15, -0.30, 0.55)]
    return footprint("Nexperia_LFPAK56E_SOT1023",
                     "LFPAK56E Power-SO8 SOT1023, PSMN4R8-100YSE data sheet p11 Fig. 20",
                     p, body=(2.5, 2.5), court=(3.75, 2.65))


def pg_tdson8():
    """Infineon PG-TDSON-8 (SuperSO8), ISC060N06NM6 Rev 2.1 p12 Fig. 2.

    Copper A (drain, pad 5) 4.31 x 4.515 from 3.29 above the centre; B (source, pins 1-3)
    3.26 x 1.035 from x -2.33; C (gate) 0.5 x 1.035 at x 1.905; B and C end 3.29 below.
    The 0.795/0.855 notches in A and B are omitted (they lie under solder mask: the page
    says all pads are solder-mask defined); mask opening = copper here.
    Stencil D 4x 1.5 x 1.4, E 4x 0.4 x 0.745, F 3x 0.92 x 0.44, G 3x 0.4 x 0.3, H 0.4 x 0.78.
    """
    p = [pad("1", *rot(-0.70, 2.7725, 3.26, 1.035), layers=CU_MASK)]
    p += [pad(n, *rot(x, 2.7725, 0.5, 1.035), layers=CU_MASK) for n, x in (("2", -0.635), ("3", 0.635))]
    p.append(pad("4", *rot(1.905, 2.7725, 0.5, 1.035), layers=CU_MASK))
    p.append(pad("5", *rot(0, -1.0325, 4.31, 4.515), layers=CU_MASK))
    p += [paste(*rot(x, y, 1.5, 1.4)) for x in (-0.85, 0.85) for y in (-1.325, 0.275)]
    p += [paste(*rot(x, -2.87, 0.4, 0.745)) for x in (-1.905, -0.635, 0.635, 1.905)]
    p += [paste(*rot(x, 2.52, 0.92, 0.44)) for x in (-1.82, -0.70, 0.42)]
    p += [paste(*rot(x, 3.09, 0.4, 0.3)) for x in (-1.905, -0.635, 0.635)]
    p.append(paste(*rot(1.905, 2.85, 0.4, 0.78)))
    return footprint("Infineon_PG-TDSON-8_ISC060N06NM6",
                     "PG-TDSON-8 (SuperSO8), Infineon ISC060N06NM6 Rev 2.1 p12 Fig. 2",
                     p, body=(2.6, 3.1), court=(3.55, 2.45))


def wson12_drr():
    """TI DRR0012E WSON-12, SNOSD95C p44 (land) and p45 (stencil).

    12 x 0.62 x 0.25 pads, pitch 0.5, rows at +/-1.39 (2.78 apart); EP 13 1.3 x 2.5 with
    no vias: RTN is left floating (p3). Stencil on EP: 2 x 1.21 x 1.1 at +/-0.65 (82 %).
    """
    p = [pad(str(i + 1), -1.39, -1.25 + 0.5 * i, 0.62, 0.25, shape="roundrect",
             extra=" (roundrect_rratio 0.2)") for i in range(6)]
    p += [pad(str(12 - i), 1.39, -1.25 + 0.5 * i, 0.62, 0.25, shape="roundrect",
              extra=" (roundrect_rratio 0.2)") for i in range(6)]
    p.append(pad("13", 0, 0, 1.3, 2.5, layers=CU_MASK))
    p += [paste(0, y, 1.21, 1.1) for y in (-0.65, 0.65)]
    return footprint("TI_DRR0012E_WSON-12_3x3mm_P0.5mm_EP1.3x2.5mm",
                     "TI DRR0012E WSON-12, SNOSD95C p44-45, EP floating (no vias)",
                     p, body=(1.5, 1.5), court=(1.95, 1.75))


def mfu1206():
    """Vishay MFU 1206, doc 28747 p3 (reflow): G 1.5, Y 1.15, X 1.75, Z 3.8 mm."""
    p = [pad(n, s * 1.325, 0, 1.15, 1.75) for n, s in (("1", -1), ("2", 1))]
    return footprint("Fuse_Vishay_MFU1206", "Vishay MFU1206 reflow land, doc 28747 p3",
                     p, body=(1.6, 0.8), court=(2.15, 1.125))


def r2512_kelvin():
    """Bourns CSS2H-2512 data sheet p2 "Recommended Pad Layout"; R10/R53 are now Isabellenhuette
    BVT-I-R005-1.0 (D-39), whose land (r10-isa-bvt.pdf p2: l 7.0, w 3.4, a 1.8, sense tabs
    turning toward one long side, not dimensioned) gives the same power pads.


    Each power pad is 1.80 x 3.40 mm, the two pads 3.40 mm apart (inner edges). From each pad a
    0.46 mm tab runs 1.41 mm toward the centre and turns into a 0.41 mm sense strip that ends
    3.28 mm above the centre line (the "sense terminals"); the strips are 0.58 mm apart. Tab
    and strip are the same copper as the pad on the drawing, so they carry the pad's number
    and join it; the net tie sits at the strip tip. They carry no current: keep ISNS_P/N
    leaving the strip tips, never the power pad. Tab position read from the drawing
    (0.4 mm resolution). Body 6.35 x 3.05 mm (p2).
    """
    p = []
    for n, s in (("1", -1), ("2", 1)):
        p.append(pad(n, s * 2.6, 0, 1.8, 3.4))                    # power pad
        p.append(pad(n, s * 0.995, -0.02, 1.41, 0.46))            # tab, y -0.25 .. +0.21
        p.append(pad(n, s * 0.495, -1.535, 0.41, 3.49))           # sense strip, y -3.28 .. +0.21
    return footprint("R_2512_6332Metric_Kelvin",
                     "Bourns CSS2H-2512 shunt, recommended pad layout with sense strips, data sheet p2",
                     p, body=(3.175, 1.525), court=(3.7, 3.5))


def mkds3_2():
    """Phoenix Contact MKDS 3/2-5,08 (1711725), 2 positions: 5.08 mm pitch, 1.3 mm drill (data
    sheet p6 drilling plan), 0.9 x 0.9 mm pins (p4), body 10.16 x 11.2 mm, pin 5.3 mm from the
    wire-entry face (p5 side view). Pad size 2.6 mm is a choice, not on the sheet. The entry
    side is read from the side view and is UNVERIFIED: it is drawn at -y (see the fab text).
    """
    def thru(n, x, shape):
        return (f'\t(pad "{n}" thru_hole {shape} (at {x:g} 0) (size 2.6 2.6) (drill 1.3) '
                f'(layers "*.Cu" "*.Mask"))\n')
    fp = footprint("Phoenix_MKDS3-2-5.08", "Phoenix MKDS 3/2-5,08 (1711725), data sheet p4-p6",
                   [thru("1", 0, "rect"), thru("2", 5.08, "circle")],
                   body=(0, 0), court=(0, 0), attr="through_hole")
    # drop the generic symmetric body/courtyard/pin-1 dot; the body is not centred on pin 1
    keep = [ln for ln in fp.splitlines(keepends=True)
            if not (ln.startswith("\t(fp_rect") or ln.startswith("\t(fp_circle") or ln.startswith("\t\t(stroke"))]
    fp = "".join(keep)
    extra = (box("F.Fab", -2.54, -5.3, 7.62, 5.9, 0.1) + box("F.CrtYd", -2.8, -5.55, 7.88, 6.15, 0.05)
             + box("F.SilkS", -2.54, -5.3, 7.62, 5.9, 0.15)
             + '\t(fp_poly (pts (xy -2.54 -5.3) (xy -1.54 -5.3) (xy -2.54 -4.3)) '
               '(stroke (width 0.1) (type solid)) (fill yes) (layer "F.SilkS"))\n')
    return fp.rstrip()[:-1] + extra + ")\n"


def xal40xx():
    """Coilcraft XAL4020 / XAL4030 / XAL4040 (L2 = XAL4030-682ME, L3 = XAL4020-222ME), data sheet
    Doc 806-4 "Recommended Land Pattern": two 2.37 x 3.40 mm pads, 0.98 mm apart; body 4.0 x 4.0 mm
    (the dash mark side is the start lead: pad 1).  Height 2.1 mm (-222) / 3.1 mm (-682).
    """
    p = [pad("1", -1.675, 0, 2.37, 3.4), pad("2", 1.675, 0, 2.37, 3.4)]
    return footprint("Coilcraft_XAL40xx_4.0x4.0mm",
                     "Coilcraft XAL4020/4030/4040 shielded inductor, Doc 806-4 recommended land",
                     p, body=(2.0, 2.0), court=(3.0, 2.0))


def kemet_a785_mn():
    """KEMET A785 V-chip, case MN (C15, C16: A785MN227M1VLAS023), docs/datasheets/c15-kemet-a785.pdf
    p3 "Dimensions" (D 10.0, L 10.2, W = H 10.3 mm base plate) and p11 "Landing Pad" for 10 mm:
    A 4.5 (gap), B 4.4 (pad length), C 2.2 (pad width). Pad 1 = + (chamfered side).
    """
    x = (4.5 + 4.4) / 2
    p = [pad("1", -x, 0, 4.4, 2.2), pad("2", x, 0, 4.4, 2.2)]
    return footprint("KEMET_A785_MN_10x10.2", "KEMET A785 hybrid polymer V-chip, case MN 10 x 10.2 mm, data sheet p3, p11",
                     p, body=(5.15, 5.15), court=(6.9, 5.4))


FOOTPRINTS = (lfpak56e, pg_tdson8, wson12_drr, mfu1206, r2512_kelvin, mkds3_2, xal40xx, kemet_a785_mn)

if __name__ == "__main__":
    LIB.mkdir(exist_ok=True)
    for f in FOOTPRINTS:
        text = f()
        name = text.split('"')[1]
        (LIB / f"{name}.kicad_mod").write_text(text, encoding="utf-8")
        print(name)
