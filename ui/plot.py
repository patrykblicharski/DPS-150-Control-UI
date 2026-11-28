"""Live V / I / P chart with history buffer, markers, statistics and CSV recording."""
from __future__ import annotations

import csv
import time
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QPushButton, QVBoxLayout, QWidget)

from . import theme as T
from .i18n import tr
from .widgets import FlowLayout, mono_font, with_tip


class RingBuffer:
    def __init__(self, capacity: int = 1_000_000):
        self.cap = capacity
        self.data = np.zeros((capacity, 4), dtype=np.float64)   # t, V, I, P
        self.n = 0

    def append(self, t, v, i, p):
        if self.n == self.cap:   # drop oldest half (amortised O(1))
            half = self.cap // 2
            self.data[:half] = self.data[self.cap - half:]
            self.n = half
        self.data[self.n] = (t, v, i, p)
        self.n += 1

    def clear(self):
        self.n = 0

    @property
    def view(self) -> np.ndarray:
        return self.data[:self.n]

    def since(self, t0: float) -> np.ndarray:
        d = self.view
        if not len(d):
            return d
        k = np.searchsorted(d[:, 0], t0)
        return d[k:]


def windows():
    return [("30 s", 30), ("1 min", 60), ("5 min", 300), ("15 min", 900), ("1 h", 3600), (tr("Całość"), 0)]


class LivePlot(QWidget):
    recording_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        pg.setConfigOptions(antialias=True, background=T.PANEL, foreground=T.MUTED)
        self.buf = RingBuffer()
        self.paused = False
        self._rec_file = None
        self._rec_writer = None
        self._rec_rows = 0
        self._pending_marker = ""
        self.markers: list[tuple[float, str, list]] = []
        self.regions: list[list] = []
        self.extra = lambda: {}     # callable providing mode / set points for recording
        self._windows = windows()

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # --- toolbar ---------------------------------------------------------
        self.window = QComboBox()
        for name, _ in self._windows:
            self.window.addItem(name)
        self.window.setCurrentIndex(1)
        with_tip(self.window, tr("Zakres osi czasu – ile ostatnich sekund widać na wykresie"))
        self.chk = {}
        for key, name, col, tip in (("v", "U", T.C_V, tr("Pokaż/ukryj wykres napięcia")),
                                    ("i", "I", T.C_I, tr("Pokaż/ukryj wykres prądu")),
                                    ("p", "P", T.C_P, tr("Pokaż/ukryj wykres mocy"))):
            c = with_tip(QCheckBox(name), tip)
            c.setChecked(True)
            c.setStyleSheet(f"QCheckBox {{ color: {col}; font-weight: 700; }}"
                            f"QCheckBox::indicator:checked {{ background: {col}; border-color: {col}; }}")
            c.toggled.connect(self._update_visibility)
            self.chk[key] = c
        self.pause_btn = with_tip(QPushButton(tr("⏸ Pauza")),
                                  tr("Zatrzymuje przewijanie (dane nadal są zbierane). W pauzie można przybliżać kółkiem "
                                     "i przesuwać wykres myszą, a statystyki dotyczą widocznego fragmentu. Ctrl+P"))
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self._set_paused)
        self.marker_btn = with_tip(QPushButton(tr("📍 Znacznik")),
                                   tr("Wstawia znacznik z opisem w bieżącej chwili (np. „podłączono moduł”). "
                                      "Znaczniki trafiają też do nagrywanego CSV. Ctrl+M"))
        self.clear_btn = with_tip(QPushButton(tr("Wyczyść")), tr("Usuwa historię pomiarów i znaczniki z wykresu"))
        self.rec_btn = with_tip(QPushButton(tr("● Nagrywaj")), tr("Zapisuje każdą próbkę na bieżąco do pliku CSV (Ctrl+R)"))
        self.rec_btn.setCheckable(True)
        self.rec_btn.toggled.connect(self._toggle_rec)
        self.export_btn = with_tip(QPushButton(tr("Eksport CSV")), tr("Zapisuje całą zebraną historię do pliku CSV"))
        self.png_btn = with_tip(QPushButton("PNG"), tr("Zapisuje obraz wykresu"))
        bar_w = QWidget()
        flow = FlowLayout(bar_w, spacing=6)
        series = QWidget()
        sl = QHBoxLayout(series)
        sl.setContentsMargins(4, 0, 8, 0)
        for c in self.chk.values():
            sl.addWidget(c)
        flow.addWidget(self.window)
        flow.addWidget(series)
        for b in (self.pause_btn, self.marker_btn, self.clear_btn, self.rec_btn, self.export_btn, self.png_btn):
            flow.addWidget(b)
        root.addWidget(bar_w)

        self.cursor_lbl = QLabel(" ")
        self.cursor_lbl.setFont(mono_font(9, False))
        self.cursor_lbl.setObjectName("muted")
        root.addWidget(self.cursor_lbl)

        # --- plots -----------------------------------------------------------
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.ci.setSpacing(4)
        self.glw.setMinimumHeight(160)
        root.addWidget(self.glw, 1)
        self.plots = {}
        self.curves = {}
        self.vlines = []
        spec = (("v", tr("Napięcie"), "V", T.C_V), ("i", tr("Prąd"), "A", T.C_I), ("p", tr("Moc"), "W", T.C_P))
        for row, (key, name, unit, col) in enumerate(spec):
            axis = pg.DateAxisItem(orientation="bottom")
            pl = self.glw.addPlot(row=row, col=0, axisItems={"bottom": axis})
            pl.showGrid(x=True, y=True, alpha=0.15)
            pl.setLabel("left", name, units=unit, color=col)
            pl.getAxis("left").setWidth(64)
            pl.setDownsampling(auto=True, mode="peak")
            pl.setClipToView(True)
            pl.setMenuEnabled(False)
            pl.hideButtons()
            if row < 2:
                pl.getAxis("bottom").setStyle(showValues=False)
            if self.plots:
                pl.setXLink(self.plots["v"])
            c = pg.mkColor(col)
            fill = pg.mkBrush(c.red(), c.green(), c.blue(), 28)
            curve = pl.plot(pen=pg.mkPen(col, width=2), fillLevel=0, brush=fill)
            vl = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen(T.MUTED, width=1, style=Qt.DashLine))
            pl.addItem(vl, ignoreBounds=True)
            vl.hide()
            self.vlines.append(vl)
            self.plots[key] = pl
            self.curves[key] = curve
        self.glw.scene().sigMouseMoved.connect(self._mouse_moved)

        # --- statistics --------------------------------------------------------
        stats = QGridLayout()
        stats.setHorizontalSpacing(18)
        stats.setVerticalSpacing(2)
        heads = [("", ""), (tr("min"), ""), (tr("max"), ""), (tr("średnia"), tr("Średnia arytmetyczna próbek w zakresie")),
                 (tr("ostatnia"), "")]
        for c, (h, tip) in enumerate(heads):
            l = QLabel(h)
            l.setObjectName("muted")
            if tip:
                with_tip(l, tip)
            stats.addWidget(l, 0, c, alignment=Qt.AlignRight)
        self.stat_lbls = {}
        for r, (key, name, unit, col) in enumerate(spec, start=1):
            l = QLabel(f"{name} [{unit}]")
            l.setStyleSheet(f"color: {col}; font-weight: 600;")
            stats.addWidget(l, r, 0)
            for c in range(1, 5):
                v = QLabel("—")
                v.setFont(mono_font(9.5, False))
                stats.addWidget(v, r, c, alignment=Qt.AlignRight)
                self.stat_lbls[(key, c)] = v
        self.int_lbl = with_tip(QLabel(""), tr("Ładunek i energia policzone w programie z próbek (całkowanie), "
                                               "niezależnie od licznika w zasilaczu"))
        self.int_lbl.setFont(mono_font(9.5, False))
        self.int_lbl.setObjectName("muted")
        stats.addWidget(self.int_lbl, 4, 0, 1, 5)
        self.stats_w = QWidget()
        self.stats_w.setLayout(stats)
        stats.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.stats_w)

        self.clear_btn.clicked.connect(self.clear)
        self.export_btn.clicked.connect(self.export_csv)
        self.png_btn.clicked.connect(self.export_png)
        self.marker_btn.clicked.connect(self.ask_marker)
        self.window.currentIndexChanged.connect(lambda _: self.refresh(force=True))

        self._timer = QTimer(self, interval=100, timeout=self.refresh)
        self._timer.start()
        self._stats_timer = QTimer(self, interval=500, timeout=self._update_stats)
        self._stats_timer.start()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # responsive: drop the statistics table and axis titles when space is short
        self.stats_w.setVisible(self.height() > 470)
        visible = sum(1 for pl in self.plots.values() if pl.isVisible()) or 1
        show_titles = (self.glw.height() / visible) > 110
        for pl in self.plots.values():
            pl.getAxis("left").showLabel(show_titles)

    # ------------------------------------------------------------------ data in
    def add_sample(self, v: float, i: float, p: float, t: float | None = None):
        t = time.time() if t is None else t
        self.buf.append(t, v, i, p)
        if self._rec_writer:
            ex = self.extra()
            self._rec_writer.writerow([datetime.fromtimestamp(t).isoformat(timespec="milliseconds"),
                                       f"{t:.3f}", f"{v:.4f}", f"{i:.4f}", f"{p:.4f}",
                                       ex.get("mode", ""), f"{ex.get('set_voltage', 0):.3f}",
                                       f"{ex.get('set_current', 0):.4f}", ex.get("output", ""),
                                       self._pending_marker])
            self._pending_marker = ""
            self._rec_rows += 1
            if self._rec_rows % 50 == 0:
                self._rec_file.flush()

    def clear(self):
        self.buf.clear()
        for _, _, items in self.markers:
            for pl, it in items:
                pl.removeItem(it)
        self.markers.clear()
        self.clear_regions()
        self.refresh(force=True)

    # ------------------------------------------------------------------ MCU stage regions
    MAX_REGIONS = 400

    def add_region(self, t0: float, t1: float, label: str, color: str):
        """Shade [t0, t1] on every chart (an MCU stage) and label it on the voltage chart."""
        c = pg.mkColor(color)
        items = []
        for pl in self.plots.values():
            # no text labels: stages repeat every few seconds and labels would pile up;
            # the colour matches the stage name in the MCU tab, the tooltip names it
            reg = pg.LinearRegionItem((t0, t1), movable=False, brush=pg.mkBrush(c.red(), c.green(), c.blue(), 45),
                                      pen=pg.mkPen(None))
            reg.setZValue(-10)
            reg.setToolTip(label)
            pl.addItem(reg, ignoreBounds=True)
            items.append((pl, reg))
        self.regions.append(items)
        while len(self.regions) > self.MAX_REGIONS:
            for pl, it in self.regions.pop(0):
                pl.removeItem(it)

    def clear_regions(self):
        for items in getattr(self, "regions", []):
            for pl, it in items:
                pl.removeItem(it)
        self.regions = []

    # ------------------------------------------------------------------ markers
    def ask_marker(self):
        text, ok = QInputDialog.getText(self, tr("Znacznik"), tr("Opis znacznika (opcjonalnie):"),
                                        text=f"M{len(self.markers) + 1}")
        if ok:
            self.add_marker(text.strip() or f"M{len(self.markers) + 1}")

    def add_marker(self, text: str, t: float | None = None, desc: str = "", color: str | None = None):
        """Vertical marker on all charts; ``desc`` shows as a tooltip and goes into CSV files."""
        d = self.buf.view
        t = t if t is not None else (d[-1, 0] if len(d) else time.time())
        col = color or T.ACCENT
        pos = 0.92 - 0.16 * (len(self.markers) % 4)        # staggered heights: close markers do not overlap
        items = []
        for key, pl in self.plots.items():
            kw = {"label": text, "labelOpts": {"color": col, "position": pos, "fill": (13, 16, 22, 200)}} \
                if key == "v" else {}
            ln = pg.InfiniteLine(pos=t, angle=90, movable=False,
                                 pen=pg.mkPen(col, width=1.2, style=Qt.DashDotLine), **kw)
            if desc:
                ln.setToolTip(f"<b>{text}</b><br>{desc}")
            pl.addItem(ln, ignoreBounds=True)
            items.append((pl, ln))
        full = f"{text}: {desc}" if desc else text
        self.markers.append((t, full, items))
        self._pending_marker = (self._pending_marker + " | " if self._pending_marker else "") + full

    def marker_list(self) -> list[tuple[float, str]]:
        return [(t, s) for t, s, _ in self.markers]

    # ------------------------------------------------------------------ drawing
    def _window_s(self) -> float:
        return self._windows[self.window.currentIndex()][1]

    def _set_paused(self, on: bool):
        self.paused = on
        self.pause_btn.setText(tr("▶ Wznów") if on else tr("⏸ Pauza"))
        for pl in self.plots.values():
            pl.setMouseEnabled(x=on, y=on)
        if not on:
            for pl in self.plots.values():
                pl.enableAutoRange(axis="y")
            self.refresh(force=True)

    def _update_visibility(self):
        for key, pl in self.plots.items():
            pl.setVisible(self.chk[key].isChecked())

    def refresh(self, force: bool = False):
        if self.paused and not force:
            return
        d = self.buf.view
        if not len(d):
            for c in self.curves.values():
                c.setData([], [])
            return
        win = self._window_s()
        now = d[-1, 0]
        if win:
            d = self.buf.since(now - win * 1.05)
        for col, key in ((1, "v"), (2, "i"), (3, "p")):
            self.curves[key].setData(d[:, 0], d[:, col])
        if not self.paused:
            x0 = (now - win) if win else self.buf.view[0, 0]
            self.plots["v"].setXRange(x0, max(now, x0 + 1), padding=0.01)

    def _mouse_moved(self, pos):
        d = self.buf.view
        if not len(d):
            return
        for pl in self.plots.values():
            if pl.isVisible() and pl.sceneBoundingRect().contains(pos):
                x = pl.vb.mapSceneToView(pos).x()
                k = int(np.clip(np.searchsorted(d[:, 0], x), 0, len(d) - 1))
                t, v, i, p = d[k]
                for vl in self.vlines:
                    vl.setPos(t)
                    vl.show()
                ts = datetime.fromtimestamp(t).strftime("%H:%M:%S.%f")[:-3]
                self.cursor_lbl.setText(f"⌖ {ts}    U = {v:.3f} V    I = {i:.4f} A    P = {p:.3f} W")
                return
        for vl in self.vlines:
            vl.hide()

    def _update_stats(self):
        d = self.buf.view
        if self.paused:
            x0, x1 = self.plots["v"].vb.viewRange()[0]
            d = d[(d[:, 0] >= x0) & (d[:, 0] <= x1)] if len(d) else d
        elif self._window_s():
            d = self.buf.since(d[-1, 0] - self._window_s()) if len(d) else d
        if len(d) < 1:
            return
        fmt = {"v": "{:.3f}", "i": "{:.4f}", "p": "{:.3f}"}
        for col, key in ((1, "v"), (2, "i"), (3, "p")):
            s = d[:, col]
            for c, val in enumerate((s.min(), s.max(), s.mean(), s[-1]), start=1):
                self.stat_lbls[(key, c)].setText(fmt[key].format(val))
        if len(d) > 1:
            dt = np.diff(d[:, 0])
            dt = np.where(dt > 5, 0, dt)  # do not integrate over gaps (disconnects)
            ah = float(np.sum((d[1:, 2] + d[:-1, 2]) / 2 * dt)) / 3600
            wh = float(np.sum((d[1:, 3] + d[:-1, 3]) / 2 * dt)) / 3600
            span = d[-1, 0] - d[0, 0]
            rate = (len(d) - 1) / span if span > 0 else 0
            self.int_lbl.setText(tr("zakres: {s} s · {n} próbek ({r}/s) · całka PC: {ah} mAh · {wh} mWh",
                                    s=f"{span:,.1f}", n=f"{len(d):,}", r=f"{rate:.1f}",
                                    ah=f"{ah * 1000:.3f}", wh=f"{wh * 1000:.3f}"))

    # ------------------------------------------------------------------ files
    def _toggle_rec(self, on: bool):
        if on:
            name = f"dps150_{datetime.now():%Y%m%d_%H%M%S}.csv"
            path, _ = QFileDialog.getSaveFileName(self, tr("Nagrywanie do pliku CSV"), name, "CSV (*.csv)")
            if not path:
                self.rec_btn.blockSignals(True)
                self.rec_btn.setChecked(False)
                self.rec_btn.blockSignals(False)
                return
            self._rec_file = open(path, "w", newline="", encoding="utf-8")
            self._rec_writer = csv.writer(self._rec_file, delimiter=";")
            self._rec_writer.writerow(["timestamp", "unix_s", "U_V", "I_A", "P_W", "mode",
                                       "U_set_V", "I_set_A", "output", "marker"])
            self._rec_rows = 0
            self.rec_btn.setText(tr("■ Stop zapisu"))
            self.rec_btn.setStyleSheet(f"QPushButton {{ background: #3a1620; border-color: {T.C_BAD}; color: {T.C_BAD}; }}")
        else:
            if self._rec_file:
                self._rec_file.close()
            self._rec_file = self._rec_writer = None
            self.rec_btn.setText(tr("● Nagrywaj"))
            self.rec_btn.setStyleSheet("")
        self.recording_changed.emit(on)

    @property
    def recording_rows(self) -> int:
        return self._rec_rows if self._rec_writer else 0

    def export_csv(self):
        d = self.buf.view
        if not len(d):
            return
        name = f"dps150_history_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, tr("Eksport historii"), name, "CSV (*.csv)")
        if not path:
            return
        marks = {}
        for t, text in self.marker_list():
            k = int(np.clip(np.searchsorted(d[:, 0], t), 0, len(d) - 1))
            marks[k] = (marks[k] + " | " if k in marks else "") + text
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["timestamp", "unix_s", "U_V", "I_A", "P_W", "marker"])
            for k, (t, v, i, p) in enumerate(d):
                w.writerow([datetime.fromtimestamp(t).isoformat(timespec="milliseconds"),
                            f"{t:.3f}", f"{v:.4f}", f"{i:.4f}", f"{p:.4f}", marks.get(k, "")])

    def export_png(self):
        from pyqtgraph.exporters import ImageExporter
        name = f"dps150_chart_{datetime.now():%Y%m%d_%H%M%S}.png"
        path, _ = QFileDialog.getSaveFileName(self, tr("Zapisz wykres"), name, "PNG (*.png)")
        if path:
            ex = ImageExporter(self.glw.scene())
            ex.parameters()["width"] = max(1600, self.glw.width() * 2)
            ex.export(path)

    def stop_recording(self):
        if self.rec_btn.isChecked():
            self.rec_btn.setChecked(False)
