import importlib.util
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CORE_APP = ROOT / "core-app"
SPEC = importlib.util.spec_from_file_location("mossview_i18n", CORE_APP / "i18n.py")
I18N = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(I18N)


def test_gui_translation_ids_exist_in_both_locales():
    gui_source = (CORE_APP / "gui.py").read_text(encoding="utf-8")
    gui_ids = set(re.findall(r'\bt\(\s*["\']([^"\']+)', gui_source))
    english_ids = set(I18N.load_translations("en_US"))
    portuguese_ids = set(I18N.load_translations("pt_BR"))

    assert gui_ids <= english_ids
    assert english_ids == portuguese_ids
    assert I18N.load_translations("pt_BR")["file_name"].format(filename="sample.mos") == "📄 sample.mos"
