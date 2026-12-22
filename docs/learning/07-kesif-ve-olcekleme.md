# 07 — Keşif ve ölçekleme: büyük haritada neyin pahalı olduğunu ölçmek

> Deney: [2026-12-22 ölçekleme](../experiments/2026-12-22-olcekleme.md) · Script: [`scaling_sweep.py`](../experiments/scripts/scaling_sweep.py) · Karar: [ADR 0015](../decisions/0015-olcekleme-ve-kesif.md)

## Soru
8x8'de (64 hücre) ajan en kısa yolu 100 episode'da öğreniyordu. 31x31'de 961 hücre var, bunun ~500'ü serbest. Harita 15 kat büyüyünce öğrenme ne kadar zorlaşır? Ve **neden** zorlaşır?

Akla iki olası sebep geliyor:
1. **Keşif problemi:** Ajan büyük bir labirentte G'yi rastgele dolaşarak bulamaz. G'yi görmeden +1 ödülünü öğrenemez, yani hiçbir şey öğrenemez.
2. **Yayılma problemi:** Ajan G'yi bulsa bile, G'nin değeri S'ye kadar adım adım geri taşınmak zorunda ([02-q-learning](02-q-learning.md), "Bilgi nasıl yayılır?"). Yol uzadıkça bu iş uzar.

Deneyin amacı bu ikisini birbirinden ayırmaktı.

## Ölçüm: "politika ne zaman doğru oldu?"
v1'de sadece eğitimin **sonunda** bakıyorduk: greedy yol == BFS mi? Bu, "ne zaman" sorusunu cevaplamaz. Bu yüzden eğitim boyunca belirli aralıklarla greedy politikayı (ε = 0, öğrenmeden) bir kez yürütüp BFS ile karşılaştırdık. Üç an kaydettik:

```
episode →   0 ......... ilk hedef ......... ilk optimal ... (bozuldu) ... kalıcı optimal ......... son
            ajan G'yi hiç görmedi   G'yi ilk kez buldu    greedy ilk kez == BFS    bundan sonra hep == BFS
```

- **İlk hedef** keşfin maliyetini ölçer.
- **İlk optimal ile kalıcı optimal** arasındaki fark, politikanın bir süre "titrediğini" gösterir. Bir güncelleme yolu düzeltir, bir sonraki onu başka bir yerde bozar.

> **Neden ayrı bir RNG?** Greedy yürüyüşte eşit Q değerleri rastgele kırılır. Bu rastgelelik ajanın kendi RNG'sinden gelseydi, ölçüm yapmak eğitimin rastgele sayı dizisini kaydırır ve eğitimi değiştirirdi. Ölçüm, ölçtüğü şeyi bozmamalı. Bu fizikteki "gözlemci etkisi"nin yazılımdaki karşılığı.

## Sonuç 1: Keşif değil, yayılma pahalı
31x31'de yol uzunluğuna (`loop_ratio`'ya) göre:

| Labirent | BFS yolu | İlk hedef (medyan) | Kalıcı optimal (medyan) | Adım/run |
|---|---|---|---|---|
| Döngüsüz (0) | 211 | 123 | 975 | 4.35 M |
| Az döngü (0.05) | 106 | 46 | 587 | 2.73 M |
| Çok döngü (0.25) | 63 | 6 | 525 | 1.72 M |

- Ajan G'yi en zor labirentte bile ~120 episode'da buluyor. Kalıcı optimal olması ise ~1000 episode alıyor. **Sürenin çoğu G bulunduktan sonra harcanıyor.**
- Grid ve durum sayısı üç satırda neredeyse aynı. Maliyeti değiştiren yolun uzunluğu.

Bu yüzden tabular Q-learning için "büyük harita" demek, aslında "uzun yol" demek. Bilgi G'den geriye her başarılı geçişte bir halka ilerliyor, α = 0.1 ile her geçiş de bilginin sadece %10'unu taşıyor.

> Rastgele keşfin bu kadar iyi çalışmasının bir sebebi `max_steps = 4·H·W`. 31x31'de bir episode 3844 adıma kadar sürebiliyor. Uzun episode'larda rastgele yürüyüş bile labirentin büyük kısmını geziyor. Bunun bedeli ilk episode'ların çok uzun olması. Run başına milyonlarca adımın büyük kısmı bunlardan geliyor.

## Sonuç 2: İyimser başlangıç her zaman yardım etmez
**İyimser başlangıç** fikri şu: Q-table'ı gerçekçi her değerden büyük bir sayıyla (`q_init = 1.0`) başlat. Ajan denemediği her hamleyi "harika olabilir" diye görür. Bir hamleyi deneyip gerçek değerini öğrendikçe o hamle "sönükleşir", ajan da sıradaki denenmemiş hamleye geçer. Rastgele (ε) keşfe göre daha **sistematik** bir keşif.

Beklenti hızlanmaydı. Ölçüm tersini gösterdi: 6 karşılaştırmanın 6'sında da `q_init = 1.0` daha yavaş.

**Neden?**
1. **Ajan zaten iyimserdi.** Ödülümüzde her adım −0.01. Q = 0 ile başlayınca denenmiş bir hamlenin değeri negatife düşer, denenmemiş hamle 0'da kalır. Yani 0 zaten "denenmemiş hamle daha iyi görünür" etkisini yaratıyor. Buna v1 deneyinde **örtük iyimserlik** demiştik ([03-epsilon-greedy](03-epsilon-greedy.md), [v1 deneyi](../experiments/2026-12-17-ilk-hiperparametre-ayari.md)). `q_init = 1.0` aynı şeyi daha güçlü yapıyor.
2. **Fazla iyimserlik geç sönüyor.** α = 0.1 ile bir güncelleme, aradaki farkın sadece %10'unu kapatır. Gerçek değeri 0.3 olan bir hamle 1.0'dan başlarsa, n denemeden sonra değeri yaklaşık `0.3 + 0.7 · 0.9ⁿ` olur. Gerçek değere 0.05 yaklaşması için ~25 deneme gerekir. Bu sürede greedy politika, aslında kötü olan ama "henüz yeterince denenmemiş" hamleleri seçmeye devam eder. Q = 0'da bu fark çok daha küçük, o yüzden çabuk kapanıyor.

**Ama bir yerde işe yaradı.** Çok döngülü 31x31'de (`loop_ratio` 0.25) `q_init = 0` ile 20 run'ın 2'si başarısız oldu: greedy yol BFS'ten 4 adım uzundu. Bu v1'de hiç görmediğimiz bir hata:

| | v1 (8x8) ve az döngülü labirent | Çok döngülü labirent |
|---|---|---|
| Hata türü | Döngü (greedy = `max_steps`) | Biraz uzun yol (68 yerine 64) |
| Sebep | G'ye giden zincir kopuk | Kısa alternatif yeterince denenmemiş |

Çok döngülü haritada birbirine çok yakın uzunlukta birçok yol var. Ajan bir yolu iyice öğrenince, ondan 4 adım kısa ama az uğradığı bir koridorun değeri hiç oturmamış olabilir. İyimser başlangıç her alternatifin gerçekten denenmesini zorladığı için bu hatayı kapattı (20/20).

**Ders:** İyimser başlangıç **hız** kazandırmıyor, **güvenilirlik** kazandırıyor. Bedelini de eğitim süresiyle ödetiyor. Hangisinin önemli olduğu haritaya bağlı. Config'lerimizin haritasında (`loop_ratio` 0.05) hata yok, bu yüzden `q_init` 0 kaldı.

## Sonuç 3: "Burada optimal oldu" ≠ "bu kadar eğitim yeter"
3000 episode'luk eğitimde 15x15'in en geç kalıcı optimali 380. episode'du. Buradan "400 episode yeter" sonucunu çıkarmak cazip. Denedik: 400 episode'luk eğitim 20 run'ın sadece 14'ünde başarılı.

Sebep ε takvimi. ε, eğitimin %70'inde 1.0'dan 0.05'e iner ([03-epsilon-greedy](03-epsilon-greedy.md)). Yani takvim **toplam** episode sayısına bağlı:

| Toplam episode | ε hangi episode'da 0.05'e iner | 380. episode'daki ε |
|---|---|---|
| 3000 | 2100 | ~0.58 |
| 400 | 280 | 0.05 |

Uzun eğitimde ajan 380. episode'a vardığında hâlâ bolca keşif yapıyor. Kısa eğitimde ise 280. episode'da keşfi neredeyse bırakmış. G'ye giden zinciri kurmadan keşfi bırakan ajanın greedy politikası bir döngüde kalıyor. Başarısız 6 run'ın hepsinde greedy uzunluk tam `max_steps`.

Bu yüzden seçilen her değer **kendi** ε takvimiyle yeniden doğrulandı:

| Boyut | Denenen | Sonuç | Seçilen |
|---|---|---|---|
| 15x15 | 400 / 600 / 800 | 14/20, 20/20, 20/20 | **800** (eski: 3000) |
| 31x31 | 1000 / 1500 / 2000 | 11/20, 20/20, 20/20 | **2000** (eski: 10000) |

600 ve 1500 de yetiyor, ama kalıcı optimal eğitimin %77'sinde geliyor, pay dar. 800 ve 2000'de bu oran %55–58.

## Kısaca
- Tabular Q-learning 31x31 labirenti de öğreniyor (240 run'ın 238'i).
- Büyük haritada pahalı olan **G'yi bulmak değil**, G'nin değerini **uzun bir yol boyunca geri yaymak**.
- Ödül tasarımımız zaten örtük bir iyimserlik içeriyor. Ek iyimserlik (`q_init = 1.0`) yavaşlatıyor, ama çok yollu haritada yanlış kısa yolu kaçırma hatasını önlüyor.
- Bir hiperparametrenin "yeterli" değeri, takvimi değiştiren her ayarla yeniden ölçülmeli.
- **Sonraki not:** [08-sarsa](08-sarsa.md), SARSA ve uçurum. Keşfin kendisinin bir **maliyeti** olduğunda, yani her rastgele hamle uçuruma düşebiliyorsa, ne değişir?
