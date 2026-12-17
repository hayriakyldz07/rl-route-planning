# 0003 — Algoritma: tabular Q-learning; başarı ölçütü: BFS ile birebir eşitlik

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #5 Algoritma, #12 Başarı

## Bağlam
Küçük, ayrık ve deterministik bir ortamımız var. Durum ve aksiyon sayısı az olduğu için her (durum, aksiyon) çifti için bir değer saklayabiliriz (tabular yöntem). Ajanın "öğrendiğini" nesnel olarak nasıl kanıtlayacağımızı da belirlememiz gerekiyor.

## Seçenekler
**Algoritma:**
1. **Q-learning (seçildi).** Off-policy'dir: keşif yaparken bile *en iyi* politikanın değerini öğrenir. Klasik ve en çok anlatılan yöntemdir.
2. **SARSA.** On-policy'dir: keşif politikasının değerini öğrenir. Karşılaştırma için güzel olur ama v1 dışında bırakıldı.
3. **DQN.** Sinir ağı gerektirir. Bu boyutlarda gereksizdir ve öğrenilecek kavram sayısını çok artırır.

**Başarı ölçütü:**
1. **Greedy politika (ε=0) yol uzunluğu == BFS en kısa yol uzunluğu, %100 (seçildi).**
2. **Ortalama getiri eşiği.** Eşik keyfî olur ve "en kısa yol" ile doğrudan ilişkisi zayıftır.
3. **Başarı oranı (hedefe ulaşma).** Hedefe dolambaçlı yoldan ulaşmak da başarılı sayılır. Yetersiz.

## Karar
Q-learning ile eğitim yapılır. Eğitimden sonra ε=0 ile tek bir rollout yapılır. Adım sayısı BFS uzunluğuna **eşit** olmalıdır. BFS ayrıca hatalı haritaları eğitimden önce yakalamak için de kullanılır (bkz. 0006).

## Sonuçlar
- Başarı tek bir boolean'dır (`optimal`). `evaluate` komutunun çıkış kodu buna bağlıdır, bu yüzden testlerde ve CI'da otomatik kontrol edilebilir.
- Ölçüt katıdır: 1 adım fazlası bile başarısızlıktır. Bu bilinçli bir tercihtir, çünkü deterministik ortamda optimum kesin olarak bilinir.
- Birden fazla en kısa yol olabilir. Ölçüt yolun kendisine değil **uzunluğuna** bakar.
