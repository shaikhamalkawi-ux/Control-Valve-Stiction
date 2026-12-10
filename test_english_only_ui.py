"""English-only UI and reproducible standalone HTML build checks."""
import base64
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

class TestEnglishOnlyUI(unittest.TestCase):
    def test_no_arabic_or_language_toggle(self):
        for name in ("app_shell.html", "index.html", "README.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"[\u0600-\u06ff]", text), name)
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', page)
        for marker in ('id="language"', 'setLanguage()', 'helpAr', 'navigator.language'):
            self.assertNotIn(marker, page)

    def test_standalone_build_matches_source(self):
        src = (ROOT / "app_shell.html").read_text(encoding="utf-8")
        src = src.replace("@@ENGINE@@", (ROOT / "engine.js").read_text(encoding="utf-8"))
        for marker, name in (("@@EXAMPLE_XLSX@@", "valve_example.xlsx"), ("@@TEMPLATE_XLSX@@", "valve_data_template.xlsx")):
            src = src.replace(marker, base64.b64encode((ROOT / name).read_bytes()).decode("ascii"))
        self.assertEqual(src, (ROOT / "index.html").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
