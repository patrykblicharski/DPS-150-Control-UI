"""MCU tab: diagnostics, measurements, service commands and per-stage energy of a microcontroller.

The firmware describes itself (#DPS STAGE / #DPS CMD …), so this tab needs no
configuration: connect the MCU's UART, greet it, and every stage it reports is
measured against the DPS-150 samples, while its commands appear grouped as
diagnostics, measurements and service. See docs/mcu_protocol.md.
"""
from __future__ import annotations

import csv
import queue
import time
from datetime import datetime

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                               QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from dps150.device import list_ports
from dps150.mcu import EventLog, Execution, Interval, Mark, McuLink, battery_estimate, charge, summarize

from . import theme as T
from .automation import AutomationTab
from .i18n import tr
from .mcu_panels import CommandPanel, DataView, ResultsTable, fmt_value
from .mcu_recorder import McuRecorder, temp_csv, write_capture
from .widgets import add_row, console_feed, dspin, ispin, mono_font, resizable_columns, with_tip

DEMO_MCU = "__demo_mcu__"
STAGE_COLORS = ["#ffc857", "#3fd0ff", "#2ee6a6", "#ff8a4c", "#a78bfa", "#ff5fa2", "#2dd4bf", "#5b8cff"]
COLS = ["stage", "count", "time", "current", "charge", "delta", "share", "per_hour"]
PER_HOUR = COLS.index("per_hour")


def _ms(s: float) -> str:
    return f"{s * 1000:.0f} ms" if s < 1 else f"{s:.2f} s"


def _ua_h(a_s: float) -> str:
    uah = a_s / 3.6 * 1000
    return f"{uah:.1f} µAh" if uah < 1000 else f"{uah / 1000:.3f} mAh"


def _ma(a: float) -> str:
    return f"{a * 1000:.2f} mA" if abs(a) < 0.01 else f"{a * 1000:.1f} mA"


class McuTab(AutomationTab):
    line_rx = Signal(float, str, object)     # t, raw line, McuMessage | None  (GUI thread)
    link_error = Signal(str)
    selective_row = Signal(str, dict)

    def __init__(self, get_device, get_samples, plot, get_dps_sim, get_dps_port=lambda: None,
                 on_capture=None, parent=None):
        super().__init__(get_device, parent)
        self.title = tr("Zdarzenia MCU")
        self.get_samples = get_samples
        self.plot = plot
        self.get_dps_sim = get_dps_sim
        self.get_dps_port = get_dps_port
        self.on_capture = on_capture or (lambda path, name: None)   # selective-test recording -> Analysis
        self._test_marks: list = []
        self.log = EventLog()
        self.link = McuLink(on_line=self._on_line_thread, on_error=self.link_error.emit)
        self._q: queue.Queue = queue.Queue()
        self.session_start: float | None = None
        self.selective: dict[str, dict] = {}
        self.per_hour_override: dict[str, float] = {}
        self._colors: dict[str, str] = {}
        self._hello_tries = 0
        self._filling = False
        self._sim_mcu = None
        self._series: dict | None = None         # running series of EXECs (see start_series)
        self._pending: dict[str, float] = {}     # command id -> time sent (timeout watch)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("Podłącz UART mikrokontrolera (np. ESP32 przez konwerter USB-UART, tylko TX/RX/GND). Aplikacja się "
                          "wita, a firmware sam przesyła listę swoich etapów z nazwami i opisami. Każdy etap zgłoszony "
                          "znacznikami BEGIN/END jest liczony na podstawie pomiarów zasilacza: czas, prąd, ładunek i udział."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        # ---------------------------------------------------------------- side
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        con = QGroupBox(tr("Połączenie z MCU"))
        cf = QFormLayout(con)
        prow = QWidget()
        pl = QHBoxLayout(prow)
        pl.setContentsMargins(0, 0, 0, 0)
        self.port = QComboBox()
        ref = with_tip(QPushButton("⟳"), tr("Odśwież listę portów"))
        ref.setFixedWidth(34)
        pl.addWidget(self.port, 1)
        pl.addWidget(ref)
        add_row(cf, tr("Port MCU"), prow, tr("Port szeregowy konwertera USB-UART podłączonego do mikrokontrolera "
                                             "(inny niż port zasilacza). W trybie Demo dostępne jest wirtualne MCU."))
        self.baud = QComboBox()
        self.baud.addItems(["115200", "230400", "460800", "921600", "57600", "9600"])
        add_row(cf, tr("Prędkość"), self.baud, tr("Prędkość UART ustawiona w firmware (Serial.begin)."))
        self.conn_btn = QPushButton(tr("Połącz z MCU"))
        self.conn_btn.setObjectName("primary")
        cf.addRow(self.conn_btn)
        brow = QHBoxLayout()
        self.hello_btn = with_tip(QPushButton(tr("👋 Przywitaj")), tr("Wysyła HELLO – firmware odpowiada nazwą urządzenia i listą "
                                                                    "etapów, a potem czeka na komendy"))
        self.cycle_btn = with_tip(QPushButton(tr("↻ Tryb normalny")), tr("Wysyła CYCLE – firmware wraca do zwykłego cyklu pracy "
                                                                       "(etapy + uśpienie). Statystyki liczą się z tego cyklu."))
        brow.addWidget(self.hello_btn)
        brow.addWidget(self.cycle_btn)
        cf.addRow(brow)
        self.dev_lbl = QLabel(tr("Nie połączono"))
        self.dev_lbl.setObjectName("muted")
        self.dev_lbl.setWordWrap(True)
        cf.addRow(self.dev_lbl)
        sl.addWidget(con)

        sel = QGroupBox(tr("Test wybiórczy"))
        sf = QFormLayout(sel)
        self.base_s = dspin(1, 60, 3, 1, 1, "s")
        self.stage_ms = ispin(300, 60000, 2000, "ms")
        add_row(sf, tr("Pomiar bazowy"), self.base_s, tr("Jak długo mierzyć prąd w spoczynku (komenda IDLE), zanim zostaną "
                                                         "uruchomione etapy. To poziom odniesienia dla Δ."))
        add_row(sf, tr("Czas na etap"), self.stage_ms, tr("Każdy etap jest wykonywany w pętli przez ten czas (komenda RUN). "
                                                          "Krótkie operacje (np. odczyt I2C) potrzebują ≥ 2 s, by zasilacz "
                                                          "zmierzył stały przyrost prądu."))
        sf.addRow(self.run_controls(tr("▶ Test wybiórczy"),
                                    tr("Pomiar bazowy, a potem każdy etap osobno: ile prądu dokłada ponad spoczynek "
                                       "i ile ładunku zużywa jedno wykonanie")))
        sl.addWidget(sel)

        bat = QGroupBox(tr("Kalkulator baterii"))
        bf = QFormLayout(bat)
        self.cap = dspin(1, 500000, 2000, 0, 100, "mAh")
        self.usable = ispin(10, 100, 80, "%")
        self.sleep_ma = dspin(0, 1000, 0, 3, 0.01, "mA", special=tr("zmierzony"))
        add_row(bf, tr("Pojemność"), self.cap, tr("Pojemność baterii zasilającej układ."))
        add_row(bf, tr("Użyteczna część"), self.usable, tr("Jaka część pojemności jest realnie dostępna. Typowo 70–85 %."))
        add_row(bf, tr("Prąd uśpienia"), self.sleep_ma, tr("Prąd w czasie, w którym nie trwa żaden etap. „zmierzony” – z "
                                                           "okresów SLEEP zgłoszonych przez firmware. Wpisz wartość, jeśli "
                                                           "jest rzędu µA (poniżej rozdzielczości zasilacza)."))
        hint = QLabel(tr("Kolumnę „Na godzinę” w tabeli możesz edytować – ile razy na godzinę wykonuje się dany etap."))
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        bf.addRow(hint)
        sl.addWidget(bat)
        sl.addStretch()
        split.addWidget(side)

        # ---------------------------------------------------------------- results (sub-tabs)
        self.sub = QTabWidget()
        self.recorder = McuRecorder(get_samples, self.on_capture, self)
        self.rec_open = with_tip(QPushButton(tr("📈 Nagrywanie czynności")),
                                 tr("Otwiera okno z wykresem zasilania na żywo: ● REC zbiera każdą czynność MCU (komendy, "
                                    "etapy, testy, znaczniki) na liście, a jej wyniki można nanieść na wykres"))
        self.rec_open.clicked.connect(self.show_recorder)
        self.sub.setCornerWidget(self.rec_open, Qt.TopRightCorner)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 8, 8, 8)
        self.result_lbl = QLabel("—")
        self.result_lbl.setFont(mono_font(18))
        self.result_lbl.setAlignment(Qt.AlignCenter)
        self.result_lbl.setStyleSheet(f"color: {T.C_OK}; background: {T.PANEL_2}; border-radius: 10px; padding: 10px;")
        with_tip(self.result_lbl, tr("Średni prąd całego układu według harmonogramu z kolumny „Na godzinę” i szacowany "
                                     "czas pracy na baterii"))
        rl.addWidget(self.result_lbl)
        self.span_lbl = QLabel("")
        self.span_lbl.setObjectName("muted")
        rl.addWidget(self.span_lbl)
        self.table = QTableWidget(0, len(COLS))
        heads = [(tr("Etap"), tr("Nazwa i opis etapu przesłane przez firmware")),
                 (tr("Wyst."), tr("Liczba wykonań w sesji")),
                 (tr("Czas"), tr("Średni czas jednego wykonania")),
                 (tr("Prąd śr."), tr("Średni prąd całego układu w czasie etapu. ⚠ – etap krótszy niż ~250 ms, wynik "
                                     "przybliżony (zasilacz mierzy ~11 razy na sekundę)")),
                 (tr("Ładunek"), tr("Ładunek zużyty przez jedno wykonanie etapu (cały układ)")),
                 (tr("Δ vs baza"), tr("O ile etap podnosi prąd ponad spoczynek – z testu wybiórczego")),
                 (tr("Udział"), tr("Jaka część całego ładunku w sesji przypada na ten etap")),
                 (tr("Na godzinę"), tr("Ile razy na godzinę wykonuje się etap – zmierzone, możesz wpisać własną wartość "
                                       "do kalkulatora baterii"))]
        self.table.setHorizontalHeaderLabels([h for h, _ in heads])
        for c, (_, tip) in enumerate(heads):
            self.table.horizontalHeaderItem(c).setToolTip(tip)
        resizable_columns(self.table, [300, 60, 80, 105, 90, 95, 70, 90])
        self.table.horizontalHeader().sectionResized.connect(lambda *_: self._fit_rows())
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(170)
        rl.addWidget(self.table, 2)
        tb = QHBoxLayout()
        self.reset_btn = with_tip(QPushButton(tr("Wyzeruj statystyki")), tr("Zaczyna nową sesję pomiarową od teraz"))
        self.show_regions = with_tip(QCheckBox(tr("Etapy na wykresie")), tr("Zaznacza etapy kolorowymi obszarami na wykresie na żywo"))
        self.show_regions.setChecked(True)
        self.copy_btn = with_tip(QPushButton(tr("Kopiuj podsumowanie")), tr("Kopiuje tabelę i wynik baterii do schowka"))
        self.export_btn = with_tip(QPushButton(tr("Eksport CSV")), tr("Zapisz tabelę etapów i listę zdarzeń z czasami"))
        tb.addWidget(self.reset_btn)
        tb.addWidget(self.show_regions)
        tb.addStretch()
        tb.addWidget(self.copy_btn)
        tb.addWidget(self.export_btn)
        rl.addLayout(tb)
        self.sub.addTab(right, tr("⚡ Energia"))
        self.sub.setTabToolTip(0, tr("Etapy cyklu pracy: czas, prąd, ładunek, udział i kalkulator baterii"))

        # diagnostics / measurements / service: commands announced by the firmware
        self.panels = {}
        specs = [("stage", tr("▶ Etapy"), tr("Uruchamianie pojedynczych etapów cyklu na żądanie, z parametrami"),
                  tr("Firmware nie zgłosił etapów (#DPS STAGE …).")),
                 ("diag", tr("🩺 Diagnostyka"), tr("Testy podzespołów zgłoszone przez firmware (status OK / WARN / FAIL)"),
                  tr("Firmware nie zgłosił komend diagnostycznych (#DPS CMD … diag …).")),
                 ("data", tr("📏 Pomiary"), tr("Komendy zbierające dane i pomiary z układu"),
                  tr("Firmware nie zgłosił komend pomiarowych (#DPS CMD … data …).")),
                 ("maint", tr("🔧 Serwis"), tr("Komendy serwisowe: informacje o urządzeniu, liczniki, restart"),
                  tr("Firmware nie zgłosił komend serwisowych (#DPS CMD … maint …)."))]
        all_specs = {"diag": (tr("▶ Uruchom wszystkie diagnostyki"),
                              tr("Wykonuje po kolei wszystkie komendy diagnostyczne (N razy lub w pętli) i podsumowuje wynik")),
                     "stage": (tr("▶ Sekwencja etapów"),
                               tr("Wykonuje po kolei wszystkie etapy z wpisanymi parametrami (N razy lub w pętli)"))}
        for group, title, tip, empty in specs:
            page = QWidget()
            pl2 = QVBoxLayout(page)
            pl2.setContentsMargins(8, 8, 8, 8)
            all_text, all_tip = all_specs.get(group, ("", ""))
            panel = CommandPanel(group, empty, all_text, all_tip)
            panel.run_requested.connect(lambda cid, a, n: self.start_series([(cid, a)], n, cid))
            panel.run_all_requested.connect(lambda n, g=group: self.run_group(g, n))
            panel.stop_requested.connect(self.stop_series)
            self.panels[group] = panel
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(panel)
            pl2.addWidget(scroll, 2 if group == "data" else 1)
            if group == "data":
                self.data_view = DataView()
                pl2.addWidget(self.data_view, 3)

                def fold(_=None, lay=pl2, dv=self.data_view):     # a folded chart gives its room to the commands
                    lay.setStretchFactor(dv, 3 if dv.chart_fold.is_expanded() else 0)
                self.data_view.chart_fold.toggled.connect(fold)
                self.data_view.table_fold.toggled.connect(fold)
            k = self.sub.addTab(page, title)
            self.sub.setTabToolTip(k, tip)

        res = QWidget()
        rsl = QVBoxLayout(res)
        rsl.setContentsMargins(8, 8, 8, 8)
        self.results = ResultsTable()
        rsl.addWidget(self.results, 1)
        rb = QHBoxLayout()
        clr = with_tip(QPushButton(tr("Wyczyść wyniki")), tr("Usuwa historię wyników i zebrane dane"))
        exp = with_tip(QPushButton(tr("Eksport CSV")), tr("Zapisz historię wyników razem z danymi"))
        clr.clicked.connect(self.clear_results)
        exp.clicked.connect(self.export_results)
        rb.addStretch()
        rb.addWidget(clr)
        rb.addWidget(exp)
        rsl.addLayout(rb)
        k = self.sub.addTab(res, tr("📋 Wyniki"))
        self.sub.setTabToolTip(k, tr("Historia wykonanych komend i etapów: status, czas, koszt energii, dane"))

        logp = QWidget()
        ll = QVBoxLayout(logp)
        ll.setContentsMargins(8, 8, 8, 8)
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(4000)
        with_tip(self.console, tr("Log z mikrokontrolera z czasem odbioru. Linie protokołu #DPS są wyróżnione."))
        ll.addWidget(self.console)
        k = self.sub.addTab(logp, tr("⌨ Log"))
        self.sub.setTabToolTip(k, tr("Surowy log z UART mikrokontrolera"))

        split.addWidget(self.sub)
        split.setSizes([320, 900])
        split.setStretchFactor(1, 1)

        ref.clicked.connect(self.refresh_ports)
        self.conn_btn.clicked.connect(self.toggle_link)
        self.hello_btn.clicked.connect(self.greet)
        self.cycle_btn.clicked.connect(lambda: self.link.send("CYCLE"))
        self.reset_btn.clicked.connect(self.reset_session)
        self.copy_btn.clicked.connect(self.copy_summary)
        self.export_btn.clicked.connect(self.export)
        self.table.itemChanged.connect(self._item_changed)
        for w in (self.cap, self.usable, self.sleep_ma):
            w.valueChanged.connect(lambda *_: self.refresh_stats())
        self.line_rx.connect(self._on_line)
        self.link_error.connect(self._on_link_error)
        self.selective_row.connect(self._on_selective)
        self._hello_timer = QTimer(self, interval=1000, timeout=self._hello_tick)
        self._stats_timer = QTimer(self, interval=1000, timeout=self._tick)
        self._stats_timer.start()
        self.refresh_ports()
        self._set_link_ui(False)

    # ---------------------------------------------------------------- connection
    def refresh_ports(self):
        cur = self.port.currentData()
        self.port.clear()
        if self.get_dps_sim():                       # demo: the virtual MCU comes first
            self.port.addItem(tr("🧪 Demo – wirtualne MCU"), DEMO_MCU)
        dps_port = self.get_dps_port()
        for dev, desc in list_ports():
            if dev == dps_port:                      # never offer the supply's own port
                continue
            self.port.addItem(f"{dev} – {desc}", dev)
        k = self.port.findData(cur)
        # in demo mode always start from the virtual MCU – a remembered real port could be anything
        self.port.setCurrentIndex(0 if self.get_dps_sim() or k < 0 else k)

    def toggle_link(self):
        if self.link.connected:
            self.disconnect_link()
            return
        port = self.port.currentData()
        if not port:
            return
        try:
            if port == DEMO_MCU:
                from dps150.mcu_sim import SimulatedMcu
                sim = self.get_dps_sim()
                if not sim:
                    raise RuntimeError(tr("Wirtualne MCU wymaga zasilacza w trybie Demo."))
                self._sim_mcu = SimulatedMcu(sim)
                self.link.open(transport=self._sim_mcu)
            else:
                self.link.open(port, int(self.baud.currentText()))
        except Exception as e:
            QMessageBox.critical(self, tr("Błąd połączenia"), tr("Nie udało się otworzyć {p}:\n{e}", p=port, e=e))
            return
        self.log.device = ""
        self.reset_session()
        self._set_link_ui(True)
        self.greet()

    def disconnect_link(self):
        self.stop()
        self._hello_timer.stop()
        self.link.close()
        if self._sim_mcu:
            self._sim_mcu.close()
            self._sim_mcu = None
        self._set_link_ui(False)

    def _set_link_ui(self, on: bool):
        self.conn_btn.setText(tr("Rozłącz MCU") if on else tr("Połącz z MCU"))
        self.conn_btn.setObjectName("danger" if on else "primary")
        self.conn_btn.style().unpolish(self.conn_btn)
        self.conn_btn.style().polish(self.conn_btn)
        for w in (self.hello_btn, self.cycle_btn):
            w.setEnabled(on)
        for p in self.panels.values():
            p.set_enabled(on)
        self.port.setEnabled(not on)
        self.baud.setEnabled(not on)
        if not on:
            self.dev_lbl.setText(tr("Nie połączono"))

    def greet(self):
        """Say HELLO until the firmware answers (it may be asleep for a few seconds)."""
        self._hello_tries = 0
        self.dev_lbl.setText(tr("Witam się z MCU…"))
        self._hello_tick()
        self._hello_timer.start()

    def _hello_tick(self):
        if not self.link.connected or self._hello_tries >= 30:
            self._hello_timer.stop()
            if self.link.connected and not self.log.device:
                self.dev_lbl.setText(tr("Brak odpowiedzi na HELLO – czy firmware używa protokołu #DPS i prędkość się zgadza?"))
            return
        from dps150 import __version__
        self._hello_tries += 1
        self.link.send("HELLO", __version__)

    def _on_link_error(self, msg):
        self.disconnect_link()
        QMessageBox.warning(self, tr("Połączenie z MCU przerwane"), msg)

    # ---------------------------------------------------------------- incoming lines
    def _on_line_thread(self, t, line, msg):
        if msg is not None and self.running:
            self._q.put(msg)
        self.line_rx.emit(t, line, msg)

    def _on_line(self, t, line, msg):
        ts = datetime.fromtimestamp(t).strftime("%H:%M:%S.%f")[:-3]
        if msg is None:
            h = f"<span style='color:{T.MUTED}'>{ts}</span> {_html(line)}"
            self.console.appendHtml(h)
            console_feed().line.emit("mcu", h)
            return
        col = {"BEGIN": T.C_OK, "END": T.C_OK, "SLEEP": T.C_VIOLET, "BOOT": T.C_WARN,
               "ERR": T.C_BAD, "MARK": T.C_FUCHSIA}.get(msg.kind, T.C_I)
        h = f"<span style='color:{T.MUTED}'>{ts}</span> <b style='color:{col}'>{_html(line)}</b>"
        self.console.appendHtml(h)
        console_feed().line.emit("mcu", h)
        # the selective test's RUN loops must not distort the duty-cycle statistics
        if msg.kind in ("BEGIN", "END") and self.running:
            return
        res = self.log.feed(msg)
        if msg.kind == "HI":
            self._hello_timer.stop()
            self.dev_lbl.setText(tr("Połączono: {d} · firmware {f}", d=self.log.device, f=self.log.fw or "?"))
        if msg.kind in ("STAGE", "CMD"):
            # every panel filters its own group out of the full list (stages + commands)
            items = list(self.log.stages.values()) + list(self.log.commands.values())
            for p in self.panels.values():
                p.set_commands(items)
            if msg.kind == "STAGE":
                self.refresh_stats()
        elif msg.kind == "DATA":
            self.data_view.update(self.log.data, self.log.name_of)
        elif msg.kind == "ERR" and self._series:
            # the firmware rejected the current command: book it as a failure and carry on
            cid = self._series["items"][self._series["idx"]][0]
            self._pending.pop(cid, None)
            ex = Execution(cid, msg.t, msg.t, "fail", msg.args[0] if msg.args else "ERR", [], "", measured=False)
            self.log.executions.append(ex)
            self._on_execution(ex)
        if isinstance(res, Interval):
            if self.show_regions.isChecked():
                self.plot.add_region(res.t0, res.t1, self.log.name_of(res.stage), self._color(res.stage))
            if self.recorder.recording:
                data = []
                for p in reversed(self.log.data):            # the stage's DATA lines arrive just before END
                    if p.t < res.t0 - 0.001:
                        break
                    if p.source == res.stage:
                        data.append(p)
                self.recorder.add_interval(res, self.log.name_of(res.stage), data[::-1])
        elif isinstance(res, Execution):
            self._on_execution(res)
        elif isinstance(res, Mark):
            self.plot.add_marker(res.name, res.t, res.desc, T.C_FUCHSIA)
            self.recorder.add_mark(res)

    # ---------------------------------------------------------------- commands
    def exec_command(self, cid: str, args: str = ""):
        if not self.link.connected or not self.log.device:
            QMessageBox.information(self, tr("Brak MCU"), tr("Połącz się z MCU i przywitaj – firmware musi przesłać listę komend."))
            return
        self.log.note_exec(cid, args)
        self._pending[cid] = time.time()
        obj = self.log.commands.get(cid) or self.log.stages.get(cid)
        if obj:
            self.panels[obj.group].set_busy(cid)
        self.link.send("EXEC", cid, *args.split())

    def _on_execution(self, ex):
        self._pending.pop(ex.id, None)
        self.results.add(ex, self.log.name_of(ex.id))
        self.recorder.add_execution(ex, self.log.name_of(ex.id))
        sr = self._series
        in_series = sr is not None and ex.id == sr["items"][sr["idx"]][0]
        if in_series:
            sr["runs"].setdefault(ex.id, []).append(ex)
        obj = self.log.commands.get(ex.id) or self.log.stages.get(ex.id)
        if obj:
            self.panels[obj.group].show_result(ex, sr["runs"].get(ex.id) if in_series else None)
        if in_series:
            self._series_next()

    # ---------------------------------------------------------------- series (N times / loop)
    def run_group(self, group: str, reps: int):
        """All diagnostics, or the whole stage sequence, one after another – N times or in a loop."""
        if group == "stage":
            items = [(sid, self.panels["stage"].args_of(sid)) for sid in self.log.stages]
        else:
            items = [(c.id, self.panels[group].args_of(c.id)) for c in self.log.commands.values() if c.group == group]
        if items:
            self.start_series(items, reps, "__all__", group)

    def start_series(self, items, reps: int, running: str, group: str | None = None):
        """Execute ``items`` [(id, args)] in order, ``reps`` times (0 = until stopped); every EXEC
        waits for the answer of the previous one."""
        if not self.link.connected or not self.log.device:
            QMessageBox.information(self, tr("Brak MCU"), tr("Połącz się z MCU i przywitaj – firmware musi przesłać listę komend."))
            return
        if self._series:
            self.stop_series()
        first = self.log.commands.get(items[0][0]) or self.log.stages.get(items[0][0])
        group = group or (first.group if first else "diag")
        self._series = {"items": items, "reps": reps, "rep": 0, "idx": 0, "runs": {}, "group": group,
                        "stop": False, "t0": time.time()}
        self.panels[group].set_running(running)
        self._series_label()
        self._series_send()

    def stop_series(self):
        if self._series:
            self._series["stop"] = True            # finishes when the command in flight answers
            self._series_label()
            if not self._pending:
                self._series_end()

    def _series_send(self):
        sr = self._series
        cid, args = sr["items"][sr["idx"]]
        self.exec_command(cid, args)

    def _series_next(self):
        sr = self._series
        sr["idx"] += 1
        if sr["idx"] >= len(sr["items"]):
            sr["idx"] = 0
            sr["rep"] += 1
        done = sr["stop"] or (sr["reps"] and sr["rep"] >= sr["reps"]) or not self.link.connected
        self._series_label()
        if done:
            self._series_end()
        else:
            QTimer.singleShot(0, self._series_send)

    def _series_end(self):
        sr, self._series = self._series, None
        if sr:
            self.panels[sr["group"]].set_running(None)
            self._series_label(sr, final=True)

    def _series_label(self, sr=None, final=False):
        sr = sr or self._series
        panel = self.panels.get(sr["group"]) if sr else None
        if not panel or panel.all_btn is None:
            return
        runs = [r for lst in sr["runs"].values() for r in lst]
        cnt = {s: sum(1 for r in runs if r.status == s) for s in ("ok", "warn", "fail")}
        col = T.C_BAD if cnt["fail"] else (T.C_WARN if cnt["warn"] else T.C_OK)
        current = sr["rep"] if final else sr["rep"] + 1          # pass in progress (1-based)
        if sr["reps"]:
            current = min(current, sr["reps"])
        total = str(sr["reps"]) if sr["reps"] else "∞"
        state = tr("zakończono") if final else (tr("zatrzymywanie…") if sr["stop"] else tr("w toku"))
        panel.summary.setText(f"<b style='color:{col}'>" + tr("{ok} OK · {warn} WARN · {fail} FAIL", **cnt) + "</b>"
                              f" <span style='color:{T.MUTED}'>· " + tr("przebieg {r}/{n}", r=current, n=total)
                              + f" · {state}</span>")

    def _tick(self):
        self.refresh_stats()
        t, i = self._samples()

        def q_text(t0, t1):
            if not len(t) or t[-1] < t1 + 0.3:       # samples of that window still arriving
                return None if self.get_device() and self.get_device().connected else "—"
            return _ua_h(charge(t, i, t0, t1))
        self.results.update_charges(q_text)
        now = time.time()
        for cid, ts in list(self._pending.items()):     # commands that never answered
            if now - ts > 20:
                self._pending.pop(cid)
                ex = Execution(cid, ts, now, "fail", tr("brak odpowiedzi w ciągu 20 s"), [], "", measured=False)
                self.log.executions.append(ex)
                self._on_execution(ex)

    def clear_results(self):
        self.log.clear_results()
        self.results.clear_all()
        self.data_view.update([], self.log.name_of)

    def export_results(self):
        name = f"dps150_mcu_results_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Eksport CSV"), name, "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["end_time", "id", "name", "args", "status", "duration_ms", "charge", "msg"])
            for ex, nm, q in reversed(self.results.entries):
                w.writerow([datetime.fromtimestamp(ex.t1).isoformat(timespec="milliseconds"), ex.id, nm, ex.args,
                            ex.status, f"{(ex.t1 - ex.t0) * 1000:.0f}", q or "", ex.msg])
            w.writerow([])
            w.writerow(["time", "source", "key", "value", "unit"])
            for p in self.log.data:
                w.writerow([datetime.fromtimestamp(p.t).isoformat(timespec="milliseconds"), p.source, p.key,
                            p.value, p.unit])

    def _color(self, sid):
        if sid not in self._colors:
            self._colors[sid] = STAGE_COLORS[len(self._colors) % len(STAGE_COLORS)]
        return self._colors[sid]

    # ---------------------------------------------------------------- statistics
    def reset_session(self):
        self.session_start = time.time()
        self.log.clear_measurements()
        self.per_hour_override.clear()
        self.refresh_stats()

    def _samples(self):
        d = np.array(self.get_samples(), copy=True)
        return (d[:, 0], d[:, 2]) if len(d) else (np.array([]), np.array([]))

    def refresh_stats(self):
        t, i = self._samples()
        s = summarize(self.log, t, i, self.session_start) if len(t) > 1 else None
        self._summary = s
        rows = []          # (sid, name, desc, StageStat | None)
        for sid, st in self.log.stages.items():
            stat = next((x for x in s.stages if x.id == sid), None) if s else None
            rows.append((sid, st.name, st.desc, stat))
        if s and s.sleep:
            rows.append(("_sleep", tr("💤 Uśpienie"), tr("Okresy SLEEP zgłoszone przez firmware"), s.sleep))
        if s and s.other:
            rows.append(("_other", tr("⋯ Poza etapami"), tr("Start, oczekiwanie i wszystko, czego firmware nie oznaczył"),
                         s.other))
        span_h = s.span_s / 3600 if s and s.span_s > 0 else 0
        self._filling = True
        self.table.setRowCount(len(rows))
        per_exec = []
        for r, (sid, name, desc, stat) in enumerate(rows):
            sel = self.selective.get(sid, {})
            vals = [f"{name} – {desc}" if desc else name, "—", "—", "—", "—", "—", "—", "—"]
            if stat and stat.time_s > 0:
                vals[1] = str(stat.count) if not sid.startswith("_") else "—"
                vals[2] = _ms(stat.time_per_exec) if not sid.startswith("_") else _ms(stat.time_s)
                vals[3] = _ma(stat.mean_current) + (" ⚠" if stat.short else "")
                vals[4] = _ua_h(stat.charge_per_exec) if not sid.startswith("_") else _ua_h(stat.charge_as)
                vals[6] = f"{100 * stat.charge_as / s.total_charge_as:.1f} %" if s.total_charge_as > 0 else "—"
            elif sel:
                vals[2] = _ms(sel["time_exec"])
                vals[3] = _ma(sel["mean"])
                vals[4] = _ua_h(sel["gross_exec"])
            if sel:
                vals[5] = "+" + _ma(sel["delta"]) if sel["delta"] >= 0 else _ma(sel["delta"])
            # executions per hour: measured or user override
            if not sid.startswith("_"):
                measured = stat.count / span_h if stat and span_h > 0 else 0.0
                f = self.per_hour_override.get(sid, measured)
                vals[PER_HOUR] = f"{f:.1f}"
                q_exec = stat.charge_per_exec if stat and stat.count else sel.get("gross_exec", 0.0)
                d_exec = stat.time_per_exec if stat and stat.count else sel.get("time_exec", 0.0)
                if q_exec and f:
                    per_exec.append((q_exec, d_exec, f))
            elif sid == "_sleep":
                vals[PER_HOUR] = tr("reszta")
            for c, v in enumerate(vals):
                it = QTableWidgetItem("" if c == 0 else v)      # column 0 is drawn by a rich-text label
                it.setData(Qt.UserRole + 1, v)
                if c == PER_HOUR and not sid.startswith("_"):
                    it.setFlags(it.flags() | Qt.ItemIsEditable)
                    it.setForeground(QColor(T.C_I if sid in self.per_hour_override else T.TEXT))
                else:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if c >= 1:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                it.setData(Qt.UserRole, sid)
                self.table.setItem(r, c, it)
            col = self._color(sid) if not sid.startswith("_") else T.MUTED
            last = self.log.last_data.get(sid, {})
            last_txt = " · ".join(f"{k} {fmt_value(v, u)}" for k, (v, u) in list(last.items())[:4])
            cell = QLabel(f"<b style='color:{col}'>{_html(name)}</b>"
                          + (f"<br><span style='color:{T.MUTED}; font-size:8.5pt'>{_html(desc)}</span>" if desc else "")
                          + (f"<br><span style='color:{T.C_TEAL}; font-size:8.5pt'>{_html(last_txt)}</span>" if last_txt else ""))
            cell.setWordWrap(True)
            cell.setContentsMargins(6, 3, 6, 3)
            cell.setToolTip(f"<b>{_html(name)}</b><br>{_html(desc)}<br><i>id: {sid}</i>")
            self.table.setCellWidget(r, 0, cell)
        self._fit_rows()
        self._filling = False
        # battery estimate
        sleep_a = self.sleep_ma.value() / 1000 if self.sleep_ma.value() > 0 else \
            (s.sleep.mean_current if s and s.sleep else 0.0)
        other_q_h = (s.other.charge_as / span_h) if s and s.other and span_h > 0 and not self.per_hour_override else 0.0
        if per_exec or sleep_a:
            i_avg, life, awake = battery_estimate(per_exec, sleep_a, other_q_h, self.cap.value(), self.usable.value() / 100)
            self._battery = (i_avg, life, awake)
            life_txt = "∞" if life == float("inf") else tr("≈ {h} h ({d} dni)", h=f"{life:,.1f}", d=f"{life / 24:,.1f}")
            self.result_lbl.setText(tr("Średnio {i} · {life}", i=_ma(i_avg), life=life_txt))
        else:
            self._battery = None
            self.result_lbl.setText("—")
        if s:
            self.span_lbl.setText(tr("Sesja {s} · {n} wykonań etapów · średni prąd zmierzony {i}",
                                     s=_ms(s.span_s), n=sum(x.count for x in s.stages), i=_ma(s.mean_current)))

    def _fit_rows(self):
        w = max(120, self.table.columnWidth(0) - 4)
        for r in range(self.table.rowCount()):
            cell = self.table.cellWidget(r, 0)
            h = cell.heightForWidth(w) if cell else 30
            self.table.setRowHeight(r, max(34, h + 16))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._fit_rows)

    def _item_changed(self, it):
        if self._filling or it.column() != PER_HOUR:
            return
        sid = it.data(Qt.UserRole)
        try:
            self.per_hour_override[sid] = max(0.0, float(it.text().replace(",", ".")))
        except ValueError:
            self.per_hour_override.pop(sid, None)
        QTimer.singleShot(0, self.refresh_stats)

    # ---------------------------------------------------------------- selective test
    def start(self) -> bool:
        if not self.link.connected or not self.log.stages:
            QMessageBox.information(self, tr("Brak MCU"), tr("Połącz się z MCU i przywitaj – firmware musi przesłać listę etapów."))
            return False
        dev = self.get_device()
        if dev and dev.connected and not dev.state.get("output"):
            QMessageBox.information(self, tr("Wyjście wyłączone"), tr("Włącz wyjście zasilacza, aby zasilić układ."))
            return False
        self.selective.clear()
        while not self._q.empty():
            self._q.get_nowait()
        self._test_t0 = time.time()
        self._test_marks = []
        self.plot.add_marker(tr("Test wybiórczy"), self._test_t0, tr("pomiar bazowy"), T.C_FUCHSIA)
        return self.launch(self._run_selective, self.base_s.value(), self.stage_ms.value(), list(self.log.stages))

    def _wait_msg(self, kind, sid=None, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end and not self.stopped():
            try:
                m = self._q.get(timeout=0.1)
            except queue.Empty:
                continue
            if m.kind == kind and (sid is None or (m.args and m.args[0] == sid)):
                return m
            if m.kind == "BOOT":
                return m
        return None

    def _window_current(self, t0, t1):
        time.sleep(0.35)                     # let the last samples of the window arrive
        t, i = self._samples()
        return charge(t, i, t0, t1) / (t1 - t0) if t1 > t0 and len(t) > 1 else 0.0

    def _run_selective(self, dev, base_s, stage_ms, sids):
        total = len(sids) + 1
        self.link.send("IDLE")
        self._wait_msg("OK", timeout=3)
        self.status.emit(tr("Pomiar bazowy ({s} s)…", s=f"{base_s:g}"))
        if not self.wait(1.0):
            return None
        tb0 = time.time()
        if not self.wait(base_s):
            return None
        base = self._window_current(tb0, time.time())
        self.selective_row.emit("_base", {"mean": base})
        self.progress.emit(1, total)
        for k, sid in enumerate(sids, 2):
            if self.stopped():
                return None
            self.status.emit(tr("Etap {s}: {k}/{n}", s=sid, k=k - 1, n=len(sids)))
            self.link.send("RUN", sid, stage_ms)
            b = self._wait_msg("BEGIN", sid, timeout=5)
            e = self._wait_msg("END", sid, timeout=stage_ms / 1000 + 15) if b and b.kind == "BEGIN" else None
            if not b or not e or b.kind != "BEGIN" or e.kind != "END":
                self.status.emit(tr("Etap {s}: brak odpowiedzi (MCU zrestartował się lub nie zna etapu)", s=sid))
                continue
            n = max(1, int(e.kv.get("n", 1)))
            dur = e.t - b.t
            self._test_marks.append((b.t, self.log.name_of(sid), tr("{n}× w pętli", n=n)))
            mean = self._window_current(b.t, e.t)
            self.selective_row.emit(sid, {"mean": mean, "delta": mean - base, "time_exec": dur / n,
                                          "gross_exec": mean * dur / n, "net_exec": (mean - base) * dur / n, "n": n})
            self.progress.emit(k, total)
        self.link.send("IDLE")
        return tr("Test wybiórczy zakończony – prąd bazowy {b}", b=_ma(base))

    def on_finished(self, msg):
        # the test runs in command mode, which the accounting already leaves out
        self.refresh_stats()
        for t, name, desc in self._test_marks:
            self.plot.add_marker(name, t, desc, T.C_FUCHSIA)
        self.recorder.add_test(self._test_t0, time.time(),
                               [(self._test_t0, tr("Test wybiórczy"), tr("pomiar bazowy"))] + self._test_marks)
        QTimer.singleShot(600, self._capture_test)          # let the last samples arrive

    def _capture_test(self):
        """Cut the test out of the live chart, save it as a temporary CSV and open it in Analysis."""
        d = np.array(self.get_samples(), copy=True)
        t0, t1 = getattr(self, "_test_t0", time.time()) - 1.0, time.time()
        if not len(d):
            return
        d = d[(d[:, 0] >= t0) & (d[:, 0] <= t1)]
        if len(d) < 2:
            return
        stamp = datetime.now()
        path = temp_csv("selective_test")
        marks = [(t, f"{n}: {ds}" if ds else n) for t, n, ds in
                 [(self._test_t0, tr("Test wybiórczy"), tr("pomiar bazowy"))] + self._test_marks]
        write_capture(path, d, marks)
        self.last_capture = path
        self.on_capture(path, tr("Test wybiórczy {t}", t=stamp.strftime("%H:%M:%S")))
        self.status_lbl.setText(self.status_lbl.text() + "\n" + tr("Przebieg zapisany: {p} – otwarty w Analizie", p=path))

    def _on_selective(self, sid, data):
        if sid != "_base":
            self.selective[sid] = data
        self.refresh_stats()

    # ---------------------------------------------------------------- export
    def _table_rows(self):
        rows = []
        for r in range(self.table.rowCount()):
            rows.append([str(self.table.item(r, c).data(Qt.UserRole + 1)) if self.table.item(r, c) else ""
                         for c in range(len(COLS))])
        return rows

    def copy_summary(self):
        heads = [self.table.horizontalHeaderItem(c).text() for c in range(len(COLS))]
        lines = [tr("Podsumowanie zużycia – {d}", d=self.log.device or "MCU"), self.span_lbl.text(), self.result_lbl.text(), "",
                 "\t".join(heads)] + ["\t".join(r) for r in self._table_rows()]
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.status_lbl.setText(tr("Podsumowanie skopiowane do schowka"))

    def export(self):
        name = f"dps150_mcu_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Eksport CSV"), name, "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([self.table.horizontalHeaderItem(c).text() for c in range(len(COLS))])
            w.writerows(self._table_rows())
            w.writerow([])
            w.writerow(["stage", "name", "begin_unix_s", "end_unix_s", "duration_s", "n"])
            for iv in self.log.intervals:
                st = self.log.stages.get(iv.stage)
                w.writerow([iv.stage, st.name if st else "", f"{iv.t0:.3f}", f"{iv.t1:.3f}", f"{iv.t1 - iv.t0:.3f}", iv.n])

    def show_recorder(self):
        self.recorder.show()
        self.recorder.raise_()
        self.recorder.activateWindow()

    def shutdown(self):
        self._series = None
        self.recorder.stop()
        self.recorder.close()
        self.disconnect_link()


def _html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
