// dps150_link.h – instrument MCU firmware for the "MCU" tab of DPS-150 Control.
//
// Header-only, Arduino. The firmware describes itself, so the PC application
// needs no configuration (protocol: docs/mcu_protocol.md):
//
//   PC  -> MCU   #DPS HELLO <app-version>        greeting (switches to command mode)
//                #DPS EXEC <id> [args…]           run a command or a stage once
//                #DPS RUN <stage> <ms> [args…]    run a stage repeatedly for <ms>
//                #DPS IDLE | #DPS CYCLE | #DPS SLEEP <ms>
//   MCU -> PC    #DPS HI "<device>" fw=<ver> stages=<n>
//                #DPS STAGE <id> "<name>" "<description>" args="<hint>"
//                #DPS CMD <id> diag|data|maint "<name>" "<description>" args="<hint>"
//                #DPS BEGIN <id> t=<ms> / #DPS DATA <id> <key> <value> [<unit>]
//                #DPS END <id> t=<ms> n=<count> status=ok|warn|fail msg="<text>"
//                (t = millis(): exact durations even when lines arrive in one USB packet)
//                #DPS MARK "<name>" "<description>"          custom marker on the app's chart
//                #DPS SLEEP <ms> / #DPS BOOT reason=<n> / #DPS OK <cmd> / #DPS ERR "<text>"
//
// Usage:
//   void readBme280(const char *args) {           // args: "" in the duty cycle, user text on EXEC
//     dps.data("temp", bme.readTemperature(), "°C");
//   }
//   Dps150Status probeI2c(const char *args) {      // a diagnostic returns ok / warn / fail
//     int n = scanBus();
//     dps.data("devices", n);
//     return n ? Dps150Status::Ok : dps.fail("no devices");
//   }
//   static const Dps150Stage STAGES[] = {
//     {"bme280", "BME280 read", "Temperature over I2C", "oversampling", readBme280},
//   };
//   static const Dps150Command CMDS[] = {
//     {"i2c_probe", "diag", "I2C probe", "Scan the bus", "", probeI2c},
//   };
//   Dps150Link dps(Serial2);                       // (not "link" – that clashes with POSIX link())
//   dps.begin("My node", "1.0", STAGES, 1, CMDS, 1);
//   dps.run("bme280");                             // in the duty cycle: BEGIN, readBme280(""), END
//   dps.poll();                                    // serve the app's commands (call often)
//
// Lines that do not start with "#DPS" are ignored by the app's parser but shown in its log,
// so ordinary debug prints can share the same UART.

#pragma once
#include <Arduino.h>

#if defined(ESP32)
#include "esp_sleep.h"
#endif

enum class Dps150Status { Ok, Warn, Fail };

struct Dps150Stage {
  const char *id;          // short identifier, no spaces
  const char *name;        // human readable name
  const char *desc;        // what the stage does
  const char *args;        // parameters accepted on demand ("" = none), e.g. "ms"
  void (*fn)(const char *args);
};

struct Dps150Command {
  const char *id;
  const char *group;       // "diag" – component test, "data" – measurement, "maint" – service
  const char *name;
  const char *desc;
  const char *args;        // argument hint shown in the app ("" = none)
  Dps150Status (*fn)(const char *args);
};

class Dps150Link {
 public:
  explicit Dps150Link(Stream &io) : io_(io) {}

  void begin(const char *device, const char *fw, const Dps150Stage *stages, size_t stageCount,
             const Dps150Command *cmds = nullptr, size_t cmdCount = 0) {
    device_ = device;
    fw_ = fw;
    stages_ = stages;
    stageCount_ = stageCount;
    cmds_ = cmds;
    cmdCount_ = cmdCount;
  }

  // ---- reporting -----------------------------------------------------------
  void boot(int reason) { io_.printf("#DPS BOOT reason=%d\n", reason); }

  void hello() {
    io_.printf("#DPS HI \"%s\" fw=%s stages=%u\n", device_, fw_, (unsigned)stageCount_);
    for (size_t k = 0; k < stageCount_; k++)
      io_.printf("#DPS STAGE %s \"%s\" \"%s\" args=\"%s\"\n", stages_[k].id, stages_[k].name, stages_[k].desc,
                 stages_[k].args ? stages_[k].args : "");
    for (size_t k = 0; k < cmdCount_; k++)
      io_.printf("#DPS CMD %s %s \"%s\" \"%s\" args=\"%s\"\n", cmds_[k].id, cmds_[k].group, cmds_[k].name,
                 cmds_[k].desc, cmds_[k].args ? cmds_[k].args : "");
  }

  // values returned by the current stage / command (call inside its function)
  void data(const char *key, double value, const char *unit = "") {
    io_.printf("#DPS DATA %s %s %.6g %s\n", current_, key, value, unit);
  }
  void data(const char *key, long value, const char *unit = "") {
    io_.printf("#DPS DATA %s %s %ld %s\n", current_, key, value, unit);
  }
  void data(const char *key, int value, const char *unit = "") { data(key, (long)value, unit); }
  void data(const char *key, unsigned long value, const char *unit = "") {
    io_.printf("#DPS DATA %s %s %lu %s\n", current_, key, value, unit);
  }
  void data(const char *key, unsigned int value, const char *unit = "") { data(key, (unsigned long)value, unit); }
  void data(const char *key, float value, const char *unit = "") { data(key, (double)value, unit); }
  void data(const char *key, const char *text) { io_.printf("#DPS DATA %s %s \"%s\"\n", current_, key, text); }

  // custom marker on the app's live chart (also written to its CSV recordings)
  void mark(const char *name, const char *desc = "") {
    char n[48], d[96];
    quoteSafe(n, sizeof(n), name);
    quoteSafe(d, sizeof(d), desc);
    io_.printf("#DPS MARK \"%s\" \"%s\"\n", n, d);
  }

  // message for the END line; return the status, e.g.  return dps.fail("sensor not found");
  Dps150Status ok(const char *msg = "") { setMsg(msg); return Dps150Status::Ok; }
  Dps150Status warn(const char *msg) { setMsg(msg); return Dps150Status::Warn; }
  Dps150Status fail(const char *msg) { setMsg(msg); return Dps150Status::Fail; }

  // run one stage once in the duty cycle, wrapped in BEGIN/END
  bool run(const char *id, const char *args = "") {
    const Dps150Stage *s = findStage(id);
    if (!s) return false;
    begin_(s->id);
    s->fn(args);
    end_(s->id, 1, Dps150Status::Ok);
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
  size_t stageCount_ = 0;
  const Dps150Command *cmds_ = nullptr;
  size_t cmdCount_ = 0;
  char line_[128];
  size_t len_ = 0;
  bool commandMode_ = false;
  const char *current_ = "";
  char msg_[96] = "";

  const Dps150Stage *findStage(const char *id) const {
    for (size_t k = 0; k < stageCount_; k++)
      if (strcmp(stages_[k].id, id) == 0) return &stages_[k];
    return nullptr;
  }
  const Dps150Command *findCmd(const char *id) const {
    for (size_t k = 0; k < cmdCount_; k++)
      if (strcmp(cmds_[k].id, id) == 0) return &cmds_[k];
    return nullptr;
  }

  static void quoteSafe(char *dst, size_t len, const char *src) {
    strncpy(dst, src ? src : "", len - 1);
    dst[len - 1] = 0;
    for (char *p = dst; *p; p++)
      if (*p == '"') *p = '\'';        // keep the quoted field intact
  }

  void setMsg(const char *msg) { quoteSafe(msg_, sizeof(msg_), msg); }

  void begin_(const char *id) {
    current_ = id;
    msg_[0] = 0;
    io_.printf("#DPS BEGIN %s t=%lu\n", id, (unsigned long)millis());
  }

  void end_(const char *id, uint32_t n, Dps150Status st) {
    static const char *names[] = {"ok", "warn", "fail"};
    io_.printf("#DPS END %s t=%lu n=%lu status=%s msg=\"%s\"\n", id, (unsigned long)millis(), (unsigned long)n,
               names[(int)st], msg_);
    current_ = "";
  }

  bool handle(char *line) {
    if (strncmp(line, "#DPS ", 5) != 0) return false;
    char *cmd = strtok(line + 5, " ");
    char *a1 = strtok(nullptr, " ");
    char *rest = strtok(nullptr, "");          // everything after the first argument
    if (!cmd) return false;
    if (!strcmp(cmd, "HELLO")) {
      commandMode_ = true;
      hello();
    } else if (!strcmp(cmd, "EXEC") && a1) {
      const char *args = rest ? rest : "";
      if (const Dps150Command *c = findCmd(a1)) {
        begin_(c->id);
        Dps150Status st = c->fn(args);
        end_(c->id, 1, st);
      } else if (const Dps150Stage *s = findStage(a1)) {
        begin_(s->id);
        s->fn(args);
        end_(s->id, 1, Dps150Status::Ok);
      } else {
        io_.printf("#DPS ERR \"unknown command %s\"\n", a1);
      }
    } else if (!strcmp(cmd, "RUN") && a1) {
      const Dps150Stage *s = findStage(a1);
      if (!s) {
        io_.printf("#DPS ERR \"unknown stage %s\"\n", a1);
        return true;
      }
      char *ms_s = rest ? strtok(rest, " ") : nullptr;
      char *args = ms_s ? strtok(nullptr, "") : nullptr;
      uint32_t ms = ms_s ? strtoul(ms_s, nullptr, 10) : 0, n = 0, t0 = millis();
      begin_(s->id);
      do {
        s->fn(args ? args : "");
        n++;
      } while (millis() - t0 < ms);
      end_(s->id, n, Dps150Status::Ok);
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
