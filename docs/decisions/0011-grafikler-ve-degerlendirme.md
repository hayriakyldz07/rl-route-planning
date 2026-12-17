# 0011 — Grafikler ve değerlendirme: uygulama ayrıntıları

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili SPEC kararları:** #5 Algoritma (BFS referans), #12 Başarı, #17 UI. SPEC "Run çıktısı" ve "CLI" bölümleri

## Bağlam
Adım 7'de `plots.py` (öğrenme eğrisi, politika okları, Q ısı haritası) ve `evaluate.py` yazıldı. SPEC ne üretileceğini söylüyor. Ama şu soruları açık bırakıyor:
- Grafik kodu dashboard ile nasıl paylaşılacak?
- PNG'ler ne zaman yazılacak?
- `evaluate` neye güvenecek?
- Grafikler nasıl tasarlanacak?

## Seçenekler ve kararlar

1. **Grafik API'si: PNG dosyası mı yazsın, `Figure` mı döndürsün?**
   **Karar:** Her fonksiyon matplotlib `Figure` nesnesi döndürür. Dosyaya yazma işini `save_figure` / `write_run_plots` yapar. `pyplot` kullanılmaz: global durum tutmaz, thread güvenlidir ve ekran gerektirmez. Dashboard (Adım 8) aynı fonksiyonları bir snapshot'ın Q'su ile çağırıp sayfada gösterebilir. Çizim kodu iki yerde tekrar yazılmaz.

2. **PNG'ler ne zaman yazılır?**
   **Karar:** `train` sırası şöyle: `q_table.npy` → `metrics.json` → PNG'ler → en son `run_end` olayı. ADR 0010'daki "`run_end` görüldüyse bütün dosyalar hazırdır" sözü böylece korunur.

3. **`evaluate` neye güvenir?**
   **Karar:** Yalnızca `q_table.npy` ve `run_start` olayındaki harita satırlarına ve config'e güvenir. Harita `parse_map` ile **yeniden doğrulanır**. BFS ve greedy yol baştan hesaplanır. `metrics.json` sadece karşılaştırma için okunur; farklıysa `NOTE:` satırı basılır. Orijinal `maps/` dosyası sonradan değişse bile eski run doğru değerlendirilir.

4. **Çıkış kodları.**
   **Karar:** Optimalse 0, değilse 1 (SPEC). Kullanılamayan run dizininde 2 döner. Bu durumlar: dizin yok, `q_table.npy` yok (eğitim yarıda kesilmiş), `run_start` yok, harita bozuk. Bu, `train`'in hatalı girdi kodu ile aynıdır (ADR 0010). Böylece bir script "politika kötü" (1) ile "run okunamadı" (2) durumlarını ayırabilir.

5. **Eşit Q değerleri ve tekrar üretilebilirlik.**
   **Karar:** `evaluate`, ajanı config'teki seed ile kurar. Ancak eğitimin sonundaki RNG durumu kaydedilmez, bu yüzden eşit Q değerleri eğitimdekinden farklı kırılabilir. Eğitilmiş bir yolda tam eşitlik pratikte olmaz. Olursa `NOTE:` satırı bunu görünür kılar. RNG durumunu kaydetmek, karşılığına değmeyecek bir karmaşıklık olarak reddedildi.

6. **Öğrenme eğrisi: tek grafik mi, üç panel mi?**
   **Karar:** Ortak episode ekseni olan **üç ayrı panel** (return, adım, ε). Üçünün ölçekleri ilgisiz (−15…1, 0…256, 0…1). Çift y-eksenli tek grafik, olmayan bir ilişkiyi varmış gibi gösterir. Ham değerler soluk çizilir, hareketli ortalama (pencere ≈ episode sayısının %2'si, en az 5) koyu çizilir. Adım panelinde BFS uzunluğu yatay referans çizgisi olarak etiketlenir.

7. **Renkler.**
   **Karar:** Tek seri olduğu için tek renk kullanılır (mavi). Q ısı haritasında **tek tonlu sıralı** bir skala kullanılır: açık = düşük, koyu = yüksek. Gökkuşağı skalası reddedildi: renk körlüğünde ve gri baskıda sıralama okunamaz. Duvarlar koyu gri, greedy yol hücreleri açık mavi. Isı haritasında değerler hücrelere yazılır (≤ 64 hücre). Burada amaç öğrenmek: değerin hedeften geriye doğru nasıl yayıldığı sayılarla görülmeli.

8. **Hiç güncellenmemiş hücre.**
   **Karar:** Q satırı tamamen 0 olan hücrede ok yerine `?` gösterilir. Bu, terminaldeki ASCII politika ile aynıdır. `argmax` bu hücrede "yukarı" derdi ve yanıltıcı olurdu.

## Sonuçlar
- Her run dizininde artık üç PNG var. Maliyet şöyle: üç grafik 8x8'de ~0.4 sn, buna bir kerelik matplotlib import'u ~0.4 sn ekleniyor. `metrics.json`'daki `duration_s` yalnızca eğitimi ölçer, bu süreyi içermez.
- Adım 8'deki dashboard'un Q sekmesi `policy_arrows` ve `q_heatmap` fonksiyonlarını snapshot Q'su ile doğrudan kullanabilir.
- Adım 6'da oluşturulmuş eski run'larda PNG yok. Bunlar silinebilir; `evaluate` onları da değerlendirebilir.
- Haritalar 16x16'ya büyürse hücre içi sayılar okunmaz hâle gelir. O zaman `annotate=False` varsayılan yapılır.
