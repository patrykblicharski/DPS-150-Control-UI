import re

from tools.extract_strings import collect
from ui.i18n import set_language, tr
from ui.lang_en import EN

PH = re.compile(r"\{(\w+)\}")


def test_every_ui_string_has_english_translation():
    missing = [k for k in collect() if k not in EN]
    assert not missing, f"untranslated strings: {missing[:5]}"


def test_placeholders_match():
    for k, v in EN.items():
        assert set(PH.findall(k)) == set(PH.findall(v)), k


def test_tr_switches_language():
    set_language("en")
    try:
        assert tr("Połącz") == "Connect"
        assert tr("Przywołano M{n}", n=3) == "Recalled M3"
    finally:
        set_language("pl")
    assert tr("Przywołano M{n}", n=3) == "Przywołano M3"
