"""Power profiler (battery-life estimate) and smoke-test tabs."""
from __future__ import annotations

import csv
import time
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from dps150.analysis import analyse, average_with_idle_override, battery_life_h

from . import theme as T
from .automation import AutomationTab
from .battery_tabs import _value_grid
from .i18n import tr
from .widgets import add_row, dspin, ispin, mono_font, with_tip


# =============================================================================
class ProfilerTab(QWidget):
    """Records the current drawn by a device and estimates battery life."""

    def __init__(self, get_buffer, parent=None):
        super().__init__(parent)
        self.get_buffer = get_buffer          # callable → np.ndarray [t, V, I, P] of the live chart
        self.recording = False
        self._rec: list = []
        self._t_end = 0.0
        self.data = np.zeros((0, 4))
        self.result = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("Nagraj kilka cykli pracy urządzenia (np. wybudzenie → pomiar → wysyłka → uśpienie). "
                          "Profiler podzieli przebieg na fazę aktywną i spoczynkową, policzy średni prąd i oszacuje "
                          "czas pracy na baterii. Uwaga: zasilacz mierzy prąd z rozdzielczością ~1 mA, więc prąd "
                          "uśpienia rzędu µA wpisz ręcznie."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        rec = QGroupBox(tr("Nagranie"))
        rf = QFormLayout(rec)
        self.duration = ispin(0, 86400, 30, "s", special=tr("ręcznie"))
        add_row(rf, tr("Czas nagrania"), self.duration, tr("Nagranie zatrzyma się samo po tym czasie. „ręcznie” – do kliknięcia Stop. "
                                                            "Obejmij co najmniej kilka pełnych cykli pracy."))
        row = QHBoxLayout()
        self.rec_btn = with_tip(QPushButton(tr("● Nagrywaj")), tr("Zbiera próbki prądu z zasilacza (wyjście musi być włączone)"))
        self.rec_btn.setObjectName("primary")
        self.buf_btn = with_tip(QPushButton(tr("Z wykresu")), tr("Analizuj ostatnie N sekund z wykresu na żywo (N = czas nagrania, "
                                                                  "a dla „ręcznie” – cały bufor)"))
        row.addWidget(self.rec_btn)
        row.addWidget(self.buf_btn)
        rf.addRow(row)
        self.rec_lbl = QLabel(tr("Gotowy"))
        self.rec_lbl.setWordWrap(True)
        self.rec_lbl.setObjectName("muted")
        rf.addRow(self.rec_lbl)
        sl.addWidget(rec)

        an = QGroupBox(tr("Analiza"))
        af = QFormLayout(an)
        self.auto_thr = with_tip(QCheckBox(tr("Automatyczny próg")), tr("Próg wyznaczany w połowie między typowym prądem spoczynku a aktywności"))
        self.auto_thr.setChecked(True)
        self.thr = dspin(0, 5100, 10, 1, 1, "mA")
        af.addRow(self.auto_thr)
        add_row(af, tr("Próg aktywności"), self.thr, tr("Prąd powyżej progu = faza aktywna, poniżej = spoczynek. "
                                                         "Możesz też przeciągnąć przerywaną linię na wykresie."))
        sl.addWidget(an)

        bat = QGroupBox(tr("Bateria"))
        bf = QFormLayout(bat)
        self.cap = dspin(1, 500000, 2000, 0, 100, "mAh")
        self.usable = ispin(10, 100, 80, "%")
        self.sleep_ua = dspin(0, 100000, 0, 1, 1, "µA", special=tr("zmierzony"))
        add_row(bf, tr("Pojemność"), self.cap, tr("Nominalna pojemność baterii zasilającej urządzenie."))
        add_row(bf, tr("Użyteczna część"), self.usable, tr("Jaka część pojemności jest realnie dostępna (napięcie odcięcia, temperatura, "
                                                            "starzenie). Typowo 70–85 %."))
        add_row(bf, tr("Prąd uśpienia"), self.sleep_ua, tr("Zastępuje zmierzony prąd fazy spoczynkowej. Podaj wartość z karty katalogowej "
                                                            "lub z miernika µA – zasilacz nie zmierzy tak małych prądów."))
        sl.addWidget(bat)
        b2 = QHBoxLayout()
        self.copy_btn = with_tip(QPushButton(tr("Kopiuj raport")), tr("Kopiuje wyniki do schowka jako tekst"))
        self.export_btn = with_tip(QPushButton(tr("Eksport CSV")), tr("Zapisz nagrane próbki"))
        b2.addWidget(self.copy_btn)
        b2.addWidget(self.export_btn)
        sl.addLayout(b2)
        sl.addStretch()
        split.addWidget(side)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.life_lbl = QLabel("—")
        self.life_lbl.setFont(mono_font(20))
        self.life_lbl.setAlignment(Qt.AlignCenter)
        self.life_lbl.setStyleSheet(f"color: {T.C_OK}; background: {T.PANEL_2}; border-radius: 10px; padding: 10px;")
        with_tip(self.life_lbl, tr("Szacowany czas pracy na baterii przy zmierzonym profilu"))
        rl.addWidget(self.life_lbl)
        grid, self.vals = _value_grid([
            ("i_avg", tr("Średni prąd"), tr("Średnia ważona czasem z całego nagrania")),
            ("i_avg_ovr", tr("Średni prąd (z uśpieniem)"), tr("Średnia po podstawieniu ręcznego prądu uśpienia")),
            ("i_max", tr("Prąd szczytowy"), ""), ("p_avg", tr("Średnia moc"), ""),
            ("i_active", tr("Prąd w fazie aktywnej"), ""), ("i_idle", tr("Prąd w spoczynku (zmierzony)"), ""),
            ("duty", tr("Wypełnienie"), tr("Jaki procent czasu urządzenie jest aktywne")),
            ("cycles", tr("Cykle"), tr("Liczba wykrytych faz aktywnych")),
            ("period", tr("Okres cyklu"), tr("Średni czas między początkami kolejnych faz aktywnych")),
            ("active_len", tr("Długość fazy aktywnej"), ""),
            ("per_cycle", tr("Ładunek na cykl"), ""), ("charge", tr("Ładunek / energia"), ""),
        ])
        rl.addLayout(grid)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setLabel("bottom", tr("czas"), units="s")
        self.plot.setLabel("left", tr("Prąd"), units="A", color=T.C_I)
        self.curve = self.plot.plot(pen=pg.mkPen(T.C_I, width=1.5), stepMode=None)
        self.thr_line = pg.InfiniteLine(angle=0, movable=True, pen=pg.mkPen(T.C_WARN, width=1.5, style=Qt.DashLine),
                                        label=tr("próg"), labelOpts={"color": T.C_WARN, "position": 0.05})
        self.plot.addItem(self.thr_line)
        self.regions: list = []
        rl.addWidget(self.plot, 1)
        split.addWidget(right)
        split.setSizes([360, 700])

        self.rec_btn.clicked.connect(self.toggle_record)
        self.buf_btn.clicked.connect(self.from_buffer)
        for w in (self.cap, self.usable, self.sleep_ua):
            w.valueChanged.connect(lambda *_: self._show())
        self.thr.valueChanged.connect(lambda *_: (not self.auto_thr.isChecked()) and self.analyse())
        self.auto_thr.toggled.connect(lambda on: (self.thr.setEnabled(not on), self.analyse()))
        self.thr.setEnabled(False)
        self.thr_line.sigPositionChangeFinished.connect(self._line_moved)
        self.copy_btn.clicked.connect(self.copy_report)
        self.export_btn.clicked.connect(self.export)
        self._timer = QTimer(self, interval=500, timeout=self._tick)

    # ---------------------------------------------------------------- recording
    def toggle_record(self):
        if self.recording:
            self._finish()
            return
        self._rec = []
        self.recording = True
        self._t_end = time.time() + self.duration.value() if self.duration.value() else 0
        self.rec_btn.setText(tr("■ Stop"))
        self.rec_btn.setObjectName("danger")
        self.rec_btn.style().unpolish(self.rec_btn); self.rec_btn.style().polish(self.rec_btn)
        self._timer.start()

    def add_sample(self, t, v, i, p):
        if self.recording:
            self._rec.append((t, v, i, p))

    def _tick(self):
        n = len(self._rec)
        if self._t_end:
            self.rec_lbl.setText(tr("Nagrywanie… {n} próbek, zostało {s} s", n=n, s=max(0, int(self._t_end - time.time()))))
            if time.time() >= self._t_end:
                self._finish()
        else:
            self.rec_lbl.setText(tr("Nagrywanie… {n} próbek", n=n))
        if n > 2:
            d = np.array(self._rec)
            self.curve.setData(d[:, 0] - d[0, 0], d[:, 2])

    def _finish(self):
        self.recording = False
        self._timer.stop()
        self.rec_btn.setText(tr("● Nagrywaj"))
        self.rec_btn.setObjectName("primary")
        self.rec_btn.style().unpolish(self.rec_btn); self.rec_btn.style().polish(self.rec_btn)
        self.data = np.array(self._rec) if self._rec else np.zeros((0, 4))
        self.rec_lbl.setText(tr("Nagrano {n} próbek", n=len(self.data)))
        self.analyse()

    def from_buffer(self):
        d = self.get_buffer()
        if not len(d):
            self.rec_lbl.setText(tr("Wykres jest pusty"))
            return
        n = self.duration.value()
        self.data = d[d[:, 0] >= d[-1, 0] - n].copy() if n else d.copy()
        self.rec_lbl.setText(tr("Pobrano {n} próbek z wykresu", n=len(self.data)))
        self.analyse()

    # ---------------------------------------------------------------- analysis
    def _line_moved(self):
        self.auto_thr.setChecked(False)
        self.thr.blockSignals(True)
        self.thr.setValue(max(0.0, self.thr_line.value() * 1000))
        self.thr.blockSignals(False)
        self.analyse()

    def analyse(self):
        d = self.data
        if len(d) < 3:
            return
        t = d[:, 0] - d[0, 0]
        thr = None if self.auto_thr.isChecked() else self.thr.value() / 1000
        self.result = analyse(t, d[:, 1], d[:, 2], thr)
        if self.auto_thr.isChecked():
            self.thr.blockSignals(True)
            self.thr.setValue(self.result.threshold * 1000)
            self.thr.blockSignals(False)
        self.curve.setData(t, d[:, 2])
        self.thr_line.setValue(self.result.threshold)
        for r in self.regions:
            self.plot.removeItem(r)
        self.regions = []
        for a, b in self.result.active_spans[:300]:
            reg = pg.LinearRegionItem((a, b), movable=False, brush=pg.mkBrush(255, 200, 87, 40), pen=pg.mkPen(None))
            reg.setZValue(-10)
            self.plot.addItem(reg)
            self.regions.append(reg)
        self._show()

    def _idle_override(self):
        return self.sleep_ua.value() / 1e6 if self.sleep_ua.value() > 0 else None

    def _show(self):
        pr = self.result
        if not pr:
            return
        ovr = self._idle_override()
        i_ovr = average_with_idle_override(pr, ovr)
        usable = self.usable.value() / 100
        life = battery_life_h(self.cap.value(), usable, i_ovr)
        ma = lambda a: f"{a * 1000:.3f} mA" if a < 0.01 else f"{a * 1000:.1f} mA"
        v = self.vals
        v["i_avg"].setText(ma(pr.i_avg))
        v["i_avg_ovr"].setText(ma(i_ovr) if ovr is not None and pr.phases else "—")
        v["i_max"].setText(ma(pr.i_max))
        v["p_avg"].setText(f"{pr.p_avg * 1000:.1f} mW")
        if not pr.phases:
            for key in ("i_active", "i_idle", "duty", "cycles", "period", "active_len"):
                v[key].setText("—")
            self.rec_lbl.setText(tr("Nie wykryto faz pracy i uśpienia – pobór jest stały (różnice to szum pomiaru)."))
        else:
            v["i_active"].setText(ma(pr.i_active))
            v["i_idle"].setText(ma(pr.i_idle))
            v["duty"].setText(f"{pr.duty * 100:.1f} %")
            v["cycles"].setText(str(pr.cycles))
            v["period"].setText(f"{pr.period:.2f} s" if pr.period else "—")
            v["active_len"].setText(f"{pr.active_len:.2f} s")
        v["per_cycle"].setText(f"{pr.mah_per_cycle * 1000:.1f} µAh" if pr.mah_per_cycle else "—")
        v["charge"].setText(f"{pr.charge_mah:.3f} mAh / {pr.energy_mwh:.2f} mWh")
        days = life / 24
        self.life_lbl.setText(tr("≈ {h} h  ({d} dni)", h=f"{life:,.1f}", d=f"{days:,.1f}") if life != float("inf") else "∞")

    def copy_report(self):
        if not self.result:
            return
        lines = [tr("Raport profilu zasilania DPS-150"), datetime.now().strftime("%Y-%m-%d %H:%M"),
                 tr("Czas nagrania: {s} s, próbek: {n}", s=f"{self.result.duration:.1f}", n=self.result.samples)]
        for lbl in self.vals.values():
            lines.append(f"{lbl.property('caption')}: {lbl.text()}")
        lines.append(tr("Bateria: {c} mAh × {u} % → {life}", c=f"{self.cap.value():.0f}", u=self.usable.value(),
                        life=self.life_lbl.text()))
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.rec_lbl.setText(tr("Raport skopiowany do schowka"))

    def export(self):
        if not len(self.data):
            return
        name = f"dps150_profil_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Eksport CSV"), name, "CSV (*.csv)")
        if path:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["timestamp", "unix_s", "U_V", "I_A", "P_W"])
                for t, u, i, p in self.data:
                    w.writerow([datetime.fromtimestamp(t).isoformat(timespec="milliseconds"), f"{t:.3f}",
                                f"{u:.4f}", f"{i:.4f}", f"{p:.4f}"])


# =============================================================================
class SmokeTestTab(AutomationTab):
    point = Signal(float, float)
    verdict = Signal(bool, str)
    log = Signal(str)

    def __init__(self, get_device, parent=None):
        super().__init__(get_device, parent)
        self.title = tr("Smoke test")
        self._pts = []
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("Bezpieczne pierwsze uruchomienie nowej płytki: napięcie rośnie powoli od zera, a prąd jest "
                          "stale kontrolowany. Przy zwarciu lub zbyt dużym poborze wyjście zostaje natychmiast wyłączone, "
                          "zanim coś się przegrzeje."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        box = QGroupBox(tr("Parametry testu"))
        f = QFormLayout(box)
        self.v_target = dspin(0.1, 30, 3.3, 2, 0.1, "V")
        self.ramp = dspin(0.5, 120, 5.0, 1, 0.5, "s")
        self.steps = ispin(5, 500, 40)
        self.i_limit = dspin(0.005, 5.1, 0.3, 3, 0.01, "A")
        self.i_abort = dspin(0.001, 5.1, 0.2, 3, 0.01, "A")
        self.r_min = dspin(0, 10000, 5.0, 1, 1, "Ω", special=tr("wył."))
        self.hold = dspin(0, 600, 3.0, 1, 1, "s")
        self.i_min_ok = dspin(0, 5.1, 0.0, 3, 0.001, "A", special=tr("—"))
        self.i_max_ok = dspin(0, 5.1, 0.0, 3, 0.001, "A", special=tr("—"))
        self.keep_on = with_tip(QCheckBox(tr("Zostaw wyjście włączone po pozytywnym wyniku")),
                                tr("Po zaliczonym teście zasilanie pozostaje włączone, aby można było dalej pracować z płytką"))
        add_row(f, tr("Napięcie docelowe"), self.v_target, tr("Napięcie pracy płytki, do którego narasta zasilanie."))
        add_row(f, tr("Czas narastania"), self.ramp, tr("Jak długo napięcie rośnie od 0 do wartości docelowej."))
        add_row(f, tr("Liczba kroków"), self.steps, tr("Na ile kroków podzielić narastanie – po każdym kroku sprawdzany jest prąd."))
        add_row(f, tr("Limit prądu zasilacza"), self.i_limit, tr("Sprzętowe ograniczenie prądu ustawione w zasilaczu na czas testu "
                                                                  "(ostatnia linia obrony)."))
        add_row(f, tr("Próg przerwania"), self.i_abort, tr("Jeśli prąd przekroczy tę wartość, wyjście zostanie natychmiast wyłączone "
                                                            "i test oznaczony jako nieudany."))
        add_row(f, tr("Min. rezystancja"), self.r_min, tr("Wykrywanie zwarcia: gdy U/I spadnie poniżej tej wartości (przy prądzie > 5 mA), "
                                                           "obciążenie wygląda jak zwarcie."))
        add_row(f, tr("Czas obserwacji"), self.hold, tr("Ile sekund obserwować prąd po osiągnięciu napięcia docelowego."))
        add_row(f, tr("Oczekiwany prąd od"), self.i_min_ok, tr("Dolna granica poprawnego poboru po narastaniu – mniejszy prąd może oznaczać "
                                                                "brak zasilania części układu (— = nie sprawdzaj)."))
        add_row(f, tr("Oczekiwany prąd do"), self.i_max_ok, tr("Górna granica poprawnego poboru (— = nie sprawdzaj)."))
        f.addRow(self.keep_on)
        self.power_cycle = with_tip(QCheckBox(tr("Szybki restart zasilania po teście")),
                                    tr("Po zaliczonym teście wyjście zostanie na chwilę wyłączone i włączone ponownie. "
                                       "Mikrokontrolery (np. ESP32) często nie startują przy powolnym narastaniu napięcia "
                                       "w czasie testu i zostają w resecie – szybkie włączenie zapewnia poprawny start."))
        self.power_cycle.setChecked(True)
        self.keep_on.toggled.connect(self.power_cycle.setEnabled)
        self.power_cycle.setEnabled(self.keep_on.isChecked())
        f.addRow(self.power_cycle)
        sl.addWidget(box)
        sl.addWidget(self.run_controls(tr("▶ Start testu"), tr("Ustawia 0 V, włącza wyjście i powoli podnosi napięcie")))
        sl.addStretch()
        split.addWidget(side)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.banner = QLabel(tr("Test nie był jeszcze uruchamiany"))
        self.banner.setAlignment(Qt.AlignCenter)
        self.banner.setWordWrap(True)
        self.banner.setFont(mono_font(15))
        self._banner_style(T.MUTED)
        rl.addWidget(self.banner)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setLabel("bottom", tr("Napięcie"), units="V", color=T.C_V)
        self.plot.setLabel("left", tr("Prąd"), units="A", color=T.C_I)
        self.curve = self.plot.plot(pen=pg.mkPen(T.C_I, width=2), symbol="o", symbolSize=4, symbolBrush=T.C_I, symbolPen=None)
        self.abort_line = pg.InfiniteLine(angle=0, pen=pg.mkPen(T.C_BAD, width=1, style=Qt.DashLine),
                                          label=tr("próg przerwania"), labelOpts={"color": T.C_BAD, "position": 0.1})
        self.plot.addItem(self.abort_line)
        rl.addWidget(self.plot, 1)
        self.logbox = QPlainTextEdit()
        self.logbox.setReadOnly(True)
        self.logbox.setMaximumHeight(130)
        rl.addWidget(self.logbox)
        split.addWidget(right)
        split.setSizes([380, 700])

        self.point.connect(self._on_point)
        self.verdict.connect(self._on_verdict)
        self.log.connect(lambda s: self.logbox.appendPlainText(f"{time.strftime('%H:%M:%S')}  {s}"))
        self.i_abort.valueChanged.connect(self.abort_line.setValue)
        self.abort_line.setValue(self.i_abort.value())

    def _banner_style(self, col):
        self.banner.setStyleSheet(f"color: {col}; background: {T.PANEL_2}; border: 2px solid {col};"
                                  f" border-radius: 12px; padding: 12px;")

    def start(self) -> bool:
        self._pts = []
        self.curve.setData([], [])
        self.logbox.clear()
        self.banner.setText(tr("Test w toku…"))
        self._banner_style(T.C_WARN)
        return self.launch(self._run, self.v_target.value(), self.ramp.value(), self.steps.value(),
                           self.i_limit.value(), self.i_abort.value(), self.r_min.value(), self.hold.value(),
                           self.i_min_ok.value(), self.i_max_ok.value(), self.keep_on.isChecked(),
                           self.keep_on.isChecked() and self.power_cycle.isChecked())

    def _check(self, dev, u, i, i_abort, r_min):
        if i >= i_abort:
            return tr("Prąd {i} mA przekroczył próg przerwania przy {u} V", i=f"{i * 1000:.1f}", u=f"{u:.2f}")
        if r_min > 0 and i > 0.005 and u > 0.05 and u / i < r_min:
            return tr("Rezystancja obciążenia {r} Ω < {m} Ω przy {u} V – możliwe zwarcie",
                      r=f"{u / i:.2f}", m=f"{r_min:g}", u=f"{u:.2f}")
        if dev.state.get("mode") == "CC" and i > 0.002:
            return tr("Zasilacz wszedł w ograniczenie prądu ({i} mA) przy {u} V", i=f"{i * 1000:.1f}", u=f"{u:.2f}")
        if dev.state.get("protection", "OK") != "OK":
            return tr("Zadziałało zabezpieczenie {p}", p=dev.state["protection"])
        return None

    def _fail(self, dev, why):
        dev.emergency_off()
        self.log.emit("✗ " + why)
        self.verdict.emit(False, why)
        return tr("NIEZALICZONY: {w}", w=why)

    def _run(self, dev, v_t, ramp, steps, i_lim, i_abort, r_min, hold, i_lo, i_hi, keep_on, power_cycle=False):
        dev.set_output(False)
        dev.set_voltage(0.0)
        dev.set_current(i_lim)
        self.wait(0.3)
        dev.set_output(True)
        self.log.emit(tr("Start: 0 → {v} V w {t} s, limit {i} A", v=f"{v_t:g}", t=f"{ramp:g}", i=f"{i_lim:g}"))
        dt = ramp / steps
        passed = False
        try:
            for k in range(1, steps + 1):
                if self.stopped() or not dev.connected:
                    return None
                t_step = time.time()
                dev.set_voltage(v_t * k / steps)
                dev.wait_samples(1, timeout=1)          # always judge a fresh measurement
                if not self.wait(max(0.0, dt - (time.time() - t_step))):
                    return None
                u, i = dev.state.get("out_voltage", 0.0), dev.state.get("out_current", 0.0)
                self.point.emit(u, i)
                self.progress.emit(k, steps + 1)
                self.status.emit(tr("Narastanie: {u} V, {i} mA", u=f"{u:.2f}", i=f"{i * 1000:.1f}"))
                why = self._check(dev, u, i, i_abort, r_min)
                if why:
                    return self._fail(dev, why)
            self.log.emit(tr("Osiągnięto {v} V – obserwacja przez {h} s", v=f"{v_t:g}", h=f"{hold:g}"))
            cur = []
            t_end = time.time() + hold
            while time.time() < t_end:
                if self.stopped():
                    return None
                dev.wait_samples(1, timeout=1)
                u, i = dev.state.get("out_voltage", 0.0), dev.state.get("out_current", 0.0)
                cur.append(i)
                self.point.emit(u, i)
                why = self._check(dev, u, i, i_abort, r_min)
                if why:
                    return self._fail(dev, why)
            i_avg = float(np.mean(cur)) if cur else dev.state.get("out_current", 0.0)
            self.progress.emit(steps + 1, steps + 1)
            if i_lo > 0 and i_avg < i_lo:
                return self._fail(dev, tr("Średni prąd {i} mA poniżej oczekiwanego {m} mA", i=f"{i_avg * 1000:.1f}", m=f"{i_lo * 1000:.1f}"))
            if i_hi > 0 and i_avg > i_hi:
                return self._fail(dev, tr("Średni prąd {i} mA powyżej oczekiwanego {m} mA", i=f"{i_avg * 1000:.1f}", m=f"{i_hi * 1000:.1f}"))
            passed = True
            txt = tr("Średni pobór {i} mA przy {v} V", i=f"{i_avg * 1000:.1f}", v=f"{v_t:g}")
            self.log.emit("✓ " + txt)
            self.verdict.emit(True, txt)
            if keep_on and power_cycle:
                # measured on an ESP32 DevKit: after the slow ramp the MCU stays in reset (constant
                # ~25 mA); switching the output off and on again gives the fast rise it needs
                off_s = 1.0
                self.log.emit(tr("Szybki restart zasilania (wyłączenie na {t} s)", t=f"{off_s:g}"))
                dev.set_output(False)
                self.wait(off_s)
                dev.set_output(True)
            return tr("ZALICZONY: {t}", t=txt)
        finally:
            if dev.connected and not (passed and keep_on):
                dev.set_output(False)

    def on_finished(self, msg):
        if self.banner.text() == tr("Test w toku…"):
            self.banner.setText(tr("Test przerwany"))
            self._banner_style(T.MUTED)

    def _on_point(self, u, i):
        self._pts.append((u, i))
        d = np.array(self._pts)
        self.curve.setData(d[:, 0], d[:, 1])

    def _on_verdict(self, ok, text):
        self.banner.setText(("✓ " + tr("ZALICZONY") if ok else "✗ " + tr("NIEZALICZONY")) + "\n" + text)
        self._banner_style(T.C_OK if ok else T.C_BAD)
