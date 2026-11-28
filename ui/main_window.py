"""Main window of the DPS-150 desktop controller."""
from __future__ import annotations

import sys
import time

from PySide6.QtCore import QObject, QProcess, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QGridLayout, QGroupBox,
                               QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter,
                               QSystemTrayIcon, QTabWidget, QToolBar, QVBoxLayout, QWidget)

from dps150 import protocol as P
from dps150.battery import CHEMISTRIES, BatteryState
from dps150.device import DPS150, list_ports
from dps150.simulator import SimulatedPort

from . import theme as T
from .analysis_tab import AnalysisTab
from .automation import AutomationTab
from .battery_tabs import BatteryEmulatorTab, ChargerTab
from .i18n import LANGUAGES, language, tr
from .mini import MiniWindow
from .plot import LivePlot
from .profiles import ProfilesCard
from .mcu_tab import McuTab
from .test_tabs import ProfilerTab, SmokeTestTab
from .tools import IVCurveTab, SequencerTab
from .widgets import (Card, Chip, ConsoleDrawer, FitScrollArea, FlowLayout, console_feed, OutputButton, PresetButton, Readout, SetpointControl, add_row,
                      dspin, with_tip)

SIM_PORT = "__sim__"


class DeviceBridge(QObject):
    """Moves driver callbacks (worker threads) onto the GUI thread."""
    updated = Signal(dict)
    frame = Signal(str, bytes)
    error = Signal(str)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        from dps150 import __version__
        self.setWindowTitle(f"DPS-150 Control {__version__}")
        self.settings = QSettings("DPS150UI", "DPS150UI")
        self.bridge = DeviceBridge()
        self.dev = DPS150(on_update=self.bridge.updated.emit, on_frame=self._frame_cb,
                          on_error=self.bridge.error.emit)
        self.sim: SimulatedPort | None = None
        self.state: dict = {}
        self._connected_at = 0.0
        self._console_paused = False
        self._show_telemetry = False
        self._compact = None
        self._tray_tick = 0
        self.mini: MiniWindow | None = None

        self._build_toolbar()
        self._build_central()
        self._build_shortcuts()
        self._build_tray()
        self.statusBar().showMessage(tr("Wybierz port i kliknij Połącz (lub uruchom tryb Demo)."))

        self.bridge.updated.connect(self._on_update)
        self.bridge.frame.connect(self._on_frame)
        self.bridge.error.connect(self._on_error)
        self._ui_timer = QTimer(self, interval=66, timeout=self._refresh_ui)
        self._ui_timer.start()
        self._sync_timer = QTimer(self, interval=4000, timeout=lambda: self.dev.connected and self.dev.request_all())
        self._sync_timer.start()

        self.refresh_ports()
        geo = self.settings.value("geometry")
        if geo:
            self.restoreGeometry(geo)
        # open at least 1800 × 900 (limited to the screen it is on)
        scr = self.screen().availableGeometry() if self.screen() else None
        min_w, min_h = 1800, 900
        if scr is not None:
            min_w, min_h = min(min_w, scr.width()), min(min_h, scr.height() - 40)
        if not geo or self.width() < min_w or self.height() < min_h:
            self.resize(max(self.width(), min_w), max(self.height(), min_h))
            if scr is not None:
                self.move(scr.x() + (scr.width() - self.width()) // 2, scr.y() + max(0, (scr.height() - self.height()) // 2))
        self._set_connected_ui(False)

    # ================================================================== build UI
    def _build_toolbar(self):
        tb = QToolBar(tr("Połączenie"))
        tb.setMovable(False)
        self.addToolBar(tb)
        logo = QLabel("  ⚡ <b>DPS-150</b> <span style='color:%s'>control</span>  " % T.MUTED)
        logo.setStyleSheet("font-size: 13pt;")
        tb.addWidget(logo)
        self.port_box = QComboBox()
        self.port_box.setMinimumWidth(170)
        self.port_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.port_box.setMinimumContentsLength(18)
        with_tip(self.port_box, tr("Port szeregowy zasilacza. DPS-150 podłączony przez USB widoczny jest jako port COM "
                                   "(Windows) lub /dev/ttyACM* (Linux). „Demo” uruchamia wbudowany symulator."))
        tb.addWidget(self.port_box)
        ref = with_tip(QPushButton("⟳"), tr("Odśwież listę portów"))
        ref.clicked.connect(self.refresh_ports)
        tb.addWidget(ref)
        self.conn_btn = QPushButton(tr("Połącz"))
        self.conn_btn.setObjectName("primary")
        self.conn_btn.setMinimumWidth(110)
        self.conn_btn.clicked.connect(self.toggle_connection)
        tb.addWidget(self.conn_btn)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self.dev_info = QLabel("")
        self.dev_info.setObjectName("muted")
        self.dev_info.setMaximumWidth(380)
        tb.addWidget(self.dev_info)
        self.mini_btn = with_tip(QPushButton(tr("🗗 Mini")), tr("Małe okno z odczytami, zawsze na wierzchu – "
                                                                 "przydatne, gdy pracujesz w innym programie"))
        self.mini_btn.setCheckable(True)
        self.mini_btn.toggled.connect(self.toggle_mini)
        tb.addWidget(self.mini_btn)
        self.lang_box = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang_box.addItem(f"🌐 {name}", code)
        self.lang_box.setCurrentIndex(self.lang_box.findData(language()))
        with_tip(self.lang_box, tr("Język interfejsu (wymaga ponownego uruchomienia programu)"))
        self.lang_box.currentIndexChanged.connect(lambda _: self._change_language(self.lang_box.currentData()))
        tb.addWidget(self.lang_box)
        self.conn_dot = QLabel("●")
        tb.addWidget(self.conn_dot)

    def _build_central(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 12, 12, 8)
        outer.setSpacing(10)

        # --- big readouts ------------------------------------------------------
        self.readouts_lay = QGridLayout()
        self.readouts_lay.setSpacing(10)
        self.r_v = with_tip(Readout(tr("Napięcie"), "V", T.C_V, 2),
                            tr("Zmierzone napięcie wyjściowe. Pasek: wartość względem maksimum, kreska – nastawa."))
        self.r_i = with_tip(Readout(tr("Prąd"), "A", T.C_I, 3),
                            tr("Zmierzony prąd wyjściowy. Pasek: wartość względem maksimum, kreska – ograniczenie prądu."))
        self.r_p = with_tip(Readout(tr("Moc"), "W", T.C_P, 2), tr("Moc oddawana do obciążenia (U × I)."))
        outer.addLayout(self.readouts_lay)

        # --- status chips (wrap on narrow windows) -----------------------------
        chips_w = QWidget()
        self.chips = FlowLayout(chips_w, spacing=8)
        chip_spec = [
            ("c_mode", tr("tryb"), tr("CV – stałe napięcie (prąd poniżej limitu). CC – stały prąd: obciążenie chce więcej, "
                                      "niż pozwala ograniczenie, więc napięcie zostało obniżone.")),
            ("c_prot", tr("zabezp."), tr("Stan zabezpieczeń. OVP – przepięcie, OCP – nadprąd, OPP – nadmiar mocy, "
                                         "OTP – przegrzanie, LVP – za niskie napięcie wejściowe.")),
            ("c_vin", tr("U wej."), tr("Napięcie zasilania doprowadzone do DPS-150 (z zasilacza sieciowego lub USB-PD).")),
            ("c_temp", tr("temp."), tr("Temperatura wewnętrzna zasilacza.")),
            ("c_lim", tr("limit"), tr("Maksymalne napięcie i prąd, jakie zasilacz może teraz dać (zależą od napięcia wejściowego).")),
            ("c_ah", tr("pojemność"), tr("Ładunek oddany od włączenia licznika w zasilaczu (karta „Pomiar energii”).")),
            ("c_wh", tr("energia"), tr("Energia oddana od włączenia licznika w zasilaczu.")),
            ("c_r", tr("R obc."), tr("Rezystancja obciążenia policzona jako U / I.")),
            ("c_rec", tr("zapis"), tr("Liczba wierszy zapisanych do pliku CSV.")),
        ]
        for attr, label, tip in chip_spec:
            c = with_tip(Chip(label, "—"), tip)
            setattr(self, attr, c)
            self.chips.addWidget(c)
        self.c_rec.hide()
        outer.addWidget(chips_w)

        # --- splitter: controls | tabs -----------------------------------------
        self.split = QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        outer.addWidget(self.split, 1)

        ctrl = QWidget()
        ctrl.setStyleSheet(T.card_qss(T.C_STEEL, 0.07))     # manual control zone: cool steel tint
        self.ctrl_grid = QGridLayout(ctrl)
        self.ctrl_grid.setContentsMargins(0, 0, 4, 0)
        self.ctrl_grid.setSpacing(10)
        self.out_btn = OutputButton()
        self.out_btn.toggled.connect(self._output_clicked)
        self.sp_v = SetpointControl(tr("Nastawa napięcia"), "V", T.C_V, 2, 30.0, [0.01, 0.1, 1.0], 0.1)
        self.sp_i = SetpointControl(tr("Ograniczenie prądu"), "A", T.C_I, 3, 5.1, [0.001, 0.01, 0.1, 1.0], 0.01)
        with_tip(self.sp_v, tr("Napięcie, które zasilacz utrzymuje na wyjściu (w trybie CV)."))
        with_tip(self.sp_i, tr("Maksymalny prąd. Gdy obciążenie chce więcej, zasilacz obniża napięcie i przechodzi w tryb CC."))
        self.sp_v.committed.connect(lambda v: self.dev.set_voltage(v))
        self.sp_i.committed.connect(lambda v: self.dev.set_current(v))

        pc = Card(tr("Pamięci M1–M6"))
        self.preset_grid = QGridLayout()
        self.preset_grid.setSpacing(6)
        self.presets = []
        for n in range(1, 7):
            b = PresetButton(n)
            b.clicked.connect(lambda _=False, n=n: self._recall_preset(n))
            b.customContextMenuRequested.connect(lambda pos, b=b: self._preset_menu(b, pos))
            self.preset_grid.addWidget(b, (n - 1) // 3, (n - 1) % 3)
            self.presets.append(b)
        pc.lay.addLayout(self.preset_grid)

        self.profiles = ProfilesCard(self.settings, self._current_profile_values)
        self.profiles.apply_profile.connect(self._apply_profile)

        mc = Card(tr("Pomiar energii"))
        row = QHBoxLayout()
        self.metering_chk = with_tip(QCheckBox(tr("Licznik Ah / Wh w zasilaczu")),
                                     tr("Zasilacz sam sumuje oddany ładunek i energię, gdy wyjście jest włączone."))
        self.metering_chk.setChecked(self.settings.value("metering", True, type=bool))
        self.metering_chk.toggled.connect(self._metering_toggled)
        rst = with_tip(QPushButton(tr("Zeruj")), tr("Wyłącza i ponownie włącza licznik (zeruje go w zasilaczu)"))
        rst.clicked.connect(self._reset_metering)
        row.addWidget(self.metering_chk, 1)
        row.addWidget(rst)
        mc.lay.addLayout(row)
        self._ctrl_cards = [self.out_btn, self.sp_v, self.sp_i, pc, self.profiles, mc]

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(ctrl)
        scroll.setMinimumWidth(340)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.ctrl_scroll = scroll
        self.split.addWidget(scroll)

        # --- tabs ---------------------------------------------------------------
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.plot = LivePlot()
        self.plot.extra = lambda: self.state
        self.plot.recording_changed.connect(lambda on: self.c_rec.setVisible(on))
        get_dev = lambda: self.dev  # noqa: E731
        self.analysis = AnalysisTab(lambda: (self.plot.buf.view, self.plot.marker_list()))
        self.seq = SequencerTab(get_dev)
        self.iv = IVCurveTab(get_dev)
        self.emu = BatteryEmulatorTab(get_dev)
        self.profiler = ProfilerTab(lambda: self.plot.buf.view)
        self.smoke = SmokeTestTab(get_dev)
        self.charger = ChargerTab(get_dev)
        self.mcu = McuTab(get_dev, lambda: self.plot.buf.view, self.plot, lambda: self.sim,
                          lambda: self.port_box.currentData() if self.dev.connected else None,
                          on_capture=self.analysis.add_file)
        pages = [
            (self._chart_page(), tr("📈 Wykres"), tr("Wykres napięcia, prądu i mocy na żywo, znaczniki, nagrywanie CSV"), False),
            (self.analysis, tr("🔍 Analiza"), tr("Porównywanie nagrań i histogramy"), True),
            (self.seq, tr("⏱ Sekwencer"), tr("Program kroków napięcie/prąd/czas"), True),
            (self.iv, tr("〽 Krzywa I-U"), tr("Charakterystyka prądowo-napięciowa elementów"), True),
            (self.emu, tr("🔋 Emulator aku"), tr("Zasilacz udaje rozładowujący się akumulator"), True),
            (self.profiler, tr("📊 Profiler"), tr("Profil poboru prądu i szacowanie czasu pracy na baterii"), True),
            (self.smoke, tr("🔥 Smoke test"), tr("Bezpieczne pierwsze uruchomienie nowej płytki"), True),
            (self.charger, tr("⚡ Ładowarka"), tr("Ładowanie akumulatorów CC/CV"), True),
            (self.mcu, tr("🧩 MCU"), tr("Zużycie energii etapów pracy mikrokontrolera (log przez UART)"), True),
            (self._build_settings_tab(), tr("🛡 Ustawienia"), tr("Zabezpieczenia, urządzenie, język, symulator"), True),
            (self._build_console_tab(), tr("⌨ Konsola"), tr("Podgląd surowych ramek protokołu"), True),
        ]
        zones = ["chart", "analysis", "sequencer", "iv", "emulator", "profiler", "smoke", "charger", "mcu", "settings", "console"]
        self._tab_hues = []
        for (w, title, tip, scroll_it), zone in zip(pages, zones):
            hue = T.ZONES[zone]
            if zone != "settings":            # settings groups get individual hues (see _build_settings_tab)
                w.setStyleSheet(T.zone_qss(hue))
            k = self.tabs.addTab(self._scrollable(w) if scroll_it else w, title)
            self.tabs.setTabToolTip(k, tip)
            self._tab_hues.append(hue)
        self.tabs.currentChanged.connect(lambda k: self.tabs.setStyleSheet(T.tabs_qss(self._tab_hues[k])))
        self.tabs.setStyleSheet(T.tabs_qss(self._tab_hues[0]))
        self._tool_splits = [self.analysis.split, self.seq.split, self.iv.split, self.emu.split,
                             self.profiler.split, self.smoke.split, self.charger.split, self.mcu.split]
        self.split.addWidget(self.tabs)
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([400, 1000])
        self._relayout(force=True)

    @staticmethod
    def _scrollable(w: QWidget) -> QScrollArea:
        """Tab pages scroll instead of forcing a large minimum window size."""
        return FitScrollArea(w)

    def _build_settings_tab(self) -> QWidget:
        w = QWidget()
        lay = QGridLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(14)

        prot = QGroupBox(tr("Zabezpieczenia"))
        prot.setStyleSheet(T.zone_qss(T.C_BAD))
        f = QFormLayout(prot)
        self.prot_spins = {}
        spec = (("ovp", tr("OVP – przepięcie"), "V", 0, 31, 2,
                 tr("Wyłącza wyjście, gdy napięcie wyjściowe przekroczy ten próg.")),
                ("ocp", tr("OCP – nadprąd"), "A", 0, 5.2, 3,
                 tr("Wyłącza wyjście, gdy prąd przekroczy ten próg (niezależnie od ograniczenia prądu).")),
                ("opp", tr("OPP – nadmiar mocy"), "W", 0, 155, 1, tr("Wyłącza wyjście, gdy moc wyjściowa przekroczy ten próg.")),
                ("otp", tr("OTP – temperatura"), "°C", 0, 100, 0, tr("Wyłącza wyjście przy przegrzaniu zasilacza.")),
                ("lvp", tr("LVP – niskie U wejścia"), "V", 0, 30, 2,
                 tr("Wyłącza wyjście, gdy napięcie zasilania wejściowego spadnie poniżej progu (np. słaby zasilacz USB-PD).")))
        for key, label, unit, lo, hi, dec, hint in spec:
            s = dspin(lo, hi, 0, dec, 1 if dec == 0 else 0.1, unit)
            self.prot_spins[key] = s
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.addWidget(s, 1)
            b = with_tip(QPushButton(tr("Zapisz")), tr("Wyślij próg do zasilacza"))
            b.clicked.connect(lambda _=False, k=key: self._set_protection(k))
            rl.addWidget(b)
            add_row(f, label, row, hint)
        note = QLabel(tr("Po zadziałaniu zabezpieczenia wyjście zostaje wyłączone – włącz je ponownie przyciskiem."))
        note.setObjectName("muted")
        note.setWordWrap(True)
        f.addRow(note)
        lay.addWidget(prot, 0, 0)

        disp = QGroupBox(tr("Urządzenie i aplikacja"))
        disp.setStyleSheet(T.zone_qss(T.ACCENT))
        f2 = QFormLayout(disp)
        self.bright = QSlider(Qt.Horizontal)
        self.bright.setRange(1, 15)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 15)
        self.bright_lbl = QLabel("—")
        self.volume_lbl = QLabel("—")
        for sl, lbl, fn in ((self.bright, self.bright_lbl, lambda v: self.dev.set_brightness(v)),
                            (self.volume, self.volume_lbl, lambda v: self.dev.set_volume(v))):
            sl.valueChanged.connect(lambda v, l=lbl: l.setText(f"{v}/15"))
            sl.sliderReleased.connect(lambda s=sl, fn=fn: fn(s.value()))
        r1 = QWidget(); l1 = QHBoxLayout(r1); l1.setContentsMargins(0, 0, 0, 0); l1.addWidget(self.bright, 1); l1.addWidget(self.bright_lbl)
        r2 = QWidget(); l2 = QHBoxLayout(r2); l2.setContentsMargins(0, 0, 0, 0); l2.addWidget(self.volume, 1); l2.addWidget(self.volume_lbl)
        add_row(f2, tr("Jasność"), r1, tr("Jasność wyświetlacza zasilacza (1–15)."))
        add_row(f2, tr("Głośność"), r2, tr("Głośność sygnałów dźwiękowych zasilacza (0 = cisza)."))
        self.info_lbl = QLabel("—")
        self.info_lbl.setObjectName("muted")
        self.info_lbl.setWordWrap(True)
        add_row(f2, tr("Info"), self.info_lbl, tr("Model oraz wersje sprzętu i oprogramowania odczytane z zasilacza."))
        lang = QComboBox()
        for code, name in LANGUAGES.items():
            lang.addItem(name, code)
        lang.setCurrentIndex(lang.findData(language()))
        lang.currentIndexChanged.connect(lambda _: self._change_language(lang.currentData()))
        add_row(f2, tr("Język / Language"), lang, tr("Język interfejsu (wymaga ponownego uruchomienia programu)"))
        sync = with_tip(QPushButton(tr("Odczytaj pełny stan (0xFF)")),
                        tr("Pobiera z zasilacza wszystkie nastawy, pamięci i progi zabezpieczeń (F5)."))
        sync.clicked.connect(lambda: self.dev.request_all())
        f2.addRow(sync)
        lay.addWidget(disp, 0, 1)

        self.sim_box = QGroupBox(tr("Symulator (tryb Demo)"))
        self.sim_box.setStyleSheet(T.zone_qss(T.C_VIOLET))
        f3 = QFormLayout(self.sim_box)
        self.sim_mode = QComboBox()
        self.sim_mode.addItems([tr("Rezystor"), tr("Impulsy (MCU budzi się co 2 s)"), tr("Akumulator Li-ion 1S (ładowanie)")])
        self.sim_r = dspin(0.1, 10000, 10.0, 2, 1, "Ω")
        self.sim_d = dspin(0, 5, 0, 2, 0.1, "V", special=tr("brak"))
        add_row(f3, tr("Obciążenie"), self.sim_mode, tr("Rodzaj symulowanego obciążenia. Impulsy – do wypróbowania profilera, "
                                                         "akumulator – do wypróbowania ładowarki."))
        add_row(f3, tr("Rezystancja obciążenia"), self.sim_r, tr("Rezystancja symulowanego odbiornika. W trybie impulsów to "
                                                                 "rezystancja w uśpieniu (aktywnie jest 10× mniejsza)."))
        add_row(f3, tr("Dioda szeregowo (Vf)"), self.sim_d, tr("Napięcie przewodzenia diody (np. LED 2.0 V) szeregowo z obciążeniem – "
                                                                "do wypróbowania krzywej I-U."))
        self.sim_mode.currentIndexChanged.connect(self._apply_sim)
        self.sim_r.valueChanged.connect(self._apply_sim)
        self.sim_d.valueChanged.connect(self._apply_sim)
        lay.addWidget(self.sim_box, 1, 0)
        self.sim_box.setVisible(False)

        keys = QGroupBox(tr("Skróty klawiszowe"))
        keys.setStyleSheet(T.zone_qss(T.MUTED))
        kl = QVBoxLayout(keys)
        for k, d in (("Ctrl+Space", tr("przełącz wyjście")), ("Esc", tr("natychmiast wyłącz wyjście i zatrzymaj automatykę")),
                     ("Ctrl+1…6", tr("przywołaj pamięć M1–M6")), ("Ctrl+M", tr("wstaw znacznik na wykresie")),
                     ("Ctrl+R", tr("nagrywanie CSV")), ("Ctrl+P", tr("pauza wykresu")), ("F5", tr("odczyt pełnego stanu"))):
            l = QLabel(f"<b style='font-family:Consolas'>{k}</b> &nbsp; <span style='color:{T.MUTED}'>{d}</span>")
            l.setWordWrap(True)
            kl.addWidget(l)
        lay.addWidget(keys, 1, 1)
        lay.setRowStretch(2, 1)
        lay.setColumnStretch(0, 1)
        lay.setColumnStretch(1, 1)
        return w

    def _chart_page(self) -> QWidget:
        """The live chart with a fold-out console preview at the bottom."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 6)
        lay.setSpacing(0)
        lay.addWidget(self.plot, 1)
        self.chart_console = ConsoleDrawer("mcu")
        self.chart_console.setContentsMargins(10, 0, 10, 0)
        lay.addWidget(self.chart_console)
        return w

    def _build_console_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        bar = QHBoxLayout()
        self.con_telemetry = with_tip(QCheckBox(tr("Pokaż telemetrię (C0/C3/C4/E2/E3)")),
                                      tr("Telemetria i zapytania o pomiar (ok. 10 na sekundę) – domyślnie ukryte, żeby nie zasłaniały innych ramek."))
        self.con_telemetry.toggled.connect(lambda on: setattr(self, "_show_telemetry", on))
        self.con_pause = QPushButton(tr("⏸ Pauza"))
        self.con_pause.setCheckable(True)
        self.con_pause.toggled.connect(lambda on: setattr(self, "_console_paused", on))
        clr = QPushButton(tr("Wyczyść"))
        bar.addWidget(self.con_telemetry)
        bar.addStretch()
        bar.addWidget(self.con_pause)
        bar.addWidget(clr)
        lay.addLayout(bar)
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(3000)
        with_tip(self.console, tr("TX – ramki wysłane do zasilacza, RX – odebrane. Po strzałce: zdekodowana zawartość."))
        clr.clicked.connect(self.console.clear)
        lay.addWidget(self.console, 1)
        raw = QHBoxLayout()
        self.raw_in = QComboBox()
        self.raw_in.setEditable(True)
        self.raw_in.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.raw_in.setMinimumContentsLength(12)
        self.raw_in.lineEdit().setPlaceholderText(tr("Ramka hex bez sumy, np.  F1 A1 DE 01 00   (suma kontrolna doliczana)"))
        with_tip(self.raw_in, tr("Własna ramka w hex. Jeśli pominiesz ostatni bajt (sumę kontrolną), zostanie dopisany automatycznie."))
        self.raw_in.addItems(["F1 A1 FF 01 00", "F1 A1 DE 01 00", "F1 A1 E0 01 00"])
        self.raw_in.setCurrentText("")
        send = QPushButton(tr("Wyślij"))
        send.clicked.connect(self._send_raw)
        self.raw_in.lineEdit().returnPressed.connect(self._send_raw)
        raw.addWidget(self.raw_in, 1)
        raw.addWidget(send)
        lay.addLayout(raw)
        return w

    def _build_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+Space"), self, activated=lambda: self.out_btn.click())
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.emergency_off)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=lambda: self.plot.rec_btn.click())
        QShortcut(QKeySequence("Ctrl+P"), self, activated=lambda: self.plot.pause_btn.click())
        QShortcut(QKeySequence("Ctrl+M"), self, activated=self.plot.ask_marker)
        QShortcut(QKeySequence("F5"), self, activated=lambda: self.dev.request_all())
        for n in range(1, 7):
            QShortcut(QKeySequence(f"Ctrl+{n}"), self, activated=lambda n=n: self._recall_preset(n))

    def _build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        m = QMenu()
        m.addAction(tr("Pokaż okno"), lambda: (self.showNormal(), self.raise_(), self.activateWindow()))
        m.addAction(tr("Mini-okno"), lambda: self.mini_btn.toggle())
        m.addAction(tr("Wyłącz wyjście"), self.emergency_off)
        m.addSeparator()
        m.addAction(tr("Zakończ"), self.close)
        self.tray.setContextMenu(m)
        self.tray.setToolTip("DPS-150 Control")
        self.tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and (self.showNormal(), self.activateWindow()))
        self.tray.show()

    # ================================================================== responsive layout
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()

    def _relayout(self, force: bool = False):
        w = self.width()
        compact = w < 1050
        narrow = w < 640
        key = (compact, narrow)
        if key == self._compact and not force:
            return
        self._compact = key
        for r in (self.r_v, self.r_i, self.r_p):
            self.readouts_lay.removeWidget(r)
        if narrow:   # phone-like width: readouts stacked
            for k, r in enumerate((self.r_v, self.r_i, self.r_p)):
                self.readouts_lay.addWidget(r, k, 0)
                r.setMinimumHeight(105)
        else:
            for k, r in enumerate((self.r_v, self.r_i, self.r_p)):
                self.readouts_lay.addWidget(r, 0, k)
                r.setMinimumHeight(150 if not compact else 120)
        for sp in self._tool_splits:
            sp.setOrientation(Qt.Vertical if w < 1250 else Qt.Horizontal)

        # control cards: one column (wide / narrow) or two columns (compact)
        g = self.ctrl_grid
        for c in self._ctrl_cards:
            g.removeWidget(c)
        for r in range(g.rowCount()):
            g.setRowStretch(r, 0)
        out_btn, sp_v, sp_i, pc, prof, mc = self._ctrl_cards
        two_cols = compact and not narrow
        if two_cols:
            g.addWidget(sp_v, 0, 0)
            g.addWidget(out_btn, 0, 1, Qt.AlignVCenter)
            g.addWidget(sp_i, 1, 0)
            g.addWidget(pc, 1, 1)
            g.addWidget(prof, 2, 0)
            g.addWidget(mc, 2, 1)
            g.setRowStretch(3, 1)
        else:
            for k, c in enumerate(self._ctrl_cards):
                g.addWidget(c, k, 0)
            g.setRowStretch(len(self._ctrl_cards), 1)

        if compact:
            self.split.setOrientation(Qt.Vertical)
            self.ctrl_scroll.setMinimumWidth(0)
            ctrl_h = self.ctrl_scroll.widget().sizeHint().height() + 4
            top = min(ctrl_h, 400 if two_cols else 480)
            QTimer.singleShot(0, lambda: self.split.setSizes([top, max(300, self.split.height() - top)]))
        else:
            self.split.setOrientation(Qt.Horizontal)
            self.ctrl_scroll.setMinimumWidth(340)
            QTimer.singleShot(0, lambda: self.split.setSizes([400, max(600, self.split.width() - 410)]))

    # ================================================================== language / mini
    def _change_language(self, code: str):
        if code == language():
            return
        self.settings.setValue("language", code)
        ans = QMessageBox.question(self, "Language / Język",
                                   "Restart now to apply the new language?\nUruchomić ponownie teraz, aby zmienić język?")
        if ans == QMessageBox.Yes:
            if getattr(sys, "frozen", False):
                prog, args = sys.executable, sys.argv[1:]
            else:
                prog, args = sys.executable, sys.argv
            self.close()
            QProcess.startDetached(prog, args)

    def toggle_mini(self, on: bool):
        if on:
            if self.mini is None:
                self.mini = MiniWindow(self)
                self.mini.toggle_output.connect(lambda: self.out_btn.click())
                self.mini.closed.connect(lambda: self.mini_btn.setChecked(False))
                geo = self.settings.value("mini_pos")
                if geo:
                    self.mini.move(geo)
            self.mini.show()
        elif self.mini:
            self.settings.setValue("mini_pos", self.mini.pos())
            self.mini.hide()

    # ================================================================== connection
    def refresh_ports(self):
        cur = self.port_box.currentData() or self.settings.value("port", "")
        self.port_box.clear()
        for dev, desc in list_ports():
            self.port_box.addItem(f"{dev} – {desc}", dev)
        self.port_box.addItem(tr("🧪 Demo (symulator)"), SIM_PORT)
        idx = self.port_box.findData(cur)
        if idx >= 0:
            self.port_box.setCurrentIndex(idx)

    def toggle_connection(self):
        if self.dev.connected:
            self.disconnect_device()
        else:
            self.connect_device()

    def connect_device(self):
        port = self.port_box.currentData()
        if not port:
            return
        self.state = {}
        try:
            if port == SIM_PORT:
                self.sim = SimulatedPort(self.sim_r.value())
                self._apply_sim()
                self.dev.open(transport=self.sim, metering=self.metering_chk.isChecked())
            else:
                self.sim = None
                self.dev.open(port, metering=self.metering_chk.isChecked())
        except Exception as e:
            QMessageBox.critical(self, tr("Błąd połączenia"), tr("Nie udało się otworzyć {p}:\n{e}", p=port, e=e))
            return
        self.settings.setValue("port", port)
        self._connected_at = time.time()
        self.sim_box.setVisible(self.sim is not None)
        self.mcu.refresh_ports()
        self._set_connected_ui(True)
        self.statusBar().showMessage(tr("Połączono z {p}", p=self.port_box.currentText()), 4000)
        QTimer.singleShot(2500, self._check_alive)

    def _apply_sim(self, *_):
        if not self.sim:
            return
        mode = self.sim_mode.currentIndex()
        self.sim.load_ohm = self.sim_r.value()
        self.sim.diode_vf = self.sim_d.value()
        self.sim.pulse_ohm = self.sim_r.value() / 10
        self.sim.load_mode = ("resistor", "pulse", "battery")[mode]
        if mode == 2 and self.sim.battery is None:
            self.sim.battery = BatteryState(CHEMISTRIES["liion"], 1, 2000, soc=20, r_int=0.15)

    def _check_alive(self):
        if self.dev.connected and self.dev.sample_seq == 0:
            self.statusBar().showMessage(tr("Brak danych z urządzenia – sprawdź port i czy to DPS-150."), 8000)

    def disconnect_device(self):
        AutomationTab.stop_all()
        self.dev.close()
        if self.sim:
            self.sim.close()
        self.sim = None
        self._set_connected_ui(False)
        self.statusBar().showMessage(tr("Rozłączono"), 4000)

    def _set_connected_ui(self, on: bool):
        self.conn_btn.setText(tr("Rozłącz") if on else tr("Połącz"))
        self.conn_btn.setObjectName("danger" if on else "primary")
        self.conn_btn.style().unpolish(self.conn_btn)
        self.conn_btn.style().polish(self.conn_btn)
        self.port_box.setEnabled(not on)
        self.conn_dot.setStyleSheet(f"color: {T.C_OK if on else T.C_BAD}; font-size: 14pt; padding-right: 8px;")
        self.conn_dot.setToolTip(tr("połączono") if on else tr("rozłączono"))
        for w in (self.out_btn, self.sp_v, self.sp_i, self.profiles, *self.presets):
            w.setEnabled(on)
        if not on:
            self.dev_info.setText("")
            self.out_btn.set_state(False)

    def _on_error(self, msg: str):
        AutomationTab.stop_all()
        self._set_connected_ui(False)
        QMessageBox.warning(self, tr("Połączenie przerwane"), msg)

    # ================================================================== device data
    def _frame_cb(self, direction: str, raw: bytes):
        # runs on driver threads: only cheap checks here
        if not self._show_telemetry and len(raw) > 2:
            if direction == "RX" and raw[2] in (P.OUTPUT_VIP, P.INPUT_VOLTAGE, P.TEMPERATURE,
                                                P.MAX_VOLTAGE, P.MAX_CURRENT, P.CAPACITY, P.ENERGY):
                return
            if direction == "TX" and raw[1] == P.CMD_GET and raw[2] == P.OUTPUT_VIP:   # periodic V/I/P polls
                return
        self.bridge.frame.emit(direction, raw)

    def _on_frame(self, direction: str, raw: bytes):
        if self._console_paused:
            return
        ts = time.strftime("%H:%M:%S")
        col = T.C_I if direction == "TX" else T.C_OK
        txt = P.hexdump(raw)
        if len(raw) > 40:
            txt = P.hexdump(raw[:24]) + f" … ({len(raw)} B)"
        dec = ""
        if direction == "RX" and len(raw) >= 5:
            d = P.decode(raw[2], raw[4:-1])
            if d and raw[2] != P.ALL:
                dec = "  → " + ", ".join(f"{k}={v:.4g}" if isinstance(v, float) else f"{k}={v}" for k, v in d.items())
            elif raw[2] == P.ALL:
                dec = "  → " + tr("pełny stan")
        h = (f"<span style='color:{T.MUTED}'>{ts}</span> <b style='color:{col}'>{direction}</b> "
             f"<span>{txt}</span><span style='color:{T.MUTED}'>{dec}</span>")
        self.console.appendHtml(h)
        console_feed().line.emit("dps", h)

    def _send_raw(self):
        text = self.raw_in.currentText().strip()
        if not text:
            return
        try:
            b = bytes.fromhex(text.replace(",", " "))
            if len(b) < 4:
                raise ValueError(tr("za krótka ramka"))
            if len(b) == 4 + b[3]:
                b = b + bytes([P.checksum(b[2], b[4:])])
            self.dev.send(b)
        except ValueError as e:
            QMessageBox.warning(self, tr("Niepoprawna ramka"), str(e))

    def _on_update(self, upd: dict):
        self.state.update(upd)
        if upd.get("_sample"):
            t = time.time()
            self.plot.add_sample(upd["out_voltage"], upd["out_current"], upd["out_power"], t)
            self.profiler.add_sample(t, upd["out_voltage"], upd["out_current"], upd["out_power"])
        if "protection" in upd and upd["protection"] not in ("OK", None):
            msg = tr("⚠ Zadziałało zabezpieczenie {p} – wyjście wyłączone", p=upd["protection"])
            self.statusBar().showMessage(msg, 10000)
            if self.tray:
                self.tray.showMessage("DPS-150", msg, QSystemTrayIcon.Warning, 5000)
        if any(k in upd for k in ("model", "fw_version", "hw_version")):
            s = self.state
            info = f"{s.get('model', '?')} · HW {s.get('hw_version', '?')} · FW {s.get('fw_version', '?')}"
            self.dev_info.setText(info + "  ")
            self.info_lbl.setText(info)
        if "ovp" in upd:
            for k, sp in self.prot_spins.items():
                if k in upd and not sp.hasFocus():
                    sp.blockSignals(True)
                    sp.setValue(upd[k])
                    sp.blockSignals(False)
        if "brightness" in upd and not self.bright.isSliderDown():
            self.bright.setValue(upd["brightness"])
            self.volume.setValue(upd["volume"])

    def _refresh_ui(self):
        s = self.state
        on = self.dev.connected
        if self.mini and self.mini.isVisible():
            self.mini.update_values(s, on)
        if not on and not s:
            for r in (self.r_v, self.r_i, self.r_p):
                r.set_value(None, "", 0, None, dim=True)
            return
        out = s.get("output", False)
        vset, iset = s.get("set_voltage"), s.get("set_current")
        vmax = s.get("max_voltage") or 30.0
        imax = s.get("max_current") or 5.1
        v, i, p = s.get("out_voltage", 0.0), s.get("out_current", 0.0), s.get("out_power", 0.0)
        mode = s.get("mode", "")
        self.r_v.set_value(v, f"SET {vset:.2f} V" if vset is not None else "", v / vmax,
                           (vset / vmax) if vset else None, dim=not out)
        self.r_i.set_value(i, f"LIM {iset:.3f} A" if iset is not None else "", i / imax,
                           (iset / imax) if iset else None, dim=not out)
        pmax = vmax * imax
        self.r_p.set_value(p, f"MAX {pmax:.0f} W", p / pmax if pmax else 0, None, dim=not out)
        self.out_btn.set_state(out, s.get("protection", "OK"))
        self.out_btn.setEnabled(on)

        self.c_mode.set_value(mode or "—", (T.C_V if mode == "CV" else T.C_I) if out and mode else None)
        prot = s.get("protection", "—")
        self.c_prot.set_value(prot, T.C_OK if prot == "OK" else (T.C_BAD if prot != "—" else None))
        if "input_voltage" in s:
            self.c_vin.set_value(f"{s['input_voltage']:.2f} V")
        if "temperature" in s:
            t = s["temperature"]
            self.c_temp.set_value(f"{t:.1f} °C", T.C_BAD if t > s.get("otp", 80) - 10 else None)
        self.c_lim.set_value(f"{vmax:.2f} V / {imax:.2f} A")
        if "capacity" in s:
            self.c_ah.set_value(f"{s['capacity'] * 1000:.2f} mAh")
            self.c_wh.set_value(f"{s['energy'] * 1000:.2f} mWh")
        self.c_r.set_value(f"{v / i:.2f} Ω" if out and i > 0.001 else "—")
        if self.plot.rec_btn.isChecked():
            self.c_rec.set_value(tr("● {n} wierszy", n=f"{self.plot.recording_rows:,}"), T.C_BAD)

        self.sp_v.set_maximum(vmax)
        self.sp_i.set_maximum(imax)
        if vset is not None:
            self.sp_v.sync(vset)
        if iset is not None:
            self.sp_i.sync(iset)
        for n, b in enumerate(self.presets, 1):
            pv, pi = s.get(f"m{n}_v"), s.get(f"m{n}_i")
            active = pv is not None and vset is not None and abs(pv - vset) < 0.005 and abs(pi - iset) < 0.0005
            b.set_values(pv, pi, active)
        self._tray_tick += 1
        if self.tray and self._tray_tick % 15 == 0:
            self.tray.setToolTip(f"DPS-150 · {'ON' if out else 'OFF'}\n{v:.3f} V  {i:.3f} A  {p:.2f} W")
        if on and self._connected_at:
            el = int(time.time() - self._connected_at)
            self.statusBar().showMessage(
                tr("Połączono {t} · próbek: {n} · błędy ramek: {e}", t=f"{el // 3600:02d}:{el % 3600 // 60:02d}:{el % 60:02d}",
                   n=f"{self.dev.sample_seq:,}", e=self.dev._parser.errors) + (tr(" · tryb DEMO") if self.sim else ""))

    # ================================================================== actions
    def _output_clicked(self, checked: bool):
        if not self.dev.connected:
            self.out_btn.set_state(False)
            return
        # make sure pending set point edits reach the device first
        for sp in (self.sp_v, self.sp_i):
            if sp._debounce.isActive():
                sp._debounce.stop()
                sp.committed.emit(sp.spin.value())
        self.dev.set_output(checked)
        self.state["output"] = checked
        if checked:
            self.state["protection"] = "OK"

    def emergency_off(self):
        AutomationTab.stop_all()
        if self.dev.connected:
            self.dev.emergency_off()
            self.state["output"] = False
            self.statusBar().showMessage(tr("Wyjście wyłączone (Esc)"), 3000)

    def _recall_preset(self, n: int):
        if self.dev.connected:
            self.dev.recall_preset(n)
            self.statusBar().showMessage(tr("Przywołano M{n}", n=n), 2500)

    def _preset_menu(self, btn: PresetButton, pos):
        if not self.dev.connected:
            return
        n = btn.n
        m = QMenu(self)
        a1 = m.addAction(tr("Zapisz bieżące nastawy do M{n}", n=n))
        a2 = m.addAction(tr("Edytuj M{n}…", n=n))
        act = m.exec(btn.mapToGlobal(pos))
        if act == a1:
            self.dev.store_preset(n, self.sp_v.spin.value(), self.sp_i.spin.value())
        elif act == a2:
            v, ok = QInputDialog.getDouble(self, f"M{n}", tr("Napięcie [V]"), self.state.get(f"m{n}_v", 0), 0, 30, 2)
            if not ok:
                return
            i, ok = QInputDialog.getDouble(self, f"M{n}", tr("Prąd [A]"), self.state.get(f"m{n}_i", 0), 0, 5.1, 3)
            if ok:
                self.dev.store_preset(n, v, i)

    def _current_profile_values(self) -> dict:
        return {"v": self.sp_v.spin.value(), "i": self.sp_i.spin.value(),
                "ovp": self.state.get("ovp", 0.0), "ocp": self.state.get("ocp", 0.0)}

    def _apply_profile(self, p: dict):
        if not self.dev.connected:
            return
        if self.state.get("output") and p["v"] > (self.state.get("set_voltage") or 0) + 0.01:
            ans = QMessageBox.question(self, tr("Wyjście jest włączone"),
                                       tr("Profil „{n}” podniesie napięcie do {v} V przy włączonym wyjściu. Kontynuować?",
                                          n=p["name"], v=f"{p['v']:g}"))
            if ans != QMessageBox.Yes:
                return
        if p.get("ovp"):
            self.dev.set_protection("ovp", p["ovp"])
        if p.get("ocp"):
            self.dev.set_protection("ocp", p["ocp"])
        self.dev.set_voltage(p["v"])
        self.dev.set_current(p["i"])
        self.dev.request_all()
        self.statusBar().showMessage(tr("Zastosowano profil „{n}”", n=p["name"]), 3000)

    def _set_protection(self, key: str):
        self.dev.set_protection(key, self.prot_spins[key].value())
        self.statusBar().showMessage(tr("Zapisano {k} = {v}", k=key.upper(), v=f"{self.prot_spins[key].value():g}"), 3000)

    def _metering_toggled(self, on: bool):
        self.settings.setValue("metering", on)
        self.dev.set_metering(on)

    def _reset_metering(self):
        self.dev.set_metering(False)
        self.dev.send(P.frame_set_byte(P.METERING, 1 if self.metering_chk.isChecked() else 0))

    def closeEvent(self, e):
        self.mcu.shutdown()
        AutomationTab.stop_all()
        self.plot.stop_recording()
        self.settings.setValue("geometry", self.saveGeometry())
        if self.mini:
            self.settings.setValue("mini_pos", self.mini.pos())
            self.mini.close()
        if self.tray:
            self.tray.hide()
        if self.dev.connected:
            self.dev.close()
        if self.sim:
            self.sim.close()
        super().closeEvent(e)
        QApplication.quit()
