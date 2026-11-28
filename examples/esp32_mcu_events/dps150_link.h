// dps150_link.h – instrument MCU firmware for the "MCU events" tab of DPS-150 Control.
//
// Header-only, Arduino. The firmware describes its own work stages, so the PC
// application needs no configuration:
//
//   PC  -> MCU   #DPS HELLO <app-version>     greeting (switches to command mode)
//                #DPS RUN <stage> <ms>         run a stage repeatedly for <ms>
//                #DPS IDLE | #DPS CYCLE | #DPS SLEEP <ms>
//   MCU -> PC    #DPS HI "<device>" fw=<ver> stages=<n>
//                #DPS STAGE <id> "<name>" "<description>"
//                #DPS BEGIN <id> / #DPS END <id> n=<count>
//                #DPS SLEEP <ms> / #DPS BOOT reason=<n> / #DPS OK <cmd> / #DPS ERR "<text>"
//
// Usage:
//   static const Dps150Stage STAGES[] = {
//     {"bme280", "BME280 read", "Temperature/humidity over I2C", readBme280},
//   };
//   Dps150Link dps(Serial2);          // (avoid the name "link" – it clashes with POSIX link())
//   dps.begin("My node", "1.0", STAGES, 1);
//   dps.run("bme280");              // BEGIN, call readBme280(), END
//   dps.poll();                     // handle commands from the PC (call often)
//
// Lines that do not start with "#DPS" are ignored by the app's parser but shown in its log,
// so ordinary debug prints can share the same UART.

#pragma once
#include <Arduino.h>

#if defined(ESP32)
#include "esp_sleep.h"
#endif

struct Dps150Stage {
  const char *id;          // short identifier, no spaces
  const char *name;        // human readable name
  const char *desc;        // what the stage does
  void (*fn)();            // the work itself
};

class Dps150Link {
 public:
  explicit Dps150Link(Stream &io) : io_(io) {}

  void begin(const char *device, const char *fw, const Dps150Stage *stages, size_t count) {
    device_ = device;
    fw_ = fw;
    stages_ = stages;
    count_ = count;
  }

  // ---- reporting -----------------------------------------------------------
  void boot(int reason) { io_.printf("#DPS BOOT reason=%d\n", reason); }

  void hello() {
    io_.printf("#DPS HI \"%s\" fw=%s stages=%u\n", device_, fw_, (unsigned)count_);
    for (size_t k = 0; k < count_; k++)
      io_.printf("#DPS STAGE %s \"%s\" \"%s\"\n", stages_[k].id, stages_[k].name, stages_[k].desc);
  }

  void beginStage(const char *id) { io_.printf("#DPS BEGIN %s\n", id); }
  void endStage(const char *id, uint32_t n = 1) { io_.printf("#DPS END %s n=%lu\n", id, (unsigned long)n); }

  // run one stage once, wrapped in BEGIN/END
  bool run(const char *id) {
    const Dps150Stage *s = find(id);
    if (!s) return false;
    beginStage(id);
    s->fn();
    endStage(id);
    return true;
  }

  // announce a sleep; call right before esp_deep_sleep_start() / light sleep
  void announceSleep(uint32_t ms) {
    io_.printf("#DPS SLEEP %lu\n", (unsigned long)ms);
    io_.flush();
  }

  // ---- commands from the PC ------------------------------------------------
  // Reads pending input and executes complete commands. Returns true when a command was handled.
  bool poll() {
    bool handled = false;
    while (io_.available()) {
      char c = (char)io_.read();
      if (c == '\r') continue;
      if (c == '\n') {
        line_[len_] = 0;
        if (len_) handled |= handle(line_);
        len_ = 0;
      } else if (len_ < sizeof(line_) - 1) {
        line_[len_++] = c;
      }
    }
    return handled;
  }

  bool commandMode() const { return commandMode_; }
  void setCommandMode(bool on) { commandMode_ = on; }

 private:
  Stream &io_;
  const char *device_ = "MCU";
  const char *fw_ = "?";
  const Dps150Stage *stages_ = nullptr;
  size_t count_ = 0;
  char line_[96];
  size_t len_ = 0;
  bool commandMode_ = false;

  const Dps150Stage *find(const char *id) const {
    for (size_t k = 0; k < count_; k++)
      if (strcmp(stages_[k].id, id) == 0) return &stages_[k];
    return nullptr;
  }

  bool handle(char *line) {
    if (strncmp(line, "#DPS ", 5) != 0) return false;
    char *cmd = strtok(line + 5, " ");
    char *a1 = strtok(nullptr, " ");
    char *a2 = strtok(nullptr, " ");
    if (!cmd) return false;
    if (!strcmp(cmd, "HELLO")) {
      commandMode_ = true;
      hello();
    } else if (!strcmp(cmd, "RUN") && a1) {
      const Dps150Stage *s = find(a1);
      if (!s) {
        io_.printf("#DPS ERR \"unknown stage %s\"\n", a1);
        return true;
      }
      uint32_t ms = a2 ? strtoul(a2, nullptr, 10) : 0, n = 0, t0 = millis();
      beginStage(s->id);
      do {
        s->fn();
        n++;
      } while (millis() - t0 < ms);
      endStage(s->id, n);
    } else if (!strcmp(cmd, "IDLE")) {
      io_.println("#DPS OK IDLE");
    } else if (!strcmp(cmd, "CYCLE")) {
      commandMode_ = false;
      io_.println("#DPS OK CYCLE");
    } else if (!strcmp(cmd, "SLEEP") && a1) {
      uint32_t ms = strtoul(a1, nullptr, 10);
      announceSleep(ms);
#if defined(ESP32)
      esp_sleep_enable_timer_wakeup((uint64_t)ms * 1000ULL);
      esp_deep_sleep_start();
#else
      delay(ms);
#endif
    } else {
      io_.printf("#DPS ERR \"unknown command %s\"\n", cmd);
    }
    return true;
  }
};
