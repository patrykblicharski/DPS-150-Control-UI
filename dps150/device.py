"""Threaded driver for the FNIRSI DPS-150 (no GUI dependencies)."""
from __future__ import annotations

import itertools
import threading
import time
from collections import OrderedDict
from typing import Callable

from . import protocol as P

UpdateCb = Callable[[dict], None]
FrameCb = Callable[[str, bytes], None]
ErrorCb = Callable[[str], None]

WRITE_GAP = 0.05      # both reference implementations wait 50 ms after every frame
POLL_INTERVAL = 0.1   # FW V1.2 pushes V/I/P only every ~600 ms; GET 0xC3 answers immediately
BYTE_MAX = 15         # brightness / volume are 4-bit on FW V1.2 (16 wraps to 0)


def list_ports() -> list[tuple[str, str]]:
    """[(device, description)] of available serial ports."""
    try:
        from serial.tools import list_ports as lp
    except ImportError:
        return []
    return [(p.device, p.description or p.device) for p in lp.comports()]


class DPS150:
    """Connection to one DPS-150.

    * a reader thread parses incoming frames and merges them into ``state``
    * a writer thread sends queued frames with a 50 ms gap; repeated writes to
      the same register are coalesced (only the newest value is sent), which
      keeps fast sweeps / knob-turning responsive
    * when the queue is idle the writer polls V/I/P (GET 0xC3) every
      ``poll_interval`` seconds – the device itself pushes it only every ~600 ms
    * FW V1.2 does not echo writes and does not clamp set points, so writes are
      clamped here and applied to ``state`` immediately, then confirmed by a
      full state dump
    """

    def __init__(self, on_update: UpdateCb | None = None, on_frame: FrameCb | None = None,
                 on_error: ErrorCb | None = None):
        self.on_update = on_update or (lambda d: None)
        self.on_frame = on_frame
        self.on_error = on_error or (lambda m: None)
        self.state: dict = {}
        self.sample_seq = 0           # increments on every V/I/P telemetry frame
        self._port = None
        self._parser = P.FrameParser()
        self._pending: OrderedDict = OrderedDict()
        self._cv = threading.Condition()
        self._uid = itertools.count()
        self._running = False
        self._threads: list[threading.Thread] = []
        self.poll_interval = POLL_INTERVAL   # 0 disables active polling
        self._dump_at = 0.0                  # time of the next deferred state dump (0 = none)

    # ------------------------------------------------------------------ connection
    @property
    def connected(self) -> bool:
        return self._running

    def open(self, port: str | None = None, transport=None, metering: bool = True):
        if self._running:
            self.close()
        if transport is None:
            import serial
            transport = serial.Serial(port, 115200, bytesize=8, parity="N", stopbits=1,
                                      timeout=0.1, write_timeout=1.0)
            try:
                transport.dtr = True
                transport.rts = True
            except Exception:
                pass
        self._port = transport
        self._parser = P.FrameParser()
        self.state = {}
        self._pending.clear()
        self._running = True
        self._threads = [threading.Thread(target=self._reader, name="dps-rx", daemon=True),
                         threading.Thread(target=self._writer, name="dps-tx", daemon=True)]
        for t in self._threads:
            t.start()
        # init sequence (same as the official software / dps-150.js)
        self.send(P.frame_session(True))
        self.send(P.frame_baud(115200))
        for reg in (P.MODEL_NAME, P.HARDWARE_VERSION, P.FIRMWARE_VERSION):
            self.send(P.frame_get(reg))
        self.set_metering(metering)
        self.request_all()

    def close(self, send_disconnect: bool = True):
        if not self._running:
            return
        if send_disconnect:
            self.send(P.frame_session(False))
            deadline = time.time() + 1.0
            while self._pending and time.time() < deadline:
                time.sleep(0.02)
            time.sleep(WRITE_GAP)
        self._running = False
        with self._cv:
            self._cv.notify_all()
        for t in self._threads:
            if t is not threading.current_thread():
                t.join(timeout=1.0)
        try:
            self._port.close()
        except Exception:
            pass
        self._port = None

    # ------------------------------------------------------------------ io threads
    def send(self, frame: bytes, key=None):
        if not self._running:
            return
        with self._cv:
            if key is None:
                key = ("uniq", next(self._uid))
            self._pending[key] = frame        # same key → value replaced, position kept
            self._cv.notify()

    def _writer(self):
        next_poll = time.time()
        while self._running:
            with self._cv:
                frame = None
                while self._running and not self._pending:
                    now = time.time()
                    if self._dump_at and now >= self._dump_at:
                        # deferred confirmation of recent writes (see _schedule_dump)
                        frame, self._dump_at = P.frame_get(P.ALL), 0.0
                        break
                    if self.poll_interval and now >= next_poll:
                        frame = P.frame_get(P.OUTPUT_VIP)
                        next_poll = now + self.poll_interval
                        break
                    due = [t for t in (next_poll if self.poll_interval else 0, self._dump_at) if t]
                    self._cv.wait(min(0.2, max(0.005, min(due) - now)) if due else 0.2)
                if not self._running:
                    return
                if frame is None:
                    _, frame = self._pending.popitem(last=False)
            try:
                self._port.write(frame)
                if self.on_frame:
                    self.on_frame("TX", frame)
            except Exception as e:  # pragma: no cover - hardware dependent
                self._fail(f"Write error: {e}")
                return
            time.sleep(WRITE_GAP)

    def _reader(self):
        while self._running:
            try:
                n = getattr(self._port, "in_waiting", 0) or 1
                chunk = self._port.read(n)
            except Exception as e:  # pragma: no cover - hardware dependent
                self._fail(f"Read error: {e}")
                return
            if not chunk:
                continue
            for fr in self._parser.feed(chunk):
                if self.on_frame:
                    self.on_frame("RX", fr.raw)
                upd = P.decode(fr.reg, fr.data)
                if not upd:
                    continue
                if fr.reg == P.OUTPUT_VIP:
                    self.sample_seq += 1
                    upd["_sample"] = True
                self.state.update(upd)
                self.on_update(upd)

    def _fail(self, msg: str):
        if not self._running:
            return
        self._running = False
        try:
            self._port.close()
        except Exception:
            pass
        self.on_error(msg)

    # ------------------------------------------------------------------ high level API
    def request_all(self):
        """Queue a full state dump; it always moves behind the writes queued so far."""
        if not self._running:
            return
        with self._cv:
            key = ("get", P.ALL)
            self._pending.pop(key, None)
            self._pending[key] = P.frame_get(P.ALL)
            self._cv.notify()

    def _schedule_dump(self, delay: float = 0.4):
        """Confirm writes with one full dump once the values stop changing.

        Requesting a dump after every write would flood the link during sweeps.
        """
        with self._cv:
            self._dump_at = time.time() + delay
            self._cv.notify()

    def _apply_local(self, reg: int, data: bytes):
        """Writes are not echoed by the device – reflect them in ``state`` at once."""
        upd = P.decode(reg, data)
        if upd:
            self.state.update(upd)
            self.on_update(upd)

    def set_float(self, reg: int, value: float):
        frame = P.frame_set_float(reg, max(0.0, float(value)))
        self.send(frame, key=("set", reg))
        self._apply_local(reg, frame[4:-1])
        self._schedule_dump()

    def set_byte(self, reg: int, value: int):
        frame = P.frame_set_byte(reg, value)
        self.send(frame, key=("set", reg))
        self._apply_local(reg, frame[4:-1])

    @property
    def v_limit(self) -> float:
        return self.state.get("max_voltage") or 30.0

    @property
    def i_limit(self) -> float:
        return self.state.get("max_current") or 5.1

    def set_voltage(self, v: float):
        # the device accepts any value (even 99 V) – clamp to what it can deliver
        self.set_float(P.VOLTAGE_SET, min(v, self.v_limit))

    def set_current(self, i: float):
        self.set_float(P.CURRENT_SET, min(i, self.i_limit))

    def set_output(self, on: bool):
        # not coalesced: ON/OFF order is significant
        frame = P.frame_set_byte(P.OUTPUT_ENABLE, 1 if on else 0)
        self.send(frame)
        self._apply_local(P.OUTPUT_ENABLE, frame[4:-1])

    def emergency_off(self):
        """Drop every queued write and switch the output off first."""
        if not self._running:
            return
        with self._cv:
            self._pending.clear()
            self._pending[("uniq", next(self._uid))] = P.frame_set_byte(P.OUTPUT_ENABLE, 0)
            self._cv.notify()
        self._apply_local(P.OUTPUT_ENABLE, b"\x00")

    def set_metering(self, on: bool):
        self.set_byte(P.METERING, 1 if on else 0)

    def set_protection(self, name: str, value: float):
        self.set_float(P.PROTECTION_REGS[name], value)
        self._schedule_dump()

    def set_brightness(self, v: int):
        self.set_byte(P.BRIGHTNESS, max(0, min(BYTE_MAX, int(v))))
        self._schedule_dump()

    def set_volume(self, v: int):
        self.set_byte(P.VOLUME, max(0, min(BYTE_MAX, int(v))))
        self._schedule_dump()

    def store_preset(self, n: int, v: float, i: float):
        rv, ri = P.preset_regs(n)
        self.set_float(rv, min(v, self.v_limit))
        self.set_float(ri, min(i, self.i_limit))

    def recall_preset(self, n: int):
        v = self.state.get(f"m{n}_v")
        i = self.state.get(f"m{n}_i")
        if v is None or i is None:
            return
        self.set_voltage(v)
        self.set_current(i)
        self._schedule_dump()

    def wait_samples(self, n: int = 1, timeout: float = 3.0) -> bool:
        """Block until n new V/I/P telemetry frames arrived."""
        target = self.sample_seq + n
        end = time.time() + timeout
        while self.sample_seq < target:
            if time.time() > end or not self._running:
                return False
            time.sleep(0.01)
        return True
