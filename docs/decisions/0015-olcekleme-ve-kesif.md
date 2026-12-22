# 0015 — Ölçekleme ve keşif: q_init, snapshot'ta greedy ölçümü, deney tasarımı

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili Faz 2 kararları:** #10–#14 ([faz-2.md](../specs/faz-2.md))

## Bağlam
v1 deneyi ([2026-12-17](../experiments/2026-12-17-ilk-hiperparametre-ayari.md)) üç şey gösterdi:
- 8x8'de 100 episode yetiyor.
- Hızlı öğrenmenin bir sebebi "örtük iyimserlik" (Q=0 + negatif adım ödülü).
- Öğrenme eğrisindeki adım sayısı politikanın kalitesini göstermiyor, çünkü ε'lu davranışı ölçüyor.

Büyük labirentte ajan hedefe rastgele dolaşarak çok zor rastlar. Hedefe varana kadar +1 ödülünden hiçbir şey öğrenemez. Bu **keşif problemidir** ve Faz 2'nin ölçmek istediği şey budur.

## Seçenekler
**Keşif yetmezse:**
1. **Sadece ε takvimini uzatmak.** Rastgele keşif büyük haritada yavaş kalabilir.
2. **İyimser başlangıç `q_init` (seçildi).** [ADR 0005](0005-kesif-stratejisi.md)'te ertelenen seçenek 3 burada açılıyor. Q-table, gerçekçi değerlerin üstünde bir değerle (ör. 1.0) başlar. Denenmemiş her hamle "harika olabilir" görünür, ajan onları sistematik olarak dener.
3. **UCB, sayım tabanlı bonus.** Daha karmaşık. Faz 2 için gereksiz.

**"Politika ne zaman optimal oldu?" nasıl ölçülür:**
1. Sadece eğitim sonunda greedy (v1). Ne zaman olduğunu söylemez.
2. **Her snapshot'ta greedy rollout (seçildi).** Ucuz: bir rollout en fazla `max_steps` adım.

**Deney tekrarı:**
1. Tek labirent × 20 seed. Sonuç o labirente özgü kalabilir.
2. **5 labirent × 4 ajan seed'i (seçildi).**

## Karar
- **`q_init`:** config parametresi, varsayılan 0.0. 0 iken davranış v1 ile birebir aynıdır.
- **"Hiç güncellenmemiş durum" tanımı:** "satır tamamen 0" yerine "satırın bütün değerleri `q_init`'e eşit" olur. Yoksa `q_init ≠ 0` iken `?` işaretleri kaybolur ve ziyaret edilmemiş hücrelerde anlamsız oklar çizilir.
- **Snapshot'ta greedy:** her snapshot'a `greedy_length` ve `greedy_reached_goal` eklenir. Bu rollout, eşitlik kırmada **ayrı bir RNG** (`default_rng([seed, 1])`) kullanır. Ajanın eğitim RNG'si tüketilseydi, snapshot eklemek eğitimin kendisini değiştirirdi. v1 config'leri bu yüzden birebir aynı `q_table.npy`'yi üretmeye devam eder (regresyon testi).
- **`max_steps`:** 4·H·W formülü değişmez (31x31'de 3844).
- **Snapshot boyutu:** Q tam hassasiyette kalır. `snapshot_every`, run başına ~40–50 snapshot olacak şekilde seçilir. Bu, 31x31'de ~5–6 MB `events.jsonl` demek. Yuvarlama reddedildi, çünkü "son snapshot == `q_table.npy`" eşitliği bozulurdu.
- **Başarı ölçütü:** v1 ile aynı. Config'in seed'iyle (42) greedy == BFS olmalı. Sağlamlık için 5 labirent × 4 seed = 20/20 aranır.
- **Deney ölçümü:** her kombinasyon (boyut × `loop_ratio` × `q_init`) için tek uzun bir eğitim yapılır ve şunlar kaydedilir:
  - ilk optimal episode
  - kalıcı optimal episode
  - süre

  Episode sayılarını tek tek taramak 31x31'de saatler sürerdi. ε takvimi toplam episode'a bağlı olduğu için "X'te optimal oldu", "X episode yeter" demek değildir. Seçilen config değeri bu yüzden ayrıca 20 run ile doğrulanır.

## Uygulama notları (Faz 2, Adım 3)
- **Ayrı RNG:** snapshot ölçümünde `default_rng([seed, 1])` kullanılır. `act`, `greedy_action`, `greedy_path` ve `run_episode` isteğe bağlı bir `rng` alır. Verilmezse ajanın kendi RNG'si kullanılır (v1 davranışı). Test, dışarıdan RNG verildiğinde ajanın RNG durumunun hiç değişmediğini doğruluyor.
- **Eğitim sonundaki greedy** (`metrics.json`) v1'deki gibi ajanın kendi RNG'siyle hesaplanır. Bu, eğitimden sonra çalıştığı için Q-tablosunu etkilemez. v1 metrikleri de aynı kalır.
- **Regresyon referansı:** v1'in üç config'inin Q-tabloları, Faz 2 kodu yazılmadan önce `tests/data/v1_q_tables/` altına kaydedildi. `tests/test_regression_v1.py` bunlarla `array_equal` karşılaştırması yapar.
- **Uyum:** `q_init`, `metrics.json`'a da yazılır. `evaluate` ve `runlog` eski run'larda (`q_init` yok) 0.0 varsayar.
- **İlk ölçüm (seed 42):**

  | Harita | Episode | Süre | Greedy ilk optimal (snapshot aralığıyla) |
  |---|---|---|---|
  | 15x15 | 3000 | 2.3 sn | 375. episode |
  | 31x31 | 10000 | 14.8 sn | 250. episode (ilk snapshot) |

  31x31'in `events.jsonl`'u 3.6 MB. Bu rakamlar config'lerdeki episode sayılarının yine çok cömert olduğunu gösteriyor. Asıl ayar Adım 5'teki deneyde yapılacak.

## Uygulama notları (Faz 2, Adım 5)
- **Script:** [`scaling_sweep.py`](../experiments/scripts/scaling_sweep.py). Labirentler `generate_maze` ile bellekte üretilir. Spec'teki "geçici dizin"e gerek kalmadı ve sonuç aynı: `maps/`'e bir şey yazılmıyor. Run dizini de yazılmıyor, bu yüzden tarama dashboard'da görünmez. 240 × ~5 MB `events.jsonl` yazmak istenmedi.
- **Doğrulama modu:** ayrı bir mod yok. Aynı script `--sizes/--loop-ratios/--q-inits/--episodes` ile tek bir değeri 20 run'da sınar.
- **Kesintiye dayanıklılık:** `--csv` ile her run bittiği anda bir satır yazılır. İlk tarama, VS Code penceresi yeniden yüklenince 160/240'ta kesildi ve sonuçlar kayboldu. Bu yüzden eklendi.
- **Sonuç** ([deney günlüğü](../experiments/2026-12-22-olcekleme.md)): 240 run'ın 238'i sonda optimal. Keşif darboğaz değil, maliyeti yol uzunluğu belirliyor. `q_init = 1.0` 6 kombinasyonun 6'sında kalıcı optimali geciktirdi, ama 31x31 / 0.25'te 18/20'yi 20/20'ye çıkardı.
- **Config kararı (2026-12-22, kullanıcı onayıyla):**
  - `maze-15x15.yaml`: 3000 → **800** episode, `snapshot_every` 75 → 20
  - `maze-31x31.yaml`: 10000 → **2000** episode, `snapshot_every` 250 → 50
  - `q_init` 0 kaldı.

  Her iki değer kendi ε takvimiyle 20/20 doğrulandı. Seed 42'de greedy == BFS (60, 116). Faz 2 başarı kriterleri #1 ve #2 sağlandı.
- **"Open questions"daki endişe** (31x31 öğrenemezse) gerçekleşmedi.

## Sonuçlar
- Dashboard "greedy yol uzunluğu – BFS" eğrisini çizebilir. Bu, öğrenmenin asıl göstergesidir.
- `q_init` deneyde iyimser başlangıcın etkisini sayıyla gösterir. v1'in "örtük iyimserlik" gözlemi bilinçli bir parametreye dönüşür.
- Eski run'larda yeni alanlar yoktur. Okuyucular bunu tolere eder.
- Yeniden açma koşulu: 31x31 `q_init` ile de öğrenemezse sonuç olduğu gibi yazılır ve kullanıcıyla birlikte karar verilir (Faz 2 "Open questions").
- Ayrıntılı açıklama: [07-kesif-ve-olcekleme.md](../learning/07-kesif-ve-olcekleme.md).
