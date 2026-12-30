#!/usr/bin/env python3
"""Sonuç sayfasını üretir: sayfa/index.html. Veri sayfanın içine gömülür, sayfa tek başına açılır.

Önce: python kiyas.py ozet
Sonra: python sayfa.py
"""
from __future__ import annotations

import json
import sys

import kiyas

SAYFA = kiyas.KOK / "sayfa"
KOSULLAR = ("tr", "en", "karma")


def etiket(kalip: dict, deger, dil: str = "tr"):
    if deger is None:
        return None
    if kalip["tip"] == "secim":
        return kalip["secenekler"][deger][dil][0]
    if kalip["tip"] == "puan":
        return kalip["seviyeler"][deger][dil]
    return ("evet" if deger else "hayır") if dil == "tr" else ("yes" if deger else "no")


def veri_hazirla() -> dict:
    veri = kiyas.json_oku(kiyas.VERI_YOLU)
    ozet = kiyas.json_oku(kiyas.OZET_YOLU)
    sira = [m["ad"] for m in kiyas.json_oku(kiyas.MODEL_YOLU)["modeller"]]

    ham: dict[tuple, dict] = {}
    for yol in sorted(kiyas.HAM_KLASOR.glob("*.jsonl")):
        for satir in yol.read_text(encoding="utf-8").splitlines():
            if satir.strip():
                r = json.loads(satir)
                ham[(r["model"], r["kosul"], r["oge"], r["soru"])] = r
    calisan = [ad for ad in sira if ad in ozet["modeller"]]

    kaliplar = veri["kaliplar"]
    ogeler = []
    for o in veri["ogeler"]:
        sorular = []
        for kid, altin in o["sorular"].items():
            k = kaliplar[kid]
            cevap: dict = {}
            for ad in calisan:
                for kosul in KOSULLAR:
                    r = ham.get((ad, kosul, o["id"], kid))
                    if r is None:
                        continue
                    p = r.get("p_tahmin")
                    cevap.setdefault(ad, {})[kosul] = {
                        "d": bool(r["dogru"]),
                        "t": etiket(k, r["tahmin"]),
                        "p": round(p, 3) if p is not None else None,
                        "h": bool(r.get("hata")),
                    }
            sorular.append({"k": kid, "tip": k["tip"], "talimat": k["talimat"]["tr"],
                            "altin": etiket(k, altin), "cevap": cevap})
        ogeler.append({"id": o["id"], "alan": o["alan"], "olgular": o["olgular"],
                       "metin": o["metin"], "sorular": sorular})

    modeller = []
    for ad in calisan:
        m = ozet["modeller"][ad]
        modeller.append({
            "ad": ad,
            "gorunen_ad": m["gorunen_ad"],
            "kosullar": m["kosullar"],
            "turkce_farki": m.get("turkce_farki"),
            "olgu_farki": m.get("olgu_farki"),
            "ingilizce_soru_kazanci": m.get("ingilizce_soru_kazanci"),
        })
    return {
        "ozet": {k: ozet[k] for k in ("olusturma", "veri_surumu", "veri_sha256", "oge_sayisi", "soru_sayisi")},
        "olgu_adlari": veri["olgu_adlari"],
        "modeller": modeller,
        "ogeler": ogeler,
    }


def gom(veri: dict) -> str:
    """Veriyi <script type="application/json"> içine güvenle yazılacak metne çevirir.

    "<", ">" ve "&" kaçışlı yazılır: </script> veya <!-- ile sayfanın dışına çıkılamaz, JSON geçerli kalır.
    """
    metin = json.dumps(veri, ensure_ascii=False, separators=(",", ":"))
    return metin.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def main() -> int:
    if not kiyas.OZET_YOLU.exists():
        print("önce 'python kiyas.py ozet' çalıştırın")
        return 1
    sablon = (SAYFA / "sablon.html").read_text(encoding="utf-8")
    hedef = SAYFA / "index.html"
    hedef.write_text(sablon.replace("{{VERI}}", gom(veri_hazirla())), encoding="utf-8")
    print(f"yazıldı: {hedef.relative_to(kiyas.KOK)} ({hedef.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
