# rl-route-planning

> **EN:** Tabular Q-learning and SARSA agents that learn the shortest path from S to G on grid maps (2x2 to 8x8) and generated mazes (15x15, 31x31). Every result is checked against the exact BFS shortest path. Phase 2 adds a maze generator, a scaling / exploration experiment (optimistic initialisation) and the classic cliff walk comparing on-policy SARSA with off-policy Q-learning. Phase 3 prepares a 15-minute course presentation: a live demo page that generates a random maze, trains in memory and animates how values spread from G to S; a 20-run comparison of a random agent, Q-learning and SARSA (main finding: SARSA collapses in 7 of 20 runs on 31x31 mazes, because its on-policy values cannot see a distant goal while exploring); a report and a slide deck. Training writes a JSON-lines event log; a read-only Streamlit dashboard follows a run live, replays episodes and shows the Q-table. Python 3.11+, numpy, gymnasium, matplotlib, streamlit. Docs are in Turkish.
>
> ```powershell
> pip install -e .[dev]
> python -m routeplan.train --config configs/8x8.yaml
> python -m routeplan.evaluate --run runs/<id>      # exit 0 = optimal
> streamlit run dashboard/app.py                     # sidebar menu: 🎬 Demo
> streamlit run streamlit_app.py                     # opens on the live demo
> python -m http.server -d web 8000                  # static browser demo (published on GitHub Pages)
> ```

Grid haritalarında ve labirentlerde başlangıçtan (**S**) hedefe (**G**) en kısa yolu **tabular Q-learning** (ve SARSA) ile öğrenen bir ajan. Ajanın bulduğu yol, BFS ile hesaplanan gerçek en kısa yolla birebir karşılaştırılır. Proje aynı zamanda bir RL öğrenme çalışmasıdır. Her kararın gerekçesi, her kavramın açıklaması ve her deneyin sonucu Türkçe olarak [docs/](docs/) altında bulunur.

![8x8 haritada öğrenilen politika ve greedy yol](docs/images/8x8-policy.png)

## Sonuçlar
Başarı kriteri: Eğitimden sonra greedy politika (ε=0) hedefe ulaşmalı ve adım sayısı BFS en kısa yol uzunluğuna **birebir eşit** olmalı.

| Harita | Episode | BFS | Greedy | Optimal | Eğitim süresi |
|---|---|---|---|---|---|
| 2x2 | 50 | 2 | 2 | ✅ | < 0.01 sn |
| 4x4 | 250 | 4 | 4 | ✅ | 0.01 sn |
| 8x8 | 1000 | 16 | 16 | ✅ | 0.19 sn |

Bu tablo seed 42 ile alındı. Sonuç tek bir seed'e bağlı değil: 20 farklı seed'in hepsi optimal yolu buluyor. Episode sayılarının nasıl seçildiği [deney günlüğünde](docs/experiments/2026-12-17-ilk-hiperparametre-ayari.md) anlatılıyor.

| Öğrenme eğrisi (8x8) | Hücre başına max-Q (8x8) |
|---|---|
| ![](docs/images/8x8-learning_curve.png) | ![](docs/images/8x8-q_heatmap.png) |

### Faz 2: labirentler ve uçurum
| Config | Harita | Algoritma | Episode | BFS | Greedy | Sonuç | Süre |
|---|---|---|---|---|---|---|---|
| `maze-15x15` | DFS labirenti, %5 döngü | Q-learning | 800 | 60 | 60 | ✅ optimal | 0.9 sn |
| `maze-31x31` | DFS labirenti, %5 döngü | Q-learning | 2000 | 116 | 116 | ✅ optimal | 4.6 sn |
| `cliff-q` | 4x12 uçurum, sabit ε = 0.1 | Q-learning | 5000 | 13 | 13 | ✅ kenardan, optimal | 0.6 sn |
| `cliff-sarsa` | 4x12 uçurum, sabit ε = 0.1 | SARSA | 5000 | 13 | 15 | ✅ beklendiği gibi bir sıra içeriden | 0.6 sn |

- **Labirent sonuçları:** 5 labirent × 4 seed ile 20/20 başarılı. Ölçekleme deneyinde 240 run'ın 238'i optimal oldu. Asıl maliyeti yol uzunluğu belirliyor, keşif darboğaz değil. ([deney](docs/experiments/2026-12-22-olcekleme.md))
- **Uçurum deneyi:** teorinin üç öngörüsü 20/20 seed ile doğrulandı. Q-learning en kısa yolu (kenarı) öğreniyor ama eğitimde SARSA'dan 5 kat fazla düşüyor. ([deney](docs/experiments/2026-12-22-ucurum-sarsa.md))

| Q-learning: kenardan, 13 adım | SARSA: bir sıra içeriden, 15 adım |
|---|---|
| ![](docs/images/cliff-q-policy.png) | ![](docs/images/cliff-sarsa-policy.png) |

![Q-learning ve SARSA: eğitim boyunca return ve düşme sayısı](docs/images/cliff-compare.png)

<details><summary>31x31 labirentte öğrenilen politika (116 adım, optimal)</summary>

![](docs/images/maze-31x31-policy.png)
</details>

### Faz 3: algoritma karşılaştırması ve sunum
Her ayar 20 run: labirentlerde 5 labirent × 4 seed, uçurumda 20 seed. Rastgele ajan (alt sınır) ve BFS (üst sınır) model değil, referanstır.

| Ölçü | Rastgele ajan | Q-learning | SARSA | BFS |
|---|---|---|---|---|
| 15×15: greedy yol = BFS | politika yok | **20/20** | 18/20 | 20/20 |
| 31×31: greedy yol = BFS | politika yok | **20/20** | 12/20 (7 run çöktü) | 20/20 |
| 31×31: son 100 episode'da hedefe varma | %0 | %100 | %65 | – |
| Uçurum: düşme / episode | 18.3 | 0.352 | **0.066** | – |

- **Ana bulgu:** "Labirentte Q-learning ≈ SARSA" tahmini yanlış çıktı. SARSA, keşifli politikasının değerini öğrenir. Uzun labirentte rastgele yürüyüş yüzlerce adım sürdüğü için γ = 0.99 ile hedefin değeri neredeyse silinir, ajan S'nin yanında bir döngüye girer ve G'den bir daha veri gelmez. Çöküşün görüldüğü iki labirentte (8 run) temel ayarla SARSA 1/8 başarılı; γ = 0.999 ya da daha erken düşen ε ile 8/8. Uçurumda aynı özellik SARSA'yı kazandırıyor. ([deney](docs/experiments/2026-12-24-algoritma-karsilastirma.md))
- **Değer dalgası:** demo labirentlerinde ajanın G'ye ilk ulaştığı yol 45 run'ın 45'inde zaten en kısa yoldu. Değer G'den S'ye yayılıyor, yol bir anda ortaya çıkıyor. ([deney](docs/experiments/2026-12-22-demo-episodes.md))

![31x31 labirentte SARSA'nın çöküşü: başarı oranı %97'den %0'a düşüyor, Q-learning %100'de kalıyor](docs/sunum/img/sarsa-cokus.png)

Sunum malzemesi: [rapor](docs/rapor.md) (değerlendirme tablosunun 7 maddesine göre), [slaytlar ve görseller](docs/sunum/README.md) (`docs/sunum/sunum.pptx`, 16 slayt, konuşmacı notlarıyla).

## Kurulum (Windows / PowerShell)
Python 3.11 veya üstü gerekir.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

Kontrol:

```powershell
python -c "import routeplan; print(routeplan.__version__)"
pytest -q
```

> macOS / Linux: `source .venv/bin/activate`. Diğer komutlar aynı.

## Kullanım

### 1. Eğitim
```powershell
python -m routeplan.train --config configs/4x4.yaml
python -m routeplan.train --config configs/4x4.yaml --run-dir runs/deneme   # dizin adı sizin
```
Eğitim sonunda terminale şunlar yazılır: ASCII politika haritası (`^ > v <`, uçurum `~`), greedy yol ve özet. Her eğitim yeni bir run dizini oluşturur: `runs/<YYYYmmdd-HHMMSS>_<config>/`.

| Dosya | İçerik |
|---|---|
| `config.yaml` | Kullanılan config (varsayılanlar doldurulmuş hâli) |
| `events.jsonl` | Satır başına bir olay: `run_start`, her `episode`, `snapshot` (yol + Q), `run_end` |
| `q_table.npy` | Öğrenilen Q-table (durum × aksiyon) |
| `metrics.json` | Son metrikler, greedy yol, `optimal` bayrağı |
| `learning_curve.png` | Return, adım ve ε eğrileri (uçurumlu haritada düşme sayısı da) |
| `policy.png` | Her hücrede greedy aksiyon oku ve greedy yol |
| `q_heatmap.png` | Hücre başına max-Q ısı haritası |

Çıkış kodları:

| Kod | Anlamı |
|---|---|
| 0 | Eğitim bitti. Sonuç optimal değilse yine 0 döner, ama uyarı basılır (SARSA'nın uçurumdaki güvenli yolunda bu beklenen bir durumdur). |
| 2 | Config veya harita hatalı, ya da `--run-dir` zaten var. Bu durumda run dizini oluşturulmaz. |

### 2. Değerlendirme
```powershell
python -m routeplan.evaluate --run runs/20261217-164413_8x8
```
Q-table yüklenir, greedy yol baştan hesaplanır ve BFS ile karşılaştırılır. Harita, run'ın kendi `events.jsonl` kaydından yeniden kurulur.

| Kod | Anlamı |
|---|---|
| 0 | Greedy yol optimal |
| 1 | Greedy yol optimal değil |
| 2 | Run dizini okunamıyor |

### 3. Dashboard
```powershell
streamlit run dashboard/app.py
```
Tarayıcıda http://localhost:8501 açılır. Dashboard salt-okunurdur: `runs/` altındaki run'ları okur, hiçbir eğitimi başlatmaz veya değiştirmez. Seçili run hâlâ eğitiliyorsa sayfa her 2 sn'de bir kendini yeniler.

| Sekme | Ne gösterir |
|---|---|
| 📈 Metrikler | Durum, ilerleme, BFS ve greedy uzunluğu. Her snapshot'ta greedy yol – BFS grafiği. Return / adım / başarı oranı / ε grafikleri, uçurumlu haritada düşme sayısı |
| ▶️ Yol oynatma | Seçilen snapshot episode'unda ajanın yolu: adım adım (oynat düğmesi) ya da ziyaret yoğunluğu + greedy yol |
| 🔢 Q | Snapshot'taki Q-table, politika okları, max-Q ısı haritası, o andaki greedy yolun BFS ile karşılaştırması |
| ⚖️ Karşılaştır | En fazla 8 run'ın eğrileri tek grafikte (düşme sayısı ve greedy yol dahil). Episode ekseni normalize edilebilir |

<!-- Ekran görüntüsü yeri: dashboard açıkken bir görüntü alıp docs/images/dashboard.png olarak kaydedin ve aşağıdaki satırın yorumunu kaldırın. -->
<!-- ![Dashboard](docs/images/dashboard.png) -->

> **Canlı takip** (kenar çubuğu, varsayılan açık): seçili run eğitilirken Yol oynatma ve Q sekmeleri her yenilemede en son snapshot'ı gösterir. Görünüm, ziyaret yoğunluğu ve greedy yoldur. 8x8 ve altındaki haritalarda eğitim bir saniyenin altında bittiği için izlenecek bir şey kalmaz. Öğrenme süreci snapshot'lara kaydedilir ve sonradan izlenir ([ADR 0012](docs/decisions/0012-dashboard.md), [ADR 0016](docs/decisions/0016-canli-takip-ve-buyuk-haritalar.md)).

### 4. Canlı demo sayfası
```powershell
streamlit run streamlit_app.py     # demo ile açılır; ikinci sayfa eğitim dashboard'u
streamlit run dashboard/app.py     # eski yol: kenar çubuğundaki sayfa menüsünden 🎬 Demo
```
Sunum için hazırlanan sayfa. Sunum İngilizce olduğu için sayfanın ve dashboard'un arayüzü İngilizcedir. Akış: boyut (9 / 15 / 31) ve döngü (Single path / Few loops / Many loops) seçilir → **🎲 New maze** rastgele bir labirent üretir (ekranda "Maze #N" ve BFS uzunluğu) → **▶ Find the shortest route** ajanı eğitir → animasyon, öğrenmenin evrelerini gösteren film şeridi ve "Agent X steps · BFS Y steps".

- Bu, dashboard'da eğitim yapan **tek** yerdir. Eğitim bellekte yapılır, `runs/` altına hiçbir şey yazılmaz. CLI ile aynı eğitim kodu (`train_loop`) kullanılır ([ADR 0018](docs/decisions/0018-canli-demo-sayfasi.md)).
- Episode sayıları her (boyut, döngü) seçeneği için 20/20 optimal verecek şekilde ölçüldü ([deney](docs/experiments/2026-12-22-demo-episodes.md)). Eğitim süresi: 9×9 ~0.2 sn, 15×15 ~1 sn, 31×31 4–8 sn.
- Labirent numarası "Maze number" alanından elle girilebilir. Provada denenen labirent sunumda aynen tekrarlanır (ajan seed'i sabit, 42).
- Projeksiyonda tarayıcıyı tam ekran açın (F11). 1366×768 gibi alçak ekranlarda 31×31 ızgara için yakınlaştırmayı %80–90'a indirin.

### Web sayfası (GitHub Pages)
Sunumda kullanılan sayfa, demonun **statik tarayıcı sürümüdür**: [`web/`](web/) (`index.html`, `app.js`, `scene3d.js`, `routeplan.js`). Python ve derleme adımı gerekmez; tek kütüphane olan Three.js (MIT) `web/vendor/` altındadır, sayfa internetsiz de çalışır. Labirent üretimi, numpy'nin rastgele sayı üreteci (SeedSequence + PCG64) ve Q-learning döngüsü JavaScript'e birebir taşındı. Aynı labirent no ve ayarlarla Python demosuyla **bit düzeyinde aynı** sonucu verir: "Maze #1" slaytlardaki labirenttir, ilk varış ep 361, 60 adım. Bunu [`tests/test_web_parity.py`](tests/test_web_parity.py) denetler (Node gerekir; yoksa test atlanır). Tarayıcıda eğitim çok hızlıdır: 31×31 ~0.3 sn.

- Yerelde açmak: `python -m http.server -d web 8000` → <http://localhost:8000> (ES modülleri `file://` ile açılmaz).
- Görünüm: labirent 3D bloklardan oluşur. Bir hücrenin öğrenilen değeri arttıkça bloğu yükselir ve koyulaşır; eğitimden sonra öğrenme dört aşamada oynatılır (gerçek eğitim denemeleri sarı izle, altta episode başına adım eğrisi), ardından rota turuncu bloklarla S'den G'ye döşenir ve ajan üzerinde yürür. Sürükleyerek döndürülür, **Top** kuşbakışı gösterir. WebGL yoksa düz ızgara çizilir.
- Adres çubuğu ayarları tutar, ör. `#size=31&loops=0&maze=1`. Prova edilen labirent bu bağlantıyla aynen açılır.
- Yayınlama: [`.github/workflows/pages.yml`](.github/workflows/pages.yml), `main`'e `web/` altında bir değişiklik push edildiğinde sayfayı yeniden yayınlar. Repo sahibinin bir kez yapması gereken: **Settings → Pages → Source: GitHub Actions**. Adres: <https://hayriakyldz07.github.io/rl-route-planning/>.
- Streamlit sürümü yerel yedek olarak durur: `streamlit run streamlit_app.py` (demo ile açılır, ikinci sayfa eğitim dashboard'u).

### Config
```yaml
map: maps/4x4.txt            # ASCII harita: S başlangıç, G hedef, # duvar, . boş, ~ uçurum
seed: 42                     # aynı config + seed → birebir aynı q_table.npy
episodes: 250
algorithm: q_learning        # q_learning | sarsa
alpha: 0.1                   # öğrenme oranı
gamma: 0.99                  # indirim faktörü
q_init: 0.0                  # Q-table'ın başlangıç değeri (ör. 1.0 = iyimser başlangıç)
epsilon: {start: 1.0, end: 0.05, decay_fraction: 0.7}   # ε, eğitimin %70'inde 0.05'e iner
rewards: {goal: 1.0, step: -0.01, wall: -0.1, cliff: -1.0}   # uçurum: ceza + S'ye dönüş
max_steps_factor: 4          # episode sınırı = 4 · H · W adım
snapshot_every: 10           # bu aralıkla yol + Q kaydedilir (dashboard bunları oynatır)
```
Yazılmayan anahtarlar varsayılan değerini alır. Bilinmeyen bir anahtar (ör. yazım hatası `episods`) hata verir. Kendi haritanızı `maps/` altına ekleyebilirsiniz. Eğitimden önce şunlar kontrol edilir: satırlar eşit uzunlukta, tam olarak bir S ve bir G var, S'den G'ye uçurumdan geçmeyen bir yol var.

### Labirent üretimi
```powershell
python -m routeplan.mazegen --size 31 --seed 2 --loop-ratio 0.05   # maps/maze-31x31-s2-l05.txt
```
Boyut tek sayı olmalı (≥ 3). `--loop-ratio`, DFS'in bıraktığı ara duvarlardan kaç tanesinin yıkılacağını belirler: 0 = tek yollu labirent ([06-labirent-uretimi](docs/learning/06-labirent-uretimi.md)).

## Proje yapısı
```
configs/          2x2 / 4x4 / 8x8, maze-15x15 / maze-31x31, cliff-q / cliff-sarsa
maps/             ASCII haritalar (labirentler ve 4x12 uçurum dahil)
src/routeplan/
  maps.py         harita okuma ve doğrulama (GridMap)
  bfs.py          BFS en kısa yol (doğruluk referansı)
  env.py          GridWorldEnv (gymnasium.Env)
  agent.py        QLearningAgent (Q-learning ve SARSA güncellemesi), EpsilonSchedule
  mazegen.py      labirent üretici CLI'ı (DFS + döngüler)
  events.py       events.jsonl yazma / artımlı okuma
  train.py        eğitim CLI'ı ve ortak eğitim çekirdeği (train_loop)
  plots.py        öğrenme eğrisi, politika okları, Q ısı haritası
  evaluate.py     değerlendirme CLI'ı
  runlog.py       dashboard için run okuma ve durum tespiti
  demo.py         demo: labirent, bellekte eğitim, evreler, HTML ızgara, sunum figürleri (Streamlit'siz)
dashboard/app.py  Streamlit dashboard
dashboard/pages/  🎬 Demo sayfası
tests/            pytest (env, ajan, SARSA, uçurum, labirent, eğitim uçtan uca, demo, dashboard AppTest dahil)
docs/             ADR'ler, öğrenme notları, deney günlüğü ve deney scriptleri
docs/sunum/       slaytlar, slayt ve görsel üretim scriptleri, görseller (img/)
runs/             eğitim çıktıları (git'e girmez)
```

## Doküman haritası

| Yer | İçerik |
|---|---|
| [SPEC.md](SPEC.md) | v1'in (Faz 1) tam tanımı: hedef, kapsam, kararlar, tasarım, uygulama adımları |
| [docs/specs/faz-2.md](docs/specs/faz-2.md) | **Faz 2 (tamamlandı, 2026-12-22):** labirentler, ölçekleme ve keşif, canlı dashboard, SARSA |
| [docs/specs/faz-3-sunum.md](docs/specs/faz-3-sunum.md) | **Faz 3 (tamamlandı, 2026-12-24):** canlı demo, algoritma karşılaştırması, rapor, slaytlar |
| [docs/rapor.md](docs/rapor.md) | Sunum raporu: değerlendirme tablosunun 7 maddesi, kanıtlar ve konuşma metni |
| [docs/sunum/](docs/sunum/README.md) | Slaytlar (`sunum.pptx`) ve görseller; nasıl yeniden üretildikleri |
| [docs/learning/](docs/learning/) | **Buradan başlayın.** RL kavramlarının Türkçe açıklamaları |
| [docs/decisions/](docs/decisions/) | ADR'ler: her kararın bağlamı, seçenekleri ve sonuçları |
| [docs/experiments/](docs/experiments/) | Deney günlüğü: config, komut, sonuç, yorum |

**Öğrenme notları**, önerilen okuma sırasıyla:
1. [MDP](docs/learning/01-mdp.md): problemi RL diline çevirmek (durum, aksiyon, ödül, geçiş)
2. [BFS](docs/learning/05-bfs-baseline.md): doğru cevabı bilen hakem
3. [Ödül tasarımı](docs/learning/04-reward-design.md): ajana "en kısa yolu" nasıl söyleriz
4. [Q-learning](docs/learning/02-q-learning.md): güncelleme kuralı
5. [ε-greedy](docs/learning/03-epsilon-greedy.md): keşif ve sömürü dengesi
6. [Labirent üretimi](docs/learning/06-labirent-uretimi.md): DFS ile labirent ve döngüler (Faz 2)
7. [Keşif ve ölçekleme](docs/learning/07-kesif-ve-olcekleme.md): büyük haritada neyin pahalı olduğu, iyimser başlangıç (Faz 2)
8. [SARSA](docs/learning/08-sarsa.md): on-policy ve off-policy öğrenme, uçurum (Faz 2)
9. [ML tablosu ve RL](docs/learning/09-ml-tablosu-ve-rl.md): veri seti, ön işleme, eğitim/test ve metriklerin RL karşılıkları (Faz 3)

**Kararlar (ADR):**

| ADR | Konu |
|---|---|
| [0001](docs/decisions/0001-problem-ve-kapsam.md) | Problem ve kapsam |
| [0002](docs/decisions/0002-ortam-tasarimi.md) | Ortam tasarımı |
| [0003](docs/decisions/0003-algoritma-ve-basari-olcutu.md) | Algoritma ve başarı ölçütü |
| [0004](docs/decisions/0004-odul-tasarimi.md) | Ödül tasarımı |
| [0005](docs/decisions/0005-kesif-stratejisi.md) | Keşif stratejisi |
| [0006](docs/decisions/0006-harita-formati-ve-dogrulama.md) | Harita formatı ve doğrulama |
| [0007](docs/decisions/0007-arac-zinciri-ve-calistirma.md) | Araç zinciri ve çalıştırma |
| [0008](docs/decisions/0008-arayuz-streamlit-ve-gevsek-bag.md) | Arayüz: Streamlit ve gevşek bağ |
| [0009](docs/decisions/0009-dokumantasyon-dil-ve-calisma-sekli.md) | Dokümantasyon, dil, çalışma şekli |
| [0010](docs/decisions/0010-run-ciktisi-ve-event-akisi.md) | Run çıktısı ve event akışı |
| [0011](docs/decisions/0011-grafikler-ve-degerlendirme.md) | Grafikler ve değerlendirme |
| [0012](docs/decisions/0012-dashboard.md) | Dashboard |
| [0013](docs/decisions/0013-faz-2-kapsam-ve-sira.md) | Faz 2: kapsam, faz sırası, çalışma şekli |
| [0014](docs/decisions/0014-labirent-uretimi.md) | Labirent üretimi |
| [0015](docs/decisions/0015-olcekleme-ve-kesif.md) | Ölçekleme ve keşif: `q_init`, snapshot'ta greedy, deney tasarımı |
| [0016](docs/decisions/0016-canli-takip-ve-buyuk-haritalar.md) | Dashboard: canlı takip ve büyük haritalar |
| [0017](docs/decisions/0017-sarsa-ve-ucurum.md) | SARSA ve uçurum hücresi |
| [0018](docs/decisions/0018-canli-demo-sayfasi.md) | Canlı demo sayfası: bellekte eğitim ve ortak eğitim çekirdeği |
| [0019](docs/decisions/0019-degerlendirme-tablosu-eslemesi.md) | Değerlendirme tablosunun RL'ye eşlenmesi: veri seti, ön işleme, modeller |

**Deneyler:**
- [2026-12-17: İlk hiperparametre ayarı](docs/experiments/2026-12-17-ilk-hiperparametre-ayari.md). Kaç episode gerçekten gerekli? `decay_fraction` önemli mi?
- [2026-12-22: Ölçekleme ve keşif](docs/experiments/2026-12-22-olcekleme.md). Labirent büyüyünce ne pahalılaşıyor? `q_init` yardım ediyor mu?
- [2026-12-22: Uçurum, Q-learning ve SARSA](docs/experiments/2026-12-22-ucurum-sarsa.md). Teorinin üç öngörüsü 20 seed ile.
- [2026-12-22: Demo sayfası episode sayıları](docs/experiments/2026-12-22-demo-episodes.md). Her (boyut, döngü) seçeneği için 20/20 optimal veren episode sayısı.
- [2026-12-24: Algoritma karşılaştırması](docs/experiments/2026-12-24-algoritma-karsilastirma.md). Rastgele ajan, Q-learning, SARSA ve BFS; SARSA'nın 31×31'deki çöküşü ve nedeni.

## Lisans
[MIT](LICENSE)

## Kapsam dışı (sonraki fazlar)
v1'de ertelenen büyük gridler ve SARSA karşılaştırması Faz 2'de yapıldı. Faz 3 ders sunumuna ayrıldı. Hâlâ kapsam dışı olanlar ([SPEC](SPEC.md), [faz-2.md](docs/specs/faz-2.md), [faz-3-sunum.md](docs/specs/faz-3-sunum.md)):
- Stokastik geçişler (slip)
- Expected SARSA (SARSA'nın çöküşüne karşı doğal bir sonraki aday)
- Episode başına değişen hedef ya da harita
- DQN ile genelleme
- Çok noktalı rota (TSP/VRP)
