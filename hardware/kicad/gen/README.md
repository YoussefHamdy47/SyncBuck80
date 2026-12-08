# KiCad schematic generator

```powershell
.venv\Scripts\python hardware/kicad/gen/build.py
```

## FROZEN after D-29

**Do not run `build.py` once PCB layout has started.** It overwrites every `.kicad_sch`
file. From then on the `.kicad_sch` files in `hardware/kicad/` are the source: edit them
in KiCad, export the netlist to `hardware/kicad/out/SyncBuck80.net`
(`kicad-cli sch export netlist --format kicadsexpr`), and keep
`calculations/tests/test_kicad_netlist.py` passing.

The files here are kept as the record of how the sheets were made. `design.py` is not
updated by edits made in KiCad.
