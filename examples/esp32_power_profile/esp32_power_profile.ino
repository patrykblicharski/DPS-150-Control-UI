// DPS-150 Control – test firmware for an ESP32 DevKit
//
// Produces a clear, repeatable current profile for the Power profiler,
// Smoke test and Battery emulator tabs:
//
//   ACTIVE  ~1.5 s : CPU busy at 240 MHz, on-board LED on, optional Wi-Fi scan
//   SLEEP     3  s : deep sleep (the DevKit's regulator/USB chip still draw some mA)
//
// Build: Arduino IDE or PlatformIO with the "esp32" core (board: ESP32 Dev Module).
// Power it from the DPS-150 through the 5V/VIN pin (USB cable disconnected!),
// or through the 3V3 pin only with a voltage <= 3.6 V.

#include <Arduino.h>
#include <WiFi.h>
#include "esp_sleep.h"

// ESP32-WROOM-32U has an external antenna connector:
// set to 0 if no antenna is attached – transmitting without one can damage the RF stage.
#define USE_WIFI_SCAN 0

#define LED_PIN 2                  // on-board LED on most DevKits
static const uint32_t ACTIVE_MS = 1500;
static const uint64_t SLEEP_S = 3;

RTC_DATA_ATTR uint32_t bootCount = 0;   // survives deep sleep, reset by a brown-out / power loss

void setup() {
  bootCount++;
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, HIGH);
  const uint32_t t0 = millis();

  // status on the USB serial port (115200 baud) – handy when the board has no user LED
  Serial.begin(115200);
  Serial.printf("[dps150-test] boot #%lu, reset reason %d, active %lu ms\n",
                (unsigned long)bootCount, (int)esp_reset_reason(), (unsigned long)ACTIVE_MS);
  Serial.flush();

#if USE_WIFI_SCAN
  WiFi.mode(WIFI_STA);
  WiFi.scanNetworks(false, true);      // blocking scan incl. hidden networks (radio active)
  WiFi.mode(WIFI_OFF);
#endif

  // keep the CPU busy for the rest of the active phase
  volatile uint32_t x = bootCount;
  while (millis() - t0 < ACTIVE_MS) {
    x = x * 1664525u + 1013904223u;
  }

  digitalWrite(LED_PIN, LOW);
  Serial.printf("[dps150-test] deep sleep for %lu s\n", (unsigned long)SLEEP_S);
  Serial.flush();
  esp_sleep_enable_timer_wakeup(SLEEP_S * 1000000ULL);
  esp_deep_sleep_start();
}

void loop() {}
