"""In-process DPS-150 emulator speaking the real binary protocol.

It behaves like a pyserial port (write / read / in_waiting / close) so the
whole driver + GUI stack can be exercised without hardware ("Demo" mode).
The load is modelled as a resistor (optionally with an LED-like diode in
series) so CV/CC transitions, protections and I-V sweeps look realistic.
"""
from __future__ import annotations

import math
import random
import struct
import threading
import time

from . import protocol as P


class SimulatedPort:
    # behaviour measured on a real DPS-150 (HW V1.0, FW V1.2):
    PUSH_PERIOD = 0.6        # unsolicited C0/C3/C4/E2/E3 (+ D9/DA) every ~600 ms
    TICK = 0.02              # physics step
    ECHO_WRITES = False      # set commands are not echoed (older docs claim they are)

    def __init__(self, load_ohm: float = 10.0):
        self.load_ohm = load_ohm
        self.diode_vf = 0.0      # >0 adds a diode (Vf at ~20 mA) in series with the load
        # load model: "resistor", "pulse" (periodic low-R bursts, e.g. MCU waking
        # up to transmit) or "battery" (a cell being charged)
        self.load_mode = "resistor"
        self.pulse_period = 2.0
        self.pulse_len = 0.3
        self.pulse_ohm = 2.0
        self.battery = None      # dps150.battery.BatteryState for "battery" mode
        self.battery_accel = 120.0
        self.mcu_current = 0.0   # "mcu" mode: current drawn by a SimulatedMcu (A)
        self.is_open = True
        self._rx = bytearray()
        self._lock = threading.Lock()
        self._parser = P.FrameParser(header=P.HEADER_OUT)
        self._session = False
        self.s = {
            "input_voltage": 20.05, "set_voltage": 5.0, "set_current": 1.0,
            "out_voltage": 0.0, "out_current": 0.0, "out_power": 0.0, "temperature": 26.0,
            "ovp": 31.0, "ocp": 5.2, "opp": 155.0, "otp": 80.0, "lvp": 4.0,
            "brightness": 10, "volume": 5, "metering": False, "capacity": 0.0, "energy": 0.0,
            "output": False, "protection": "OK", "mode": "CV",
            "max_voltage": 19.85, "max_current": 5.1,
        }
        for n, (v, i) in enumerate([(3.3, 0.5), (5.0, 1.0), (9.0, 1.0), (12.0, 2.0), (15.0, 1.5), (19.0, 3.0)], 1):
            self.s[f"m{n}_v"] = v
            self.s[f"m{n}_i"] = i
        self._v_out = 0.0
        self._thread = threading.Thread(target=self._run, name="dps-sim", daemon=True)
        self._thread.start()

    # ---------------------------------------------------------------- serial API
    @property
    def in_waiting(self) -> int:
        with self._lock:
            return len(self._rx)

    def read(self, n: int = 1) -> bytes:
        end = time.time() + 0.1
        while self.is_open:
            with self._lock:
                if self._rx:
                    out = bytes(self._rx[:n])
                    del self._rx[:n]
                    return out
            if time.time() > end:
                return b""
            time.sleep(0.005)
        return b""

    def write(self, data: bytes) -> int:
        for fr in self._parser.feed(bytes(data)):
            self._handle(fr)
        return len(data)

    def close(self):
        self.is_open = False

    # ---------------------------------------------------------------- internals
    def _emit(self, reg: int, data: bytes):
        frame = P.build_frame(P.CMD_GET, reg, data, header=P.HEADER_IN)
        with self._lock:
            self._rx += frame

    def _emit_f(self, reg: int, v: float):
        self._emit(reg, struct.pack("<f", v))

    def _handle(self, fr: P.Frame):
        s = self.s
        if fr.cmd == P.CMD_SESSION:
            self._session = bool(fr.data and fr.data[0])
            return
        if fr.cmd == P.CMD_BAUD:
            return
        if fr.cmd == P.CMD_GET:
            if fr.reg == P.ALL:
                self._emit(P.ALL, P.encode_dump(s))
            elif fr.reg == P.OUTPUT_VIP:
                self._emit(P.OUTPUT_VIP, struct.pack("<fff", s["out_voltage"], s["out_current"], s["out_power"]))
            elif fr.reg == P.MODEL_NAME:
                self._emit(fr.reg, b"DPS-150 (SIM)")
            elif fr.reg == P.HARDWARE_VERSION:
                self._emit(fr.reg, b"V1.0")
            elif fr.reg == P.FIRMWARE_VERSION:
                self._emit(fr.reg, b"V1.2-sim")
            elif fr.reg == P.UNKNOWN_E1:
                self._emit(fr.reg, b"\x01")
            else:
                key = P._FLOAT_REGS.get(fr.reg)
                if key in s:
                    self._emit_f(fr.reg, s[key])
            return
        if fr.cmd != P.CMD_SET:
            return
        upd = P.decode(fr.reg, fr.data)
        if fr.reg == P.OUTPUT_ENABLE:
            on = bool(fr.data[0])
            s["output"] = on
            if on:
                s["protection"] = "OK"
                self._emit(P.PROTECTION, b"\x00")
            self._emit(fr.reg, fr.data)
            return
        # like the real FW, set points are stored unclamped (physics limits them below)
        if fr.reg in (P.BRIGHTNESS, P.VOLUME):
            upd = {k: v & 0x0F for k, v in upd.items()}      # 4-bit registers: 16 wraps to 0
        if fr.reg == P.METERING and fr.data[0]:
            s["capacity"] = 0.0
            s["energy"] = 0.0
        s.update(upd)
        if self.ECHO_WRITES:
            self._emit(fr.reg, fr.data)

    def _load_current(self, v: float) -> float:
        if self.load_mode == "mcu":
            # board with a regulator: constant-current-like load once the supply is high enough
            return min(self.mcu_current, v / 5.0) if v > 2.6 else v / 200.0
        if self.load_mode == "battery" and self.battery is not None:
            b = self.battery
            return max(0.0, (v - b.ocv) / max(b.r_int, 0.005))
        r = max(self.load_ohm, 0.01)
        if self.load_mode == "pulse" and (time.time() % self.pulse_period) < self.pulse_len:
            r = max(self.pulse_ohm, 0.01)
        if self.diode_vf <= 0:
            return v / r
        # Shockley-ish diode in series with R, solved by bisection
        n_vt = 0.05
        i_s = 0.02 / (math.exp(self.diode_vf / n_vt) - 1)
        lo, hi = 0.0, v / r if v > 0 else 0.0
        for _ in range(40):
            mid = (lo + hi) / 2
            vd = n_vt * math.log(mid / i_s + 1)
            if vd + mid * r > v:
                hi = mid
            else:
                lo = mid
        return lo

    def _step(self, dt: float):
        s = self.s
        if s["output"]:
            target = min(s["set_voltage"], s["max_voltage"])
            # simple first-order slew so steps look like a real supply
            self._v_out += (target - self._v_out) * min(1.0, dt / 0.03)
            i = self._load_current(self._v_out)
            i_lim = min(s["set_current"], s["max_current"])
            if i > i_lim:
                i = i_lim
                # find V that yields the limited current
                lo, hi = 0.0, self._v_out
                for _ in range(30):
                    mid = (lo + hi) / 2
                    if self._load_current(mid) > i:
                        hi = mid
                    else:
                        lo = mid
                v = lo
                mode = "CC"
            else:
                v = self._v_out
                mode = "CV"
            v = max(0.0, v + random.gauss(0, 0.002))
            i = max(0.0, i + random.gauss(0, 0.0008))
        else:
            self._v_out *= 0.5
            v = self._v_out if self._v_out > 0.01 else 0.0
            i = 0.0
            mode = s["mode"]
        p = v * i
        if self.load_mode == "battery" and self.battery is not None and i > 0:
            b = self.battery
            b.soc = min(100.0, b.soc + 100.0 * i * dt / 3.6 / b.capacity_mah * self.battery_accel)
        if mode != s["mode"]:
            s["mode"] = mode
            self._emit(P.MODE, bytes([1 if mode == "CV" else 0]))
        s["out_voltage"], s["out_current"], s["out_power"] = v, i, p
        # thermal model
        amb = 25.0
        s["temperature"] += ((amb + p * 0.35) - s["temperature"]) * dt / 30.0
        if s["output"] and s["metering"]:
            s["capacity"] += i * dt / 3600.0
            s["energy"] += p * dt / 3600.0
        # protections
        trip = None
        if s["output"]:
            if v > s["ovp"]:
                trip = "OVP"
            elif i > s["ocp"]:
                trip = "OCP"
            elif p > s["opp"]:
                trip = "OPP"
            elif s["temperature"] > s["otp"]:
                trip = "OTP"
            elif s["input_voltage"] < s["lvp"]:
                trip = "LVP"
        if trip:
            s["output"] = False
            s["protection"] = trip
            self._emit(P.PROTECTION, bytes([P.PROTECTION_STATES.index(trip)]))
            self._emit(P.OUTPUT_ENABLE, b"\x00")

    def _run(self):
        last = time.time()
        next_push = last
        while self.is_open:
            time.sleep(self.TICK)
            now = time.time()
            dt, last = now - last, now
            self._step(dt)
            if not self._session or now < next_push:
                continue
            next_push = now + self.PUSH_PERIOD
            s = self.s
            s["input_voltage"] = 20.05 - 0.04 * s["out_current"] + random.gauss(0, 0.005)
            self._emit_f(P.INPUT_VOLTAGE, s["input_voltage"])
            self._emit(P.OUTPUT_VIP, struct.pack("<fff", s["out_voltage"], s["out_current"], s["out_power"]))
            self._emit_f(P.TEMPERATURE, s["temperature"])
            self._emit_f(P.MAX_VOLTAGE, s["max_voltage"])
            self._emit_f(P.MAX_CURRENT, s["max_current"])
            if s["metering"] and s["output"]:
                self._emit_f(P.CAPACITY, s["capacity"])
                self._emit_f(P.ENERGY, s["energy"])
