// Builds docs/sunum/sunum.pptx (Phase 3, step 8): 16 slides with speaker notes (K1 / K2).
//
// Not a project dependency (spec decision #21): needs Node and pptxgenjs installed anywhere,
// plus the theme helper of the pptx skill (writes the colours into the deck's theme):
//   npm install pptxgenjs                      # in any folder, e.g. a scratch folder
//   set NODE_PATH=<that folder>\node_modules
//   set PPTX_THEME_HELPER=<path to apply_theme.js>
//   node docs/sunum/build_deck.js [output.pptx]   # default: docs/sunum/sunum.pptx
// Images come from docs/sunum/img/ (export_figures.py), the comparison chart's numbers from
// the algo_compare CSV. The deck can be edited in PowerPoint afterwards; rebuilding overwrites it.

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const IMG = (name) => path.join(HERE, "img", name);
const OUT = process.argv[2] ? path.resolve(process.argv[2]) : path.join(HERE, "sunum.pptx");
const CSV = path.join(HERE, "..", "experiments", "data", "2026-12-24-algoritma-karsilastirma.csv");

const THEME = {
  name: "Rota",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "191919", lt1: "FFFFFF", dk2: "13233F", lt2: "F1F4F8",
    accent1: "257DE0", // Q-learning, values (blue)
    accent2: "F47230", // SARSA, greedy path, the motif (orange)
    accent3: "0E3D7E", // high value (dark blue)
    accent4: "8C8C8C", // random agent (grey)
    accent5: "666666", // secondary ink
    accent6: "A3262A", // cliff ink
    hlink: "257DE0", folHlink: "1B64BE",
  },
};
const HEX = THEME.colors;

// Pixel sizes of the figures, for placing them without distortion.
const DIMS = {
  "algo-karsilastirma.png": [1950, 690], "deger-yayilmasi-15x15.gif": [750, 817],
  "deger-yayilmasi-15x15-son.png": [750, 817], "film-seridi-15x15.png": [2040, 1200],
  "harita-seti.png": [2250, 540], "labirent-15x15.png": [750, 765], "olcekleme.png": [1350, 750],
  "sarsa-cokus-politika.png": [1800, 990], "sarsa-cokus.png": [1650, 840],
  "ucurum-yollar.png": [1950, 480],
};

// --- data for the native comparison charts -------------------------------------------------------

function compareData() {
  const [head, ...lines] = fs.readFileSync(CSV, "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  const rows = lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
  const pick = (s, a) => rows.filter((r) => r.setting === s && r.algorithm === a);
  const optimal = (s, a) => Math.round(100 * pick(s, a).filter((r) => r.final_optimal === "True").length / pick(s, a).length);
  const success = (s, a) => Math.round(100 * pick(s, a).reduce((t, r) => t + Number(r.success_last), 0) / pick(s, a).length);
  return {
    optimal: ["q_learning", "sarsa"].map((a) => ({ a, values: ["maze-15", "maze-31"].map((s) => optimal(s, a)) })),
    success: ["random", "q_learning", "sarsa"].map((a) => ({ a, values: ["maze-15", "maze-31", "cliff"].map((s) => success(s, a)) })),
  };
}

// --- deck --------------------------------------------------------------------------------------------

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.title = "Haritayı bilmeyen bir ajan en kısa yolu öğrenebilir mi?";
pres.subject = "Tabular Q-learning ve SARSA ile grid rota planlama";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;
const M = 0.6; // side margin

const motifLine = (color) => ({ color, width: 2.5 });
const noFill = { color: "FFFFFF", transparency: 100 };

pres.defineSlideMaster({
  title: "BASLIK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M + 0.2, y: 1.35, w: 7.3, h: 2.7, fontSize: 40, bold: true, color: C.background1, align: "left", valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M + 0.2, y: 4.25, w: 7.3, h: 1.0, fontSize: 20, color: C.background2, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "ICERIK",
  background: { color: HEX.lt1 },
  objects: [
    { rect: { x: M, y: 0.56, w: 0.3, h: 0.3, fill: noFill, line: motifLine(HEX.accent2) } },
    { placeholder: { options: { name: "title", type: "title", x: M + 0.5, y: 0.33, w: W - 2 * M - 0.5, h: 0.76, fontSize: 32, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "Haritayı bilmeyen ajan · RL ile rota planlama", options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: HEX.accent5, align: "right" },
});
pres.defineSlideMaster({
  title: "KOYU",
  background: { color: HEX.dk2 },
  objects: [
    { rect: { x: M, y: 0.56, w: 0.3, h: 0.3, fill: noFill, line: motifLine(HEX.accent2) } },
    { placeholder: { options: { name: "title", type: "title", x: M + 0.5, y: 0.33, w: W - 2 * M - 0.5, h: 0.76, fontSize: 32, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: HEX.lt2, align: "right" },
});

// --- helpers -----------------------------------------------------------------------------------------

let objCount = 0;
const name = (kind) => `${kind}-${++objCount}`;

function img(slide, file, x, y, opts = {}) {
  const [pw, ph] = DIMS[file];
  const h = opts.h ?? (opts.w * ph) / pw;
  const w = opts.w ?? (opts.h * pw) / ph;
  slide.addImage({ path: IMG(file), x, y, w, h, altText: opts.alt, objectName: name("gorsel") });
  return { x, y, w, h };
}

function text(slide, value, opts) {
  slide.addText(value, { isTextBox: true, margin: 0, valign: "top", fontSize: 16, color: C.text1, objectName: name("metin"), ...opts });
}

// The motif: an orange-outlined square, the greedy path's mark in every figure and in the demo.
function motif(slide, x, y, s = 0.26, color = HEX.accent2) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w: s, h: s, fill: { ...noFill }, line: { color, width: 2.25 }, objectName: name("motif") });
}

// A row: motif + bold heading + explanation.
function row(slide, x, y, w, head, body, opts = {}) {
  motif(slide, x, y + 0.06);
  text(slide, head, { x: x + 0.45, y, w: w - 0.45, h: 0.38, fontSize: 18, bold: true, color: C.text2 });
  text(slide, body, { x: x + 0.45, y: y + 0.4, w: w - 0.45, h: opts.h ?? 0.75, fontSize: 15 });
}

// A card on a light tint: big figure + label.
function stat(slide, x, y, w, h, big, label, opts = {}) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: opts.fill ?? C.background2 }, line: { color: opts.fill ?? C.background2, width: 0.5 }, objectName: name("kart") });
  text(slide, big, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.8, fontSize: opts.bigSize ?? 36, bold: true, fontFace: THEME.headFontFace, color: opts.color ?? C.text2 });
  text(slide, label, { x: x + 0.25, y: y + 1.0, w: w - 0.5, h: h - 1.15, fontSize: 15, color: C.text1 });
}

function legend(slide, x, y, items) {
  let cx = x;
  for (const [label, color] of items) {
    slide.addShape(pres.shapes.RECTANGLE, { x: cx, y: y + 0.07, w: 0.22, h: 0.22, fill: { color }, line: { color, width: 0.5 }, objectName: name("lejant") });
    text(slide, label, { x: cx + 0.32, y, w: 1.9, h: 0.36, fontSize: 15, valign: "middle" });
    cx += 0.32 + label.length * 0.1 + 0.45;
  }
}

function caption(slide, value, x, y, w) {
  text(slide, value, { x, y, w, h: 0.32, fontSize: 12, color: C.accent5 });
}

// The learned values on a white card, right-aligned to the margin (title and closing slides).
function valueCard(slide) {
  const h = 4.4, pad = 0.15;
  const w = (h * DIMS["deger-yayilmasi-15x15-son.png"][0]) / DIMS["deger-yayilmasi-15x15-son.png"][1];
  const x = W - M - w - 2 * pad, y = 1.3;
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: w + 2 * pad, h: h + 2 * pad, rectRadius: 0.1, fill: { color: C.background1 }, line: { color: C.background1, width: 0.5 }, objectName: name("kart") });
  img(slide, "deger-yayilmasi-15x15-son.png", x + pad, y + pad, { h, alt: "15x15 labirentte öğrenilmiş değerler ve 60 adımlık en kısa yol" });
}

// The title-slide path: S, a few outlined cells, G.
function pathRow(slide, x, y) {
  const s = 0.34, gap = 0.12;
  for (let i = 0; i < 8; i++) {
    const cx = x + i * (s + gap);
    motif(slide, cx, y, s);
    if (i === 0 || i === 7) {
      text(slide, i === 0 ? "S" : "G", { x: cx, y, w: s, h: s, fontSize: 14, bold: true, color: C.background1, align: "center", valign: "middle" });
    }
  }
}

const SECTIONS = ["Problem ve veri", "Yöntem", "Demo ve sonuçlar", "Tartışma", "Kapanış"];
let section = null;
function slide(masterName, sectionTitle) {
  if (sectionTitle !== section) {
    pres.addSection({ title: sectionTitle });
    section = sectionTitle;
  }
  return pres.addSlide({ masterName, sectionTitle });
}

// --- slides ------------------------------------------------------------------------------------------

function build() {
  const data = compareData();

  // 1 · title
  let s = slide("BASLIK", SECTIONS[0]);
  s.addText("Haritayı bilmeyen bir ajan en kısa yolu öğrenebilir mi?", { placeholder: "title" });
  s.addText("Tabular Q-learning ve SARSA ile grid rota planlama\nMachine Learning dersi", { placeholder: "body" });
  pathRow(s, M + 0.2, 5.55);
  valueCard(s);
  s.addNotes("K1 · 0:00 (açılış, ~15 sn)\nKendimizi tanıtıp başlığı okuyoruz: haritayı bilmeyen bir ajan, sadece deneyerek, en kısa yolu öğrenebilir mi? Sağdaki resim cevabın bir ön izlemesi: ajanın öğrendiği değerler ve bulduğu yol.");

  // 2 · problem
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Problem: S'den G'ye en kısa yol, harita bilinmeden", { placeholder: "title" });
  row(s, M, 1.45, 6.4, "Ajan haritayı görmüyor", "Duvarların ve G'nin yerini ancak deneyerek öğreniyor. Her adımda dört hamle: yukarı, sağ, aşağı, sol.");
  row(s, M, 2.85, 6.4, "BFS rakip değil, hakem", "Harita bilinirse BFS en kısa yolu kesin bulur (Moore, 1959). Ajanın öğrendiği yolu onunla karşılaştırıyoruz.");
  row(s, M, 4.25, 6.4, "Neden önemli?", "Modeli bilinmeyen rota problemleri: bilinmeyen ortamda gezinen robotlar, oyun ajanları, ağlarda paket yönlendirme (Q-routing; Boyan ve Littman, 1994).", { h: 1.1 });
  const maze = img(s, "labirent-15x15.png", 7.55, 1.3, { h: 5.25, alt: "Demo labirenti: 15x15, S sol üstte, G sağ altta" });
  caption(s, "Demo labirenti #1 · 15×15 · BFS: 60 adım", maze.x, maze.y + maze.h + 0.08, maze.w);
  s.addNotes("K1 · 0:00–1:00\nElimizde bir labirent var: S'den G'ye en kısa yolu arıyoruz. Haritayı bilseydik bu kolay olurdu, BFS bunu milisaniyede çözer. Ama ajanımız haritayı görmüyor. Sadece bir hamle yapıyor ve karşılığında bir sayı alıyor.\nBu, modeli bilinmeyen her rota probleminin küçük bir modeli: robotlar, oyun ajanları, ağ yönlendirme. BFS bizim için rakip değil, hakem: ajanın bulduğu yolu kesin doğru cevapla karşılaştırıyoruz.");

  // 3 · reward
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Ajana amacı yalnızca ödülle söylüyoruz", { placeholder: "title" });
  const cw = (W - 2 * M - 3 * 0.3) / 4;
  [["+1", "hedefe varış"], ["−0.01", "her adım"], ["−0.1", "duvara çarpma (yerinde kalır)"], ["−1", "uçuruma düşme (S'ye döner)"]]
    .forEach(([big, label], i) => stat(s, M + i * (cw + 0.3), 1.45, cw, 1.75, big, label, { bigSize: 40, color: i === 0 ? C.accent3 : C.text2 }));
  text(s, "k adımlık bir yolun getirisi", { x: M, y: 3.6, w: 6, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  text(s, "G(k) = 2·γ^(k−1) − 1     (γ = 0.99)", { x: M, y: 4.05, w: 6.4, h: 0.6, fontSize: 26, fontFace: THEME.headFontFace, color: C.text1 });
  text(s, "k büyüdükçe kesin olarak azalır: getiriyi en büyütmek = en kısa yolu bulmak.", { x: M, y: 4.8, w: 6.2, h: 0.75, fontSize: 16 });
  text(s, "Durum: hücre · Aksiyon: 4 hamle · Geçiş: deterministik · Episode: G'de ya da 4·H·W adımda biter", { x: M, y: 5.75, w: 6.2, h: 0.7, fontSize: 14, color: C.accent5 });
  [["60 adım", "+0.11"], ["116 adım", "−0.37"], ["hiç varamamak", "≈ −1"]].forEach(([k, v], i) => {
    const y = 3.65 + i * 0.95;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.4, y, w: 5.33, h: 0.78, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
    text(s, k, { x: 7.65, y, w: 2.6, h: 0.78, fontSize: 18, valign: "middle" });
    text(s, v, { x: 10.3, y, w: 2.2, h: 0.78, fontSize: 24, bold: true, fontFace: THEME.headFontFace, align: "right", valign: "middle", color: i === 2 ? C.accent2 : C.text2 });
  });
  s.addNotes("K1 · 1:00–2:00\nAjana ne istediğimizi söylemenin tek yolu ödül: hedefe varınca +1, her adımda küçük bir ceza, duvara çarpınca daha büyük bir ceza. Bu ödülle k adımlık bir yolun değeri 2·γ^(k−1) − 1 çıkıyor ve yol uzadıkça kesin olarak azalıyor. Yani en çok ödülü toplamak, en kısa yolu bulmakla aynı şey.\nSağdaki üç sayıyı aklınızda tutun: 116 adımlık bir yolun değeri bile hiç varamamaktan (≈ −1) daha iyi, ama fark yol uzadıkça küçülüyor. Sonuçlarda bu önemli olacak.");

  // 4 · data set
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Veri seti: ortamlar ve ajanın kendi deneyimi", { placeholder: "title" });
  img(s, "harita-seti.png", M, 1.3, { w: W - 2 * M, alt: "Projedeki beş harita: 4x4, 8x8, 15x15 ve 31x31 labirent, 4x12 uçurum" });
  const sw = (W - 2 * M - 2 * 0.3) / 3;
  stat(s, M, 4.3, sw, 1.95, "6 harita", "elle yazılan, üretilen ve uçurum (Sutton ve Barto, Örnek 6.6); seed ile sınırsız labirent");
  stat(s, M + sw + 0.3, 4.3, sw, 1.95, "~1 M", "(s, a, r, s′) geçişi: tek bir 31×31 eğitiminin topladığı veri");
  stat(s, M + 2 * (sw + 0.3), 4.3, sw, 1.95, "664 M", "geçiş: iki büyük deneyde, 420 eğitim run'ı");
  caption(s, "Supervised'dan fark: etiket yok ve veriyi ajanın kendi politikası topluyor. Politika kötüleşirse veri de kötüleşir.", M, 6.45, W - 2 * M);
  s.addNotes("K1 · 2:00–3:00\nRL'de hazır bir veri tablosu yok. Verinin iki katmanı var. Birincisi ortamlar: elle yazdığımız küçük haritalar, seed'den ürettiğimiz labirentler ve Sutton ile Barto'nun kitabındaki uçurum haritası. Aynı seed her zaman aynı labirenti veriyor.\nİkincisi deneyim: ajan her adımda 'şuradaydım, şunu yaptım, şunu aldım, buraya vardım' diye bir kayıt topluyor. 31×31 labirentte bir eğitim yaklaşık bir milyon kayıt topluyor.\nÖnemli fark: bu veriyi ajan kendi kararlarıyla topluyor. İyi oynadıkça daha iyi veri topluyor, kötü oynarsa veri de kötüleşiyor. Bunun sonucunu birazdan göreceğiz.");

  // 5 · preprocessing
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Ön işleme: supervised kavramlarının RL karşılığı", { placeholder: "title" });
  const head = (t) => ({ text: t, options: { bold: true, color: C.text2, fill: { color: HEX.lt2 } } });
  const hl = { fill: { color: "FDEBE0" } };
  const rows = [
    [head("Kavram"), head("Bizde"), head("Tabular Q'da etkisi")],
    ["Hatalı veri", "parse_map bozuk haritayı reddeder (G'ye yol yoksa da)", "Boşa eğitim yapılmaz"],
    ["Kodlama", "Durum = r·W + c (tek bir sayı)", "Sadece tablonun satır numarası"],
    [{ text: "Ölçekleme", options: { bold: true, ...hl } }, { text: "Ödüller baştan [−1, +1] aralığında tasarlandı", options: hl }, { text: "Etkisiz: ödül × c → bütün Q × c, en iyi hamle aynı", options: hl }],
    ["Özellik seçimi", "Durum = konum (hedef sabit)", "Durum sayısı H·W'de kalır"],
    ["Veri toplama planı", "ε takvimi: 1.0 → 0.05, eğitimin %70'inde", "En etkili karar: episode sayısını belirliyor"],
  ];
  s.addTable(rows, { x: M, y: 1.4, w: W - 2 * M, colW: [2.4, 5.0, W - 2 * M - 7.4], fontSize: 16, color: HEX.dk1, rowH: 0.62, valign: "middle", margin: [0.06, 0.15, 0.06, 0.15], border: { type: "solid", pt: 1, color: "E7E7E7" }, objectName: name("tablo") });
  row(s, M, 5.55, W - 2 * M, "DQN'de durum farklı", "Q-table yerine bir sinir ağı olsaydı kodlama (ağın girdisi) ve ödül ölçeği (gradyan büyüklüğü) kritik olurdu.", { h: 0.5 });
  s.addNotes("K1 · 3:00–4:00\nÖn işlemenin her adımının bizde bir karşılığı var, ama bazıları supervised'dakinden farklı çalışıyor. Hatalı veri: bozuk haritayı, örneğin G'ye yolu olmayanı, eğitimden önce reddediyoruz. Kodlama: her hücre tek bir numara.\nÖlçekleme konusunda dürüst olalım: ödüllerimiz zaten −1 ile +1 arasında tasarlandı. Bu yöntemde ölçeklemenin bir etkisi de olmazdı: bütün ödülleri 10 ile çarpsak bütün Q değerleri 10 katına çıkar ama en iyi hamle değişmez. Sinir ağıyla çalışan DQN'de ise bu kritik olurdu.\nBizde en çok etkisi olan karar ε takvimi, yani ajanın ne kadar süre rastgele keşif yapacağı.\n(Soru gelirse: ölçek değişmezliğinin gerekçesi rapor §3'te.)");

  // 6 · value wave
  s = slide("ICERIK", SECTIONS[1]);
  s.addText("Değer G'den S'ye yayılır, yol bir anda bulunur", { placeholder: "title" });
  const gif = img(s, "deger-yayilmasi-15x15.gif", M, 1.3, { h: 5.25, alt: "Animasyon: 15x15 labirentte değerlerin G'den S'ye yayılması" });
  caption(s, "15×15 · 800 episode · koyu = yüksek değer · turuncu = greedy yol", gif.x, gif.y + gif.h + 0.08, gif.w + 1);
  const rx = 6.2, rw = W - M - rx;
  row(s, rx, 1.45, rw, "Q-table", "Her (hücre, hamle) için bir tahmin: buradan bu hamleyle ne kazanırım? Başta hepsi 0.");
  row(s, rx, 2.7, rw, "Her adımda düzeltme", "Tahmin, alınan ödül ve bir sonraki hücrenin değeriyle güncellenir.", { h: 0.45 });
  row(s, rx, 3.65, rw, "Değer dalgası", "G'nin +1'i komşudan komşuya geri taşınır. Dalga S'ye ulaşınca en kısa yol ortaya çıkar: 45 demo run'ının 45'inde ilk bulunan yol zaten en kısasıydı.", { h: 1.1 });
  row(s, rx, 4.9, rw, "ε-greedy (ε: 1.0 → 0.05)", "ε olasılıkla rastgele hamle (keşif), yoksa en iyi bilinen hamle.", { h: 0.45 });
  s.addNotes("K1 · 4:00–5:00\nAjanımız her hücre ve her hamle için bir sayı tutuyor: 'buradan bu hamleyi yaparsam ne kazanırım'. Başta hepsi sıfır. Ajan G'yi ilk bulduğunda G'nin hemen yanındaki hücre değer kazanıyor, sonra onun yanındaki... Değer G'den S'ye doğru dalga gibi yayılıyor; animasyonda koyu mavi bu değer.\nDalga S'ye ulaştığı anda en kısa yol ortaya çıkıyor. Ajan uzun bir yol bulup onu kısaltmıyor: ölçtüğümüz 45 demo eğitiminin hepsinde ilk bulduğu yol zaten en kısasıydı.\n(Animasyon slayt gösterisinde oynar. Demo bozulursa yedek bu slayt.)");

  // 7 · two methods
  s = slide("ICERIK", SECTIONS[1]);
  s.addText("İki yöntem, tek fark: geleceği nasıl değerlendirdiği", { placeholder: "title" });
  const kw = (W - 2 * M - 0.4) / 2;
  [
    ["Q-learning", "off-policy", HEX.accent1, "hedef = r + γ · max Q(s′, ·)", "“Bundan sonra hep en iyi hamleyi yapsaydım?”", "Keşfi değerine katmaz: en iyi oynasaydı ne olacağını öğrenir (Watkins, 1989)."],
    ["SARSA", "on-policy", HEX.accent2, "hedef = r + γ · Q(s′, a′)", "“Rastgele hamlelerim dahil, nasıl oynuyorsam?”", "a′ gerçekten yapılacak hamle. Keşfin bedelini değerine katar (Rummery ve Niranjan, 1994)."],
  ].forEach(([title, kind, color, formula, quote, body], i) => {
    const x = M + i * (kw + 0.4);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.45, w: kw, h: 3.45, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
    s.addShape(pres.shapes.RECTANGLE, { x: x + 0.35, y: 1.78, w: 0.3, h: 0.3, fill: { color }, line: { color, width: 0.5 }, objectName: name("lejant") });
    text(s, [{ text: title, options: { bold: true, color: C.text2 } }, { text: `  ${kind}`, options: { color: C.accent5, fontSize: 18 } }], { x: x + 0.8, y: 1.7, w: kw - 1.1, h: 0.5, fontSize: 26, fontFace: THEME.headFontFace });
    text(s, formula, { x: x + 0.35, y: 2.45, w: kw - 0.7, h: 0.55, fontSize: 22, fontFace: THEME.headFontFace });
    text(s, quote, { x: x + 0.35, y: 3.15, w: kw - 0.7, h: 0.75, fontSize: 18, italic: true, color: C.text2 });
    text(s, body, { x: x + 0.35, y: 3.9, w: kw - 0.7, h: 0.8, fontSize: 15 });
  });
  row(s, M, 5.3, W - 2 * M, "Referanslar (model değil)", "Rastgele ajan = alt sınır (ε = 1, öğrenmez) · BFS = üst sınır (haritayı bilir) · Her ayar 20 run · α = 0.1, γ = 0.99", { h: 0.5 });
  s.addNotes("K1 · 5:00–6:00\nİki yöntem kullandık ve aralarında tek bir fark var: bir sonraki hücrenin değerini nasıl hesapladıkları. Q-learning 'bundan sonra hep en iyi hamleyi yapsaydım ne olurdu' diye öğreniyor. SARSA ise 'nasıl oynuyorsam', yani rastgele denemelerim dahil, öyle öğreniyor.\nKarşılaştırmaya iki referans ekledik, ama bunlar model değil: hiç öğrenmeyen rastgele ajan alt sınır, haritayı bilen BFS üst sınır. Bu küçük farkın sonuçlarda ne kadar büyük bir fark yarattığını birazdan göreceğiz.\n→ Sözü K2'ye bırakıyorum: canlı demo.");

  // 8 · live demo
  s = slide("KOYU", SECTIONS[2]);
  s.addText("Canlı demo", { placeholder: "title" });
  const dw = (W - 2 * M - 2 * 0.35) / 3;
  [
    ["1", "Ortam oluştur", "Boyut ve döngü seçilir, rastgele bir labirent üretilir. Ekranda labirent numarası ve BFS uzunluğu."],
    ["2", "En kısa rotayı bul", "Ajan bellekte eğitilir: 15×15\u00A0≈\u00A01\u00A0sn, 31×31\u00A0≈\u00A08\u00A0sn. Diske hiçbir şey yazılmaz."],
    ["3", "Oynat", "Değer yayılması animasyonu, öğrenmenin evreleri ve sonuç: Ajan X adım · BFS Y adım."],
  ].forEach(([n, title, body], i) => {
    const x = M + i * (dw + 0.35);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: dw, h: 3.6, rectRadius: 0.08, fill: { color: "1E3456" }, line: { color: "1E3456", width: 0.5 }, objectName: name("kart") });
    motif(s, x + 0.35, 1.95, 0.5);
    text(s, n, { x: x + 0.35, y: 1.95, w: 0.5, h: 0.5, fontSize: 22, bold: true, align: "center", valign: "middle", color: C.background1 });
    text(s, title, { x: x + 0.35, y: 2.7, w: dw - 0.7, h: 0.5, fontSize: 24, bold: true, fontFace: THEME.headFontFace, color: C.background1 });
    text(s, body, { x: x + 0.35, y: 3.35, w: dw - 0.7, h: 1.6, fontSize: 17, color: C.background2 });
  });
  text(s, "Demo sayfası, komut satırı ve deneyler aynı eğitim kodunu kullanıyor.", { x: M, y: 5.65, w: W - 2 * M, h: 0.45, fontSize: 18, italic: true, color: C.background2 });
  s.addNotes("K2 · 6:00–9:00 (canlı demo)\nHazırlık: streamlit run dashboard/app.py → kenardaki » menüsünden 🎬 Demo. Tarayıcı tam ekran (F11). Projektör 768 px yüksekliğindeyse yakınlaştırma %80–90.\n1) 15×15, Az döngü, Labirent #1 → 'En kısa rotayı bul' (~1 sn) → Oynat → film şeridi.\nAnlatım: 'Rastgele bir labirent oluşturuyorum ve ajanı eğitiyorum. Bir saniye sürdü: 800 deneme, yaklaşık yüz bin adım. Oynatıyorum: başta ajan kayıp, gri hücreler hiç ziyaret edilmemiş. Mavi değer G'den yayılıyor... ve burada ilk kez G'ye ulaşıyor. Dikkat edin: ilk bulduğu yol zaten en kısa yol. Sonuç: ajan 60 adım, BFS 60 adım.'\n2) 31×31, Tek yol → eğit (~8 sn). Beklerken: 'Şu anda yaklaşık bir milyon adım atıyor.'\nYEDEK: demo açılmazsa 6. slayttaki animasyon ve sonraki slayttaki film şeridi.");

  // 9 · film strip
  s = slide("ICERIK", SECTIONS[2]);
  s.addText("Ne gördük: öğrenmenin evreleri", { placeholder: "title" });
  const fw = 5.55 * 2040 / 1200;
  img(s, "film-seridi-15x15.png", (W - fw) / 2, 1.3, { h: 5.55, alt: "Film şeridi: kayıp, değer yayılıyor, ilk varış, bozuldu, kalıcı optimal, son" });
  s.addNotes("K2 · 9:00–9:30\nDemoda gördüğümüzün özeti. Başta kayıp. Değer G'den yayılıyor, ama yol henüz S'ye ulaşmıyor. Episode 361'de ilk kez varıyor ve ilk yol zaten 60 adım, en kısa yol. Ama hâlâ çok rastgele hamle yaptığı için 381'de yol bir kez bozuluyor. 421'den sonra kalıcı.\n(Demo çalışmadıysa bu slayt demonun yerini tutar.)");

  // 10 · comparison (native charts)
  s = slide("ICERIK", SECTIONS[2]);
  s.addText("20 run'da: Q-learning hep en kısa yolu buluyor", { placeholder: "title" });
  legend(s, M, 1.3, [["Rastgele ajan", HEX.accent4], ["Q-learning", HEX.accent1], ["SARSA", HEX.accent2]]);
  const chartBase = () => ({
    barDir: "col", barGrouping: "clustered", barGapWidthPct: 70,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 14, dataLabelColor: HEX.dk1, dataLabelFormatCode: "0", dataLabelFontFace: "+mn-lt",
    valAxisMinVal: 0, valAxisMaxVal: 110, valAxisMajorUnit: 25, valAxisLabelFontSize: 12, valAxisLabelColor: HEX.accent5, valAxisLabelFontFace: "+mn-lt", valAxisLineShow: false,
    catAxisLabelFontSize: 15, catAxisLabelColor: HEX.dk1, catAxisLabelFontFace: "+mn-lt", catAxisLineShow: true,
    valGridLine: { color: "E7E7E7", size: 1 }, catGridLine: { style: "none" },
    showLegend: false, showTitle: true, titleFontSize: 16, titleColor: HEX.dk1, titleFontFace: "+mn-lt", titleAlign: "left",
  });
  const label = { q_learning: "Q-learning", sarsa: "SARSA", random: "Rastgele ajan" };
  const color = { q_learning: HEX.accent1, sarsa: HEX.accent2, random: HEX.accent4 };
  s.addChart(pres.charts.BAR, data.optimal.map(({ a, values }) => ({ name: label[a], labels: ["15×15", "31×31"], values })),
    { ...chartBase(), x: M, y: 1.8, w: 4.9, h: 4.55, title: "Eğitim sonunda greedy yol = BFS (% run)", chartColors: data.optimal.map(({ a }) => color[a]), objectName: name("grafik") });
  s.addChart(pres.charts.BAR, data.success.map(({ a, values }) => ({ name: label[a], labels: ["15×15", "31×31", "Uçurum"], values })),
    { ...chartBase(), x: M + 5.2, y: 1.8, w: W - 2 * M - 5.2, h: 4.55, title: "Son 100 episode'da hedefe varma (%, keşif dahil)", chartColors: data.success.map(({ a }) => color[a]), objectName: name("grafik") });
  caption(s, "Doğruluk = eğitimden sonra ε = 0 ile oynanan yol BFS'e eşit mi · rastgele ajanın politikası yok · 5 labirent × 4 seed (uçurumda 20 seed)", M, 6.5, W - 2 * M);
  s.addNotes("K2 · 9:30–10:15\nBu tek bir eğitimdi. Karşılaştırmada her yöntemi 20 kez çalıştırdık: 5 farklı labirent × 4 seed.\nBaşarıyı nasıl ölçtük: eğitimden sonra ajanı rastgelelik olmadan oynatıyoruz ve yolu BFS ile karşılaştırıyoruz. Doğru cevabı kesin bildiğimiz için bu bir doğruluk ölçüsü. Ayrıca eğitim sırasında ajanın ne sıklıkla hedefe vardığını da ölçtük (sağdaki grafik).\nRastgele ajan 31×31'de hedefe neredeyse hiç varamıyor; Q-learning'den 8 kat fazla veri toplamasına rağmen. Q-learning 20'nin 20'sinde en kısa yolu buluyor. SARSA'da ise bir sürpriz var: 31×31'de 60 ve 65.");

  // 11 · main finding
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Ana bulgu: SARSA uzun labirentte çöküyor", { placeholder: "title" });
  img(s, "sarsa-cokus.png", M, 1.35, { w: 8.3, alt: "Grafik: 31x31 labirentte SARSA'nın başarı oranı eğitimin ortasında %97'den %0'a düşüyor, Q-learning %100'de kalıyor" });
  stat(s, 9.25, 1.45, W - M - 9.25, 1.65, "7 / 20", "31×31 run'ında SARSA çöküyor: greedy yol G'ye varamıyor");
  stat(s, 9.25, 3.3, W - M - 9.25, 1.65, "20 / 20", "31×31 run'ında Q-learning en kısa yolu buluyor");
  text(s, "Tahminimiz “labirentte Q-learning ≈ SARSA” idi. Yanlış çıktı.", { x: 9.25, y: 5.2, w: W - M - 9.25, h: 0.9, fontSize: 16, italic: true, color: C.text2 });
  s.addNotes("K2 · 10:15–11:00\nSürprize gelelim. Labirentte Q-learning ile SARSA'nın aynı sonucu vereceğini tahmin etmiştik, çünkü keşif oranı sonda çok küçülüyor. Yanılmışız.\nBu grafikte 31×31 bir labirentte iki yöntemin eğitimi var. İkisi de başta öğreniyor. SARSA yüzde 97'ye kadar çıkıyor, sonra 600. episode civarında birden çöküyor ve bir daha toparlanmıyor. Bu tek bir örnek değil: 20 run'ın 7'sinde oluyor. Aynı labirentlerde Q-learning hep başarılı.");

  // 12 · why
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Neden? SARSA uzaktaki hedefi göremiyor", { placeholder: "title" });
  img(s, "sarsa-cokus-politika.png", M, 1.3, { w: 7.0, alt: "Aynı labirentte iki politika: Q-learning 132 adımda G'ye varıyor, SARSA S'nin yakınında iki hücre arasında dönüyor" });
  const tx = 7.95, tw = W - M - tx;
  row(s, tx, 1.4, tw, "Hiç varamamak ≈ −1", "γ = 0.99 ile. Uzun bir yol da −1'e yaklaşır.", { h: 0.45 });
  row(s, tx, 2.4, tw, "Q-learning en iyi yolu değerlendirir", "~130 adım → ≈ −0.47: döngüden açıkça iyi.", { h: 0.45 });
  row(s, tx, 3.4, tw, "SARSA keşifli yolu değerlendirir", "ε ≈ 0.3 iken rastgele yürüyüş yüzlerce adım sürer → değer ≈ −1, hedef görünmez.", { h: 0.75 });
  row(s, tx, 4.7, tw, "Döngüye girince veri kesilir", "G'ye bir daha ulaşamıyor, değerler düzelmiyor.", { h: 0.45 });
  const th = (t) => ({ text: t, options: { bold: true, color: C.text2, fill: { color: HEX.lt2 } } });
  s.addTable([
    [th("Test: çöküşlü 2 labirent × 4 seed"), th("SARSA"), th("Q-learning")],
    ["Temel (γ = 0.99)", "1 / 8", "8 / 8"],
    [{ text: "γ = 0.999: ufuk 10 kat uzun", options: { bold: true } }, { text: "8 / 8", options: { bold: true } }, "8 / 8"],
    [{ text: "ε daha erken düşüyor", options: { bold: true } }, { text: "8 / 8", options: { bold: true } }, "8 / 8"],
  ], { x: M, y: 5.3, w: 7.0, colW: [3.8, 1.6, 1.6], fontSize: 14, color: HEX.dk1, rowH: 0.36, valign: "middle", margin: [0.03, 0.12, 0.03, 0.12], border: { type: "solid", pt: 1, color: "E7E7E7" }, objectName: name("tablo") });
  s.addNotes("K2 · 11:00–12:00\nSoldaki resimde sonucu görüyorsunuz: Q-learning hedefe gidiyor, SARSA başlangıcın hemen yanında iki hücre arasında gidip geliyor. SARSA'nın değerlerinin ne kadar soluk olduğuna dikkat edin.\nNeden? Üçüncü slayttaki sayıları hatırlayın: hiç varamamak yaklaşık −1, uzun bir yol da −1'e yaklaşıyor. SARSA 'nasıl oynuyorsam' onu öğreniyor. Ajan hâlâ çok rastgele hamle yaparken, uzun labirentte o rastgele yürüyüş yüzlerce adım sürüyor. Bu kadar uzaktaki bir ödülün değeri neredeyse sıfıra iniyor ve ajan hedefi görmez hale geliyor. Bir döngüye girince de hedeften bir daha veri gelmiyor.\nBu açıklamayı test ettik: ajanın daha uzağı görmesini sağlayınca (γ = 0.999) ya da rastgeleliği daha erken azaltınca, çöküşün görüldüğü iki labirentte 8 run'ın 8'i de başarılı oldu (temel ayarla 1'i).");

  // 13 · cliff
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Aynı özellik, ters sonuç: uçurumda SARSA kazanıyor", { placeholder: "title" });
  img(s, "ucurum-yollar.png", M, 1.3, { w: W - 2 * M, alt: "Uçurum haritası: Q-learning kenardan 13 adım, SARSA bir sıra içeriden 15 adım" });
  const uw = (W - 2 * M - 2 * 0.3) / 3;
  stat(s, M, 4.5, uw, 1.6, "0.066 / 0.352", "düşme / episode (SARSA / Q): 5 kat az", { bigSize: 30 });
  stat(s, M + uw + 0.3, 4.5, uw, 1.6, "15 / 13 adım", "SARSA bir sıra içeriden gidiyor", { bigSize: 30 });
  stat(s, M + 2 * (uw + 0.3), 4.5, uw, 1.6, "0.744 / 0.473", "ort. return, tüm eğitim (SARSA / Q)", { bigSize: 30 });
  text(s, "On-policy keşfettiği gibi değerlendirir; off-policy en iyi oynasaydı ne olacağını değerlendirir.", { x: M, y: 6.3, w: W - 2 * M, h: 0.5, fontSize: 18, italic: true, color: C.text2 });
  s.addNotes("K2 · 12:00–12:45\nİlginç olan şu: aynı özellik uçurumda SARSA'yı kazandırıyor. Uçuruma düşmek −1 ceza ve başa dönüş. SARSA rastgele bir adımın onu uçuruma düşürebileceğini hesaba katıyor ve bir sıra içeriden gidiyor: 2 adım uzun ama eğitimde 5 kat daha az düşüyor. Q-learning 'en iyi oynarsam kenar en kısası' diye doğru bir sonuca varıyor, ama eğitimde o kenarda yürürken düşüyor.\nTek cümle: on-policy keşfettiği gibi değerlendirir, off-policy en iyi oynasaydı ne olacağını.");

  // 14 · which is better
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Hangi model daha iyi? Ölçüte bağlı", { placeholder: "title" });
  [
    ["Eğitimden sonra en kısa yolu bilmek", "bizim amacımız", "Q-learning", HEX.accent1, "40 / 40 labirent run'ında optimal"],
    ["Eğitim sırasında az hata yapmak", "gerçek robot, uçurum", "SARSA", HEX.accent2, "uçurumda 5 kat daha az düşme"],
    ["Uzun yollu ortamda güvenilirlik", "büyük labirent", "Q-learning", HEX.accent1, "SARSA 31×31'de 7 / 20 run'da çöktü"],
  ].forEach(([goal, sub, winner, color, why], i) => {
    const y = 1.5 + i * 1.3;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y, w: W - 2 * M, h: 1.1, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
    text(s, goal, { x: M + 0.35, y: y + 0.17, w: 5.2, h: 0.45, fontSize: 19, bold: true, color: C.text2 });
    text(s, sub, { x: M + 0.35, y: y + 0.6, w: 5.2, h: 0.35, fontSize: 14, color: C.accent5 });
    s.addShape(pres.shapes.RECTANGLE, { x: 6.0, y: y + 0.4, w: 0.3, h: 0.3, fill: { color }, line: { color, width: 0.5 }, objectName: name("lejant") });
    text(s, winner, { x: 6.45, y: y + 0.2, w: 2.3, h: 0.7, fontSize: 22, bold: true, fontFace: THEME.headFontFace, valign: "middle" });
    text(s, why, { x: 8.85, y: y + 0.2, w: W - M - 9.1, h: 0.7, fontSize: 16, valign: "middle" });
  });
  text(s, "Bizim problemimiz için Q-learning: ortam deterministik ve eğitim bitince keşif kapanıyor. Demo da Q-learning kullanıyor.", { x: M, y: 5.6, w: W - 2 * M, h: 0.8, fontSize: 18, color: C.text2 });
  s.addNotes("K2 · 12:45–13:15\nYani 'hangisi daha iyi' sorusunun cevabı ortama ve ölçüte bağlı. Eğitimden sonra en kısa yolu bilmek istiyorsak, ki bizim amacımız bu, Q-learning. Eğitim sırasında hata yapmanın bedeli varsa, örneğin gerçek bir robotsa, SARSA. Uzun yollu ortamlarda ise Q-learning daha güvenilir.\nBizim problemimiz için Q-learning daha iyi: ortam deterministik ve eğitim bitince keşif kapanıyor.");

  // 15 · limits
  s = slide("ICERIK", SECTIONS[4]);
  s.addText("Sınırlar ve sonraki adımlar", { placeholder: "title" });
  const lw = 6.0;
  row(s, M, 1.4, lw, "Yeni haritaya genelleşmez", "Ajan haritayı ezberler. Bir duvar eklenince baştan eğitim gerekir.", { h: 0.5 });
  row(s, M, 2.4, lw, "Maliyeti yol uzunluğu belirler", "15×15'te ~0.1 M, 31×31'de ~1 M geçiş. Sağdaki grafik: yol uzadıkça öğrenme süresi uzuyor.", { h: 0.75 });
  row(s, M, 3.65, lw, "Hiperparametreye duyarlı", "31×31'de 1000 episode ile 20 run'ın yalnızca 11'i optimal. γ'nın ufku SARSA'yı çökertti.", { h: 0.75 });
  row(s, M, 4.9, lw, "Harita biliniyorsa BFS hep daha iyi", "RL'nin değeri, modelin bilinmediği yerde.", { h: 0.45 });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 5.85, w: lw, h: 0.85, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
  text(s, [{ text: "Sonraki adım: ", options: { bold: true, color: C.text2 } }, { text: "DQN (Q-table yerine sinir ağı, haritalar arası genelleme), Expected SARSA, kaygan zemin" }], { x: M + 0.25, y: 5.92, w: lw - 0.5, h: 0.72, fontSize: 15, valign: "middle" });
  img(s, "olcekleme.png", 6.95, 2.3, { w: W - M - 6.95, alt: "Saçılım grafiği: BFS yol uzunluğu arttıkça kalıcı optimal episode artıyor" });
  s.addNotes("K2 · 13:15–14:00\nSınırlarımız: Bu ajan bir haritayı ezberliyor; bir duvar ekleseniz baştan öğrenmesi gerekir. Harita büyüdükçe, özellikle yol uzadıkça, maliyet artıyor: sağdaki grafikte yol uzunluğu ile öğrenme süresi neredeyse doğrusal. Ayarlara duyarlı: episode sayısı ya da keşif takvimi yanlışsa ajan döngüde kalıyor. Ve haritayı biliyorsanız BFS her zaman daha iyi; RL'nin değeri haritanın bilinmediği yerde.\nSonraki adım olarak tabloyu bir sinir ağıyla değiştirmek, yani DQN, ajanın farklı haritalara genelleşmesini sağlayabilir. Orada ön işleme (kodlama, ödül ölçeği) gerçekten kritik hale gelir.");

  // 16 · questions
  s = slide("BASLIK", SECTIONS[4]);
  s.addText("Teşekkürler · Sorular", { placeholder: "title" });
  s.addText("Haritayı bilmeyen ajan en kısa yolu deneyerek bulabiliyor.\nHangi yöntemin daha iyi olduğu ise neyi ölçtüğümüze bağlı.", { placeholder: "body" });
  pathRow(s, M + 0.2, 5.55);
  valueCard(s);
  text(s, "github.com/hayriakyldz07/rl-route-planning", { x: M + 0.2, y: 6.35, w: 7.3, h: 0.4, fontSize: 16, color: C.background2 });
  s.addNotes("K2 · 14:00–15:00 (soru-cevap)\nOlası sorular ve kısa cevaplar (ayrıntı: docs/rapor.md §7.3):\n• Neden BFS kullanmıyorsunuz? Harita biliniyorsa BFS daha iyi; biz bilinmeyen durumu çözüyoruz, BFS hakem.\n• Veri setiniz ne? Ortamlar + ajanın topladığı geçişler (31×31'de run başına ~1 M).\n• Ölçekleme yaptınız mı? Ödüller baştan [−1, +1]'de; tabular Q'da ölçek politikayı değiştirmez, DQN'de değiştirirdi.\n• Neden sadece iki algoritma? Tabular RL'nin iki temel yöntemi, tam bir noktada ayrılıyorlar; farkı iki ortamda 20'şer run ile ölçtük. Sonraki aday Expected SARSA.\n• SARSA'yı labirentte düzeltebilir misiniz? Evet: γ = 0.999 ya da daha erken düşen ε ile 8/8.\n• Yeni haritada çalışır mı? Hayır, baştan eğitim gerekir; çözüm DQN gibi genelleşen yöntemler.\n• Şans eseri olabilir mi? Her sonuç 20 run'dan; medyan ve en kötü değer birlikte.");
}

async function main() {
  build();
  await pres.writeFile({ fileName: OUT });
  const helper = process.env.PPTX_THEME_HELPER;
  if (!helper) throw new Error("PPTX_THEME_HELPER is not set: the deck was written with Office's stock colours");
  const { applyTheme } = require(helper);
  await applyTheme(OUT, THEME);
  console.log(`written ${OUT}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
