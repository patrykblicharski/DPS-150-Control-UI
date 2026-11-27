"""Pure-numpy analysis helpers: power profiles, battery life, histograms."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def integrate(t: np.ndarray, y: np.ndarray, max_gap: float = 5.0) -> float:
    """Trapezoidal integral of y(t); gaps longer than max_gap are skipped."""
    if len(t) < 2:
        return 0.0
    dt = np.diff(t)
    dt = np.where(dt > max_gap, 0.0, dt)
    return float(np.sum((y[1:] + y[:-1]) / 2 * dt))


def auto_threshold(i: np.ndarray) -> float:
    """Split 'active' and 'idle' current levels (midpoint of 10th/90th percentile)."""
    if not len(i):
        return 0.0
    lo, hi = np.percentile(i, 10), np.percentile(i, 90)
    return float((lo + hi) / 2)


@dataclass
class Profile:
    duration: float = 0.0
    samples: int = 0
    i_avg: float = 0.0
    i_max: float = 0.0
    i_min: float = 0.0
    p_avg: float = 0.0
    charge_mah: float = 0.0
    energy_mwh: float = 0.0
    threshold: float = 0.0
    duty: float = 0.0            # fraction of time "active"
    i_active: float = 0.0
    i_idle: float = 0.0
    cycles: int = 0
    period: float = 0.0          # mean time between active phase starts
    active_len: float = 0.0      # mean length of an active phase
    mah_per_cycle: float = 0.0
    active_spans: list = None    # [(t0, t1)]
    phases: bool = True          # False: no distinct active/idle levels (constant draw)


def has_two_levels(i: np.ndarray, min_gap: float = 0.002, rel_gap: float = 0.15) -> bool:
    """True when the current has distinct low and high levels, not just noise.

    The 10th/90th percentiles must differ by at least ``min_gap`` amps and by
    ``rel_gap`` of the higher level (measured: a constant 26 mA load shows ~1 mA of noise).
    """
    if len(i) < 4:
        return False
    lo, hi = np.percentile(i, 10), np.percentile(i, 90)
    return (hi - lo) >= max(min_gap, rel_gap * abs(hi))


def analyse(t: np.ndarray, v: np.ndarray, i: np.ndarray, threshold: float | None = None) -> Profile:
    pr = Profile(active_spans=[])
    if len(t) < 2:
        return pr
    p = v * i
    pr.duration = float(t[-1] - t[0])
    pr.samples = len(t)
    pr.charge_mah = integrate(t, i) / 3.6
    pr.energy_mwh = integrate(t, p) / 3.6
    pr.i_avg = pr.charge_mah * 3.6 / pr.duration if pr.duration > 0 else float(i.mean())
    pr.p_avg = pr.energy_mwh * 3.6 / pr.duration if pr.duration > 0 else float(p.mean())
    pr.i_max, pr.i_min = float(i.max()), float(i.min())
    if threshold is None and not has_two_levels(i):
        # constant draw: splitting noise into "phases" would report fake cycles
        pr.phases = False
        pr.threshold = pr.i_max
        pr.duty = 1.0
        pr.i_active = pr.i_avg
        return pr
    thr = auto_threshold(i) if threshold is None else threshold
    pr.threshold = thr
    active = i >= thr
    dt = np.diff(t, append=t[-1])
    t_act = float(dt[active].sum())
    total = float(dt.sum()) or 1.0
    pr.duty = t_act / total
    pr.i_active = float(np.average(i[active], weights=dt[active])) if active.any() and dt[active].sum() > 0 else 0.0
    pr.i_idle = float(np.average(i[~active], weights=dt[~active])) if (~active).any() and dt[~active].sum() > 0 else 0.0
    # active spans
    edges = np.diff(active.astype(np.int8))
    starts = list(np.where(edges == 1)[0] + 1)
    ends = list(np.where(edges == -1)[0] + 1)
    if active[0]:
        starts.insert(0, 0)
    if active[-1]:
        ends.append(len(t) - 1)
    spans = [(float(t[a]), float(t[b])) for a, b in zip(starts, ends)]
    pr.active_spans = spans
    full = [s for s in spans if s[0] > t[0] and s[1] < t[-1]] or spans
    pr.cycles = len(spans)
    if len(spans) >= 2:
        st = np.array([s[0] for s in spans])
        pr.period = float(np.mean(np.diff(st)))
    pr.active_len = float(np.mean([b - a for a, b in full])) if full else 0.0
    if pr.period > 0:
        pr.mah_per_cycle = pr.i_avg * pr.period / 3.6
    return pr


def battery_life_h(capacity_mah: float, usable: float, i_avg_a: float) -> float:
    """Runtime in hours for an average current; inf when current is ~0."""
    if i_avg_a <= 1e-9:
        return float("inf")
    return capacity_mah * usable / (i_avg_a * 1000.0)


def average_with_idle_override(pr: Profile, idle_a: float | None) -> float:
    """Average current when the idle current is replaced by a known value
    (the DPS-150 cannot resolve µA sleep currents)."""
    if idle_a is None or not pr.phases:
        return pr.i_avg
    return pr.duty * pr.i_active + (1 - pr.duty) * idle_a


def histogram(y: np.ndarray, bins: int = 60, rng: tuple | None = None):
    if not len(y):
        return np.array([]), np.array([])
    h, e = np.histogram(y, bins=bins, range=rng)
    return h, e


def load_csv(path: str) -> dict:
    """Load a CSV written by this app (recording or export) → dict of arrays."""
    import csv
    t, v, i, p, marks = [], [], [], [], []
    with open(path, newline="", encoding="utf-8") as f:
        sample = f.read(2048)
        f.seek(0)
        delim = ";" if sample.count(";") >= sample.count(",") else ","
        rd = csv.DictReader(f, delimiter=delim)
        for row in rd:
            try:
                tt = float(row.get("unix_s") or row.get("t_s") or 0)
                vv = float(row["U_V"]); ii = float(row["I_A"])
                pp = float(row.get("P_W") or vv * ii)
            except (KeyError, ValueError, TypeError):
                continue
            t.append(tt); v.append(vv); i.append(ii); p.append(pp)
            m = (row.get("marker") or "").strip()
            if m:
                marks.append((tt, m))
    return {"t": np.array(t), "v": np.array(v), "i": np.array(i), "p": np.array(p), "markers": marks}
