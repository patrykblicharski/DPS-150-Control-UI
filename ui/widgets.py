"""Reusable widgets: cards, big readouts, chips, flow layout, setpoint editor."""
from __future__ import annotations

import time
from collections import deque

from PySide6.QtCore import QObject, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
                               QLabel, QLayout, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
                               QButtonGroup)

from . import theme as T
from .i18n import tr


class HintLabel(QLabel):
    """Form label with a small ⓘ marker; hovering shows the explanation."""

    def __init__(self, text: str, hint: str = "", parent=None):
        super().__init__(parent)
        if hint:
            self.setText(f"{text} <span style='color:{T.ACCENT}'>ⓘ</span>")
            self.setToolTip(f"<p style='max-width:340px'>{hint}</p>")
            self.setCursor(Qt.WhatsThisCursor)
        else:
            self.setText(text)


def add_row(form, label: str, widget, hint: str = ""):
    """QFormLayout.addRow with a hint on both the label and the field."""
    from PySide6.QtWidgets import QComboBox
    if isinstance(widget, QComboBox):
        # long item texts must not dictate the minimum width of the whole page
        widget.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        widget.setMinimumContentsLength(12)
    if hint:
        widget.setToolTip(f"<p style='max-width:340px'>{hint}</p>")
    form.addRow(HintLabel(label, hint), widget)
    return widget


def with_tip(widget, hint: str):
    widget.setToolTip(f"<p style='max-width:340px'>{hint}</p>")
    return widget


def resizable_columns(table, widths=None):
    """Let the user drag column widths; the last column fills the rest of the table."""
    from PySide6.QtWidgets import QHeaderView
    hh = table.horizontalHeader()
    hh.setSectionResizeMode(QHeaderView.Interactive)
    hh.setStretchLastSection(True)
    hh.setMinimumSectionSize(40)
    for c, w in enumerate(widths or []):
        table.setColumnWidth(c, w)
    return table


def dspin(lo, hi, val, dec=2, step=0.1, suffix="", special=None):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSingleStep(step)
    s.setValue(val)
    s.setKeyboardTracking(False)
    if suffix:
        s.setSuffix(" " + suffix)
    if special:
        s.setSpecialValueText(special)
    return s


def ispin(lo, hi, val, suffix="", special=None):
    from PySide6.QtWidgets import QSpinBox
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(val)
    if suffix:
        s.setSuffix(" " + suffix)
    if special:
        s.setSpecialValueText(special)
    return s


class FitScrollArea(QScrollArea):
    """Scroll area that fills the viewport and scrolls only below the page's minimum size.

    QScrollArea.setWidgetResizable() sizes height-for-width pages (anything with a
    word-wrapped label) to their *preferred* height, which pushes charts out of view.
    """

    def __init__(self, page: QWidget, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(False)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidget(page)

    def _fit(self):
        page = self.widget()
        if page is None:
            return
        vp = self.viewport().size()
        hint = page.minimumSizeHint().expandedTo(page.minimumSize())
        page.resize(max(vp.width(), hint.width()), max(vp.height(), hint.height()))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit()


def mono_font(pt: float, bold: bool = True) -> QFont:
    f = QFont()
    f.setFamilies(["JetBrains Mono", "Cascadia Mono", "Consolas", "Courier New"])
    f.setPointSizeF(pt)
    f.setBold(bold)
    f.setStyleHint(QFont.Monospace)
    return f


class Card(QFrame):
    def __init__(self, title: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(14, 12, 14, 14)
        self.lay.setSpacing(8)
        if title:
            t = QLabel(title.upper())
            t.setObjectName("cardTitle")
            self.lay.addWidget(t)


class FlowLayout(QLayout):
    """Wraps children onto new lines when there is no horizontal room."""

    def __init__(self, parent=None, spacing: int = 8):
        super().__init__(parent)
        self._items = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, rect, test):
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._sp
            if nx - self._sp > rect.right() and line_h > 0:
                x, y = rect.x(), y + line_h + self._sp
                nx = x + hint.width() + self._sp
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x = nx
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


class Chip(QFrame):
    """Small labelled value pill used in the status strip."""

    def __init__(self, label: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setObjectName("chip")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 5, 12, 5)
        lay.setSpacing(6)
        self.lbl = QLabel(label)
        self.lbl.setObjectName("muted")
        self.val = QLabel(value)
        self.val.setFont(mono_font(10))
        lay.addWidget(self.lbl)
        lay.addWidget(self.val)
        self.set_color(None)

    def set_value(self, text: str, color: str | None = None):
        self.val.setText(text)
        self.set_color(color)

    def set_color(self, color: str | None):
        c = color or T.BORDER
        bg = QColor(color).darker(400).name() if color else T.PANEL
        self.setStyleSheet(f"QFrame#chip {{ background: {bg}; border: 1px solid {c}; border-radius: 13px; }}"
                           f"QLabel {{ background: transparent; }}")
        self.val.setStyleSheet(f"color: {color or T.TEXT};")


class Bar(QWidget):
    """Thin fill bar (value vs. full scale) with an optional marker (set point)."""

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        self.frac = 0.0
        self.marker = None
        self.setFixedHeight(6)

    def set(self, frac: float, marker: float | None = None):
        self.frac = max(0.0, min(1.0, frac))
        self.marker = None if marker is None else max(0.0, min(1.0, marker))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T.BORDER))
        p.drawRoundedRect(r, 3, 3)
        if self.frac > 0:
            p.setBrush(self.color)
            p.drawRoundedRect(QRect(r.x(), r.y(), int(r.width() * self.frac), r.height()), 3, 3)
        if self.marker is not None:
            x = int(r.width() * self.marker)
            p.setPen(QPen(QColor(T.TEXT), 2))
            p.drawLine(x, r.top() - 1, x, r.bottom() + 1)


class Readout(QFrame):
    """Large instrument-style numeric display that scales with its size."""

    def __init__(self, title: str, unit: str, color: str, decimals: int, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.decimals = decimals
        self.color = color
        self.unit = unit
        self.setStyleSheet(T.card_qss(color, 0.10))     # card washed in its own quantity colour
        self.setMinimumSize(150, 90)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 14)
        lay.setSpacing(2)
        top = QHBoxLayout()
        t = QLabel(title.upper())
        t.setObjectName("cardTitle")
        t.setStyleSheet(f"color: {color};")
        self.sub = QLabel("")
        self.sub.setObjectName("muted")
        self.sub.setFont(mono_font(9, False))
        top.addWidget(t)
        top.addStretch()
        top.addWidget(self.sub)
        lay.addLayout(top)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.value = QLabel(self._fmt(0))
        self.value.setStyleSheet(f"color: {color};")
        self.value.setAlignment(Qt.AlignRight | Qt.AlignBottom)
        self.unit_lbl = QLabel(unit)
        self.unit_lbl.setStyleSheet(f"color: {color};")
        self.unit_lbl.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        row.addStretch()
        row.addWidget(self.value)
        row.addWidget(self.unit_lbl)
        lay.addLayout(row, 1)
        self.bar = Bar(color)
        lay.addWidget(self.bar)
        glow = QGraphicsDropShadowEffect(self.value)
        glow.setColor(QColor(color))
        glow.setBlurRadius(28)
        glow.setOffset(0, 0)
        self.value.setGraphicsEffect(glow)
        self._dim = False
        self._rescale()

    def _fmt(self, v: float) -> str:
        return f"{v:0{self.decimals + 3}.{self.decimals}f}"

    def set_value(self, v: float | None, sub: str = "", frac: float = 0.0, marker: float | None = None,
                  dim: bool = False):
        self.value.setText("--.--" if v is None else self._fmt(v))
        self.sub.setText(sub)
        self.bar.set(frac, marker)
        if dim != self._dim:
            self._dim = dim
            c = QColor(self.color)
            if dim:
                c = c.darker(220)
            self.value.setStyleSheet(f"color: {c.name()};")
            self.unit_lbl.setStyleSheet(f"color: {c.name()};")
            self.value.graphicsEffect().setEnabled(not dim)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()

    def _rescale(self):
        w, h = self.width(), self.height()
        chars = self.decimals + 4
        pt = max(14.0, min((h - 56) * 0.5, (w - 70) / (chars * 0.95)))
        self.value.setFont(mono_font(pt))
        self.unit_lbl.setFont(mono_font(max(11.0, pt * 0.38)))


class OutputButton(QPushButton):
    """Big ON/OFF toggle for the output relay."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setMinimumHeight(64)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # long texts never force width
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr("Włącza / wyłącza wyjście zasilacza.\nCtrl+Spacja – przełącz, Esc – natychmiast wyłącz."))
        self._glow = QGraphicsDropShadowEffect(self)
        self._glow.setOffset(0, 0)
        self._glow.setBlurRadius(36)
        self.setGraphicsEffect(self._glow)
        self.set_state(False)

    def set_state(self, on: bool, protection: str = "OK"):
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        if protection not in ("OK", "", None):
            col, txt = T.C_BAD, tr("⚠  {p}  ·  WYŁĄCZONE", p=protection)
        elif on:
            col, txt = T.C_OK, tr("⏻  WYJŚCIE  ON")
        else:
            col, txt = T.MUTED, tr("⏻  WYJŚCIE  OFF")
        self.setText(txt)
        bg = QColor(col).darker(350).name() if on or protection not in ("OK", "", None) else T.PANEL_2
        self.setStyleSheet(
            f"QPushButton {{ background: {bg}; border: 2px solid {col}; border-radius: 14px;"
            f" color: {col}; font-size: 14pt; font-weight: 700; letter-spacing: 1px; }}"
            f"QPushButton:hover {{ border-color: {T.TEXT}; }}")
        self._glow.setColor(QColor(col))
        self._glow.setEnabled(on)


class SetpointControl(Card):
    """Set point editor: big spin box, step selector and ± buttons.

    Emits ``committed(value)`` (debounced) while the user scrolls / types.
    """
    committed = Signal(float)

    def __init__(self, title: str, unit: str, color: str, decimals: int, maximum: float,
                 steps: list[float], default_step: float, parent=None):
        super().__init__(title, parent)
        self.unit = unit
        self._user_edit = 0.0
        row = QHBoxLayout()
        row.setSpacing(6)
        self.minus = QPushButton("−")
        self.plus = QPushButton("+")
        for b in (self.minus, self.plus):
            b.setFixedSize(40, 46)
            b.setStyleSheet("font-size: 16pt; padding: 0;")
            b.setAutoRepeat(True)
            b.setAutoRepeatInterval(90)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(decimals)
        self.spin.setRange(0.0, maximum)
        self.spin.setSuffix(f" {unit}")
        self.spin.setAlignment(Qt.AlignRight)
        self.spin.setFont(mono_font(20))
        self.spin.setStyleSheet(f"color: {color}; padding: 4px 10px;")
        self.spin.setMinimumHeight(46)
        self.spin.setMinimumWidth(120)
        self.spin.setKeyboardTracking(False)
        self.spin.setToolTip(tr("Wpisz wartość i naciśnij Enter albo przewiń kółkiem myszy – każdy ruch zmienia wartość o wybrany krok. Zmiana trafia do zasilacza po chwili bez ruchu."))
        self.spin.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row.addWidget(self.minus)
        row.addWidget(self.spin, 1)
        row.addWidget(self.plus)
        self.lay.addLayout(row)

        steps_row = QHBoxLayout()
        steps_row.setSpacing(4)
        lbl = QLabel(tr("krok"))
        lbl.setToolTip(tr("Wielkość zmiany dla kółka myszy i przycisków − / +"))
        lbl.setObjectName("muted")
        steps_row.addWidget(lbl)
        self._grp = QButtonGroup(self)
        for s in steps:
            b = QPushButton(f"{s:g}")
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setProperty("step", s)
            self._grp.addButton(b)
            steps_row.addWidget(b)
            if s == default_step:
                b.setChecked(True)
        steps_row.addStretch()
        self.limit_lbl = QLabel("")
        self.limit_lbl.setObjectName("muted")
        self.lay.addLayout(steps_row)
        # limit goes into the title row (keeps the card narrow)
        title_item = self.lay.itemAt(0).widget()
        self.lay.removeWidget(title_item)
        head = QHBoxLayout()
        head.addWidget(title_item)
        head.addStretch()
        head.addWidget(self.limit_lbl)
        self.lay.insertLayout(0, head)
        self.spin.setSingleStep(default_step)

        self._grp.buttonClicked.connect(lambda b: self.spin.setSingleStep(b.property("step")))
        self.minus.clicked.connect(lambda: self.spin.stepBy(-1))
        self.plus.clicked.connect(lambda: self.spin.stepBy(1))
        self._debounce = QTimer(self, singleShot=True, interval=180)
        self._debounce.timeout.connect(lambda: self.committed.emit(self.spin.value()))
        self.spin.valueChanged.connect(self._changed)

    def _changed(self, _):

        self._user_edit = time.time()
        self._debounce.start()

    def set_maximum(self, m: float):
        if m and m > 0 and abs(self.spin.maximum() - m) > 1e-6:
            self.spin.blockSignals(True)
            self.spin.setMaximum(m)
            self.spin.blockSignals(False)
            self.limit_lbl.setText(tr("max {m} {u}", m=f"{m:.2f}", u=self.unit))
            self.limit_lbl.setToolTip(tr("Maksimum zgłaszane przez zasilacz (zależy od napięcia zasilania wejściowego)"))

    def sync(self, v: float):
        """Update from the device unless the user is editing right now."""

        if self.spin.hasFocus() and self.spin.lineEdit().hasFocus() and time.time() - self._user_edit < 5:
            return
        if time.time() - self._user_edit < 1.5 or self._debounce.isActive():
            return
        if abs(self.spin.value() - v) > 10 ** -(self.spin.decimals() + 1):
            self.spin.blockSignals(True)
            self.spin.setValue(v)
            self.spin.blockSignals(False)


class PresetButton(QPushButton):
    """M1..M6 memory slot. Click = recall, right click = menu."""

    def __init__(self, n: int, parent=None):
        super().__init__(parent)
        self.n = n
        self.setMinimumHeight(64)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.setToolTip(tr("Pamięć M{n} w zasilaczu.\nKlik – ustaw te wartości jako bieżące nastawy.\nPrawy przycisk – zapisz bieżące nastawy do M{n} lub edytuj.", n=n))
        self.set_values(None, None)

    def set_values(self, v, i, active: bool = False):
        vs = "--.--" if v is None else f"{v:.2f}"
        is_ = "-.---" if i is None else f"{i:.3f}"
        self.setText(f"M{self.n}\n{vs} V\n{is_} A")
        border = T.ACCENT if active else T.BORDER
        self.setStyleSheet(f"QPushButton {{ font-family: {T.MONO}; font-size: 9pt; text-align: center;"
                           f" border: 1px solid {border}; border-radius: 10px; }}"
                           f"QPushButton:hover {{ border-color: {T.ACCENT}; }}")


class Collapsible(QWidget):
    """A titled section whose content can be folded away with a click on the header."""
    toggled = Signal(bool)

    def __init__(self, title: str, content: QWidget, expanded: bool = True, tip: str = "", parent=None):
        super().__init__(parent)
        self._title = title
        self.content = content
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.head = QPushButton()
        self.head.setObjectName("foldHead")
        self.head.setCheckable(True)
        self.head.setCursor(Qt.PointingHandCursor)
        self.head.setStyleSheet(f"QPushButton#foldHead {{ text-align: left; padding: 3px 8px; border: none; "
                                f"background: transparent; color: {T.MUTED}; font-weight: 600; }}"
                                f"QPushButton#foldHead:hover {{ color: {T.TEXT}; }}")
        with_tip(self.head, tip or tr("Kliknij, aby zwinąć / rozwinąć"))
        lay.addWidget(self.head)
        lay.addWidget(content, 1)
        self.head.toggled.connect(self._apply)
        self.head.setChecked(expanded)
        self._apply(expanded)

    def _apply(self, on: bool):
        self.head.setText(("▾  " if on else "▸  ") + self._title)
        self.content.setVisible(on)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding if on else QSizePolicy.Maximum)
        self.toggled.emit(on)

    def is_expanded(self) -> bool:
        return self.head.isChecked()

    def set_expanded(self, on: bool):
        self.head.setChecked(on)


class _ConsoleFeed(QObject):
    """Application-wide stream of console lines: ``line(source, html)``; source "dps" or "mcu"."""
    line = Signal(str, str)


_feed = None


def console_feed() -> _ConsoleFeed:
    global _feed
    if _feed is None:
        _feed = _ConsoleFeed()
    return _feed


class ConsoleDrawer(QWidget):
    """Fold-out console preview at the bottom of a chart: about six lines with a scroll bar.

    Collects the supply's protocol frames and the MCU log from :func:`console_feed`
    (a few hundred recent lines each), the combo box picks which one is shown."""
    KEEP = 400

    def __init__(self, source: str = "mcu", parent=None):
        super().__init__(parent)
        self._lines = {"dps": deque(maxlen=self.KEEP), "mcu": deque(maxlen=self.KEEP)}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        self.head = QPushButton()
        self.head.setObjectName("foldHead")
        self.head.setCheckable(True)
        self.head.setCursor(Qt.PointingHandCursor)
        self.head.setStyleSheet(f"QPushButton#foldHead {{ text-align: left; padding: 2px 8px; border: none; "
                                f"background: transparent; color: {T.MUTED}; font-weight: 600; }}"
                                f"QPushButton#foldHead:hover {{ color: {T.TEXT}; }}")
        with_tip(self.head, tr("Podgląd konsoli pod wykresem – kliknij, aby rozwinąć / zwinąć"))
        self.src = QComboBox()
        self.src.addItem(tr("Log MCU"), "mcu")
        self.src.addItem(tr("Ramki zasilacza"), "dps")
        self.src.setCurrentIndex(max(0, self.src.findData(source)))
        with_tip(self.src, tr("Co pokazuje konsola: log z UART mikrokontrolera lub ramki protokołu zasilacza"))
        bar.addWidget(self.head)
        bar.addStretch()
        bar.addWidget(self.src)
        lay.addLayout(bar)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(self.KEEP)
        self.view.setFont(mono_font(8.5, False))
        self.view.setFixedHeight(self.view.fontMetrics().lineSpacing() * 6 + 14)
        lay.addWidget(self.view)
        self.head.toggled.connect(self._fold)
        self.src.currentIndexChanged.connect(lambda _: self._reload())
        console_feed().line.connect(self._add)
        self._fold(False)

    def _fold(self, on: bool):
        self.head.setText(("▾  " if on else "▴  ") + tr("Konsola"))
        self.view.setVisible(on)
        self.src.setVisible(on)
        if on:
            self._reload()

    def _add(self, source: str, html: str):
        if source not in self._lines:
            return
        self._lines[source].append(html)
        if self.view.isVisible() and source == self.src.currentData():
            self.view.appendHtml(html)

    def _reload(self):
        self.view.clear()
        for h in self._lines[self.src.currentData()]:
            self.view.appendHtml(h)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
