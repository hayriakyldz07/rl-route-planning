# Haritayı bilmeyen bir ajan en kısa yolu öğrenebilir mi? Tabular Q-learning ve SARSA ile grid rota planlama

> **Proje:** `rl-route-planning` · Machine Learning dersi dönem projesi
> **Konuşmacılar:** K1 (0–6. dakika) · K2 (6–15. dakika)
> **Bu rapor ne işe yarar?** Bölümler dersin değerlendirme tablosunun 7 maddesine göre sıralandı. Her bölüm dört parçadan oluşur: maddenin nasıl karşılandığını özetleyen bir kutu, içerik, kanıt linkleri (kod, karar kayıtları, deney günlükleri, görseller) ve sunumda söylenecek metin.

## Özet
Bir grid haritasında başlangıçtan (S) hedefe (G) en kısa yolu, **haritayı hiç görmeyen** bir ajana deneme-yanılma ile öğrettik. İki tabular pekiştirmeli öğrenme yöntemini, Q-learning ve SARSA'yı, iki referansla karşılaştırdık: rastgele ajan (alt sınır) ve haritayı bilen BFS (üst sınır).
- **Q-learning,** 15×15 ve 31×31 labirentlerde 40 run'ın 40'ında BFS'in bulduğu en kısa yolu buldu.
- **SARSA,** uçurum haritasında eğitim sırasında 5 kat daha az düştü. Ama uzun labirentlerde 20 run'ın 7'sinde **çöktü**. Çöküşün nedenini bulduk ve iki tahminle doğruladık.
- **Ana sonuç:** "Hangi model daha iyi?" sorusunun cevabı ortama ve ölçüte bağlı. İki sonuç da on-policy ile off-policy öğrenmenin aynı farkından geliyor.

---

## 1. Problem tanımı ve pratik önemi (10 puan)

> **Bu madde nasıl karşılandı:** Problem bir Markov Karar Süreci (MDP) olarak tanımlandı. RL'nin neden seçildiği ve BFS'in rolü açıkça yazıldı. Pratik karşılıkları kaynaklarıyla verildi.

**Problem.** H×W boyutunda bir grid düşünelim. Hücrelerin bir kısmı duvar. Ajan S'den başlar ve G'ye en az adımla varmak ister. Her adımda dört hamleden birini seçer: yukarı, sağ, aşağı, sol. Ajan haritayı **bilmez**: duvarların yerini ve G'nin nerede olduğunu ancak deneyerek öğrenir.

**MDP olarak** ([01-mdp](learning/01-mdp.md)):

| Öğe | Bizde |
|---|---|
| Durum s | Ajanın bulunduğu hücre (H·W durum) |
| Aksiyon a | 4 hamle |
| Geçiş | Deterministik. Duvara çarpan ajan yerinde kalır. Uçurumda S'ye geri döner |
| Ödül r | Hedef +1, her adım −0.01, duvar −0.1, uçurum −1 ([ADR 0004](decisions/0004-odul-tasarimi.md)) |
| İndirim γ | 0.99 |
| Episode sonu | G'ye varınca (`terminated`) ya da 4·H·W adımda (`truncated`) |

Bu ödülle getiriyi en büyütmek, en kısa yolu bulmakla aynı şey. k adımlık bir yolun getirisi **G(k) = 2·γ^(k−1) − 1**, ve bu ifade k ile kesin olarak azalır ([04-reward-design](learning/04-reward-design.md)).

**Neden BFS yerine RL?** Haritayı biliyorsak en kısa yol BFS ile kesin olarak bulunur (Moore, 1959). Projenin amacı BFS'i yenmek değil. Soru şu: **ortamın modeli bilinmiyorsa**, ajan sadece deneyerek aynı sonuca ulaşabilir mi? BFS'i bu yüzden **hakem** olarak kullanıyoruz: öğrenilen yolu kesin doğru cevapla karşılaştırıyoruz.

**Pratik önemi.** Modelin bilinmediği ya da sürekli değiştiği rota problemleri:
- Bilinmeyen bir ortamda gezinen robotlar
- Oyunlardaki ajanlar
- Ağlarda paket yönlendirme: Q-learning'in ilk uygulamalarından biri olan "Q-routing" (Boyan ve Littman, 1994)

Grid labirent bu problemlerin küçük ve **doğruluğu kesin ölçülebilen** bir modeli. Uçurum haritası ise "eğitim sırasında hata yapmanın bedeli olan" ortamları temsil ediyor: gerçek bir robot eğitimde de düşer.

**Kanıt:** [SPEC.md](../SPEC.md) · [01-mdp](learning/01-mdp.md) · [04-reward-design](learning/04-reward-design.md) · [05-bfs-baseline](learning/05-bfs-baseline.md)

**Sunum metni (K1, 0–2. dk, görsel: `harita-seti.png`'den 15×15 labirent):**
> "Elimizde bir labirent var: S'den G'ye en kısa yolu arıyoruz. Haritayı bilseydik bu kolay olurdu, BFS bunu milisaniyede çözer. Ama ajanımız haritayı görmüyor. Sadece bir hamle yapıyor ve karşılığında bir sayı alıyor: adım başına küçük bir ceza, duvara çarparsa daha büyük bir ceza, hedefe varırsa +1. Soru şu: sadece bu sayılarla, deneyerek, BFS'in bulduğu yolu bulabilir mi? Bu, modeli bilinmeyen her rota probleminin küçük bir modeli: robotlar, oyun ajanları, ağ yönlendirme. BFS bizim için rakip değil, hakem."

---

## 2. Veri seti: kaynak ve referanslar (10 puan)

> **Bu madde nasıl karşılandı:** RL'de sabit bir veri tablosu yoktur. Veri iki katmanlıdır ve ikisi de aşağıda belgelendi: (1) seed'den tekrar üretilebilen **ortam seti**, (2) ajanın topladığı **(s, a, r, s′) geçişleri**. Kaynaklar ve referanslar verildi ([ADR 0019](decisions/0019-degerlendirme-tablosu-eslemesi.md), [09-ml-tablosu-ve-rl](learning/09-ml-tablosu-ve-rl.md)).

### 2.1 Ortam seti

| Harita | Kaynak | Boyut | Serbest hücre | Duvar / uçurum | BFS (adım) |
|---|---|---|---|---|---|
| `2x2` | Elle yazıldı (v1) | 2×2 | 4 | 0 | 2 |
| `4x4` | Elle yazıldı (v1) | 4×4 | 11 | 5 | 4 |
| `8x8` | Elle yazıldı (v1) | 8×8 | 38 | 26 | 16 |
| `maze-15x15-s1-l05` | `mazegen`, seed 1, `loop_ratio` 0.05 | 15×15 | 129 | 96 | 60 |
| `maze-31x31-s1-l05` | `mazegen`, seed 1, `loop_ratio` 0.05 | 31×31 | 522 | 439 | 116 |
| `cliff-4x12` | Sutton ve Barto (2018), Örnek 6.6 | 4×12 | 38 | 10 uçurum | 13 |

Bunlara ek olarak deneylerde ve demoda labirentler **bellekte, seed'den** üretilir. Aynı seed her zaman aynı labirenti verir.
- Boyutlar: 9, 15, 31
- `loop_ratio`: 0 (tek yol), 0.05, 0.25 (çok döngü)
- Labirent seed'leri: deneylerde 1–5, demoda 1–9999

Labirent üretici "recursive backtracker" algoritmasıdır, yani derinlik öncelikli arama ile kurulan mükemmel bir labirent (Buck, 2015). Ardından `loop_ratio` kadar duvar kaldırılarak döngüler açılır ([06-labirent-uretimi](learning/06-labirent-uretimi.md), [ADR 0014](decisions/0014-labirent-uretimi.md)).

![Harita seti](sunum/img/harita-seti.png)

### 2.2 Deneyim: ajanın topladığı veri
Ajan her adımda bir geçiş kaydeder: (bulunduğu hücre, hamle, ödül, vardığı hücre). Her eğitim bu geçişleri `events.jsonl` dosyasına episode özetleri ve snapshot'lar olarak yazar.

| Ayar | Q-learning: geçiş / run | Rastgele ajan: geçiş / run |
|---|---|---|
| 15×15 labirent, 800 episode | 0.11 M | 0.72 M |
| 31×31 labirent, 2000 episode | 0.99 M | 7.68 M |
| Uçurum, 5000 episode | 0.09 M | 0.95 M |

Bu raporun iki büyük deneyi şu kadar geçiş topladı:
- Ölçekleme deneyi: 240 run, ~393 M geçiş
- Algoritma karşılaştırması: 180 run, ~271 M geçiş

**Supervised learning'den farkı:** veri etiketsiz, ardışık geçişler birbirine bağlı ve **veriyi ajanın politikası belirliyor**. Politika kötüleşirse veri de kötüleşir. Bölüm 6'daki SARSA çöküşü tam olarak bu (ayrıntı: [09-ml-tablosu-ve-rl](learning/09-ml-tablosu-ve-rl.md) §1).

**Kanıt:** [maps/](../maps/) · [`routeplan.mazegen`](../src/routeplan/mazegen.py) · [ADR 0019](decisions/0019-degerlendirme-tablosu-eslemesi.md) · [karşılaştırma CSV'si](experiments/data/2026-12-24-algoritma-karsilastirma.csv) (`env_steps` sütunu)

**Sunum metni (K1, 2–3. dk, görsel: `harita-seti.png`):**
> "RL'de hazır bir veri tablosu yok. Verinin iki katmanı var. Birincisi ortamlar: elle yazdığımız küçük haritalar, seed'den ürettiğimiz labirentler ve Sutton ile Barto'nun kitabındaki uçurum haritası. İkincisi deneyim: ajan her adımda 'şuradaydım, şunu yaptım, şunu aldım, buraya vardım' diye bir kayıt topluyor. 31×31 labirentte bir eğitim yaklaşık bir milyon kayıt topluyor. Önemli fark şu: bu veriyi ajan kendi kararlarıyla topluyor. İyi oynadıkça daha iyi veri topluyor. Kötü oynarsa veri de kötüleşiyor. Bunun sonucunu birazdan göreceğiz."

---

## 3. Veri ön işleme (10 puan)

> **Bu madde nasıl karşılandı:** Supervised learning'in her ön işleme kavramına projedeki gerçek karşılığı yazıldı. Her biri için "tabularda etkisi var mı, derin RL'de neden kritik" notu eklendi. "Ödülleri ölçekledik" **denmiyor**, çünkü doğru değil. Ölçeklemenin bu yöntemde neden etkisiz olduğu gerekçesiyle anlatıldı.

| Supervised kavramı | Projedeki karşılığı | Tabular Q'da | Derin RL'de (DQN) |
|---|---|---|---|
| Eksik / hatalı veri | `parse_map` şunları **reddeder**: geçersiz karakter, eşit olmayan satırlar, S veya G sayısı 1 değil, S'den G'ye yol yok | Bozuk haritada boşa eğitim yapılmaz | Aynı |
| Kodlama | Durum = `r·W + c` (tek tamsayı) | Q-table'ın satır numarası. Başka bir numaralama sonucu değiştirmez | Kritik: ağa ne verildiği (one-hot, koordinat, görüntü) öğrenmeyi belirler |
| Ölçekleme | Ödüller baştan [−1, +1] aralığında **tasarlandı** | **Etkisiz** (aşağıda) | Kritik: büyük ödüller gradyanları büyütür. DQN ödülleri [−1, +1]'e kırpar (Mnih ve ark., 2015) |
| Özellik seçimi | Durum sadece konum. Hedef sabit olduğu için duruma eklenmedi | Durum sayısı H·W'de kalır | Hedef değişirse duruma eklenmeli |
| Veri toplama planı | ε takvimi: 1.0'dan 0.05'e, eğitimin %70'inde iner | Keşif / sömürü dengesi | Aynı, replay buffer ile birlikte |

**Ölçekleme neden etkisiz?** Bütün ödülleri bir c > 0 sabitiyle çarptığımızı düşünelim:
- Q-learning güncellemesi `Q ← Q + α(r + γ·max Q′ − Q)` hem ödülde hem Q'da doğrusal.
- Q'lar 0'dan başladığı için her güncellemeden sonra her Q değeri tam c katı olur.
- Greedy hamle `argmax Q`. Bütün değerleri aynı pozitif sayıyla çarpmak en büyüğü değiştirmez.
- Sonuç: ajan aynı hamleleri yapar ve aynı yolu öğrenir. Ödülleri [−1, +1]'de tutmamızın sebebi okunabilirlik ve ileride DQN'e geçiş.

**Pratikte en çok etkisi olan "ön işleme" kararı ε takvimi oldu.** Bir labirent için gereken episode sayısını ε'un ne zaman 0.05'e indiği belirliyor:
- 31×31'de 1000 episode'luk bir eğitim 20 run'ın sadece 11'inde optimal; 2000 episode 20/20 ([ölçekleme günlüğü](experiments/2026-12-22-olcekleme.md), yorum 6).
- SARSA'nın çöküşünü de ε'u daha erken düşürmek kaldırdı (Bölüm 6).

**Kanıt:** [`maps.py` doğrulaması](../src/routeplan/maps.py) ve `tests/test_maps.py` · [ADR 0004 ödül tasarımı](decisions/0004-odul-tasarimi.md) · [ADR 0019](decisions/0019-degerlendirme-tablosu-eslemesi.md) · [03-epsilon-greedy](learning/03-epsilon-greedy.md) · [09-ml-tablosu-ve-rl](learning/09-ml-tablosu-ve-rl.md) §2

**Sunum metni (K1, 3–4. dk, görsel: bu bölümdeki tablo):**
> "Ön işlemenin her adımının bizde bir karşılığı var, ama bazıları supervised'dakinden farklı çalışıyor. Hatalı veri: bozuk haritayı, örneğin G'ye yolu olmayanı, eğitimden önce reddediyoruz. Kodlama: her hücre tek bir numara. Ölçekleme konusunda dürüst olalım: ödüllerimiz zaten −1 ile +1 arasında tasarlandı. Bu yöntemde ölçeklemenin bir etkisi de olmazdı: bütün ödülleri 10 ile çarpsak bütün Q değerleri 10 katına çıkar ama en iyi hamle değişmez. Sinir ağıyla çalışan DQN'de ise bu kritik olurdu. Bizde en çok etkisi olan karar ε takvimi, yani ajanın ne kadar süre rastgele keşif yapacağı."

---

## 4. Model geliştirme: algoritmaları uygula ve karşılaştır (25 puan)

> **Bu madde nasıl karşılandı:** İki öğrenen model uygulandı: Q-learning (Watkins, 1989; Watkins ve Dayan, 1992) ve SARSA (Rummery ve Niranjan, 1994). İkisi aynı kodu paylaşır, tek fark güncelleme kuralıdır. İki referansla karşılaştırıldılar: rastgele ajan ve BFS. Üç ortamda, her biri 20 run ile ölçüldü. Toplam 180 run.

### 4.1 Yöntemler
Her iki yöntem de bir **Q-table** tutar: her (durum, hamle) çifti için "buradan bu hamleyi yaparsam toplam ne kazanırım" tahmini. Her adımdan sonra tahmin, gerçekleşen ödül ve bir sonraki durumun değeriyle güncellenir:

| | Güncelleme hedefi | Türü | Ne öğrenir? |
|---|---|---|---|
| **Q-learning** | r + γ · **max** Q(s′, ·) | off-policy | "Bundan sonra hep en iyi hamleyi yapsaydım" değerini |
| **SARSA** | r + γ · Q(s′, **a′**), a′ gerçekten yapılacak hamle | on-policy | "Rastgele hamleleri de dahil, nasıl oynuyorsam" değerini |

Ajan hamleleri **ε-greedy** ile seçer: ε olasılıkla rastgele bir hamle (keşif), yoksa en iyi bilinen hamle (sömürü). ε eğitim boyunca 1.0'dan 0.05'e üstel olarak iner ([03-epsilon-greedy](learning/03-epsilon-greedy.md)). Uçurumda ε = 0.1'de sabit tutulur, çünkü iki yöntemin farkı ancak keşif sürerken görünür ([ADR 0017](decisions/0017-sarsa-ve-ucurum.md)).

**Referanslar (model değil):**
- **Rastgele ajan:** ε = 1, hiç öğrenmez. "Öğrenmeseydik ne olurdu?" sorusunun cevabı.
- **BFS:** haritayı okuyup en kısa yolu kesin olarak hesaplar. Doğru cevabı verir, ama ajanın bilmediği bir şeyi (haritayı) bilir.

### 4.2 Hiperparametreler ve nasıl seçildikleri

| Parametre | Değer | Nasıl seçildi |
|---|---|---|
| α (öğrenme oranı) | 0.1 | Uçurumda α = 0.5 denendi, iki yöntemi de bozdu ([uçurum günlüğü](experiments/2026-12-22-ucurum-sarsa.md), yorum 2) |
| γ (indirim) | 0.99 | Ödül tasarımıyla birlikte: G(k) = 2γ^(k−1) − 1 |
| ε takvimi | 1.0 → 0.05, eğitimin %70'inde | `decay_fraction`'ın 0.5 / 0.7 / 0.9 değerleri arasında ölçülebilir fark yok ([ilk ayar günlüğü](experiments/2026-12-17-ilk-hiperparametre-ayari.md)) |
| Q başlangıcı | 0 | İyimser başlangıç (Q = 1) 6 karşılaştırmanın 6'sında öğrenmeyi yavaşlattı ([ölçekleme günlüğü](experiments/2026-12-22-olcekleme.md), yorum 4) |
| Episode sayısı | 4×4: 250 · 8×8: 1000 · 15×15: 800 · 31×31: 2000 · uçurum: 5000 | 20/20 run'ın optimal olduğu en küçük değer + güvenlik payı |
| Episode sınırı | 4·H·W adım | [ADR 0002](decisions/0002-ortam-tasarimi.md) |

### 4.3 Sonuçlar (20 run, ayrıntı: [karşılaştırma günlüğü](experiments/2026-12-24-algoritma-karsilastirma.md))

| Ortam | Rastgele ajan | Q-learning | SARSA | BFS |
|---|---|---|---|---|
| 15×15 labirent: greedy = BFS | politika yok | **20/20** | 18/20 | 20/20 |
| 15×15: son 100 ep. hedefe varma | %2 | %100 | %100 | – |
| 31×31 labirent: greedy = BFS | politika yok | **20/20** | **12/20** (7 run çöktü) | 20/20 |
| 31×31: son 100 ep. hedefe varma | %0 | %100 | %65 | – |
| Uçurum: greedy yol | – | 13 adım (kenardan) | 15 adım (içeriden) | 13 |
| Uçurum: düşme / episode | 18.3 | 0.352 | **0.066** | – |
| Uçurum: ort. return (tüm eğitim) | −24.6 | 0.473 | **0.744** | – |

![Algoritma karşılaştırması](sunum/img/algo-karsilastirma.png)
![Uçurumda iki yöntemin yolu](sunum/img/ucurum-yollar.png)

**Doğrulama:** Bütün eğitimler aynı eğitim döngüsünden geçer: komut satırı, demo sayfası ve deney script'leri aynı kodu kullanır.
- Uçurum sonuçları, Faz 2'deki ayrı deneyle birebir aynı çıktı.
- Q-table'lar kayıtlı referans dosyalarıyla regresyon testinde karşılaştırılıyor (`tests/test_train_loop.py`).

**Kanıt:** [`agent.py`](../src/routeplan/agent.py) (`update`, `update_sarsa`, `run_episode`) · [`algo_compare.py`](experiments/scripts/algo_compare.py) · [karşılaştırma günlüğü](experiments/2026-12-24-algoritma-karsilastirma.md) · [uçurum günlüğü](experiments/2026-12-22-ucurum-sarsa.md) · [08-sarsa](learning/08-sarsa.md)

**Sunum metni (K1, 4–6. dk, görsel: `deger-yayilmasi-15x15.gif`):**
> "Ajanımız her hücre ve her hamle için bir sayı tutuyor: 'buradan bu hamleyi yaparsam ne kazanırım'. Başta hepsi sıfır. Ajan G'yi ilk bulduğunda, G'nin hemen yanındaki hücre değer kazanıyor. Sonra onun yanındaki... Değer G'den S'ye doğru dalga gibi yayılıyor. Animasyonda koyu mavi bu değer. Dalga S'ye ulaştığı anda en kısa yol ortaya çıkıyor. İki yöntem kullandık. Q-learning 'en iyi oynasaydım ne olurdu' diye öğreniyor. SARSA ise 'nasıl oynuyorsam', yani rastgele denemeler dahil, öyle öğreniyor. Bu küçük fark sonuçlarda büyük bir fark yaratıyor."

**Sunum metni (K2, 6–10. dk, canlı demo, sonra görsel: `algo-karsilastirma.png`):**
> *(Demo: 15×15, Labirent #1, Az döngü → "En kısa rotayı bul" → ~1 sn → animasyonu oynat → film şeridini göster. Sonra 31×31 Tek yol → ~8 sn.)*
> "Şimdi canlı görelim. Rastgele bir labirent oluşturuyorum ve ajanı eğitiyorum. Bir saniye sürdü: 800 deneme, yaklaşık yüz bin adım. Oynatıyorum: başta ajan kayıp, gri hücreler hiç ziyaret edilmemiş. Mavi değer G'den yayılıyor... ve burada ilk kez G'ye ulaşıyor. Dikkat edin: ilk bulduğu yol zaten en kısa yol. Ajan uzun bir yol bulup onu kısaltmıyor. Değer dalgası S'ye ulaştığı an en kısa yolu buluyor. Sonuç: ajan 60 adım, BFS 60 adım.
> Bu tek bir eğitimdi. Karşılaştırmada her yöntemi 20 kez çalıştırdık. Rastgele ajan 31×31'de hedefe neredeyse hiç varamıyor. Q-learning 20'nin 20'sinde en kısa yolu buluyor. SARSA'da ise bir sürpriz var: bunu sonuçlarda anlatacağım."

---

## 5. Uygun metriklerle performans değerlendirmesi (10 puan)

> **Bu madde nasıl karşılandı:** Metrikler iki gruba ayrıldı: öğrenilen politikanın kalitesi ve eğitim davranışının maliyeti. Doğruluk kesin bir referansa (BFS) göre ölçüldü. Her sonuç 20 run'dan geliyor. Medyan ve en kötü değer birlikte veriliyor. Ölçüm işleminin eğitimi değiştirmediği bir testle güvenceye alındı.

| Metrik | Neyi ölçer? | Supervised karşılığı |
|---|---|---|
| **Greedy = BFS** (run oranı) | Eğitimden sonra ε = 0 ile oynanan politika en kısa yolu mu izliyor? | Accuracy. Doğru cevap kesin olarak biliniyor |
| Greedy / BFS | Yanlışsa ne kadar uzun? (1.00 = optimal) | Hata büyüklüğü |
| Greedy G'ye varıyor | Politika hedefe hiç ulaşıyor mu, yoksa döngüde mi? | – |
| **Kalıcı optimal episode** (medyan / en kötü) | Greedy yolun BFS'e eşit olduğu ve bir daha bozulmadığı ilk an | Örnek verimliliği |
| İlk varış episode'u | Keşfin maliyeti: G ilk ne zaman bulundu? | – |
| **Son 100 episode: başarı, adım / BFS, return** | Eğitim sırasında, keşif dahil, ajan nasıl davranıyor? | (RL'ye özgü) |
| Düşme / episode | Uçurumda eğitim sırasında hata yapmanın bedeli | (RL'ye özgü) |
| Ortam adımı / run | Toplanan veri miktarı | Veri seti büyüklüğü |

**Değerlendirme protokolü:**
- **Eğitim/test bölmesi yok.** Tabular ajan tek bir haritayı öğrenir ve sadece onda kullanılır. Bunun yerine eğitim davranışı (ε ile) ve öğrenilen politika (ε = 0) ayrı ayrı ölçülür.
- **Ölçüm eğitimi değiştirmez.** Eğitim sırasındaki greedy kontrolleri ayrı bir rastgele sayı üretecini (RNG) kullanır. Kontrol eklemek ajanın gördüğü veriyi değiştirmez (`tests/test_train_loop.py`).
- **Tek run'a güvenilmez.** Labirentlerde 5 farklı labirent × 4 ajan seed'i, uçurumda 20 seed kullanıldı. Bu, sonucun şanslı bir seed'e bağlı olmadığını gösterir. Supervised'daki çapraz doğrulamanın kabaca karşılığı.

**Metrik seçiminin önemi bu projede somut olarak görüldü.** 31×31'de SARSA için sadece "greedy = BFS: 12/20" ölçseydik, bunu "biraz daha az güvenilir" diye okurduk. "Son 100 episode'da başarı %65" ve "adım / BFS 4.29" ise eğitimin bir noktasında **çöktüğünü** gösterdi.

**Kanıt:** [faz-3-sunum.md](specs/faz-3-sunum.md) karar #18 · [`algo_compare.py`](experiments/scripts/algo_compare.py) · [karşılaştırma günlüğü](experiments/2026-12-24-algoritma-karsilastirma.md), yorum 7 · [09-ml-tablosu-ve-rl](learning/09-ml-tablosu-ve-rl.md) §3, §5

**Sunum metni (K2, karşılaştırma slaydında, ~30 sn):**
> "Başarıyı nasıl ölçtük? En önemli metrik şu: eğitimden sonra ajanı rastgelelik olmadan oynatıyoruz ve yolu BFS ile karşılaştırıyoruz. Doğru cevabı kesin bildiğimiz için bu bir doğruluk ölçüsü. Ama sadece buna bakmadık: eğitim sırasında ajanın ne kadar sık hedefe vardığını, ne kadar düştüğünü, kaç adımda öğrendiğini de ölçtük. Her sonuç 20 ayrı çalıştırmadan geliyor."

---

## 6. Sonuçlar ve tartışma (10 puan)

> **Bu madde nasıl karşılandı:** Dört bulgu. Her biri "neden" sorusunun cevabıyla ve ölçümle birlikte. Ana bulgu, SARSA'nın çöküşü, önceden yanlış tahmin ettiğimiz bir sonuç. Nedeni ek bir deneyle doğrulandı. "Hangi model daha iyi?" sorusuna ortam ve ölçüte bağlı bir cevap verildi. Yaklaşımın sınırları ayrı bir alt bölümde.

### 6.1 Ajan en kısa yolu bir anda buluyor: değer dalgası
Demo labirentlerinde (45 run) G'ye **ilk** ulaşan greedy yol, 45 run'ın 45'inde zaten en kısa yoldu. Ajan uzun bir yol bulup onu kısaltmıyor. Bunun yerine G'nin değeri adım adım geriye yayılıyor ve S'ye ulaştığı anda en kısa yol ortaya çıkıyor. Nedeni şu: her hücrenin değeri komşularının en iyisinden geliyor. Dalga önce G'ye en yakın hücrelere, yani en kısa yolun üzerindeki hücrelere ulaşıyor ([demo günlüğü](experiments/2026-12-22-demo-episodes.md), yorum 4).

![Film şeridi 15x15](sunum/img/film-seridi-15x15.png)

### 6.2 Maliyeti haritanın büyüklüğü değil, yolun uzunluğu belirliyor
Aynı 31×31 grid'de yol uzunluğu 211 adımdan 63 adıma inince, kalıcı optimale ulaşma süresi 975 episode'dan 525'e iniyor. Durum sayısı üçünde de neredeyse aynı. Değişen şey, değerin taşınması gereken mesafe ([ölçekleme günlüğü](experiments/2026-12-22-olcekleme.md), yorum 2).

![Ölçekleme](sunum/img/olcekleme.png)

### 6.3 Ana bulgu: SARSA uzun labirentte çöküyor, uçurumda kazanıyor
**Ne tahmin etmiştik?** Labirentte iki yöntemin aynı sonucu vereceğini. Gerekçemiz şuydu: ε 0.05'e iniyor ve ε küçükken iki güncelleme neredeyse aynı.

**Ne oldu?** 31×31'de SARSA 20 run'ın 7'sinde çöktü:
- İzlediğimiz örnekte ajan önce %97 başarıya ulaşıyor.
- Sonra ~100 episode içinde başarı %3'e düşüyor ve bir daha toparlanmıyor.
- Greedy politika S'nin yanında iki hücre arasında gidip geliyor.

Aynı labirentlerde Q-learning'in 8 run'ının 8'i de optimal.

![SARSA çöküşü](sunum/img/sarsa-cokus.png)

**Neden?** γ = 0.99 ile "hiç varamamanın" değeri yaklaşık **−1**. d adımda varmanın değeri ise 2γ^d − 1; d büyüdükçe bu da −1'e yaklaşır.
- **Q-learning** "en iyi oynasaydım" değerini öğrenir. Onun için d gerçek mesafe (~130 adım), değer ≈ −0.47. Döngüden açıkça iyi.
- **SARSA** "nasıl oynuyorsam" değerini öğrenir. ε ≈ 0.3 iken rastgele hamleler ajanı çıkmaz sokaklara sokuyor ve beklenen yol yüzlerce adıma uzuyor. G'nin sinyali S'ye ulaşamadan kayboluyor ve S'nin yanında bütün hamleler aynı değerde görünüyor (≈ −1.13).
- Gürültü bir döngü seçince ajan G'ye bir daha ulaşamıyor. Yeni veri gelmediği için de değerler düzelmiyor. Bölüm 2'deki "veriyi politika belirler" ilkesinin kötü yüzü.

![İki politikanın sonu](sunum/img/sarsa-cokus-politika.png)

**Doğrulama.** Bu açıklama iki tahminde bulunuyor ve ikisini de başarısız 8 run üzerinde test ettik:

| Değişiklik | SARSA | Q-learning |
|---|---|---|
| Temel (γ = 0.99) | 1/8 | 8/8 |
| γ = 0.999 (ufuk 10 kat uzun) | **8/8** | 8/8 |
| ε daha erken düşüyor | **8/8** | 8/8 |

**Uçurumda tam tersi.** SARSA'nın aynı özelliği, yani keşfin bedelini değerlerine katması, uçurumda bir avantaj. Rastgele bir hamlenin uçuruma düşürebileceğini hesaba katıyor, bir sıra içeriden gidiyor ve eğitimde 5 kat az düşüyor. Q-learning ise "en iyi oynarsam kenar en kısası" diye doğru bir sonuca varıyor, ama eğitimde o kenarda yürürken düşüyor.

> **Tek cümle:** On-policy (SARSA) keşfettiği gibi değerlendirir, off-policy (Q-learning) en iyi oynasaydı ne olacağını değerlendirir. Uçurumda bu SARSA'yı dikkatli yapıyor, uzun labirentte ise uzaktaki hedefi görünmez kılıyor.

### 6.4 Hangi model daha iyi?
Ölçüte bağlı:

| Amaç | Daha iyi | Neden |
|---|---|---|
| Eğitimden sonra en kısa yolu bilmek (bu projenin amacı) | **Q-learning** | 40/40 labirent run'ında optimal. Keşiften etkilenmeden en iyi politikayı öğreniyor |
| Eğitim sırasında az hata yapmak (gerçek robot, uçurum) | **SARSA** | Keşfin riskini hesaba katıyor, 5 kat az düşüyor |
| Uzun yollu ortamda güvenilirlik | **Q-learning** | SARSA'nın ufku, keşif sürerken uzak hedefi göremiyor |

Problemimiz deterministik bir ortamda en kısa yolu bulmak. Eğitim bitince keşif kapanıyor ve eğitimde hata yapmanın bir bedeli yok. Bu yüzden **bizim problemimiz için Q-learning daha iyi**. Demo sayfası da Q-learning kullanıyor.

### 6.5 Yaklaşımın sınırları
1. **Yeni haritaya genelleşmez.** Tabular ajan bir haritayı ezberler. Bir duvar eklenince ya da harita değişince öğrendiği hiçbir şey işe yaramaz ve baştan eğitmek gerekir. BFS ise yeni haritayı anında çözer.
2. **Durum uzayı büyüdükçe pahalılaşır.** 15×15'te ~0.1 M, 31×31'de ~1 M geçiş gerekiyor. Maliyeti yol uzunluğu belirliyor (6.2). Çok daha büyük haritalarda ya da sürekli durumlarda (gerçek bir robotun konumu gibi) tablo yaklaşımı çalışmaz.
3. **Hiperparametreye duyarlı.** Episode sayısı ve ε takvimi yanlış seçilirse ajan döngüde kalıyor. Örneğin 31×31'de 1000 episode ile 20 run'ın sadece 11'i optimal. γ'nın belirlediği ufuk, SARSA'nın çöküşünün sebebi.
4. **Deterministik ortam, sabit hedef.** Kaygan zemin (rastgele geçişler) ya da değişen bir hedef denenmedi. Hedef değişseydi duruma eklenmesi gerekirdi.
5. **Haritayı bilen biri için gereksiz.** Harita biliniyorsa BFS hem kesin hem çok daha hızlı. RL'nin değeri modelin bilinmediği durumda.

**Sonraki adımlar:**
- **DQN:** Q-table yerine bir sinir ağı. Haritalar arasında genelleşebilir. Burada kodlama ve ödül ölçekleme gerçekten kritik hale gelir (Bölüm 3).
- **Expected SARSA:** keşfi beklenen değerle hesaba katar, SARSA'nın gürültüsünü azaltır.
- **Rastgele geçişler:** kaygan zemin.

**Kanıt:** [karşılaştırma günlüğü](experiments/2026-12-24-algoritma-karsilastirma.md) · [`sarsa_collapse.py`](experiments/scripts/sarsa_collapse.py) · [ölçekleme günlüğü](experiments/2026-12-22-olcekleme.md) · [demo günlüğü](experiments/2026-12-22-demo-episodes.md) · [uçurum günlüğü](experiments/2026-12-22-ucurum-sarsa.md) · [07-kesif-ve-olcekleme](learning/07-kesif-ve-olcekleme.md) · [08-sarsa](learning/08-sarsa.md)

**Sunum metni (K2, 10–13. dk, görseller: `sarsa-cokus.png` → `sarsa-cokus-politika.png` → `ucurum-yollar.png` → `olcekleme.png`):**
> "Sürprize gelelim. Labirentte Q-learning ile SARSA'nın aynı sonucu vereceğini tahmin etmiştik. Yanılmışız. Bu grafikte 31×31 bir labirentte iki yöntemin eğitimi var. İkisi de başta öğreniyor. SARSA yüzde 97'ye kadar çıkıyor, sonra birden çöküyor ve bir daha toparlanmıyor. Sağdaki resimde sonucu görüyorsunuz: Q-learning hedefe gidiyor, SARSA başlangıcın hemen yanında iki hücre arasında gidip geliyor.
> Neden? SARSA 'nasıl oynuyorsam' onu öğreniyor. Ajan hâlâ çok rastgele hamle yaparken, uzun labirentte o rastgele yürüyüş yüzlerce adım sürüyor. Bu kadar uzaktaki bir ödülün değeri neredeyse sıfıra iniyor ve ajan hedefi görmez hale geliyor. Bu açıklamayı test ettik: ajanın daha uzağı görmesini sağlayınca ya da rastgeleliği daha erken azaltınca çöküş tamamen kayboldu.
> İlginç olan şu: aynı özellik uçurumda SARSA'yı kazandırıyor. Rastgele bir adımın uçuruma düşürebileceğini hesaba katıyor ve bir sıra içeriden gidiyor. Beş kat daha az düşüyor. Yani 'hangisi daha iyi' sorusunun cevabı ortama bağlı. Bizim problemimiz için, en kısa yolu bulmak için, Q-learning daha iyi."

**Sunum metni (K2, 13–15. dk, sınırlar ve soru-cevap):**
> "Sınırlarımız: Bu ajan bir haritayı ezberliyor. Bir duvar ekleseniz baştan öğrenmesi gerekir. Harita büyüdükçe, özellikle yol uzadıkça, maliyet artıyor. Ve haritayı biliyorsanız BFS her zaman daha iyi. RL'nin değeri haritanın bilinmediği yerde. Sonraki adım olarak tabloyu bir sinir ağıyla değiştirmek, yani DQN, ajanın farklı haritalara genelleşmesini sağlayabilir. Teşekkürler, sorularınızı alalım."

---

## 7. Sunum (25 puan)

> **Bu madde nasıl karşılandı:** 15 dakikalık akış iki konuşmacıya bölündü. Her bölümün görseli ve metni hazır (bu raporun "Sunum metni" kutuları). Canlı demo bir yedek GIF'le güvenceye alındı. Olası sorular için kısa cevaplar hazırlandı. Slaytlar: `docs/sunum/sunum.pptx` (Adım 8).

### 7.1 Akış

| Süre | Bölüm | Konuşmacı | Görsel | Rapor |
|---|---|---|---|---|
| 0–2 | Problem ve MDP | K1 | `harita-seti.png` (15×15) | §1 |
| 2–4 | Veri seti ve ön işleme | K1 | `harita-seti.png`, ön işleme tablosu | §2, §3 |
| 4–6 | Yöntem: Q-learning, SARSA, ε-greedy | K1 | `deger-yayilmasi-15x15.gif` | §4.1 |
| 6–10 | **Canlı demo** ve karşılaştırma | K2 | Demo sayfası → `algo-karsilastirma.png` | §4.3, §5 |
| 10–13 | Sonuçlar ve tartışma | K2 | `sarsa-cokus.png`, `sarsa-cokus-politika.png`, `ucurum-yollar.png`, `olcekleme.png` | §6 |
| 13–15 | Sınırlar, sonraki adımlar, soru-cevap | K2 | Sınırlar listesi | §6.5 |

### 7.2 Canlı demo planı
- **Açmak:**
  ```powershell
  streamlit run dashboard/app.py
  ```
  Ardından kenardaki `»` menüsünden **🎬 Demo**'ya geçilir.
- **Gösterilecek iki labirent:**
  1. **15×15, Az döngü, Labirent #1.** Eğitim ~1 sn. Hikâyesi film şeridinde: kayıp → değer yayılıyor → ilk varış (ep 361) → bozuldu (381) → kalıcı optimal (421).
  2. **31×31, Tek yol.** Eğitim ~8 sn. Bu sürede "şu anda ~1 milyon adım atıyor" denebilir.
- **Ekran:**
  - Tarayıcı tam ekran (F11).
  - Projektör 768 piksel yüksekliğindeyse yakınlaştırma %80–90'a çekilir. Yoksa 31×31 ızgaranın alt satırı ekrana sığmaz ([ADR 0018](decisions/0018-canli-demo-sayfasi.md)).
- **Yedek:** Demo açılmazsa `deger-yayilmasi-15x15.gif` ve `film-seridi-15x15.png` slaytları kullanılır.
- **Prova:** İki konuşmacı akışı bir kez baştan sona, saat tutarak çalar. Demo sınıftaki bilgisayarda/projektörde önceden denenir.

### 7.3 Olası sorular

| Soru | Kısa cevap |
|---|---|
| Neden BFS kullanmıyorsunuz? | Harita biliniyorsa BFS daha iyi. Biz haritanın bilinmediği durumu çözüyoruz ve BFS'i hakem olarak kullanıyoruz. |
| Veri setiniz ne? | Ortamlar (6 harita + seed'den labirentler) ve ajanın topladığı geçişler (31×31'de run başına ~1 M). RL'de veriyi ajan kendisi topluyor. |
| Ölçekleme yaptınız mı? | Ödüller baştan [−1, +1]'de tasarlandı. Tabular Q'da ölçek politikayı değiştirmez, DQN'de değiştirirdi (§3). |
| Neden sadece iki algoritma? | Q-learning ve SARSA tabular RL'nin iki temel yöntemi ve tam olarak bir noktada ayrılıyorlar. Bu farkı iki ortamda, 20'şer run ile ölçtük. Bir sonraki aday Expected SARSA. |
| SARSA'yı labirentte düzeltebilir misiniz? | Evet: γ = 0.999 ya da daha erken düşen bir ε ile 8/8 run optimal oldu (§6.3). |
| Yeni bir haritada çalışır mı? | Hayır, baştan eğitmek gerekir. Bu tabular yöntemin temel sınırı. Çözümü DQN gibi genelleşen yöntemler. |
| Sonuçlarınız şans eseri olabilir mi? | Her sonuç 20 run'dan geliyor (5 labirent × 4 seed ya da 20 seed). Medyan ve en kötü değeri birlikte veriyoruz. |

---

## Kaynakça
- Boyan, J. A. ve Littman, M. L. (1994). Packet routing in dynamically changing networks: A reinforcement learning approach. *Advances in Neural Information Processing Systems 6*, 671–678.
- Buck, J. (2015). *Mazes for Programmers: Code Your Own Twisty Little Passages*. Pragmatic Bookshelf. (Recursive backtracker)
- Mnih, V., Kavukcuoglu, K., Silver, D. ve ark. (2015). Human-level control through deep reinforcement learning. *Nature*, 518, 529–533.
- Moore, E. F. (1959). The shortest path through a maze. *Proceedings of the International Symposium on the Theory of Switching, Part II*, 285–292. Harvard University Press.
- Rummery, G. A. ve Niranjan, M. (1994). *On-line Q-learning using connectionist systems* (Teknik rapor CUED/F-INFENG/TR 166). Cambridge University Engineering Department.
- Sutton, R. S. ve Barto, A. G. (2018). *Reinforcement Learning: An Introduction* (2. baskı). MIT Press. (Örnek 6.6, Cliff Walking, s. 132)
- Towers, M. ve ark. (2024). Gymnasium: A standard interface for reinforcement learning environments. arXiv:2407.17032.
- Watkins, C. J. C. H. (1989). *Learning from Delayed Rewards* (Doktora tezi). King's College, University of Cambridge.
- Watkins, C. J. C. H. ve Dayan, P. (1992). Q-learning. *Machine Learning*, 8(3–4), 279–292.

## Tekrar üretmek
```powershell
pip install -e .[dev]
pytest -q                                                   # 264 test
python -m routeplan.train --config configs/maze-31x31.yaml  # tek eğitim → runs/
python docs/experiments/scripts/algo_compare.py --csv docs/experiments/data/2026-12-24-algoritma-karsilastirma.csv
python docs/experiments/scripts/sarsa_collapse.py
python docs/sunum/export_figures.py                         # docs/sunum/img/
streamlit run dashboard/app.py                              # → 🎬 Demo
```
