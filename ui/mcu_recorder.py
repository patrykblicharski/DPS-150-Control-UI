"""Recording window of the MCU tab.

A live chart of the supply's current (and voltage) with every MCU activity seen while
recording – commands, on-demand stages, duty-cycle stages, selective tests and firmware
markers. Repeats of the same activity with the same arguments gather in one list entry;
numeric and boolean results can be plotted over time, text results become markers with
the full answer in a tooltip, and the markers of every entry can be switched on and off.
"""
from __future__ import annotations

import csv
import os
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QLabel, QPushButton, QSplitter,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import theme as T
from .i18n import tr
from .mcu_panels import STATUS_ICONS, fmt_value, html
from .widgets import ConsoleDrawer, FlowLayout, mono_font, with_tip

COLORS = ["#3fd0ff", "#ffc857", "#2ee6a6", "#ff8a4c", "#a78bfa", "#ff5fa2", "#2dd4bf", "#5b8cff", "#a3e635", "#f472b6"]
BOOL_WORDS = {"true": 1.0, "false": 0.0, "on": 1.0, "off": 0.0, "yes": 1.0, "no": 0.0, "high": 1.0, "low": 0.0}
MAX_EVENT_MARKS = 200          # per entry – long duty-cycle sessions would bury the chart in lines


def as_number(v):
    """(value, is_bool) for plottable results, None for text."""
    if isinstance(v, bool):
        return float(v), True
    if isinstance(v, (int, float)):
        return float(v), False
    b = BOOL_WORDS.get(str(v).strip().lower())
    return (b, True) if b is not None else None


def burst_labels(events, gap: float = 1.5) -> list[str]:
    """Chart labels for a list of events: a burst of repeats (less than ``gap`` s apart) gets
    one label "name ×n" on its first event, the rest get none (lines and tooltips stay)."""
    out = [""] * len(events)
    first, n, last_end = None, 0, None
    for k, ev in enumerate(events):
        if not ev.label:
            continue
        if first is not None and ev.t0 - last_end < gap and ev.label == events[first].label:
            n += 1
        else:
            first, n = k, 1
        out[first] = events[first].label + (f" ×{n}" if n > 1 else "")
        last_end = max(ev.t1, ev.t0)
    return out


def write_capture(path: str, d: np.ndarray, marks):
    """Supply samples d [t, V, I, P] with markers [(t, text)] in the app's CSV format."""
    idx = {}
    for t, text in marks:
        k = int(np.clip(np.searchsorted(d[:, 0], t), 0, len(d) - 1))
        idx[k] = (idx[k] + " | " if k in idx else "") + text
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["timestamp", "unix_s", "U_V", "I_A", "P_W", "marker"])
        for k, (t, v, i, p) in enumerate(d):
            w.writerow([datetime.fromtimestamp(t).isoformat(timespec="milliseconds"), f"{t:.3f}",
                        f"{v:.4f}", f"{i:.4f}", f"{p:.4f}", idx.get(k, "")])


def temp_csv(prefix: str) -> str:
    folder = os.path.join(tempfile.gettempdir(), "DPS150-Control")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.csv")


@dataclass
class Event:
    t0: float
    t1: float
    label: str
    tip: str


@dataclass
class Activity:
    """One list entry: all runs of the same activity with the same arguments."""
    key: tuple
    name: str
    color: str
    show_marks: bool = True
    events: list = field(default_factory=list)                 # Event
    series: dict = field(default_factory=dict)                 # (key, unit) -> [(t, value)]
    bools: set = field(default_factory=set)                    # series keys holding booleans
    text: dict = field(default_factory=dict)                   # key -> latest text value
    shown: set = field(default_factory=set)                    # series keys plotted
    item: QTreeWidgetItem | None = None


class McuRecorder(QWidget):
    def __init__(self, get_samples, on_capture=None, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(tr("MCU – nagrywanie czynności"))
        self.resize(1500, 850)
        self.get_samples = get_samples
        self.on_capture = on_capture or (lambda path, name: None)
        self.recording = False
        self.t0: float | None = None
        self.t1: float | None = None
        self._frozen: np.ndarray | None = None
        self.acts: dict[tuple, Activity] = {}
        self._dirty = False
        self._filling = False
        self._items: list = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 6)
        bar_w = QWidget()
        flow = FlowLayout(bar_w, spacing=6)
        self.rec_btn = with_tip(QPushButton(tr("● REC")),
                                tr("Start: nowe nagranie – od teraz każda czynność MCU trafia na listę, a wykres pokazuje "
                                   "pomiary zasilacza. Stop: zamraża nagranie (można je przeglądać i zapisać)."))
        self.rec_btn.setCheckable(True)
        self.rec_btn.setMinimumWidth(110)
        self.window = QComboBox()
        for name, s in ((tr("Całość"), 0), ("30 s", 30), ("1 min", 60), ("5 min", 300)):
            self.window.addItem(name, s)
        with_tip(self.window, tr("Zakres osi czasu w czasie nagrywania (po zatrzymaniu widać całość)"))
        self.chk_v = with_tip(QCheckBox(tr("Napięcie")), tr("Pokaż także wykres napięcia"))
        self.chk_v.setStyleSheet(f"QCheckBox {{ color: {T.C_V}; font-weight: 700; }}")
        self.all_marks = with_tip(QCheckBox(tr("Znaczniki")), tr("Włącza / wyłącza znaczniki wszystkich pozycji naraz"))
        self.all_marks.setChecked(True)
        self.analysis_btn = with_tip(QPushButton(tr("📤 Do Analizy")),
                                     tr("Zapisuje nagranie (pomiary zasilacza + znaczniki widocznych pozycji) do "
                                        "tymczasowego CSV i otwiera je w zakładce Analiza"))
        self.csv_btn = with_tip(QPushButton(tr("Eksport danych")),
                                tr("Zapisuje wszystkie zdarzenia z listy (czas, czynność, wynik, dane) do pliku CSV"))
        self.clear_btn = with_tip(QPushButton(tr("Wyczyść")), tr("Usuwa nagranie i listę czynności"))
        self.info = QLabel(tr("Naciśnij ● REC, aby zacząć."))
        self.info.setObjectName("muted")
        self.info.setFont(mono_font(9, False))
        for w in (self.rec_btn, self.window, self.chk_v, self.all_marks, self.analysis_btn, self.csv_btn,
                  self.clear_btn, self.info):
            flow.addWidget(w)
        root.addWidget(bar_w)

        split = QSplitter(Qt.Horizontal)
        root.addWidget(split, 1)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels([tr("Czynność"), "×", tr("Ostatnio")])
        self.tree.headerItem().setToolTip(0, tr("Pole wyboru przy czynności – jej znaczniki na wykresie; przy wielkości "
                                                "– jej przebieg w czasie w osobnym wierszu wykresu"))
        self.tree.setColumnWidth(0, 250)
        self.tree.setColumnWidth(1, 40)
        self.tree.setMinimumWidth(300)
        with_tip(self.tree, tr("Każda czynność (komenda / etap z tym samym parametrem) zbiera swoje powtórzenia. "
                               "Zaznacz wielkość liczbową lub logiczną, aby dodać ją do wykresu; tekst jest pokazywany "
                               "w dymku znacznika."))
        split.addWidget(self.tree)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.cursor_lbl = QLabel(" ")
        self.cursor_lbl.setFont(mono_font(9, False))
        self.cursor_lbl.setObjectName("muted")
        rl.addWidget(self.cursor_lbl)
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.ci.setSpacing(4)
        rl.addWidget(self.glw, 1)
        self.plots = {}            # "i", "v" and one row per plotted quantity: ("s", activity key, series key)
        self.curves = {}
        for row, (key, name, unit, col) in enumerate((("i", tr("Prąd"), "mA", T.C_I), ("v", tr("Napięcie"), "V", T.C_V))):
            pl = self._new_plot(row, name, unit, col)
            c = pg.mkColor(col)
            self.curves[key] = pl.plot(pen=pg.mkPen(col, width=1.6), fillLevel=0,
                                       brush=pg.mkBrush(c.red(), c.green(), c.blue(), 24))
            self.plots[key] = pl
        self.glw.scene().sigMouseMoved.connect(self._mouse_moved)
        split.addWidget(right)
        split.setSizes([360, 1100])
        split.setStretchFactor(1, 1)

        self.drawer = ConsoleDrawer("mcu")
        root.addWidget(self.drawer)

        self.rec_btn.toggled.connect(self._toggle)
        self.clear_btn.clicked.connect(self.clear)
        self.analysis_btn.clicked.connect(self.to_analysis)
        self.csv_btn.clicked.connect(self.export_events)
        self.chk_v.toggled.connect(lambda _: self._layout_plots())
        self.all_marks.toggled.connect(self._set_all_marks)
        self.window.currentIndexChanged.connect(lambda _: self.refresh())
        self.tree.itemChanged.connect(self._item_changed)
        self._timer = QTimer(self, interval=300, timeout=self.refresh)
        self._layout_plots()
        self._style_rec()

    def _new_plot(self, row: int, name: str, unit: str, col: str):
        pl = self.glw.addPlot(row=row, col=0, axisItems={"bottom": pg.DateAxisItem(orientation="bottom")})
        pl.showGrid(x=True, y=True, alpha=0.15)
        pl.setLabel("left", name, units=unit or None, color=col)
        pl.getAxis("left").setWidth(64)
        pl.getAxis("left").enableAutoSIPrefix(False)     # firmware units ("mV") must not become "kmV"
        pl.setMenuEnabled(False)
        pl.hideButtons()
        if "i" in self.plots:
            pl.setXLink(self.plots["i"])
        return pl

    # ---------------------------------------------------------------- recording
    def _toggle(self, on: bool):
        if on:
            self.clear()
            self.t0, self.t1 = time.time(), None
            self.recording = True
            self._timer.start()
        else:
            self.recording = False
            self.t1 = time.time()
            self._frozen = self._samples().copy()
            self._timer.stop()
            self._dirty = True
            self.refresh()
        self._style_rec()

    def _style_rec(self):
        on = self.rec_btn.isChecked()
        self.rec_btn.setText(tr("■ Stop") if on else tr("● REC"))
        col = T.C_BAD if on else T.MUTED
        self.rec_btn.setStyleSheet(f"QPushButton {{ color: {col}; font-weight: 800; }}")

    def start(self):
        if not self.rec_btn.isChecked():
            self.rec_btn.setChecked(True)

    def stop(self):
        if self.rec_btn.isChecked():
            self.rec_btn.setChecked(False)

    def clear(self):
        self.acts.clear()
        self._filling = True
        self.tree.clear()
        self._filling = False
        self._frozen = None
        if not self.recording:
            self.t0 = self.t1 = None
        self._layout_plots()
        self.refresh()

    def _samples(self) -> np.ndarray:
        if self._frozen is not None and not self.recording:
            return self._frozen
        d = self.get_samples()
        if self.t0 is None or not len(d):
            return d[:0]
        k = np.searchsorted(d[:, 0], self.t0 - 0.5)
        k1 = len(d) if self.t1 is None else np.searchsorted(d[:, 0], self.t1 + 0.5)
        return d[k:k1]

    def _accepts(self, t: float) -> bool:
        return self.recording and self.t0 is not None and t >= self.t0 - 1.0

    # ---------------------------------------------------------------- activities in
    def _activity(self, key: tuple, name: str, marks: bool = True) -> Activity:
        a = self.acts.get(key)
        if a is not None and a.name != name:        # e.g. a stage seen before HELLO brought its name
            a.name = name
            self._filling = True
            a.item.setText(0, name)
            self._filling = False
        if a is None:
            a = Activity(key, name, COLORS[len(self.acts) % len(COLORS)], show_marks=marks and self.all_marks.isChecked())
            it = QTreeWidgetItem([name, "0", ""])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if a.show_marks else Qt.Unchecked)
            it.setForeground(0, QColor(a.color))
            f = QFont(it.font(0))
            f.setBold(True)
            it.setFont(0, f)
            it.setData(0, Qt.UserRole, key)
            it.setToolTip(0, tr("Zaznaczone – znaczniki tej czynności na wykresie"))
            self._filling = True
            self.tree.addTopLevelItem(it)
            self._filling = False
            a.item = it
            self.acts[key] = a
        return a

    def _add_event(self, a: Activity, ev: Event, data=()):
        a.events.append(ev)
        for p in data:
            num = as_number(p.value)
            if num is None:
                a.text[p.key] = str(p.value)
                continue
            sk = (p.key, p.unit)
            a.series.setdefault(sk, []).append((p.t, num[0]))
            if num[1]:
                a.bools.add(sk)
        self._update_item(a)
        self._dirty = True

    def _update_item(self, a: Activity):
        self._filling = True
        it = a.item
        it.setText(1, str(len(a.events)))
        it.setText(2, datetime.fromtimestamp(a.events[-1].t0).strftime("%H:%M:%S") if a.events else "")
        it.setToolTip(2, a.events[-1].tip if a.events else "")
        have = {it.child(k).data(0, Qt.UserRole + 1): it.child(k) for k in range(it.childCount())}
        for sk, pts in a.series.items():
            ch = have.get(("s",) + sk)
            if ch is None:
                ch = QTreeWidgetItem([""])
                ch.setFlags(ch.flags() | Qt.ItemIsUserCheckable)
                ch.setCheckState(0, Qt.Checked if sk in a.shown else Qt.Unchecked)
                ch.setData(0, Qt.UserRole + 1, ("s",) + sk)
                ch.setToolTip(0, tr("Zaznacz, aby pokazać przebieg tej wielkości w osobnym wierszu wykresu (najwyżej 6 naraz)"))
                it.addChild(ch)
                it.setExpanded(True)
            kind = tr("0/1") if sk in a.bools else (sk[1] or "")
            ch.setText(0, f"📈 {sk[0]}" + (f"  [{kind}]" if kind else ""))
            ch.setText(1, str(len(pts)))
            last = pts[-1][1]
            ch.setText(2, (("1" if last else "0") if sk in a.bools else fmt_value(last, sk[1])))
        for key, val in a.text.items():
            ch = have.get(("t", key))
            if ch is None:
                ch = QTreeWidgetItem([""])
                ch.setData(0, Qt.UserRole + 1, ("t", key))
                ch.setForeground(0, QColor(T.MUTED))
                it.addChild(ch)
                it.setExpanded(True)
            ch.setText(0, f"💬 {key}")
            ch.setText(2, val)
            ch.setToolTip(0, tr("Tekst – pokazywany w dymku znacznika"))
            ch.setToolTip(2, val)
        self._filling = False

    def add_execution(self, ex, name: str):
        if not self._accepts(ex.t0):
            return
        title = f"{name} ({ex.args})" if ex.args else name
        a = self._activity(("exec", ex.id, ex.args), title)
        icon = STATUS_ICONS.get(ex.status, "?")
        lines = [f"<b>{html(title)}</b> &nbsp; {icon} {html(ex.status.upper())}",
                 f"{datetime.fromtimestamp(ex.t0):%H:%M:%S.%f}"[:-3] + f" · {(ex.t1 - ex.t0) * 1000:.0f} ms"]
        lines += [f"{html(p.key)} = {html(fmt_value(p.value, p.unit))}" for p in ex.data]
        if ex.msg:
            lines.append(f"<i>{html(ex.msg)}</i>")
        label = name if ex.status == "ok" else f"{icon} {name}"
        self._add_event(a, Event(ex.t0, ex.t1, label, "<br>".join(lines)), ex.data)

    def add_interval(self, iv, name: str, data=()):
        if not self._accepts(iv.t0):
            return
        a = self._activity(("cycle", iv.stage), "↻ " + name, marks=False)     # frequent: markers off by default
        lines = [f"<b>{html(name)}</b> – {tr('etap cyklu')}",
                 f"{datetime.fromtimestamp(iv.t0):%H:%M:%S.%f}"[:-3] + f" · {(iv.t1 - iv.t0) * 1000:.0f} ms"]
        lines += [f"{html(p.key)} = {html(fmt_value(p.value, p.unit))}" for p in data]
        self._add_event(a, Event(iv.t0, iv.t1, name, "<br>".join(lines)), data)

    def add_mark(self, mk):
        if not self._accepts(mk.t):
            return
        a = self._activity(("mark",), tr("📍 Znaczniki z układu"))
        tip = f"<b>{html(mk.name)}</b>" + (f"<br>{html(mk.desc)}" if mk.desc else "")
        self._add_event(a, Event(mk.t, mk.t, mk.name, tip))

    def add_test(self, t0: float, t1: float, marks):
        """A finished selective test: marks = [(t, name, description)]."""
        if not self._accepts(t1):
            return
        a = self._activity(("test", round(t0, 3)), tr("Test wybiórczy {t}", t=datetime.fromtimestamp(t0).strftime("%H:%M:%S")))
        for t, name, desc in marks:
            self._add_event(a, Event(t, t, name, f"<b>{html(name)}</b><br>{html(desc)}"))
        a.events.append(Event(t0, t1, "", ""))           # region of the whole test (no own marker)
        self._update_item(a)

    # ---------------------------------------------------------------- list interaction
    def _item_changed(self, it, col):
        if self._filling or col != 0:
            return
        if it.parent() is None:
            a = self.acts.get(it.data(0, Qt.UserRole))
            if a:
                a.show_marks = it.checkState(0) == Qt.Checked
        else:
            a = self.acts.get(it.parent().data(0, Qt.UserRole))
            tag = it.data(0, Qt.UserRole + 1)
            if a and tag and tag[0] == "s":
                (a.shown.add if it.checkState(0) == Qt.Checked else a.shown.discard)(tag[1:])
                self._layout_plots()
        self._dirty = True
        self.refresh()

    def _set_all_marks(self, on: bool):
        self._filling = True
        for a in self.acts.values():
            a.show_marks = on
            a.item.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self._filling = False
        self._dirty = True
        self.refresh()

    MAX_SERIES_ROWS = 6

    def _wanted_series(self):
        return [("s", a.key, sk) for a in self.acts.values() for sk in sorted(a.shown)][:self.MAX_SERIES_ROWS]

    def _layout_plots(self):
        """Supply rows plus one chart row per plotted quantity – each with its own unit and scale."""
        for key in [k for k in self.plots if k not in ("i", "v")]:
            self._items = [(p, it) for p, it in self._items if p is not self.plots[key]]
            self.glw.removeItem(self.plots.pop(key))
        v = self.plots["v"]
        in_layout = v.scene() is not None
        if self.chk_v.isChecked() and not in_layout:          # a hidden row would still take its share of height
            self.glw.addItem(v, row=1, col=0)
        elif not self.chk_v.isChecked() and in_layout:
            self.glw.removeItem(v)
        v.setVisible(self.chk_v.isChecked())
        lay = self.glw.ci.layout
        lay.setRowStretchFactor(0, 3)
        lay.setRowStretchFactor(1, 2 if self.chk_v.isChecked() else 0)
        for n, key in enumerate(self._wanted_series()):
            a, sk = self.acts[key[1]], key[2]
            col = COLORS[(list(self.acts).index(a.key) + 3 * n) % len(COLORS)]
            pl = self._new_plot(2 + n, sk[0], "0/1" if sk in a.bools else sk[1], col)
            pl.addLegend(offset=(8, 4), labelTextColor=T.TEXT)
            pl.series_color = col
            lay.setRowStretchFactor(2 + n, 2)
            self.plots[key] = pl
        visible = [k for k, pl in self.plots.items() if pl.isVisible()]
        for k, pl in self.plots.items():
            pl.getAxis("bottom").setStyle(showValues=(k == visible[-1]))
        self._dirty = True

    # ---------------------------------------------------------------- drawing
    def refresh(self):
        d = self._samples()
        if len(d):
            self.curves["i"].setData(d[:, 0], d[:, 2] * 1000.0)
            self.curves["v"].setData(d[:, 0], d[:, 1])
        else:
            for c in self.curves.values():
                c.setData([], [])
        if self._dirty:
            self._dirty = False
            self._redraw_overlays()
        win = self.window.currentData()
        pl = self.plots["i"]
        if self.recording and win and len(d):
            now = d[-1, 0]
            pl.setXRange(now - win, now, padding=0)
        else:
            pl.enableAutoRange(axis="x")
        for pl in self.plots.values():
            pl.enableAutoRange(axis="y")
        self._update_info(d)

    def _update_info(self, d):
        if self.t0 is None:
            self.info.setText(tr("Naciśnij ● REC, aby zacząć."))
            return
        end = time.time() if self.recording else (self.t1 or self.t0)
        s = int(end - self.t0)
        n = sum(len(a.events) for a in self.acts.values())
        state = "● " if self.recording else "■ "
        self.info.setText(state + tr("{m:02d}:{s:02d} · {n} zdarzeń · {k} pozycji · {p} próbek",
                                     m=s // 60, s=s % 60, n=n, k=len(self.acts), p=len(d)))

    def _redraw_overlays(self):
        for pl, it in self._items:
            pl.removeItem(it)
        self._items = []
        visible = [k for k, pl in self.plots.items() if pl.isVisible()]
        top = self.plots["i"]
        n_label = 0
        for a in self.acts.values():
            if a.show_marks:
                c = pg.mkColor(a.color)
                evs = a.events[-MAX_EVENT_MARKS:]
                labels = burst_labels(evs)
                for ev, label in zip(evs, labels):
                    if ev.t1 - ev.t0 > 0.03:
                        reg = pg.LinearRegionItem((ev.t0, ev.t1), movable=False, pen=pg.mkPen(None),
                                                  brush=pg.mkBrush(c.red(), c.green(), c.blue(), 30))
                        reg.setZValue(-10)
                        if ev.tip:
                            reg.setToolTip(ev.tip)
                        top.addItem(reg, ignoreBounds=True)
                        self._items.append((top, reg))
                    if not ev.label:
                        continue
                    for k in visible:
                        kw = {}
                        if k == "i" and label:
                            kw = {"label": label, "labelOpts": {"color": a.color, "position": 0.93 - 0.14 * (n_label % 5),
                                                                "fill": (13, 16, 22, 200)}}
                        ln = pg.InfiniteLine(pos=ev.t0, angle=90, movable=False,
                                             pen=pg.mkPen(a.color, width=1.1, style=Qt.DashLine), **kw)
                        ln.setToolTip(ev.tip)
                        self.plots[k].addItem(ln, ignoreBounds=True)
                        self._items.append((self.plots[k], ln))
                    if label:
                        n_label += 1
        # one row per plotted quantity
        for key in self._wanted_series():
            a, sk = self.acts[key[1]], key[2]
            pts = a.series.get(sk)
            pl = self.plots.get(key)
            if not pts or pl is None:
                continue
            col = pl.series_color
            x = np.array([p[0] for p in pts])
            y = np.array([p[1] for p in pts])
            if sk in a.bools:               # steps: the state holds until the next reading
                x, y = np.repeat(x, 2)[1:], np.repeat(y, 2)[:-1]
            # a constant value must not collapse the axis into identical tick labels
            pl.setLimits(minYRange=max(float(np.max(np.abs(y))) * 0.02, 1e-3))
            item = pl.plot(x, y, pen=pg.mkPen(col, width=1.8), symbol=None if sk in a.bools else "o",
                           symbolSize=6, symbolBrush=col, symbolPen=None, name=f"{a.name} · {sk[0]}")
            self._items.append((pl, item))

    def _mouse_moved(self, pos):
        for pl in self.plots.values():
            if pl.isVisible() and pl.sceneBoundingRect().contains(pos):
                t = pl.vb.mapSceneToView(pos).x()
                d = self._samples()
                if not len(d) or t <= 0:
                    return
                k = int(np.clip(np.searchsorted(d[:, 0], t), 0, len(d) - 1))
                self.cursor_lbl.setText(f"⌖ {datetime.fromtimestamp(d[k, 0]):%H:%M:%S.%f}"[:-3] +
                                        f"   U = {d[k, 1]:.3f} V   I = {d[k, 2] * 1000:.1f} mA   P = {d[k, 3]:.3f} W")
                return

    # ---------------------------------------------------------------- export
    def _visible_marks(self):
        out = []
        for a in self.acts.values():
            if a.show_marks:
                out += [(ev.t0, ev.label) for ev in a.events if ev.label]
        return sorted(out)

    def to_analysis(self):
        d = self._samples()
        if len(d) < 2:
            self.info.setText(tr("Za mało próbek do zapisania."))
            return
        path = temp_csv("mcu_recording")
        write_capture(path, d, self._visible_marks())
        self.on_capture(path, tr("Nagranie MCU {t}", t=datetime.fromtimestamp(d[0, 0]).strftime("%H:%M:%S")))
        self.info.setText(tr("Zapisano: {p} – otwarte w Analizie", p=path))

    def export_events(self):
        if not self.acts:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Eksport danych"), f"mcu_events_{datetime.now():%Y%m%d_%H%M%S}.csv",
                                              "CSV (*.csv)")
        if not path:
            return
        import re
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["timestamp", "unix_s", "duration_ms", "activity", "event", "details"])
            rows = [(ev.t0, ev, a) for a in self.acts.values() for ev in a.events if ev.label]
            for t, ev, a in sorted(rows, key=lambda r: r[0]):
                details = re.sub(r"<[^>]+>", "", ev.tip.replace("<br>", " | ")).replace("&nbsp;", " ")
                details = details.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
                w.writerow([datetime.fromtimestamp(t).isoformat(timespec="milliseconds"), f"{t:.3f}",
                            f"{(ev.t1 - ev.t0) * 1000:.0f}", a.name, ev.label, details])
        self.info.setText(tr("Zapisano: {p}", p=path))
