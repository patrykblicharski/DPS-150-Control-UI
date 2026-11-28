"""Base class for tabs that drive the supply from a worker thread.

Only one automation may run at a time (sequencer, I-V sweep, battery
emulator, smoke test, charger). Esc / disconnect stops all of them.
"""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget

from .i18n import tr
from .widgets import with_tip


class AutomationTab(QWidget):
    status = Signal(str)
    progress = Signal(int, int)
    finished = Signal(str)

    registry: list["AutomationTab"] = []
    title = "?"

    def __init__(self, get_device, parent=None):
        super().__init__(parent)
        self.get_device = get_device
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        AutomationTab.registry.append(self)

    # ------------------------------------------------------------------ state
    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def stop(self):
        self._stop.set()

    @classmethod
    def stop_all(cls):
        for t in cls.registry:
            t.stop()

    @classmethod
    def any_running(cls) -> bool:
        return any(t.running for t in cls.registry)

    def stopped(self) -> bool:
        return self._stop.is_set()

    def wait(self, seconds: float) -> bool:
        """Sleep in small slices; False when a stop was requested."""
        end = time.time() + seconds
        while time.time() < end:
            if self._stop.is_set():
                return False
            time.sleep(min(0.02, max(0.0, end - time.time())))
        return not self._stop.is_set()

    # ------------------------------------------------------------------ launching
    def launch(self, fn, *args) -> bool:
        dev = self.get_device()
        if not dev or not dev.connected:
            QMessageBox.information(self, tr("Brak połączenia"), tr("Najpierw połącz się z zasilaczem."))
            return False
        other = next((t for t in AutomationTab.registry if t is not self and t.running), None)
        if other:
            QMessageBox.warning(self, tr("Zadanie w toku"),
                                tr("Trwa już inne zadanie automatyczne: {name}.\nZatrzymaj je najpierw.", name=other.title))
            return False
        self._stop.clear()

        def runner():
            try:
                msg = fn(dev, *args) or (tr("Przerwano") if self._stop.is_set() else tr("Zakończono"))
            except Exception as e:  # keep the GUI alive whatever happens
                msg = tr("Błąd: {e}", e=e)
            self.finished.emit(msg)

        self._thread = threading.Thread(target=runner, name=f"auto-{self.title}", daemon=True)
        self._thread.start()
        return True

    # ------------------------------------------------------------------ standard controls
    def run_controls(self, start_text: str, start_tip: str = "") -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.start_btn = QPushButton(start_text)
        self.start_btn.setObjectName("primary")
        if start_tip:
            with_tip(self.start_btn, start_tip)
        self.stop_btn = QPushButton(tr("■ Stop"))
        self.stop_btn.setObjectName("danger")
        self.stop_btn.setEnabled(False)
        with_tip(self.stop_btn, tr("Przerywa zadanie (Esc dodatkowo od razu wyłącza wyjście)."))
        for b in (self.start_btn, self.stop_btn):
            b.setMinimumHeight(32)          # keep them readable when the page is squeezed
        row.addWidget(self.start_btn)
        row.addWidget(self.stop_btn)
        lay.addLayout(row)
        self.prog = QProgressBar()
        self.prog.setMaximum(1)
        self.prog.setValue(0)
        lay.addWidget(self.prog)
        self.status_lbl = QLabel(tr("Gotowy"))
        self.status_lbl.setObjectName("muted")
        self.status_lbl.setWordWrap(True)
        lay.addWidget(self.status_lbl)
        self.start_btn.clicked.connect(self._start_clicked)
        self.stop_btn.clicked.connect(self.stop)
        self.status.connect(self.status_lbl.setText)
        self.progress.connect(self._on_progress)
        self.finished.connect(self._on_finished)
        return w

    def _start_clicked(self):
        if self.start():
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)

    def _on_progress(self, k: int, total: int):
        self.prog.setMaximum(max(1, total))
        self.prog.setValue(k)

    def _on_finished(self, msg: str):
        self.status_lbl.setText(msg)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.on_finished(msg)

    # ------------------------------------------------------------------ to override
    def start(self) -> bool:
        raise NotImplementedError

    def on_finished(self, msg: str):
        pass

    def add_sample(self, t: float, v: float, i: float, p: float):
        """Called on the GUI thread for every telemetry sample."""
