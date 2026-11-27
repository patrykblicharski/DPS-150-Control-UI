"""FNIRSI DPS-150 serial protocol (reverse engineered).

Based on:
  * https://github.com/cho45/fnirsi-dps-150  (dps-150.js, docs/FNIRSI_DPS-150_Protocol.md)
  * https://github.com/svenk123/dps150tool   (dps150tool.c)

Frame layout (little endian, float32 = IEEE-754):

    TX:  F1 <CMD> <REG> <LEN> <DATA...> <CHK>
    RX:  F0 <CMD> <REG> <LEN> <DATA...> <CHK>
    CHK = (REG + LEN + sum(DATA)) & 0xFF        (header and CMD not included)
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

# --- headers / commands -----------------------------------------------------
HEADER_IN = 0xF0
HEADER_OUT = 0xF1

CMD_GET = 0xA1
CMD_BAUD = 0xB0
CMD_SET = 0xB1
CMD_SESSION = 0xC1
KNOWN_CMDS = {CMD_GET, CMD_BAUD, CMD_SET, CMD_SESSION}

# --- registers ---------------------------------------------------------------
INPUT_VOLTAGE = 0xC0      # f32, telemetry
VOLTAGE_SET = 0xC1        # f32
CURRENT_SET = 0xC2        # f32
OUTPUT_VIP = 0xC3         # 3 x f32: measured V, I, P (telemetry)
TEMPERATURE = 0xC4        # f32, telemetry
PRESET_BASE = 0xC5        # M1 V=C5, M1 I=C6 ... M6 V=CF, M6 I=D0
OVP = 0xD1                # f32 [V]
OCP = 0xD2                # f32 [A]
OPP = 0xD3                # f32 [W]
OTP = 0xD4                # f32 [°C]
LVP = 0xD5                # f32 [V]
BRIGHTNESS = 0xD6         # u8
VOLUME = 0xD7             # u8
METERING = 0xD8           # u8 (1 = Ah/Wh metering on)
CAPACITY = 0xD9           # f32 [Ah]
ENERGY = 0xDA             # f32 [Wh]
OUTPUT_ENABLE = 0xDB      # u8 (0 = STOP, 1 = RUN)
PROTECTION = 0xDC         # u8 index into PROTECTION_STATES
MODE = 0xDD               # u8 (0 = CC, 1 = CV)
MODEL_NAME = 0xDE         # ascii
HARDWARE_VERSION = 0xDF   # ascii
FIRMWARE_VERSION = 0xE0   # ascii
UNKNOWN_E1 = 0xE1
MAX_VOLTAGE = 0xE2        # f32 upper limit (≈ Vin - 0.2 V)
MAX_CURRENT = 0xE3        # f32 upper limit (≈ 5.1 A)
ALL = 0xFF                # full state dump (139 bytes)

BAUD_RATES = [9600, 19200, 38400, 57600, 115200]
PROTECTION_STATES = ["OK", "OVP", "OCP", "OPP", "OTP", "LVP", "REP"]

PROTECTION_REGS = {"ovp": OVP, "ocp": OCP, "opp": OPP, "otp": OTP, "lvp": LVP}

DUMP_LEN = 139


def preset_regs(n: int) -> tuple[int, int]:
    """Return (voltage_reg, current_reg) of preset M<n> (1..6)."""
    if not 1 <= n <= 6:
        raise ValueError("preset must be 1..6")
    v = PRESET_BASE + 2 * (n - 1)
    return v, v + 1


# --- frame building ----------------------------------------------------------
def checksum(reg: int, data: bytes) -> int:
    return (reg + len(data) + sum(data)) & 0xFF


def build_frame(cmd: int, reg: int, data: bytes | bytearray | list[int] = b"\x00",
                header: int = HEADER_OUT) -> bytes:
    data = bytes(data)
    return bytes([header, cmd, reg, len(data)]) + data + bytes([checksum(reg, data)])


def frame_set_float(reg: int, value: float) -> bytes:
    return build_frame(CMD_SET, reg, struct.pack("<f", float(value)))


def frame_set_byte(reg: int, value: int) -> bytes:
    return build_frame(CMD_SET, reg, bytes([int(value) & 0xFF]))


def frame_get(reg: int) -> bytes:
    return build_frame(CMD_GET, reg, b"\x00")


def frame_session(enable: bool) -> bytes:
    return build_frame(CMD_SESSION, 0, bytes([1 if enable else 0]))


def frame_baud(baud: int = 115200) -> bytes:
    return build_frame(CMD_BAUD, 0, bytes([BAUD_RATES.index(baud) + 1]))


# --- frame parsing -----------------------------------------------------------
@dataclass(frozen=True)
class Frame:
    header: int
    cmd: int
    reg: int
    data: bytes

    @property
    def raw(self) -> bytes:
        return build_frame(self.cmd, self.reg, self.data, self.header)


class FrameParser:
    """Incremental parser that resynchronises on garbage / checksum errors."""

    def __init__(self, header: int = HEADER_IN):
        self.header = header
        self.buf = bytearray()
        self.errors = 0

    def feed(self, chunk: bytes) -> list[Frame]:
        self.buf += chunk
        out: list[Frame] = []
        buf = self.buf
        while True:
            idx = buf.find(self.header)
            if idx < 0:
                buf.clear()
                break
            if idx:
                del buf[:idx]
            if len(buf) < 4:
                break
            cmd, reg, length = buf[1], buf[2], buf[3]
            if cmd not in KNOWN_CMDS:
                del buf[0]
                self.errors += 1
                continue
            total = 5 + length
            if len(buf) < total:
                break
            data = bytes(buf[4:4 + length])
            if checksum(reg, data) == buf[4 + length]:
                out.append(Frame(buf[0], cmd, reg, data))
                del buf[:total]
            else:
                self.errors += 1
                del buf[0]
        return out


# --- payload decoding ---------------------------------------------------------
def _f32(data: bytes, off: int = 0) -> float:
    return struct.unpack_from("<f", data, off)[0]


def _ascii(data: bytes) -> str:
    return "".join(chr(b) for b in data if 0x20 <= b <= 0x7E).strip()


_FLOAT_REGS = {
    INPUT_VOLTAGE: "input_voltage",
    VOLTAGE_SET: "set_voltage",
    CURRENT_SET: "set_current",
    TEMPERATURE: "temperature",
    OVP: "ovp", OCP: "ocp", OPP: "opp", OTP: "otp", LVP: "lvp",
    CAPACITY: "capacity",
    ENERGY: "energy",
    MAX_VOLTAGE: "max_voltage",
    MAX_CURRENT: "max_current",
}
for _n in range(1, 7):
    _v, _i = preset_regs(_n)
    _FLOAT_REGS[_v] = f"m{_n}_v"
    _FLOAT_REGS[_i] = f"m{_n}_i"


def decode(reg: int, data: bytes) -> dict:
    """Decode one register payload into a flat state dict."""
    if reg == OUTPUT_VIP and len(data) >= 12:
        v, i, p = struct.unpack_from("<fff", data, 0)
        return {"out_voltage": v, "out_current": i, "out_power": p}
    if reg in _FLOAT_REGS and len(data) >= 4:
        return {_FLOAT_REGS[reg]: _f32(data)}
    if not data:
        return {}
    if reg == OUTPUT_ENABLE:
        return {"output": data[0] == 1}
    if reg == PROTECTION:
        return {"protection": PROTECTION_STATES[data[0]] if data[0] < len(PROTECTION_STATES) else f"?{data[0]}"}
    if reg == MODE:
        return {"mode": "CV" if data[0] == 1 else "CC"}
    if reg == BRIGHTNESS:
        return {"brightness": data[0]}
    if reg == VOLUME:
        return {"volume": data[0]}
    if reg == METERING:
        return {"metering": data[0] == 1}
    if reg == MODEL_NAME:
        return {"model": _ascii(data)}
    if reg == HARDWARE_VERSION:
        return {"hw_version": _ascii(data)}
    if reg == FIRMWARE_VERSION:
        return {"fw_version": _ascii(data)}
    if reg == ALL:
        return decode_dump(data)
    return {}


def decode_dump(d: bytes) -> dict:
    """Decode the 139-byte full state dump (register 0xFF)."""
    if len(d) < 119:
        return {}
    s: dict = {
        "input_voltage": _f32(d, 0),
        "set_voltage": _f32(d, 4),
        "set_current": _f32(d, 8),
        "out_voltage": _f32(d, 12),
        "out_current": _f32(d, 16),
        "out_power": _f32(d, 20),
        "temperature": _f32(d, 24),
    }
    for n in range(1, 7):
        off = 28 + (n - 1) * 8
        s[f"m{n}_v"] = _f32(d, off)
        s[f"m{n}_i"] = _f32(d, off + 4)
    s.update({
        "ovp": _f32(d, 76), "ocp": _f32(d, 80), "opp": _f32(d, 84),
        "otp": _f32(d, 88), "lvp": _f32(d, 92),
        "brightness": d[96], "volume": d[97],
        "metering": d[98] == 1,
        "capacity": _f32(d, 99), "energy": _f32(d, 103),
        "output": d[107] == 1,
        "protection": PROTECTION_STATES[d[108]] if d[108] < len(PROTECTION_STATES) else f"?{d[108]}",
        "mode": "CV" if d[109] == 1 else "CC",
        "max_voltage": _f32(d, 111),
        "max_current": _f32(d, 115),
    })
    return s


def encode_dump(s: dict) -> bytes:
    """Inverse of decode_dump (used by the simulator and tests)."""
    d = bytearray(DUMP_LEN)

    def pf(off, val):
        struct.pack_into("<f", d, off, float(val))

    pf(0, s.get("input_voltage", 0)); pf(4, s.get("set_voltage", 0)); pf(8, s.get("set_current", 0))
    pf(12, s.get("out_voltage", 0)); pf(16, s.get("out_current", 0)); pf(20, s.get("out_power", 0))
    pf(24, s.get("temperature", 0))
    for n in range(1, 7):
        off = 28 + (n - 1) * 8
        pf(off, s.get(f"m{n}_v", 0)); pf(off + 4, s.get(f"m{n}_i", 0))
    for off, key in ((76, "ovp"), (80, "ocp"), (84, "opp"), (88, "otp"), (92, "lvp")):
        pf(off, s.get(key, 0))
    d[96] = int(s.get("brightness", 0)); d[97] = int(s.get("volume", 0))
    d[98] = 1 if s.get("metering") else 0
    pf(99, s.get("capacity", 0)); pf(103, s.get("energy", 0))
    d[107] = 1 if s.get("output") else 0
    prot = s.get("protection", "OK")
    d[108] = PROTECTION_STATES.index(prot) if prot in PROTECTION_STATES else 0
    d[109] = 1 if s.get("mode", "CV") == "CV" else 0
    pf(111, s.get("max_voltage", 0)); pf(115, s.get("max_current", 0))
    return bytes(d)


def hexdump(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)
