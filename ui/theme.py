"""Colours and Qt style sheet (dark 'bench instrument' look)."""

BG = "#0d1016"
PANEL = "#151a23"
PANEL_2 = "#1b2230"
BORDER = "#263042"
TEXT = "#e6ebf2"
MUTED = "#8592a6"
ACCENT = "#5b8cff"

C_V = "#ffc857"      # voltage  – amber
C_I = "#3fd0ff"      # current  – cyan
C_P = "#ff5fa2"      # power    – pink
C_OK = "#2ee6a6"
C_WARN = "#ffb020"
C_BAD = "#ff4d6d"

MONO = "'JetBrains Mono', 'Cascadia Mono', 'Consolas', monospace"

# zone colours: every functional area of the UI gets its own hue, used as a
# light tint on its panels plus a stronger accent on titles and key controls
C_STEEL = "#6f8fd8"   # manual control column
C_VIOLET = "#a78bfa"  # sequencer, simulator
C_ORANGE = "#ff8a4c"  # smoke test
C_TEAL = "#2dd4bf"    # analysis
C_FUCHSIA = "#e879f9" # MCU events

ZONES = {
    "chart": ACCENT,
    "analysis": C_TEAL,
    "sequencer": C_VIOLET,
    "iv": C_I,
    "emulator": C_OK,
    "profiler": ACCENT,
    "smoke": C_ORANGE,
    "charger": C_V,
    "settings": C_STEEL,
    "mcu": C_FUCHSIA,
    "console": MUTED,
}


def mix(c1: str, c2: str, t: float) -> str:
    """Blend two hex colours: t = share of c1 (0..1)."""
    a, b = c1.lstrip("#"), c2.lstrip("#")
    ch = [round(int(a[k:k + 2], 16) * t + int(b[k:k + 2], 16) * (1 - t)) for k in (0, 2, 4)]
    return "#" + "".join(f"{x:02x}" for x in ch)


def on_color(hue: str) -> str:
    """Readable text colour on a solid fill of ``hue``."""
    h = hue.lstrip("#")
    r, g, b = (int(h[k:k + 2], 16) for k in (0, 2, 4))
    return BG if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


def card_qss(hue: str, strength: float = 0.08, selector: str = "QFrame#card") -> str:
    """Tinted card: hue-washed background, hue-tinted border and a solid accent strip on top."""
    return (f"{selector} {{ background: {mix(hue, PANEL, strength)}; border: 1px solid {mix(hue, BORDER, 0.35)};"
            f" border-top: 3px solid {mix(hue, PANEL, 0.85)}; border-radius: 14px; }}")


def zone_qss(hue: str) -> str:
    """Style sheet for a whole tab page / group: panels, titles and key controls in the zone hue."""
    fill_hover = mix(hue, "#ffffff", 0.85)
    return f"""
QGroupBox {{
    background: {mix(hue, PANEL, 0.07)}; border: 1px solid {mix(hue, BORDER, 0.35)};
    border-top: 3px solid {mix(hue, PANEL, 0.8)}; border-radius: 10px; margin-top: 6px;
    padding: 30px 10px 10px 10px;
}}
QGroupBox::title {{
    color: {hue}; subcontrol-origin: padding; subcontrol-position: top left;
    left: 12px; top: 8px; font-weight: 600; background: transparent;
}}
QPushButton#primary {{ background: {hue}; color: {on_color(hue)}; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {fill_hover}; }}
QProgressBar::chunk {{ background: {hue}; border-radius: 5px; }}
QCheckBox::indicator:checked {{ background: {hue}; border-color: {hue}; }}
QSlider::sub-page:horizontal {{ background: {hue}; border-radius: 3px; }}
"""


def tabs_qss(hue: str) -> str:
    """Selected tab underline and the tab pane border follow the current zone."""
    return (f"QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {hue}; }}"
            f"QTabWidget::pane {{ border: 1px solid {mix(hue, BORDER, 0.4)}; border-top: 2px solid {mix(hue, PANEL, 0.6)}; }}")


def apply(app):
    """Base font, dot as decimal separator, and the style sheet.

    Font sizes are deliberately *not* set in the style sheet, so widgets can
    scale their own fonts with setFont() (the big readouts do).
    """
    from PySide6.QtCore import QLocale
    from PySide6.QtGui import QFont
    loc = QLocale(QLocale.English, QLocale.UnitedStates)
    loc.setNumberOptions(QLocale.OmitGroupSeparator)
    QLocale.setDefault(loc)
    f = QFont()
    f.setFamilies(["Segoe UI", "Inter", "Noto Sans", "sans-serif"])
    f.setPointSizeF(10)
    app.setFont(f)
    app.setStyleSheet(QSS)

QSS = f"""
* {{ color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {BG}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {PANEL_2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}

QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
QLabel#cardTitle {{ color: {MUTED}; font-size: 8.5pt; font-weight: 600; letter-spacing: 1.5px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#mono {{ font-family: {MONO}; }}

QToolBar {{ background: {PANEL}; border: none; border-bottom: 1px solid {BORDER}; padding: 6px; spacing: 8px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; border-top: 1px solid {BORDER}; }}

QPushButton, QToolButton {{
    background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 12px;
}}
QPushButton:hover, QToolButton:hover {{ border-color: {ACCENT}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: #4b5567; border-color: #1f2735; }}
QPushButton:checked {{ background: #22314f; border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border: none; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: #739dff; }}
QPushButton#danger {{ background: #3a1620; border-color: {C_BAD}; color: #ffd0d8; }}
QPushButton#seg {{ padding: 3px 8px; border-radius: 6px; font-family: {MONO}; font-size: 9pt; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {BG}; border: 1px solid {BORDER}; border-radius: 8px; padding: 5px 8px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {PANEL_2}; border: 1px solid {BORDER}; selection-background-color: {ACCENT}; }}
QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}

QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 12px; background: {PANEL}; top: -1px; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 8px 16px; border: none;
    border-bottom: 2px solid transparent; font-weight: 600;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}

QTableWidget, QPlainTextEdit {{
    background: {BG}; border: 1px solid {BORDER}; border-radius: 8px; gridline-color: {BORDER};
    font-family: {MONO};
}}
QHeaderView::section {{ background: {PANEL_2}; color: {MUTED}; border: none; padding: 5px; font-weight: 600; }}
QTableWidget::item:selected {{ background: #22314f; }}

QSlider::groove:horizontal {{ height: 6px; background: {BORDER}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 16px; margin: -6px 0; border-radius: 8px; }}

QProgressBar {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 6px; text-align: center; height: 14px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}

QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {BORDER}; background: {BG}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QSplitter::handle {{ background: transparent; }}
QSplitter::handle:hover {{ background: {BORDER}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 30px; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 10px; margin-top: 14px; padding: 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; color: {MUTED}; font-weight: 600; }}
"""
