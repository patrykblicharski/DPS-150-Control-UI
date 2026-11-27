import numpy as np

from dps150.analysis import analyse, average_with_idle_override, battery_life_h, integrate
from dps150.battery import CHEMISTRIES, BatteryState


def test_ocv_interpolation_and_inverse():
    li = CHEMISTRIES["liion"]
    assert li.ocv_at(100) == 4.2
    assert li.ocv_at(0, cells=2) == 6.0
    assert abs(li.ocv_at(45) - (3.79 + 3.84) / 2) < 1e-9
    assert abs(li.soc_at(li.ocv_at(63)) - 63) < 1e-6


def test_battery_state_drains():
    b = BatteryState(CHEMISTRIES["liion"], cells=1, capacity_mah=1000, soc=100)
    b.step(1.0, 1800)            # 1 A for 30 min = 500 mAh
    assert abs(b.soc - 50) < 1e-6
    assert abs(b.used_mah - 500) < 1e-6
    assert b.terminal_voltage(1.0) < b.ocv


def test_profile_duty_cycle():
    # 10 s at 10 Hz: 0.2 s at 100 mA every 1 s, otherwise 5 mA
    t = np.arange(0, 10, 0.1)
    i = np.where((t % 1.0) < 0.2 - 1e-9, 0.100, 0.005)
    v = np.full_like(t, 3.3)
    pr = analyse(t, v, i)
    assert pr.cycles == 10
    assert abs(pr.period - 1.0) < 1e-6
    assert abs(pr.duty - 0.2) < 0.02
    assert abs(pr.i_active - 0.1) < 1e-6 and abs(pr.i_idle - 0.005) < 1e-6
    avg = average_with_idle_override(pr, 20e-6)
    assert avg < pr.i_avg
    assert abs(battery_life_h(1000, 1.0, 0.1) - 10) < 1e-9
    tt = np.linspace(0, 3600, 3601)
    assert abs(integrate(tt, np.ones_like(tt)) / 3.6 - 1000) < 1e-6


def test_constant_draw_reports_no_fake_cycles():
    # measured on hardware: an ESP32 DevKit drawing a steady ~26 mA with ~1 mA of noise
    rng = np.random.default_rng(1)
    t = np.arange(0, 30, 0.09)
    i = 0.0265 + rng.normal(0, 0.0004, len(t))
    pr = analyse(t, np.full_like(t, 5.0), i)
    assert pr.phases is False and pr.cycles == 0
    assert average_with_idle_override(pr, 20e-6) == pr.i_avg     # override ignored without phases
