"""Named device profiles (set points + protections) stored in QSettings."""
from __future__ import annotations

import json

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLineEdit,
                               QMenu, QPushButton)

from .i18n import tr
from .widgets import Card, add_row, dspin, with_tip

DEFAULT_PROFILES = [
    {"name": "ESP32 / 3.3 V", "v": 3.3, "i": 0.5, "ovp": 3.6, "ocp": 0.6,
     "note": "Moduły ESP32, ESP8266, większość MCU 3.3 V"},
    {"name": "USB 5 V", "v": 5.0, "i": 1.0, "ovp": 5.5, "ocp": 1.2, "note": "Arduino, Raspberry Pi Pico, urządzenia USB"},
    {"name": "Li-ion 1S (3.7 V)", "v": 3.7, "i": 1.0, "ovp": 4.25, "ocp": 1.5, "note": "Zamiast jednego ogniwa Li-ion"},
    {"name": "12 V", "v": 12.0, "i": 1.0, "ovp": 13.0, "ocp": 1.5, "note": "Taśmy LED, wentylatory, przekaźniki 12 V"},
]


class ProfileDialog(QDialog):
    def __init__(self, prof: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Profil urządzenia"))
        f = QFormLayout(self)
        self.name = QLineEdit(prof.get("name", ""))
        self.v = dspin(0, 30, prof.get("v", 5.0), 2, 0.1, "V")
        self.i = dspin(0, 5.1, prof.get("i", 1.0), 3, 0.01, "A")
        self.ovp = dspin(0, 31, prof.get("ovp", 0.0), 2, 0.1, "V", special=tr("bez zmian"))
        self.ocp = dspin(0, 5.2, prof.get("ocp", 0.0), 3, 0.01, "A", special=tr("bez zmian"))
        self.note = QLineEdit(prof.get("note", ""))
        add_row(f, tr("Nazwa"), self.name, tr("Nazwa widoczna na liście profili"))
        add_row(f, tr("Napięcie"), self.v, tr("Nastawa napięcia"))
        add_row(f, tr("Ograniczenie prądu"), self.i, tr("Nastawa ograniczenia prądu"))
        add_row(f, "OVP", self.ovp, tr("Próg zabezpieczenia przepięciowego (bez zmian = nie zmieniaj ustawienia zasilacza)"))
        add_row(f, "OCP", self.ocp, tr("Próg zabezpieczenia nadprądowego (bez zmian = nie zmieniaj ustawienia zasilacza)"))
        add_row(f, tr("Notatka"), self.note, tr("Dowolny opis – pokazywany w podpowiedzi profilu"))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def result_profile(self) -> dict:
        return {"name": self.name.text().strip() or "?", "v": self.v.value(), "i": self.i.value(),
                "ovp": self.ovp.value(), "ocp": self.ocp.value(), "note": self.note.text().strip()}


class ProfilesCard(Card):
    apply_profile = Signal(dict)

    def __init__(self, settings, current_values, parent=None):
        super().__init__(tr("Profile urządzeń"), parent)
        self.settings = settings
        self.current_values = current_values     # callable → dict(v, i, ovp, ocp)
        row = QHBoxLayout()
        self.combo = QComboBox()
        with_tip(self.combo, tr("Zapisane zestawy ustawień dla konkretnych urządzeń (napięcie, prąd, OVP, OCP)"))
        self.apply_btn = with_tip(QPushButton(tr("Zastosuj")), tr("Ustawia w zasilaczu wartości z wybranego profilu"))
        self.menu_btn = with_tip(QPushButton("⋯"), tr("Zapisz bieżące ustawienia jako profil, edytuj lub usuń"))
        self.menu_btn.setFixedWidth(36)
        row.addWidget(self.combo, 1)
        row.addWidget(self.apply_btn)
        row.addWidget(self.menu_btn)
        self.lay.addLayout(row)
        self.profiles = self._load()
        self._fill()
        self.apply_btn.clicked.connect(self._apply)
        self.menu_btn.clicked.connect(self._menu)
        self.combo.currentIndexChanged.connect(self._update_tip)

    def _load(self) -> list[dict]:
        raw = self.settings.value("profiles", "")
        if raw:
            try:
                return json.loads(raw)
            except ValueError:
                pass
        return [dict(p, note=tr(p["note"])) for p in DEFAULT_PROFILES]

    def _save(self):
        self.settings.setValue("profiles", json.dumps(self.profiles))

    def _fill(self, select: int = 0):
        self.combo.blockSignals(True)
        self.combo.clear()
        for p in self.profiles:
            self.combo.addItem(f"{p['name']}  ·  {p['v']:g} V / {p['i']:g} A")
        self.combo.blockSignals(False)
        if self.profiles:
            self.combo.setCurrentIndex(min(select, len(self.profiles) - 1))
        self._update_tip()

    def _update_tip(self, *_):
        k = self.combo.currentIndex()
        if 0 <= k < len(self.profiles):
            p = self.profiles[k]
            extra = []
            if p.get("ovp"):
                extra.append(f"OVP {p['ovp']:g} V")
            if p.get("ocp"):
                extra.append(f"OCP {p['ocp']:g} A")
            self.combo.setToolTip(f"<b>{p['name']}</b><br>{p['v']:g} V / {p['i']:g} A  {' · '.join(extra)}"
                                  f"<br><i>{p.get('note', '')}</i>")

    def _apply(self):
        k = self.combo.currentIndex()
        if 0 <= k < len(self.profiles):
            self.apply_profile.emit(self.profiles[k])

    def _menu(self):
        m = QMenu(self)
        a_save = m.addAction(tr("Zapisz bieżące ustawienia jako nowy profil…"))
        a_edit = m.addAction(tr("Edytuj wybrany profil…"))
        a_del = m.addAction(tr("Usuń wybrany profil"))
        act = m.exec(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomLeft()))
        k = self.combo.currentIndex()
        if act == a_save:
            cur = self.current_values()
            dlg = ProfileDialog(dict(cur, name=tr("Nowy profil")), self)
            if dlg.exec():
                self.profiles.append(dlg.result_profile())
                self._save()
                self._fill(len(self.profiles) - 1)
        elif act == a_edit and 0 <= k < len(self.profiles):
            dlg = ProfileDialog(self.profiles[k], self)
            if dlg.exec():
                self.profiles[k] = dlg.result_profile()
                self._save()
                self._fill(k)
        elif act == a_del and 0 <= k < len(self.profiles):
            self.profiles.pop(k)
            self._save()
            self._fill(max(0, k - 1))
