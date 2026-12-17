# rl-route-planning

> **EN:** A tabular Q-learning agent that learns the shortest path from S to G on fixed grid maps (2x2, 4x4, 8x8). Every result is checked against the exact BFS shortest path. Training writes a JSON-lines event log; a read-only Streamlit dashboard shows the metrics, replays the agent's episodes and shows the Q-table. Python 3.11+, numpy, gymnasium, matplotlib, streamlit. Docs are in Turkish.
>
> ```powershell
> pip install -e .[dev]
> python -m routeplan.train --config configs/8x8.yaml
> python -m routeplan.evaluate --run runs/<id>      # exit 0 = optimal
> streamlit run dashboard/app.py
> ```

Sabit bir grid haritasında başlangıçtan (**S**) hedefe (**G**) en kısa yolu **tabular Q-learning** ile öğrenen bir ajan. Ajanın bulduğu yol, BFS ile hesaplanan gerçek en kısa yolla birebir karşılaştırılır. Proje aynı zamanda bir RL öğrenme çalışmasıdır. Her kararın gerekçesi, her kavramın açıklaması ve her deneyin sonucu Türkçe olarak [docs/](docs/) altında bulunur.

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
Eğitim sonunda terminale şunlar yazılır: ASCII politika haritası (`^ > v <`), greedy yol ve özet. Her eğitim yeni bir run dizini oluşturur: `runs/<YYYYmmdd-HHMMSS>_<config>/`.

| Dosya | İçerik |
|---|---|
| `config.yaml` | Kullanılan config (varsayılanlar doldurulmuş hâli) |
| `events.jsonl` | Satır başına bir olay: `run_start`, her `episode`, `snapshot` (yol + Q), `run_end` |
| `q_table.npy` | Öğrenilen Q-table (durum × aksiyon) |
| `metrics.json` | Son metrikler, greedy yol, `optimal` bayrağı |
| `learning_curve.png` | Return, adım ve ε eğrileri |
| `policy.png` | Her hücrede greedy aksiyon oku ve greedy yol |
| `q_heatmap.png` | Hücre başına max-Q ısı haritası |

Çıkış kodları:

| Kod | Anlamı |
|---|---|
| 0 | Eğitim bitti. Sonuç optimal değilse yine 0 döner, ama uyarı basılır. |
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
| 📈 Metrikler | Durum, ilerleme, BFS ve greedy uzunluğu. Return / adım / başarı oranı / ε grafikleri |
| ▶️ Yol oynatma | Seçilen snapshot episode'unda ajanın yolu, grid üzerinde adım adım (oynat düğmesi) |
| 🔢 Q | Snapshot'taki Q-table, politika okları, max-Q ısı haritası, o andaki greedy yolun BFS ile karşılaştırması |
| ⚖️ Karşılaştır | En fazla 8 run'ın eğrileri tek grafikte. Episode ekseni normalize edilebilir |

<!-- Ekran görüntüsü yeri: dashboard açıkken bir görüntü alıp docs/images/dashboard.png olarak kaydedin ve aşağıdaki satırın yorumunu kaldırın. -->
<!-- ![Dashboard](docs/images/dashboard.png) -->

> Not: Bu haritalarda eğitim bir saniyenin altında bittiği için "canlı" izlenecek bir şey kalmaz. Öğrenme süreci snapshot'lara kaydedilir ve **Yol oynatma** ile **Q** sekmelerinden sonradan izlenir ([ADR 0012](docs/decisions/0012-dashboard.md)).

### Config
```yaml
map: maps/4x4.txt            # ASCII harita: S başlangıç, G hedef, # duvar, . boş
seed: 42                     # aynı config + seed → birebir aynı q_table.npy
episodes: 250
alpha: 0.1                   # öğrenme oranı
gamma: 0.99                  # indirim faktörü
epsilon: {start: 1.0, end: 0.05, decay_fraction: 0.7}   # ε, eğitimin %70'inde 0.05'e iner
rewards: {goal: 1.0, step: -0.01, wall: -0.1}
max_steps_factor: 4          # episode sınırı = 4 · H · W adım
snapshot_every: 10           # bu aralıkla yol + Q kaydedilir (dashboard bunları oynatır)
```
Yazılmayan anahtarlar varsayılan değerini alır. Bilinmeyen bir anahtar (ör. yazım hatası `episods`) hata verir. Kendi haritanızı `maps/` altına ekleyebilirsiniz. Eğitimden önce şunlar kontrol edilir: satırlar eşit uzunlukta, tam olarak bir S ve bir G var, S'den G'ye yol var.

## Proje yapısı
```
configs/          2x2 / 4x4 / 8x8 eğitim config'leri
maps/             ASCII haritalar
src/routeplan/
  maps.py         harita okuma ve doğrulama (GridMap)
  bfs.py          BFS en kısa yol (doğruluk referansı)
  env.py          GridWorldEnv (gymnasium.Env)
  agent.py        QLearningAgent, EpsilonSchedule
  events.py       events.jsonl yazma / artımlı okuma
  train.py        eğitim CLI'ı
  plots.py        öğrenme eğrisi, politika okları, Q ısı haritası
  evaluate.py     değerlendirme CLI'ı
  runlog.py       dashboard için run okuma ve durum tespiti
dashboard/app.py  Streamlit dashboard
tests/            pytest (env, ajan, eğitim uçtan uca, dashboard AppTest dahil)
docs/             ADR'ler, öğrenme notları, deney günlüğü
runs/             eğitim çıktıları (git'e girmez)
```

## Doküman haritası

| Yer | İçerik |
|---|---|
| [SPEC.md](SPEC.md) | v1'in (Faz 1) tam tanımı: hedef, kapsam, kararlar, tasarım, uygulama adımları |
| [docs/specs/faz-2.md](docs/specs/faz-2.md) | **Faz 2 (devam ediyor):** labirentler, ölçekleme ve keşif, canlı dashboard, SARSA |
| [docs/learning/](docs/learning/) | **Buradan başlayın.** RL kavramlarının Türkçe açıklamaları |
| [docs/decisions/](docs/decisions/) | ADR'ler: her kararın bağlamı, seçenekleri ve sonuçları |
| [docs/experiments/](docs/experiments/) | Deney günlüğü: config, komut, sonuç, yorum |

**Öğrenme notları**, önerilen okuma sırasıyla:
1. [MDP](docs/learning/01-mdp.md): problemi RL diline çevirmek (durum, aksiyon, ödül, geçiş)
2. [BFS](docs/learning/05-bfs-baseline.md): doğru cevabı bilen hakem
3. [Ödül tasarımı](docs/learning/04-reward-design.md): ajana "en kısa yolu" nasıl söyleriz
4. [Q-learning](docs/learning/02-q-learning.md): güncelleme kuralı
5. [ε-greedy](docs/learning/03-epsilon-greedy.md): keşif ve sömürü dengesi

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

**Deneyler:**
- [2026-12-17: İlk hiperparametre ayarı](docs/experiments/2026-12-17-ilk-hiperparametre-ayari.md). Kaç episode gerçekten gerekli? `decay_fraction` önemli mi?

## Lisans
[MIT](LICENSE)

## Kapsam dışı (sonraki fazlar)
Bunlar v1'de bilerek yapılmadı ([SPEC](SPEC.md), ADR 0001):
- 16x16 ve üstü gridler
- SARSA ile karşılaştırma
- Stokastik geçişler (slip)
- Rastgele haritalar ve DQN ile genelleme
- Çok noktalı rota (TSP/VRP)
