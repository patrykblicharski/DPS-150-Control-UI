"""Recording window of the MCU tab: grouping of repeats, plottable values, burst labels."""
import time

from PySide6.QtWidgets import QApplication

from dps150.mcu import DataPoint, Execution, Interval, Mark
from ui.mcu_recorder import Event, McuRecorder, as_number, burst_labels


def _app():
    return QApplication.instance() or QApplication([])


def test_values_numbers_bools_and_text():
    assert as_number(1650.0) == (1650.0, False)
    assert as_number("true") == (1.0, True) and as_number("OFF") == (0.0, True)
    assert as_number("1.0-sim") is None


def test_burst_labels_name_repeats_once():
    evs = [Event(t, t + 0.02, "ADC read", "") for t in (10.0, 10.1, 10.2)] + [Event(20.0, 20.0, "ADC read", "")]
    assert burst_labels(evs) == ["ADC read ×3", "", "", "ADC read"]


def test_repeats_gather_per_arguments_and_only_while_recording():
    _app()
    t = time.time()
    rec = McuRecorder(lambda: __import__("numpy").zeros((0, 4)))
    rec.add_execution(Execution("adc", t, t + 0.02, data=[DataPoint(t, "adc", "gpio34", 1650.0, "mV")], args="34"), "ADC")
    assert not rec.acts                                     # not recording yet
    rec.start()
    for k in range(3):
        rec.add_execution(Execution("adc", t + k, t + k + 0.02, data=[DataPoint(t + k, "adc", "gpio34", 1650.0 + k, "mV")],
                                    args="34"), "ADC")
    rec.add_execution(Execution("adc", t + 5, t + 5.02, args="35"), "ADC")
    rec.add_execution(Execution("info", t + 6, t + 6.01, data=[DataPoint(t + 6, "info", "fw", "1.1"),
                                                              DataPoint(t + 6, "info", "linked", "true")]), "Info")
    rec.add_interval(Interval("env", t + 7, t + 7.1), "Environment", [DataPoint(t + 7.05, "env", "temp", 22.5, "°C")])
    rec.add_mark(Mark(t + 8, "valve open", "manual"))
    a34 = rec.acts[("exec", "adc", "34")]
    assert len(a34.events) == 3 and [v for _, v in a34.series[("gpio34", "mV")]] == [1650.0, 1651.0, 1652.0]
    assert ("exec", "adc", "35") in rec.acts
    info = rec.acts[("exec", "info", "")]
    assert info.text == {"fw": "1.1"} and ("linked", "") in info.bools
    assert rec.acts[("cycle", "env")].series[("temp", "°C")][0][1] == 22.5
    assert not rec.acts[("cycle", "env")].show_marks         # duty-cycle stages: markers off by default
    assert rec.acts[("mark",)].events[0].label == "valve open"
    # plotting a quantity adds its own chart row
    a34.shown.add(("gpio34", "mV"))
    rec._layout_plots()
    assert ("s", ("exec", "adc", "34"), ("gpio34", "mV")) in rec.plots
    rec.stop()
    rec.close()


def test_entry_takes_the_name_announced_later():
    _app()
    t = time.time()
    rec = McuRecorder(lambda: __import__("numpy").zeros((0, 4)))
    rec.start()
    rec.add_interval(Interval("cpu", t, t + 0.8), "cpu")              # duty cycle before HELLO: only the id
    rec.add_interval(Interval("cpu", t + 5, t + 5.8), "CPU compute")
    a = rec.acts[("cycle", "cpu")]
    assert a.name == "↻ CPU compute" and a.item.text(0) == "↻ CPU compute" and len(a.events) == 2
    rec.stop()
    rec.close()
