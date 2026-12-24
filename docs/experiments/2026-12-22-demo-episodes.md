# 2026-12-22 — Demo sayfası: her seçenek için kaç episode?

## Amaç
Faz 3'ün canlı demo sayfası ([faz-3-sunum.md](../specs/faz-3-sunum.md) karar #5–#6, [ADR 0018](../decisions/0018-canli-demo-sayfasi.md)) 3 boyut ve 3 döngü seçeneği sunuyor. Sunum sırasında seyircinin önünde rastgele bir labirent üretilip eğitilecek. Bu yüzden her seçenek için **güvenli** bir episode sayısı lazım: o seçenekte üretilen labirentlerde ajan en kısa yolu bulmalı, eğitim de birkaç saniyeyi geçmemeli.

Faz 2'de yalnızca `loop_ratio` 0.05 doğrulanmıştı (15x15 → 800, 31x31 → 2000). Diğer 7 seçenek ölçülmemişti.

İkinci soru: film şeridi için tasarladığımız "kayıp → döngü → uzun yol → optimal" hikâyesi gerçekte yaşanıyor mu?

## Config
- **Seçenekler:** boyut {9, 15, 31} × döngü {Tek yol 0, Az döngü 0.05, Çok döngü 0.25}.
- **Aday episode sayıları:**
  - 9: 100 / 150 / 200 / 300 / 400
  - 15: 300 / 400 / 600 / 800 / 1200
  - 31: 1000 / 1500 / 2000 / 3000 / 4000 / 6000
- **Tekrar:** her (seçenek, aday) için 5 labirent (maze seed 1–5) × 4 ajan seed'i (0–3) = 20 run. Toplam 960 run.
- **Eğitim:** demonun kendi config'i (`routeplan.demo.demo_config`), yani labirent config'lerinin ayarları:
  - α = 0.1, γ = 0.99
  - ε 1.0 → 0.05 (`decay_fraction` 0.7)
  - `q_init` 0, varsayılan ödüller
  
  Kod yolu CLI ile aynı (`train_loop`). Her aday kendi ε takvimiyle eğitildi. Faz 2'nin uyarısı geçerli: "3000 episode'luk eğitimde 600'de optimal oldu", "600 episode yeter" anlamına gelmez.
- **Başarı:** eğitim sonunda greedy yol == BFS.

## Komut
```powershell
python docs/experiments/scripts/demo_episodes.py --csv docs/experiments/data/2026-12-22-demo-episodes.csv
# Seçim kuralı değişince eğitmeden yeniden özetlemek için:
python docs/experiments/scripts/demo_episodes.py --from-csv docs/experiments/data/2026-12-22-demo-episodes.csv
```
Script: [scripts/demo_episodes.py](scripts/demo_episodes.py). Her run'ın satırı: [data/2026-12-22-demo-episodes.csv](data/2026-12-22-demo-episodes.csv). Tarama 20 paralel süreçle 606 sn sürdü.

## Sonuç

### Episode tablosu
| Boyut | Döngü | BFS ort. | Aday: optimal run (/20) | En küçük güvenli | **Seçilen** | Tek run süresi |
|---|---|---|---|---|---|---|
| 9x9 | Tek yol | 27 | 100: 5, 150: 12, 200: 18, 300: 20, 400: 20 | 300 | **400** | 0.18 sn |
| 9x9 | Az döngü | 22 | 100: 11, 150: 17, 200: 20, 300: 20, 400: 20 | 200 | **300** | 0.18 sn |
| 9x9 | Çok döngü | 16 | 100: 12, 150: 19, 200: 20, 300: 20, 400: 20 | 200 | **300** | 0.15 sn |
| 15x15 | Tek yol | 61 | 300: 7, 400: 14, 600: 20, 800: 20, 1200: 20 | 600 | **800** | 1.27 sn |
| 15x15 | Az döngü | 50 | 300: 8, 400: 14, 600: 20, 800: 20, 1200: 20 | 600 | **800** | 1.01 sn |
| 15x15 | Çok döngü | 37 | 300: 16, 400: 20, 600: 20, 800: 20, 1200: 20 | 400 | **600** | 0.81 sn |
| 31x31 | Tek yol | 211 | 1000: 3, 1500: 11, 2000: 16, 3000: 20, 4000: 20, 6000: 20 | 3000 | **4000** | 7.43 sn |
| 31x31 | Az döngü | 106 | 1000: 11, 1500: 20, 2000: 20, 3000: 20, 4000: 20, 6000: 20 | 1500 | **2000** | 5.09 sn |
| 31x31 | Çok döngü | 63 | 1000: 7, 1500: 20, 2000: 20, 3000: 20, **4000: 19, 6000: 18** | 1500 | **2000** | 4.03 sn |

"Tek run süresi": seçilen değerle maze seed 1 ve ajan seed 42, paralel yük olmadan, snapshot'lar dahil (demodaki gibi).

**Seçim kuralı:** 20/20 olan ve bir sonraki adayı da 20/20 olan en küçük aday bulunur, bir üst aday seçilir. Bu, v1 ve Faz 2'deki "pay bırak" ilkesinin aynısı.

### Film şeridi evreleri (45 demo run: 9 seçenek × maze seed 1–5, seçilen episode, ajan seed 42)
| Ölçü | Sonuç |
|---|---|
| Eğitim sonunda optimal | 45 / 45 |
| G'ye ilk varılan snapshot zaten optimal | **45 / 45** |
| Herhangi bir snapshot'ta BFS'ten uzun ama G'ye varan yol | 1 / 45 |
| İlk varıştan sonra en az bir kez "bozuldu" (yeniden varamıyor) | 23 / 45 |
| Film şeridi kare sayısı | 5–7 |

## Yorum

**1. Ölçülen 45 demo run'ının 45'i de optimal.** Sunumda seçilecek her seçenek için tablo değerleri güvenli. Spec'teki açık soru da kapandı: en uzun eğitim olan 31x31 "Tek yol" 7.4 sn sürüyor, 10 sn eşiğinin altında.

**2. İki farklı başarısızlık türü var.** Başarısız run'ların greedy uzunluklarına bakınca:
- **Bütçe yetmiyor.** Greedy uzunluk = `max_steps` (31x31'de 3844), yani politika döngüde. Episode arttıkça kayboluyor. En zoru 31x31 "Tek yol": maze seed 5'in en kısa yolu 352 adım ve 2000 episode'da 4 seed'in 4'ü de döngüde kaldı. Ölçekleme deneyinin bulgusu burada da geçerli: **maliyeti yol uzunluğu belirliyor.** Tek yollu labirentte yol iki kat uzun olduğu için iki kat episode gerekiyor (4000'e karşı 2000).
- **Neredeyse eşit iki yol.** 31x31 "Çok döngü"de 4000 ve 6000 episode'daki üç hatanın üçü de maze seed 2'de: greedy 68 adım, BFS 64. Bu, [ölçekleme deneyinin](2026-12-22-olcekleme.md) 5. bulgusunun aynısı (orada da maze seed 2, 68 / 64). Çok döngülü labirentte birbirine çok yakın uzunlukta alternatif yollar var. Ajanın az uğradığı koridorun Q değeri oturmamışsa, biraz daha uzun ama iyi bildiği yolu seçiyor. Bu hata **daha uzun eğitimle düzelmiyor**, hatta 6000'de daha sık görüldü.

**3. Bu yüzden seçim kuralı değişti.** İlk kural "o adaydan sonra **bütün** büyük adaylar 20/20 olsun" diyordu. Bütçe hatası için doğru bir kural, ama 2. türdeki hata yüzünden 31x31 "Çok döngü"ye hiçbir değer vermedi. Yeni kural yalnızca bir sonraki adaya bakıyor. Diğer 8 seçenekte sonuç değişmedi.

**4. "Uzun yol" evresi neredeyse hiç yok.** Bu, adımın en öğretici bulgusu. Film şeridini "kayıp → döngü → uzun yol → optimal" diye tasarlamıştık. Ama 45 run'ın 45'inde G'ye ilk varılan snapshot **zaten en kısa yol**. Greedy politika uzun bir yol bulup onu kısaltmıyor. Ya hiçbir yere varamıyor ya da doğrudan en kısa yoldan gidiyor. Nedeni Q-learning'in değeri nasıl yaydığı:
- G'nin +1'i her güncellemede yalnızca bir adım geri taşınır ([02-q-learning](../learning/02-q-learning.md)). S'den bakan greedy politika, değer dalgası S'ye ulaşana kadar "iyi" bir yön göremez ve döngüye girer.
- Dalga S'ye ulaştığında, her hücredeki değer aşağı yukarı "G'ye kalan mesafe"yi kodlar. Yokuş yukarı tırmanan greedy yol da en kısa yol olur.
- Tek yollu labirentte bu zaten zorunlu: döngüsüz her S→G yolu tek yoldur, yani en kısadır.

**5. Politika bir kez bulunca hemen kalıcı olmuyor.** 45 run'ın 23'ünde yol ilk varıştan sonra en az bir kez yeniden kayboluyor ("bozuldu"). ε hâlâ yüksekken yapılan keşif hamleleri bazı Q değerlerini yeniden bozuyor. Ölçekleme deneyindeki "ilk optimal" ile "kalıcı optimal" farkı bu.

## Karar (uygulandı)
- `routeplan.demo.DEMO_EPISODES` yukarıdaki "Seçilen" sütunu ile dolduruldu.
- Film şeridi evreleri ölçülen hikâyeye göre değişti (spec karar #9):
  - kayıp
  - değer yayılıyor (×2)
  - ilk varış · ilk optimal
  - (uzun yol)
  - (bozuldu)
  - kalıcı optimal
  - son
- Sunumda anlatılacak cümle: **"Ajan uzun bir yol bulup kısaltmıyor. Değer G'den geriye doğru yayılıyor; dalga S'ye ulaştığı an yol bir anda en kısa hâliyle ortaya çıkıyor."**
- Açık nokta (Adım 4): 31x31 "Çok döngü"de nadiren "4 adım uzun" sonuç çıkabilir. Bu durumda "Daha uzun eğit" butonu çare değil (bkz. Yorum 2).
