"use strict";
// Bütün metinler textContent ile basılır: model cevapları ve veri seti hiçbir zaman html olarak yorumlanmaz.

const V = JSON.parse(document.getElementById("veri").textContent);
const KOSULLAR = [
  { id: "tr", ad: "türkçe" },
  { id: "en", ad: "ingilizce" },
  { id: "karma", ad: "türkçe metin, ingilizce soru" },
];
const MODELLER = V.modeller.filter((m) => m.ad !== "sans");
const SANS = V.modeller.find((m) => m.ad === "sans");
const SVG_NS = "http://www.w3.org/2000/svg";

function el(etiket, ozellik = {}, ...cocuklar) {
  const e = document.createElement(etiket);
  for (const [k, v] of Object.entries(ozellik)) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of cocuklar.flat()) {
    if (c == null || c === false) continue;
    e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return e;
}

function ikon(yol) {
  const s = document.createElementNS(SVG_NS, "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(SVG_NS, "path");
  p.setAttribute("d", yol);
  s.append(p);
  return s;
}
const TIK = "M5 12.5l4.5 4.5L19 7.5";
const CARPI = "M6.5 6.5l11 11M17.5 6.5l-11 11";

const yuzde = (v) => (v == null ? "–" : "%" + Math.round(v * 100));
const puan = (v) => {
  if (v == null) return "–";
  const p = Math.round(v * 100);
  return (p > 0 ? "+" : p < 0 ? "−" : "") + Math.abs(p);
};
const sans = () => SANS?.kosullar?.tr?.dogruluk ?? null;

function bos(baslik, aciklama) {
  return el("div", { class: "empty" }, el("p", { class: "t-card" }, baslik), el("p", { class: "t-small" }, aciklama));
}

function picks(kok, secenekler, secili, degisince) {
  kok.replaceChildren(
    ...secenekler.map((s) =>
      el("button", {
        class: "pick", type: "button", "aria-pressed": s.id === secili ? "true" : "false",
        onclick: (ev) => {
          kok.querySelectorAll(".pick").forEach((b) => b.setAttribute("aria-pressed", String(b === ev.currentTarget)));
          degisince(s.id);
        },
      }, s.ad)),
  );
}

// ------------------------------------------------------------ üst kısım

function kunye() {
  const o = V.ozet;
  document.getElementById("kunye").textContent = `v${o.veri_surumu} · ${o.oge_sayisi} metin · ${o.soru_sayisi} soru`;
  document.getElementById("model-sayisi").textContent = `${MODELLER.length} model`;
}

function kapak() {
  const kok = document.getElementById("kapak");
  const farkli = MODELLER.filter((m) => m.turkce_farki?.fark != null);
  if (!farkli.length) {
    kok.append(
      el("p", { class: "t-label" }, "henüz sonuç yok"),
      el("p", { class: "t-title" }, "modeller çalıştırılınca burada görünecek"),
      el("p", { class: "t-small" }, sans() != null ? `şans modeli ${yuzde(sans())} doğru buluyor.` : ""),
    );
    return;
  }
  const enBuyuk = farkli.reduce((a, b) => (b.turkce_farki.fark > a.turkce_farki.fark ? b : a));
  const f = enBuyuk.turkce_farki.fark;
  const en = enBuyuk.kosullar.en?.dogruluk;
  const tr = enBuyuk.kosullar.tr?.dogruluk;
  kok.append(
    el("p", { class: "t-label" }, f > 0 ? "en büyük türkçe kaybı" : "türkçe farkı"),
    el("p", { class: "t-display" }, `${puan(-f)} puan`),
    el("p", { class: "t-small" }, `${enBuyuk.gorunen_ad}: ingilizcede ${yuzde(en)}, aynı soruların türkçesinde ${yuzde(tr)} doğru.`),
  );
}

// ------------------------------------------------------------ doğruluk

function ipucu(ad, k) {
  const [lo, hi] = k.guven_araligi || [];
  return `${ad}: ${yuzde(k.dogruluk)} (${k.dogru}/${k.n})\n%95 aralık ${yuzde(lo)}–${yuzde(hi)}`;
}

function cubuk(kosul, k) {
  const s = sans();
  const [lo, hi] = k.guven_araligi || [null, null];
  const iz = el("div", {
    class: "iz", tabindex: "0", role: "img", "data-ipucu": ipucu(kosul.ad, k),
    "aria-label": `${kosul.ad} ${yuzde(k.dogruluk)}, %95 aralık ${yuzde(lo)} ile ${yuzde(hi)} arası`,
  });
  iz.append(el("i", { class: "dolgu", style: `--v:${(k.dogruluk ?? 0) * 100}` }));
  if (lo != null) iz.append(el("i", { class: "aralik", style: `--lo:${lo * 100};--hi:${hi * 100}` }));
  if (s != null) iz.append(el("i", { class: "sans-cizgi", style: `--s:${s * 100}` }));
  return el("div", { class: `cubuk ${kosul.id}` }, iz, el("span", { class: "deger" }, yuzde(k.dogruluk)));
}

function grafik() {
  const sirali = [...MODELLER].sort((a, b) => (b.kosullar.tr?.dogruluk ?? -1) - (a.kosullar.tr?.dogruluk ?? -1));
  return sirali.map((m) => {
    const f = m.turkce_farki?.fark;
    return el("div", { class: "model-grup" },
      el("div", { class: "row" },
        el("p", { class: "t-card" }, m.gorunen_ad),
        f != null ? el("span", { class: "t-small" }, `türkçe farkı ${puan(-f)} puan`) : null),
      KOSULLAR.filter((k) => m.kosullar[k.id]).map((k) => cubuk(k, m.kosullar[k.id])));
  });
}

function tablo() {
  const satirlar = [...MODELLER, ...(SANS ? [SANS] : [])].map((m) =>
    el("tr", {},
      el("td", {}, m.gorunen_ad),
      KOSULLAR.map((k) => el("td", {}, yuzde(m.kosullar[k.id]?.dogruluk))),
      el("td", {}, m.turkce_farki ? puan(-m.turkce_farki.fark) : "–"),
      el("td", {}, m.kosullar.tr?.medyan_sure_ms != null ? `${Math.round(m.kosullar.tr.medyan_sure_ms)} ms` : "–")));
  return el("div", { class: "tablo-kutu" },
    el("table", { class: "sonuc" },
      el("thead", {}, el("tr", {}, el("th", {}, "model"), KOSULLAR.map((k) => el("th", {}, k.id === "karma" ? "karma" : k.ad)),
        el("th", {}, "fark"), el("th", {}, "süre"))),
      el("tbody", {}, satirlar)));
}

function dogruluk() {
  const kok = document.getElementById("dogruluk");
  const s = sans();
  const gosterge = document.getElementById("sans-gosterge");
  if (s != null) {
    gosterge.hidden = false;
    gosterge.querySelector("span").textContent = `şans (${yuzde(s)})`;
  }
  const ciz = (gorunum) => {
    if (!MODELLER.length) {
      kok.replaceChildren(bos("henüz model sonucu yok", "kiyas.py ile bir model çalıştırınca doğruluk burada görünür."));
      return;
    }
    kok.replaceChildren(...(gorunum === "tablo" ? [tablo()] : grafik()));
  };
  document.querySelectorAll("[data-gorunum]").forEach((b) =>
    b.addEventListener("click", () => {
      document.querySelectorAll("[data-gorunum]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      ciz(b.dataset.gorunum);
    }));
  ciz("grafik");
}

function yanKartlar() {
  const kazanc = document.getElementById("kazanc");
  const hiz = document.getElementById("hiz");
  if (!MODELLER.length) {
    kazanc.replaceChildren(el("p", { class: "t-small" }, "henüz sonuç yok."));
    hiz.replaceChildren(el("p", { class: "t-small" }, "henüz sonuç yok."));
    return;
  }
  kazanc.replaceChildren(...MODELLER.map((m) => {
    const g = m.ingilizce_soru_kazanci;
    return el("div", { class: "yan-satir" }, el("span", {}, m.gorunen_ad), el("b", {}, g ? `${puan(g.fark)} puan` : "–"));
  }));
  hiz.replaceChildren(...MODELLER.map((m) => {
    const ms = m.kosullar.tr?.medyan_sure_ms;
    return el("div", { class: "yan-satir" }, el("span", {}, m.gorunen_ad), el("b", {}, ms != null ? `${Math.round(ms)} ms` : "–"));
  }));
}

// ------------------------------------------------------------ olgular

function olgular() {
  const secici = document.getElementById("olgu-model");
  const liste = document.getElementById("olgu-listesi");
  const tumu = document.getElementById("olgu-tumu");
  if (!MODELLER.length) {
    liste.replaceChildren(bos("henüz model sonucu yok", "bir model çalışınca hangi türkçe olguda zorlandığı burada sıralanır."));
    return;
  }
  let secili = MODELLER[0].ad;
  let acik = false;
  const ciz = () => {
    const m = MODELLER.find((x) => x.ad === secili);
    const tr = m.kosullar.tr?.olgu || {};
    const en = m.kosullar.en?.olgu || {};
    const farklar = m.olgu_farki || {};
    // Az soruda fark gürültülü: güven aralığının temkinli ucuna göre sırala, eşitlikte farka göre.
    const alt = (o) => farklar[o]?.guven_araligi?.[0] ?? -Infinity;
    const sirali = Object.keys(tr).filter((o) => o !== "yalin")
      .sort((a, b) => alt(b) - alt(a) || (farklar[b]?.fark ?? 0) - (farklar[a]?.fark ?? 0));
    if (tr.yalin) sirali.push("yalin");
    const gorunen = acik ? sirali : sirali.slice(0, 6);
    liste.replaceChildren(...gorunen.map((o) => {
      const t = tr[o];
      const e = en[o];
      const f = farklar[o]?.fark;
      const ga = farklar[o]?.guven_araligi;
      const aralik = ga ? `\n%95 aralık: ${puan(-ga[1])} ile ${puan(-ga[0])} puan` : "";
      const iz = el("div", {
        class: "iz", tabindex: "0", role: "img",
        "data-ipucu": `türkçe ${yuzde(t.dogruluk)} (${t.dogru}/${t.n})\ningilizce ${yuzde(e?.dogruluk)}${aralik}`,
        "aria-label": `türkçe ${yuzde(t.dogruluk)}, ingilizce ${yuzde(e?.dogruluk)}${aralik.replace("\n", ", ")}`,
      }, el("i", { class: "dolgu", style: `--v:${t.dogruluk * 100}` }));
      if (e) iz.append(el("i", { class: "en-isaret", style: `--e:${e.dogruluk * 100}` }));
      return el("div", { class: "olgu" },
        el("div", { class: "ad" }, el("p", { class: "t-card" }, V.olgu_adlari[o] || o),
          el("p", { class: "t-small olgu-alt" }, `${t.n} soru`,
            t.n < 10 ? el("span", { class: "badge badge-warn" }, "az soru") : null)),
        el("p", { class: "fark", title: "türkçe farkı, puan" }, f != null ? puan(-f) : "–"),
        el("div", { class: "cubuk tr", style: "grid-template-columns: 1fr" }, iz));
    }));
    tumu.hidden = sirali.length <= 6;
    tumu.textContent = acik ? "daha az göster" : `tümünü gör (${sirali.length})`;
  };
  tumu.addEventListener("click", () => { acik = !acik; ciz(); });
  picks(secici, MODELLER.map((m) => ({ id: m.ad, ad: m.gorunen_ad })), secili, (id) => { secili = id; ciz(); });
  ciz();
}

// ------------------------------------------------------------ sorular

function sorular() {
  const liste = document.getElementById("soru-listesi");
  const tumu = document.getElementById("soru-tumu");
  let kosul = "tr";
  let suzgec = "yanlis";
  let acik = false;
  const adlar = Object.fromEntries(V.modeller.map((m) => [m.ad, m.gorunen_ad]));

  const ciz = () => {
    // Her metin bir kez görünür, süzgece uyan soruları altında sıralanır.
    const satirlar = [];
    for (const o of V.ogeler) {
      const uyan = [];
      for (const s of o.sorular) {
        const cevaplar = MODELLER.map((m) => [m.ad, s.cevap[m.ad]?.[kosul]]).filter(([, c]) => c);
        if (suzgec === "yanlis" && !cevaplar.some(([, c]) => !c.d)) continue;
        uyan.push({ s, cevaplar });
      }
      if (uyan.length) satirlar.push({ o, uyan });
    }
    const gorunen = acik ? satirlar : satirlar.slice(0, 6);
    if (!satirlar.length) {
      liste.replaceChildren(bos(
        MODELLER.length ? "bu koşulda yanlış cevap yok" : "henüz model sonucu yok",
        MODELLER.length ? "başka bir koşul seçin veya bütün soruları gösterin." : "bir model çalışınca her sorunun cevabı burada görünür."));
      tumu.hidden = true;
      return;
    }
    const dil = kosul === "en" ? "en" : "tr";
    liste.replaceChildren(...gorunen.map(({ o, uyan }) => el("div", { class: "soru" },
      el("p", { class: "metin keep-case", lang: dil }, o.metin[dil]),
      ...uyan.map(({ s, cevaplar }) => el("div", { class: "soru-satir" },
        el("div", { class: "alt" },
          el("span", { class: "t-small" }, s.talimat),
          el("span", { class: "t-small" }, "doğru cevap: ", el("b", {}, s.altin))),
        el("div", { class: "cevaplar" }, cevaplar.map(([ad, c]) => {
          if (c.h) return el("span", { class: "badge badge-warn" }, `${adlar[ad]}: cevap yok`);
          return el("span", { class: c.d ? "badge" : "badge badge-danger", "aria-label": `${adlar[ad]} ${c.d ? "doğru" : "yanlış"}: ${c.t ?? "geçersiz"}` },
            ikon(c.d ? TIK : CARPI), `${adlar[ad]}: ${c.t ?? "geçersiz"}`);
        })))))));
    tumu.hidden = satirlar.length <= 6;
    tumu.textContent = acik ? "daha az göster" : `tümünü gör (${satirlar.length} metin)`;
  };
  tumu.addEventListener("click", () => { acik = !acik; ciz(); });
  picks(document.getElementById("soru-kosul"), KOSULLAR, kosul, (id) => { kosul = id; ciz(); });
  picks(document.getElementById("soru-suzgec"), [{ id: "yanlis", ad: "en az bir model yanlış" }, { id: "tumu", ad: "bütün sorular" }],
    suzgec, (id) => { suzgec = id; ciz(); });
  ciz();
}

// ------------------------------------------------------------ yöntem

function yontem() {
  const o = V.ozet;
  const satir = (baslik, ...icerik) => el("div", { class: "yontem-satir" }, el("p", { class: "t-card" }, baslik), el("p", { class: "t-small" }, ...icerik));
  document.getElementById("yontem-listesi").replaceChildren(
    satir("aynı soru, iki dil",
      `${o.oge_sayisi} metnin ve ${o.soru_sayisi} sorunun birebir ingilizcesi var. türkçe farkı, aynı sorularda ingilizce doğruluktan türkçe doğruluğun çıkarılmasıyla bulunur; aralığı metin bazında bootstrap ile hesaplanır.`),
    satir("üç soru tipi", "evet/hayır, seçim ve puan. cevapsız ya da seçeneklerde olmayan cevap yanlış sayılır."),
    satir("modeller", "hepsi bu bilgisayarda, işlemcide ve yerel bir /v1/systemone sunucusu olarak çalıştı. şans modeli tekrarlanabilir rastgele cevap verir."),
    satir("benzer çalışma", "yalnız seçim soruları ve çoğu bulut modeliyle daha büyük bir türkçe test: ",
      el("a", { href: "https://huggingface.co/spaces/muratcanlaloglu/TurkishDecisionBenchmark", rel: "noopener noreferrer", target: "_blank" }, "turkishdecisionbenchmark")),
    satir("sürüm", el("span", { class: "keep-case" }, `veri v${o.veri_surumu} · sha256 ${o.veri_sha256.slice(0, 12)} · ${o.olusturma.slice(0, 10)}`)),
  );
}

// ------------------------------------------------------------ gezinme

function gezinme() {
  const baglantilar = [...document.querySelectorAll(".nav a")];
  const gozcu = new IntersectionObserver((girdiler) => {
    for (const g of girdiler) {
      if (!g.isIntersecting) continue;
      baglantilar.forEach((a) => a.toggleAttribute("aria-current", a.getAttribute("href") === `#${g.target.id}`));
      baglantilar.forEach((a) => { if (a.hasAttribute("aria-current")) a.setAttribute("aria-current", "page"); });
    }
  }, { rootMargin: "-40% 0px -55% 0px" });
  document.querySelectorAll("section.bolum").forEach((b) => gozcu.observe(b));
}

kunye();
kapak();
dogruluk();
yanKartlar();
olgular();
sorular();
yontem();
gezinme();
