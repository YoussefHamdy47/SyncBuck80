"""Operating-envelope sweep: Vin 22-28 V x Vout 1-20 V x Iout 0-4 A."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .losses import efficiency
from .params import Design
from .powerstage import (cin_rms, duty_ideal, duty_real, off_time, on_time, peak_current,
                         ripple_current)


@dataclass
class Grid:
    vin: np.ndarray
    vout: np.ndarray
    iout: np.ndarray

    def mesh(self):
        return np.meshgrid(self.vin, self.vout, self.iout, indexing="ij")


def default_grid(n_vout=39, n_iout=41):
    return Grid(np.array([22.0, 24.0, 26.0, 28.0]), np.linspace(1, 20, n_vout),
                np.linspace(0, 4, n_iout))


def sweep(d: Design, g: Grid | None = None):
    """All envelope quantities on the (vin, vout, iout) mesh."""
    g = default_grid() if g is None else g
    VIN, VOUT, IOUT = g.mesh()
    valid = VOUT <= VIN * d.d_max_fw          # 20 V needs Vin >= 22 V: all points valid here
    di = ripple_current(d, VIN, VOUT)
    Dr = duty_real(d, VIN, VOUT, IOUT)
    eta, ploss, losses = efficiency(d, VIN, VOUT, IOUT)
    return dict(
        grid=g, VIN=VIN, VOUT=VOUT, IOUT=IOUT, valid=valid,
        D=duty_ideal(VIN, VOUT), D_real=Dr,
        t_on=on_time(d, VIN, VOUT), t_off=off_time(d, VIN, VOUT),
        di=di, ipk=peak_current(d, VIN, VOUT, IOUT),
        icin=cin_rms(IOUT, Dr, di), eta=eta, ploss=ploss, losses=losses,
    )


def envelope_extremes(d: Design, s=None):
    s = sweep(d) if s is None else s
    return dict(
        di_max=float(s["di"].max()),
        ipk_max=float(s["ipk"].max()),
        D_real_max=float(s["D_real"].max()),
        t_on_min=float(s["t_on"].min()),
        t_off_min=float((1 - s["D_real"].max()) / d.fs),
        icin_max=float(s["icin"].max()),
        eta_full_24_20=float(efficiency(d, 24, 20, 4)[0]),
    )
