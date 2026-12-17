# 0016 — Dashboard: canlı takip ve büyük haritalar

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili Faz 2 kararları:** #15, #16 ([faz-2.md](../specs/faz-2.md)). [ADR 0012](0012-dashboard.md)'nin devamı

## Bağlam
v1'de canlı izleme anlamsızdı, çünkü eğitim 2 saniyenin altında bitiyordu (ADR 0012, karar 4). Faz 2'de 31x31 eğitimleri onlarca saniyeden dakikalara çıkacak. Kullanıcı eğitimi dashboard'dan canlı izlemek istiyor.

v1'in yol oynatması büyük haritada iki sebeple işe yaramaz:
1. 31x31'de bir erken episode ~3844 adım sürebilir. 0.15 sn/adım hızla bu ~10 dakikalık bir animasyon demek.
2. Eğitim sürerken sayfa 2 sn'de bir yenilenir ve animasyonu keser.

Ayrıca 961 hücreli ısı haritasına yazılan sayılar okunamaz.

## Seçenekler
**Canlı modda yol görünümü:**
1. **En son snapshot'ı otomatik animasyonla oynatmak.** İlk turda kabul edilmişti. Yukarıdaki iki sebeple 3. turda düzeltildi.
2. **Ziyaret yoğunluğu + greedy yol, animasyonsuz (seçildi).** Hücre başına giriş sayısı tek tonlu skalada gösterilir, üstüne o snapshot'taki greedy yol çizilir. "Ajan nerede takılıyor?" sorusu tek bakışta cevaplanır.

## Karar
- Kenar çubuğunda **"Canlı takip"** anahtarı bulunur, varsayılan açık. Yalnızca seçili run `running` iken etkilidir. Açıkken:
  - Yol oynatma ve Q sekmeleri her yenilemede **en son snapshot**'ı gösterir, snapshot slider'ı gizlenir.
  - Yol oynatma, ziyaret yoğunluğu görünümündedir.
- Canlı takip kapalıyken ya da run bitmişken Yol oynatma'da iki görünüm arasında seçim yapılır: "Adım adım" (v1 animasyonu) ve "Ziyaret yoğunluğu". Yoğunluk görünümü bitmiş büyük run'larda da yararlıdır, çünkü 3844 adımı slider ile gezmek pratik değil.
- **Hücre boyutu** grid'e göre ayarlanır: `clamp(480 / max(H, W), 14, 64)` px. 31x31'de ~15 px olur.
- **Isı haritası sayıları:** N > 15'te yazılmaz (`annotate=False`). Renk skalası kalır ([ADR 0011](0011-grafikler-ve-degerlendirme.md)'in "16x16'da yeniden açılır" notu).
- **Metrikler** sekmesine "greedy yol uzunluğu (snapshot'larda)" grafiği eklenir. BFS yatay çizgiyle gösterilir. Hedefe varılamayan snapshot'lar `max_steps` hizasında ayrı işaretle çizilir.
- Dashboard salt-okunur kalır ([ADR 0008](0008-arayuz-streamlit-ve-gevsek-bag.md), [0013](0013-faz-2-kapsam-ve-sira.md)).

## Sonuçlar
- 31x31 eğitimi sırasında kullanıcı şunları canlı görür:
  - metriklerin akışı
  - greedy yolun ne zaman hedefe ulaştığı ve BFS'e indiği
  - ajanın hangi bölgelerde takılıp kaldığı
- Eski run'larda greedy eğrisi yoktur, dashboard o grafiği atlar.
- Yeniden açma koşulu: run başına snapshot sayısı ya da harita boyutu (ör. Faz 4) dashboard'u yavaşlatırsa `episodes_frame` artımlı hesaplanır ve büyük Q'lar yalnızca seçilen snapshot için ayrıştırılır (ADR 0012 sonuç notu).

## Uygulama notları (Faz 2, Adım 4)
- **Görünüm seçimi:** Yol oynatma'da "Ziyaret yoğunluğu" / "Adım adım" radyo düğmesi vardır. Yörünge 300 adımı aşıyorsa ya da harita 15'ten büyükse varsayılan yoğunluktur. Canlı takip açıkken her zaman yoğunluk gösterilir.
- **Yoğunluk görünümü:** Hücre rengi `log1p(giriş sayısı)` ile tek tonlu mavi skalada ölçeklenir. Log ölçek, başlangıç hücresinin yüzlerce girişinin geri kalanı silikleştirmesini önler. O snapshot'taki greedy yolun hücreleri turuncu çerçeveyle (`#f47230`) işaretlenir.
- **Greedy grafiği:** Y ekseni log ölçektedir (erken snapshot'larda 3844, sonda 116). Hedefe varılamayan noktalar ayrı renk ve şekille çizilir, BFS uzunluğu etiketli yatay çizgidir. Altında "ilk kez X. episode'da optimal" metni çıkar. Faz 2 öncesi run'larda bu alanlar olmadığından grafik yerine açıklama gösterilir. Karşılaştır sekmesine de aynı metrik eklendi.
- **Hız:** Canlı modda sayfa 2 sn'de bir yenilendiği için şekiller her seferinde yeniden çizilemez. İki önlem alındı:
  1. Snapshot başına üretilen PNG'ler `session_state`'te (run, episode) anahtarıyla önbelleğe alınır (en fazla 64 adet). PNG çözünürlüğü `dpi = min(110, 1000 / genişlik)` ile sınırlandı.
  2. `plots.py` hücreleri tek tek `Rectangle` yerine tek bir `PatchCollection` ile çizer. 31x31'de iki şekil 1.97 sn'den 0.33 sn'ye indi, görüntü aynı kaldı.
- **Doğrulama:** `configs/maze-31x31.yaml` eğitilirken dashboard AppTest ile ~1 sn arayla yoklandı:
  - Durum "Çalışıyor", episode 107 → 9803, canlı snapshot 0 → 9750 ilerledi.
  - Hiç hata oluşmadı. Sayfa çizimi çoğunlukla ~0.7 sn sürdü (ilk çizim 3 sn).
  - Eğitim bitince durum "Bitti 10000/10000", greedy 116 (= BFS), canlı takip yazısı kayboldu.
