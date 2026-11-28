// DPS-150 Control – instrumented ESP32 example for the "MCU" tab.
//
// Link UART (LINK_ON_UART0):
//   1 (default) – UART0, the programming port: converter RX <- TX0 (GPIO1),
//       converter TX -> RX0 (GPIO3), GND <-> GND. The same converter then flashes
//       the board too: hold BOOT, tap EN, release BOOT, then `pio run -t upload
//       --upload-port COMx` (or wire DTR -> GPIO0 and RTS -> EN for automatic reset).
//       The ROM boot messages after a reset show up in the app's log – harmless.
//   0 – Serial2 (RX2 = GPIO16, TX2 = GPIO17): converter RX <- GPIO17, TX -> GPIO16.
// Do NOT connect the converter's 3V3/5V pin and keep the board's own USB cable
// unplugged – the board must be powered only by the DPS-150 (5V pin), otherwise
// the measured current is wrong (with the USB cable in, its USB-UART chip would
// also fight the converter on UART0).
//
// Normal duty cycle: every stage once, then deep sleep. Saying HELLO from the app
// switches to command mode (stages and commands on demand); CYCLE switches back.
// Command mode survives deep sleep.

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include "dps150_link.h"

#define USE_WIFI_SCAN 0          // 1 only with an antenna on the ESP32-WROOM-32U connector!
#define LED_PIN 2
#define LINK_ON_UART0 1
#define LINK_RX 16               // Serial2 pins (LINK_ON_UART0 0)
#define LINK_TX 17
static const uint32_t CYCLE_SLEEP_MS = 3000;

RTC_DATA_ATTR bool rtcCommandMode = false;
RTC_DATA_ATTR uint32_t rtcBoots = 0;
static bool rebootPending = false;

static HardwareSerial &linkPort = LINK_ON_UART0 ? Serial : Serial2;
Dps150Link dps(linkPort);

static uint32_t argMs(const char *args, uint32_t def) {   // "" -> default, "1500" -> 1500
  return (args && *args) ? strtoul(args, nullptr, 10) : def;
}

static int scanI2c(char *list, size_t len) {               // returns the number of devices found
  Wire.begin();
  int n = 0;
  if (list && len) list[0] = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      if (list && strlen(list) + 6 < len) snprintf(list + strlen(list), len - strlen(list), "%s0x%02X", n ? "," : "", a);
      n++;
    }
  }
  return n;
}

// ---------------------------------------------------------------- duty-cycle stages
static void stageCpu(const char *args) {                   // busy loop, default 800 ms
  volatile uint32_t x = millis();
  const uint32_t t0 = millis(), ms = argMs(args, 800);
  uint32_t loops = 0;
  while (millis() - t0 < ms) {
    x = x * 1664525u + 1013904223u;
    loops++;
  }
  dps.data("loops", (unsigned long)loops);
}

static void stageI2cScan(const char *) {
  dps.data("devices", scanI2c(nullptr, 0));
}

static void stageLed(const char *args) {                   // LED on GPIO2, default 400 ms
  digitalWrite(LED_PIN, HIGH);
  delay(argMs(args, 400));
  digitalWrite(LED_PIN, LOW);
}

static void stageIdle(const char *args) { delay(argMs(args, 500)); }

#if USE_WIFI_SCAN
static void stageWifiScan(const char *) {
  WiFi.mode(WIFI_STA);
  dps.data("networks", WiFi.scanNetworks(false, true));
  WiFi.mode(WIFI_OFF);
}
#endif

static const Dps150Stage STAGES[] = {
    {"cpu", "CPU compute", "Busy loop at 240 MHz (default 800 ms)", "ms", stageCpu},
    {"i2c_scan", "I2C bus scan", "Probe addresses 1..126 on SDA=21 / SCL=22", "", stageI2cScan},
    {"led", "Status LED", "LED on GPIO2 (default 400 ms)", "ms", stageLed},
    {"idle", "Awake idle", "delay() with the CPU awake (default 500 ms)", "ms", stageIdle},
#if USE_WIFI_SCAN
    {"wifi_scan", "Wi-Fi scan", "Active scan of all channels", "", stageWifiScan},
#endif
};

// ---------------------------------------------------------------- diagnostics
static Dps150Status diagI2c(const char *) {
  char list[96];
  int n = scanI2c(list, sizeof(list));
  dps.data("devices", n);
  dps.data("addresses", n ? list : "-");
  return n ? dps.ok("") : dps.warn("no I2C devices answered (sensors missing or no pull-ups?)");
}

static Dps150Status diagChip(const char *) {
  esp_chip_info_t info;
  esp_chip_info(&info);
  dps.data("model", ESP.getChipModel());
  dps.data("revision", (int)info.revision);
  dps.data("cores", (int)info.cores);
  dps.data("cpu_freq", (unsigned long)getCpuFrequencyMhz(), "MHz");
  dps.data("flash", (unsigned long)(ESP.getFlashChipSize() / 1024), "kB");
  return dps.ok("");
}

static Dps150Status diagHeap(const char *) {
  uint32_t freeHeap = ESP.getFreeHeap();
  dps.data("free", (unsigned long)freeHeap, "B");
  dps.data("min_free", (unsigned long)ESP.getMinFreeHeap(), "B");
  dps.data("max_block", (unsigned long)ESP.getMaxAllocHeap(), "B");
  return freeHeap < 50000 ? dps.warn("free heap below 50 kB") : dps.ok("");
}

static Dps150Status diagTemp(const char *) {
  float t = temperatureRead();
  dps.data("chip_temp", t, "°C");
  return t > 70 ? dps.warn("chip is hot") : dps.ok("");
}

static Dps150Status diagLed(const char *) {
  for (int k = 0; k < 3; k++) {
    digitalWrite(LED_PIN, HIGH);
    delay(150);
    digitalWrite(LED_PIN, LOW);
    delay(150);
  }
  return dps.ok("LED blinked 3x – check visually");
}

// ---------------------------------------------------------------- measurements
static Dps150Status dataAdc(const char *args) {
  int pin = (args && *args) ? atoi(args) : 34;
  if (pin < 32 || pin > 39) return dps.fail("ADC1 pins are 32..39");
  char key[12];
  snprintf(key, sizeof(key), "gpio%d", pin);
  dps.data(key, (unsigned long)analogReadMilliVolts(pin), "mV");
  return dps.ok("");
}

static Dps150Status dataUptime(const char *) {
  dps.data("boots", (unsigned long)rtcBoots);
  dps.data("awake", (unsigned long)(millis() / 1000), "s");
  dps.data("reset_reason", (int)esp_reset_reason());
  return dps.ok("");
}

// ---------------------------------------------------------------- service
static Dps150Status maintInfo(const char *) {
  dps.data("fw", "1.1");
  dps.data("build", __DATE__);
  dps.data("mac", WiFi.macAddress().c_str());
  return dps.ok("");
}

static Dps150Status maintResetBoots(const char *) {
  rtcBoots = 0;
  dps.mark("boots reset", "boot counter cleared");
  return dps.ok("boot counter cleared");
}

static Dps150Status maintMark(const char *args) {
  dps.mark((args && *args) ? args : "manual", "sent from the service tab");
  return dps.ok("");
}

static Dps150Status maintReboot(const char *) {
  rebootPending = true;                       // restart after the END line has been sent
  return dps.ok("restarting");
}

static const Dps150Command CMDS[] = {
    {"i2c_probe", "diag", "I2C bus probe", "List devices answering on SDA=21 / SCL=22", "", diagI2c},
    {"chip_info", "diag", "Chip information", "Model, revision, cores, CPU clock, flash size", "", diagChip},
    {"heap_check", "diag", "Heap check", "Free heap, low-water mark and largest block (warn < 50 kB)", "", diagHeap},
    {"chip_temp", "diag", "Chip temperature", "Internal temperature sensor (warn > 70 °C)", "", diagTemp},
    {"led_test", "diag", "LED test", "Blink the LED on GPIO2 three times", "", diagLed},
    {"adc", "data", "ADC read", "Voltage on an ADC1 pin (32..39) in mV", "pin", dataAdc},
    {"uptime", "data", "Uptime and boots", "Boot counter, awake time, last reset reason", "", dataUptime},
    {"get_info", "maint", "Device info", "Firmware version, build date and MAC address", "", maintInfo},
    {"reset_boots", "maint", "Reset boot counter", "Clear the boot counter kept in RTC memory", "", maintResetBoots},
    {"mark", "maint", "Send marker", "Put a marker with the given text on the app's chart", "text", maintMark},
    {"reboot", "maint", "Reboot", "Restart the microcontroller", "", maintReboot},
};

void setup() {
  rtcBoots++;
  pinMode(LED_PIN, OUTPUT);
  if (LINK_ON_UART0)
    linkPort.begin(115200);
  else
    linkPort.begin(115200, SERIAL_8N1, LINK_RX, LINK_TX);
  dps.begin("ESP32 DevKit events demo", "1.1", STAGES, sizeof(STAGES) / sizeof(STAGES[0]),
            CMDS, sizeof(CMDS) / sizeof(CMDS[0]));
  dps.setCommandMode(rtcCommandMode);
  dps.boot((int)esp_reset_reason());
  if (esp_reset_reason() != ESP_RST_DEEPSLEEP) {            // not a normal wake-up: worth a marker
    char d[32];
    snprintf(d, sizeof(d), "reset reason %d", (int)esp_reset_reason());
    dps.mark("restart", d);
  }
}

static void serve() {
  dps.poll();
  rtcCommandMode = dps.commandMode();
  if (rebootPending) {
    linkPort.flush();
    delay(50);
    ESP.restart();
  }
}

void loop() {
  if (dps.commandMode()) {                     // the app drives: just serve commands
    serve();
    delay(2);
    return;
  }
  for (const auto &s : STAGES) {               // normal duty cycle
    dps.run(s.id);
    serve();
    if (dps.commandMode()) return;             // greeted in the middle of the cycle
  }
  dps.announceSleep(CYCLE_SLEEP_MS);
  linkPort.flush();
  esp_sleep_enable_timer_wakeup(CYCLE_SLEEP_MS * 1000ULL);
  esp_deep_sleep_start();
}
