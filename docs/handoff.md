# Hand-off note

## 2026-12-08 — Phase 2a: Rev A schematic design (done)

**What changed**
- `docs/schematic-design.md`: every Rev A block (input protection, half-bridge + driver +
  HI/LI gating, current sense + OCP latch, OVP / input-OV, aux supplies + NTCs, Nucleo
  connector), with component, value and footprint for each, and a pin-to-net table per IC
  citing the datasheet pin page.
- `calculations/syncbuck/schematic.py` and `tests/test_schematic.py`: VTRIP (10 k / 23.7 k
  → 5.98 A), CSA REF 0.825 V, blanking 150 Ω / 1 nF, ISNS RC, 22 V OVP (100 k / 10 k,
  13 k / 20 k), VIN_SNS 160 k / 10 k, bootstrap margin, snubber R, POR delay, 12 V aux
  divider and ripple. The chosen values are new `Design` fields in `params.py`.
- `primary_parts()` D.2 chain: added the fault-OR gate (5 ns), now 0.491 µs and still
  6.70 A. The report was regenerated.
- Decisions D-14 (fault OR via a second LVC2G08, latch powers up set) and D-15
  (TPS62162 fixed 3.3 V).
- `parts-shortlist.md` §12 records the part, package and pin page of each datasheet.
  The PDFs are in `docs/datasheets/` (gitignored; download again from ti.com
  `lit/ds/symlink/<part>.pdf`).

**Next (Phase 2b)**
- Enter the schematic in KiCad from `schematic-design.md`; build footprints (S-10).
- Close the open items S-1 to S-13 in `schematic-design.md` §7. Priority: S-1
  (TVS/reverse polarity), S-3 (VCAP), S-6 (aux passives from the datasheet tables).

**Open questions for you**
- S-1: accept that a reversed input blows the fuse, or move the TVS / use SMBJ33CA?
- S-6: the LMR36015 at 400 kHz sits on the 2nd harmonic of 200 kHz. Switch to 1 MHz, or
  synchronise?
- Note: the Read tool could not render PDF pages here (no pdftoppm), so pin tables come
  from the extracted text of the cited pages. Spot-check the overbars on LVC1G74 pins 3, 6
  and 7.
