# 2026-12-22 — Ölçekleme ve keşif: labirent büyüdükçe ne değişiyor?

## Amaç
Faz 2'nin ana deneyi ([faz-2.md](../specs/faz-2.md), "Deneyler"; [ADR 0015](../decisions/0015-olcekleme-ve-kesif.md)). Dört soruyu cevaplıyoruz:

1. Harita 15x15'ten 31x31'e büyüyünce öğrenme ne kadar pahalılaşıyor?
2. Duvar yoğunluğu (`loop_ratio`) öğrenmeyi nasıl etkiliyor?
3. İyimser başlangıç (`q_init = 1.0`) keşfi hızlandırıyor mu?
4. `maze-15x15.yaml` ve `maze-31x31.yaml` için kaç episode yeter? Bu config'lerdeki 3000 ve 10000 ilk tahmindi.

## Config
- **Tarama:** boyut {15, 31} × `loop_ratio` {0, 0.05, 0.25} × `q_init` {0, 1.0} = 12 kombinasyon.
- **Tekrar:** her kombinasyonda 5 labirent (maze seed 1–5) × 4 ajan seed'i (0–3) = 20 run. Toplam 240 run.
- **Sabit ayarlar:** config'lerle aynı. `alpha=0.1`, `gamma=0.99`, ε 1.0 → 0.05 (`decay_fraction` 0.7), varsayılan ödüller, `max_steps = 4·H·W` (15x15 → 900, 31x31 → 3844).
- **Eğitim uzunluğu:** 15x15 için 3000, 31x31 için 10000 episode (ilk tahmin config değerleri).
- **Greedy kontrolü:** 15x15'te her 10, 31x31'de her 25 episode'da ve eğitim sonunda yapıldı. Kontrol, `train.py`'deki gibi ayrı bir RNG (`default_rng([seed, 1])`) kullanıyor, yani eğitimi değiştirmiyor.
- **Labirentler** bellekte üretildi, `maps/`'e yazılmadı. Maze seed 1 / `loop_ratio` 0.05, config'lerdeki haritanın ta kendisi.

Her run için kaydedilenler:

| Ölçü | Anlamı |
|---|---|
| ilk hedef | Eğitimde G'ye ilk varılan episode. Keşfin maliyeti: ajan +1'i görmeden hiçbir şey öğrenemez |
| ilk optimal | Greedy == BFS'in ilk görüldüğü kontrol |
| kalıcı optimal | Bu kontrolden sonra her kontrolde (ve sonda) optimal kalıyor |
| son optimal | Eğitim sonunda greedy == BFS (v1'in başarı ölçütü) |
| adım/run | Toplam env adımı, yani hesaplama maliyeti |

## Komut
```powershell
python docs/experiments/scripts/scaling_sweep.py --csv docs/experiments/data/2026-12-22-olcekleme.csv

# Seçilecek değerin doğrulanması (kendi ε takvimiyle, 20 run)
python docs/experiments/scripts/scaling_sweep.py --loop-ratios 0.05 --q-inits 0 --episodes 15=400 31=1000
python docs/experiments/scripts/scaling_sweep.py --loop-ratios 0.05 --q-inits 0 --episodes 15=600 31=1500
python docs/experiments/scripts/scaling_sweep.py --loop-ratios 0.05 --q-inits 0 --episodes 15=800 31=2000

# Yeni config'lerle seed 42
python -m routeplan.train --config configs/maze-15x15.yaml
python -m routeplan.train --config configs/maze-31x31.yaml
python -m routeplan.evaluate --run runs/<her biri>
```
Script: [scripts/scaling_sweep.py](scripts/scaling_sweep.py). Her run'ın satırı: [data/2026-12-22-olcekleme.csv](data/2026-12-22-olcekleme.csv). Tarama 20 paralel süreçle 471 sn sürdü.

## Sonuç

### Tarama (her satır 20 run, değerler "medyan / en kötü")
| Boyut | loop | q_init | BFS ort. | Son optimal | İlk hedef | İlk optimal | Kalıcı optimal | Adım/run | sn/run* |
|---|---|---|---|---|---|---|---|---|---|
| 15x15 | 0 | 0 | 61 | 20/20 | 31.5 / 85 | 100 / 450 | 225 / 540 | 0.35 M | 8.8 |
| 15x15 | 0 | 1 | 61 | 20/20 | 31.5 / 82 | 105 / 560 | 305 / 740 | 0.36 M | 9.0 |
| 15x15 | 0.05 | 0 | 50 | 20/20 | 24 / 59 | 145 / 340 | **325 / 380** | 0.31 M | 7.6 |
| 15x15 | 0.05 | 1 | 50 | 20/20 | 27 / 66 | 140 / 450 | 475 / 560 | 0.32 M | 7.7 |
| 15x15 | 0.25 | 0 | 37 | 20/20 | 11 / 66 | 135 / 270 | 160 / 310 | 0.24 M | 5.9 |
| 15x15 | 0.25 | 1 | 37 | 20/20 | 11 / 66 | 170 / 380 | 325 / 580 | 0.25 M | 6.2 |
| 31x31 | 0 | 0 | 211 | 20/20 | 123.5 / 335 | 675 / 2525 | 975 / 2775 | 4.35 M | 104.3 |
| 31x31 | 0 | 1 | 211 | 20/20 | 122 / 323 | 850 / 2875 | 1150 / 3075 | 4.41 M | 106.9 |
| 31x31 | 0.05 | 0 | 106 | 20/20 | 46 / 114 | 462.5 / 775 | **587.5 / 800** | 2.73 M | 63.7 |
| 31x31 | 0.05 | 1 | 106 | 20/20 | 46 / 128 | 500 / 725 | 775 / 975 | 2.83 M | 63.7 |
| 31x31 | 0.25 | 0 | 63 | **18/20** | 6 / 21 | 400 / 575 (1 yok) | 525 / 775 (2 yok) | 1.72 M | 40.2 |
| 31x31 | 0.25 | 1 | 63 | 20/20 | 6 / 22 | 562.5 / 875 | 1287.5 / 1675 | 1.81 M | 44.8 |

\* Süre 20 süreç aynı anda çalışırken ölçüldü. Tek başına çalışan bir run çok daha hızlı. Karşılaştırma için "adım/run" daha güvenilir.

Sonda optimal olmayan 2 run (31x31, loop 0.25, `q_init` 0):

| Maze seed | Ajan seed | Greedy | BFS |
|---|---|---|---|
| 2 | 2 | 68 | 64 |
| 3 | 1 | 72 | 68 |

### Doğrulama (`loop_ratio` 0.05, `q_init` 0, her satır 20 run, kendi ε takvimiyle)
| Boyut | Episode | Son optimal | Kalıcı optimal (medyan / en kötü) | sn/run* |
|---|---|---|---|---|
| 15x15 | 400 | **14/20** | 255 / 400 (6 yok) | 1.7 |
| 15x15 | 600 | 20/20 | 400 / 460 | 2.4 |
| 15x15 | 800 | 20/20 | 390 / 460 | 2.7 |
| 31x31 | 1000 | **11/20** | 875 / 1000 (9 yok) | 16.8 |
| 31x31 | 1500 | 20/20 | 1012.5 / 1150 | 21.1 |
| 31x31 | 2000 | 20/20 | 987.5 / 1100 | 23.9 |

400 ve 1000 episode'da başarısız olan run'ların hepsinde greedy uzunluk tam `max_steps` (900 / 3844), yani hepsi döngü.

### Yeni config'lerle seed 42
| Config | Episode | BFS | Greedy | Optimal | Son 100 ep. ort. adım | Süre |
|---|---|---|---|---|---|---|
| `maze-15x15.yaml` | 800 | 60 | 60 | ✅ | 63.1 | 0.89 sn |
| `maze-31x31.yaml` | 2000 | 116 | 116 | ✅ | 122.3 | 4.62 sn |

`evaluate` ikisi için de çıkış kodu 0 verdi.

## Yorum

**1. Bütün kombinasyonlar öğreniyor.** 240 run'ın 238'i eğitim sonunda en kısa yolu buldu. Faz 2'nin "Open questions" bölümündeki endişe ("31x31 öğrenemezse") gerçekleşmedi. Tabular Q-learning, ~500 serbest hücreli 31x31 labirentte de yeterli.

**2. Maliyeti hücre sayısından çok yol uzunluğu belirliyor.** Aynı 31x31 grid'de:

| loop | BFS | Adım/run | Kalıcı optimal (medyan) |
|---|---|---|---|
| 0 | 211 | 4.35 M | 975 |
| 0.05 | 106 | 2.73 M | 587 |
| 0.25 | 63 | 1.72 M | 525 |

Durum sayısı üçünde de neredeyse aynı. Değişen şey, ödülün S'ye kadar geri taşınması gereken mesafe. Q-learning'de G'nin +1'i her episode'da sadece bir adım geri yayılır (bkz. [02-q-learning](../learning/02-q-learning.md)). 211 adımlık bir yol, 63 adımlık bir yoldan çok daha fazla tekrar ister.

**3. Keşif darboğaz değil.** 31x31 mükemmel labirentte bile ilk hedef ortalama 123. episode'da (en kötü 335). Bu, 10000 episode'luk eğitimin %3'ünden az. ε = 1 ile başlayan rastgele dolaşma, `max_steps = 4·H·W` uzunluğundaki episode'larda G'yi makul sürede buluyor. Asıl süre G bulunduktan **sonra** harcanıyor, yani bilginin yol boyunca yayılmasında.

**4. `q_init = 1.0` öğrenmeyi hızlandırmadı, yavaşlattı.** 6 karşılaştırmanın 6'sında kalıcı optimal daha geç geldi. Örneğin 31x31 / 0.25'te 525 yerine 1288. İki sebebi var:
- **Ajan zaten iyimser başlıyor.** [v1 deneyinde](2026-12-17-ilk-hiperparametre-ayari.md) gördüğümüz gibi, Q = 0 ile negatif adım cezası birlikte "örtük iyimserlik" yaratıyor. Denenmemiş hamle (0) her zaman denenmiş hamleden (< 0) iyi görünüyor. Yani sistematik keşif zaten vardı.
- **Aşırı iyimserlik yavaş eriyor.** α = 0.1 ile her güncelleme Q'yu hedefe sadece %10 yaklaştırıyor. 1.0'dan başlayan bir değerin gerçek değerine inmesi için o hamlenin onlarca kez denenmesi gerekiyor. Bu sürede greedy politika, yanlış ama "hâlâ parlak görünen" hamleleri seçmeye devam ediyor.

**5. İyimserlik çok yollu haritada güvenilirliği artırıyor.** Tek hata kümesi 31x31 / 0.25 / `q_init` 0'daydı (18/20). İki başarısız run'da greedy yol BFS'ten sadece 4 adım uzundu. Bu, v1'de hiç görmediğimiz bir hata türü: v1'de başarısızlık hep döngüydü (greedy = `max_steps`). Çok döngülü labirentte birbirine çok yakın uzunlukta alternatif yollar var. Ajanın az uğradığı bir koridorun Q değeri hiç oturmamışsa, ajan biraz uzun ama iyi bildiği yolu seçebiliyor. `q_init = 1.0` aynı kombinasyonda 20/20 verdi: iyimserlik her alternatifin en az bir kez gerçekten denenmesini zorluyor. Sonuç olarak iyimser başlangıç **hız** değil, **güvenilirlik** kazandırıyor ve bunun bedelini süreyle ödetiyor.

**6. "X'te optimal oldu", "X episode yeter" demek değil.** Spec bu uyarıyı önceden yapmıştı, deney de doğruladı. 3000 episode'luk eğitimde 15x15 / 0.05'in kalıcı optimali en kötü 380'di. Ama 400 episode'luk bir eğitim sadece 14/20 başarı verdi. 31x31'de de durum aynı: 10000'lik eğitimde en kötü 800, ama 1000'lik eğitim 11/20. Sebebi ε takvimi. Kısa bir eğitimde ε, toplamın %70'inde 0.05'e iniyor (400 episode'da 280. episode). Ajan G'ye giden zinciri kurmadan keşfi bırakıyor ve greedy politika bir döngüde kalıyor.

**7. Yeni config değerlerinde güvenlik payı var.** 600 / 1500 de 20/20 veriyor, ama kalıcı optimal eğitimin %77'sinde geliyor. 800 / 2000'de bu oran %55–58. Bedeli run başına birkaç saniye. v1'de de en düşük güvenli değer yerine pay bırakmıştık.

## Karar: config değişikliği (uygulandı)
**Karar (2026-12-22):** Kullanıcı 800 / 2000'i onayladı. `snapshot_every`, run başına 40 snapshot verecek şekilde ayarlandı (ADR 0015).

| Config | episodes | snapshot_every | `q_init` |
|---|---|---|---|
| `maze-15x15.yaml` | 3000 → 800 | 75 → 20 | 0 (değişmedi) |
| `maze-31x31.yaml` | 10000 → 2000 | 250 → 50 | 0 (değişmedi) |

`q_init` 0 kaldı. Config'lerin haritası `loop_ratio` 0.05, orada `q_init = 1.0` sadece yavaşlatıyor (madde 4).

**Faz 2 başarı kriterleri:**
- **#1** (seed 42'de greedy == BFS): iki config için de sağlandı.
- **#2** (seçilen episode sayısıyla 20/20): 15x15'te 800, 31x31'de 2000 episode ile sağlandı.
