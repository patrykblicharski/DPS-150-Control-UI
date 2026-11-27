"""Battery chemistry models used by the battery emulator and the charger.

Open-circuit-voltage (OCV) curves are typical values per cell at room
temperature, good enough to emulate how a device sees a discharging battery.
"""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Chemistry:
    key: str
    name: str
    nominal: float                       # nominal V / cell
    ocv: tuple[tuple[float, float], ...]  # (SoC %, V / cell), ascending SoC
    r_cell: float                        # typical internal resistance / cell [Ω] (small cell)
    # charging
    v_charge: float | None               # CV voltage / cell, None = CC only
    v_precharge: float | None = None     # below this / cell → pre-charge current
    term_c: float = 0.1                  # termination current as fraction of C
    default_c: float = 0.5               # default charge rate (C)
    neg_dv: float | None = None          # -ΔV termination [V / cell] (NiMH)
    v_max_cc: float | None = None        # voltage ceiling / cell for CC-only chemistries
    float_v: float | None = None         # float voltage / cell after absorption (lead acid)
    can_charge: bool = True
    notes: dict = field(default_factory=dict, compare=False)

    def ocv_at(self, soc: float, cells: int = 1) -> float:
        """Interpolated open-circuit voltage of the pack at SoC (0..100 %)."""
        pts = self.ocv
        soc = max(pts[0][0], min(pts[-1][0], soc))
        k = bisect_left([p[0] for p in pts], soc)
        if k == 0:
            return pts[0][1] * cells
        (s0, v0), (s1, v1) = pts[k - 1], pts[k]
        return (v0 + (v1 - v0) * (soc - s0) / (s1 - s0)) * cells

    def soc_at(self, v_pack: float, cells: int = 1) -> float:
        """Inverse of ocv_at (monotonic curves) – rough SoC estimate."""
        v = v_pack / cells
        pts = self.ocv
        if v <= pts[0][1]:
            return 0.0
        if v >= pts[-1][1]:
            return 100.0
        for (s0, v0), (s1, v1) in zip(pts, pts[1:]):
            if v0 <= v <= v1:
                return s0 + (s1 - s0) * (v - v0) / (v1 - v0) if v1 > v0 else s0
        return 50.0


CHEMISTRIES: dict[str, Chemistry] = {c.key: c for c in (
    Chemistry("liion", "Li-ion / Li-Po (NMC)", 3.7,
              ((0, 3.00), (5, 3.45), (10, 3.60), (20, 3.68), (30, 3.74), (40, 3.79), (50, 3.84),
               (60, 3.89), (70, 3.95), (80, 4.02), (90, 4.10), (100, 4.20)),
              r_cell=0.08, v_charge=4.20, v_precharge=3.0, term_c=0.1, default_c=0.5),
    Chemistry("lifepo4", "LiFePO4", 3.2,
              ((0, 2.50), (5, 3.00), (10, 3.15), (20, 3.22), (30, 3.26), (40, 3.28), (50, 3.29),
               (60, 3.30), (70, 3.31), (80, 3.33), (90, 3.35), (100, 3.40)),
              r_cell=0.03, v_charge=3.60, v_precharge=2.5, term_c=0.05, default_c=0.5),
    Chemistry("nimh", "NiMH", 1.2,
              ((0, 1.00), (10, 1.15), (20, 1.20), (30, 1.22), (50, 1.25), (70, 1.27), (90, 1.32), (100, 1.40)),
              r_cell=0.03, v_charge=None, term_c=0.0, default_c=0.3, neg_dv=0.005, v_max_cc=1.60),
    Chemistry("alkaline", "Alkaline (AA/AAA)", 1.5,
              ((0, 0.90), (10, 1.05), (20, 1.15), (40, 1.25), (60, 1.33), (80, 1.42), (100, 1.58)),
              r_cell=0.15, v_charge=None, can_charge=False),
    Chemistry("lead", "Lead-acid (Pb / AGM)", 2.0,
              ((0, 1.93), (20, 1.98), (40, 2.02), (60, 2.06), (80, 2.10), (100, 2.12)),
              r_cell=0.005, v_charge=2.40, term_c=0.03, default_c=0.1, float_v=2.25),
)}


@dataclass
class BatteryState:
    """Emulated battery: integrates charge drawn from it."""
    chem: Chemistry
    cells: int
    capacity_mah: float
    soc: float = 100.0          # %
    r_int: float | None = None  # pack internal resistance [Ω]
    used_mah: float = 0.0

    def __post_init__(self):
        if self.r_int is None:
            self.r_int = self.chem.r_cell * self.cells

    def step(self, current_a: float, dt_s: float, accel: float = 1.0) -> None:
        mah = max(0.0, current_a) * dt_s / 3.6 * accel
        self.used_mah += mah
        self.soc = max(0.0, self.soc - 100.0 * mah / self.capacity_mah)

    @property
    def ocv(self) -> float:
        return self.chem.ocv_at(self.soc, self.cells)

    def terminal_voltage(self, current_a: float) -> float:
        return max(0.0, self.ocv - max(0.0, current_a) * self.r_int)

    @property
    def empty(self) -> bool:
        return self.soc <= 0.0
