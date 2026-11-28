"""Link to an instrumented microcontroller and per-stage energy accounting.

The MCU firmware describes itself over a UART, so the app needs no
knowledge of the firmware (see docs/mcu_protocol.md and examples/esp32_mcu_events).

    PC  → MCU   #DPS HELLO 1.3.0              greeting, switches the MCU to command mode
                #DPS EXEC <id> [args…]         run a command (or a stage) once
                #DPS RUN <stage> <ms> [args…]  run a stage repeatedly for <ms>, then END … n=<count>
                #DPS IDLE                      stay awake doing nothing (baseline)
                #DPS SLEEP <ms>                deep sleep
                #DPS CYCLE                     back to the firmware's normal duty cycle
    MCU → PC    #DPS HI "<device>" fw=<ver> stages=<n>
                #DPS STAGE <id> "<name>" "<description>" [args="<hint>"]
                #DPS CMD <id> diag|data|maint "<name>" "<description>" [args="<hint>"]
                #DPS BEGIN <id> [t=<mcu-ms>]  /  #DPS DATA <id> <key> <value> [<unit>]
                #DPS END <id> [t=<mcu-ms>] [n=<count>] [status=ok|warn|fail] [msg="<text>"]

Lines arriving in one USB packet share a PC time stamp, so the firmware may add
its own millisecond clock (t=) to BEGIN/END; durations are then taken from it.
                #DPS MARK "<name>" ["<description>"]   custom marker on the chart
                #DPS SLEEP <ms>  /  #DPS BOOT [reason=<n>]  /  #DPS OK <cmd>  /  #DPS ERR "<text>"

Every received line is time-stamped with the PC clock – the same clock that
stamps the DPS-150 samples – so events and current measurements line up.
"""
from __future__ import annotations

import shlex
import threading
import time
from dataclasses import dataclass, field

import numpy as np

PREFIX = "#DPS"
SHORT_EVENT_S = 0.25   # shorter than ~2–3 DPS samples (~90 ms apart): result is an estimate


# ----------------------------------------------------------------------------- protocol
@dataclass
class McuMessage:
    t: float
    kind: str
    args: list[str]
    kv: dict[str, str]
    raw: str


def parse_line(line: str, t: float) -> McuMessage | None:
    """Parse one protocol line; returns None for ordinary log output."""
    line = line.strip()
    if not line.startswith(PREFIX):
        return None
    try:
        tokens = shlex.split(line[len(PREFIX):].strip(), posix=True)
    except ValueError:            # unbalanced quotes – keep what we can
        tokens = line[len(PREFIX):].split()
    if not tokens:
        return None
    args, kv = [], {}
    for tok in tokens[1:]:
        if "=" in tok and not tok.startswith("="):
            k, v = tok.split("=", 1)
            kv[k.lower()] = v
        else:
            args.append(tok)
    return McuMessage(t, tokens[0].upper(), args, kv, line)


def command(*parts) -> str:
    out = []
    for p in parts:
        s = str(p)
        out.append(f'"{s}"' if (" " in s or not s) else s)
    return PREFIX + " " + " ".join(out) + "\n"


# ----------------------------------------------------------------------------- serial link
class McuLink:
    """Line-oriented serial link with a reader thread (pyserial or a simulated port)."""

    def __init__(self, on_line=None, on_error=None):
        self.on_line = on_line or (lambda t, line, msg: None)
        self.on_error = on_error or (lambda m: None)
        self._port = None
        self._running = False
        self._thread = None
        self._lock = threading.Lock()

    @property
    def connected(self) -> bool:
        return self._running

    def open(self, port: str | None = None, baud: int = 115200, transport=None):
        self.close()
        if transport is None:
            import serial
            transport = serial.Serial()
            transport.port, transport.baudrate, transport.timeout = port, baud, 0.05
            transport.dtr = False      # do not pulse EN / IO0 through an auto-reset circuit
            transport.rts = False
            transport.open()
        self._port = transport
        self._running = True
        self._thread = threading.Thread(target=self._reader, name="mcu-rx", daemon=True)
        self._thread.start()

    def close(self):
        self._running = False
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.0)
        if self._port is not None:
            try:
                self._port.close()
            except Exception:
                pass
        self._port = None

    def send(self, *parts):
        if not self._running:
            return
        data = command(*parts).encode()
        with self._lock:
            try:
                self._port.write(data)
            except Exception as e:  # pragma: no cover - hardware dependent
                self._running = False
                self.on_error(f"MCU write error: {e}")

    def _reader(self):
        buf = b""
        while self._running:
            try:
                chunk = self._port.read(getattr(self._port, "in_waiting", 0) or 1)
            except Exception as e:  # pragma: no cover - hardware dependent
                self._running = False
                self.on_error(f"MCU read error: {e}")
                return
            if not chunk:
                continue
            t = time.time()
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode("utf-8", "replace").rstrip("\r")
                if line:
                    self.on_line(t, line, parse_line(line, t))


# ----------------------------------------------------------------------------- event log
GROUPS = ("diag", "data", "maint")      # command groups announced with #DPS CMD
STATUSES = ("ok", "warn", "fail")


@dataclass
class Stage:
    id: str
    name: str = ""
    desc: str = ""
    args: str = ""      # parameters accepted when run on demand (EXEC <id> <args>)
    group: str = "stage"


@dataclass
class Command:
    """A command the firmware offers outside its duty cycle (#DPS CMD)."""
    id: str
    group: str          # diag | data | maint
    name: str = ""
    desc: str = ""
    args: str = ""      # free-form hint, e.g. "pin" or "interval_ms"


@dataclass
class Interval:
    stage: str
    t0: float
    t1: float
    n: int = 1           # executions inside the interval (RUN … repeats)


@dataclass
class DataPoint:
    t: float
    source: str          # stage / command id
    key: str
    value: object        # float when numeric, otherwise str
    unit: str = ""


@dataclass
class Mark:
    """A custom marker sent by the firmware (#DPS MARK)."""
    t: float
    name: str
    desc: str = ""


@dataclass
class Execution:
    """One run of a command or stage with its outcome (#DPS BEGIN … DATA … END status=…)."""
    id: str
    t0: float
    t1: float
    status: str = "ok"
    msg: str = ""
    data: list = field(default_factory=list)     # DataPoint
    args: str = ""
    measured: bool = True                         # False for synthetic results (e.g. a timeout)


def _ms(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _number(v: str):
    try:
        return float(v)
    except ValueError:
        return v


@dataclass
class EventLog:
    device: str = ""
    fw: str = ""
    stages: dict = field(default_factory=dict)        # id -> Stage (definition order kept)
    commands: dict = field(default_factory=dict)      # id -> Command
    intervals: list = field(default_factory=list)     # closed BEGIN/END pairs of the duty cycle
    sleeps: list = field(default_factory=list)        # (t0, t1) announced sleeps
    boots: list = field(default_factory=list)
    excluded: list = field(default_factory=list)       # (t0, t1) windows left out of the accounting
    command_since: float | None = None                 # command mode (HELLO..CYCLE) is not the duty cycle
    executions: list = field(default_factory=list)     # Execution – commands and on-demand stage runs
    data: list = field(default_factory=list)           # every DataPoint received
    last_data: dict = field(default_factory=dict)      # id -> {key: (value, unit)}
    marks: list = field(default_factory=list)          # Mark
    _open: dict = field(default_factory=dict)          # id -> (PC time, MCU ms | None) of BEGIN
    _open_data: dict = field(default_factory=dict)     # id -> [DataPoint] collected between BEGIN and END
    _exec_args: dict = field(default_factory=dict)     # id -> args of a pending EXEC

    def name_of(self, sid: str) -> str:
        obj = self.stages.get(sid) or self.commands.get(sid)
        return obj.name if obj and obj.name else sid

    def note_exec(self, sid: str, args: str):
        """Remember the arguments of a command the app just sent (shown with its result)."""
        self._exec_args[sid] = args

    def feed(self, m: McuMessage):
        """Apply a message. Returns a newly closed Interval (duty cycle, for live drawing),
        an Execution (command / on-demand run with its outcome) or None."""
        if m.kind == "HI":
            self.device = m.args[0] if m.args else self.device
            self.fw = m.kv.get("fw", self.fw)
            if self.command_since is None:
                self.command_since = m.t
        elif m.kind == "OK" and m.args and m.args[0].upper() == "CYCLE":
            if self.command_since is not None:
                self.excluded.append((self.command_since, m.t))
                self.command_since = None
        elif m.kind == "STAGE" and m.args:
            sid = m.args[0]
            self.stages[sid] = Stage(sid, m.args[1] if len(m.args) > 1 else sid, m.args[2] if len(m.args) > 2 else "",
                                     m.kv.get("args", ""))
        elif m.kind == "CMD" and len(m.args) >= 2:
            sid, group = m.args[0], m.args[1].lower()
            self.commands[sid] = Command(sid, group if group in GROUPS else "diag",
                                         m.args[2] if len(m.args) > 2 else sid,
                                         m.args[3] if len(m.args) > 3 else "", m.kv.get("args", ""))
        elif m.kind == "BEGIN" and m.args:
            sid = m.args[0]
            if sid not in self.commands:
                self.stages.setdefault(sid, Stage(sid, sid))
            self._open[sid] = (m.t, _ms(m.kv.get("t")))
            self._open_data[sid] = []
        elif m.kind == "DATA" and len(m.args) >= 3:
            sid, key = m.args[0], m.args[1]
            raw_v = m.args[2]
            quoted = f'"{raw_v}"' in m.raw                 # "1.1" in quotes stays text (a version, not a number)
            dp = DataPoint(m.t, sid, key, raw_v if quoted else _number(raw_v), m.args[3] if len(m.args) > 3 else "")
            self.data.append(dp)
            self.last_data.setdefault(sid, {})[key] = (dp.value, dp.unit)
            if sid in self._open_data:
                self._open_data[sid].append(dp)
        elif m.kind == "END" and m.args:
            sid = m.args[0]
            opened = self._open.pop(sid, None)
            points = self._open_data.pop(sid, [])
            if opened is None:
                return None
            t0, ms0 = opened
            ms1 = _ms(m.kv.get("t"))
            if ms0 is not None and ms1 is not None and ms1 >= ms0:
                t1 = t0 + (ms1 - ms0) / 1000.0           # exact duration from the MCU clock
            else:
                t1 = max(m.t, t0)                       # same USB packet -> zero length, still a result
            m = McuMessage(t1, m.kind, m.args, m.kv, m.raw)
            try:
                n = max(1, int(m.kv.get("n", 1)))
            except ValueError:
                n = 1
            status = m.kv.get("status", "ok").lower()
            status = status if status in STATUSES else "warn"
            msg = m.kv.get("msg", "")
            is_command = sid in self.commands
            if self.command_since is None and not is_command:
                iv = Interval(sid, t0, m.t, n)          # duty-cycle stage
                self.intervals.append(iv)
                if status != "ok" or msg:               # a stage that reports a problem is a result too
                    self.executions.append(Execution(sid, t0, m.t, status, msg, points))
                return iv
            if n == 1 or is_command:                    # RUN loops of the selective test are not results
                ex = Execution(sid, t0, m.t, status, msg, points, self._exec_args.pop(sid, ""))
                self.executions.append(ex)
                return ex
        elif m.kind == "MARK" and m.args:
            mk = Mark(m.t, m.args[0], m.args[1] if len(m.args) > 1 else m.kv.get("desc", ""))
            self.marks.append(mk)
            return mk
        elif m.kind == "SLEEP" and m.args:
            try:
                self.sleeps.append((m.t, m.t + float(m.args[0]) / 1000.0))
            except ValueError:
                pass
        elif m.kind == "BOOT":
            self.boots.append(m.t)
            self._open.clear()
            self._open_data.clear()
            if self.sleeps and self.sleeps[-1][1] > m.t:       # woke up early: trim the sleep
                self.sleeps[-1] = (self.sleeps[-1][0], m.t)
        return None

    def clear_measurements(self):
        self.intervals.clear()
        self.sleeps.clear()
        self.boots.clear()
        self.excluded.clear()
        self._open.clear()
        self._open_data.clear()
        if self.command_since is not None:      # a new session starts inside command mode
            self.command_since = time.time()

    def clear_results(self):
        self.executions.clear()
        self.data.clear()
        self.last_data.clear()


# ----------------------------------------------------------------------------- accounting
def charge(t: np.ndarray, i: np.ndarray, t0: float, t1: float) -> float:
    """Charge [A·s] between t0 and t1 from the current samples (linear interpolation at the edges)."""
    if len(t) < 2 or t1 <= t0:
        return 0.0
    inner = t[(t > t0) & (t < t1)]
    ts = np.concatenate(([t0], inner, [t1]))
    ys = np.interp(ts, t, i)
    return float(np.sum((ys[1:] + ys[:-1]) / 2 * np.diff(ts)))


@dataclass
class StageStat:
    id: str
    name: str
    desc: str
    runs: int = 0            # BEGIN/END intervals
    count: int = 0           # executions (sum of n)
    time_s: float = 0.0
    charge_as: float = 0.0
    short: bool = False      # typical interval too short for the ~11 Hz sampling

    @property
    def mean_current(self) -> float:
        return self.charge_as / self.time_s if self.time_s > 0 else 0.0

    @property
    def charge_per_exec(self) -> float:          # A·s
        return self.charge_as / self.count if self.count else 0.0

    @property
    def time_per_exec(self) -> float:
        return self.time_s / self.count if self.count else 0.0


@dataclass
class Summary:
    span_s: float = 0.0
    total_charge_as: float = 0.0
    stages: list = field(default_factory=list)   # StageStat
    sleep: StageStat | None = None
    other: StageStat | None = None

    @property
    def mean_current(self) -> float:
        return self.total_charge_as / self.span_s if self.span_s > 0 else 0.0


def summarize(log: EventLog, t: np.ndarray, i: np.ndarray, t_from: float | None = None) -> Summary:
    """Per-stage statistics over the samples (t, i) from ``t_from`` on."""
    s = Summary()
    if len(t) < 2:
        return s
    if t_from is not None:
        m = t >= t_from
        t, i = t[m], i[m]
        if len(t) < 2:
            return s
    a, b = float(t[0]), float(t[-1])
    s.span_s = b - a
    s.total_charge_as = charge(t, i, a, b)
    windows = list(log.excluded)
    if log.command_since is not None:
        windows.append((log.command_since, b))
    for x0, x1 in windows:                       # command mode / selective test – not the duty cycle
        x0, x1 = max(x0, a), min(x1, b)
        if x1 > x0:
            s.span_s -= x1 - x0
            s.total_charge_as -= charge(t, i, x0, x1)
    covered = np.zeros(len(t), dtype=bool)
    stats: dict[str, StageStat] = {sid: StageStat(sid, st.name, st.desc) for sid, st in log.stages.items()}
    short_votes: dict[str, list] = {}
    for iv in log.intervals:
        t0, t1 = max(iv.t0, a), min(iv.t1, b)
        if t1 < t0 or iv.t1 < a or iv.t0 > b:
            continue
        st = stats.setdefault(iv.stage, StageStat(iv.stage, iv.stage, ""))
        st.runs += 1
        st.count += iv.n
        st.time_s += t1 - t0
        st.charge_as += charge(t, i, t0, t1)
        short_votes.setdefault(iv.stage, []).append((t1 - t0) < SHORT_EVENT_S)
        covered |= (t >= t0) & (t <= t1)
    for sid, votes in short_votes.items():
        stats[sid].short = sum(votes) > len(votes) / 2
    s.stages = [st for st in stats.values()]
    sl = StageStat("_sleep", "sleep", "")
    for t0, t1 in log.sleeps:
        t0, t1 = max(t0, a), min(t1, b)
        if t1 > t0:
            sl.runs += 1
            sl.count += 1
            sl.time_s += t1 - t0
            sl.charge_as += charge(t, i, t0, t1)
            covered |= (t >= t0) & (t <= t1)
    s.sleep = sl if sl.runs else None
    used_t = sum(x.time_s for x in s.stages) + sl.time_s
    used_q = sum(x.charge_as for x in s.stages) + sl.charge_as
    other = StageStat("_other", "other", "")
    other.time_s = max(0.0, s.span_s - used_t)
    other.charge_as = max(0.0, s.total_charge_as - used_q)
    other.count = 1 if other.time_s > 0 else 0
    s.other = other if other.time_s > 0.05 else None
    return s


def battery_estimate(per_exec: list[tuple[float, float, float]], sleep_current_a: float,
                     other_charge_per_h_as: float, capacity_mah: float, usable: float):
    """Average current and runtime for a schedule.

    per_exec: [(charge_per_exec_As, time_per_exec_s, executions_per_hour)]
    The rest of every hour is spent asleep at ``sleep_current_a``; charge measured outside
    stages and sleep (boot, idle, …) is added as ``other_charge_per_h_as`` per hour.
    Returns (mean_current_A, life_hours, awake_fraction).
    """
    q = sum(c * f for c, _, f in per_exec) + other_charge_per_h_as
    busy = sum(d * f for _, d, f in per_exec)
    q += sleep_current_a * max(0.0, 3600.0 - busy)
    i_avg = q / 3600.0
    life = capacity_mah * usable / (i_avg * 1000.0) if i_avg > 1e-12 else float("inf")
    return i_avg, life, min(1.0, busy / 3600.0)
