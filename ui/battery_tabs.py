"""Battery emulator and CC/CV charger tabs."""
from __future__ import annotations

import time

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGridLayout, QGroupBox, QLabel,
                               QMessageBox, QProgressBar, QSplitter, QVBoxLayout, QWidget)

from dps150.battery import CHEMISTRIES, BatteryState

from . import theme as T
from .automation import AutomationTab
from .i18n import tr
from .widgets import add_row, dspin, ispin, mono_font, with_tip


def _value_grid(items: list[tuple[str, str, str]]) -> tuple[QGridLayout, dict]:
    """[(key, label, hint)] → grid of label/value pairs."""
    g = QGridLayout()
    g.setHorizontalSpacing(16)
    g.setVerticalSpacing(4)
    out = {}
    for k, (key, label, hint) in enumerate(items):
        l = QLabel(label)
        l.setObjectName("muted")
        if hint:
            with_tip(l, hint)
        v = QLabel("—")
        v.setFont(mono_font(11))
        v.setProperty("caption", label)
        g.addWidget(l, k // 2, (k % 2) * 2)
        g.addWidget(v, k // 2, (k % 2) * 2 + 1)
        out[key] = v
    return g, out


def _fmt_dur(s: float) -> str:
    if s != s or s == float("inf"):
        return "∞"
    s = int(s)
    if s >= 86400:
        return f"{s // 86400} d {s % 86400 // 3600} h"
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _time_plots(spec):
    """Stacked plots sharing the X (elapsed seconds) axis."""
    glw = pg.GraphicsLayoutWidget()
    glw.setMinimumHeight(220)
    plots, curves = {}, {}
    first = None
    for row, (key, name, unit, col) in enumerate(spec):
        pl = glw.addPlot(row=row, col=0)
        pl.showGrid(x=True, y=True, alpha=0.15)
        pl.setLabel("left", name, units=unit, color=col)
        pl.getAxis("left").setWidth(60)
        pl.setMenuEnabled(False)
        if row < len(spec) - 1:
            pl.getAxis("bottom").setStyle(showValues=False)
        else:
            pl.setLabel("bottom", tr("czas"), units="s")
        if first:
            pl.setXLink(first)
        first = first or pl
        plots[key] = pl
        curves[key] = pl.plot(pen=pg.mkPen(col, width=2))
    return glw, plots, curves


# =============================================================================
class BatteryEmulatorTab(AutomationTab):
    sample = Signal(float, float, float, float, float, float)   # t, soc, ocv, vterm, i, used_mAh

    def __init__(self, get_device, parent=None):
        super().__init__(get_device, parent)
        self.title = tr("Emulator akumulatora")
        self._data = []
        self._t_real = 0.0
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("Zasilacz udaje akumulator: napięcie wyjściowe spada zgodnie z krzywą rozładowania wybranej "
                          "chemii, w miarę jak podłączone urządzenie pobiera ładunek, oraz chwilowo przy dużym prądzie "
                          "(rezystancja wewnętrzna). Pozwala sprawdzić zachowanie urządzenia przy słabnącej baterii."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        box = QGroupBox(tr("Akumulator"))
        f = QFormLayout(box)
        self.chem = QComboBox()
        for c in CHEMISTRIES.values():
            self.chem.addItem(c.name, c.key)
        self.cells = ispin(1, 8, 1)
        self.cap = dspin(1, 200000, 2000, 0, 100, "mAh")
        self.soc0 = dspin(0, 100, 100, 1, 5, "%")
        self.rint = dspin(0, 10000, 80, 0, 10, "mΩ")
        self.ilim = dspin(0.01, 5.1, 2.0, 3, 0.1, "A")
        self.accel = ispin(1, 3600, 1, "×")
        self.on_empty = QComboBox()
        self.on_empty.addItems([tr("Wyłącz wyjście (odcięcie BMS)"), tr("Trzymaj napięcie minimalne")])
        add_row(f, tr("Chemia"), self.chem, tr("Typ ogniwa – określa krzywą napięcia w funkcji naładowania (OCV)."))
        add_row(f, tr("Ogniwa szeregowo"), self.cells, tr("Liczba ogniw połączonych szeregowo (np. 2 dla pakietu 2S 7.4 V). "
                                                           "Napięcie pakietu nie może przekroczyć maksimum zasilacza."))
        add_row(f, tr("Pojemność"), self.cap, tr("Pojemność emulowanego akumulatora."))
        add_row(f, tr("Naładowanie początkowe"), self.soc0, tr("Stan naładowania (SoC) na starcie emulacji."))
        add_row(f, tr("Rezystancja wewn."), self.rint, tr("Rezystancja wewnętrzna całego pakietu. Przy poborze prądu I napięcie "
                                                           "spada o I·R – tak jak w prawdziwej baterii przy nagłym obciążeniu. "
                                                           "Ustawiana automatycznie po zmianie chemii/ogniw."))
        add_row(f, tr("Limit prądu"), self.ilim, tr("Ograniczenie prądowe zasilacza w czasie emulacji (bezpiecznik)."))
        add_row(f, tr("Przyspieszenie czasu"), self.accel, tr("Mnożnik zużycia ładunku. Przy 60× każda minuta pracy zużywa ładunek "
                                                               "jak godzina – rozładowanie trwa 60 razy krócej."))
        add_row(f, tr("Po rozładowaniu"), self.on_empty, tr("Co zrobić przy 0 %: odciąć zasilanie jak zabezpieczenie BMS "
                                                             "albo pozostawić minimalne napięcie ogniwa."))
        sl.addWidget(box)
        sl.addWidget(self.run_controls(tr("▶ Start emulacji"), tr("Włącza wyjście i zaczyna emulować akumulator")))
        sl.addStretch()
        split.addWidget(side)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.soc_bar = QProgressBar()
        self.soc_bar.setRange(0, 1000)
        self.soc_bar.setFormat(tr("SoC %p%"))
        self.soc_bar.setMinimumHeight(30)
        self.soc_bar.setStyleSheet(f"QProgressBar {{ font-size: 12pt; font-weight: 700; }}"
                                   f"QProgressBar::chunk {{ background: {T.C_OK}; border-radius: 5px; }}")
        with_tip(self.soc_bar, tr("Stan naładowania emulowanego akumulatora"))
        rl.addWidget(self.soc_bar)
        grid, self.vals = _value_grid([
            ("ocv", tr("U spoczynkowe (OCV)"), tr("Napięcie akumulatora bez obciążenia dla bieżącego SoC")),
            ("vterm", tr("U na zaciskach"), tr("OCV minus spadek na rezystancji wewnętrznej – to napięcie ustawia zasilacz")),
            ("i", tr("Prąd obciążenia"), ""),
            ("used", tr("Zużyty ładunek"), tr("Uwzględnia przyspieszenie czasu")),
            ("elapsed", tr("Czas rzeczywisty"), ""),
            ("remain", tr("Pozostało (szac.)"), tr("Czas rzeczywisty do rozładowania przy dotychczasowym średnim prądzie")),
        ])
        rl.addLayout(grid)
        self.glw, self.plots, self.curves = _time_plots((("v", tr("Napięcie"), "V", T.C_V),
                                                          ("soc", "SoC", "%", T.C_OK),
                                                          ("i", tr("Prąd"), "A", T.C_I)))
        rl.addWidget(self.glw, 1)
        self.ocv_plot = pg.PlotWidget()
        self.ocv_plot.setMaximumHeight(170)
        self.ocv_plot.showGrid(x=True, y=True, alpha=0.15)
        self.ocv_plot.setLabel("bottom", "SoC", units="%")
        self.ocv_plot.setLabel("left", "OCV", units="V")
        self.ocv_plot.setTitle(tr("Krzywa rozładowania wybranej chemii"), color=T.MUTED, size="9pt")
        self.ocv_curve = self.ocv_plot.plot(pen=pg.mkPen(T.C_V, width=2))
        self.ocv_dot = self.ocv_plot.plot(symbol="o", symbolBrush=T.C_OK, symbolSize=10, pen=None)
        rl.addWidget(self.ocv_plot)
        split.addWidget(right)
        split.setSizes([360, 700])

        self.chem.currentIndexChanged.connect(self._chem_changed)
        self.cells.valueChanged.connect(self._chem_changed)
        self.soc0.valueChanged.connect(lambda _: self._draw_ocv(self.soc0.value()))
        self.sample.connect(self._on_sample)
        self._chem_changed()

    def _c(self):
        return CHEMISTRIES[self.chem.currentData()]

    def _chem_changed(self, *_):
        c = self._c()
        self.rint.setValue(round(c.r_cell * self.cells.value() * 1000))
        self._draw_ocv(self.soc0.value())

    def _draw_ocv(self, soc):
        c, n = self._c(), self.cells.value()
        s = np.linspace(0, 100, 101)
        self.ocv_curve.setData(s, [c.ocv_at(x, n) for x in s])
        self.ocv_dot.setData([soc], [c.ocv_at(soc, n)])

    def start(self) -> bool:
        c, n = self._c(), self.cells.value()
        dev = self.get_device()
        vmax = (dev.state.get("max_voltage") if dev else None) or 30.0
        if c.ocv_at(100, n) > vmax:
            QMessageBox.warning(self, tr("Za wysokie napięcie"),
                                tr("Pakiet {n}× {c} ma do {v} V, a zasilacz daje maks. {m} V.",
                                   n=n, c=c.name, v=f"{c.ocv_at(100, n):.2f}", m=f"{vmax:.2f}"))
            return False
        self._data = []
        for cv in self.curves.values():
            cv.setData([], [])
        b = BatteryState(c, n, self.cap.value(), self.soc0.value(), self.rint.value() / 1000)
        return self.launch(self._run, b, self.ilim.value(), self.accel.value(), self.on_empty.currentIndex() == 0)

    def _run(self, dev, b: BatteryState, ilim, accel, cut_off):
        dev.set_current(ilim)
        dev.set_voltage(b.terminal_voltage(0))
        dev.set_output(True)
        t0 = last = time.time()
        i_f = 0.0
        msg = None
        try:
            while not self.stopped() and dev.connected:
                if not dev.wait_samples(1, timeout=1.0):
                    continue
                if not dev.state.get("output", True) and time.time() - t0 > 2:
                    msg = tr("Wyjście zostało wyłączone – emulacja przerwana")
                    break
                now = time.time()
                dt, last = now - last, now
                i = max(0.0, dev.state.get("out_current", 0.0))
                i_f = i_f * 0.6 + i * 0.4
                b.step(i, dt, accel)
                if b.empty:
                    if cut_off:
                        dev.emergency_off()
                        msg = tr("Akumulator rozładowany – wyjście odcięte (zużyto {m} mAh)", m=f"{b.used_mah:.0f}")
                        self.sample.emit(now - t0, 0.0, b.ocv, 0.0, 0.0, b.used_mah)
                        break
                v = b.terminal_voltage(i_f)
                dev.set_voltage(v)
                self.sample.emit(now - t0, b.soc, b.ocv, v, i, b.used_mah)
        finally:
            if self.stopped() and dev.connected and msg is None:
                dev.set_output(False)
        return msg

    def _on_sample(self, t, soc, ocv, v, i, used):
        self._data.append((t, soc, v, i))
        d = np.array(self._data)
        self.curves["v"].setData(d[:, 0], d[:, 2])
        self.curves["soc"].setData(d[:, 0], d[:, 1])
        self.curves["i"].setData(d[:, 0], d[:, 3])
        self.soc_bar.setValue(int(soc * 10))
        self.ocv_dot.setData([soc], [ocv])
        self.vals["ocv"].setText(f"{ocv:.3f} V")
        self.vals["vterm"].setText(f"{v:.3f} V")
        self.vals["i"].setText(f"{i * 1000:.1f} mA")
        self.vals["used"].setText(f"{used:.1f} mAh")
        self.vals["elapsed"].setText(_fmt_dur(t))
        if t > 5 and used > 0:
            rate = used / t                                   # mAh per real second (incl. acceleration)
            remain_mah = self.cap.value() * soc / 100
            self.vals["remain"].setText(_fmt_dur(remain_mah / rate))
        self.status.emit(tr("SoC {s} % · {v} V · {i} mA", s=f"{soc:.1f}", v=f"{v:.3f}", i=f"{i * 1000:.1f}"))


# =============================================================================
class ChargerTab(AutomationTab):
    sample = Signal(float, float, float, float, str)   # t, V, I, mAh, phase

    PHASES = {"pre": "Ładowanie wstępne", "cc": "CC – stały prąd", "cv": "CV – stałe napięcie",
              "float": "Podtrzymanie (float)", "done": "Naładowano"}

    def __init__(self, get_device, parent=None):
        super().__init__(get_device, parent)
        self.title = tr("Ładowarka")
        self._data = []
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        warn = QLabel(tr("⚠ Ładowanie akumulatorów wymaga nadzoru. Sprawdź chemię i liczbę ogniw – zbyt wysokie napięcie "
                         "może uszkodzić akumulator lub spowodować pożar. Zasilacz nie potrafi rozładowywać, a wiele zasilaczy "
                         "nie blokuje prądu wstecznego – odłącz akumulator po zakończeniu."))
        warn.setWordWrap(True)
        warn.setStyleSheet(f"color: {T.C_WARN};")
        root.addWidget(warn)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        box = QGroupBox(tr("Profil ładowania"))
        f = QFormLayout(box)
        self.chem = QComboBox()
        for c in CHEMISTRIES.values():
            if c.can_charge:
                self.chem.addItem(c.name, c.key)
        self.cells = ispin(1, 8, 1)
        self.cap = dspin(10, 200000, 2000, 0, 100, "mAh")
        self.i_cc = dspin(0.01, 5.1, 1.0, 3, 0.05, "A")
        self.v_cell = dspin(0.5, 5, 4.2, 3, 0.01, "V")
        self.i_term = dspin(0.0, 5.1, 0.2, 3, 0.01, "A")
        self.t_max = ispin(1, 2880, 240, "min")
        self.precharge = QCheckBox(tr("Ładowanie wstępne głęboko rozładowanych ogniw"))
        self.precharge.setChecked(True)
        self.after = QComboBox()
        self.after.addItems([tr("Wyłącz wyjście"), tr("Podtrzymanie (float)")])
        add_row(f, tr("Chemia"), self.chem, tr("Wybór ustawia typowe napięcie końcowe, prąd ładowania i prąd zakończenia."))
        add_row(f, tr("Ogniwa szeregowo"), self.cells, tr("Liczba ogniw połączonych szeregowo w pakiecie."))
        add_row(f, tr("Pojemność"), self.cap, tr("Pojemność nominalna – na jej podstawie liczony jest prąd (C = pojemność w Ah)."))
        add_row(f, tr("Prąd ładowania"), self.i_cc, tr("Prąd w fazie CC. Typowo 0.5 C dla Li-ion (1 A dla ogniwa 2000 mAh)."))
        self.v_lbl = add_row(f, tr("Napięcie końcowe / ogniwo"), self.v_cell,
                             tr("Napięcie fazy CV na jedno ogniwo (Li-ion 4.20 V, LiFePO4 3.60 V, Pb 2.40 V). "
                                "Dla NiMH to tylko górne ograniczenie – ładowanie kończy się po wykryciu −ΔV."))
        add_row(f, tr("Prąd zakończenia"), self.i_term, tr("Gdy w fazie CV prąd spadnie poniżej tej wartości, ładowanie się kończy (typowo C/10 – C/20)."))
        add_row(f, tr("Limit czasu"), self.t_max, tr("Bezpiecznik czasowy – ładowanie zostanie przerwane po tym czasie."))
        add_row(f, tr("Po naładowaniu"), self.after, tr("Podtrzymanie utrzymuje niższe napięcie (dla akumulatorów kwasowych)."))
        f.addRow(with_tip(self.precharge, tr("Jeśli napięcie ogniwa jest bardzo niskie, najpierw ładuj prądem C/10 aż do bezpiecznego poziomu.")))
        sl.addWidget(box)
        self.summary = QLabel("")
        self.summary.setObjectName("muted")
        self.summary.setWordWrap(True)
        sl.addWidget(self.summary)
        sl.addWidget(self.run_controls(tr("▶ Start ładowania"), tr("Po potwierdzeniu parametrów włącza ładowanie")))
        sl.addStretch()
        split.addWidget(side)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.phase_lbl = QLabel("—")
        self.phase_lbl.setFont(mono_font(16))
        self.phase_lbl.setAlignment(Qt.AlignCenter)
        self.phase_lbl.setStyleSheet(f"background: {T.PANEL_2}; border: 1px solid {T.BORDER}; border-radius: 10px; padding: 8px;")
        with_tip(self.phase_lbl, tr("CC – ładowanie stałym prądem, napięcie rośnie. CV – napięcie osiągnęło wartość końcową, prąd maleje."))
        rl.addWidget(self.phase_lbl)
        grid, self.vals = _value_grid([
            ("v", tr("Napięcie"), ""), ("i", tr("Prąd"), ""),
            ("mah", tr("Naładowano"), tr("Ładunek dostarczony do akumulatora")),
            ("pct", tr("% pojemności"), tr("Dostarczony ładunek względem pojemności nominalnej")),
            ("elapsed", tr("Czas"), ""), ("wh", tr("Energia"), ""),
        ])
        rl.addLayout(grid)
        self.glw, self.plots, self.curves = _time_plots((("v", tr("Napięcie"), "V", T.C_V),
                                                          ("i", tr("Prąd"), "A", T.C_I)))
        rl.addWidget(self.glw, 1)
        split.addWidget(right)
        split.setSizes([380, 700])

        self.chem.currentIndexChanged.connect(self._defaults)
        self.cap.valueChanged.connect(self._defaults)
        for w in (self.cells, self.i_cc, self.v_cell, self.i_term):
            w.valueChanged.connect(self._update_summary)
        self.sample.connect(self._on_sample)
        self._wh = 0.0
        self._defaults()

    def _c(self):
        return CHEMISTRIES[self.chem.currentData()]

    def _defaults(self, *_):
        c = self._c()
        ah = self.cap.value() / 1000
        self.i_cc.setValue(min(5.0, round(c.default_c * ah, 3)))
        self.i_term.setValue(round(c.term_c * ah, 3))
        self.v_cell.setValue(c.v_charge or c.v_max_cc or 1.6)
        self.after.setCurrentIndex(1 if c.float_v else 0)
        self.i_term.setEnabled(c.v_charge is not None)
        self._update_summary()

    def _update_summary(self, *_):
        c, n = self._c(), self.cells.value()
        mode = tr("CC/CV") if c.v_charge else tr("CC z detekcją −ΔV")
        self.summary.setText(tr("{mode}: {i} A do {v} V (pakiet {n}S), koniec przy {t} A.",
                                mode=mode, i=f"{self.i_cc.value():.3f}", v=f"{self.v_cell.value() * n:.2f}", n=n,
                                t=f"{self.i_term.value():.3f}" if c.v_charge else "−ΔV"))

    def start(self) -> bool:
        c, n = self._c(), self.cells.value()
        v_pack = self.v_cell.value() * n
        dev = self.get_device()
        vmax = (dev.state.get("max_voltage") if dev else None) or 30.0
        if v_pack > vmax:
            QMessageBox.warning(self, tr("Za wysokie napięcie"), tr("Napięcie ładowania {v} V przekracza maksimum zasilacza {m} V.",
                                                                    v=f"{v_pack:.2f}", m=f"{vmax:.2f}"))
            return False
        ok = QMessageBox.question(self, tr("Potwierdź ładowanie"),
                                  tr("Chemia: {c}\nOgniwa: {n}S\nNapięcie końcowe: {v} V\nPrąd ładowania: {i} A\n\n"
                                     "Czy parametry zgadzają się z podłączonym akumulatorem?",
                                     c=c.name, n=n, v=f"{v_pack:.2f}", i=f"{self.i_cc.value():.3f}"))
        if ok != QMessageBox.Yes:
            return False
        self._data = []
        self._wh = 0.0
        for cv in self.curves.values():
            cv.setData([], [])
        return self.launch(self._run, c, n, v_pack, self.i_cc.value(), self.i_term.value(),
                           self.t_max.value() * 60, self.precharge.isChecked(), self.after.currentIndex() == 1)

    def _run(self, dev, c, n, v_pack, i_cc, i_term, t_max, precharge, keep_float):
        t0 = last = time.time()
        mah = 0.0
        phase = "cc"
        below_since = None
        peak_v, v_hist = 0.0, []
        i_pre = max(0.01, i_cc / 10)
        dev.set_voltage(v_pack)
        dev.set_current(i_pre if (precharge and c.v_precharge) else i_cc)
        dev.set_output(True)
        self.wait(1.5)
        if precharge and c.v_precharge:
            phase = "pre"
        msg = None
        try:
            while not self.stopped() and dev.connected:
                if not dev.wait_samples(1, timeout=1.0):
                    continue
                now = time.time()
                dt, last = now - last, now
                el = now - t0
                v = dev.state.get("out_voltage", 0.0)
                i = max(0.0, dev.state.get("out_current", 0.0))
                mah += i * dt / 3.6
                self._wh += v * i * dt / 3600
                if el > 3 and not dev.state.get("output", True):
                    return tr("Wyjście wyłączone (zabezpieczenie {p}) – ładowanie przerwane",
                              p=dev.state.get("protection", "?"))
                if el > t_max:
                    msg = tr("Przekroczono limit czasu – ładowanie przerwane")
                    break
                if phase == "pre":
                    if v >= c.v_precharge * n:
                        phase = "cc"
                        dev.set_current(i_cc)
                    elif el > 1800:
                        msg = tr("Akumulator nie osiąga napięcia ładowania wstępnego – możliwe uszkodzenie")
                        break
                elif phase == "cc":
                    if c.v_charge and dev.state.get("mode") == "CV" and el > 5:
                        phase = "cv"
                    if c.neg_dv:            # NiMH: −ΔV on a 20 s moving average
                        v_hist.append((now, v))
                        v_hist = [(t, x) for t, x in v_hist if now - t < 20]
                        v_avg = sum(x for _, x in v_hist) / len(v_hist)
                        peak_v = max(peak_v, v_avg)
                        if el > 300 and v_avg < peak_v - c.neg_dv * n:
                            phase = "done"
                            msg = tr("Wykryto −ΔV – naładowano {m} mAh", m=f"{mah:.0f}")
                elif phase == "cv":
                    if i < i_term:
                        below_since = below_since or now
                        if now - below_since > 10:
                            if keep_float and c.float_v:
                                phase = "float"
                                dev.set_voltage(c.float_v * n)
                            else:
                                phase = "done"
                                msg = tr("Naładowano – prąd spadł poniżej {t} A ({m} mAh)", t=f"{i_term:.3f}", m=f"{mah:.0f}")
                    else:
                        below_since = None
                self.sample.emit(el, v, i, mah, phase)
                if phase == "done":
                    break
        finally:
            if dev.connected and (phase != "float" or self.stopped()):
                dev.set_output(False)
        return msg

    def _on_sample(self, t, v, i, mah, phase):
        self._data.append((t, v, i))
        d = np.array(self._data)
        self.curves["v"].setData(d[:, 0], d[:, 1])
        self.curves["i"].setData(d[:, 0], d[:, 2])
        col = {"pre": T.C_WARN, "cc": T.C_I, "cv": T.C_V, "float": T.C_OK, "done": T.C_OK}[phase]
        self.phase_lbl.setText(tr(self.PHASES[phase]))
        self.phase_lbl.setStyleSheet(f"background: {T.PANEL_2}; border: 1px solid {col}; border-radius: 10px;"
                                     f" padding: 8px; color: {col};")
        self.vals["v"].setText(f"{v:.3f} V")
        self.vals["i"].setText(f"{i * 1000:.0f} mA")
        self.vals["mah"].setText(f"{mah:.0f} mAh")
        self.vals["pct"].setText(f"{100 * mah / self.cap.value():.0f} %")
        self.vals["elapsed"].setText(_fmt_dur(t))
        self.vals["wh"].setText(f"{self._wh:.2f} Wh")
        self.progress.emit(int(min(100, 100 * mah / self.cap.value())), 100)
        self.status.emit(tr(self.PHASES[phase]))
