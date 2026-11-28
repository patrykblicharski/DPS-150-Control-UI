<div align="center">

<img src="assets/icon.png" width="96" alt="DPS-150 Control icon">

# DPS-150 Control

**A modern desktop control & measurement suite for the FNIRSI DPS-150 programmable power supply.**

[![CI / Build](https://github.com/patrykblicharski/DPS-150-Control-UI/actions/workflows/build.yml/badge.svg)](https://github.com/patrykblicharski/DPS-150-Control-UI/actions/workflows/build.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey)
![UI](https://img.shields.io/badge/UI-English%20%7C%20Polski-5b8cff)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<img src="docs/screenshots/01_chart.png" alt="Main window" width="900">

</div>

---

## Contents

- [Highlights](#highlights)
- [Installation](#installation)
- [Feature tour](#feature-tour)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Command-line options](#command-line-options)
- [Building the Windows executable](#building-the-windows-executable)
- [Development](#development)
- [Protocol notes](#protocol-notes)
- [Safety](#safety)
- [Credits](#credits)
- [License](#license)

## Highlights

- **Instrument-style dashboard** – large, glowing U / I / P readouts that scale with the window, CV/CC and protection status, input voltage, temperature, Ah/Wh counters.
- **Fast, safe control** – mouse-wheel set points with selectable step, debounced writes, output toggle, and an **Esc panic button** that jumps the command queue to switch the output off.
- **Live chart** with time windows, pause/zoom, crosshair readout, statistics, **markers**, real-time **CSV recording**, CSV/PNG export and a fold-out **console preview** (MCU log or supply frames).
- **Automation**: step sequencer with ramp/sine/square generator, **I-V curve tracer**, **battery emulator**, **power profiler with battery-life estimate**, **smoke test** for new boards and a **CC/CV battery charger**.
- **Analysis** – overlay several recordings, time-weighted histograms and per-recording statistics.
- **MCU service tool** – connect a microcontroller's UART: the firmware describes its own work stages and its diagnostic, measurement and service commands; the app runs them with arguments, collects the returned data and statuses (OK / WARN / FAIL), shows what every stage and command costs in energy and estimates battery life.
- **Device profiles**, memories M1–M6, protections (OVP/OCP/OPP/OTP/LVP), display brightness & beeper volume.
- **Mini mode** – a small always-on-top readout window, plus a system-tray icon with notifications.
- **Bilingual UI (English / Polski)** with an explanatory tooltip (ⓘ) on every setting.
- **Responsive layout** – wide, compact (two columns above the chart) and narrow (stacked readouts) modes.
- **Built-in simulator** speaking the real binary protocol – try everything without hardware (`--demo`).

## Installation

### Windows – ready-made executable

Download **`DPS150-Control.exe`** from the [latest release](https://github.com/patrykblicharski/DPS-150-Control-UI/releases/latest)
(or from the artifacts of the newest [CI run](https://github.com/patrykblicharski/DPS-150-Control-UI/actions/workflows/build.yml)) and run it.
No Python installation is required. The DPS-150 uses the standard Windows USB CDC driver and appears as a `COM` port.

### Windows – from source

Requires [Python 3.10+](https://www.python.org/downloads/).

```powershell
git clone https://github.com/patrykblicharski/DPS-150-Control-UI.git
cd DPS-150-Control-UI
.\run.bat            # first run creates .venv and installs dependencies
.\run.bat --demo     # start with the simulator
```

### Linux

```bash
git clone https://github.com/patrykblicharski/DPS-150-Control-UI.git
cd DPS-150-Control-UI
chmod +x start.sh
./start.sh           # first run creates .venv and installs dependencies
```

The supply shows up as `/dev/ttyACM0`. To open it without root, add your user to the serial group and log in again:

```bash
sudo usermod -aG dialout $USER      # Debian / Ubuntu  (Arch: uucp)
```

On minimal systems Qt may need `libxcb-cursor0` (`sudo apt install libxcb-cursor0`).

## Feature tour

| | |
|---|---|
| <img src="docs/screenshots/05_battery_emulator.png" width="420"> | **Battery emulator** – the supply behaves like a discharging Li-ion, LiFePO4, NiMH, alkaline or lead-acid pack: output voltage follows the chemistry's OCV curve as charge is drawn, and sags with the internal resistance under load. Time acceleration (up to 3600×) and a BMS-style cut-off at 0 % let you test low-battery handling of your device in minutes. |
| <img src="docs/screenshots/06_profiler.png" width="420"> | **Power profiler** – record a few duty cycles (wake → measure → transmit → sleep). The profiler splits active/idle phases (automatic or draggable threshold), reports average/peak current, duty cycle, period and charge per cycle, and estimates battery life. Because the DPS-150 resolves ~1 mA, µA sleep currents can be entered manually. |
| <img src="docs/screenshots/07_smoke_test.png" width="420"> | **Smoke test** – safe first power-up of a freshly assembled board. The voltage ramps from 0 V while every step is checked against an abort current, a minimum load resistance (short detection) and CC limiting. Any violation switches the output off immediately; a pass/fail verdict with the expected current window is reported. An optional fast power cycle after a pass restarts MCUs that stay in reset after a slow supply ramp (observed on an ESP32 DevKit). |
| <img src="docs/screenshots/08_charger.png" width="420"> | **CC/CV charger** – profiles for Li-ion, LiFePO4, NiMH (−ΔV detection) and lead-acid (absorption + float), pre-charge of deeply discharged cells, termination current, safety timer, confirmation dialog and live V/I/mAh/Wh tracking. |
| <img src="docs/screenshots/02_analysis.png" width="420"> | **Analysis** – overlay CSV recordings or snapshots of the live session on a relative time axis, compare time-weighted histograms (e.g. idle vs. peak current) and statistics (mean, min, max, mAh, mWh). Markers are carried over. |
| <img src="docs/screenshots/09_settings.png" width="420"> | **Settings** – protections, brightness/volume, device info, language switch and simulator load model (resistor, MCU-like pulses, Li-ion cell for charging). |

Also included:

- **Sequencer** – table of (U, I, time, output) steps with a generator for voltage/current ramps, sine and square waves; loops, JSON save/load.
- **I-V curve** – CV or CC sweep with settling time, averaging, stop condition, overlaid runs, log scale and CSV export (U, I, R, P).
- **Console** – decoded TX/RX frame log and a raw hex frame sender (checksum appended automatically).
- **MCU events** – see [below](#mcu-events-diagnostics-data-and-energy-per-firmware-stage).
- **Device profiles** – named sets of V, I, OVP and OCP (e.g. *ESP32 / 3.3 V*), applied with one click; a confirmation appears if a profile would raise the voltage while the output is on.

<details>
<summary>Polish UI</summary>

<img src="docs/screenshots/01_chart_pl.png" width="900" alt="Polish UI">

</details>

## Keyboard shortcuts

| Key | Action |
|---|---|
| `Ctrl+Space` | Toggle output |
| `Esc` | Switch output off immediately and stop any automation |
| `Ctrl+1` … `Ctrl+6` | Recall memory M1–M6 |
| `Ctrl+M` | Insert a marker on the chart |
| `Ctrl+R` | Start/stop CSV recording |
| `Ctrl+P` | Pause/resume the chart |
| `F5` | Read the full device state |

## Command-line options

| Option | Description |
|---|---|
| `--demo` | Connect to the built-in simulator on start |
| `--lang en` / `--lang pl` | Force the UI language (otherwise the saved choice or the system locale is used) |
| `--selftest` | Start headless in demo mode, verify telemetry and exit with code 0/1 (used by CI) |

## Building the Windows executable

```powershell
python -m pip install -r requirements-dev.txt
python build_exe.py          # → dist\DPS150-Control.exe (single file, all dependencies bundled)
```

The [CI / Build workflow](.github/workflows/build.yml) runs the tests on Windows and Linux, builds the executable,
verifies it with `--selftest` and uploads it as an artifact. Pushing a tag such as `v1.0.0` additionally attaches
the executable to a GitHub Release.

## MCU events: diagnostics, data and energy per firmware stage

<img src="docs/screenshots/10_mcu_events.png" alt="MCU events tab" width="900">

Connect the microcontroller's UART through a USB-UART converter (TX/RX/GND only – the board stays powered by the
DPS-150). The app says `#DPS HELLO`; the firmware answers with its name and a list of stages
(`#DPS STAGE bme280 "BME280 read" "Temperature over I2C"`) and marks each stage with `#DPS BEGIN` / `#DPS END`.
Every line is time-stamped on the PC clock shared with the supply's samples, so the tab can show:

* a table of stages with **duration, mean current, charge per execution and share** of the total, plus sleep and
  "outside stages" time,
* a **selective test** – idle baseline first, then every stage in a loop for a few seconds – giving how much current
  each stage adds above idle (good for short I²C reads that a single sample would miss),
* a **battery calculator** driven by the editable *executions per hour* column,
* coloured stage regions on the live chart, CSV export and a copyable summary,
* **commands announced by the firmware** in three groups – 🩺 diagnostics (with *run all* and an OK / WARN / FAIL
  summary), 📏 measurements (latest values and a time plot of any numeric result) and 🔧 service – plus ▶ stages
  that can be run on demand **with parameters**; every run lands in a 📋 results history with its status, data,
  message and the charge it used,
* **repeated runs** – every command and stage (and *run all diagnostics* / *stage sequence*) can run N times or in
  a loop, with a summary of statuses, durations and min / mean / max / σ of each returned value,
* **custom markers from the firmware** – `dps.mark("sensor fault", "BME280 did not answer")` puts a named marker
  with a description on the live chart and into CSV recordings,
* the selective test's stretch of the chart is **saved to a temporary CSV and opened in Analysis** automatically,
* an **activity recording window** – live supply chart with ● REC / ■ Stop that lists every command, stage, test and
  marker seen while recording; repeats with the same arguments gather in one entry (*ADC read (34) ×5*), numeric and
  boolean results can be put on the chart (one row per quantity), text answers show in the marker tooltips, markers
  switch on/off per entry and the recording goes to Analysis with one click.

The protocol is documented in [docs/mcu_protocol.md](docs/mcu_protocol.md). The header-only Arduino library
[`examples/esp32_mcu_events/dps150_link.h`](examples/esp32_mcu_events/dps150_link.h) adds it to any sketch:

```cpp
static const Dps150Stage STAGES[] = {                       // id, name, description, args hint, function
  {"bme280", "BME280 read", "Temperature / humidity over I2C", "oversampling", readBme280},
  {"wifi_tx", "Wi-Fi transmit", "Connect and send one packet", "bytes", sendPacket},
};
static const Dps150Command CMDS[] = {                       // id, group, name, description, args hint, function
  {"i2c_probe", "diag", "I2C probe", "List devices on the bus", "", probeI2c},
  {"adc", "data", "ADC read", "Voltage on an ADC1 pin in mV", "pin", readAdc},
  {"reboot", "maint", "Reboot", "Restart the microcontroller", "", reboot},
};
Dps150Link dps(Serial);        // UART0 – the same converter also flashes the board
dps.begin("Garden node", "1.4", STAGES, 2, CMDS, 3);
dps.run("bme280");      // duty cycle: BEGIN, readBme280(""), END
dps.poll();             // serve HELLO / EXEC / RUN / IDLE / CYCLE / SLEEP from the app

// inside a stage or command:  dps.data("temp", 23.4, "°C");   return dps.warn("weak signal");
// anywhere:                   dps.mark("sensor fault", "BME280 did not answer");
```

The demo mode includes a virtual sensor node, so the tab can be tried without hardware.

Verified on a real ESP32 DevKit (USB-UART converter on UART0 – it also flashes the board – and the board powered at 5 V
by the DPS-150): the app read the four stages from the firmware, measured an average of 27 mA for the duty cycle (CPU
41 mA, LED 54 mA, awake idle 46 mA, deep sleep ~12.6 mA including the DevKit's regulator and LED; a converter without
its 3V3 jumper fed itself from the board's TX line and added ~3.5 mA) and the selective test resolved a 16 ms I²C scan at
+7.2 mA above the idle baseline.

<img src="docs/screenshots/11_mcu_real_esp32.png" alt="Real ESP32 duty cycle with stage regions" width="900">

## Example firmware

[`examples/esp32_power_profile`](examples/esp32_power_profile) is a small ESP32 DevKit sketch (Arduino / PlatformIO)
that produces a repeatable load profile – 1.5 s of CPU load with an LED on GPIO2, then 3 s of deep sleep – and prints its
state on the USB serial port. Measured with the DPS-150 at 5 V on the 5V pin it shows about 56 mA active, ~10 mA asleep
(DevKit regulator and power LED) and a 4.6 s period in the power profiler.

```bash
cd examples/esp32_power_profile
pio run -t upload            # or open the .ino in the Arduino IDE
```

Disconnect the USB cable before powering the board from the supply. The ESP32-WROOM-32U has an external-antenna
connector – keep `USE_WIFI_SCAN 0` unless an antenna is attached.

## Development

```
dps150/              hardware-independent core
  protocol.py        frame building/parsing, register map, 0xFF state-dump decoder
  device.py          threaded driver: reader + coalescing write queue, emergency off
  simulator.py       in-memory DPS-150 emulator (resistor / pulse / battery loads)
  battery.py         battery chemistry models (OCV curves, charge parameters)
  analysis.py        power-profile analysis, battery-life estimate, CSV loader
ui/                  PySide6 + pyqtgraph user interface
  main_window.py     window, responsive layout, connection, tray, shortcuts
  automation.py      base class for worker-thread automations (one at a time)
  plot.py  tools.py  battery_tabs.py  test_tabs.py  analysis_tab.py  profiles.py  mini.py
  i18n.py lang_en.py translation layer and English strings
tools/extract_strings.py   lists UI strings that still need an English translation
tests/               protocol, driver/simulator, analysis and i18n tests
```

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
python tools/extract_strings.py     # check for untranslated UI strings
```

**Translations.** UI strings are written in Polish and wrapped in `tr()`; `ui/lang_en.py` maps them to English.
A test fails when a string has no translation or its `{placeholders}` differ.

## Protocol notes

The DPS-150 is a USB CDC device (115200 8N1) with a memory-mapped register protocol:

```
TX  F1 <cmd> <reg> <len> <data…> <chk>      cmd: A1 get, B1 set, B0 baud, C1 session
RX  F0 A1    <reg> <len> <data…> <chk>      chk = (reg + len + Σdata) & 0xFF
```

- Session: `F1 C1 00 01 01 02` (open), `F1 C1 00 01 00 01` (close); baud select `F1 B0 00 01 05 06`.
- Floats are little-endian IEEE-754. `C1`/`C2` set points, `C3` measured V/I/P, `C5…D0` memories, `D1…D5` protections,
  `DB` output, `DC` protection state, `DD` CV/CC, `D8…DA` Ah/Wh metering, `FF` 139-byte state dump.
- Writes are spaced 50 ms apart and repeated writes to the same register are coalesced.

**Verified on real hardware (DPS-150, HW V1.0, FW V1.2):**

| Observation | How the app handles it |
|---|---|
| Telemetry (`C0`, `C3`, `C4`, `E2`, `E3`) is pushed only every **~600 ms** | `GET 0xC3` is answered immediately, so the driver polls V/I/P every 100 ms → **~11 samples/s** |
| Set commands are **not echoed** (older documentation says they are) | Writes update the local state at once and are confirmed by a debounced full state dump |
| Set points are **not clamped** – the device stores e.g. 99 V | The driver clamps voltage/current to the limits reported in `E2`/`E3` |
| Brightness and volume are **4-bit** (0–15; writing 16 reads back as 0) | Sliders and driver are limited to 0–15 |
| `E1` returns `0x01`, dump byte 110 is `0x01` | Unknown meaning, ignored |

At ~11 samples/s phases shorter than ~0.2 s may be missed by the power profiler; very short current spikes need an oscilloscope.

The protocol is unofficial (reverse engineered by the projects listed under [Credits](#credits)).

## Safety

This software controls real power. Use current limits and protections appropriate for the connected load,
supervise battery charging, and double-check chemistry and cell count before charging. The supply cannot sink current,
and a battery left connected may back-feed the output. The authors accept no liability for damage – see the license.

## Credits

Protocol knowledge comes from these excellent open-source projects:

- [cho45/fnirsi-dps-150](https://github.com/cho45/fnirsi-dps-150) – WebSerial controller and protocol documentation
- [svenk123/dps150tool](https://github.com/svenk123/dps150tool) – command-line tool in C

FNIRSI and DPS-150 are trademarks of their respective owner. This project is not affiliated with or endorsed by FNIRSI.

## License

[MIT](LICENSE) © 2026 Patryk Blicharski
