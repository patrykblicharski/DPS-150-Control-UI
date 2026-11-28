"""Compare recordings (CSV files or snapshots of the live session) and show histograms."""
from __future__ import annotations

import os
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QCheckBox)

from dps150.analysis import integrate, load_csv

from .i18n import tr
from .widgets import resizable_columns, add_row, ispin, with_tip

PALETTE = ["#5b8cff", "#ffc857", "#2ee6a6", "#ff5fa2", "#3fd0ff", "#c084fc", "#ff8a4c", "#a3e635"]


class AnalysisTab(QWidget):
    def __init__(self, get_session, parent=None):
        super().__init__(parent)
        self.get_session = get_session      # callable → (np.ndarray [t,V,I,P], [(t, text)])
        self.sets: list[dict] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        intro = QLabel(tr("Porównuj nagrania: wczytaj pliki CSV zapisane przez program lub zrób migawkę bieżącej sesji. "
                          "Przebiegi są wyrównane do początku (czas względny), a histogram pokazuje, jak często "
                          "występowały dane wartości – np. prąd spoczynku vs. szczyty."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.split = split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        with_tip(self.list, tr("Zaznacz pola wyboru, aby pokazać/ukryć przebieg. Kolor odpowiada linii na wykresie."))
        sl.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.add_btn = with_tip(QPushButton(tr("+ CSV…")), tr("Wczytaj nagranie CSV (z nagrywania lub eksportu)"))
        self.snap_btn = with_tip(QPushButton(tr("📸 Migawka sesji")), tr("Kopia bieżącej historii z wykresu na żywo (razem ze znacznikami)"))
        self.del_btn = with_tip(QPushButton(tr("Usuń")), tr("Usuń zaznaczony przebieg z listy"))
        for b in (self.add_btn, self.snap_btn, self.del_btn):
            row.addWidget(b)
        sl.addLayout(row)
        opts = QFormLayout()
        self.series = QComboBox()
        self.series.addItems([tr("Prąd [A]"), tr("Napięcie [V]"), tr("Moc [W]")])
        self.bins = ispin(10, 400, 60)
        self.show_marks = QCheckBox(tr("Pokaż znaczniki"))
        self.show_marks.setChecked(True)
        add_row(opts, tr("Wielkość"), self.series, tr("Która wielkość jest rysowana i analizowana"))
        add_row(opts, tr("Przedziały histogramu"), self.bins, tr("Na ile przedziałów podzielić zakres wartości w histogramie"))
        opts.addRow(self.show_marks)
        sl.addLayout(opts)
        split.addWidget(side)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setLabel("bottom", tr("czas od początku nagrania"), units="s")
        self.plot.addLegend(offset=(-10, 10))
        rl.addWidget(self.plot, 3)
        self.hist = pg.PlotWidget()
        self.hist.showGrid(x=True, y=True, alpha=0.15)
        self.hist.setLabel("left", tr("udział czasu"), units="%")
        rl.addWidget(self.hist, 2)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([tr("Nazwa"), tr("Czas [s]"), tr("Próbki"), tr("Średnia"), tr("Min"),
                                              tr("Max"), "mAh", "mWh"])
        resizable_columns(self.table, [190, 80, 80, 90, 90, 90, 80, 80])
        self.table.setMaximumHeight(160)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        rl.addWidget(self.table)
        split.addWidget(right)
        split.setSizes([300, 800])

        self.add_btn.clicked.connect(self.add_csv)
        self.snap_btn.clicked.connect(self.snapshot)
        self.del_btn.clicked.connect(self.remove)
        self.list.itemChanged.connect(lambda _: self.redraw())
        self.series.currentIndexChanged.connect(lambda _: self.redraw())
        self.bins.valueChanged.connect(lambda _: self.redraw())
        self.show_marks.toggled.connect(lambda _: self.redraw())

    # ---------------------------------------------------------------- data sets
    def _add(self, name, d):
        if len(d["t"]) < 2:
            QMessageBox.information(self, tr("Brak danych"), tr("Przebieg zawiera za mało próbek."))
            return
        col = PALETTE[len(self.sets) % len(PALETTE)]
        d["name"], d["color"] = name, col
        self.sets.append(d)
        it = QListWidgetItem(f"■  {name}")
        it.setForeground(QColor(col))
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked)
        self.list.blockSignals(True)
        self.list.addItem(it)
        self.list.blockSignals(False)
        self.redraw()

    def add_file(self, path: str, name: str | None = None):
        """Load a CSV recording (e.g. the automatic capture of a selective test)."""
        try:
            self._add(name or os.path.basename(path), load_csv(path))
        except Exception as e:
            QMessageBox.warning(self, tr("Błąd"), tr("Nie udało się wczytać {f}:\n{e}", f=path, e=e))

    def add_csv(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Wczytaj nagrania CSV"), "", "CSV (*.csv)")
        for p in paths:
            try:
                self._add(os.path.basename(p), load_csv(p))
            except Exception as e:
                QMessageBox.warning(self, tr("Błąd"), tr("Nie udało się wczytać {f}:\n{e}", f=p, e=e))

    def snapshot(self):
        buf, marks = self.get_session()
        if len(buf) < 2:
            QMessageBox.information(self, tr("Brak danych"), tr("Wykres na żywo jest pusty."))
            return
        d = {"t": buf[:, 0].copy(), "v": buf[:, 1].copy(), "i": buf[:, 2].copy(), "p": buf[:, 3].copy(),
             "markers": list(marks)}
        self._add(tr("Sesja {t}", t=datetime.now().strftime("%H:%M:%S")), d)

    def remove(self):
        r = self.list.currentRow()
        if r >= 0:
            self.list.takeItem(r)
            self.sets.pop(r)
            self.redraw()

    # ---------------------------------------------------------------- drawing
    def redraw(self):
        key = ("i", "v", "p")[self.series.currentIndex()]
        unit = ("A", "V", "W")[self.series.currentIndex()]
        self.plot.clear()
        self.hist.clear()
        if self.plot.plotItem.legend:
            self.plot.plotItem.legend.clear()
        self.plot.setLabel("left", self.series.currentText().split(" [")[0], units=unit)
        self.hist.setLabel("bottom", self.series.currentText().split(" [")[0], units=unit)
        shown = [(k, s) for k, s in enumerate(self.sets) if self.list.item(k).checkState() == Qt.Checked]
        self.table.setRowCount(len(shown))
        if not shown:
            return
        lo = min(float(s[key].min()) for _, s in shown)
        hi = max(float(s[key].max()) for _, s in shown)
        if hi <= lo:
            hi = lo + 1e-6
        width = (hi - lo) / self.bins.value()
        for row, (k, s) in enumerate(shown):
            t = s["t"] - s["t"][0]
            y = s[key]
            col = s["color"]
            self.plot.plot(t, y, pen=pg.mkPen(col, width=1.6), name=s["name"])
            if self.show_marks.isChecked():
                for n, (mt, text) in enumerate(s.get("markers", [])):
                    self.plot.addItem(pg.InfiniteLine(pos=mt - s["t"][0], angle=90,
                                                      pen=pg.mkPen(col, width=1, style=Qt.DashDotLine),
                                                      label=text, labelOpts={"color": col,
                                                                             "position": 0.9 - 0.16 * (n % 4)}))
            # time-weighted histogram (share of time spent in each bin)
            dt = np.diff(s["t"], append=s["t"][-1])
            dt = np.where(dt > 5, 0, dt)
            h, e = np.histogram(y, bins=self.bins.value(), range=(lo, hi), weights=dt)
            total = h.sum() or 1
            c = pg.mkColor(col)
            bars = pg.BarGraphItem(x0=e[:-1], width=width, height=100 * h / total,
                                   brush=pg.mkBrush(c.red(), c.green(), c.blue(), 110), pen=pg.mkPen(col))
            self.hist.addItem(bars)
            # stats
            ah = integrate(s["t"], s["i"]) / 3.6
            wh = integrate(s["t"], s["p"]) / 3.6
            vals = [s["name"], f"{t[-1]:.1f}", str(len(t)), f"{np.mean(y):.4f}", f"{y.min():.4f}", f"{y.max():.4f}",
                    f"{ah:.3f}", f"{wh:.2f}"]
            for c_, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c_ == 0:
                    it.setForeground(QColor(col))
                self.table.setItem(row, c_, it)


