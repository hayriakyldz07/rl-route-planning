# 0010 — Run çıktısı ve event akışı: uygulama ayrıntıları

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #16 Çalıştırma, #18 Eğitim↔UI bağı, SPEC "Run çıktısı" ve "CLI" bölümleri

## Bağlam
SPEC, run dizininin içeriğini ve `events.jsonl` olay türlerini tanımlıyor. Ancak uygulama sırasında SPEC'in açık bıraktığı birkaç soru çıktı: Config'in hangi hâli kopyalanacak? Hatalı girdide çıkış kodu ne olacak? Okuyucu bir dosyanın tamamlandığını nereden anlayacak? Eğitim yarıda kesilirse ne olacak?

## Seçenekler ve kararlar

1. **`config.yaml` kopyası: ham dosya mı, etkin config mi?**
   **Karar: etkin config** (varsayılanlar doldurulmuş hâli). Config'te `alpha` yazılmamışsa bile run dizininde `alpha: 0.1` görünür. Varsayılanlar ileride değişse bile eski run'ın hangi değerlerle eğitildiği kesin olarak bilinir.

2. **Config'te bilinmeyen anahtar** (ör. `episods: 5000`).
   **Karar: hata ver** (`ConfigError`). Sessizce yok saymak, "5000 episode eğittim ama sonuç değişmedi" gibi saatlerce aranacak hatalara yol açar. İç içe anahtarlar da (`rewards.gaol`) kontrol edilir.

3. **Doğrulama sırası.**
   **Karar: Config → harita (BFS dahil) → env/ajan/ε takvimi → ancak ondan sonra run dizini oluşturulur.** Hatalı bir girdi `runs/` altında boş bir dizin bırakmaz.

4. **Çıkış kodları.** SPEC'e göre eğitim bittiğinde optimal olmasa bile çıkış kodu 0'dır, sadece uyarı basılır.
   **Ek karar:** Hatalı config, hatalı harita veya var olan `--run-dir` durumunda çıkış kodu **2** olur ve stderr'e `error: …` yazılır. argparse'ın kendi hatalarında kullandığı kod da 2.

5. **Harita yolu çözümü.** `map: maps/4x4.txt` göreli bir yol.
   **Karar:** Sırayla şunlar denenir: çalışma dizini, config'in dizini, config dizininin bir üstü. Böylece komut hem proje kökünden hem de başka bir yerden çalışır.

6. **Olay sırası ve "bitti" sinyali.**
   **Karar:** `q_table.npy` ve `metrics.json` önce yazılır, **`run_end` en son yazılır.** Dashboard `run_end`'i gördüğünde diğer bütün dosyaların var olduğundan emin olabilir.

7. **Eğitim yarıda kesilirse (Ctrl+C).**
   **Karar:** `{"type": "run_aborted", "episode": i}` yazılır ve hata yeniden fırlatılır. Bu tür SPEC'te yok, ama olmazsa dashboard yarım kalan run'ı sonsuza kadar "çalışıyor" gösterirdi.

8. **Ek alanlar.** `run_start` olayına SPEC'tekilere ek olarak `map_name` ve `max_steps` eklendi. `run_end` ve `metrics.json`'a `greedy_reached_goal` eklendi. Greedy uzunluğun eşit olmaması ile hedefe hiç varılamaması iki farklı başarısızlıktır ve ayırt edilebilmeleri gerekir.

9. **Byte offset'ler ve satır sonları.** Yazıcı `newline="\n"` ile açılır. Windows'ta da `\r\n` yazılmaz. Okuyucu binary modda okur, böylece offset'ler her işletim sisteminde aynı anlama gelir.

10. **Bozuk ama tamamlanmış satır.** `read_events` bunu atlar ve devam eder. Yarım (`\n` ile bitmeyen) son satır ise tüketilmez, bir sonraki okumada yeniden denenir (SPEC).

11. **Terminal çıktısı ASCII.** Politika okları `^ > v <`. Windows konsolunun kod sayfası Unicode okları yazdıramayabilir.

## Sonuçlar
- Her run dizini kendi başına anlamlıdır: etkin config, harita satırları (`run_start` içinde), Q-table ve metrikler bir arada. `evaluate` (Adım 7) haritayı `run_start`'tan okuyabilir, orijinal `maps/` dosyası değişse bile.
- `events.jsonl` boyutu: 2x2 ~34 KB, 4x4 ~259 KB, 8x8 ~1.9 MB. Bunun çoğu Q snapshot'larından geliyor (`snapshot_every: 50`). 16x16+ fazında `snapshot_every` artırılmalı veya Q yuvarlanmalı.
