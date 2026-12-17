# 2026-12-17 — İlk hiperparametre ayarı: kaç episode gerçekten gerekli?

## Amaç
SPEC'teki config değerleri (2x2=300, 4x4=2000, 8x8=10000 episode, `decay_fraction` 0.7) tahmindi. Bu deneyde iki soruyu cevaplıyoruz:

1. Bu değerler tek bir şanslı seed'e (42) mi bağlı, yoksa güvenilir mi?
2. Başarı için en az kaç episode gerekiyor? `decay_fraction` sonucu değiştiriyor mu?

## Config
- Seed 42 run'ları: `configs/2x2.yaml`, `configs/4x4.yaml`, `configs/8x8.yaml` (değiştirilmedi).
- Tarama: aynı ödüller, `alpha=0.1`, `gamma=0.99`, ε 1.0 → 0.05, `max_steps_factor=4`. Her ayar **20 seed** (0–19) ile çalıştırıldı.
  - 2x2: episode ∈ {2, 5, 10, 25, 300}, `decay_fraction` = 0.7
  - 4x4: episode ∈ {10, 25, 50, 100, 2000}, `decay_fraction` ∈ {0.5, 0.7, 0.9}
  - 8x8: episode ∈ {50, 100, 250, 500, 1000, 10000}, `decay_fraction` ∈ {0.5, 0.7, 0.9}
  - (Daha önceki bir taramada 4x4 için 100–2000 ve 8x8 için 1000–10000 aralığı denendi. Hepsi 20/20 çıktı, o yüzden aralık aşağı genişletildi.)

## Komut
```powershell
python -m routeplan.train --config configs/2x2.yaml
python -m routeplan.train --config configs/4x4.yaml
python -m routeplan.train --config configs/8x8.yaml
python -m routeplan.evaluate --run runs/<her biri>
python docs/experiments/scripts/hyperparam_sweep.py
```
Tarama scripti [scripts/hyperparam_sweep.py](scripts/hyperparam_sweep.py). Eğitimle aynı kodu (env + ajan + `run_episode`) kullanır ama run dizini yazmaz.

## Sonuç

### Seed 42 run'ları (ilk config'ler, değişiklikten önce)
| Harita | Run | Episode | BFS | Greedy | Optimal | Son 100 ep. ort. adım | Süre |
|---|---|---|---|---|---|---|---|
| 2x2 | `runs/20261217-162724_2x2` | 300 | 2 | 2 | ✅ | 2.1 | 0.01 sn |
| 4x4 | `runs/20261217-162725_4x4` | 2000 | 4 | 4 | ✅ | 4.2 | 0.10 sn |
| 8x8 | `runs/20261217-162726_8x8` | 10000 | 16 | 16 | ✅ | 16.8 | 1.81 sn |

`evaluate` üçü için de çıkış kodu 0 verdi.

### Tarama (20 seed): kaç seed optimal yolu öğrendi?
| Harita | Episode | df 0.5 | df 0.7 | df 0.9 | Başarısız olanların greedy uzunluğu |
|---|---|---|---|---|---|
| 2x2 | 2 | – | 16/20 | – | 16 (= `max_steps`) |
| 2x2 | ≥ 5 | – | 20/20 | – | – |
| 4x4 | 10 | 19/20 | 20/20 | 19/20 | 64 (= `max_steps`) |
| 4x4 | ≥ 25 | 20/20 | 20/20 | 20/20 | – |
| 8x8 | 50 | 2/20 | 3/20 | 4/20 | 256 (= `max_steps`) |
| 8x8 | ≥ 100 | 20/20 | 20/20 | 20/20 | – |

Süre (run başına): 8x8 için 100 episode ≈ 0.03 sn, 1000 ≈ 0.16 sn, 10000 ≈ 1.6 sn.

### Grafikler
- `runs/20261217-162726_8x8/learning_curve.png`: return, adım, ε
- `runs/20261217-162726_8x8/policy.png`: oklar + greedy yol
- `runs/20261217-162726_8x8/q_heatmap.png`: hücre başına max-Q

## Yorum

**1. Mevcut episode sayıları gerekenin yaklaşık 100 katı.** Her haritada güvenli alt sınır şöyle:

| Harita | 20/20 başarı için en az | Mevcut config |
|---|---|---|
| 2x2 | 5 | 300 |
| 4x4 | 25 | 2000 |
| 8x8 | 100 | 10000 |

Başarı kriterimiz (greedy == BFS) her seed'de sağlanıyor, yani sonuç şansa bağlı değil.

**2. Neden bu kadar hızlı öğreniyor?** Üç sebep var:
- Dinamik deterministik. Bir geçişi bir kez görmek, onu tam olarak öğrenmeye yetiyor.
- Durum uzayı küçük. 8x8'de yalnızca 64 durum × 4 aksiyon var.
- **Q=0 başlangıcı + negatif adım ödülü = örtük iyimserlik** (SPEC karar #9 bunu öngörmüştü). Denenmiş bir aksiyonun Q'su negatife düşer, hiç denenmemiş aksiyonun Q'su 0'da kalır. Bu yüzden greedy seçim bile ajanı "henüz denemediğim yön daha iyi olabilir" diye **sistematik olarak** yeni aksiyonlara iter. Bu, rastgele keşiften çok daha verimli.

**3. Başarısızlık "biraz uzun yol" değil, döngüdür.** Sınırda başarısız olan bütün seed'lerde greedy uzunluk tam `max_steps`. Yani ajan hedefe hiç varamadı, bir döngüde dönüp durdu. Deterministik bir ortamda greedy politika ya bir yola oturur ya da bir döngüye girer. Az eğitilmiş bir Q-table'da yol uzunluğu "16 yerine 18" gibi küçük sapmalarla değil, kopuk zincirlerle bozulur.

**4. `decay_fraction`'ın (0.5 / 0.7 / 0.9) ölçülebilir bir etkisi yok.** 8x8/50'deki 2-3-4 farkı 20 seed ile gürültü düzeyinde. Bu haritalarda keşif zorluğu yok, o yüzden ε takviminin şekli önemli değil. 0.7 olarak kalıyor.

**5. Öğrenme eğrisindeki "adım" ≠ greedy politikanın kalitesi.** 8x8 eğrisinde 200 episode'luk ortalama adım sayısı yavaş iniyor: 1000. episode'da ~45, 2000'de ~27, 4000'de ~20, sonda 16.8. BFS'in 16'sına hiç tam inmiyor. Oysa tarama, greedy politikanın 100 episode'da zaten optimal olduğunu gösteriyor. Fark ε'dan geliyor: eğrideki her episode, ε olasılıkla rastgele hamle yapan **eğitim davranışını** ölçer. Sondaki ε=0.05 bile 16 adımlık yola ortalama ~1 adım ekliyor. Politikanın kendisini ölçmek için `evaluate` (ε=0) kullanılır.

**6. Q-table yalnızca ziyaret edilen yerde doğrudur.** 8x8 ısı haritasında sağ sütunun ortası (0.04, 0.04, 0.12) gerçek değerlerinin (~0.9) çok altında. Bu hücreler S→G yolunun dışında kalıyor ve nadiren ziyaret ediliyor. Ancak başarı kriterimiz yalnızca S'den başlayan yolu ölçtüğü için bu sonucu etkilemiyor. Tabular Q-learning, ajanın gitmediği yerlerde bir şey öğrenemez. Bu, DQN gibi genelleşen yöntemlere geçme sebeplerinden biri (SPEC: sonraki fazlar).

## Sonraki adım: config değişikliği (uygulandı)
Mevcut değerler maliyet açısından sorun değil (en uzunu 2 sn). Ama iki dezavantajı var:
- Öğrenme eğrisinde asıl olay x ekseninin ilk %1'ine sıkışıyor.
- `snapshot_every: 50` ile, dashboard'daki yol oynatmada ilginç episode'ların neredeyse hepsi ilk snapshot'ta kalıyor.

**Öneri:** güvenli alt sınırın yaklaşık 10 katına inmek ve snapshot aralığını küçültmek.

| Harita | episodes | snapshot_every | Snapshot sayısı |
|---|---|---|---|
| 2x2 | 300 → 50 | 50 → 5 | 11 |
| 4x4 | 2000 → 250 | 50 → 10 | 26 |
| 8x8 | 10000 → 1000 | 50 → 25 | 41 |

**Karar (2026-12-17):** Kullanıcı onayladı, `configs/*.yaml` güncellendi.

**Doğrulama:** Yeni değerler `train_once` ile aynı 20 seed üzerinde denendi (`decay_fraction` 0.7):

| Harita | Episode | Sonuç |
|---|---|---|
| 2x2 | 50 | 20/20 |
| 4x4 | 250 | 20/20 |
| 8x8 | 1000 | 20/20 |

`tests/test_train_e2e.py` içindeki snapshot listesi yeni aralığa göre güncellendi.
