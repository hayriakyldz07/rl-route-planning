# Faz 3 — Sunum: canlı demo, algoritma karşılaştırması, rapor ve slaytlar

> Faz 2'nin devamıdır ([faz-2.md](faz-2.md)). Bu belgede yazmayan her şey v1 ([SPEC.md](../../SPEC.md)) ve Faz 2'deki gibi kalır.
> Kararlar 2026-12-22'de dört soru turunda kullanıcıyla birlikte alındı. Sunum 1 haftadan az sonra yapılacak ve iki konuşmacı sunacak.
> **Durum:** tamamlandı (2026-12-24), paket sürümü 0.3.0. Dört başarı kriteri de sağlandı: demo episode tablosunun her hücresi 20/20 ([demo günlüğü](../experiments/2026-12-22-demo-episodes.md)); karşılaştırma tablosu ve günlüğü ([karşılaştırma günlüğü](../experiments/2026-12-24-algoritma-karsilastirma.md)); `dashboard/app.py` değişmedi ve 264 test geçiyor; [rapor](../rapor.md), [görseller ve 16 slaytlık `sunum.pptx`](../sunum/README.md) 7 maddeyi karşılıyor.
> Uygulamadaki farklar:
> - Karar #17'deki öngörü yanlış çıktı: SARSA 31×31'de 20 run'ın 7'sinde çöktü. Bu, sunumun ana bulgusu oldu (karar #17'ye eklenen not).
> - Uçurumun Q-learning/SARSA satırları eski günlükten alınmadı, yeniden çalıştırıldı (sonuç birebir aynı).
> - Slayt sayısı ~12 yerine 16: çöküş için iki slayt ve demonun yedek slaytı eklendi.
> - Demo sayfası 1366×768 ekranda 31×31 ızgarayı 44 px taşırıyor; tarayıcı yakınlaştırması %80–90 önerilir ([ADR 0018](../decisions/0018-canli-demo-sayfasi.md)).
>
> Açık kalanlar: Sutton ve Barto 2018 Örnek 6.6'nın sayfa numarasının kitaptan kontrolü, iki konuşmacının provası.

## Goal
15 dakikalık ders sunumu için şunlar hazırlanır:
- **Canlı demo sayfası.** "Ortam oluştur" ile rastgele bir labirent üretilir, "En kısa rotayı bul" ile ajan eğitilir. Ajanın rotayı nasıl öğrendiği tek bir animasyonda görülür: max-Q değerleri G'den S'ye yayılır, greedy yol kısalır.
- **Çok seed'li algoritma karşılaştırması.** Rastgele ajan, Q-learning, SARSA ve BFS.
- **Slaytlar için görseller.**
- **Rapor ve sunum.** Dersin değerlendirme tablosunun 7 maddesine göre bölümlenmiş bir rapor ve `.pptx` sunum.

Değerlendirme tablosu (100 puan):

| # | Madde | Puan | Bu fazda nerede karşılanır |
|---|---|---|---|
| 1 | Problem tanımı ve pratik önemi | 10 | Rapor §1, slayt 1–2 |
| 2 | Veri seti: kaynak ve referanslar | 10 | Rapor §2 (RL karşılığı, ADR 0019), harita seti görseli |
| 3 | Veri ön işleme | 10 | Rapor §3 (dürüst eşleme tablosu, ADR 0019) |
| 4 | Model geliştirme: algoritmaları uygula ve karşılaştır | 25 | Q-learning + SARSA, `algo_compare.py`, uçurum deneyi |
| 5 | Uygun metriklerle değerlendirme | 10 | Karar #18'deki metrikler, 20 run'lık tablolar |
| 6 | Sonuçlar ve tartışma | 10 | Rapor §6: neden daha iyi, sınırlar. Değer yayılması ve ölçekleme görseli |
| 7 | Sunum | 25 | Canlı demo, `sunum.pptx`, konuşmacı notları |

**Başarı kriteri:**
1. **Demo.** Sayfa 9 / 15 / 31 boyutlarında ve üç döngü seçeneğinin her birinde rotayı bulur. Episode tablosunun her hücresi 20/20 optimal ile doğrulanmıştır. Sayfa `runs/` altına hiçbir şey yazmaz.
2. **Karşılaştırma.** Script 15x15, 31x31 ve uçurum için metrik tablosunu üretir. Sonuçlar deney günlüğüne yazılır.
3. **Mevcut davranış bozulmaz.** `dashboard/app.py` değişmez. v1 ve Faz 2 regresyon testleri birebir geçer.
4. **Değerlendirme tablosu.** `rapor.md`, `sunum.pptx` ve dışa aktarılan görseller 7 maddeyi karşılar. 2. ve 3. maddeler RL karşılığıyla açıkça yazılır.

## Scope
- **Kapsamda:**
  - Ortak eğitim çekirdeği (`train_loop`)
  - `routeplan.demo` modülü (Streamlit'ten bağımsız)
  - `dashboard/pages/1_🎬_Demo.py`
  - Demo episode tablosu taraması
  - `algo_compare.py` ve deney günlüğü
  - `export_figures.py` → `docs/sunum/img/`
  - `docs/rapor.md`
  - `docs/sunum/sunum.pptx`
  - ADR 0018–0019, öğrenme notu 09, testler, README
- **Kapsam dışı (Faz 3):**
  - Yeni algoritma (Expected SARSA, Value Iteration, DQN)
  - Prompt'un 6. maddesindeki ekstralar: ε/α/γ oyun alanı, uçurumun canlı gösterimi, genelleme sınırı demosu. Bunlar raporun "sınırlar" bölümünde sözlü olarak anlatılır.
  - Sayfada algoritma karşılaştırması. Karşılaştırma script ve raporda yapılır.
  - Tıklayarak harita çizme editörü
  - Yeni bağımlılık. pptx repo dışındaki bir araçla üretilir.
  - `dashboard/app.py`'de değişiklik
  - PDF/Word rapor. Değerlendirme sadece sunum üzerinden yapılır.

## Decisions
| # | Karar | Seçim | Neden / reddedilenler |
|---|---|---|---|
| 1 | Kapsam | Demo, dışa aktarma, rapor, pptx. Prompt'un 6. maddesi tamamen dışarıda | Süre 1 haftadan az |
| 2 | Algoritmalar | Q-learning ve SARSA. Referanslar: rastgele ajan (alt sınır) ve BFS (üst sınır, "modeli bilen hakem") | Kullanıcı yeni algoritma istemedi. Expected SARSA ve Value Iteration süre yüzünden reddedildi. Rastgele ajan ve BFS raporda "model değil, referans" diye açıkça yazılır (ADR 0019) |
| 3 | Demo akışı | Boyut (9/15/31) ve döngü seçimi → "🎲 Ortam oluştur" → "▶ En kısa rotayı bul" → animasyon + film şeridi + "Ajan X adım · BFS Y adım" | Kullanıcının tarifi. Sayfa tek bir eğitimin hikâyesini anlatır. İstatistik rapordan gelir |
| 4 | Boyutlar | **9 / 15 / 31** | `mazegen` tek sayı ister (ADR 0014). v1 8x8 reddedildi: "yeni labirent" ve döngü seçimi onda çalışmazdı |
| 5 | Döngü kontrolü | 3 seçenekli düğme: Tek yol (0) / Az döngü (0.05) / Çok döngü (0.25) | Serbest slider doğrulanmamış değerlere izin verirdi. 31x31'de loop 0, 2000 episode ile başarısız olabilir |
| 6 | Episode sayısı | `DEMO_EPISODES[(boyut, loop)]` tablosu. Her hücrede 5 labirent × 4 seed ile 20/20 optimal veren en küçük aday + pay. 15/0.05 = 800 ve 31/0.05 = 2000 (Faz 2'de doğrulandı) | Canlı sunumda başarısızlık riskini azaltır. Faz 2'deki "pay bırak" ilkesi |
| 7 | Animasyon | **Tek birleşik grid.** Her kare bir snapshot: arka planda max-Q rengi, üstünde turuncu çerçeveli greedy yol. ▶ Oynat + slider. Hücrenin üzerine gelince 4 Q değeri görünür | "Değer yayılması" ile "yol kısalması" tek görüntüde görülür. İki panel reddedildi: 31x31'de ekrana sığmaz |
| 8 | Animasyon tekniği | `st.empty()` + HTML grid + `time.sleep`. Dashboard'daki "Adım adım" görünümüyle aynı teknik | Bağımlılık yok, teknik zaten kanıtlanmış. GIF yalnızca dışa aktarımda kullanılır |
| 9 | Film şeridi | Evreye göre otomatik seçim: kayıp → değer yayılıyor (×2) → ilk varış / ilk optimal → (uzun yol) → (bozuldu) → kalıcı optimal → son. Yaşanmamış evre atlanır | Eşit aralıklı seçim ilginç anları kaçırabilirdi. **Adım 3'te değişti:** ilk taslaktaki "uzun yol → optimal" evresi ölçülen 15 run'ın hiçbirinde görülmedi. Greedy yol, değer dalgası S'ye ulaşana kadar hiçbir yere varmıyor, sonra bir anda optimal oluyor (bkz. [demo episode günlüğü](../experiments/2026-12-22-demo-episodes.md)) |
| 10 | Değer renk skalası | Bütün karelerde **sabit**. Aralık son snapshot'tan alınır, daha düşük değerler en açık tona kırpılır. Hiç güncellenmemiş hücre (satırı == `q_init`) gri ve noktalı | Kare başına skala animasyonu yanıltır. Güncellenmemiş hücreler Q = 0'da kalır ve "iyi" görünürdü: 31x31'de V(S) ≈ −0.37 < 0. Tüm snapshot'ların min'i yerine son snapshot seçildi, çünkü erken episode'lardaki aşırı negatif değerler skalayı geniş tutup sonucu soluklaştırıyordu |
| 11 | Bellekte eğitim | `train_loop(grid_map, cfg, emit)` ortak çekirdeği. CLI olayları dosyaya, demo listeye yazar | Tek kod yolu: demodaki ajan CLI'daki ajanın ta kendisi. Kopya döngü ve geçici dizine yazma reddedildi |
| 12 | ADR 0008 istisnası | Sadece demo sayfası eğitim yapar: bellekte, `runs/`'a yazmadan, sabit ajan seed'i 42 ile. `app.py` salt-okunur kalır | Sunum ihtiyacı. ADR 0018 ile kayda geçer |
| 13 | Seed'ler | Labirent seed'i 🎲 ile rastgele seçilir (1–9999). Ekranda "Labirent #N" yazar, elle de girilebilir. Ajan seed'i sabit 42 | Prova edilen bir labirent sunumda aynen tekrarlanabilir |
| 14 | Optimal çıkmazsa | İki hata türü ayrılır (`DemoRun.outcome`). **Döngü** (G'ye varamıyor) → ❌ ve "Daha uzun eğit (2× episode)" butonu. **Uzun yol** (G'ye varıyor ama BFS'ten uzun) → ⚠️ ve "neredeyse eşit iki yol" açıklaması, buton yok | Başarısızlığı gizlemek yerine anlatılabilir bir an olur. **Adım 4'te değişti:** demo episode taraması "uzun yol" hatasının daha uzun eğitimle düzelmediğini gösterdi |
| 15 | Grid kodu | Demo kendi HTML grid fonksiyonlarını `routeplan.demo`'da, `GridMap` üzerinden yazar | `app.py`'deki fonksiyonlar `RunLog`'a bağlı ve dosya import edilince sayfa ayarı yapıyor. `app.py`'ye dokunmamak için ~40 satırlık tekrar kabul edildi |
| 16 | Hücre boyutu (demo) | `clamp(640 / N, 18, 56)` px, büyük yazı tipi | Projeksiyon için daha büyük görünüm. Dashboard'da 480 px |
| 17 | Karşılaştırma | Script + rapor, sayfada yok. 15x15 ve 31x31 (loop 0.05; 5 labirent × 4 seed; 800/2000 ep) + uçurum. Uçurumun Q/SARSA satırları mevcut deneyden alınır, rastgele ajan yeni ölçülür | Kullanıcı tercihi. Beklenen bulgu: labirentte Q ≈ SARSA (ε 0.05'e iniyor), uçurumda belirgin fark. **Sonuç (Adım 5):** uçurum satırları yeniden çalıştırıldı, sayılar birebir aynı çıktı. Labirent öngörüsü yanlış çıktı: 31x31'de SARSA 7/20 run'da çöküyor ([günlük](../experiments/2026-12-24-algoritma-karsilastirma.md)). **Karar (2026-12-24):** çöküş, rapor ve sunumda "Sonuçlar ve tartışma"nın ana bulgularından biri olur. Uçurum slaytının yanına "aynı özellik, ters sonuç" slaytı eklenir |
| 18 | Metrikler | Başarı (greedy G'ye varıyor, run oranı), greedy/BFS oranı, kalıcı optimal episode (medyan/en kötü), son 100 ep. ort. return, düşme/episode (uçurum), adım/run | Prompt'taki liste ve Faz 2 ölçüleri. Rastgele ajan için episode başarı oranı ve başarılı episode'larda adım/BFS |
| 19 | Ön işleme savunması | **Dürüst eşleme tablosu**: eksik/hatalı veri → `parse_map` reddi; kodlama → durum = r·W+c; ölçek → ödüller [−1, +1] aralığında *tasarlandı*; özellik seçimi → durum sadece konum (hedef sabit); ε takvimi → keşif planı. Her satırda "tabularda neden etkisiz, DQN'de neden kritik" notu | "Ödülleri ölçekledik" demek yanlış olurdu. Tabular Q'da ödülü bir sabitle çarpmak politikayı değiştirmez |
| 20 | Veri seti savunması | Harita seti tablosu (kaynak, boyut, serbest hücre, BFS), toplanan (s, a, r, s') geçiş sayıları. Referanslar: Sutton & Barto 2018 Ör. 6.6, Watkins 1989, Rummery & Niranjan 1994, recursive backtracker | RL'de veri sabit bir tablo değil, ajanın deneyimidir. Rapor bunu açıkça yazar |
| 21 | Slayt | `docs/sunum/sunum.pptx`, Türkçe, ~12 slayt, konuşmacı notlarıyla. Repo dışı bir araçla üretilir, `pyproject.toml` değişmez | Yeni bağımlılık yok. PowerPoint'te elle düzenlenebilir |
| 22 | Konuşmacılar | 2 kişi. K1: 0–6 dk (problem, veri, yöntem). K2: 6–15 dk (demo, sonuçlar, sınırlar) | Notlar ve rapor metni buna göre bölünür |
| 23 | Çok sayfa | `dashboard/pages/` kullanılır. `app.py` kod olarak değişmez, kenar çubuğunda sayfa menüsü belirir | Kullanıcının istediği yer |
| 24 | Çalışma şekli | v1 #21 aynen: her adımdan sonra test, açıklama, doküman, onay | Öğrenme hedefi |

## Design

### Yeni ve değişen dosyalar
```
docs/specs/faz-3-sunum.md                  # bu belge
docs/decisions/0018-canli-demo-sayfasi.md  # ADR 0008 istisnası, bellekte eğitim, ortak çekirdek
docs/decisions/0019-degerlendirme-tablosu-eslemesi.md  # 2. ve 3. madde RL eşlemesi, algoritma/referans ayrımı
docs/learning/09-ml-tablosu-ve-rl.md       # supervised kavramlarının RL karşılıkları
src/routeplan/train.py                     # ~ train_loop çıkarılır, run_training onu çağırır
src/routeplan/demo.py                      # YENİ: labirent, bellekte eğitim, evreler, skala, HTML grid, figürler
dashboard/pages/1_🎬_Demo.py               # YENİ
docs/experiments/scripts/demo_episodes.py  # YENİ: DEMO_EPISODES taraması
docs/experiments/scripts/algo_compare.py   # YENİ
docs/sunum/export_figures.py               # YENİ → docs/sunum/img/
docs/rapor.md  docs/sunum/sunum.pptx
tests/test_train_loop.py  tests/test_demo.py  tests/test_demo_page.py
tests/data/phase2_q_tables/*.npy           # refactor ÖNCESİ kaydedilir
```

### Eğitim çekirdeği (`train.py`)
- `TrainingSetup.build(grid_map, cfg)` env, ajan ve ε takvimini kurar ve doğrular. Bu, run dizini oluşturulmadan önce yapılır.
- `train_loop(setup, emit=None, progress=None) -> LoopResult(setup, episode_events, greedy, started)`. Bkz. ADR 0018 "Uygulama notları".
  - `run_start`, `episode` ve `snapshot` olaylarını bugünkü sıra ve içerikle `emit`'e verir.
  - RNG tüketimi birebir aynı kalır: ajan RNG'si ve `eval_rng = default_rng([seed, 1])`.
  - `progress(ep, n)` isteğe bağlıdır. Demo bunu ilerleme çubuğu için kullanır.
- `run_training` görevleri:
  1. config ve harita doğrulama
  2. run dizini
  3. `EventWriter`
  4. `train_loop(setup, emit=events.write)`
  5. metrics, q_table, PNG'ler, `run_end`

  Dışarıdan görünen davranışı değişmez.
- Demo config'i `normalize_config({"map": "<bellek>", ...})` ile kurar. Böylece aynı doğrulama ve varsayılanlar geçerli olur.

### `routeplan.demo` (Streamlit import etmez)
- **Sabitler:**
  - `SIZES = (9, 15, 31)`
  - `LOOPS = {"Tek yol": 0.0, "Az döngü": 0.05, "Çok döngü": 0.25}`
  - `DEMO_EPISODES[(size, loop)]`
  - `snapshot_every = max(1, episodes // 40)`. Yaklaşık 40 kare çıkar, 9x9'da en az ~20.
- **`make_maze(size, loop, maze_seed) -> GridMap`:** `generate_maze` + `parse_map`.
- **`train_in_memory(grid_map, episodes, seed=42, progress=None) -> DemoRun`:**
  - Snapshot listesi: episode, q, greedy yol, uzunluk, G'ye varıldı mı.
  - Ayrıca son greedy yol, BFS uzunluğu ve süre.
  - Snapshot yolu Q'dan, snapshot başına sabit bir RNG ile yeniden hesaplanır. Etiketler bu yoldan türetilir.
- **`film_frames(snapshots, bfs) -> list[Frame(snapshot, etiket)]`:**
  - Evreler: ilk kare ("kayıp"), ilk varıştan önceki snapshot'ların 1/3'ü ve 2/3'ü ("değer yayılıyor"), "ilk varış", ilk varış ile ilk optimal arasında BFS'ten uzun yol varsa ortadaki ("uzun yol"), ilk varıştan sonraki ilk kaçış ("bozuldu"), "ilk optimal", "kalıcı optimal" (sonrası hep optimal) ve "son".
  - Aynı snapshot'a düşen evreler tek karede birleşir ("ilk varış · ilk optimal"). Üçten az kare kalırsa eşit aralıklı "ara" kareleriyle tamamlanır.
- **`value_norm(snapshots, grid_map, q_init) -> Normalize`:** son snapshot'ın aralığı, `clip=True`. Duvarlar, uçurumlar, G ve güncellenmemiş hücreler hariç tutulur.
- **`grid_html(grid_map, q, path, norm, q_init, cell_px)`:**
  - max-Q rengi `plots.SEQ_BLUE`'dan alınır. Güncellenmemiş hücre gri.
  - Yol turuncu çerçeveyle gösterilir. S ve G etiketlidir.
  - Hücrenin `title`'ında `(r,c) ↑… →… ↓… ←…` yazar.
- **Dışa aktarma için matplotlib fonksiyonları:**
  - `film_strip_figure`
  - `value_frame_figure` (sabit skala)
  - `save_gif(frames, path, ms)`: Pillow ile. Pillow matplotlib'in bağımlılığıdır.

### Demo sayfası (`dashboard/pages/1_🎬_Demo.py`)
- Büyük başlık, CSS ile büyük yazı ve az kontrol:
  - boyut radio
  - döngü radio
  - 🎲 Ortam oluştur
  - ▶ En kısa rotayı bul
  - bir expander içinde "Labirent no"
- **Ortam oluşturulunca:** boş labirent ve "Labirent #N · BFS Y adım · serbest hücre K" gösterilir.
- **Eğitim sırasında:** `st.progress`. 31x31'de ~5 sn sürer.
- **Sonuç bölümü:**
  - Büyük satır: "Ajan X adım · BFS Y adım ✅/❌".
  - Birleşik animasyon: ▶ Oynat, hız seçimi, snapshot slider'ı ve açıklama satırı (renk = max-Q, turuncu = greedy yol, gri = hiç güncellenmedi).
  - Film şeridi: 6 sütun. Her sütunun üstünde evre etiketi ve "ep N · X adım" yazar.
- Durum `st.session_state`'te tutulur, anahtarı `(size, loop, maze_seed, episodes)`. Kontroller değişince eski sonuç gizlenir.

### Demo episode taraması (`demo_episodes.py`)
- 3 boyut × 3 döngü, maze seed 1–5 × ajan seed 0–3, aday episode listesi.
- 20/20 veren en küçük aday seçilir, üstüne pay eklenir.
- 31x31'de süre ~10 sn'yi geçerse o döngü seçeneği kullanıcıyla yeniden konuşulur.
- Sonuç deney günlüğüne ve `DEMO_EPISODES`'a yazılır. Tarama `ProcessPoolExecutor` ile paralel çalışır.

### Karşılaştırma (`algo_compare.py`)
- **Labirentler:** 15x15 ve 31x31, loop 0.05, maze seed 1–5 × ajan seed 0–3.
  - Q-learning ve SARSA `train_loop` ile çalışır. Kalıcı optimal ölçümü için `snapshot_every` 10 / 25.
  - Rastgele ajan: `run_episode(epsilon=1.0, learn=False)`, aynı episode sayısı.
  - BFS = 1.0 referansı.
- **Uçurum:** rastgele ajan için 20 seed. Q ve SARSA satırları [2026-12-22 uçurum günlüğünden](../experiments/2026-12-22-ucurum-sarsa.md) alınır, kaynak belirtilir.
- **Çıktılar:**
  - `docs/experiments/data/<tarih>-algoritma-karsilastirma.csv`
  - markdown tablo (stdout)
  - deney günlüğü `docs/experiments/<tarih>-algoritma-karsilastirma.md`

### Dışa aktarma (`export_figures.py` → `docs/sunum/img/`)
Görseller sabit seed'lerle, deterministik üretilir:
- `harita-seti.png`: 4x4, 8x8, maze 15, maze 31, uçurum
- `film-seridi-15x15.png`, `film-seridi-31x31.png`
- `deger-yayilmasi-15x15.gif` ve son karesinin `.png`'si
- `algo-karsilastirma.png`: karşılaştırma CSV'sinden
- `ucurum-yollar.png`: Q ve SARSA'nın greedy yolları yan yana (seed 42)
- `olcekleme.png`: Faz 2 CSV'sinden BFS uzunluğu ↔ adım/run. "Maliyeti yol uzunluğu belirler" bulgusunun görseli.

Grafikler dataviz ilkeleriyle çizilir: tek ton skala, sabit kategorik renkler.

### Rapor ve slaytlar
- **`docs/rapor.md`:** değerlendirme tablosunun 7 maddesine göre bölümlenir. Her bölümde şunlar bulunur:
  - puan ve "bu madde nasıl karşılandı" kutusu
  - içerik
  - kanıt linkleri (ADR, deney, görsel)
  - sunum metni (K1 ya da K2)
- **§6 sınırlar:**
  - Tabular yöntem yeni haritaya genelleşmez.
  - Durum uzayı büyüdükçe maliyet artar (ölçekleme bulgusu).
  - Ortam deterministik.
  - Hedef sabit.
  - Sonraki adım: DQN.
- **`docs/sunum/sunum.pptx`:** prompt'taki 15 dakikalık akış tablosuna göre ~12 slayt. Konuşmacı notlarında K1/K2 ayrımı var. Demo slaytında yedek GIF bulunur.

## Edge cases
- Greedy yol G'ye varmazsa (döngü) → "❌ Ajan hedefe varamıyor" ve "`max_steps` adımda kesildi" uyarısı çıkar, "Daha uzun eğit (2×)" sunulur. Yol çizimi döngüyü gösterir.
- Greedy yol G'ye varıyor ama BFS'ten uzunsa → "⚠️ Ajan X adım · BFS Y adım" ve "neredeyse eşit iki yol" açıklaması çıkar. Buton gösterilmez, çünkü daha uzun eğitim bunu düzeltmez.
- Eğitimden sonra kontroller değişirse → eski sonuç gizlenir, yeniden eğitim gerekir.
- Animasyon oynarken bir butona basılırsa → Streamlit sayfayı yeniden çalıştırır, döngü kesilir. Hata çıkmaz.
- Sayfa ilk açıldığında → Labirent #1 (15×15, Az döngü) eğitilmemiş hâliyle gösterilir. Labirent, (boyut, döngü, labirent no) üçlüsünün saf bir fonksiyonudur, yani "henüz ortam yok" durumu oluşmaz.
- Bir evre yaşanmamışsa (ör. 9x9'da döngü yoksa) → o kare atlanır. 3 kareden az kalırsa eşit aralıkla tamamlanır.
- Bütün karelerde Q aynıysa (vmin == vmax) → skala `vmin + 1e-12` ile korunur (`q_heatmap`'teki gibi).
- Demo `runs/`'a, `maps/`'e ya da çalışma dizinine hiçbir şey yazmaz. Bu testle doğrulanır.
- Elle girilen labirent no → number_input sınırları 1–9999.
- Pages menüsü `app.py` testlerini etkilemez. AppTest dosyayı doğrudan çalıştırır.
- `export_figures` karşılaştırma CSV'sini bulamazsa → "önce algo_compare çalıştırın" der, çıkış kodu 2.
- Aynı labirent no + boyut + döngü + episode → aynı sonuç (ajan seed'i sabit).

## Implementation steps
Her adımdan sonra: `pytest -q` çalıştırılır, yapılan iş açıklanır, ADR/not yazılır, **kullanıcı onayı beklenir**.

1. **Doküman:** bu belge, `SPEC.md` ve `faz-2.md`'den link, ADR 0018 ve 0019.
2. **Ortak çekirdek:**
   - Önce mevcut kodla `maze-15x15`, `cliff-q` ve `cliff-sarsa` Q-table'ları `tests/data/phase2_q_tables/` altına kaydedilir.
   - Sonra `train_loop` çıkarılır.
   - `tests/test_train_loop.py`:
     - Faz 2 referansları birebir.
     - `emit` ile toplanan olaylar == `events.jsonl` (zaman alanları hariç).
   - v1 regresyonu geçmeye devam eder.
3. **`routeplan.demo` + episode taraması:**
   - `demo.py` yazılır.
   - `demo_episodes.py` çalıştırılır, `DEMO_EPISODES` doldurulur, kısa bir deney günlüğü yazılır.
   - `tests/test_demo.py`:
     - `make_maze` determinizmi
     - 9x9'da `train_in_memory` optimal
     - aynı config'te `train_in_memory` Q'su == `run_training` Q'su
     - sentetik snapshot'larla evre seçimi
     - `value_norm` güncellenmemiş hücreleri dışlar
     - dosya yazılmaz
4. **Demo sayfası:**
   - `1_🎬_Demo.py` + `tests/test_demo_page.py` (AppTest):
     - ilk render
     - 🎲 tıklaması
     - 9x9'da ▶ tıklaması → "BFS" metni
     - hata yok
   - Mevcut `test_dashboard.py` değişmeden geçer.
   - 31x31 elle denenir, süre ölçülür.
5. **Karşılaştırma:** `algo_compare.py` çalıştırılır, CSV ve deney günlüğü yazılır. Yorumda labirent ↔ uçurum farkı ε ile açıklanır.
6. **Görseller:** `export_figures.py` çalıştırılır → `docs/sunum/img/`. Görseller elle incelenir.
7. **Rapor:** `docs/rapor.md` ve `docs/learning/09-ml-tablosu-ve-rl.md`.
8. **Slaytlar:** `docs/sunum/sunum.pptx`, konuşmacı notlarıyla. Görseller 6. adımdan gelir.
9. **Kapanış:** README'ye demo ve sunum bölümü eklenir, sürüm 0.3.0 olur, faz durumu "tamamlandı" yapılır.

## Verification
- `pytest -q` → tümü geçmeli. Kapsam:
  - v1 ve Faz 2 regresyonu (Q-table birebir)
  - `train_loop` olay eşdeğerliği
  - demo modülü
  - demo sayfası AppTest
  - mevcut dashboard testleri (değişmeden)
- `git diff --stat dashboard/app.py` → boş.
- Elle:
  ```
  python docs/experiments/scripts/demo_episodes.py          # her hücre 20/20
  python docs/experiments/scripts/algo_compare.py --csv docs/experiments/data/<tarih>-algoritma-karsilastirma.csv
  python docs/sunum/export_figures.py                       # img/ altındaki dosyalar oluşur
  streamlit run dashboard/app.py                            # menüden 🎬 Demo; 9/15/31 × 3 döngü denenir, runs/ değişmez
  ```
- **Prova:** iki konuşmacı 15 dakikalık akışı slaytlar ve canlı demoyla bir kez baştan sona çalar. Demo bozulursa GIF yedeği kullanılır.

## Open questions
- ~~**31x31 "Tek yol" süresi**~~ **Kapandı (Adım 3):** 4000 episode gerekiyor ve tek run 7.4 sn sürüyor, eşiğin altında. Seçenek kalıyor ([demo episode günlüğü](../experiments/2026-12-22-demo-episodes.md)).
- ~~**"4 adım uzun" sonucu**~~ **Kapandı (Adım 4):** sayfa iki hata türünü ayırıyor (karar #14).
- **Referansların tam künyeleri:** yayın yeri ve sayfa bilgileri 7. adımda kullanıcıyla birlikte kontrol edilir. *Adım 7:* [rapor.md](../rapor.md) kaynakçası yazıldı. Rummery ve Niranjan (TR 166) ile Moore (1959) web'de doğrulandı. Sutton ve Barto'daki Örnek 6.6'nın sayfa numarası (s. 132) yalnızca ikincil kaynaklarla doğrulandı; diğer künyeler bilinen standart künyeler. Kullanıcının kontrolü bekleniyor.
- **Sonraki faz (ertelendi):** Expected SARSA, ε/α/γ oyun alanı, genelleme sınırı demosu, DQN.
