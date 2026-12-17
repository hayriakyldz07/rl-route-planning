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
