"""Small always-on-top readout window ("mini mode")."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import theme as T
from .i18n import tr
from .widgets import mono_font, with_tip


class MiniWindow(QWidget):
    toggle_output = Signal()
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(tr("DPS-150 mini"))
        self._drag: QPoint | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName("mini")
        card.setStyleSheet(f"QFrame#mini {{ background: rgba(21,26,35,235); border: 1px solid {T.BORDER};"
                           f" border-radius: 14px; }} QLabel {{ background: transparent; }}")
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 8, 10, 10)
        lay.setSpacing(2)
        top = QHBoxLayout()
        self.mode = QLabel("—")
        self.mode.setFont(mono_font(9))
        self.mode.setObjectName("muted")
        top.addWidget(self.mode)
        top.addStretch()
        self.out_btn = with_tip(QPushButton("⏻"), tr("Włącz / wyłącz wyjście"))
        self.out_btn.setFixedSize(30, 24)
        close = with_tip(QPushButton("✕"), tr("Zamknij mini-okno"))
        close.setFixedSize(26, 24)
        for b in (self.out_btn, close):
            b.setStyleSheet("padding: 0; border-radius: 6px;")
        top.addWidget(self.out_btn)
        top.addWidget(close)
        lay.addLayout(top)
        g = QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(0)
        self.vals = {}
        for r, (key, unit, col) in enumerate((("v", "V", T.C_V), ("i", "A", T.C_I), ("p", "W", T.C_P))):
            v = QLabel("--.---")
            v.setFont(mono_font(20))
            v.setStyleSheet(f"color: {col};")
            v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            u = QLabel(unit)
            u.setFont(mono_font(11))
            u.setStyleSheet(f"color: {col};")
            g.addWidget(v, r, 0)
            g.addWidget(u, r, 1)
            self.vals[key] = v
        lay.addLayout(g)
        self.setToolTip(tr("Przeciągnij, aby przesunąć. Podwójne kliknięcie przywraca główne okno."))
        self.out_btn.clicked.connect(self.toggle_output.emit)
        close.clicked.connect(self.close)
        self.resize(210, 140)

    def update_values(self, s: dict, connected: bool):
        if not connected:
            for v in self.vals.values():
                v.setText("--.---")
            self.mode.setText(tr("rozłączono"))
            return
        on = s.get("output", False)
        self.vals["v"].setText(f"{s.get('out_voltage', 0):6.3f}")
        self.vals["i"].setText(f"{s.get('out_current', 0):6.3f}")
        self.vals["p"].setText(f"{s.get('out_power', 0):6.2f}")
        prot = s.get("protection", "OK")
        txt = f"{'ON' if on else 'OFF'} · {s.get('mode', '—')}" + (f" · ⚠ {prot}" if prot not in ("OK", None) else "")
        self.mode.setText(txt)
        col = T.C_BAD if prot not in ("OK", None) else (T.C_OK if on else T.MUTED)
        self.mode.setStyleSheet(f"color: {col};")
        self.out_btn.setStyleSheet(f"padding: 0; border-radius: 6px; color: {col}; border-color: {col};")

    # drag anywhere to move
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        p = self.parent()
        if p:
            p.showNormal()
            p.raise_()
            p.activateWindow()

    def closeEvent(self, e):
        self.closed.emit()
        super().closeEvent(e)
