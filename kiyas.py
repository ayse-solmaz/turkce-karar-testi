#!/usr/bin/env python3
"""Türkçe karar testi.

Jev tarzı açık karar modellerini (Von, Laya, Kev) aynı soruların Türkçe ve
İngilizce sürümleriyle karşılaştırır. Üç model de aynı yerel /v1/systemone
API'sini sunduğu için betik her birine aynı isteği gönderir.

Yalnızca Python standart kütüphanesini kullanır.

Kullanım:
  python kiyas.py kontrol                  soru setini doğrula
  python kiyas.py anahtar                  .env içine yerel sunucu anahtarlarını üret
  python kiyas.py calistir --model sans    bir modeli üç koşulda çalıştır
  python kiyas.py ozet                     sonuçları özetle (sonuclar/ozet.json)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import secrets
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

KOK = Path(__file__).resolve().parent
VERI_YOLU = KOK / "veri" / "sorular.json"
MODEL_YOLU = KOK / "modeller.json"
ENV_YOLU = KOK / ".env"
HAM_KLASOR = KOK / "sonuclar" / "ham"
OZET_YOLU = KOK / "sonuclar" / "ozet.json"

# koşul -> (metnin dili, sorunun dili)
KOSULLAR = {"en": ("en", "en"), "tr": ("tr", "tr"), "karma": ("tr", "en")}
API_TIPI = {"secim": "choice", "evet_hayir": "noul", "puan": "score"}
YUKSEK_GUVEN = 0.90
YEREL_ADLAR = {"127.0.0.1", "localhost", "::1"}


# ---------------------------------------------------------------- yardımcılar

def json_oku(yol: Path):
    return json.loads(yol.read_text(encoding="utf-8"))


def dosya_ozeti(yol: Path) -> str:
    return hashlib.sha256(yol.read_bytes()).hexdigest()


def _sayi_mi(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _norm(metin) -> str:
    return str(metin).strip().casefold()


def env_yukle(yol: Path = ENV_YOLU) -> None:
    """Basit .env okuyucu. Ortamda zaten olan değeri ezmez."""
    if not yol.exists():
        return
    for satir in yol.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        ad, deger = satir.split("=", 1)
        os.environ.setdefault(ad.strip(), deger.strip())


def adres_dogrula(url: str) -> None:
    """Anahtar taşıyan istek yalnızca bu bilgisayara veya https'e gider."""
    u = urlparse(url)
    if u.scheme == "https" and u.hostname:
        return
    if u.scheme == "http" and u.hostname in YEREL_ADLAR:
        return
    raise ValueError(f"izin verilmeyen adres: {url!r} (http yalnızca 127.0.0.1/localhost için)")


# ---------------------------------------------------------------- doğrulama

def veri_kontrol(veri: dict) -> list[str]:
    hatalar: list[str] = []
    kaliplar = veri.get("kaliplar", {})
    olgular = set(veri.get("olgu_adlari", {}))
    for kid, k in kaliplar.items():
        if k.get("tip") not in API_TIPI:
            hatalar.append(f"{kid}: bilinmeyen tip {k.get('tip')!r}")
            continue
        for dil in ("tr", "en"):
            if not k.get("talimat", {}).get(dil):
                hatalar.append(f"{kid}: {dil} talimatı yok")
        if k["tip"] == "secim":
            for dil in ("tr", "en"):
                etiketler = [_norm(s[dil][0]) for s in k["secenekler"].values()]
                if len(set(etiketler)) != len(etiketler):
                    hatalar.append(f"{kid}: {dil} seçenek adları tekrar ediyor")
        if k["tip"] == "puan":
            sv = k.get("seviyeler", [])
            if len(sv) < 2 or any(not s.get("tr") or not s.get("en") for s in sv):
                hatalar.append(f"{kid}: seviyeler eksik")
    gorulen: set[str] = set()
    gruplar: dict[str, list[str]] = {}
    for o in veri.get("ogeler", []):
        oid = o.get("id", "?")
        if oid in gorulen:
            hatalar.append(f"{oid}: id tekrar ediyor")
        gorulen.add(oid)
        for dil in ("tr", "en"):
            if not o.get("metin", {}).get(dil):
                hatalar.append(f"{oid}: {dil} metni yok")
        for olgu in o.get("olgular", []):
            if olgu not in olgular:
                hatalar.append(f"{oid}: bilinmeyen olgu {olgu!r}")
        if not o.get("sorular"):
            hatalar.append(f"{oid}: soru yok")
        for kid, altin in o.get("sorular", {}).items():
            k = kaliplar.get(kid)
            if not k:
                hatalar.append(f"{oid}: bilinmeyen kalıp {kid!r}")
            elif k["tip"] == "secim" and altin not in k["secenekler"]:
                hatalar.append(f"{oid}/{kid}: altın cevap seçeneklerde yok")
            elif k["tip"] == "evet_hayir" and not isinstance(altin, bool):
                hatalar.append(f"{oid}/{kid}: altın cevap true/false olmalı")
            elif k["tip"] == "puan" and not (
                isinstance(altin, int) and not isinstance(altin, bool) and 0 <= altin < len(k["seviyeler"])
            ):
                hatalar.append(f"{oid}/{kid}: altın seviye aralık dışında")
        if o.get("grup"):
            gruplar.setdefault(o["grup"], []).append(oid)
    for g, uyeler in gruplar.items():
        if len(uyeler) < 2:
            hatalar.append(f"grup {g}: tek üyeli")
    return hatalar


# ---------------------------------------------------------------- istek

def istek_kur(oge: dict, kaliplar: dict, kosul: str, model_cfg: dict) -> dict:
    metin_dili, soru_dili = KOSULLAR[kosul]
    sorular = {}
    for kid in oge["sorular"]:
        k = kaliplar[kid]
        s = {"type": API_TIPI[k["tip"]], "instructions": k["talimat"][soru_dili]}
        if k["tip"] == "secim":
            s["criteria"] = {sec[soru_dili][0]: sec[soru_dili][1] for sec in k["secenekler"].values()}
        elif k["tip"] == "puan":
            s["criteria"] = [sv[soru_dili] for sv in k["seviyeler"]]
        sorular[kid] = s
    metin = oge["metin"][metin_dili]
    anahtar = model_cfg.get("durum_anahtari")
    govde = {"state": {anahtar: metin} if anahtar else metin, "questions": sorular}
    if model_cfg.get("model"):
        govde["model"] = model_cfg["model"]
    return govde


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    """Yönlendirmeyi izleme: anahtar başka bir adrese taşınmasın."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Ortamdaki HTTP_PROXY ayarı yerel isteği (ve anahtarı) başka yere götürmesin.
_ACICI = urllib.request.build_opener(urllib.request.ProxyHandler({}), _YonlendirmeYok)


def gonder(url: str, govde: dict, anahtar: str | None, zaman_asimi: float) -> dict:
    adres_dogrula(url)
    veri = json.dumps(govde, ensure_ascii=False).encode("utf-8")
    istek = urllib.request.Request(
        url, data=veri, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8", "Accept": "application/json"},
    )
    if anahtar:
        istek.add_header("Authorization", f"Bearer {anahtar}")
    try:
        with _ACICI.open(istek, timeout=zaman_asimi) as yanit:
            return json.loads(yanit.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        e.close()
        raise


def sans_yaniti(govde: dict, tohum: str) -> dict:
    """Şans modeli: rastgele ama tekrarlanabilir olasılıklar.

    Tohum yalnızca öğeye bağlı, dile değil; böylece şans modelinin Türkçe farkı
    tam olarak sıfırdır ve tabloda bir taban çizgisi olur.
    """
    rnd = random.Random(int(hashlib.sha256(tohum.encode()).hexdigest()[:16], 16))
    cevaplar = {}
    for qid, s in govde["questions"].items():
        if s["type"] == "noul":
            cevaplar[qid] = {"noul": rnd.random()}
            continue
        etiketler = list(s["criteria"])
        agirlik = [rnd.random() + 1e-9 for _ in etiketler]
        toplam = sum(agirlik)
        olas = {e: w / toplam for e, w in zip(etiketler, agirlik)}
        en_iyi = max(olas, key=olas.get)
        if s["type"] == "choice":
            cevaplar[qid] = {"choice": en_iyi, "probabilities": olas}
        else:
            cevaplar[qid] = {"score": etiketler.index(en_iyi), "probabilities": olas}
    return {"answers": cevaplar}


# ---------------------------------------------------------------- yanıt okuma

def cevaplari_topla(yanit: dict) -> dict:
    """Laya/Von 'answers', Kev 'choices'/'nouls'/'scores' biçimini birleştirir."""
    bulunan: dict = {}
    if not isinstance(yanit, dict):
        return bulunan
    if isinstance(yanit.get("answers"), dict):
        bulunan.update(yanit["answers"])
    for alan in ("choices", "nouls", "scores"):
        if isinstance(yanit.get(alan), dict):
            bulunan.update(yanit[alan])
    return bulunan


def olasiliklari_al(cevap) -> dict[str, float]:
    ham = cevap.get("probabilities") if isinstance(cevap, dict) else None
    cikti: dict[str, float] = {}
    if isinstance(ham, dict):
        for k, v in ham.items():
            if _sayi_mi(v):
                cikti[str(k)] = float(v)
    elif isinstance(ham, list):
        for i, x in enumerate(ham):
            if isinstance(x, dict):
                etiket = x.get("label", x.get("choice", x.get("level", i)))
                p = x.get("p", x.get("probability", x.get("prob")))
                if _sayi_mi(p):
                    cikti[str(etiket)] = float(p)
            elif _sayi_mi(x):
                cikti[str(i)] = float(x)
    return cikti


def _etikette_bul(olas: dict[str, float], etiket: str, sira: int | None = None):
    if etiket in olas:
        return olas[etiket]
    hedef = _norm(etiket)
    for k, v in olas.items():
        if _norm(k) == hedef:
            return v
    if sira is not None and str(sira) in olas:
        return olas[str(sira)]
    return None


def evet_olasiligi(cevap) -> float | None:
    p = None
    if isinstance(cevap, bool):
        p = 1.0 if cevap else 0.0
    elif _sayi_mi(cevap):
        p = float(cevap)
    elif isinstance(cevap, dict):
        for ad in ("noul", "p_true", "probability", "p_yes", "p"):
            v = cevap.get(ad)
            if isinstance(v, bool):
                p = 1.0 if v else 0.0
                break
            if _sayi_mi(v):
                p = float(v)
                break
        if p is None:
            olas = olasiliklari_al(cevap)
            for ad in ("true", "yes", "evet"):
                v = _etikette_bul(olas, ad)
                if v is not None:
                    p = v
                    break
    if p is None or not 0.0 <= p <= 1.0:
        return None
    return p


def degerlendir(kalip: dict, altin, cevap, dil: str) -> dict:
    """Tek bir sorunun cevabını altın cevapla karşılaştırır."""
    sonuc = {"tahmin": None, "dogru": False, "gecersiz": True, "p_altin": None, "p_tahmin": None}
    if cevap is None:
        return sonuc
    tip = kalip["tip"]

    if tip == "evet_hayir":
        p = evet_olasiligi(cevap)
        if p is None:
            return sonuc
        tahmin = p >= 0.5
        sonuc.update(tahmin=tahmin, dogru=tahmin == altin, gecersiz=False,
                     p_altin=p if altin else 1 - p, p_tahmin=max(p, 1 - p), p_evet=p)
        return sonuc

    olas = olasiliklari_al(cevap)

    if tip == "secim":
        etiket_id = {_norm(s[dil][0]): sid for sid, s in kalip["secenekler"].items()}
        secilen = cevap.get("choice") if isinstance(cevap, dict) else cevap
        if secilen is None and olas:
            secilen = max(olas, key=olas.get)
        tahmin = etiket_id.get(_norm(secilen)) if secilen is not None else None
        p_altin = _etikette_bul(olas, kalip["secenekler"][altin][dil][0]) if olas else None
        p_tahmin = _etikette_bul(olas, str(secilen)) if (olas and secilen is not None) else None
        if p_tahmin is None and isinstance(cevap, dict) and _sayi_mi(cevap.get("confidence")):
            p_tahmin = float(cevap["confidence"])
        sonuc.update(tahmin=tahmin, dogru=tahmin == altin, gecersiz=tahmin is None,
                     p_altin=p_altin, p_tahmin=p_tahmin)
        return sonuc

    # puan
    etiketler = [s[dil] for s in kalip["seviyeler"]]
    n = len(etiketler)
    dagilim = [_etikette_bul(olas, e, i) for i, e in enumerate(etiketler)] if olas else []
    tahmin = None
    p_altin = p_tahmin = None
    if dagilim and all(p is not None for p in dagilim):
        tahmin = max(range(n), key=lambda i: dagilim[i])
        p_altin, p_tahmin = dagilim[altin], dagilim[tahmin]
    else:
        deger = cevap.get("score") if isinstance(cevap, dict) else cevap
        if isinstance(deger, str):
            adlar = [_norm(e) for e in etiketler]
            tahmin = adlar.index(_norm(deger)) if _norm(deger) in adlar else None
        elif _sayi_mi(deger):
            efsane = cevap.get("legend") if isinstance(cevap, dict) else None
            tahmin = _efsaneden_sira(deger, efsane, etiketler)
            if tahmin is None and 0 <= deger <= n - 1:
                tahmin = int(round(deger))  # beklenen sıra değeri (ör. Laya: 1.84 / 2)
        if tahmin is not None and isinstance(cevap, dict) and _sayi_mi(cevap.get("confidence")):
            p_tahmin = float(cevap["confidence"])
    if tahmin is None:
        return sonuc
    sonuc.update(tahmin=tahmin, dogru=tahmin == altin, gecersiz=False,
                 p_altin=p_altin, p_tahmin=p_tahmin, sapma=abs(tahmin - altin))
    return sonuc


def _efsaneden_sira(deger: float, efsane, etiketler: list[str]) -> int | None:
    """'legend' alanı varsa puanı en yakın seviyeye eşler (etiket->değer ya da değer->etiket)."""
    if not isinstance(efsane, dict) or not efsane:
        return None
    adlar = [_norm(e) for e in etiketler]
    ciftler = []
    for k, v in efsane.items():
        if _sayi_mi(v) and _norm(k) in adlar:
            ciftler.append((float(v), adlar.index(_norm(k))))
        elif isinstance(v, str) and _norm(v) in adlar:
            try:
                ciftler.append((float(k), adlar.index(_norm(v))))
            except ValueError:
                pass
    if not ciftler:
        return None
    return min(ciftler, key=lambda c: abs(c[0] - deger))[1]


# ---------------------------------------------------------------- çalıştırma

def calistir(model_cfg: dict, veri: dict, kosullar: list[str], cikti: Path,
             sinir: int | None = None, zaman_asimi: float = 120.0) -> dict[str, Path]:
    ad = model_cfg["ad"]
    kaliplar = veri["kaliplar"]
    ogeler = veri["ogeler"][:sinir] if sinir else veri["ogeler"]
    dahili = model_cfg.get("tur") == "dahili"
    anahtar = None
    if not dahili:
        adres_dogrula(model_cfg["url"])
        degisken = model_cfg.get("anahtar_degiskeni")
        anahtar = os.environ.get(degisken) if degisken else None
    cikti.mkdir(parents=True, exist_ok=True)
    yazilan: dict[str, Path] = {}
    for kosul in kosullar:
        _, soru_dili = KOSULLAR[kosul]
        hedef = cikti / f"{ad}__{kosul}.jsonl"
        gecici = hedef.with_suffix(".jsonl.tmp")
        dogru = toplam = 0
        with gecici.open("w", encoding="utf-8") as f:
            for i, oge in enumerate(ogeler, 1):
                govde = istek_kur(oge, kaliplar, kosul, model_cfg)
                hata = None
                t0 = time.perf_counter()
                try:
                    yanit = sans_yaniti(govde, oge["id"]) if dahili else gonder(
                        model_cfg["url"], govde, anahtar, zaman_asimi)
                except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError) as e:
                    yanit, hata = {}, f"{type(e).__name__}: {e}"[:300]
                sure_ms = round((time.perf_counter() - t0) * 1000, 1)
                cevaplar = cevaplari_topla(yanit)
                for kid, altin in oge["sorular"].items():
                    kalip = kaliplar[kid]
                    cevap = cevaplar.get(kid)
                    s = degerlendir(kalip, altin, cevap, soru_dili)
                    satir = {
                        "model": ad, "kosul": kosul, "oge": oge["id"], "soru": kid,
                        "tip": kalip["tip"], "alan": oge["alan"], "olgular": oge["olgular"],
                        "grup": oge.get("grup"), "altin": altin, **s,
                        "sure_ms": sure_ms, "hata": hata, "ham": cevap,
                    }
                    f.write(json.dumps(satir, ensure_ascii=False) + "\n")
                    toplam += 1
                    dogru += bool(s["dogru"])
                print(f"\r{ad} [{kosul}] {i}/{len(ogeler)}  doğru {dogru}/{toplam}", end="", flush=True)
        gecici.replace(hedef)
        print()
        yazilan[kosul] = hedef
    return yazilan


# ---------------------------------------------------------------- özet

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(m - h, 4), round(m + h, 4))


def _oran(k: int, n: int):
    return round(k / n, 4) if n else None


def olcumler(satirlar: list[dict]) -> dict:
    n = len(satirlar)
    k = sum(1 for r in satirlar if r["dogru"])
    p_altin = [r["p_altin"] for r in satirlar if r.get("p_altin") is not None]
    evh = [r for r in satirlar if r["tip"] == "evet_hayir" and r.get("p_evet") is not None]
    sapma = [r["sapma"] for r in satirlar if r.get("sapma") is not None]
    sureler = {r["oge"]: r["sure_ms"] for r in satirlar if not r.get("hata")}

    def kirilim(anahtar_fn):
        kovalar: dict[str, list[int]] = {}
        for r in satirlar:
            for a in anahtar_fn(r):
                kova = kovalar.setdefault(a, [0, 0])
                kova[0] += bool(r["dogru"])
                kova[1] += 1
        return {a: {"dogru": d, "n": t, "dogruluk": _oran(d, t)} for a, (d, t) in sorted(kovalar.items())}

    gruplar: dict[str, list[bool]] = {}
    for r in satirlar:
        if r.get("grup"):
            gruplar.setdefault(r["grup"], []).append(bool(r["dogru"]))

    return {
        "n": n,
        "dogru": k,
        "dogruluk": _oran(k, n),
        "guven_araligi": wilson(k, n),
        "gecersiz_orani": _oran(sum(1 for r in satirlar if r["gecersiz"]), n),
        "baglanti_hatasi": len({r["oge"] for r in satirlar if r.get("hata")}),
        "yuksek_guvenle_yanlis": _oran(sum(
            1 for r in satirlar if not r["dogru"] and (r.get("p_tahmin") or 0) >= YUKSEK_GUVEN), n),
        "ort_p_altin": round(statistics.fmean(p_altin), 4) if p_altin else None,
        "brier_evet_hayir": round(statistics.fmean(
            (r["p_evet"] - (1.0 if r["altin"] else 0.0)) ** 2 for r in evh), 4) if evh else None,
        "puan_ort_sapma": round(statistics.fmean(sapma), 4) if sapma else None,
        "grup_tutarliligi": _oran(sum(1 for v in gruplar.values() if all(v)), len(gruplar)),
        "medyan_sure_ms": round(statistics.median(sureler.values()), 1) if sureler else None,
        "tip": kirilim(lambda r: [r["tip"]]),
        "olgu": kirilim(lambda r: r["olgular"]),
        "alan": kirilim(lambda r: [r["alan"]]),
    }


def eslesik_fark(a: list[dict], b: list[dict], tekrar: int = 2000, tohum: int = 7) -> dict:
    """Aynı sorularda doğruluk(a) - doğruluk(b). Güven aralığı öğe bazında bootstrap."""
    da = {(r["oge"], r["soru"]): int(bool(r["dogru"])) for r in a}
    db = {(r["oge"], r["soru"]): int(bool(r["dogru"])) for r in b}
    ortak = sorted(set(da) & set(db))
    if not ortak:
        return {"fark": None, "guven_araligi": [None, None], "n": 0}
    oge_fark: dict[str, list[int]] = {}
    for anahtar in ortak:
        oge_fark.setdefault(anahtar[0], []).append(da[anahtar] - db[anahtar])
    ogeler = list(oge_fark)

    def ort(secim):
        degerler = [d for o in secim for d in oge_fark[o]]
        return sum(degerler) / len(degerler)

    rnd = random.Random(tohum)
    orneklem = sorted(ort(rnd.choices(ogeler, k=len(ogeler))) for _ in range(tekrar))
    return {
        "fark": round(ort(ogeler), 4),
        "guven_araligi": [round(orneklem[int(0.025 * tekrar)], 4), round(orneklem[int(0.975 * tekrar) - 1], 4)],
        "n": len(ortak),
    }


def ozet_cikar(ham_klasor: Path, veri_yolu: Path, model_cfgleri: list[dict]) -> dict:
    gorunen = {m["ad"]: m.get("gorunen_ad", m["ad"]) for m in model_cfgleri}
    tablo: dict[tuple[str, str], list[dict]] = {}
    for yol in sorted(ham_klasor.glob("*.jsonl")):
        for satir in yol.read_text(encoding="utf-8").splitlines():
            if satir.strip():
                r = json.loads(satir)
                tablo.setdefault((r["model"], r["kosul"]), []).append(r)
    modeller: dict[str, dict] = {}
    for (ad, kosul), satirlar in sorted(tablo.items()):
        m = modeller.setdefault(ad, {"gorunen_ad": gorunen.get(ad, ad), "kosullar": {}})
        m["kosullar"][kosul] = olcumler(satirlar)
    for ad, m in modeller.items():
        en, tr, karma = (tablo.get((ad, k)) for k in ("en", "tr", "karma"))
        if en and tr:
            m["turkce_farki"] = eslesik_fark(en, tr)
            olgu_farki = {}
            for olgu in sorted({o for r in tr for o in r["olgular"]}):
                olgu_farki[olgu] = eslesik_fark(
                    [r for r in en if olgu in r["olgular"]], [r for r in tr if olgu in r["olgular"]], tekrar=500)
            m["olgu_farki"] = olgu_farki
        if karma and tr:
            m["ingilizce_soru_kazanci"] = eslesik_fark(karma, tr)
    veri = json_oku(veri_yolu)
    return {
        "olusturma": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "veri_surumu": veri.get("surum"),
        "veri_sha256": dosya_ozeti(veri_yolu),
        "oge_sayisi": len(veri["ogeler"]),
        "soru_sayisi": sum(len(o["sorular"]) for o in veri["ogeler"]),
        "kosul_aciklamasi": {"en": "İngilizce metin, İngilizce soru",
                             "tr": "Türkçe metin, Türkçe soru",
                             "karma": "Türkçe metin, İngilizce soru"},
        "modeller": modeller,
    }


def _yuzde(v):
    return "   -  " if v is None else f"{v * 100:5.1f}%"


def ozet_yazdir(ozet: dict) -> None:
    print(f"\nveri v{ozet['veri_surumu']}  {ozet['oge_sayisi']} metin, {ozet['soru_sayisi']} soru\n")
    print(f"{'model':<26}{'koşul':<7}{'doğruluk':>9}  {'%95 aralık':<15}{'geçersiz':>9}{'emin+yanlış':>12}{'süre ms':>9}")
    for ad, m in ozet["modeller"].items():
        for kosul in ("en", "tr", "karma"):
            o = m["kosullar"].get(kosul)
            if not o:
                continue
            lo, hi = o["guven_araligi"]
            aralik = f"{_yuzde(lo).strip()}–{_yuzde(hi).strip()}" if lo is not None else "-"
            sure = "-" if o["medyan_sure_ms"] is None else f"{o['medyan_sure_ms']:.0f}"
            print(f"{m['gorunen_ad'][:25]:<26}{kosul:<7}{_yuzde(o['dogruluk']):>9}  {aralik:<15}"
                  f"{_yuzde(o['gecersiz_orani']):>9}{_yuzde(o['yuksek_guvenle_yanlis']):>12}{sure:>9}")
        f = m.get("turkce_farki")
        if f and f["fark"] is not None:
            lo, hi = f["guven_araligi"]
            print(f"{'':<26}Türkçe farkı (en − tr): {f['fark'] * 100:+.1f} puan  [{lo * 100:+.1f}, {hi * 100:+.1f}]")
        print()


# ---------------------------------------------------------------- komutlar

def model_bul(ad: str) -> dict:
    for m in json_oku(MODEL_YOLU)["modeller"]:
        if m["ad"] == ad:
            return m
    raise SystemExit(f"modeller.json içinde '{ad}' yok")


def komut_kontrol(_args) -> int:
    veri = json_oku(VERI_YOLU)
    hatalar = veri_kontrol(veri)
    for h in hatalar:
        print("HATA:", h)
    sayac: dict[str, int] = {}
    olgu_sayac: dict[str, int] = {}
    for o in veri["ogeler"]:
        for kid in o["sorular"]:
            tip = veri["kaliplar"][kid]["tip"]
            sayac[tip] = sayac.get(tip, 0) + 1
        for olgu in o["olgular"]:
            olgu_sayac[olgu] = olgu_sayac.get(olgu, 0) + 1
    print(f"{len(veri['ogeler'])} metin, {sum(sayac.values())} soru: "
          + ", ".join(f"{t} {n}" for t, n in sorted(sayac.items())))
    print("olgular: " + ", ".join(f"{o} {n}" for o, n in sorted(olgu_sayac.items(), key=lambda x: -x[1])))
    print("sha256:", dosya_ozeti(VERI_YOLU))
    return 1 if hatalar else 0


def komut_anahtar(_args) -> int:
    mevcut = ENV_YOLU.read_text(encoding="utf-8") if ENV_YOLU.exists() else ""
    tanimli = {s.split("=", 1)[0].strip() for s in mevcut.splitlines() if "=" in s}
    yeni = []
    for m in json_oku(MODEL_YOLU)["modeller"]:
        d = m.get("anahtar_degiskeni")
        if d and d not in tanimli:
            yeni.append(f"{d}={secrets.token_urlsafe(32)}")
            tanimli.add(d)
    if yeni:
        with ENV_YOLU.open("a", encoding="utf-8") as f:
            if mevcut and not mevcut.endswith("\n"):
                f.write("\n")
            f.write("\n".join(yeni) + "\n")
    print(f"{len(yeni)} yeni anahtar .env dosyasına yazıldı (değerler gösterilmez).")
    return 0


def komut_calistir(args) -> int:
    env_yukle()
    veri = json_oku(VERI_YOLU)
    hatalar = veri_kontrol(veri)
    if hatalar:
        print("Soru setinde hata var, önce 'python kiyas.py kontrol' çalıştırın.")
        return 1
    kosullar = [k.strip() for k in args.kosul.split(",") if k.strip()]
    for k in kosullar:
        if k not in KOSULLAR:
            raise SystemExit(f"bilinmeyen koşul: {k}")
    calistir(model_bul(args.model), veri, kosullar, HAM_KLASOR, args.sinir, args.zaman_asimi)
    return 0


def komut_ozet(_args) -> int:
    ozet = ozet_cikar(HAM_KLASOR, VERI_YOLU, json_oku(MODEL_YOLU)["modeller"])
    OZET_YOLU.parent.mkdir(parents=True, exist_ok=True)
    OZET_YOLU.write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    ozet_yazdir(ozet)
    print(f"yazıldı: {OZET_YOLU.relative_to(KOK)}")
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Türkçe karar testi")
    alt = ap.add_subparsers(dest="komut", required=True)
    alt.add_parser("kontrol", help="soru setini doğrula").set_defaults(f=komut_kontrol)
    alt.add_parser("anahtar", help=".env içine yerel sunucu anahtarları üret").set_defaults(f=komut_anahtar)
    c = alt.add_parser("calistir", help="bir modeli çalıştır")
    c.add_argument("--model", required=True)
    c.add_argument("--kosul", default="en,tr,karma")
    c.add_argument("--sinir", type=int, default=None, help="yalnızca ilk N metin")
    c.add_argument("--zaman-asimi", type=float, default=120.0)
    c.set_defaults(f=komut_calistir)
    alt.add_parser("ozet", help="sonuçları özetle").set_defaults(f=komut_ozet)
    args = ap.parse_args(argv)
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
