"""Automation tabs: step sequencer and I-V curve tracer."""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import theme as T
from .automation import AutomationTab
from .i18n import tr
from .widgets import FlowLayout, add_row, dspin, ispin, with_tip


class SequencerTab(AutomationTab):
    """Table of steps (U, I, duration, output) played back on the device."""
    step_changed = Signal(int)

    def __init__(self, get_device, parent=None):
        super().__init__(get_device, parent)
        self.title = tr("Sekwencer")
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("Program to lista kroków wykonywanych po kolei: w każdym kroku zasilacz ustawia "
                          "napięcie i prąd, trzyma je przez podany czas, a potem przechodzi do następnego."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr("U [V]"), tr("I [A]"), tr("Czas [s]"), tr("Wyjście")])
        hdr_tips = [tr("Napięcie ustawiane w tym kroku"), tr("Ograniczenie prądu w tym kroku"),
                    tr("Jak długo trzymać ten krok, w sekundach"),
                    tr("Czy wyjście ma być włączone w tym kroku (odznacz, aby zrobić przerwę bez napięcia)")]
        for c, tip in enumerate(hdr_tips):
            self.table.horizontalHeaderItem(c).setToolTip(tip)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setDefaultSectionSize(26)
        with_tip(self.table, tr("Kliknij dwukrotnie komórkę, aby ją edytować. Kolumna „Wyjście” to pole wyboru."))
        ll.addWidget(self.table, 1)
        tb_w = QWidget()
        tb = FlowLayout(tb_w, spacing=6)
        for text, fn, tip in ((tr("+ Krok"), self.add_row, tr("Dodaj krok na końcu programu")),
                              (tr("Usuń"), self.del_rows, tr("Usuń zaznaczone kroki")),
                              ("▲", lambda: self.move(-1), tr("Przesuń zaznaczony krok w górę")),
                              ("▼", lambda: self.move(1), tr("Przesuń zaznaczony krok w dół")),
                              (tr("Wyczyść"), lambda: self.table.setRowCount(0), tr("Usuń wszystkie kroki")),
                              (tr("Wczytaj…"), self.load, tr("Wczytaj program z pliku JSON")),
                              (tr("Zapisz…"), self.save, tr("Zapisz program do pliku JSON"))):
            b = QPushButton(text)
            b.clicked.connect(fn)
            with_tip(b, tip)
            tb.addWidget(b)
        ll.addWidget(tb_w)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        gen = QGroupBox(tr("Generator programu"))
        gf = QFormLayout(gen)
        self.g_type = QComboBox()
        self.g_type.addItems([tr("Rampa napięcia"), tr("Rampa prądu"), tr("Sinus napięcia"), tr("Fala prostokątna U")])
        self.g_start = dspin(0, 30, 1.0, 3, 0.1)
        self.g_stop = dspin(0, 30, 10.0, 3, 0.1)
        self.g_step = dspin(0.001, 30, 0.5, 3, 0.1)
        self.g_dwell = dspin(0.05, 3600, 0.5, 2, 0.1, "s")
        self.g_other = dspin(0, 30, 1.0, 3, 0.1)
        self.g_cycles = ispin(1, 1000, 2)
        add_row(gf, tr("Typ"), self.g_type, tr("Rampa – wartość rośnie (lub maleje) o stały krok. Sinus – napięcie "
                                                "oscyluje między „Od” i „Do”. Prostokąt – przełączanie między „Od” i „Do”."))
        add_row(gf, tr("Od"), self.g_start, tr("Wartość początkowa (V dla napięcia, A dla prądu)"))
        add_row(gf, tr("Do"), self.g_stop, tr("Wartość końcowa"))
        add_row(gf, tr("Krok / próbek"), self.g_step, tr("Dla rampy: o ile zmienia się wartość w każdym kroku. "
                                                          "Dla sinusa: liczba kroków na jeden okres (min. 4)."))
        add_row(gf, tr("Czas kroku"), self.g_dwell, tr("Czas trwania każdego wygenerowanego kroku"))
        self.g_other_lbl = add_row(gf, tr("Limit drugiej wielkości"), self.g_other,
                                   tr("Dla rampy/sinusa napięcia – ograniczenie prądu [A]. Dla rampy prądu – napięcie [V]."))
        add_row(gf, tr("Okresy"), self.g_cycles, tr("Ile okresów sinusa lub prostokąta wygenerować"))
        gb = QPushButton(tr("Generuj do tabeli"))
        with_tip(gb, tr("Zastępuje zawartość tabeli wygenerowanym programem"))
        gb.clicked.connect(self.generate)
        gf.addRow(gb)
        rl.addWidget(gen)

        run = QGroupBox(tr("Wykonanie"))
        rf = QFormLayout(run)
        self.loops = ispin(0, 100000, 1, special="∞")
        add_row(rf, tr("Powtórzenia"), self.loops, tr("Ile razy wykonać cały program. 0 (∞) – bez końca, aż do Stop."))
        self.off_at_end = with_tip(QCheckBox(tr("Wyłącz wyjście na końcu")),
                                   tr("Po zakończeniu lub przerwaniu programu wyjście zostanie wyłączone"))
        self.off_at_end.setChecked(True)
        rf.addRow(self.off_at_end)
        rf.addRow(self.run_controls(tr("▶ Start"), tr("Uruchamia program od pierwszego kroku")))
        rl.addWidget(run)
        rl.addStretch()
        split.addWidget(right)
        split.setSizes([600, 340])
        self.step_changed.connect(self.table.selectRow)

        for v, i, t in ((3.3, 0.5, 2), (5.0, 0.5, 2), (9.0, 0.5, 2), (12.0, 0.5, 2)):
            self.add_row(v, i, t, True)

    # ---------------------------------------------------------------- table ops
    def add_row(self, v=5.0, i=1.0, t=1.0, out=True):
        if not isinstance(v, (int, float)):
            v, i, t, out = 5.0, 1.0, 1.0, True
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, val in enumerate((v, i, t)):
            it = QTableWidgetItem(f"{val:g}")
            it.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, c, it)
        chk = QTableWidgetItem("ON")
        chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        chk.setCheckState(Qt.Checked if out else Qt.Unchecked)
        self.table.setItem(r, 3, chk)

    def del_rows(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)

    def move(self, d):
        r = self.table.currentRow()
        steps = self.steps()
        if r < 0 or not 0 <= r + d < len(steps):
            return
        steps[r], steps[r + d] = steps[r + d], steps[r]
        self.set_steps(steps)
        self.table.selectRow(r + d)

    def steps(self) -> list[tuple[float, float, float, bool]]:
        out = []
        for r in range(self.table.rowCount()):
            try:
                v = float(self.table.item(r, 0).text().replace(",", "."))
                i = float(self.table.item(r, 1).text().replace(",", "."))
                t = float(self.table.item(r, 2).text().replace(",", "."))
            except (AttributeError, ValueError):
                raise ValueError(tr("Niepoprawna wartość w wierszu {r}", r=r + 1))
            out.append((v, i, t, self.table.item(r, 3).checkState() == Qt.Checked))
        return out

    def set_steps(self, steps):
        self.table.setRowCount(0)
        for s in steps:
            self.add_row(*s)

    def generate(self):
        typ = self.g_type.currentIndex()
        a, b, st, dw, other = (self.g_start.value(), self.g_stop.value(), self.g_step.value(),
                               self.g_dwell.value(), self.g_other.value())
        steps = []
        if typ in (0, 1):
            n = int(abs(b - a) / st + 1e-9) + 1
            for x in (a + math.copysign(st, b - a) * k for k in range(n)):
                steps.append((x, other, dw, True) if typ == 0 else (other, x, dw, True))
        elif typ == 2:
            per = max(4, int(st)) if st >= 4 else 20
            center, amp = (a + b) / 2, abs(b - a) / 2
            for k in range(per * self.g_cycles.value()):
                steps.append((round(center + amp * math.sin(2 * math.pi * k / per), 3), other, dw, True))
        else:
            for _ in range(self.g_cycles.value()):
                steps += [(a, other, dw, True), (b, other, dw, True)]
        if len(steps) > 5000:
            QMessageBox.warning(self, tr("Za dużo kroków"), tr("Program przekracza 5000 kroków – zwiększ krok."))
            return
        self.set_steps(steps)

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz program"), "program.json", "JSON (*.json)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump([{"U": v, "I": i, "t": t, "out": o} for v, i, t, o in self.steps()], f, indent=1)

    def load(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Wczytaj program"), "", "JSON (*.json)")
        if path:
            with open(path, encoding="utf-8") as f:
                self.set_steps([(s["U"], s["I"], s["t"], s.get("out", True)) for s in json.load(f)])

    # ---------------------------------------------------------------- run
    def start(self) -> bool:
        try:
            steps = self.steps()
        except ValueError as e:
            QMessageBox.warning(self, tr("Błąd"), str(e))
            return False
        if not steps:
            return False
        ok = self.launch(self._run, steps, self.loops.value(), self.off_at_end.isChecked())
        if ok:
            self.table.setEnabled(False)
        return ok

    def on_finished(self, msg):
        self.table.setEnabled(True)

    def _run(self, dev, steps, loops, off_at_end):
        total = len(steps)
        out_state = None
        loop = 0
        try:
            while not self.stopped() and (loops == 0 or loop < loops):
                loop += 1
                for k, (v, i, t, out) in enumerate(steps):
                    if self.stopped() or not dev.connected:
                        break
                    dev.set_voltage(v)
                    dev.set_current(i)
                    if out != out_state:
                        dev.set_output(out)
                        out_state = out
                    self.step_changed.emit(k)
                    self.progress.emit(k + 1, total)
                    self.status.emit(tr("Pętla {l}/{L} · krok {k}/{n}: {v} V, {i} A, {t} s",
                                        l=loop, L="∞" if loops == 0 else loops, k=k + 1, n=total,
                                        v=f"{v:g}", i=f"{i:g}", t=f"{t:g}"))
                    self.wait(t)
        finally:
            if off_at_end and dev.connected:
                dev.set_output(False)
        return None


class IVCurveTab(AutomationTab):
    """Sweeps U (or I) and records the measured I(U) characteristic."""
    point = Signal(float, float, float)

    def __init__(self, get_device, parent=None):
        super().__init__(get_device, parent)
        self.title = tr("Krzywa I-U")
        self.points: list[tuple[float, float, float]] = []
        self.runs: list[pg.PlotDataItem] = []

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        intro = QLabel(tr("Charakterystyka prądowo-napięciowa: zasilacz krok po kroku zmienia napięcie (lub prąd) "
                          "i mierzy, jak reaguje podłączony element – np. dioda LED, żarówka, ogniwo."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        sl.addWidget(intro)
        box = QGroupBox(tr("Parametry przemiatania"))
        f = QFormLayout(box)
        self.mode = QComboBox()
        self.mode.addItems([tr("Przemiatanie napięcia (CV)"), tr("Przemiatanie prądu (CC)")])
        self.start_v = dspin(0, 30, 0.0, 3, 0.1)
        self.stop_v = dspin(0, 30, 5.0, 3, 0.1)
        self.step_v = dspin(0.001, 10, 0.05, 3, 0.01)
        self.limit = dspin(0.001, 30, 0.1, 3, 0.01)
        self.dwell = ispin(50, 60000, 300, "ms")
        self.avg = ispin(1, 20, 2)
        self.stop_at = dspin(0, 5.1, 0.0, 3, 0.01, "A", special="—")
        add_row(f, tr("Tryb"), self.mode, tr("CV – zmieniane jest napięcie, prąd ograniczony limitem (diody, LED). "
                                              "CC – zmieniany jest prąd, napięcie ograniczone limitem."))
        add_row(f, tr("Od"), self.start_v, tr("Pierwsza wartość przemiatania"))
        add_row(f, tr("Do"), self.stop_v, tr("Ostatnia wartość przemiatania"))
        add_row(f, tr("Krok"), self.step_v, tr("Odstęp między punktami pomiarowymi. Mniejszy krok = dokładniejsza krzywa, dłuższy pomiar."))
        add_row(f, tr("Limit"), self.limit, tr("Zabezpieczenie badanego elementu: w trybie CV maksymalny prąd [A], w trybie CC maksymalne napięcie [V]."))
        add_row(f, tr("Czas ustalania"), self.dwell, tr("Czekanie po każdej zmianie, zanim zostanie wykonany pomiar (element musi się ustabilizować)."))
        add_row(f, tr("Uśrednianie"), self.avg, tr("Ile kolejnych pomiarów uśrednić w każdym punkcie – zmniejsza szum."))
        add_row(f, tr("Stop przy I >"), self.stop_at, tr("Przerwij, gdy zmierzony prąd przekroczy tę wartość (0 = wyłączone)."))
        self.off_at_end = with_tip(QCheckBox(tr("Wyłącz wyjście na końcu")), tr("Po pomiarze wyjście zostanie wyłączone"))
        self.off_at_end.setChecked(True)
        self.keep = with_tip(QCheckBox(tr("Zachowaj poprzednie przebiegi")),
                             tr("Poprzednie pomiary zostają na wykresie (cieńszą linią) – wygodne do porównywania elementów"))
        self.keep.setChecked(True)
        f.addRow(self.off_at_end)
        f.addRow(self.keep)
        sl.addWidget(box)
        hint = QLabel(tr("Przykład: dioda LED – tryb CV 0→3.2 V, krok 0.02 V, limit 0.02 A."))
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        sl.addWidget(hint)
        sl.addWidget(self.run_controls(tr("▶ Pomiar"), tr("Rozpoczyna przemiatanie i rysowanie krzywej")))
        b2 = QHBoxLayout()
        self.clear_btn = with_tip(QPushButton(tr("Wyczyść")), tr("Usuń wszystkie przebiegi z wykresu"))
        self.export_btn = with_tip(QPushButton(tr("Eksport CSV")), tr("Zapisz punkty bieżącego przebiegu (U, I, R, P)"))
        self.logy = with_tip(QCheckBox(tr("log I")), tr("Logarytmiczna oś prądu – lepiej widać zakres małych prądów"))
        b2.addWidget(self.clear_btn)
        b2.addWidget(self.export_btn)
        b2.addWidget(self.logy)
        sl.addLayout(b2)
        sl.addStretch()
        split.addWidget(side)

        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setLabel("bottom", tr("Napięcie zmierzone"), units="V", color=T.C_V)
        self.plot.setLabel("left", tr("Prąd zmierzony"), units="A", color=T.C_I)
        self.plot.addLegend(offset=(-10, 10))
        self.curve = self.plot.plot(pen=pg.mkPen(T.C_I, width=2), symbol="o", symbolSize=5,
                                    symbolBrush=T.C_I, symbolPen=None, name=tr("bieżący"))
        self.info = pg.TextItem("", color=T.MUTED, anchor=(0, 0))
        self.plot.addItem(self.info, ignoreBounds=True)
        split.addWidget(self.plot)
        split.setSizes([330, 700])

        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.clear_btn.clicked.connect(self.clear)
        self.export_btn.clicked.connect(self.export)
        self.logy.toggled.connect(lambda on: self.plot.setLogMode(y=on))
        self.point.connect(self._on_point)
        self._mode_changed(0)

    def _mode_changed(self, i):
        if i == 0:
            for s in (self.start_v, self.stop_v, self.step_v):
                s.setSuffix(" V")
            self.limit.setSuffix(" A")
            self.start_v.setRange(0, 30); self.stop_v.setRange(0, 30)
        else:
            for s in (self.start_v, self.stop_v, self.step_v):
                s.setSuffix(" A")
            self.limit.setSuffix(" V")
            self.start_v.setRange(0, 5.1); self.stop_v.setRange(0, 5.1)

    def clear(self):
        for c in self.runs:
            self.plot.removeItem(c)
        self.runs.clear()
        self.points.clear()
        self.curve.setData([], [])
        self.info.setText("")

    def start(self) -> bool:
        a, b, st = self.start_v.value(), self.stop_v.value(), self.step_v.value()
        n = int(abs(b - a) / st + 1e-9) + 1
        if n > 5000:
            QMessageBox.warning(self, tr("Za dużo punktów"), tr("Ponad 5000 punktów – zwiększ krok."))
            return False
        sets = [a + math.copysign(st, b - a) * k for k in range(n)]
        if self.points and self.keep.isChecked():
            pts = np.array(self.points)
            hue = len(self.runs) * 0.17 % 1.0
            old = self.plot.plot(pts[:, 1], pts[:, 2], pen=pg.mkPen(pg.hsvColor(hue, 0.5, 0.8, 0.7), width=1.5),
                                 name=tr("przebieg {n}", n=len(self.runs) + 1))
            self.runs.append(old)
        self.points = []
        self.curve.setData([], [])
        return self.launch(self._run, self.mode.currentIndex(), sets, self.limit.value(), self.dwell.value() / 1000,
                           self.avg.value(), self.stop_at.value(), self.off_at_end.isChecked())

    def _run(self, dev, mode, sets, limit, dwell, avg, stop_at, off_at_end):
        msg = None
        try:
            if mode == 0:
                dev.set_current(limit)
                dev.set_voltage(sets[0])
            else:
                dev.set_voltage(limit)
                dev.set_current(sets[0])
            dev.set_output(True)
            self.wait(0.4)
            for k, x in enumerate(sets):
                if self.stopped() or not dev.connected:
                    break
                (dev.set_voltage if mode == 0 else dev.set_current)(x)
                if not self.wait(dwell):
                    break
                us, is_ = [], []
                for _ in range(avg):
                    dev.wait_samples(1, timeout=2)
                    us.append(dev.state.get("out_voltage", 0.0))
                    is_.append(dev.state.get("out_current", 0.0))
                u, i = float(np.mean(us)), float(np.mean(is_))
                self.point.emit(x, u, i)
                self.progress.emit(k + 1, len(sets))
                self.status.emit(tr("{k}/{n}  zadane {x} → {u} V, {i} mA", k=k + 1, n=len(sets),
                                    x=f"{x:.3f}", u=f"{u:.3f}", i=f"{i * 1000:.2f}"))
                if stop_at > 0 and i >= stop_at:
                    msg = tr("Zatrzymano: I ≥ {v} A", v=f"{stop_at:g}")
                    break
                if dev.state.get("protection", "OK") != "OK":
                    msg = tr("Zatrzymano: zabezpieczenie {p}", p=dev.state["protection"])
                    break
        finally:
            if off_at_end and dev.connected:
                dev.set_output(False)
        return msg

    def _on_point(self, x, u, i):
        self.points.append((x, u, i))
        pts = np.array(self.points)
        self.curve.setData(pts[:, 1], pts[:, 2])

    def on_finished(self, msg):
        if len(self.points) > 1:
            pts = np.array(self.points)
            i_max = pts[:, 2].max()
            knee = pts[pts[:, 2] >= 0.1 * i_max][0, 1] if i_max > 0 else float("nan")
            self.info.setText(tr("Imax = {i} mA   U(10% Imax) ≈ {u} V", i=f"{i_max * 1000:.2f}", u=f"{knee:.3f}"))
            vr = self.plot.viewRange()
            self.info.setPos(vr[0][0], vr[1][1])

    def export(self):
        if not self.points:
            return
        name = f"dps150_iv_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Eksport krzywej I-U"), name, "CSV (*.csv)")
        if path:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["set", "U_V", "I_A", "R_ohm", "P_W"])
                for x, u, i in self.points:
                    w.writerow([f"{x:.4f}", f"{u:.4f}", f"{i:.5f}", f"{u / i:.3f}" if i > 1e-6 else "", f"{u * i:.4f}"])
