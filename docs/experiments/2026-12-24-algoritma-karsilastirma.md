# 2026-12-24 — Algoritma karşılaştırması: rastgele ajan, Q-learning, SARSA ve BFS

## Amaç
Faz 3'ün karşılaştırma deneyi ([faz-3-sunum.md](../specs/faz-3-sunum.md), karar #2, #17 ve #18). Değerlendirme tablosunun "model geliştirme / karşılaştırma" (25 puan) ve "metrikler" (10 puan) maddeleri için aynı ortamlarda dört yöntemi aynı ölçülerle yan yana koyuyoruz:

| Yöntem | Ne? | Raporda nasıl anılır |
|---|---|---|
| Rastgele ajan | Her adımda rastgele hamle (ε = 1), hiç öğrenmez | **Alt sınır**: "hiç öğrenmeseydik ne olurdu?" |
| Q-learning | Tabular, off-policy: hedefi `max Q[s′]` | **Model** |
| SARSA | Tabular, on-policy: hedefi `Q[s′, a′]` | **Model** |
| BFS | Haritayı okuyup en kısa yolu hesaplar | **Üst sınır / hakem**: model değil, çünkü ortamın kuralını bilir ([ADR 0019](../decisions/0019-degerlendirme-tablosu-eslemesi.md)) |

Sınamak istediğimiz iki öngörü:
- **(a) Labirentte Q-learning ≈ SARSA.** ε 0.05'e iniyor ve uçurum yok. ε küçükken `Q[s′, a′]` neredeyse her zaman `max Q[s′]`, yani iki güncelleme neredeyse aynı ([uçurum günlüğü](2026-12-22-ucurum-sarsa.md), yorum 5).
- **(b) Uçurumda belirgin fark.** Sabit ε = 0.1 ile Q-learning kenardan (13 adım), SARSA bir sıra içeriden (15 adım) gider; SARSA eğitimde daha az düşer.

## Config
| Ayar | Harita | Episode | Run | Greedy kontrolü |
|---|---|---|---|---|
| `maze-15` | 15x15 labirent, `loop_ratio` 0.05, labirent seed 1–5 | 800 | 5 labirent × 4 ajan seed'i (0–3) = 20 | her 10 episode |
| `maze-31` | 31x31 labirent, `loop_ratio` 0.05, labirent seed 1–5 | 2000 | 20 | her 25 episode |
| `cliff` | `maps/cliff-4x12.txt` | 5000 | ajan seed'i 0–19 = 20 | her 100 episode (config'in `snapshot_every`'si) |

- Labirent seed 1, `configs/maze-15x15.yaml` ve `maze-31x31.yaml`'daki haritanın ta kendisi. Diğer bütün değerler bu config'lerin değerleri (ödüller, α = 0.1, γ = 0.99, ε 1.0 → 0.05).
- Uçurumda `configs/cliff-q.yaml` ve `cliff-sarsa.yaml` kullanıldı (sabit ε = 0.1). Rastgele ajan aynı ortamı ve aynı episode sayısını kullanır.
- Q-learning ve SARSA, CLI'ın kendi eğitim döngüsüyle (`train_loop`) eğitilir; diske hiçbir şey yazılmaz. Greedy kontrolleri döngünün ayrı RNG'siyle yapılır, eğitimi değiştirmez.

**Metrikler** (spec karar #18):
| Metrik | Ne ölçer? |
|---|---|
| Greedy G'ye varıyor / Greedy = BFS | Eğitim bitince öğrenilen politika (ε = 0) hedefe varıyor mu, en kısa yoldan mı? Run sayısı olarak |
| Greedy / BFS | Öğrenilen yolun en kısa yola oranı (1.00 = optimal) |
| Kalıcı optimal ep. | Greedy yolun BFS'e eşit olduğu ve **bir daha bozulmadığı** ilk kontrol. Öğrenme hızı |
| İlk varış ep. | Eğitimde G'ye ilk ulaşılan episode. Keşfin maliyeti |
| Son 100: başarı, adım / BFS, ort. return | Eğitimin son 100 episode'u (ε ile, yani keşif dahil). Başarılı episode'larda adım / BFS |
| Düşme / episode | Uçurumda, bütün eğitim boyunca |
| Ortam adımı / run | Toplanan (s, a, r, s′) geçiş sayısı, yani "veri miktarı" |

## Komut
```powershell
python docs/experiments/scripts/algo_compare.py --csv docs/experiments/data/2026-12-24-algoritma-karsilastirma.csv
python docs/experiments/scripts/algo_compare.py --from-csv docs/experiments/data/2026-12-24-algoritma-karsilastirma.csv   # yalnızca tablolar
```
Script: [scripts/algo_compare.py](scripts/algo_compare.py). Her run CSV'de bir satır: [data/2026-12-24-algoritma-karsilastirma.csv](data/2026-12-24-algoritma-karsilastirma.csv).

Ek deney (SARSA'nın çöküşü, aşağıda yorum 2):
```powershell
python docs/experiments/scripts/sarsa_collapse.py
```
Script: [scripts/sarsa_collapse.py](scripts/sarsa_collapse.py).

180 run, 20 süreç paralel, toplam 259 sn.

**Spec'ten bir sapma:** Karar #17'ye göre uçurumda Q-learning ve SARSA satırları [uçurum günlüğünden](2026-12-22-ucurum-sarsa.md) alınacaktı. Bunun yerine aynı 20 seed yeniden çalıştırıldı. Bu ucuzdu (~1 dk) ve böylece üç ayar tek bir tabloda, tek bir kod yolundan geldi. Sayılar uçurum günlüğüyle **birebir aynı** çıktı (0.473 ± 0.010, 0.744 ± 0.031, düşme 0.352 / 0.066). Bu, ortak eğitim çekirdeğinin (`train_loop`) Faz 2'deki döngüyle aynı çalıştığını bir kez daha gösteriyor.

## Sonuç

`sn / run` sütunu 20 süreç paralel çalışırken ölçüldü, bu yüzden şişkin. Tek başına bir run şöyle sürüyor:
- 15x15 Q-learning ~1 sn
- 31x31 Q-learning ~5 sn ([ölçekleme günlüğü](2026-12-22-olcekleme.md))
- 31x31 rastgele ajan ~28 sn (her episode 3844 adımda kesiliyor)

### 15x15 (loop 0.05, 800 episode, 20 run, BFS ort. 50 adım)
| Yöntem | Tür | Greedy G'ye varıyor | Greedy = BFS | Greedy / BFS | Kalıcı optimal ep. (med / maks) | İlk varış ep. (med / maks) | Son 100: başarı | Son 100: adım / BFS | Son 100: ort. return | Ortam adımı / run |
|---|---|---|---|---|---|---|---|---|---|---|
| Rastgele ajan | alt sınır | – | – | – | – | 36.5 / 503 (4 run hiç varamadı) | 2% | 15.69 (11/20 run) | −49.28 | 0.72 M |
| Q-learning | model (off-policy) | 20/20 | **20/20** | 1.00 | 401 / 461 | 14 / 30 | 100% | 1.05 | 0.377 | 0.11 M |
| SARSA | model (on-policy) | 20/20 | **18/20** | 1.02 | 281 / 461 (2 run hiç) | 16.5 / 33 | 100% | 1.08 | 0.362 | 0.11 M |
| BFS | üst sınır | 20/20 | 20/20 | 1.00 | – | – | – | – | – | 0 (haritayı okur) |

### 31x31 (loop 0.05, 2000 episode, 20 run, BFS ort. 106 adım)
| Yöntem | Tür | Greedy G'ye varıyor | Greedy = BFS | Greedy / BFS | Kalıcı optimal ep. (med / maks) | İlk varış ep. (med / maks) | Son 100: başarı | Son 100: adım / BFS | Son 100: ort. return | Ortam adımı / run |
|---|---|---|---|---|---|---|---|---|---|---|
| Rastgele ajan | alt sınır | – | – | – | – | 140.5 / 1565 (4 run hiç varamadı) | 0% | 34.46 (8/20 run) | −208.64 | 7.68 M |
| Q-learning | model (off-policy) | 20/20 | **20/20** | 1.00 | 976 / 1126 | 30.5 / 54 | 100% | 1.05 | −0.347 | 0.99 M |
| SARSA | model (on-policy) | **13/20** | **12/20** | 1.00 (13 run) | 738.5 / 901 (8 run hiç) | 28.5 / 66 | 65% | 4.29 (16 run) | −15.20 | 2.79 M |
| BFS | üst sınır | 20/20 | 20/20 | 1.00 | – | – | – | – | – | 0 (haritayı okur) |

### Uçurum (cliff-4x12, 5000 episode, 20 seed, sabit ε = 0.1, BFS 13 adım)
| Yöntem | Tür | Greedy uzunluk (seed sayısı) | Greedy = BFS | Son 100: başarı | Son 100: ort. return | Ort. return (tüm eğitim) | Düşme / episode (tüm eğitim) | Ortam adımı / run |
|---|---|---|---|---|---|---|---|---|
| Rastgele ajan | alt sınır | – | – | 2% | −24.68 | −24.551 ± 0.109 | 18.27 | 0.95 M |
| Q-learning | model (off-policy) | 13: 20 | 20/20 | 100% | 0.500 | 0.473 ± 0.010 | 0.352 | 0.09 M |
| SARSA | model (on-policy) | 15: 20 | 0/20 (beklenen, bkz. uçurum günlüğü) | 100% | **0.772** | **0.744 ± 0.031** | **0.066** | 0.09 M |
| BFS | üst sınır | 13: 20 | 20/20 | – | – | – | – | 0 |

### Sonda optimal olmayan labirent run'ları
Hepsi SARSA. Q-learning 40 labirent run'ının hepsinde optimal.

| Ayar | Labirent | Ajan seed'i | Greedy / BFS |
|---|---|---|---|
| 15x15 | 2 | 0 | 60 / 44 (G'ye varıyor, 16 adım uzun) |
| 15x15 | 5 | 3 | 68 / 64 (G'ye varıyor, 4 adım uzun) |
| 31x31 | 4 | 2 | 92 / 88 (G'ye varıyor, 4 adım uzun) |
| 31x31 | 3 | 0, 1, 2 | 3844 / 96: **G'ye varmıyor** (döngü) |
| 31x31 | 5 | 0, 1, 2, 3 | 3844 / 132: **G'ye varmıyor** (döngü) |

### Ek deney: SARSA neden çöküyor?
Labirent 3 ve 5 × ajan seed'i 0–3 = 8 run. Her satır bir değişiklik; geri kalan her şey aynı.

| Değişiklik | Algoritma | Greedy G'ye varıyor | Greedy = BFS | Son 100: başarı |
|---|---|---|---|---|
| Temel (γ 0.99, `decay_fraction` 0.7) | SARSA | 1/8 | 1/8 | 14% |
| Temel | Q-learning | 8/8 | 8/8 | 100% |
| **γ = 0.999** | SARSA | **8/8** | **8/8** | 100% |
| γ = 0.999 | Q-learning | 8/8 | 8/8 | 100% |
| **`decay_fraction` = 0.3** | SARSA | **8/8** | **8/8** | 100% |
| `decay_fraction` = 0.3 | Q-learning | 8/8 | 8/8 | 100% |

Bir çöküşün eğitim boyunca izi (labirent 5, seed 0; her satır 100 episode):

| Episode | ε | SARSA: episode başarısı | SARSA: ort. adım | Q-learning: episode başarısı | Q-learning: ort. adım |
|---|---|---|---|---|---|
| 0–99 | 1.00 | 12% | 3676 | 20% | 3608 |
| 200–299 | 0.65 | 84% | 1667 | 98% | 1401 |
| 300–399 | 0.53 | **97%** | 952 | 100% | 1008 |
| 500–599 | 0.34 | 86% | 1268 | 100% | 609 |
| 600–699 | 0.28 | **3%** | 3791 | 100% | 479 |
| 1000–1099 | 0.12 | 0% | 3844 | 100% | 209 |
| 1900–1999 | 0.05 | 0% | 3844 | 100% | 139 |

Sonda SARSA'nın greedy yolu S'den 14 adım sonra iki hücre arasında gidip geliyor: (12,2) ↔ (12,3). Bu hücrelerde dört hamlenin Q değeri de −1.12 ile −1.22 arasında. Q-learning'in greedy yolu ep ~1000'den beri 132 adım (BFS).

## Yorum

**1. Öğrenmeyen ajan ile öğrenen ajan arasındaki fark çok büyük ve haritayla birlikte büyüyor.** Rastgele ajan 15x15'te son 100 episode'un yalnızca %2'sinde hedefe varıyor, 31x31'de hiç varamıyor. Q-learning iki boyutta da %100 başarıya ve BFS yoluna ulaşıyor.
- Rastgele ajan 31x31'de **7.7 milyon** (s, a, r, s′) geçişi topluyor, Q-learning'in yaklaşık 8 katı. Ama bu veriden hiçbir şey öğrenmiyor.
- Sunum için mesaj: RL'de "veri seti" ajanın deneyimidir ([ADR 0019](../decisions/0019-degerlendirme-tablosu-eslemesi.md)). Fark verinin miktarında değil, güncelleme kuralının bu veriyi değere dönüştürmesinde. Q-learning daha az veriyle daha iyi sonuç alıyor, çünkü öğrendikçe daha iyi veri topluyor: episode'lar kısalıyor.

**2. (a) öngörüsü yanlış çıktı: labirentte Q-learning ≈ SARSA değil.** 15x15'te iki yöntem yakın (20/20 ve 18/20). 31x31'de ise SARSA 7 run'da **çöktü**: önce %97 başarıya ulaştı, sonra 100 episode içinde %3'e düştü ve toparlanmadı. Nedeni, iki yöntemin neyin değerini öğrendiği:
- γ = 0.99'da **hiç varamamanın** değeri yaklaşık −0.01 / (1 − γ) = **−1**. G'ye d adımda varmanın değeri ise 2γᵈ − 1. d küçükse bu −1'den açıkça iyi. d büyüdükçe −1'e yaklaşır: d = 130'da ≈ −0.46, d = 1000'de ≈ −1.
- **Q-learning** `max Q[s′]` ile *greedy* politikanın değerini öğrenir. Onun için d gerçek mesafe (~130). S'nin değeri ≈ −0.47 ve döngüden (−1) açıkça iyi.
- **SARSA** `Q[s′, a′]` ile *izlediği ε-greedy politikanın* değerini öğrenir. ε 0.3 civarındayken rastgele hamleler ajanı uzun labirentin çıkmaz sokaklarına sokuyor. Beklenen yol yüzlerce adım uzuyor (yukarıdaki izde 952'den 1268'e çıkıyor). γᵈ sıfıra yaklaşınca S'nin yanında bütün hamleler ≈ −1 görünüyor ve aralarındaki farkı gürültü belirliyor.
- Gürültü bir döngü seçtiğinde ajan G'ye bir daha ulaşamıyor. ε = 0.05 bu döngüden çıkmaya yetmiyor. G'den yeni bilgi gelmediği için değerler de düzelmiyor. Bu kendini sürdüren bir tuzak.

Ek deney bu açıklamanın iki tahminini doğruladı:
- Ufku 10 kat uzatmak (γ = 0.999) çöküşü tamamen kaldırdı: 1/8 → 8/8.
- ε'u daha erken düşürmek (`decay_fraction` 0.3) de kaldırdı: 1/8 → 8/8. ε-politika greedy'ye erken yaklaştığı için SARSA'nın değerlendirdiği yol kısalıyor.

İki değişiklik de Q-learning'i bozmadı.

**3. Uçurumdaki ders ile labirentteki çöküşün kaynağı aynı.** SARSA keşfin bedelini değerlerine katar.
- Uçurumda bu bir **avantaj**. Rastgele bir hamlenin uçuruma düşürebileceğini hesaba katıp bir sıra içeriden gidiyor ve 5 kat az düşüyor (0.066'ya karşı 0.352, return 0.744'e karşı 0.473).
- Uzun labirentte aynı özellik bir **dezavantaj**. Keşfin bedeli uzak hedefin sinyalini siliyor.
- Q-learning keşfi değerlerine katmaz. Uçurumda bu yüzden düşer, labirentte bu yüzden çökmez.
- Sunum için tek cümle: **"On-policy, keşfettiği gibi değerlendirir; off-policy, en iyi oynasaydı ne olacağını değerlendirir."**

**4. Çökmediği zaman SARSA biraz daha hızlı.** Kalıcı optimal olan run'larda SARSA'nın medyanı daha erken:
- 15x15'te 281'e karşı 401. Aynı (labirent, seed) çiftlerinin 11/18'inde SARSA daha erken.
- 31x31'de 738.5'e karşı 976. Çiftlerin 10/12'sinde SARSA daha erken.

Bunu bu deneyde açıklamadık. Bir olasılık şu: SARSA'nın hedefi keşif hamlelerini de içerdiği için greedy yoldan sapmayı daha çabuk cezalandırıyor. Bu bir hipotez, test edilmedi.

**5. SARSA'nın "uzun ama varan" yolları.** 4 adım uzun olan iki run, ölçekleme deneyindeki "neredeyse eşit iki yol" durumu. 15x15 labirent 2'deki 60 / 44 ise belirgin biçimde uzun. Uçurumdaki gibi, ε altında daha az riskli (daha az çıkmaz sokak yanından geçen) bir yolu tercih etmiş olabilir. Bu da test edilmedi.

**6. Demo ve config'ler değişmez.** Demo sayfası ve labirent config'leri Q-learning kullanıyor ve 40/40 labirent run'ında optimal. SARSA labirent config'imiz yok. Çöküş, raporun "Sonuçlar ve tartışma" bölümü için bir bulgu, düzeltilecek bir hata değil. SARSA'yı labirentte kullanmak istesek γ = 0.999 ya da daha erken düşen bir ε gerekirdi.

**7. Metrik seçimi hakkında bir not.** Yalnızca "son greedy = BFS" ölçülseydi, 31x31'de SARSA için "12/20" görür ve bunu "biraz daha az güvenilir" diye okurduk. "Son 100: başarı %65" ve "adım / BFS 4.29" sütunları çöküşü ortaya çıkardı. Bu yüzden karşılaştırmada politikanın sonucu ile eğitim davranışı birlikte ölçülüyor.
