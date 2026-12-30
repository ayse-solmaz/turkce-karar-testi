"""kiyas.py testleri. Çalıştırma: python -m unittest discover -s testler"""
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kiyas  # noqa: E402

VERI = kiyas.json_oku(kiyas.VERI_YOLU)
K = VERI["kaliplar"]


class VeriTesti(unittest.TestCase):
    def test_soru_seti_gecerli(self):
        self.assertEqual(kiyas.veri_kontrol(VERI), [])

    def test_bozuk_altin_yakalanir(self):
        bozuk = json.loads(json.dumps(VERI))
        bozuk["ogeler"][0]["sorular"]["destek_departman"] = "olmayan"
        self.assertTrue(kiyas.veri_kontrol(bozuk))


class AdresTesti(unittest.TestCase):
    def test_yerel_ve_https_kabul(self):
        for url in ("http://127.0.0.1:8101/v1/systemone", "http://localhost:9/x",
                    "http://[::1]:8000/", "https://ornek.com/v1/systemone"):
            kiyas.adres_dogrula(url)

    def test_uzak_http_reddedilir(self):
        for url in ("http://ornek.com/v1", "http://localhost.kotu.com/v1",
                    "http://127.0.0.1.nip.io/", "ftp://127.0.0.1/", "file:///C:/x"):
            with self.assertRaises(ValueError, msg=url):
                kiyas.adres_dogrula(url)


class YanitOkumaTesti(unittest.TestCase):
    def test_kev_bicimi(self):
        yanit = {
            "choices": {"destek_departman": {"choice": "shipping", "confidence": 0.8,
                                             "probabilities": {"shipping": 0.8, "returns": 0.1,
                                                               "billing": 0.05, "account": 0.05}}},
            "nouls": {"insana_aktar": {"noul": 0.2}},
            "scores": {"musteri_ofkesi": {"score": 0.3, "legend": {"calm": 0.0, "annoyed": 0.5, "very angry": 1.0},
                                          "probabilities": {"calm": 0.6, "annoyed": 0.3, "very angry": 0.1}}},
        }
        c = kiyas.cevaplari_topla(yanit)
        s = kiyas.degerlendir(K["destek_departman"], "kargo", c["destek_departman"], "en")
        self.assertTrue(s["dogru"])
        self.assertAlmostEqual(s["p_altin"], 0.8)
        s = kiyas.degerlendir(K["insana_aktar"], False, c["insana_aktar"], "en")
        self.assertTrue(s["dogru"])
        self.assertAlmostEqual(s["p_altin"], 0.8)
        s = kiyas.degerlendir(K["musteri_ofkesi"], 0, c["musteri_ofkesi"], "en")
        self.assertEqual(s["tahmin"], 0)

    def test_laya_bicimi_ve_turkce_etiket(self):
        yanit = {"answers": {
            "yorum_duygu": {"choice": "Karışık", "probabilities": {"olumlu": 0.2, "olumsuz": 0.1, "karışık": 0.7}},
            "eposta_aciliyet": {"score": 1.84},
            "tavsiye": {"noul": 0.91},
        }}
        c = kiyas.cevaplari_topla(yanit)
        s = kiyas.degerlendir(K["yorum_duygu"], "karisik", c["yorum_duygu"], "tr")
        self.assertTrue(s["dogru"])
        s = kiyas.degerlendir(K["eposta_aciliyet"], 2, c["eposta_aciliyet"], "tr")
        self.assertEqual(s["tahmin"], 2)
        self.assertEqual(s["sapma"], 0)
        s = kiyas.degerlendir(K["tavsiye"], True, c["tavsiye"], "tr")
        self.assertTrue(s["dogru"])

    def test_gecersiz_etiket_yanlis_sayilir(self):
        s = kiyas.degerlendir(K["ev_niyet"], "alarm", {"choice": "uçak modu"}, "tr")
        self.assertFalse(s["dogru"])
        self.assertTrue(s["gecersiz"])

    def test_eksik_cevap(self):
        s = kiyas.degerlendir(K["spam"], True, None, "tr")
        self.assertFalse(s["dogru"])
        self.assertTrue(s["gecersiz"])


class _Sunucu(BaseHTTPRequestHandler):
    anahtar = "deneme-anahtari"
    gelen_basliklar: list = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        _Sunucu.gelen_basliklar.append(dict(self.headers))
        # Gövdeyi her durumda oku; okunmadan yanıt verilirse bağlantı bazen kopar.
        govde_metni = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/yonlendir":
            self.send_response(307)
            self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/yakala")
            self.end_headers()
            return
        if self.path == "/yakala":
            self.send_response(500)
            self.end_headers()
            return
        if self.headers.get("Authorization") != f"Bearer {self.anahtar}":
            self.send_response(401)
            self.end_headers()
            return
        govde = json.loads(govde_metni)
        cevap = {"choices": {}, "nouls": {}, "scores": {}}
        for qid, s in govde["questions"].items():
            if s["type"] == "noul":
                cevap["nouls"][qid] = {"noul": 0.5}
            elif s["type"] == "choice":
                ilk = next(iter(s["criteria"]))
                cevap["choices"][qid] = {"choice": ilk, "probabilities": {k: 1 / len(s["criteria"]) for k in s["criteria"]}}
            else:
                cevap["scores"][qid] = {"score": 0, "probabilities": {k: 1 / len(s["criteria"]) for k in s["criteria"]}}
        veri = json.dumps(cevap).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(veri)))
        self.end_headers()
        self.wfile.write(veri)


class UcTanUcaTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucu = ThreadingHTTPServer(("127.0.0.1", 0), _Sunucu)
        cls.port = cls.sunucu.server_port
        threading.Thread(target=cls.sunucu.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.shutdown()

    def _calistir(self, yol, env_degeri):
        import os
        os.environ["TEST_ANAHTAR"] = env_degeri
        cfg = {"ad": "sahte", "url": f"http://127.0.0.1:{self.port}{yol}", "anahtar_degiskeni": "TEST_ANAHTAR"}
        with tempfile.TemporaryDirectory() as d:
            dosyalar = kiyas.calistir(cfg, VERI, ["tr"], Path(d), sinir=3, zaman_asimi=5)
            return [json.loads(s) for s in dosyalar["tr"].read_text(encoding="utf-8").splitlines()]

    def test_dogru_anahtarla_calisir(self):
        satirlar = self._calistir("/v1/systemone", _Sunucu.anahtar)
        self.assertTrue(satirlar)
        self.assertTrue(all(r["hata"] is None for r in satirlar))
        self.assertTrue(all(not r["gecersiz"] for r in satirlar))

    def test_yanlis_anahtar_hata_olarak_kaydedilir(self):
        satirlar = self._calistir("/v1/systemone", "yanlis")
        self.assertTrue(all(r["hata"] and "401" in r["hata"] for r in satirlar))
        self.assertTrue(all(not r["dogru"] for r in satirlar))

    def test_yonlendirme_izlenmez_anahtar_tasinmaz(self):
        _Sunucu.gelen_basliklar.clear()
        satirlar = self._calistir("/yonlendir", _Sunucu.anahtar)
        self.assertTrue(all(r["hata"] and "307" in r["hata"] for r in satirlar))
        # /yakala adresine hiç istek gitmemeli
        self.assertEqual(len(_Sunucu.gelen_basliklar), 3)


class SansTesti(unittest.TestCase):
    def test_sans_dilden_bagimsiz(self):
        with tempfile.TemporaryDirectory() as d:
            dosyalar = kiyas.calistir({"ad": "sans", "tur": "dahili"}, VERI, ["en", "tr"], Path(d))
            en = [json.loads(s) for s in dosyalar["en"].read_text(encoding="utf-8").splitlines()]
            tr = [json.loads(s) for s in dosyalar["tr"].read_text(encoding="utf-8").splitlines()]
        self.assertEqual(kiyas.eslesik_fark(en, tr)["fark"], 0.0)


if __name__ == "__main__":
    unittest.main()
