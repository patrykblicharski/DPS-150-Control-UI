import time

import numpy as np

from dps150.device import DPS150
from dps150.mcu import EventLog, McuLink, battery_estimate, command, parse_line, summarize
from dps150.mcu_sim import SimulatedMcu
from dps150.simulator import SimulatedPort


def test_parse_and_command_roundtrip():
    m = parse_line('#DPS STAGE bme280 "BME280 read" "Temperature over I2C"', 10.0)
    assert m.kind == "STAGE" and m.args == ["bme280", "BME280 read", "Temperature over I2C"]
    m = parse_line("#DPS END wifi n=12", 11.0)
    assert m.kind == "END" and m.args == ["wifi"] and m.kv == {"n": "12"}
    assert parse_line("plain log line", 0) is None
    assert command("RUN", "cpu", 2000) == "#DPS RUN cpu 2000\n"
    assert command("HI", "my node") == '#DPS HI "my node"\n'


def test_summary_per_stage_and_battery():
    # 20 s at 10 Hz: 100 mA during [2,4) and [12,14) ("tx"), 10 mA otherwise, sleep [5,10)
    t = np.arange(0, 20, 0.1)
    i = np.where(((t >= 2) & (t < 4)) | ((t >= 12) & (t < 14)), 0.100, 0.010)
    log = EventLog()
    for line, ts in (('#DPS STAGE tx "Transmit" "Radio"', 0), ("#DPS BEGIN tx", 2), ("#DPS END tx", 4),
                     ("#DPS SLEEP 5000", 5), ("#DPS BOOT", 10), ("#DPS BEGIN tx", 12), ("#DPS END tx", 14)):
        log.feed(parse_line(line, ts))
    s = summarize(log, t, i)
    tx = s.stages[0]
    assert tx.name == "Transmit" and tx.count == 2
    assert abs(tx.time_per_exec - 2.0) < 1e-9
    assert abs(tx.mean_current - 0.100) < 0.006          # edges interpolate between 10 and 100 mA
    assert abs(s.sleep.time_s - 5.0) < 1e-9 and abs(s.sleep.mean_current - 0.010) < 1e-6
    # battery: 1 tx per hour (0.2 A·s), 10 mA sleep the rest of the hour
    i_avg, life, _ = battery_estimate([(0.2, 2.0, 1.0)], 0.010, 0.0, 1000, 1.0)
    assert abs(i_avg - (0.2 + 0.010 * 3598) / 3600) < 1e-12
    assert abs(life - 1000 / (i_avg * 1000)) < 1e-9


def test_simulated_mcu_handshake_and_run():
    sim = SimulatedPort()
    dev = DPS150()
    dev.open(transport=sim)
    lines = []
    link = McuLink(on_line=lambda t, line, m: lines.append(m))
    mcu = SimulatedMcu(sim)
    try:
        dev.set_voltage(5.0)
        dev.set_current(0.5)
        dev.set_output(True)
        link.open(transport=mcu)
        hi = None
        for _ in range(40):                      # the app greets until the MCU answers
            link.send("HELLO", "test")
            time.sleep(0.25)
            hi = next((m for m in lines if m and m.kind == "HI"), None)
            if hi:
                break
        assert hi is not None
        time.sleep(0.3)
        assert len({m.args[0] for m in lines if m and m.kind == "STAGE"}) == 4   # repeated greetings may repeat the list
        lines.clear()
        link.send("RUN", "bme280", 600)
        time.sleep(1.5)
        end = next(m for m in lines if m and m.kind == "END")
        assert end.args == ["bme280"] and int(end.kv["n"]) >= 4
        assert dev.state["out_current"] > 0.02
    finally:
        link.close()
        mcu.close()
        dev.close()


def test_command_mode_is_left_out_of_the_duty_cycle():
    t = np.arange(0, 30, 0.1)
    i = np.where(t < 10, 0.010, 0.050)                     # 10 mA duty cycle, then 50 mA in command mode
    log = EventLog()
    log.feed(parse_line("#DPS BEGIN a", 2))
    log.feed(parse_line("#DPS END a", 4))
    log.feed(parse_line('#DPS HI "node"', 10))              # greeting -> command mode
    log.feed(parse_line("#DPS BEGIN a", 12))
    log.feed(parse_line("#DPS END a n=20", 14))             # RUN on command: not a duty-cycle execution
    s = summarize(log, t, i)
    assert s.stages[0].count == 1
    assert abs(s.span_s - 10.0) < 0.2 and abs(s.mean_current - 0.010) < 0.002
    log.feed(parse_line("#DPS OK CYCLE", 20))               # back to the duty cycle
    s = summarize(log, t, i)
    assert abs(s.span_s - (29.9 - 10)) < 0.2


def test_commands_data_and_results():
    log = EventLog()
    feed = lambda line, t: log.feed(parse_line(line, t))  # noqa: E731
    feed('#DPS CMD i2c_probe diag "I2C probe" "Scan the bus" args=""', 0)
    feed('#DPS CMD adc data "ADC read" "Read an analog pin" args="pin"', 0)
    feed('#DPS STAGE env "Environment" "BME280 read"', 0)
    assert log.commands["adc"].group == "data" and log.commands["adc"].args == "pin"
    # duty-cycle stage reporting data – statistics interval + latest value, not an error result
    feed("#DPS BEGIN env", 1.0)
    feed("#DPS DATA env temp 23.4 °C", 1.05)
    iv = feed("#DPS END env", 1.1)
    assert iv.stage == "env" and log.last_data["env"]["temp"] == (23.4, "°C")
    assert not log.executions
    # command executed on request: an Execution with status, message, data and arguments
    feed('#DPS HI "node"', 2.0)
    log.note_exec("i2c_probe", "")
    feed("#DPS BEGIN i2c_probe", 2.1)
    feed("#DPS DATA i2c_probe devices 0", 2.2)
    ex = feed('#DPS END i2c_probe status=warn msg="no devices found"', 2.3)
    assert ex.status == "warn" and ex.msg == "no devices found" and ex.data[0].value == 0.0
    log.note_exec("adc", "34")
    feed("#DPS BEGIN adc", 3.0)
    feed("#DPS DATA adc mv 1650 mV", 3.01)
    ex = feed("#DPS END adc status=ok", 3.02)
    assert ex.args == "34" and ex.data[0].unit == "mV"
    # RUN loops (n > 1) of the selective test are not results
    feed("#DPS BEGIN env", 4.0)
    assert feed("#DPS END env n=25", 6.0) is None or len(log.executions) == 2
    assert len(log.executions) == 2


def test_lines_in_one_usb_packet_and_mcu_clock():
    log = EventLog()
    log.feed(parse_line('#DPS CMD heap diag "Heap" "Free heap"', 0))
    log.feed(parse_line('#DPS HI "node"', 0))
    # one USB packet: BEGIN and END share the PC time stamp – still a result
    log.feed(parse_line("#DPS BEGIN heap", 5.0))
    ex = log.feed(parse_line("#DPS END heap status=ok", 5.0))
    assert ex is not None and ex.t1 == ex.t0
    # with the MCU clock the duration is exact even within one packet
    log.feed(parse_line("#DPS BEGIN heap t=1000", 6.0))
    ex = log.feed(parse_line("#DPS END heap t=1033 status=ok", 6.0))
    assert abs((ex.t1 - ex.t0) - 0.033) < 1e-9


def test_quoted_data_stays_text():
    log = EventLog()
    log.feed(parse_line('#DPS DATA info fw "1.1"', 1.0))
    log.feed(parse_line("#DPS DATA info temp 23.5 °C", 1.0))
    assert log.last_data["info"]["fw"] == ("1.1", "") and log.last_data["info"]["temp"] == (23.5, "°C")


def test_custom_marker():
    log = EventLog()
    mk = log.feed(parse_line('#DPS MARK "sensor fault" "BME280 did not answer"', 7.5))
    assert mk.t == 7.5 and mk.name == "sensor fault" and mk.desc == "BME280 did not answer"
    mk = log.feed(parse_line('#DPS MARK "restart"', 8.0))
    assert mk.name == "restart" and mk.desc == "" and len(log.marks) == 2
    assert command("MARK", "batch 2", "10 packets") == '#DPS MARK "batch 2" "10 packets"\n'
