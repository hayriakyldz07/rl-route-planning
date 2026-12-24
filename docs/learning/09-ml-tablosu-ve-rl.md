# 09 — Değerlendirme tablosu ve RL: supervised kavramlarının karşılıkları

Dersin değerlendirme tablosu supervised learning'e göre yazılmış: veri seti, ön işleme, model karşılaştırması, metrikler. Bu kavramların hepsinin RL'de bir karşılığı var, ama birebir aynı değiller. Bu not her birinin karşılığını ve **neden farklı olduğunu** anlatıyor. Böylece sunumda "veri setiniz ne?" ya da "ölçekleme yaptınız mı?" sorularına ezber değil, gerekçeli cevap verebiliriz. Kararın kendisi [ADR 0019](../decisions/0019-degerlendirme-tablosu-eslemesi.md)'da, kanıtlar [rapor.md](../rapor.md)'de.

## 1. Veri seti: RL'de veriyi ajan kendisi toplar

Supervised learning'de elimizde baştan sabit bir tablo vardır: girdiler ve doğru cevaplar (etiketler). Model bu tabloya bakarak öğrenir.

RL'de böyle bir tablo yoktur. Ajan ortamda hareket eder ve her adımda bir **geçiş** kaydeder:

> (s, a, r, s′) = (bulunduğu hücre, yaptığı hamle, aldığı ödül, vardığı hücre)

Veri seti bu geçişlerin toplamıdır. Bizim projede iki katmanı var:
1. **Ortam seti:** haritalar. Elle yazılanlar (2x2, 4x4, 8x8), `mazegen` ile seed'den üretilen labirentler ve uçurum haritası. Bunlar "verinin geldiği dünya".
2. **Deneyim:** ajanın topladığı geçişler. Örneğin 31x31 labirentte bir Q-learning eğitimi ~1 milyon geçiş topluyor. Karşılaştırma deneyinin 180 run'ı toplam ~271 milyon geçiş topladı.

**Supervised'dan üç önemli fark:**
- **Etiket yok.** Kimse ajana "burada sağa gitmeliydin" demiyor. Sadece bir sayı (ödül) geliyor ve hangi hamlenin bu ödüle yol açtığını ajanın kendisi çıkarmak zorunda. Bu, değerin G'den S'ye adım adım geri yayılmasının sebebi ([02-q-learning](02-q-learning.md)).
- **Veri bağımsız değil.** Ardışık geçişler birbirine bağlı: s′ bir sonraki adımın s'si.
- **Veriyi politika belirliyor.** Ajan neyi denerse onun verisi geliyor. Politika kötüleşirse veri de kötüleşir. Algoritma karşılaştırmasında SARSA'nın çöküşü tam olarak buydu: politika S'nin yanında döngüye girince G'den hiç veri gelmedi ve ajan bunu düzeltemedi ([günlük](../experiments/2026-12-24-algoritma-karsilastirma.md), yorum 2). Supervised learning'de model ne kadar kötü olursa olsun veri seti aynı kalır.

Bir de **veri miktarı** meselesi var. Rastgele ajan 31x31'de Q-learning'in 8 katı geçiş topluyor (7.7 M), ama hiçbir şey öğrenmiyor. RL'de iyi sonuç "çok veri" ile değil, toplanan verinin güncelleme kuralıyla değere dönüştürülmesiyle geliyor. Q-learning öğrendikçe daha kısa episode'lar oynuyor, yani daha az ama daha işe yarar veri topluyor.

## 2. Ön işleme: neyi yaptık, neyi yapmadık

| Supervised kavramı | Bizdeki karşılığı | Tabular Q'da etkisi | Derin RL'de (DQN) |
|---|---|---|---|
| Eksik / hatalı veri | `parse_map` hatalı haritayı reddeder: geçersiz karakter, eşit olmayan satırlar, S veya G sayısı, G'ye yol olmaması | Bozuk haritada boşa eğitim yapılmaz | Aynı |
| Kodlama (encoding) | Durum = `r·W + c`, yani tek bir tamsayı | Sadece Q-table'ın satır numarası. Başka bir numaralama sonucu değiştirmez | Kritik: ağa ne verdiğimiz (one-hot, koordinat, görüntü) öğrenmeyi belirler |
| Ölçekleme | Ödüller baştan [−1, +1] aralığında **tasarlandı** | Yok (aşağıda kanıtı var) | Kritik: büyük ödüller gradyanları büyütür. DQN ödülleri bu yüzden [−1, +1]'e kırpar |
| Özellik seçimi | Durum sadece konum. Hedef sabit olduğu için duruma eklenmedi | Durum sayısı H·W'de kalır | Hedef değişseydi duruma eklenmesi gerekirdi |
| Veri toplama planı | ε takvimi: 1.0'dan 0.05'e, eğitimin %70'inde | Keşif ile sömürü dengesi | Aynı, replay buffer ile birlikte |

**"Ödülleri ölçekledik" demiyoruz, çünkü doğru değil.** Ödüller ilk günden bu aralıkta seçildi ([04-reward-design](04-reward-design.md)). Daha önemlisi, tabular Q-learning'de ölçeklemenin **hiçbir etkisi olmazdı**:

- Bütün ödülleri bir c > 0 sabitiyle çarptığımızı düşünelim. Q-learning güncellemesi `Q ← Q + α(r + γ·max Q′ − Q)` hem r'de hem Q'da doğrusal.
- Q'lar 0'dan başladığı için ilk güncellemeden itibaren her Q değeri de tam c katı olur. Bu, tümevarımla her adımda korunur.
- Greedy hamle `argmax Q`. Bütün değerleri aynı pozitif sayıyla çarpmak en büyüğün hangisi olduğunu değiştirmez. ε-greedy seçimler de aynı kalır.
- Sonuç: ajan **aynı hamleleri** yapar, aynı yolu öğrenir. Sadece Q sayılarının ölçeği değişir.

DQN'de durum farklı: değerleri bir sinir ağı tahmin ediyor ve ağın öğrenme hızı hataların büyüklüğüne bağlı. Orada ödül ölçeği gerçekten bir ön işleme adımıdır.

## 3. Eğitim / test ayrımı yok, değerlendirme protokolü var

Supervised learning'de veri eğitim ve test olarak bölünür, çünkü modelin **görmediği** örneklerde ne yaptığını ölçmek isteriz. Bizim tabular ajanımız tek bir haritayı öğreniyor ve sadece o haritada kullanılıyor. Görmediği bir durum yok, bu yüzden bölme anlamsız.

Onun yerine şunları ayırıyoruz:
- **Eğitim davranışı ile öğrenilen politika.** Eğitimde ajan ε ile rastgele hamleler de yapar. Değerlendirmede ε = 0 alınır ve sadece greedy politika oynatılır. İkisi farklı şeyler ölçer: SARSA uçurumda eğitimde az düşer, ama greedy yolu BFS'ten uzundur.
- **Ölçmek eğitimi değiştirmemeli.** Eğitim sırasındaki greedy kontrolleri ayrı bir RNG kullanır. Böylece kontrol sıklığı ajanın gördüğü veriyi değiştirmez.
- **Tek run'a güvenmiyoruz.** Her sonuç 20 run'dan geliyor (5 labirent × 4 seed ya da 20 seed). Supervised'daki çapraz doğrulamanın (cross-validation) kabaca karşılığı bu: sonucun şanslı bir seed'e bağlı olmadığını gösteriyor.

Supervised'daki "aşırı öğrenme" (overfitting) kavramının bizdeki karşılığı ilginç: tabular ajan bir haritayı **ezberler**, ve bu bilerek yapılan bir seçim. Bir duvar ekleseniz ya da başka bir harita verseniz öğrendiği hiçbir şey işe yaramaz. Bu, raporun "sınırlar" bölümünün ilk maddesi.

## 4. Model ve referans farkı

Tabloda "algoritmaları uygula ve karşılaştır" yazıyor. Karşılaştırmamızda dört yöntem var, ama ikisi model değil:

| Yöntem | Öğreniyor mu? | Haritayı biliyor mu? | Rolü |
|---|---|---|---|
| Rastgele ajan | Hayır | Hayır | **Alt sınır.** "Hiç öğrenmeseydik ne olurdu?" |
| Q-learning | Evet (off-policy) | Hayır | Model |
| SARSA | Evet (on-policy) | Hayır | Model |
| BFS | Hayır | **Evet** | **Üst sınır / hakem.** Doğru cevabı verir |

BFS'i "model" olarak sunmak yanlış olurdu: haritayı okuyabiliyor, yani ajanın bilmediği bir şeyi biliyor. Bizim sorumuz "haritayı bilmeyen bir ajan, sadece deneyerek, BFS'in bulduğu yolu bulabilir mi?".

## 5. Metrikler: accuracy'nin karşılığı ne?

| Supervised | Bizde | Neden |
|---|---|---|
| Accuracy (doğruluk) | **Greedy = BFS** (run oranı) | Doğru cevabı biliyoruz (BFS), öğrenilen yol ya ona eşit ya değil |
| Hata büyüklüğü | Greedy / BFS oranı | Yanlışsa ne kadar yanlış? |
| Loss eğrisi | Return ve adım eğrisi | Eğitim boyunca iyileşme |
| Eğitim süresi / örnek verimliliği | Kalıcı optimal episode, ortam adımı / run | Ne kadar deneyimle öğrendi? |
| — (RL'ye özgü) | Son 100 episode'da başarı, düşme / episode | Eğitim sırasındaki davranış: keşif ne kadar pahalı? |

Son satır supervised learning'de yok, çünkü orada eğitim sırasında "kötü davranmanın" bir bedeli yok. RL'de var: uçurumdaki robot eğitim sırasında gerçekten düşer. SARSA'nın çöküşünü de bu sütunlar gösterdi. Sadece "greedy = BFS" ölçseydik 12/20'yi "biraz daha az güvenilir" diye okurduk. "Son 100 episode'da başarı %65" ise ortada bir çöküş olduğunu söylüyordu.

## Kendini test et
1. Hoca "veri setinizde kaç örnek var?" diye sorarsa ne dersin? *(İki cevap: ortam setinde 6 sabit harita ve seed'den üretilen labirentler var. Deneyim olarak bir 31x31 eğitimi ~1 M (s, a, r, s′) geçişi topluyor. RL'de veriyi ajan kendisi topluyor ve politikası değiştikçe veri de değişiyor.)*
2. Bütün ödülleri 10 ile çarpsaydık 31x31'de ajan aynı yolu öğrenir miydi? *(Evet, aynı hamleleri yapardı. Q-learning güncellemesi doğrusal ve Q'lar 0'dan başlıyor, yani bütün Q'lar 10 kat olur ve argmax değişmez.)*
3. Rastgele ajan Q-learning'den çok daha fazla geçiş topluyor. Neden daha fazla veri daha iyi sonuç vermiyor? *(Rastgele ajan veriden öğrenmiyor ve topladığı veri hep aynı türden: amaçsız dolaşma. Q-learning'in verisi öğrendikçe G'ye giden yola yoğunlaşıyor.)*
4. Neden eğitim/test ayrımı yapmadık? Hangi durumda yapmamız gerekirdi? *(Tek haritayı öğreniyoruz, görmediği durum yok. Ajandan yeni haritalarda çalışmasını isteseydik, ki bu DQN gerektirir, test haritaları ayrı tutulurdu.)*
