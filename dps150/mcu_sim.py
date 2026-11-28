"""Simulated instrumented MCU (an 'ESP32 sensor node') for the demo mode.

Speaks the #DPS text protocol like examples/esp32_mcu_events and drives the
current of a SimulatedPort (load_mode "mcu"), so the stage statistics computed
from the simulated DPS-150 samples are realistic.
"""
from __future__ import annotations

import random
import threading
import time

from .mcu import command, parse_line

# id, name, description, current [A], duration [s]
STAGES = [
    ("cpu", "CPU compute", "Busy loop at 240 MHz (data processing)", 0.048, 0.8),
    ("bme280", "BME280 read", "Temperature / humidity / pressure over I2C", 0.031, 0.12),
    ("led", "Status LED", "LED on GPIO2 for 400 ms", 0.036, 0.4),
    ("wifi_tx", "Wi-Fi transmit", "Connect and send one packet", 0.125, 1.2),
]
AWAKE_IDLE_A = 0.027      # awake, idle
SLEEP_A = 0.0095          # deep sleep incl. DevKit regulator and power LED
BOOT_A, BOOT_S = 0.045, 0.25
CYCLE_SLEEP_MS = 3000


class SimulatedMcu:
    def __init__(self, dps_sim=None):
        self.dps = dps_sim
        if dps_sim is not None:
            dps_sim.load_mode = "mcu"
        self.is_open = True
        self._rx = bytearray()
        self._lock = threading.Lock()
        self._cmds: list = []
        self.command_mode = False
        self._thread = threading.Thread(target=self._run, name="mcu-sim", daemon=True)
        self._thread.start()

    # ------------------------------------------------------------ serial API
    @property
    def in_waiting(self):
        with self._lock:
            return len(self._rx)

    def read(self, n=1):
        end = time.time() + 0.05
        while self.is_open and time.time() < end:
            with self._lock:
                if self._rx:
                    out = bytes(self._rx[:n])
                    del self._rx[:n]
                    return out
            time.sleep(0.005)
        return b""

    def write(self, data: bytes):
        for line in data.decode("utf-8", "replace").splitlines():
            m = parse_line(line, time.time())
            if m:
                with self._lock:
                    self._cmds.append(m)
        return len(data)

    def close(self):
        self.is_open = False
        if self.dps is not None:
            self.dps.mcu_current = 0.0

    # ------------------------------------------------------------ firmware
    def _say(self, *parts):
        with self._lock:
            self._rx += command(*parts).encode()

    def _log(self, text):
        with self._lock:
            self._rx += (text + "\n").encode()

    def _current(self, a):
        if self.dps is not None:
            self.dps.mcu_current = max(0.0, a * random.uniform(0.97, 1.03))

    def _powered(self) -> bool:
        return self.dps is None or (self.dps.s["output"] and self.dps.s["out_voltage"] > 2.6)

    def _wait(self, s, current=None, listen=True):
        """Busy-wait for ``s`` seconds; with ``listen`` a received command ends the wait and is returned.

        Without ``listen`` commands stay queued (UART buffer) for after the current stage.
        """
        end = time.time() + s
        while self.is_open and time.time() < end:
            if current is not None:
                self._current(current)
            if listen:
                with self._lock:
                    if self._cmds:
                        return self._cmds.pop(0)
            time.sleep(0.02)
        return None

    def _hello(self):
        self._say("HI", "DPS-demo sensor node", "fw=1.0-sim", f"stages={len(STAGES)}")
        for sid, name, desc, _, _ in STAGES:
            self._say("STAGE", sid, name, desc)

    def _boot(self, reason=1):
        self._current(BOOT_A)
        time.sleep(BOOT_S)
        self._say("BOOT", f"reason={reason}")
        self._log("sensor node ready")

    def _stage(self, sid, repeat_ms=0):
        st = next((x for x in STAGES if x[0] == sid), None)
        if st is None:
            self._say("ERR", f"unknown stage {sid}")
            return
        self._say("BEGIN", sid)
        n, t0 = 0, time.time()
        while True:
            self._wait(st[4] * random.uniform(0.95, 1.05), st[3], listen=False)
            n += 1
            if time.time() - t0 >= repeat_ms / 1000.0:
                break
        self._say("END", sid, f"n={n}")

    def _handle(self, m):
        if m.kind == "HELLO":
            self.command_mode = True
            self._hello()
        elif m.kind == "RUN" and m.args:
            ms = int(m.args[1]) if len(m.args) > 1 and m.args[1].isdigit() else 0
            self._stage(m.args[0], ms)
        elif m.kind == "IDLE":
            self._say("OK", "IDLE")
        elif m.kind == "CYCLE":
            self.command_mode = False
            self._say("OK", "CYCLE")
        elif m.kind == "SLEEP" and m.args:
            ms = int(m.args[0])
            self._say("SLEEP", ms)
            self._current(SLEEP_A)
            self._wait(ms / 1000.0, SLEEP_A)
            self._boot(reason=8)
        else:
            self._say("ERR", f"unknown command {m.kind}")

    def _run(self):
        was_powered = False
        while self.is_open:
            if not self._powered():
                was_powered = False
                time.sleep(0.05)
                continue
            if not was_powered:
                was_powered = True
                self._boot()
            if self.command_mode:
                m = self._wait(0.1, AWAKE_IDLE_A)
                if m:
                    self._handle(m)
                continue
            # normal duty cycle: every stage once, then deep sleep (commands are heard while awake)
            for sid, *_ in STAGES:
                self._stage(sid)
                m = self._wait(0.05, AWAKE_IDLE_A)
                if m:
                    self._handle(m)
                    break
            if self.command_mode or not self._powered():
                continue
            self._say("SLEEP", CYCLE_SLEEP_MS)
            self._wait(CYCLE_SLEEP_MS / 1000.0, SLEEP_A, listen=False)
            with self._lock:
                self._cmds.clear()           # deep sleep: the UART was powered down, input is lost
            if self._powered():
                self._boot(reason=8)
