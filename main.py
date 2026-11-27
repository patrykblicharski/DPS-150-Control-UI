"""DPS-150 Control – desktop GUI for the FNIRSI DPS-150 power supply.

    python main.py              # normal start
    python main.py --demo       # start connected to the built-in simulator
    python main.py --lang en    # force the UI language (pl / en)
    python main.py --selftest   # start in demo mode, verify telemetry, exit (CI / packaged build check)
"""
import os
import sys

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication


def resource(*parts: str) -> str:
    """Path to a bundled resource (works from source and from a PyInstaller build)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def make_icon() -> QIcon:
    path = resource("assets", "icon.png")
    if os.path.exists(path):
        return QIcon(path)
    from ui import theme
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(theme.PANEL_2))
    p.setPen(QColor(theme.C_V))
    p.drawRoundedRect(12, 12, 232, 232, 56, 56)
    p.setFont(QFont("Segoe UI Symbol", 120))
    p.drawText(pm.rect(), Qt.AlignCenter, "⚡")
    p.end()
    return QIcon(pm)


def _arg(name: str) -> str | None:
    if name in sys.argv:
        k = sys.argv.index(name)
        if k + 1 < len(sys.argv):
            return sys.argv[k + 1]
    return None


def main() -> int:
    selftest = "--selftest" in sys.argv
    if selftest:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("DPS-150 Control")
    app.setOrganizationName("DPS150UI")
    app.setStyle("Fusion")

    # the language must be chosen before any widget is created
    from ui import i18n, theme
    lang = _arg("--lang") or QSettings("DPS150UI", "DPS150UI").value("language", "")
    if not lang:
        from PySide6.QtCore import QLocale
        lang = "pl" if QLocale.system().name().startswith("pl") else "en"
    i18n.set_language(lang)
    theme.apply(app)
    app.setWindowIcon(make_icon())

    from ui.main_window import SIM_PORT, MainWindow
    win = MainWindow()
    win.show()
    if "--demo" in sys.argv or selftest:
        win.port_box.setCurrentIndex(win.port_box.findData(SIM_PORT))
        win.connect_device()
    if selftest:
        result = {"code": 1}

        def check():
            ok = win.dev.connected and win.dev.sample_seq > 5 and win.dev._parser.errors == 0
            print(f"selftest: samples={win.dev.sample_seq} errors={win.dev._parser.errors} -> {'OK' if ok else 'FAIL'}",
                  flush=True)
            result["code"] = 0 if ok else 1
            win.close()

        QTimer.singleShot(3000, check)
        app.exec()
        return result["code"]
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
