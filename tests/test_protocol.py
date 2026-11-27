import struct
import time

from dps150 import protocol as P
from dps150.device import DPS150
from dps150.simulator import SimulatedPort


def h(s: str) -> bytes:
    return bytes.fromhex(s.replace(" ", ""))


# frames documented in docs/FNIRSI_DPS-150_Protocol.md
def test_documented_frames():
    assert P.frame_session(True) == h("F1 C1 00 01 01 02")
    assert P.frame_session(False) == h("F1 C1 00 01 00 01")
    assert P.frame_baud(115200) == h("F1 B0 00 01 05 06")
    assert P.frame_set_float(P.VOLTAGE_SET, 12.3) == h("F1 B1 C1 04 CD CC 44 41 E3")
    assert P.frame_set_byte(P.OUTPUT_ENABLE, 1) == h("F1 B1 DB 01 01 DD")
    assert P.frame_set_byte(P.OUTPUT_ENABLE, 0) == h("F1 B1 DB 01 00 DC")
    assert P.frame_set_float(P.preset_regs(2)[0], 5.5) == h("F1 B1 C7 04 00 00 B0 40 BB")
    assert P.frame_set_float(P.OTP, 64.0) == h("F1 B1 D4 04 00 00 80 42 9A")
    assert P.frame_set_byte(P.BRIGHTNESS, 12) == h("F1 B1 D6 01 0C E3")
    assert P.frame_set_byte(P.VOLUME, 9) == h("F1 B1 D7 01 09 E1")


def test_parser_resync_and_split():
    good = h("F0 A1 C1 04 CD CC 44 41 E3")
    bad = h("F0 A1 C1 04 CD CC 44 41 00")
    p = P.FrameParser()
    frames = p.feed(b"\x00\x13" + bad + good[:5])
    assert frames == []
    frames = p.feed(good[5:])
    assert len(frames) == 1
    assert abs(P.decode(frames[0].reg, frames[0].data)["set_voltage"] - 12.3) < 1e-5


def test_vip_and_dump_roundtrip():
    d = P.decode(P.OUTPUT_VIP, struct.pack("<fff", 5.0, 0.5, 2.5))
    assert d == {"out_voltage": 5.0, "out_current": 0.5, "out_power": 2.5}
    st = {"input_voltage": 20.0, "set_voltage": 5.0, "set_current": 1.0, "m3_v": 9.0, "m3_i": 0.25,
          "ovp": 31.0, "otp": 80.0, "brightness": 7, "volume": 3, "metering": True, "output": True,
          "protection": "OCP", "mode": "CC", "max_voltage": 19.8, "max_current": 5.1}
    dump = P.encode_dump(st)
    assert len(dump) == P.DUMP_LEN
    out = P.decode(P.ALL, dump)
    for k, v in st.items():
        assert out[k] == v or abs(out[k] - v) < 1e-5, k


def test_driver_against_simulator():
    updates = []
    dev = DPS150(on_update=updates.append)
    sim = SimulatedPort(load_ohm=10.0)
    dev.open(transport=sim)
    try:
        assert dev.wait_samples(2, timeout=3)
        dev.set_voltage(5.0)
        dev.set_current(2.0)
        dev.set_output(True)
        time.sleep(0.8)
        assert dev.state["output"] is True
        assert abs(dev.state["out_voltage"] - 5.0) < 0.05
        assert abs(dev.state["out_current"] - 0.5) < 0.01
        assert dev.state["mode"] == "CV"
        dev.set_current(0.2)            # 10 Ω @ 0.2 A -> CC at ~2 V
        time.sleep(0.8)
        assert dev.state["mode"] == "CC"
        assert abs(dev.state["out_voltage"] - 2.0) < 0.05
        assert dev.state.get("model") == "DPS-150 (SIM)"
    finally:
        dev.close()


def test_emergency_off_jumps_queue():
    dev = DPS150()
    sim = SimulatedPort(load_ohm=10.0)
    dev.open(transport=sim)
    try:
        dev.set_voltage(5.0)
        dev.set_output(True)
        time.sleep(0.6)
        for k in range(30):          # flood the queue
            dev.set_float(P.OVP + 0, 30.0 + k * 0.01)
            dev.request_all()
            dev.set_brightness(k % 10)
        dev.emergency_off()
        time.sleep(0.25)
        assert sim.s["output"] is False
    finally:
        dev.close()


def test_fw12_behaviour_polling_clamping_no_echo():
    """Real FW V1.2: pushes every ~600 ms, no write echo, no clamping, 4-bit brightness."""
    dev = DPS150()
    sim = SimulatedPort(load_ohm=10.0)
    dev.open(transport=sim)
    try:
        assert dev.wait_samples(1, timeout=2)
        n0 = dev.sample_seq
        time.sleep(1.0)
        assert dev.sample_seq - n0 >= 6          # active polling, not just the 600 ms push
        dev.set_voltage(99.0)                     # device would store 99 V – driver clamps
        assert dev.state["set_voltage"] <= sim.s["max_voltage"] + 1e-6   # applied locally at once
        time.sleep(0.4)
        assert sim.s["set_voltage"] <= sim.s["max_voltage"] + 1e-6
        dev.set_brightness(20)
        time.sleep(0.3)
        assert sim.s["brightness"] == 15
    finally:
        dev.close()
