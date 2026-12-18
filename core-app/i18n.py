import json
import locale
import sys
from pathlib import Path


def load_translations(language=None):
    if language is None:
        system_language = locale.getlocale()[0] or ""
        language = "pt_BR" if system_language.lower().startswith("pt") else "en_US"
    if language not in {"pt_BR", "en_US"}:
        language = "en_US"

    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    with (base_dir / "locales" / f"{language}.json").open(encoding="utf-8") as file:
        return json.load(file)


_TRANSLATIONS = load_translations()


def t(message_id, **values):
    return _TRANSLATIONS[message_id].format(**values)
