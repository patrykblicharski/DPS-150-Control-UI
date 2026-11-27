"""Minimal translation layer.

Source strings are Polish; ``tr()`` returns the English text when the UI
language is "en". Placeholders use ``str.format`` names:

    tr("Przywołano M{n}", n=3)
"""
from __future__ import annotations

LANGUAGES = {"pl": "Polski", "en": "English"}
_lang = "pl"


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in LANGUAGES else "pl"


def language() -> str:
    return _lang


def tr(text: str, **kw) -> str:
    if _lang == "en":
        from .lang_en import EN
        text = EN.get(text, text)
    return text.format(**kw) if kw else text
