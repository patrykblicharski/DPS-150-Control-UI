# MCU protocol

The **MCU** tab turns DPS-150 Control into a service tool for your own board:
connect the microcontroller's UART, and the firmware **describes itself** – its
duty-cycle stages, its diagnostic, measurement and service commands, with names,
descriptions and argument hints. The app builds its panels from that list, so
nothing has to be configured on the PC side.

Every received line is time-stamped with the same PC clock that stamps the
DPS-150 samples, so each stage and command can be matched with the measured
current and its energy cost.

## Wiring

```
USB-UART converter (3.3 V logic)        ESP32 DevKit (example: UART0, the programming port)
        RX  <-------------------------  GPIO1 (TX0)
        TX  ------------------------->  GPIO3 (RX0)
        GND <------------------------>  GND
        3V3 / 5V   not connected!
        DTR ------------------------->  GPIO0   (optional: automatic flashing)
        RTS ------------------------->  EN      (optional: automatic reset)

DPS-150 +  ------------------------->  5V (or 3V3 at <= 3.6 V)
DPS-150 -  ------------------------->  GND
```

* Power the board **only from the DPS-150**. A converter supply pin or the board's
  own USB cable would feed current that the supply does not see.
* Use a converter with **3.3 V logic** – ESP32 pins are not 5 V tolerant. Converters
  with a 5V / 3V3 jumper must have it fitted (3V3): without it some of them take their
  supply parasitically from the board's TX line – they then drop off USB on every reset
  and add a few mA to the measured current.
* On UART0 the same converter also **flashes the board** while it stays powered by the
  supply: hold BOOT, tap EN (or switch the supply's output off and on), release BOOT,
  then `pio run -t upload --upload-port COMx`. Without RTS wired to EN, start the new
  firmware with EN or a power cycle of the output. The ROM boot messages after every
  reset appear in the app's log; they are ignored by the protocol.
* `LINK_ON_UART0 0` in the example moves the link to Serial2 (GPIO17 TX2 / GPIO16 RX2)
  if UART0 is needed for something else.
* Without the supply the tab still works as a plain diagnostic console – only the
  energy figures stay empty.

## Lines

All protocol lines start with `#DPS`; arguments with spaces are quoted. Any other
line is shown in the app's log and otherwise ignored, so normal debug output can
share the UART.

### PC → MCU

| Command | Meaning |
|---|---|
| `#DPS HELLO <app-version>` | Greeting. The MCU answers with `HI`, its `STAGE` and `CMD` lists and switches to **command mode**. The app repeats it every second until it gets an answer (the MCU may be asleep). |
| `#DPS EXEC <id> [args…]` | Run a command – or a stage – **once** with the given arguments. |
| `#DPS RUN <stage> <ms> [args…]` | Run a stage repeatedly for at least `<ms>` milliseconds, framed by one `BEGIN`/`END` pair with `n=<count>`. Used by the selective test. |
| `#DPS IDLE` | Stay awake doing nothing (baseline measurement). Answer: `#DPS OK IDLE`. |
| `#DPS CYCLE` | Leave command mode and return to the normal duty cycle. Answer: `#DPS OK CYCLE`. |
| `#DPS SLEEP <ms>` | Announce and enter deep sleep for `<ms>`. |

### MCU → PC

| Line | Meaning |
|---|---|
| `#DPS HI "<device>" fw=<version> stages=<n>` | Answer to `HELLO`. |
| `#DPS STAGE <id> "<name>" "<description>" [args="<hint>"]` | One line per duty-cycle stage. `<id>` has no spaces; `args` lists parameters accepted when run on demand. |
| `#DPS CMD <id> <group> "<name>" "<description>" [args="<hint>"]` | A command outside the duty cycle. `<group>`: `diag` (component test), `data` (measurement / data collection), `maint` (service). |
| `#DPS BEGIN <id> [t=<ms>]` | A stage / command starts. `t` = the MCU's `millis()` (optional) – with it the duration is exact even when `BEGIN` and `END` arrive in one USB packet. |
| `#DPS DATA <id> <key> <value> [<unit>]` | A value produced by the running stage / command – any number of lines, numbers or quoted text. |
| `#DPS END <id> [t=<ms>] [n=<count>] [status=ok\|warn\|fail] [msg="<text>"]` | The stage / command ends; `n` = executions inside (default 1), status defaults to `ok`. |
| `#DPS MARK "<name>" ["<description>"]` | A custom marker: drawn on the live chart at the moment it arrives (description as a tooltip) and written to the `marker` column of CSV recordings. Any time – inside or outside a stage. |
| `#DPS SLEEP <ms>` | Sent right before sleeping – the app books that time as *sleep*. |
| `#DPS BOOT [reason=<n>]` | After every reset / wake-up (`esp_reset_reason()` on ESP32). |
| `#DPS OK <cmd>` / `#DPS ERR "<text>"` | Acknowledgements and errors. |

Example exchange:

```
→ #DPS HELLO 1.3.0
← #DPS HI "Garden node" fw=1.4 stages=2
← #DPS STAGE env "Environment" "BME280 read" args="oversampling"
← #DPS STAGE tx "LoRa transmit" "Send one packet" args="bytes"
← #DPS CMD i2c_probe diag "I2C probe" "List devices on the bus" args=""
← #DPS CMD adc data "ADC read" "Voltage on an ADC1 pin in mV" args="pin"
→ #DPS EXEC i2c_probe
← #DPS BEGIN i2c_probe
← #DPS DATA i2c_probe devices 2
← #DPS DATA i2c_probe addresses "0x3C,0x76"
← #DPS END i2c_probe n=1 status=ok msg="2 devices"
→ #DPS EXEC env 16
← #DPS BEGIN env
← #DPS DATA env temp 23.41 °C
← #DPS END env n=1 status=ok msg=""
```

## What the app shows

| Sub-tab | Content |
|---|---|
| **⚡ Energy** | Duty-cycle stages: count, duration, mean current, charge per execution, share, **Δ vs baseline** from the selective test, latest data, editable *executions per hour* and the **battery calculator**. |
| **▶ Stages** | Every stage with an argument field – run it on demand (`EXEC`) once, N times or in a loop; *Stage sequence* runs all of them in order. |
| **🩺 Diagnostics** | `diag` commands with their last status; each one – and *Run all diagnostics* – can run N times or in a loop (∞) and summarises `OK / WARN / FAIL`, duration and min / mean / max / σ of every numeric result. |
| **📏 Measurements** | `data` commands, a table with the latest value of every quantity and a time plot of the selected numeric series (both sections fold away). |
| **🔧 Service** | `maint` commands (device info, counters, reboot, …). |
| **📋 Results** | History of every command / on-demand stage: time, arguments, status, duration, **charge used during it**, data and message – exportable to CSV. |
| **⌨ Log** | Raw UART log. |
| **📈 Activity recording** (window) | Live supply chart with **● REC / ■ Stop**. While recording, every activity is listed – commands, on-demand stages, duty-cycle stages, selective tests and `MARK`s; repeats of the same activity with the same arguments gather in one entry (e.g. *ADC read (34) ×5*). Numeric and boolean (`true/false`, `on/off`, `yes/no`, `high/low`) results can be checked to get their own chart row; text results appear in the marker's tooltip. Markers can be switched per entry; a burst of repeats is labelled once (*ADC read ×5*). *To Analysis* saves the recording with its markers to a temporary CSV and opens it in Analysis; *Export data* writes every event with its results. A fold-out console at the bottom shows the MCU log or the supply's frames. |

Repeated runs are sent one at a time: the next `EXEC` goes out only after the previous `END`
(or after 20 s without an answer, booked as *fail*); an `ERR` is booked as *fail* and the series
continues. Pressing the run button again stops the series.

The **selective test** in *⚡ Energy* puts markers on the chart (baseline, every stage) and, when it
finishes, cuts its stretch out of the live chart into a temporary CSV
(`%TEMP%/DPS150-Control/selective_test_<date>_<time>.csv`, `/tmp/…` on Linux) and opens it in
*Analysis* for comparison with earlier runs.

Command mode (from `HI` to `OK CYCLE`) is left out of the duty-cycle statistics
automatically, so diagnostics and tests do not distort the battery estimate.

Battery estimate:

```
I_avg = ( Σ charge_per_execution × executions_per_hour
          + I_sleep × (3600 s − time spent in stages)
          + charge outside stages per hour ) / 3600 s
life  = capacity × usable fraction / I_avg
```

## Accuracy

The DPS-150 delivers about 11 current samples per second with ~1 mA resolution.
Stages shorter than ~250 ms are marked ⚠ – their single-shot numbers are estimates.
Use the selective test for them: running the operation in a loop for 2 s or more
gives a steady current from which the cost of one execution is derived.
Sleep currents in the µA range are below the supply's resolution; enter a value
from a µA meter or the datasheet in the battery calculator.

## Arduino library

[`examples/esp32_mcu_events/dps150_link.h`](../examples/esp32_mcu_events/dps150_link.h) is header-only:

```cpp
Dps150Link dps(Serial);           // UART0; not "link" – that name clashes with POSIX link()

void readEnv(const char *args) {                  // stage: args "" in the duty cycle
  dps.data("temp", bme.readTemperature(), "°C");
}
Dps150Status probeI2c(const char *args) {         // command: returns a status
  int n = scanBus();
  dps.data("devices", n);
  return n ? dps.ok("") : dps.warn("no devices answered");
}

static const Dps150Stage STAGES[] = {
  {"env", "Environment", "BME280 read", "oversampling", readEnv},
};
static const Dps150Command CMDS[] = {
  {"i2c_probe", "diag", "I2C probe", "List devices on the bus", "", probeI2c},
};

dps.begin("Garden node", "1.4", STAGES, 1, CMDS, 1);
dps.run("env");      // duty cycle: BEGIN, readEnv(""), END
dps.poll();          // serve HELLO / EXEC / RUN / IDLE / CYCLE / SLEEP
dps.mark("sensor fault", "BME280 did not answer");   // custom marker on the chart
```

[`examples/esp32_mcu_events`](../examples/esp32_mcu_events) is a complete ESP32
sketch: four stages (CPU load, I²C scan, LED, awake idle – with duration
parameters), five diagnostics (I²C probe, chip info, heap, chip temperature, LED
test), two measurements (ADC pin, uptime) and four service commands (device info,
reset boot counter, send a marker with the given text, reboot). After a reset that is not a
wake-up from deep sleep it sends a `restart` marker. Build it with `pio run -t upload` or the Arduino IDE.

Configuration parameters (read / change / save the application's settings on the
board) are planned as the next extension of the protocol.
