# rl-route-planning

> **EN:** Tabular Q-learning and SARSA agents that learn the shortest path from S to G on grid maps (2x2 to 8x8) and generated mazes (15x15, 31x31). Every result is checked against the exact BFS shortest path. Phase 2 adds a maze generator, a scaling / exploration experiment (optimistic initialisation) and the classic cliff walk comparing on-policy SARSA with off-policy Q-learning. Training writes a JSON-lines event log; a read-only Streamlit dashboard follows a run live, replays episodes and shows the Q-table. Python 3.11+, numpy, gymnasium, matplotlib, streamlit. Docs are in Turkish.
>
> ```powershell
> pip install -e .[dev]
> python -m routeplan.train --config configs/8x8.yaml
> python -m routeplan.evaluate --run runs/<id>      # exit 0 = optimal
> streamlit run dashboard/app.py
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
  train.py        eğitim CLI'ı
  plots.py        öğrenme eğrisi, politika okları, Q ısı haritası
  evaluate.py     değerlendirme CLI'ı
  runlog.py       dashboard için run okuma ve durum tespiti
dashboard/app.py  Streamlit dashboard
tests/            pytest (env, ajan, SARSA, uçurum, labirent, eğitim uçtan uca, dashboard AppTest dahil)
docs/             ADR'ler, öğrenme notları, deney günlüğü ve deney scriptleri
runs/             eğitim çıktıları (git'e girmez)
```

## Doküman haritası

| Yer | İçerik |
|---|---|
| [SPEC.md](SPEC.md) | v1'in (Faz 1) tam tanımı: hedef, kapsam, kararlar, tasarım, uygulama adımları |
| [docs/specs/faz-2.md](docs/specs/faz-2.md) | **Faz 2 (tamamlandı, 2026-12-22):** labirentler, ölçekleme ve keşif, canlı dashboard, SARSA |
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
- [2026-12-22: Ölçekleme ve keşif](docs/experiments/2026-12-22-olcekleme.md). Labirent büyüyünce ne pahalılaşıyor? `q_init` yardım ediyor mu?
- [2026-12-22: Uçurum, Q-learning ve SARSA](docs/experiments/2026-12-22-ucurum-sarsa.md). Teorinin üç öngörüsü 20 seed ile.

## Lisans
[MIT](LICENSE)

## Kapsam dışı (sonraki fazlar)
v1'de ertelenen büyük gridler ve SARSA karşılaştırması Faz 2'de yapıldı. Hâlâ kapsam dışı olanlar ([SPEC](SPEC.md), [faz-2.md](docs/specs/faz-2.md)):
- Stokastik geçişler (slip)
- Episode başına değişen hedef ya da harita (Faz 3)
- DQN ile genelleme (Faz 4)
- Çok noktalı rota (TSP/VRP)
