# SyncBuck-80

A digitally controlled synchronous buck converter and bench power module:

* 22–28 V input, 1–20 V / 4 A output, 200 kHz;
* STM32G474 HRTIM control with cascaded current and voltage loops;
* hardware overcurrent, overvoltage and energy-return protection.

The full specification is [`docs/specification.html`](docs/specification.html) (Rev 1.2).

## Status

**Phase 1 (spec section 19, weeks 1–2): specification and calculations — done, pending
hand review.**

| Item | Where |
|---|---|
| Calculation package (one parameter set drives everything) | [`calculations/syncbuck/`](calculations/syncbuck) |
| Tests: every Appendix A row, D.1–D.7, loop margins (83 tests, all pass) | [`calculations/tests/`](calculations/tests) |
| Executed notebook | [`calculations/phase1.ipynb`](calculations/phase1.ipynb) |
| Calculations report: formulas, inputs, sources, circuits | [`docs/calculations.md`](docs/calculations.md) · rendered [`docs/calculations.html`](docs/calculations.html) |
| Plots (sweeps, D.1/D.2/D.5/D.7, Bode) | [`results/phase1/`](results/phase1) |
| Parts shortlist with datasheet pages and stock | [`docs/parts-shortlist.md`](docs/parts-shortlist.md) |
| Nucleo-G474RE pin map and connector signals | [`docs/nucleo-interface.md`](docs/nucleo-interface.md) |
| Decision log | [`docs/decisions.md`](docs/decisions.md) |
| Hand-check list for the winter break | [`docs/WINTER-BREAK-REVIEW.md`](docs/WINTER-BREAK-REVIEW.md) |

Main Phase 1 findings (details in calculations.md §7):

* **D.2:** the driver enable pin takes 1.5 µs, not 50 ns. With it, the OCP peak is 8.5 A,
  which exceeds the 8 A requirement. Fixed by gating HI/LI from the fault latch.
* **Voltage loop:** running the voltage PI every 4th ISR gives 42° of phase margin.
* **Current loop:** designed at 24 V, the PM at 28 V with L −20 % is 42.5°.
* **Nucleo VREF+:** it comes from an on-board TL1431, not from the 3.3 V rail.
* **Corrected wording/values:** D.4, D.5 and D.6 (logged as spec Rev 1.2, E-1 to E-9).

Next: Phase 2, the schematic and layout of the Rev A power board (`hardware/revA`).

## Layout

```
docs/            specification, calculations report, parts, interface, decisions, review list
calculations/    Python package (syncbuck), tests, notebook, report generator
results/phase1/  generated plots (PNG + SVG)
hardware/revA/   power board for the Nucleo (Phase 2)
hardware/revB/   integrated board
simulation/      circuit simulation
firmware/        STM32G474 firmware
tools/           bench scripts
```

## Reproduce

```powershell
python -m venv .venv
.venv\Scripts\pip install -r calculations/requirements.txt
.venv\Scripts\python -m pytest calculations/tests -q
.venv\Scripts\python calculations/make_notebook.py
.venv\Scripts\python calculations/build_report.py
```

To swap a part, edit `primary_parts()` in `calculations/syncbuck/params.py` and rerun the
last two commands.

## What AI helped with

Phase 1 was carried out with an AI coding assistant (Anthropic's Claude) working under my
direction. I own every decision and I am re-deriving the results by hand (see
`docs/WINTER-BREAK-REVIEW.md`). The assistant:

* wrote the `syncbuck` Python package, the tests, the notebook, the plots, the circuit
  diagrams and the report generator;
* re-derived Appendix D independently, including the time-domain models (D.1
  down-programming, D.2 delay chain, exact D.5 triangle response);
* read the datasheets and recorded each value with its page. Values that could not be
  checked are marked UNVERIFIED; no part numbers or values were invented;
* checked stock at DigiKey (Mouser, LCSC and Octopart could not be queried);
* drafted the docs and the Rev 1.2 spec corrections.

What still needs a human:

* the hand derivations and the PDF page checks in the review list;
* the CubeMX pin check;
* measuring VREF+, the cable parameters and τ on the bench.
