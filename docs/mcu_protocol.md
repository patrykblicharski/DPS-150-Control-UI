# MCU events protocol

The **MCU** tab measures how much energy each work stage of a microcontroller
uses. The firmware reports its stages over a UART with a small text protocol;
the app time-stamps every line with the same PC clock that stamps the DPS-150
samples, so each stage can be matched with the measured current.

The firmware **describes itself** – stage names and descriptions come from the
device, nothing has to be configured in the app.

## Wiring

```
USB-UART converter (3.3 V logic)        ESP32 DevKit (example uses Serial2)
        RX  <-------------------------  GPIO17 (TX2)
        TX  ------------------------->  GPIO16 (RX2)
        GND <------------------------>  GND
        3V3 / 5V   not connected!

DPS-150 +  ------------------------->  5V (or 3V3 at <= 3.6 V)
DPS-150 -  ------------------------->  GND
```

* Power the board **only from the DPS-150**. A converter supply pin or the board's
  own USB cable would feed current that the supply does not see.
* Use a converter with **3.3 V logic** – ESP32 pins are not 5 V tolerant.

## Lines

All protocol lines start with `#DPS`; arguments with spaces are quoted. Any other
line is shown in the app's log and otherwise ignored, so normal debug output can
share the UART.

### PC → MCU

| Command | Meaning |
|---|---|
| `#DPS HELLO <app-version>` | Greeting. The MCU answers with `HI` and its `STAGE` list and switches to **command mode**. The app repeats it every second until it gets an answer (the MCU may be asleep). |
| `#DPS RUN <stage> <ms>` | Run the stage repeatedly for at least `<ms>` milliseconds, framed by one `BEGIN`/`END` pair with `n=<count>`. Used by the selective test. |
| `#DPS IDLE` | Stay awake doing nothing (baseline measurement). Answer: `#DPS OK IDLE`. |
| `#DPS CYCLE` | Leave command mode and return to the normal duty cycle. Answer: `#DPS OK CYCLE`. |
| `#DPS SLEEP <ms>` | Announce and enter deep sleep for `<ms>`. |

### MCU → PC

| Line | Meaning |
|---|---|
| `#DPS HI "<device>" fw=<version> stages=<n>` | Answer to `HELLO`. |
| `#DPS STAGE <id> "<name>" "<description>"` | One line per stage. `<id>` has no spaces. |
| `#DPS BEGIN <id>` / `#DPS END <id> [n=<count>]` | A stage starts / ends. `n` = executions inside (default 1). |
| `#DPS SLEEP <ms>` | Sent right before sleeping – the app books that time as *sleep*. |
| `#DPS BOOT [reason=<n>]` | After every reset / wake-up (`esp_reset_reason()` on ESP32). |
| `#DPS OK <cmd>` / `#DPS ERR "<text>"` | Command acknowledgements and errors. |

## What the app computes

For every stage, over the current session:

* **count** and **duration** of one execution,
* **mean current** of the whole circuit during the stage,
* **charge per execution** (µAh) and the stage's **share** of all charge,
* **Δ vs baseline** – from the selective test: `IDLE` baseline first, then each stage
  with `RUN` for a few seconds, giving how much current the stage adds above idle,
* **executions per hour** – measured, editable for the **battery calculator**:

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

## Example firmware

[`examples/esp32_mcu_events`](../examples/esp32_mcu_events) contains the
header-only Arduino library `dps150_link.h` and an ESP32 sketch with four stages
(CPU load, I²C bus scan, LED, awake idle). Build it with `pio run -t upload` or the
Arduino IDE.
