"""Command panels and result views of the MCU tab."""
from __future__ import annotations

from datetime import datetime

import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import theme as T
from .i18n import tr
from .widgets import mono_font, with_tip

STATUS_COLORS = {"ok": T.C_OK, "warn": T.C_WARN, "fail": T.C_BAD}
STATUS_ICONS = {"ok": "✓", "warn": "!", "fail": "✗"}


def html(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt_value(v, unit="") -> str:
    if isinstance(v, float):
        txt = f"{v:.0f}" if v.is_integer() and abs(v) < 1e9 else f"{v:.4g}"
    else:
        txt = str(v)
    return f"{txt} {unit}".strip()


def fmt_data(points, limit: int = 6) -> str:
    parts = [f"{p.key} = {fmt_value(p.value, p.unit)}" for p in points[:limit]]
    if len(points) > limit:
        parts.append("…")
    return " · ".join(parts)


class CommandPanel(QWidget):
    """List of the firmware's commands of one group with argument fields and run buttons."""
    run_requested = Signal(str, str)        # command id, arguments

    def __init__(self, group: str, empty_text: str, parent=None):
        super().__init__(parent)
        self.group = group
        self.rows: dict[str, dict] = {}
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(6)
        self.empty = QLabel(empty_text)
        self.empty.setObjectName("muted")
        self.empty.setWordWrap(True)
        self.lay.addWidget(self.empty)
        self.grid_w = QWidget()
        self.grid = QGridLayout(self.grid_w)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(0, 1)
        self.lay.addWidget(self.grid_w)
        self.lay.addStretch()

    def set_commands(self, commands):
        """commands: iterable of dps150.mcu.Command of this group (definition order)."""
        cmds = [c for c in commands if getattr(c, "group", "stage") == self.group]
        if [c.id for c in cmds] == list(self.rows):
            return
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.rows.clear()
        self.empty.setVisible(not cmds)
        for r, c in enumerate(cmds):
            card = QFrame()
            card.setObjectName("cmdrow")
            card.setStyleSheet(f"QFrame#cmdrow {{ background: {T.PANEL_2}; border: 1px solid {T.BORDER}; border-radius: 8px; }}"
                               f"QLabel {{ background: transparent; }}")
            outer = QVBoxLayout(card)
            outer.setContentsMargins(10, 6, 8, 8)
            outer.setSpacing(6)
            cl = QHBoxLayout()
            outer.addLayout(cl)
            text = QLabel(f"<b>{html(c.name)}</b><br><span style='color:{T.MUTED}; font-size:8.5pt'>{html(c.desc)}</span>")
            text.setWordWrap(True)
            text.setToolTip(f"<b>{html(c.name)}</b><br>{html(c.desc)}<br><i>id: {c.id}</i>")
            cl.addWidget(text, 1)
            args = None
            if c.args:
                args = QLineEdit()
                args.setPlaceholderText(c.args)
                args.setMaximumWidth(140)
                with_tip(args, tr("Argumenty komendy: {a}", a=c.args))
                cl.addWidget(args)
            result = QLabel("")                 # short status in the header row
            result.setMinimumWidth(80)
            result.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            cl.addWidget(result)
            run = with_tip(QPushButton("▶"), tr("Wykonaj komendę na urządzeniu"))
            run.setFixedWidth(40)
            run.clicked.connect(lambda _=False, cid=c.id, a=args: self.run_requested.emit(cid, a.text().strip() if a else ""))
            if args is not None:
                args.returnPressed.connect(run.click)
            cl.addWidget(run)
            # full-width response, shown after the first answer and sized to its number of lines
            out = QPlainTextEdit()
            out.setReadOnly(True)
            out.setFont(mono_font(9, False))
            out.setLineWrapMode(QPlainTextEdit.WidgetWidth)
            out.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            out.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            with_tip(out, tr("Odpowiedź urządzenia: komunikat i zwrócone wartości (można zaznaczyć i skopiować)"))
            out.hide()
            outer.addWidget(out)
            self.grid.addWidget(card, r, 0)
            self.rows[c.id] = {"result": result, "run": run, "out": out}

    MAX_LINES = 14      # taller answers scroll inside the field

    def show_result(self, ex):
        row = self.rows.get(ex.id)
        if not row:
            return
        col = STATUS_COLORS.get(ex.status, T.MUTED)
        row["result"].setText(f"<b style='color:{col}'>{STATUS_ICONS.get(ex.status, '?')} {ex.status.upper()}</b>")
        head = datetime.fromtimestamp(ex.t1).strftime("%H:%M:%S")
        head += f" · {(ex.t1 - ex.t0) * 1000:.0f} ms"
        if ex.args:
            head += f" · args: {ex.args}"
        lines = [head]
        if ex.msg:
            lines.append(ex.msg)
        width = max((len(p.key) for p in ex.data), default=0)
        lines += [f"{p.key.ljust(width)} = {fmt_value(p.value, p.unit)}" for p in ex.data]
        if len(lines) == 1:
            lines.append(tr("(brak zwróconych danych)"))
        out = row["out"]
        out.setPlainText("\n".join(lines))
        out.setStyleSheet(f"QPlainTextEdit {{ background: {T.BG}; border: 1px solid {T.mix(col, T.BORDER, 0.45)};"
                          f" border-left: 3px solid {col}; border-radius: 6px; padding: 2px 6px; }}")
        lh = out.fontMetrics().lineSpacing()
        out.setFixedHeight(min(len(lines), self.MAX_LINES) * lh + 14)
        out.show()

    def set_busy(self, cid: str):
        row = self.rows.get(cid)
        if row:
            row["result"].setText(f"<span style='color:{T.C_I}'>…</span>")

    def set_enabled(self, on: bool):
        for row in self.rows.values():
            row["run"].setEnabled(on)


class ResultsTable(QTableWidget):
    """History of executions: newest on top."""
    HEADS = ["time", "command", "args", "status", "duration", "charge", "data", "msg"]

    def __init__(self, parent=None):
        super().__init__(0, len(self.HEADS), parent)
        heads = [(tr("Czas"), tr("Kiedy komenda zakończyła się")),
                 (tr("Komenda"), tr("Nazwa komendy lub etapu")),
                 (tr("Arg."), tr("Argumenty wysłane z komendą")),
                 (tr("Status"), tr("OK / WARN / FAIL zgłoszone przez firmware")),
                 (tr("Trwało"), tr("Czas od BEGIN do END")),
                 (tr("Ładunek"), tr("Ładunek zużyty przez cały układ w czasie komendy (z pomiarów zasilacza)")),
                 (tr("Dane"), tr("Wartości zwrócone przez komendę (DATA)")),
                 (tr("Komunikat"), tr("Komunikat firmware (msg)"))]
        self.setHorizontalHeaderLabels([h for h, _ in heads])
        for c, (_, tip) in enumerate(heads):
            self.horizontalHeaderItem(c).setToolTip(tip)
        hh = self.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(6, QHeaderView.Stretch)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setWordWrap(True)
        self.entries = []          # (Execution, name, charge_text | None)

    def add(self, ex, name: str):
        self.entries.insert(0, [ex, name, None])
        self.insertRow(0)
        self._fill(0)

    def _fill(self, r):
        ex, name, q = self.entries[r]
        col = QColor(STATUS_COLORS.get(ex.status, T.MUTED))
        vals = [datetime.fromtimestamp(ex.t1).strftime("%H:%M:%S"), name, ex.args,
                f"{STATUS_ICONS.get(ex.status, '?')} {ex.status.upper()}",
                f"{(ex.t1 - ex.t0) * 1000:.0f} ms", q or "…", fmt_data(ex.data, 10), ex.msg]
        for c, v in enumerate(vals):
            it = QTableWidgetItem(v)
            if c == 3:
                it.setForeground(col)
            if c == 6:
                it.setToolTip("<br>".join(f"{html(p.key)} = {html(fmt_value(p.value, p.unit))}" for p in ex.data))
            self.setItem(r, c, it)

    def update_charges(self, compute):
        """compute(t0, t1) -> text or None while the samples of that window have not arrived yet."""
        for r, entry in enumerate(self.entries):
            if entry[2] is None:
                txt = compute(entry[0].t0, entry[0].t1) if entry[0].measured else "—"
                if txt is not None:
                    entry[2] = txt
                    self.item(r, 5).setText(txt)

    def clear_all(self):
        self.entries.clear()
        self.setRowCount(0)


class DataView(QWidget):
    """Latest value of every reported quantity plus a time plot of the selected numeric series."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr("Źródło"), tr("Wielkość"), tr("Wartość"), tr("Odebrano")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setMaximumHeight(200)
        with_tip(self.table, tr("Najnowsza wartość każdej wielkości zwróconej przez firmware (komendy i etapy cyklu)"))
        lay.addWidget(self.table)
        row = QHBoxLayout()
        lbl = QLabel(tr("Wykres:"))
        lbl.setObjectName("muted")
        self.series = QComboBox()
        with_tip(self.series, tr("Wielkość liczbowa do pokazania na wykresie w czasie"))
        row.addWidget(lbl)
        row.addWidget(self.series, 1)
        lay.addLayout(row)
        self.plot = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem(orientation="bottom")})
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setMinimumHeight(160)
        self.plot.getAxis("left").enableAutoSIPrefix(False)   # firmware units ("mV") must not become "kmV"
        self.curve = self.plot.plot(pen=pg.mkPen(T.C_TEAL, width=2), symbol="o", symbolSize=5,
                                    symbolBrush=T.C_TEAL, symbolPen=None)
        lay.addWidget(self.plot, 1)
        self.series.currentIndexChanged.connect(lambda _: self.redraw())
        self._points = []
        self._names = {}

    def update(self, points, name_of):
        """points: list of DataPoint (all received); name_of: id -> display name."""
        self._points = points
        latest = {}
        for p in points:
            latest[(p.source, p.key)] = p
        self.table.setRowCount(len(latest))
        for r, ((src, key), p) in enumerate(sorted(latest.items())):
            for c, v in enumerate([name_of(src), key, fmt_value(p.value, p.unit),
                                   datetime.fromtimestamp(p.t).strftime("%H:%M:%S")]):
                self.table.setItem(r, c, QTableWidgetItem(v))
        numeric = sorted({(p.source, p.key) for p in points if isinstance(p.value, float)})
        cur = self.series.currentData()
        if [self.series.itemData(k) for k in range(self.series.count())] != numeric:
            self.series.blockSignals(True)
            self.series.clear()
            for src, key in numeric:
                self.series.addItem(f"{name_of(src)} · {key}", (src, key))
            k = self.series.findData(cur)
            self.series.setCurrentIndex(k if k >= 0 else 0)
            self.series.blockSignals(False)
        self.redraw()

    def redraw(self):
        sel = self.series.currentData()
        if not sel:
            self.curve.setData([], [])
            return
        pts = [p for p in self._points if (p.source, p.key) == tuple(sel) and isinstance(p.value, float)]
        self.curve.setData([p.t for p in pts], [p.value for p in pts])
        unit = pts[-1].unit if pts else ""
        self.plot.setLabel("left", sel[1], units=unit or None)
