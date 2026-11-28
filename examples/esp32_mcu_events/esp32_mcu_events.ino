// DPS-150 Control – instrumented ESP32 example for the "MCU events" tab.
//
// The link UART is Serial2 (RX2 = GPIO16, TX2 = GPIO17). Connect a 3.3 V USB-UART
// converter:  converter RX <- GPIO17,  converter TX -> GPIO16,  GND <-> GND.
// Do NOT connect the converter's 3V3/5V pin and keep the board's own USB cable
// unplugged – the board must be powered only by the DPS-150 (5V pin), otherwise
// the measured current is wrong.
//
// Normal duty cycle: every stage once, then deep sleep. Saying HELLO from the app
// switches to command mode (stages on demand, used by the selective test); CYCLE
// switches back. Command mode survives deep sleep.

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include "dps150_link.h"

#define USE_WIFI_SCAN 0          // 1 only with an antenna on the ESP32-WROOM-32U connector!
#define LED_PIN 2
#define LINK_RX 16
#define LINK_TX 17
static const uint32_t CYCLE_SLEEP_MS = 3000;

RTC_DATA_ATTR bool rtcCommandMode = false;

// ---------------------------------------------------------------- stages
static void stageCpu() {                       // CPU busy for ~800 ms
  volatile uint32_t x = millis();
  const uint32_t t0 = millis();
  while (millis() - t0 < 800) x = x * 1664525u + 1013904223u;
}

static void stageI2cScan() {                   // probe all 7-bit addresses on the default I2C pins
  Wire.begin();
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    Wire.endTransmission();
  }
}

static void stageLed() {                       // LED on GPIO2 for 400 ms
  digitalWrite(LED_PIN, HIGH);
  delay(400);
  digitalWrite(LED_PIN, LOW);
}

static void stageIdleWait() { delay(500); }    // awake but idle (delay keeps the CPU mostly idle)

#if USE_WIFI_SCAN
static void stageWifiScan() {
  WiFi.mode(WIFI_STA);
  WiFi.scanNetworks(false, true);
  WiFi.mode(WIFI_OFF);
}
#endif

static const Dps150Stage STAGES[] = {
    {"cpu", "CPU compute", "Busy loop at 240 MHz for 800 ms", stageCpu},
    {"i2c_scan", "I2C bus scan", "Probe addresses 1..126 on SDA=21 / SCL=22", stageI2cScan},
    {"led", "Status LED", "LED on GPIO2 for 400 ms", stageLed},
    {"idle", "Awake idle", "delay(500) with the CPU awake", stageIdleWait},
#if USE_WIFI_SCAN
    {"wifi_scan", "Wi-Fi scan", "Active scan of all channels", stageWifiScan},
#endif
};

Dps150Link dps(Serial2);

void setup() {
  pinMode(LED_PIN, OUTPUT);
  Serial2.begin(115200, SERIAL_8N1, LINK_RX, LINK_TX);
  dps.begin("ESP32 DevKit events demo", "1.0", STAGES, sizeof(STAGES) / sizeof(STAGES[0]));
  dps.setCommandMode(rtcCommandMode);
  dps.boot((int)esp_reset_reason());
}

void loop() {
  if (dps.commandMode()) {                    // the app drives: just serve commands
    dps.poll();
    rtcCommandMode = dps.commandMode();
    delay(2);
    return;
  }
  for (const auto &s : STAGES) {               // normal duty cycle
    dps.run(s.id);
    if (dps.poll() && dps.commandMode()) {   // greeted in the middle of the cycle
      rtcCommandMode = true;
      return;
    }
  }
  dps.announceSleep(CYCLE_SLEEP_MS);
  Serial2.flush();
  esp_sleep_enable_timer_wakeup(CYCLE_SLEEP_MS * 1000ULL);
  esp_deep_sleep_start();
}
