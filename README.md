# Türkçe karar testi

Merak ettiğimiz için yaptığımız küçük bir deney: Jev tarzı açık kaynak karar modelleri (Von, Laya, Kev) Türkçede ne kadar başarı kaybediyor?

Sonuçları görmek için [sayfa/index.html](sayfa/index.html) dosyasını tarayıcıda açmak yeterli; veriler sayfanın içinde.

Bu modeller metin üretmez. Bir mesajı alır, türü belli bir cevap döndürür: **evet/hayır** (olasılıkla), **seçim** (verilen seçeneklerden biri) veya **puan** (sıralı bir seviye). Von ve Kev yalnız İngilizce eğitildi; Laya'nın 100'den fazla dil için çok dilli bir sürümü var. Bu test, aynı kararları Türkçe metinle verip veremediklerine bakar.

## İlk sonuçlar (v0.1, 2026-12-29)

88 soru, işlemcide (Intel Core Ultra 9 285H). Aralıklar %95.

| model | ingilizce | türkçe | türkçe metin, ingilizce soru | türkçe farkı | ortanca süre / metin |
|---|---|---|---|---|---|
| Kev · 0.8B | %93 | %72 | %74 | −22 puan [−31, −12] | 798 ms |
| Laya çok dilli · 322M | %69 | %61 | %57 | −8 puan [−20, +4] | 90 ms |
| Von 1.3 · 395M | %86 | %36 | %39 | −50 puan [−64, −37] | 396 ms |
| şans | %42 | %42 | %42 | 0 | 0 |

- Von Türkçede şansın altına düşüyor: seçeneklere neredeyse eşit olasılık veriyor.
- Kev yalnız İngilizce eğitildiği hâlde Türkçede en iyisi, ama kaybı belirgin.
- Laya'nın farkı küçük ve belirsiz (aralık sıfırı içeriyor), ama İngilizcede de en zayıfı.
- Soruyu İngilizce yazmak (metin Türkçe kalırken) hiçbir modelde anlamlı fark yaratmıyor.
- Olgu başına soru sayısı çoğunlukla 10'dan az; olgu farkları kesin değil. Veri seti büyüdükçe netleşir.

## Hangi dosya ne işe yarıyor

| dosya / klasör | ne işe yarıyor |
|---|---|
| [sayfa/index.html](sayfa/index.html) | sonuç sayfası |
| `sonuclar/ham/` | her modelin her soruya verdiği cevap, olasılığı ve süresi (model ve koşul başına bir dosya) |
| [sonuclar/ozet.json](sonuclar/ozet.json) | yukarıdaki tablonun ve sayfanın kullandığı özet sayılar |
| [veri/sorular.json](veri/sorular.json) | soru seti: metinler, soruların Türkçesi ve İngilizcesi, doğru cevaplar |
| [kiyas.py](kiyas.py) | testi çalıştıran ve sonuçları özetleyen betik |
| [sayfa.py](sayfa.py) | özet ve cevapları sonuç sayfasına yerleştiren betik |
| `testler/` | ölçen kodun doğru çalıştığını kontrol eden testler |
| `kurulum/` | model sunucularını açan betik ve kurulan paket sürümleri |
| [modeller.json](modeller.json) | hangi modelin hangi adreste çalıştığı |

**Neden ayrıca bir sonuç sayfası var?** Yukarıdaki tablo yalnız toplam doğruluğu gösteriyor. Sayfa, tablonun gösteremediği iki şeyi gösteriyor:

- **Olgu bazında kayıp:** her modelin hangi Türkçe olguda (deyim, ironi, olumsuzluk ekleri…) ne kadar kaybettiği.
- **Soru bazında cevaplar:** her soruda hangi modelin ne cevap verdiği ve doğru cevabın ne olduğu.

Üç model, üç koşul ve 88 soruyla yaklaşık 800 cevap var. Bunları `sonuclar/ham/` içindeki dosyalardan okumak zor; sayfa cevapları süzüp yan yana koyuyor. Sunucu gerekmez, dosyayı tarayıcıda açmak yeterli.

**`testler/` ne işe yarıyor?** Sonuçları görmek için gerekmez; ölçen kodun kendisini kontrol eder. Kodda bir hata olsa sonuçlar sessizce yanlış çıkabilirdi. Testlerin kontrol ettikleri:

- **Okuma:** sunucunun iki cevap biçimi de doğru okunuyor: tek bir `answers` listesi ya da türlere göre ayrılmış `choices`, `nouls` ve `scores`. Cevaptaki Türkçe etiketler doğru seçeneğe eşleniyor.
- **Puanlama:** geçersiz veya eksik cevap yanlış sayılıyor, şans modelinin Türkçe farkı sıfır çıkıyor.
- **Anahtar güvenliği:** anahtar şifresiz bağlantıda yalnız bu bilgisayardaki sunucuya, başka yerlere yalnız `https` ile gidiyor; yanlış anahtar reddediliyor, yönlendirmede anahtar başka adrese taşınmıyor.
- **Sayfa güvenliği:** sayfaya gömülen veri sayfanın kodunu bozamıyor.

`kiyas.py`'yi değiştirirsen ya da soru ekleyip sonuçları yeniden üretirsen önce `python -m unittest discover -s testler` çalıştır.

## Neyi farklı yapıyor

Türkçe için zaten bir test var: [TurkishDecisionBenchmark](https://huggingface.co/spaces/muratcanlaloglu/TurkishDecisionBenchmark). 442 vaka içeriyor ve 36 modeli karşılaştırıyor, bunların çoğu ücretli API modeli. Bu deney onunla yarışmıyor, başka bir şeye bakıyor:

| | TurkishDecisionBenchmark | Bu test |
|---|---|---|
| Soru tipleri | seçim | seçim, evet/hayır, puan |
| İngilizce eşi | yok | her metnin ve sorunun birebir İngilizcesi var |
| Ölçtüğü şey | Türkçe doğruluk | **Türkçe farkı**: aynı soruda İngilizceye göre ne kadar düşüyor |
| Modeller | çoğu bulut API'si | dizüstü bilgisayarda çalışan açık modeller |
| Ek koşul | - | Türkçe metin + İngilizce soru ("soruyu İngilizce yazmak işe yarıyor mu?") |

## Koşullar

| Koşul | Metin | Soru ve seçenekler |
|---|---|---|
| `en` | İngilizce | İngilizce |
| `tr` | Türkçe | Türkçe |
| `karma` | Türkçe | İngilizce |

`en − tr` farkı **Türkçe farkıdır**. Farkın güven aralığı metin bazında bootstrap ile hesaplanır, çünkü aynı metnin soruları birbirinden bağımsız değildir.

## Soru seti (v0.1)

65 metin ve 88 soru var: 41 seçim, 37 evet/hayır, 10 puan. Metinler 7 alandan geliyor: e-ticaret desteği, ürün ve restoran yorumu, akıllı ev komutu, moderasyon, ajan araç seçimi, iş e-postası ve sağlık randevusu. Her metin, ölçtüğü Türkçe olguyla etiketli:

olumsuzluk eki · Türkçe karaktersiz yazım · argo ve kısaltma · ironi · deyim · dolaylı ve kibar dil · koşul (-sa/-se) · çeldirici kelime · sayı, para ve tarih · aktarılan söz · fikir değiştirme · örtük istek · yalın cümle (kontrol)

Bazı metinler küçük farklarla cevabı tersine çevirir, örneğin "sorunum çözüldü" ile "sorunum çözülmedi". Bu metinler aynı `grup` altında toplanır ve **grup tutarlılığı** ölçülür.

Biçim: [veri/sorular.json](veri/sorular.json). Sorular `kaliplar` altında bir kez tanımlanır, her metin yalnızca altın cevabı verir.

## Ölçümler

- **Doğruluk**, %95 Wilson aralığıyla. Cevapsız veya geçersiz etiketli sorular yanlış sayılır.
- **Emin + yanlış**: olasılığı ≥ 0,90 olduğu hâlde yanlış verilen cevapların oranı.
- **Altın cevaba verilen ortalama olasılık** ve evet/hayır için **Brier skoru**.
- **Puan sapması**: puan sorularında tahmin edilen seviye ile doğru seviye arasındaki ortalama fark.
- **Medyan süre**: bir metnin bütün soruları için tek isteğin süresi.
- **Şans modeli**: tekrarlanabilir rastgele cevaplar veren bir taban çizgisi. Tohumu dile bağlı olmadığı için şans modelinin Türkçe farkı her zaman sıfırdır.

## Çalıştırma

Betik yalnızca Python standart kütüphanesini kullanır.

```powershell
python kiyas.py kontrol                 # soru setini doğrula
python kiyas.py calistir --model sans   # taban çizgisi
python kiyas.py ozet                    # sonuclar/ozet.json
python -m unittest discover -s testler  # testler
```

Gerçek modeller için her biri kendi sanal ortamında yerel bir `/v1/systemone` sunucusu olarak açılır (bkz. [modeller.json](modeller.json)).

**Kurulum** (Python 3.12/3.13 ve [uv](https://docs.astral.sh/uv/) gerekir). Kurulan sürümler `kurulum/*-gereksinimler.txt` içinde:

```powershell
uv venv ortamlar\von --python 3.12; uv pip install --python ortamlar\von\Scripts\python.exe -r kurulum\von-gereksinimler.txt
uv venv ortamlar\laya --python 3.12; uv pip install --python ortamlar\laya\Scripts\python.exe -r kurulum\laya-gereksinimler.txt
git clone --no-checkout https://github.com/jaredpalmer/kev.git kaynaklar\kev; git -C kaynaklar\kev sparse-checkout set --no-cone '/*' '!/runs/'; git -C kaynaklar\kev checkout d65de5ccbbee0e19db341bc7b1dcf2b8aca55784
cd kaynaklar\kev; uv sync --extra serve --frozen; cd ..\..
```

Model dosyaları (Hugging Face): `wfzyx/von`, `convaiinnovations/laya` (yalnız `multilingual/`), `jaredpalmer/kev-0.8b`, `Qwen/Qwen3.5-0.8B-Base`.

**Çalıştırma.** Her sunucu ayrı bir terminalde açılır, çevrimdışı modda ve yalnızca `127.0.0.1` üzerinde:

```powershell
python kiyas.py anahtar
powershell -ExecutionPolicy Bypass -File kurulum\baslat.ps1 -Model von     # 8101
powershell -ExecutionPolicy Bypass -File kurulum\baslat.ps1 -Model laya    # 8102
powershell -ExecutionPolicy Bypass -File kurulum\baslat.ps1 -Model kev     # 8103
```

```powershell
python kiyas.py calistir --model von
python kiyas.py calistir --model laya-cok-dilli
python kiyas.py calistir --model kev-0.8b
python kiyas.py ozet
python sayfa.py                          # sayfa/index.html
```

## Güvenlik

- Model sunucuları yalnızca `127.0.0.1` adresinde dinler ve her istekte `.env` dosyasındaki anahtarı ister. `.env` git'e girmez.
- Betik anahtarı yalnızca `127.0.0.1`, `localhost` veya bir `https` adresine gönderir. Yönlendirmeleri izlemez ve sistem proxy ayarını kullanmaz, böylece anahtar başka bir adrese gitmez. Bunu sınayan testler `testler/` klasöründe.
