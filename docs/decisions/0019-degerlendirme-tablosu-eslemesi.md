# 0019 — Değerlendirme tablosunun RL'ye eşlenmesi: veri seti, ön işleme, modeller

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-22
- **İlgili Faz 3 kararları:** #2, #17–#20 ([faz-3-sunum.md](../specs/faz-3-sunum.md))

## Bağlam
Dersin değerlendirme tablosu (100 puan) supervised learning'e göre yazılmış:
- "Veri seti: kaynak ve referanslar" (10)
- "Veri ön işleme: eksik değer, ölçekleme, özellik çıkarımı/seçimi" (10)
- "Listelenen algoritmaları uygula ve karşılaştır" (25). Hocanın listesinde sadece "Q-learning vb." yazıyor.

Pekiştirmeli öğrenmede hazır bir veri tablosu yoktur. Veriyi ajan, ortamla etkileşerek kendisi toplar. Bu maddelerin RL karşılığını açıkça ve **savunulabilir** biçimde kurmamız gerekiyor. "Sorulursa açıklarız" yaklaşımı yeterli değil.

Bir dürüstlük sorunu da var. İlk taslakta "ödüllerin [−1, +1] aralığına ölçeklenmesi" bir ön işleme adımı olarak geçiyordu. Gerçekte ödüller baştan bu aralıkta **tasarlandı** ([ADR 0004](0004-odul-tasarimi.md)), sonradan ölçeklenmedi. Ayrıca tabular Q-learning'de bütün ödülleri bir sabitle çarpmak bütün Q değerlerini aynı sabitle çarpar ve greedy politikayı değiştirmez.

## Seçenekler
**Ön işleme maddesi:**
1. **Prompt'taki gibi "ödüller ölçeklendi" demek.** Doğru değil. Bir soru gelirse savunulamaz. Reddedildi.
2. **Dürüst eşleme tablosu (seçildi).** Her supervised kavramına projedeki gerçek karşılığı yazılır. "Tabularda neden etkisiz, DQN'de neden kritik" notu eklenir.
3. **Eşleme + ölçek değişmezliği için mini deney.** Daha güçlü bir kanıt olurdu, ama süre kısıtı yüzünden ertelendi. Rapor bu özelliği matematiksel gerekçesiyle anlatır.

**Algoritma maddesi:**
1. **Yeni algoritma eklemek** (Expected SARSA, Value Iteration). Süre 1 haftadan az olduğu için reddedildi.
2. **Q-learning ve SARSA + iki referans (seçildi).** Rastgele ajan alt sınır, BFS üst sınır. Bu ikisi raporda "öğrenen model" olarak değil, **referans** olarak sunulur.

## Karar
**Veri seti (madde 2).** RL'de veri iki katmanlıdır ve raporda ikisi de yazılır:
1. **Ortam seti.** Seed'li ve tekrarlanabilir şekilde üretilen haritalar:
   - elle yazılmış v1 haritaları (2x2, 4x4, 8x8)
   - `mazegen` labirentleri (recursive backtracker + `loop_ratio`)
   - 4x12 uçurum haritası (Sutton & Barto 2018, Örnek 6.6)

   Tabloda her harita için kaynak, boyut, serbest hücre sayısı ve BFS uzunluğu verilir.
2. **Deneyim.** Ajanın topladığı `(s, a, r, s')` geçişleri. Run başına geçiş sayısı (ör. 31x31'de ~2.7 M) raporda verilir.

**Referanslar:**
- Sutton & Barto 2018
- Watkins 1989 (Q-learning)
- Rummery & Niranjan 1994 (SARSA)
- recursive backtracker labirent algoritması

Tam künyeler rapor yazılırken kontrol edilir.

**Ön işleme (madde 3), eşleme tablosu:**

| Supervised kavramı | Projedeki karşılığı | Tabularda | DQN'de |
|---|---|---|---|
| Eksik/hatalı veri temizliği | `parse_map` doğrulaması: geçersiz karakter, eşit olmayan satır, S/G sayısı, yolu olmayan harita **reddedilir** | Hatalı haritada boşa eğitim yapılmaz | Aynı |
| Kodlama (encoding) | Durum = `r·W + c` (tek bir tamsayı indeks) | Q-table'ın satır numarası. Başka bir kodlamayla sonuç değişmez | Kritik: one-hot ya da koordinat girdisi ağın öğrenmesini belirler |
| Ölçekleme | Ödüller [−1, +1] aralığında **tasarlandı**: +1 hedef, −0.01 adım, −0.1 duvar, −1 uçurum | Sabitle çarpmak politikayı değiştirmez (bütün Q'lar aynı oranda ölçeklenir) | Kritik: büyük ödüller gradyanları patlatır. DQN'de ödül kırpma bu yüzden vardır |
| Özellik seçimi | Durum sadece konumdur. Hedef sabit olduğu için duruma eklenmez | Durum uzayı H·W'de kalır | Hedef değişirse duruma eklenmesi gerekir (Faz 3–4 planı) |
| Veri toplama planı | ε takvimi: 1.0 → 0.05, eğitimin %70'inde | Keşif ile sömürü dengesi | Aynı, replay buffer ile birlikte |

**Modeller (madde 4):**
- **Öğrenen modeller:** Q-learning (off-policy) ve SARSA (on-policy).
- **Referanslar:** rastgele ajan (öğrenmeyen alt sınır) ve BFS (ortamın modelini bilen optimal hakem).

Karşılaştırma iki ortamda yapılır:
- **Labirentler (15x15, 31x31).** Beklenti: iki yöntem pratikte aynıdır, çünkü ε 0.05'e iner.
- **Uçurum.** Beklenti: belirgin fark. Q-learning kenardan gider, SARSA güvenli yoldan.

Bu iki sonuç birlikte "bir model neden daha iyi" sorusunun cevabıdır (madde 6): hangisinin daha iyi olduğu ortama ve ölçüte bağlıdır.

## Sonuçlar
- Raporun 2. ve 3. bölümleri bu tabloya dayanır. Bölüm 6'nın sınırlar kısmı da "DQN'de kritik" sütununa bağlanır.
- "Ölçekleme yaptık mı?" sorusuna cevap hazırdır: "Ödülleri baştan ölçekli tasarladık. Tabularda ölçeğin politikaya etkisi yok, nedeni şu..."
- Yeni algoritma olmadığı için 4. madde iki öğrenen modele dayanır. Bunu iki ortam, iki referans ve 20 run'lık istatistikle güçlendiriyoruz.
- **Yeniden açılma koşulu:** hoca ek bir algoritma isterse, ilk aday Expected SARSA'dır: ~15 satır kod, uçurumda kitaptaki karşılaştırma (Sutton & Barto, Şekil 6.3).
