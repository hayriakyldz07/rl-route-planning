# Deney günlüğü

Her deney ayrı bir dosyadır: `YYYY-MM-DD-<konu>.md`.

Her dosyada şunlar bulunur:

- **Amaç:** Bu deneyle neyi öğrenmek istiyoruz?
- **Config:** Kullanılan YAML (veya farkları)
- **Komut:** Çalıştırılan tam komut
- **Sonuç:** `metrics.json` özeti, greedy uzunluk ve BFS uzunluğu
- **Grafik:** `runs/<id>/learning_curve.png` vb. bağlantılar
- **Yorum:** Ne gördük, neden, bir sonraki adım ne?

Tekrar üretilebilmeleri için deney scriptleri [scripts/](scripts/) altında tutulur.

## Deneyler

| Tarih | Deney | Sonuç |
|---|---|---|
| 2026-12-17 | [İlk hiperparametre ayarı](2026-12-17-ilk-hiperparametre-ayari.md) | Episode sayıları ~10 kat azaltıldı (50 / 250 / 1000). `decay_fraction`'ın etkisi yok. |
| 2026-12-22 | [Ölçekleme ve keşif](2026-12-22-olcekleme.md) | 240 run'ın 238'i optimal. Maliyeti yol uzunluğu belirliyor. `q_init = 1.0` yavaşlatıyor ama çok yollu haritada güvenilirliği artırıyor. Labirent config'leri 800 / 2000 episode. |
| 2026-12-22 | [Uçurum: Q-learning ve SARSA](2026-12-22-ucurum-sarsa.md) | Üç öngörü 20/20 sağlandı: Q-learning kenardan gidiyor (13), SARSA bir sıra içeriden (15), eğitimde 5 kat az düşüyor. (b) için 500 değil 5000 episode gerekti. |
| 2026-12-22 | [Demo sayfası episode tablosu](2026-12-22-demo-episodes.md) | 9 seçeneğin hepsi için güvenli değer bulundu (31x31 Tek yol 4000 ep, 7.4 sn). İlk varış her zaman zaten optimal: "uzun yol → kısa yol" evresi yok, değer dalgası S'ye ulaşınca yol bir anda bulunuyor. |
| 2026-12-24 | [Algoritma karşılaştırması](2026-12-24-algoritma-karsilastirma.md) | Rastgele ajan 31x31'de 7.7 M geçiş topluyor ama hedefe hiç varamıyor. Q-learning 40/40 labirent run'ında BFS yolunu buluyor. "Labirentte Q ≈ SARSA" öngörüsü yanlış çıktı: 31x31'de SARSA 7/20 run'da çöküyor (keşfin bedeli uzak hedefin sinyalini siliyor). γ = 0.999 ya da daha erken düşen ε çöküşü kaldırıyor. Uçurum sonuçları birebir tekrarlandı. |
