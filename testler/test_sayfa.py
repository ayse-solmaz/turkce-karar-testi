"""sayfa.py testleri."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sayfa  # noqa: E402


class GommeTesti(unittest.TestCase):
    def test_script_kapanisi_kacislanir(self):
        veri = {"t": "</script><script>alert(1)</script> <!-- & ok"}
        metin = sayfa.gom(veri)
        self.assertNotIn("<", metin)
        self.assertNotIn(">", metin)
        self.assertEqual(json.loads(metin), veri)

    def test_turkce_karakter_korunur(self):
        self.assertIn("çğıöşü", sayfa.gom({"a": "çğıöşü"}))


if __name__ == "__main__":
    unittest.main()
