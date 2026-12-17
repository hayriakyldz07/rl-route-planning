# 0012 — Dashboard: uygulama ayrıntıları

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili SPEC kararları:** #17 UI (Streamlit, salt-okunur), #18 Eğitim↔UI bağı. SPEC "Dashboard" bölümü

## Bağlam
SPEC dashboard'un dört sekmesini ve davranışını tanımlıyor. Uygulama sırasında birkaç soru çıktı:
- Okuma mantığı nerede yaşayacak?
- Eğitim çok hızlıyken "canlı izleme" ne anlama geliyor?
- Otomatik yenileme nasıl yapılacak?
- Karşılaştırmada renkler nasıl atanacak?

Bir de deney günlüğünün bulgusu var (2026-12-17): eğitim 8x8'de bile bir saniyenin altında bitiyor.

## Seçenekler ve kararlar

1. **Okuma mantığının yeri.**
   **Karar:** `src/routeplan/runlog.py` (SPEC'in dizin yapısına ek). `RunLog` şunları yapar: `events.jsonl`'u offset'ten artımlı okur, olayları türüne göre ayırır, durumu çıkarır, haritayı yeniden kurar ve bir snapshot Q'su için greedy yolu hesaplar. Streamlit import etmez, bu yüzden normal pytest ile birim testi yazılabilir. `dashboard/app.py` sadece ekranı çizer.

2. **Run durumu.**
   **Karar:** Beş durum var:
   - `finished`: `run_end` var.
   - `aborted`: `run_aborted` var (ADR 0010).
   - `starting`: dosya var, `run_start` yok.
   - `running`: devam ediyor.
   - `stalled`: `run_end` yok ve log 60 sn'dir büyümüyor.

   `stalled` SPEC'te yok. Eğitim süreci `run_aborted` yazamadan öldürülürse (görev yöneticisi, elektrik kesintisi) run sonsuza kadar "çalışıyor" görünürdü. Bu durum bunu önler.

3. **Dosya değişirse.** Dosya, okunan offset'ten kısaysa (silinip yeniden yazılmışsa) baştan okunur.

4. **Canlı izleme ve sonradan oynatma.** Eğitim 8x8/1000 episode'da ~0.2 sn sürüyor. Dashboard'un 2 sn'lik yenilemesi eğitimin ortasını hiç göremez.
   - **Seçenek A:** `train`'e isteğe bağlı yavaşlatma (`--episode-delay`) eklemek.
   - **Seçenek B:** Sadece kaydedilmiş snapshot'ları sonradan oynatmak.

   **Karar: B** (kullanıcı tercihi). Öğrenme süreci snapshot'larda zaten kayıtlı. Yavaşlatma, eğitimi yalnızca izlenebilsin diye bozmak olurdu. Otomatik yenileme yine de var: gelecekteki daha uzun eğitimler için.

5. **Otomatik yenileme mekanizması.**
   **Karar:** Sekmeler bir `st.fragment(run_every=2)` içinde. Yenileme **yalnızca seçili run'lardan biri `running`/`starting` iken** açılır. Bitmiş run'larda sayfa boşuna yenilenmez ve yol oynatma kesilmez. Eğitim bittiğinde fragment bir kez tam sayfa yenilemesi yapar ve yenileme kendiliğinden kapanır. Kenar çubuğu fragment'ın dışında kalır (Streamlit kısıtı). Yeni oluşan run'lar listeye kenar çubuğundaki herhangi bir etkileşimle ya da "Run listesini yenile" düğmesiyle gelir.

6. **Yol oynatma çizimi.**
   **Karar:** Grid HTML/CSS ile çizilir, matplotlib kullanılmaz. Oynatma her adımda yeni bir kare çizer, matplotlib ile kare başına ~0.1 sn sürerdi. Renkler `plots.py` sabitleriyle aynı. Ekranda şunlar görülür:
   - ajanın bulunduğu hücre ("A")
   - o ana kadar ziyaret edilen hücreler
   - bir hücreye birden fazla girildiyse giriş sayısı ("3×")

   Aynı hücrede kalış, duvara çarpma demektir.

7. **Q sekmesi.**
   **Karar:** Adım 7'nin `policy_arrows` ve `q_heatmap` fonksiyonları snapshot Q'su ile çağrılır. Ek olarak, **o snapshot'taki Q ile greedy (ε=0) yol** hesaplanır ve BFS ile karşılaştırılır. Böylece "politika hangi episode'da optimal oldu?" sorusu slider kaydırılarak görülebilir. Bu, öğrenme eğrisindeki adım sayısının (ε'lu davranış) tek başına söyleyemediği bir bilgi (deney günlüğü, yorum 5).

8. **Karşılaştırma renkleri.**
   **Karar:** Sabit sırada 8 kategorik renk var. En fazla 8 run seçilebilir; renkler döngüyle tekrar edilmez. Bir run seçili kaldığı sürece rengini korur: listeden bir run çıkarılınca diğerlerinin rengi değişmez. Ölçüler: return, adım, başarı oranı (hareketli ortalama) ve ε. Normalize seçeneği x eksenini "eğitimin oranı"na (0–1) çevirir.

9. **Öğrenme eğrileri dashboard'da Altair ile çiziliyor.**
   **Karar:** Metrikler sekmesinde etkileşimli Altair grafikleri var: üzerine gelince episode, ham değer ve ortalama okunur. PNG'deki matplotlib eğrisi ise statik çıktı için kalır. Renkler ve "soluk ham + koyu ortalama" düzeni ikisinde de aynı.

10. **Test için run klasörü.**
    **Karar:** `ROUTEPLAN_RUNS_DIR` ortam değişkeni varsayılan klasörü değiştirir. Varsayılan, `dashboard/`'un bir üstündeki `runs/`'tur. Bu yüzden çalışma dizininden bağımsızdır. AppTest testleri geçici bir klasör kullanır.

## Sonuçlar
- `pytest` dashboard'u gerçek bir tarayıcı açmadan test ediyor (`streamlit.testing.v1.AppTest`). Kapsanan durumlar: boş klasör, bitmiş run, çalışan run, geçersiz run, snapshot değiştirme, karşılaştırma.
- Eski 10000 episode'luk run'lar (201 snapshot) da sorunsuz açılıyor (< 0.5 sn).
- Bu kararı yeniden açma koşulu: 16x16+ fazında eğitim dakikalar sürerse canlı izleme anlam kazanır. Bu durumda Seçenek A'ya gerek kalmadan otomatik yenileme zaten çalışır. Ancak `events.jsonl` büyüyeceği için `episodes_frame`'in her yenilemede bütün episode'ları yeniden işlemesi optimize edilmelidir.
