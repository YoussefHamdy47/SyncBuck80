"""SyncBuck-80 phase-1 design calculations.

Modules: params (one parameter set), caps (DC-bias derating), powerstage
(sections 4, 6, Appendix A), losses (5.1), review (Appendix D), loops (8),
sweep and plots (results/phase1), schematic (Rev A component values).
"""
from .params import Design, CeramicCap, spec_rev11, primary_parts  # noqa: F401
