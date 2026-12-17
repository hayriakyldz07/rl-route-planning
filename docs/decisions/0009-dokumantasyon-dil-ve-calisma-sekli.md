# 0009 — Dokümantasyon, dil ve çalışma şekli

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #13 Dil, #14 Dokümantasyon, #21 Çalışma şekli

## Bağlam
Projenin ikinci amacı öğrenmedir. Kodun çalışması yetmez: her kararın *neden* verildiği ve her kavramın *ne* olduğu anlaşılmalıdır. Öte yandan kodun da genel kabul görmüş standartlarda kalması gerekir.

## Seçenekler
**Dil:**
1. **Dokümanlar Türkçe, kod ve yorumlar İngilizce (seçildi).**
2. **Her şey Türkçe.** Değişken ve fonksiyon isimleri kütüphane API'leriyle karışır.
3. **Her şey İngilizce.** Öğrenme rahatlığı azalır.

**Doküman türleri:**
1. **Üç ayrı tür (seçildi):** ADR (`docs/decisions/`), öğrenme notları (`docs/learning/`), deney günlüğü (`docs/experiments/`).
2. **Tek büyük README.** Kararlar, kavramlar ve sonuçlar birbirine karışır.

**Çalışma şekli:**
1. **Her adımdan sonra durmak (seçildi):** testleri çalıştırmak, kodu açıklamak, ilgili dokümanı yazmak ve onay beklemek.
2. **Tamamını tek seferde yazmak.** Daha hızlıdır ama öğrenme fırsatı kaybolur.

## Karar
Yukarıdaki seçilen seçenekler. ADR'ler `0000-template.md` biçimini izler: Bağlam / Seçenekler / Karar / Sonuçlar. SPEC'teki 21 karar konuya göre 0001–0009 ADR'lerinde gruplanmıştır.

| ADR | SPEC kararları |
|---|---|
| 0001 Problem ve kapsam | #1, #2, #3, #11 |
| 0002 Ortam tasarımı | #4, #6, #8 |
| 0003 Algoritma ve başarı ölçütü | #5, #12 |
| 0004 Ödül tasarımı | #7 |
| 0005 Keşif stratejisi | #9 |
| 0006 Harita formatı ve doğrulama | #10, #19 |
| 0007 Araç zinciri ve çalıştırma | #15, #16, #20 |
| 0008 Arayüz | #17, #18 |
| 0009 Dokümantasyon, dil, çalışma şekli | #13, #14, #21 |

## Sonuçlar
- Yeni bir karar alındığında yeni bir ADR yazılır (0010, …). Eski bir karar değişirse eski ADR silinmez, "Yerine geçildi" olarak işaretlenir.
- İlerleme daha yavaştır ama her adım anlaşılarak ilerler.
