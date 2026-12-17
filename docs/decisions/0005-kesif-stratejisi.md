# 0005 — Keşif: üstel azalan ε-greedy (1.0 → 0.05)

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #9 Keşif

## Bağlam
Ajan, Q-table'ı ancak denediği (durum, aksiyon) çiftleri için öğrenebilir. Hep "şu an en iyi görünen" aksiyonu seçerse (sömürü / exploitation) daha iyi yolları hiç keşfedemeyebilir. Hep rastgele davranırsa da öğrendiğini kullanamaz. Bu, **keşif–sömürü ikilemi**dir.

## Seçenekler
1. **Sabit ε (ör. 0.1).** Başta, ajan hiçbir şey bilmezken keşif yetersiz kalır. Sonda ise gereksiz rastgelelik öğrenme eğrisini gürültülü yapar.
2. **Üstel azalan ε (seçildi).** Başta tam rastgele (ε=1.0) davranır, eğitim ilerledikçe ε düşer. Eğitimin `decay_fraction` kısmında (varsayılan %70) 0.05'e iner ve orada sabit kalır.
3. **İyimser başlangıç (Q'yu yüksek değerlerle başlatmak).** Etkili bir yöntemdir ama ayrı bir kavramdır. Ertelendi, çünkü Q=0 ve negatif adım ödülü zaten hafif bir iyimserlik sağlıyor (bkz. 0004).
4. **UCB / Boltzmann.** Daha karmaşık. v1 için gereksiz.

## Karar
`EpsilonSchedule(start=1.0, end=0.05, decay_fraction=0.7, n_episodes)`:
- `decay = (end/start)^(1/(decay_fraction·n_episodes))`
- `ε(ep) = max(end, start·decay^ep)`

Böylece `ep = decay_fraction·n_episodes` anında ε tam olarak `end` olur.

## Sonuçlar
- Takvim episode sayısıyla otomatik ölçeklenir. 300 veya 10000 episode için aynı config mantığı kullanılır.
- Son %30'luk kısımda ajan çoğunlukla greedy davranır, bu yüzden öğrenme eğrisi en kısa yola yakınsamayı açıkça gösterir.
- Greedy aksiyonda Q değerleri eşitse seçim **seed'li RNG ile rastgele** yapılır. Hep ilk aksiyonu (`argmax`) seçmek ajanı sistematik olarak "yukarı"ya yönlendirirdi.
- Ayrıntılı açıklama: `docs/learning/03-epsilon-greedy.md` (Adım 5).
