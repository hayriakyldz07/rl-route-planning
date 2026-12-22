# Faz 2 — Labirentler, ölçekleme ve keşif, canlı dashboard, SARSA

> v1'in devamıdır. v1'in tanımı [SPEC.md](../../SPEC.md) dosyasındadır ve değiştirilmez. Bu belgede yazmayan her şey v1'deki gibi kalır.
> Kararlar 2026-12-17'de dört soru turunda kullanıcıyla birlikte alındı.
> **Durum:** tamamlandı (2026-12-22). Üç başarı kriteri de sağlandı. Uygulamada ortaya çıkan farklar ADR'lerin "Uygulama notları" bölümlerinde: labirent config'leri 800 / 2000 episode ([ADR 0015](../decisions/0015-olcekleme-ve-kesif.md)), uçurum config'leri 5000 episode ve öngörü (b)'nin "kenar adımı" tanımı ([ADR 0017](../decisions/0017-sarsa-ve-ucurum.md)).
> **Sonraki faz:** [Faz 3 — Sunum](faz-3-sunum.md). Faz 2'nin "Open questions" bölümündeki Faz 3–4 planı (rastgele hedef, DQN) ertelendi. Önce ders sunumu hazırlanıyor.

## Goal
Tabular Q-learning'in **büyük haritalarda nasıl ölçeklendiğini** ve **keşif probleminin** nasıl büyüdüğünü ölçmek. Bunun için:
- Otomatik üretilen 15x15 ve 31x31 labirentler kullanılır.
- Eğitim, dashboard'dan **canlı** izlenir.
- Son adımda on-policy (SARSA) ile off-policy (Q-learning) öğrenme farkı, klasik uçurum haritasında gösterilir.

Öğrenme hedefleri:
- Keşif problemi ve iyimser başlangıç.
- Ölçeklenmenin maliyeti.
- Labirent üretimi.
- On-policy / off-policy farkı.

**Başarı kriteri:**
1. Her labirent config'inde (seed 42) greedy yol == BFS uzunluğu.
2. Ölçekleme deneyinde seçilen episode sayısı ile 5 labirent × 4 seed = 20/20 başarı.
3. Uçurum deneyinde teorinin üç öngörüsü 20 seed ile doğrulanır (Karar #19).

## Scope
- **Kapsamda:**
  - Labirent üretici CLI (`routeplan.mazegen`), ayarlanabilir döngü oranı ile
  - `maps/maze-15x15-*.txt`, `maps/maze-31x31-*.txt` ve config'leri
  - `q_init` (iyimser başlangıç) config parametresi
  - Her snapshot'ta greedy yol ölçümü
  - Ölçekleme deneyi: boyut × `loop_ratio` × `q_init`
  - Dashboard: canlı takip, ziyaret yoğunluğu görünümü, büyük harita ayarları, greedy–BFS eğrisi
  - SARSA, `~` uçurum hücresi, 4x12 uçurum haritası ve deneyi
  - Testler, ADR'ler (0013+), öğrenme notları 06–08, deney günlükleri
- **Kapsam dışı (Faz 2):**
  - Slip (stokastik geçiş)
  - Dikdörtgen labirent
  - Dashboard'dan eğitim başlatma (ADR 0008 geçerli)
  - Episode başına değişen hedef ya da harita (Faz 3–4)
  - DQN
  - Yeni bağımlılık
  - 31x31'in pytest'te eğitilmesi

## Decisions
| # | Karar | Seçim | Neden / reddedilenler |
|---|---|---|---|
| 1 | Doküman | Ayrı dosya `docs/specs/faz-2.md`. `SPEC.md` buraya link verir | v1 kapanmış bir kayıt olarak kalır |
| 2 | Labirentte döngü | Var. Mükemmel labirent üretilir, sonra ara duvarların `loop_ratio` kadarı kaldırılır | Tek yollu labirentte "en kısa yol" = "yol" olur. Kullanıcı daha az duvar istedi |
| 3 | `loop_ratio` | Varsayılan **0.05**. Deneyde 0 / 0.05 / 0.25 karşılaştırılır | Duvar yoğunluğunun öğrenmeye etkisi ölçülerek görülür. İlk karar 0.25 idi (deneyde 0 / 0.25 / 0.5). Adım 2'deki ölçümde 0.25, 31x31'de en kısa yolu neredeyse düz çizgiye indirdi (ort. 63, Manhattan 60). Bu yüzden kullanıcı onayıyla 0.05'e düşürüldü (ort. 106). Bkz. ADR 0014 |
| 4 | Kaldırılabilir duvar | Sadece iki koridoru ayıran **ara duvarlar**. Köşe direkleri `(tek, tek)` hiç kaldırılmaz | Labirent dokusu korunur. 0.5'te bile açık bir alana dönmez |
| 5 | Üretim yeri | Ayrı CLI, `maps/` altına `.txt` yazar | env/train/dashboard değişmeden çalışır. Labirent gözle okunur. Config içinde üretim reddedildi |
| 6 | Algoritma | Recursive backtracker (iteratif DFS, seed'li) | Uzun kıvrımlı koridorlar keşfi zorlaştırır. Anlatması kolay. Prim reddedildi (kısa çıkmazlar) |
| 7 | Boyutlar | **15x15, 31x31**. Sadece kare, N tek sayı | Algoritma tek boyut ister. Grid kenarı zaten duvar, dış çerçeve gerekmez. Çift boyutta son satır düzensiz kalır |
| 8 | S / G | S = sol üst `(0,0)`, G = sağ alt `(N−1,N−1)` | Basit, okunaklı, her labirentte aynı |
| 9 | Dosya adı | `maze-{N}x{N}-s{seed}-l{100·loop_ratio:02d}.txt`. Dosya varsa `--force` olmadan hata | Parametreler dosya adında kayıtlı kalır, harita formatı değişmez. Üzerine yazma kuralı run dizinindekiyle aynı |
| 10 | Başarı | Greedy == BFS (seed 42). Sağlamlık için 5 labirent × 4 ajan seed'i | Tek labirentte 20 seed, sonucu o labirente özgü bırakır |
| 11 | Keşif çaresi | `q_init` config parametresi (Q-table bu değerle başlar). Varsayılan 0 | İyimser başlangıç sistematik keşif sağlar. 0 olunca v1 sonuçları birebir aynı kalır |
| 12 | `max_steps` | 4·H·W, değişmez (31x31 → 3844) | Ölçülen hız ~185k adım/sn. Uzun episode'lar en fazla saniyeler sürer |
| 13 | Snapshot'ta greedy | Her snapshot'a greedy yol uzunluğu eklenir. **Ayrı RNG** kullanılır | "Politika ne zaman optimal oldu?" sorusu doğrudan görülür. Eğitimin RNG akışı değişmez, tekrar üretilebilirlik korunur |
| 14 | Snapshot boyutu | Q tam hassasiyette. `snapshot_every` ile run başına ~40–50 snapshot | 31x31 için ~5–6 MB `events.jsonl`. Yuvarlama reddedildi (son snapshot == `q_table.npy` testi bozulurdu) |
| 15 | Canlı takip | Dashboard'da "Canlı takip" anahtarı (varsayılan açık). Açıkken en son snapshot gösterilir: **ziyaret yoğunluğu + greedy yol, animasyonsuz** | 31x31'de bir episode ~3844 adım. Animasyon ~10 dk sürer ve 2 sn'lik yenileme onu keser |
| 16 | Büyük harita görünümü | Hücre boyutu grid'e göre küçülür. N > 15'te ısı haritasında sayı yazılmaz | 961 hücreye yazılan sayı okunmaz |
| 17 | SARSA | Faz 2'nin **son, bağımsız adımı**. `algorithm: q_learning \| sarsa` (varsayılan `q_learning`) | Önceki adımlara bağlı değil, gerekirse çıkarılabilir |
| 18 | Uçurum | `~` hücresi. Basınca `rewards.cliff` (vars. **−1**) ceza ve **S'ye dönüş**, episode devam eder. BFS ve doğrulama uçurumu geçilmez sayar | Sutton & Barto'daki klasik kural. Adım cezasıyla oranı kitaptaki gibi 100:1. BFS uçurumdan geçerse yanlış hakem olur |
| 19 | Uçurum deneyi | 4x12 harita, **sabit ε = 0.1**, 20 seed. Ölçüt teorinin 3 öngörüsü: (a) Q-learning greedy == BFS (kenardan gider), (b) SARSA'nın greedy yolu daha uzun ve uçuruma bitişik sıradan geçmez, (c) eğitim boyunca SARSA'nın ortalama return'ü daha yüksek ve düşme sayısı daha az | ε → 0 olunca iki yöntemin farkı kaybolur. "Greedy == BFS" bu deneyde ölçüt olamaz: SARSA'nın uzun yolu bir hata değil, dersin kendisi |
| 20 | Bağımlılık | Yeni bağımlılık yok. Deney paralelliği stdlib `concurrent.futures` ile | Kurulum değişmez |
| 21 | Test | 15x15 e2e eğitimi pytest'te. 31x31 sadece deneyde ve elle | pytest hızlı kalır |
| 22 | Çalışma şekli | v1 #21 aynen: her adımdan sonra dur, açıkla, dokümanı yaz, onay al | Öğrenme hedefi |
| 23 | Adım sırası | Dashboard canlı görünümü **deneyden önce** | Kullanıcı 31x31 eğitimlerini ilk çalıştırdığında canlı izleyebilir |

## Design

### Yeni ve değişen dosyalar
```
docs/specs/faz-2.md                       # bu belge
src/routeplan/mazegen.py                  # YENİ: generate_maze(), CLI
src/routeplan/maps.py                     # ~ karakteri, GridMap.cliffs
src/routeplan/bfs.py                      # uçurumu geçilmez sayar
src/routeplan/env.py                      # uçurum dinamiği, rewards.cliff, info["fell"]
src/routeplan/agent.py                    # q_init, SARSA güncellemesi, greedy_path(rng=...)
src/routeplan/train.py                    # yeni config anahtarları, snapshot'ta greedy, episode'da falls
src/routeplan/plots.py, runlog.py         # q_init farkındalığı, uçurum rengi, büyük grid
dashboard/app.py                          # canlı takip, yoğunluk görünümü, greedy–BFS eğrisi
maps/maze-15x15-s1-l05.txt  maps/maze-31x31-s1-l05.txt  maps/cliff-4x12.txt
configs/maze-15x15.yaml  configs/maze-31x31.yaml  configs/cliff-q.yaml  configs/cliff-sarsa.yaml
docs/experiments/scripts/scaling_sweep.py  docs/experiments/scripts/cliff_compare.py
docs/learning/06-labirent-uretimi.md  07-kesif-ve-olcekleme.md  08-sarsa.md
docs/decisions/0013-...md  (konuya göre)
tests/test_mazegen.py  test_cliff.py  test_sarsa.py  (+ mevcut testlere eklemeler)
```

### Labirent üretici (`mazegen.py`)
- `generate_maze(size, seed, loop_ratio=0.05) -> list[str]`. Koşullar: `size` tek sayı ve ≥ 3, `0 ≤ loop_ratio ≤ 1`. Aksi hâlde `ValueError`.
- **Odalar** `(çift, çift)` hücrelerdir, her kenarda `(size+1)/2` tane. **Ara duvarlar** `(çift, tek)` ve `(tek, çift)` hücrelerdir. **Direkler** `(tek, tek)` hücrelerdir. Başlangıçta oda dışındaki her şey duvardır.
- **DFS:** `(0,0)`'dan başlar, `numpy.random.default_rng(seed)` ile komşular karıştırılır. İteratif yığın kullanılır (31x31'de özyineleme derinliği sorun olmasın). Ziyaret edilmemiş komşu odaya geçerken aradaki duvar kaldırılır.
- **Döngüler:** DFS'ten sonra kalan ara duvarlardan `round(loop_ratio · adet)` tanesi aynı RNG ile rastgele seçilip kaldırılır. Direklere dokunulmaz.
- S = `(0,0)`, G = `(size−1, size−1)`. İkisi de odadır.
- Çıktı `parse_map` ile doğrulanır (yol garantilidir, yine de kontrol edilir).
- Aynı `(size, seed, loop_ratio)` her zaman aynı haritayı üretir.
- CLI: `python -m routeplan.mazegen --size 15 --seed 1 [--loop-ratio 0.05] [--out-dir maps] [--force]`. Yazdığı dosya yolunu, BFS uzunluğunu, serbest hücre sayısını ve ASCII haritayı basar. Çıkış kodları: 0 başarılı, 2 hatalı argüman ya da var olan dosya.

### Harita ve env değişiklikleri (uçurum)
- `VALID_CHARS`'a `~` eklenir. `GridMap.cliffs: frozenset[Cell]` (varsayılan boş).
- BFS ve `GridMap.neighbors` uçurumu **geçilmez** sayar. `parse_map`'teki "S→G yolu var mı" kontrolü de buna göre yapılır.
- `env.step` sırası:
  1. Hedef hücre duvar veya sınırsa ajan yerinde kalır, `r = wall`.
  2. Hedef hücre uçurumsa `r = cliff`, ajan S'ye döner, `info["fell"] = True`, `terminated = False`.
  3. Hedef hücre G ise `r = goal`, `terminated = True`.
  4. Diğer durumlarda `r = step`.
  5. Adım sayısı `max_steps`'e ulaştıysa `truncated = True`.
- `Rewards` `cliff` alanını kazanır (varsayılan −1.0). Uçurumsuz haritalarda hiçbir şey değişmez.
- `render_ascii` ve `to_lines` `~`'yi korur.

### Ajan
- `QLearningAgent(..., q_init=0.0)`: `Q = full((n_states, 4), q_init)`.
- Terminal durumun (G) Q satırı hiç kullanılmaz (bootstrap `terminated` ile sıfırlanır). Bu yüzden `q_init` hedefe yanlış bir değer taşımaz.
- **"Hiç güncellenmemiş" tanımı:** satırın bütün değerleri `== q_init`. `policy_ascii`, `policy_arrows` ve dashboard Q tablosu bu tanımı kullanır (`q_init` run'ın config'inden okunur).
- **SARSA:** `update_sarsa(s, a, r, s', a', terminated)`: `Q[s,a] += α·(r + γ·Q[s',a']·(1−terminated) − Q[s,a])`.
  - `run_episode(..., algorithm)` SARSA'da hamle sırasını değiştirir: önce `a` seçilir; her adımda `s'` gelince `a'` ε-greedy ile seçilir, güncelleme yapılır, sonra `a ← a'`.
  - Truncation durumunda da `a'` seçilir ve bootstrap yapılır (v1'deki truncation kuralı).
- `greedy_path(env, rng=None)`: `rng` verilirse eşitlik kırma o RNG ile yapılır, ajanın eğitim RNG'si tüketilmez. Eğitim sonundaki greedy (metrics) v1'deki gibi ajanın RNG'siyle kalır. Böylece v1 run'ları birebir aynı üretilir.

### Config ve event değişiklikleri
```yaml
map: maps/maze-15x15-s1-l05.txt
seed: 42
episodes: 3000            # ilk tahmin, ölçekleme deneyiyle ayarlanır
algorithm: q_learning     # YENİ: q_learning | sarsa
q_init: 0.0               # YENİ: iyimser başlangıç (ör. 1.0)
alpha: 0.1
gamma: 0.99
epsilon: {start: 1.0, end: 0.05, decay_fraction: 0.7}   # uçurum deneyinde start = end = 0.1
rewards: {goal: 1.0, step: -0.01, wall: -0.1, cliff: -1.0}   # cliff YENİ
max_steps_factor: 4
snapshot_every: 75        # run başına ~40–50 snapshot olacak şekilde
```
- Eski config'ler değişmeden çalışır (yeni anahtarların varsayılanları v1 davranışını verir).
- `episode` olayına `falls` (int) eklenir.
- `snapshot` olayına `greedy_length` ve `greedy_reached_goal` eklenir. Ayrı RNG: `default_rng([seed, 1])`.
- Eski run'larda bu alanlar yoktur. Okuyucular (dashboard, runlog) bu durumda ilgili görünümü göstermez, hata vermez.

### Dashboard
- **Canlı takip** anahtarı kenar çubuğunda yer alır, varsayılan açık. Sadece seçili run `running` iken etkilidir. Açıkken:
  - Yol oynatma ve Q sekmeleri **en son snapshot**'ı gösterir. Snapshot slider'ı gizlenir.
  - Yol oynatma **ziyaret yoğunluğu** görünümündedir: hücre başına giriş sayısı tek tonlu mavi skalada gösterilir. Üzerine o snapshot'taki greedy yol çizilir. Animasyon yoktur.
- Canlı takip kapalıyken veya run bitmişken Yol oynatma'da görünüm seçimi yapılır: "Adım adım" (v1'deki animasyon) / "Ziyaret yoğunluğu".
- **Hücre boyutu:** `clamp(480 / max(H, W), 14, 64)` px.
- N > 15'te `q_heatmap(annotate=False)`.
- Uçurum hücreleri bütün grid görünümlerinde (HTML ve matplotlib) ayrı bir renk ve `~` işaretiyle gösterilir.
- **Metrikler** sekmesine "Greedy yol uzunluğu (snapshot'larda)" grafiği eklenir. BFS yatay çizgi olarak gösterilir. Hedefe varılamayan snapshot'lar `max_steps` hizasında ayrı işaretle çizilir, tooltip'te "hedefe varamadı" yazar.
- Uçurumlu run'larda Metrikler'e "düşme sayısı" grafiği eklenir.
- Karşılaştır sekmesine "Düşme sayısı (ortalama)" ve "Greedy yol uzunluğu" ölçüleri eklenir.

### Deneyler
- **Ölçekleme** (`scaling_sweep.py`):
  - Boyut {15, 31} × `loop_ratio` {0, 0.05, 0.25} × `q_init` {0, 1.0}.
  - Her kombinasyon için 5 labirent (maze seed 1–5) × 4 ajan seed'i (0–3). Labirentler geçici dizine üretilir, `maps/`'e yazılmaz.
  - Her run yeterince uzun bir eğitimle bir kez çalışır. Greedy her k episode'da kontrol edilir. Kaydedilenler:
    - **İlk optimal episode** ve **kalıcı optimal episode** (sonrasında hiç bozulmadığı ilk an)
    - süre
    - son durumda başarı
  - Paralel çalışır (`ProcessPoolExecutor`).
  - Not: ε takvimi toplam episode'a bağlı olduğundan "X'te optimal oldu", "X episode yeter" anlamına gelmez. Seçilen config değeri bu yüzden ayrıca 20 run ile doğrulanır.
- **Uçurum** (`cliff_compare.py`): `cliff-q` ve `cliff-sarsa` config'leri 20 seed ile çalıştırılır. Karar #19'daki (a), (b), (c) ölçülür ve tabloya dökülür.

## Edge cases
- `mazegen`'e çift ya da < 3 boyut, `loop_ratio` ∉ [0,1] verilirse veya dosya varsa (`--force` yoksa) → açık hata, çıkış kodu 2.
- `loop_ratio = 0` → mükemmel labirent: tek yol, BFS yolu = tek yol.
- `loop_ratio = 1` → bütün ara duvarlar kalkar, sadece direkler kalır. Geçerli bir harita olur.
- `q_init ≠ 0` iken hiç ziyaret edilmeyen hücre → `?` gösterilir. Ok çizilmez.
- Uçurumdan S'ye ışınlanma → adım sayılır, `max_steps`'e dahildir. S'nin hemen yanındaki uçuruma tekrar tekrar düşmek episode'u truncate edebilir.
- S veya G'nin uçurum olması zaten imkânsızdır (tek karakter). S'den G'ye uçurumsuz yol yoksa → `MapError`.
- SARSA'da `terminated` olduğunda `a'` seçilmez. Truncation'da seçilir.
- Eski run'lar (`greedy_length` ya da `falls` yok) → dashboard ilgili grafiği atlar.
- Canlı takip açıkken run biterse → bir kez tam sayfa yenilenir (ADR 0012), görünüm normal moda döner.
- 31x31'de `events.jsonl` ~5–6 MB olur. Dashboard'un artımlı okuması bunu bir kez okur, sonra sadece yeni satırları okur.
- Uçurum deneyinde `train` "NOT OPTIMAL" uyarısı verebilir, `evaluate` de 1 dönebilir. SARSA için bu **beklenen** sonuçtur. Deney ölçütü #19'dur. CLI davranışı değişmez.
- Aynı config + seed → aynı `q_table.npy` (q_init, SARSA ve uçurum dahil).

## Implementation steps
Her adımdan sonra: testler çalıştırılır, kod açıklanır, ADR/öğrenme notu yazılır, **kullanıcı onayı beklenir**.

1. **Doküman iskeleti:** bu belge, `SPEC.md`'den link, Faz 2 ADR'leri (Decisions tablosundaki kararlar konuya göre gruplanır, 0013'ten itibaren).
2. **Labirent üretici:** `mazegen.py`, `maps/maze-15x15-s1-l05.txt`, `maps/maze-31x31-s1-l05.txt`, `tests/test_mazegen.py`. Testler: determinizm, boyut ve argüman hataları, `loop_ratio` = 0'da tek yol (serbest hücre sayısı = 2·oda − 1), direklere dokunulmaması, S/G konumu, `parse_map` doğrulaması. Not: `06-labirent-uretimi.md`.
3. **`q_init` + snapshot'ta greedy:** `agent.py`, `train.py`, `plots.py`, `runlog.py` güncellemeleri. `configs/maze-15x15.yaml` ve `maze-31x31.yaml` (ilk tahmin). Testler: `q_init` başlangıcı, "güncellenmemiş" tanımı, snapshot'larda greedy alanları, **v1 config'leriyle `q_table.npy` birebir aynı** (regresyon), 15x15 e2e.
4. **Dashboard:** canlı takip, ziyaret yoğunluğu, büyük grid ayarları, greedy–BFS grafiği, eski run uyumu. AppTest: canlı run, 15x15 run, eski formatlı run. 31x31 elle eğitilip canlı izlenir.
5. **Ölçekleme deneyi:** `scaling_sweep.py`, deney günlüğü, config episode sayılarının ayarlanması ve 20 run ile doğrulanması. Not: `07-kesif-ve-olcekleme.md`.
6. **SARSA + uçurum:** `maps.py`/`bfs.py`/`env.py` uçurum desteği, `update_sarsa`, `algorithm` anahtarı, `maps/cliff-4x12.txt`, `configs/cliff-*.yaml`, `cliff_compare.py`, deney günlüğü. Testler: uçurum dinamiği, BFS'in uçurumdan kaçınması, SARSA tek güncellemesinin elle hesaplanan değeri, SARSA determinizmi. Not: `08-sarsa.md`. Dashboard'a düşme grafiği. Faz sonunda paket sürümü 0.2.0 olur, README güncellenir.

## Verification
- `pytest -q` → tümü geçmeli (v1 testleri dahil, değişmeden).
- **Regresyon:** v1'in üç config'i Faz 2 kodu ile eğitildiğinde, aynı kodla v1 sırasında üretilen `q_table.npy` ile `array_equal` olmalı. Referans değerler Adım 3'ten önce kaydedilir.
- Elle kontrol:
  ```
  python -m routeplan.mazegen --size 15 --seed 1
  python -m routeplan.mazegen --size 31 --seed 1
  python -m routeplan.train --config configs/maze-15x15.yaml
  python -m routeplan.train --config configs/maze-31x31.yaml     # dashboard canlı takip ile izlenir
  python -m routeplan.evaluate --run runs/<her biri>             # exit 0
  python docs/experiments/scripts/scaling_sweep.py
  python docs/experiments/scripts/cliff_compare.py               # #19 (a)(b)(c) sağlanmalı
  streamlit run dashboard/app.py
  ```

## Open questions
- **31x31 öğrenemezse:** `q_init` ve daha uzun ε takvimi de yetmezse sonuç deney günlüğüne olduğu gibi yazılır. Kullanıcıyla birlikte karar verilir: daha fazla episode, `max_steps` artışı ya da boyutun düşürülmesi.
- **Deney süresi:** Kaba tahmin şöyle: 31x31 kombinasyonları run başına ~30 sn × 120 run ≈ 1 saat (tek çekirdekte). Paralel çalıştırmayla kısalır. İlk ölçümden sonra episode bütçesi ve k aralığı ayarlanır.
- **Sonraki fazlar:**
  - Faz 3: episode başına rastgele hedef (durum = konum + hedef, tabular)
  - Faz 4: rastgele engeller + DQN, eğitim/test haritası ayrımı
  - Daha sonra: slip ve value iteration
