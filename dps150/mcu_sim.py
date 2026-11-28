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

# id, name, description, current [A], duration [s], args hint
STAGES = [
    ("cpu", "CPU compute", "Busy loop at 240 MHz (default 800 ms)", 0.048, 0.8, "ms"),
    ("bme280", "BME280 read", "Temperature / humidity / pressure over I2C (oversampling 1–16)", 0.031, 0.12, "oversampling"),
    ("led", "Status LED", "LED on GPIO2 (default 400 ms)", 0.036, 0.4, "ms"),
    ("wifi_tx", "Wi-Fi transmit", "Connect and send one packet of N bytes (default 64)", 0.125, 1.2, "bytes"),
]
# id, group, name, description, args hint, current [A], duration [s]
COMMANDS = [
    ("i2c_probe", "diag", "I2C bus probe", "Scan the bus and list responding devices", "", 0.032, 0.05),
    ("bme280_id", "diag", "BME280 identity", "Read the chip ID register (expected 0x60)", "", 0.030, 0.02),
    ("flash_check", "diag", "Configuration CRC", "Verify the CRC of the configuration sector", "", 0.040, 0.15),
    ("radio_check", "diag", "Radio self-test", "Wi-Fi TX test and RSSI of the access point", "", 0.120, 0.9),
    ("battery_check", "diag", "Battery voltage", "Measure VBAT and compare with the 3.3 V cut-off", "", 0.029, 0.05),
    ("env", "data", "Environment", "Temperature, humidity and pressure (BME280)", "", 0.031, 0.12),
    ("adc", "data", "ADC read", "Read an ADC1 pin (32–39) in mV", "pin", 0.028, 0.02),
    ("stats", "data", "Counters", "Boot count, uptime and packets sent", "", 0.027, 0.01),
    ("get_info", "maint", "Device info", "Firmware version, build date and MAC address", "", 0.027, 0.01),
    ("reset_counters", "maint", "Reset counters", "Clear the boot and packet counters", "", 0.030, 0.03),
    ("mark", "maint", "Send marker", "Put a marker with the given text on the chart", "text", 0.027, 0.01),
    ("reboot", "maint", "Reboot", "Restart the microcontroller", "", 0.027, 0.05),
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
        self.boots = 1
        self.packets = 0
        self.t_start = time.time()
        self._env = [22.8, 45.0, 1012.6]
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
        if parts and parts[0] in ("BEGIN", "END"):
            parts = (*parts[:2], f"t={int((time.time() - self.t_start) * 1000)}", *parts[2:])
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
        for sid, name, desc, _, _, args in STAGES:
            self._say("STAGE", sid, name, desc, f"args={args}")
        for cid, group, name, desc, args, _, _ in COMMANDS:
            self._say("CMD", cid, group, name, desc, f'args={args}' if args else "args=")

    def _boot(self, reason=1):
        self._current(BOOT_A)
        time.sleep(BOOT_S)
        self._say("BOOT", f"reason={reason}")
        self._log("sensor node ready")

    def _stage(self, sid, repeat_ms=0, args=()):
        st = next((x for x in STAGES if x[0] == sid), None)
        if st is None:
            self._say("ERR", f"unknown stage {sid}")
            return
        dur = st[4]
        arg = args[0] if args and args[0].replace(".", "", 1).isdigit() else None
        if arg is not None:                     # parameters change how long / how hard the stage works
            v = float(arg)
            if sid in ("cpu", "led"):
                dur = v / 1000.0
            elif sid == "bme280":
                dur = st[4] * max(1.0, min(16.0, v)) / 2
            elif sid == "wifi_tx":
                dur = st[4] + v / 20000.0
        self._say("BEGIN", sid)
        n, t0 = 0, time.time()
        while True:
            self._wait(dur * random.uniform(0.95, 1.05), st[3], listen=False)
            n += 1
            if time.time() - t0 >= repeat_ms / 1000.0:
                break
        if sid == "bme280" and n == 1:
            self._env_data(sid)
        if sid == "wifi_tx":
            self.packets += n
            if n == 1 and self.packets % 5 == 0:
                self._say("MARK", f"batch {self.packets // 5}", f"{self.packets} packets sent so far")
        self._say("END", sid, f"n={n}")

    def _env_data(self, sid):
        self._env = [self._env[0] + random.gauss(0, 0.05), self._env[1] + random.gauss(0, 0.2),
                     self._env[2] + random.gauss(0, 0.1)]
        self._say("DATA", sid, "temp", f"{self._env[0]:.2f}", "°C")
        self._say("DATA", sid, "humidity", f"{self._env[1]:.1f}", "%")
        self._say("DATA", sid, "pressure", f"{self._env[2]:.1f}", "hPa")

    def _command(self, cid, args):
        c = next((x for x in COMMANDS if x[0] == cid), None)
        if c is None:
            if any(x[0] == cid for x in STAGES):
                return self._stage(cid, 0, args)
            return self._say("ERR", f"unknown command {cid}")
        self._say("BEGIN", cid)
        self._wait(c[6] * random.uniform(0.9, 1.1), c[5], listen=False)
        status, msg = "ok", ""
        if cid == "i2c_probe":
            self._say("DATA", cid, "devices", 2)
            self._say("DATA", cid, "addresses", "0x3C,0x76")
            msg = "2 devices"
        elif cid == "bme280_id":
            self._say("DATA", cid, "chip_id", "0x60")
        elif cid == "flash_check":
            self._say("DATA", cid, "crc", "0x5A3C")
            msg = "CRC valid"
        elif cid == "radio_check":
            rssi = random.randint(-86, -78)
            self._say("DATA", cid, "rssi", rssi, "dBm")
            self._say("DATA", cid, "tx_power", 19.5, "dBm")
            self._say("DATA", cid, "connected", "true" if rssi > -84 else "false")
            status, msg = ("warn", f"weak signal {rssi} dBm") if rssi < -80 else ("ok", "")
        elif cid == "battery_check":
            self._say("DATA", cid, "vbat", f"{3.92 + random.gauss(0, 0.01):.3f}", "V")
        elif cid == "env":
            self._env_data(cid)
        elif cid == "adc":
            pin = args[0] if args else "34"
            if not pin.isdigit() or not 32 <= int(pin) <= 39:
                status, msg = "fail", "pin must be 32..39"
            else:
                self._say("DATA", cid, f"gpio{pin}", int(1650 + random.gauss(0, 8)), "mV")
        elif cid == "stats":
            self._say("DATA", cid, "boots", self.boots)
            self._say("DATA", cid, "uptime", int(time.time() - self.t_start), "s")
            self._say("DATA", cid, "packets", self.packets)
        elif cid == "get_info":
            self._say("DATA", cid, "fw", "1.0-sim")
            self._say("DATA", cid, "build", "2026-11-28")
            self._say("DATA", cid, "mac", "24:6F:28:AA:B1:07")
        elif cid == "reset_counters":
            self.boots = self.packets = 0
            msg = "counters cleared"
            self._say("MARK", "counters reset", "boot and packet counters cleared")
        elif cid == "mark":
            self._say("MARK", " ".join(args) or "manual", "sent from the service tab")
        self._say("END", cid, f"status={status}", f"msg={msg}" if msg else "msg=")
        if cid == "reboot":
            self._current(0.0)
            time.sleep(0.3)
            self.boots += 1
            self._boot(reason=3)

    def _handle(self, m):
        if m.kind == "HELLO":
            self.command_mode = True
            self._hello()
        elif m.kind == "EXEC" and m.args:
            self._command(m.args[0], m.args[1:])
        elif m.kind == "RUN" and m.args:
            ms = int(m.args[1]) if len(m.args) > 1 and m.args[1].isdigit() else 0
            self._stage(m.args[0], ms, m.args[2:])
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
                self.boots += 1
                self._boot(reason=8)
