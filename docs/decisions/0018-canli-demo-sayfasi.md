# 0018 — Canlı demo sayfası: bellekte eğitim ve ortak eğitim çekirdeği

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-22
- **İlgili Faz 3 kararları:** #3, #7–#16, #23 ([faz-3-sunum.md](../specs/faz-3-sunum.md))
- **Değiştirdiği karar:** [ADR 0008](0008-arayuz-streamlit-ve-gevsek-bag.md)'e bir istisna getirir. 0008'in kendisi geçerliliğini korur.

## Bağlam
Ders sunumunda dinleyicinin RL'yi görerek anlaması isteniyor. Bunun için sunum sırasında şu akış lazım:
1. Bir düğmeyle yeni bir labirent üretilir.
2. Bir düğmeyle ajan eğitilir.
3. Ajanın rotayı nasıl öğrendiği hemen izlenir.

ADR 0008 dashboard'u **salt-okunur** yapıyor. Eğitim CLI'dan başlatılır ve `runs/`'a yazar, dashboard da bu dosyaları okur. Sunumda terminale geçip komut yazmak akışı bozar. Üstelik her demo eğitimi `runs/`'ta gereksiz bir dizin bırakır.

Ölçülen süreler eğitimi sayfada yapmayı mümkün kılıyor: 15x15 ≈ 1 sn, 31x31 ≈ 5 sn ([ölçekleme günlüğü](../experiments/2026-12-22-olcekleme.md)).

## Seçenekler
**Eğitim nerede yapılır:**
1. **Mevcut dashboard'a bir "Eğit" düğmesi eklemek.** `app.py` değişir ve 0008 tamamen bozulur. Reddedildi.
2. **Ayrı bir sayfa (`dashboard/pages/`), bellekte eğitim (seçildi).** `app.py` kod olarak değişmez. İstisna tek bir sayfayla sınırlı kalır.
3. **Sayfanın arka planda CLI'ı başlatıp `runs/`'u okuması.** 0008'in ruhuna yakın. Ama alt süreç yönetimi ve dosya temizliği gerektirir, `runs/` da kirlenir. Reddedildi.

**Bellekte eğitim nasıl yapılır:**
1. **Eğitim döngüsünün bir kopyası demoda.** `cliff_compare.py` böyle yapıyor. Sıfır risk ama üçüncü bir kopya olur ve zamanla ayrışabilir. Reddedildi.
2. **`run_training`'i geçici bir dizine çalıştırıp geri okumak.** Kod değişmez, ama gereksiz PNG üretimi 31x31'de ~2 sn ekler. Reddedildi.
3. **Ortak çekirdek `train_loop(grid_map, cfg, emit)` (seçildi).** CLI olayları dosyaya, demo listeye yazar. Demodaki ajan CLI'daki ajanın ta kendisidir.

## Karar
- **Sayfa:** `dashboard/pages/1_🎬_Demo.py`. Sadece bu sayfa eğitim yapar. `dashboard/app.py` salt-okunur kalır ve kod olarak değişmez.
- **Sayfa diske hiçbir şey yazmaz.** `runs/`, `maps/` ve çalışma dizini değişmez. Labirentler `generate_maze` ile bellekte üretilir.
- **Ortak çekirdek:** `train.py`'de `train_loop` çıkarılır.
  - `run_start`, `episode` ve `snapshot` olaylarını bugünkü sıra ve içerikle bir `emit` fonksiyonuna verir.
  - `run_training` bu çekirdeği `emit=events.write` ile çağırır, sonra çıktıları ve `run_end`'i yazar.
  - RNG tüketimi birebir aynı kalır. Bunu iki regresyon testi kanıtlar:
    - v1 config'leri (mevcut test)
    - Faz 2 config'leri: `maze-15x15`, `cliff-q`, `cliff-sarsa`. Bunların referans Q-table'ları refactor **öncesi** kaydedilir.
- **Tekrarlanabilirlik:** ajan seed'i sabit 42. Labirent seed'i ekranda görünür ve elle girilebilir. Bu sayede prova edilen bir labirent sunumda aynen tekrarlanabilir.
- **Görüntü:**
  - Animasyon dashboard'daki teknikle yapılır: `st.empty()` + HTML grid + `time.sleep`.
  - Demo kendi HTML grid fonksiyonlarını `routeplan.demo`'da yazar. `app.py`'deki fonksiyonlar `RunLog`'a bağlı ve dosya import edilince sayfa ayarı yapıyor. Bu yüzden ~40 satırlık tekrar kabul edildi.
  - Değer renk skalası bütün karelerde sabittir. Hiç güncellenmemiş hücreler (satırı == `q_init`) gri gösterilir. Aksi hâlde Q = 0'da kalan ziyaret edilmemiş hücreler, negatif değerli ziyaret edilmiş hücrelerden "daha iyi" görünürdü.

## Uygulama notları (Faz 3, Adım 2)
- **Kurulum ile döngü ayrıldı.** Spec `train_loop(grid_map, cfg, emit)` diyordu. Gerçek kod iki parça:
  - `TrainingSetup.build(grid_map, cfg)`: env, ajan ve ε takvimini kurar ve doğrular. BFS uzunluğunu hesaplar.
  - `train_loop(setup, emit=None, progress=None) -> LoopResult`: eğitimi yapar.

  Sebep: `run_training` hatalı bir hiperparametreyi run dizinini oluşturmadan **önce** yakalıyordu. Böylece boş bir run dizini kalmıyordu. Kurulum döngünün içinde olsaydı bu sıra bozulurdu.
- **`train_loop` hiçbir şey yazmaz.** `run_start`, `episode`, `snapshot` ve Ctrl+C'de `run_aborted` olaylarını `emit`'e verir. Metrikleri, `q_table.npy`'yi, PNG'leri ve `run_end`'i yine `run_training` yazar. Metrikler artık `episode_events` listesinden hesaplanıyor. Değerler aynı, çünkü aynı sayılar.
- **Snapshot'a Q'nun kopyası verilir.** Eskiden olaya `agent.q` dizisinin kendisi veriliyordu. `EventWriter` onu anında serileştirdiği için sorun yoktu. Demo ise olayları listede tutacak. Kopya olmasaydı listedeki bütün snapshot'lar eğitim sonundaki Q'yu gösterirdi, yani animasyon tek bir kare olurdu. Dosyaya yazılan içerik değişmedi (testle doğrulandı).
- **Regresyon kanıtı, refactor'dan önce kaydedildi.** `tests/data/phase2_q_tables/` altında iki çeşit referans var:
  - `maze-15x15`, `cliff-q` ve `cliff-sarsa` için son Q-table'lar.
  - Altı config'in (v1'in üçü dahil) **olay akışı parmak izi**: zaman alanları (`started_at`, `duration_s`) çıkarılmış `events.jsonl`'in sha256'sı. Bu, her snapshot'taki Q'yu ve greedy uzunluğunu da kapsar, yani yalnız son Q'dan çok daha sıkı bir testtir.

  Referans script'i iki kez çalıştırıldı ve aynı hash'leri verdi, yani referanslar deterministik. Refactor sonrası altısı da birebir aynı.
- **Testler:** [`tests/test_train_loop.py`](../../tests/test_train_loop.py).
  - Q-table'lar ve olay akışları referansla aynı.
  - Bellekte toplanan olaylar == diskteki olaylar (`run_end` hariç).
  - İlk snapshot'ın Q'su eğitim sürerken değişmiyor.
  - Döngü diske hiçbir şey yazmıyor. `progress` her episode'da çağrılıyor.
  - Hatalı α kurulumda reddediliyor.

## Sonuçlar
- Sunumda terminal gerekmez. Bütün demo tek bir sayfadan yapılır.
- `run_training` iç yapısı değişir, dış davranışı değişmez. Karşılaştırma script'i (`algo_compare.py`) de aynı çekirdeği kullanır. Böylece deney ile CLI aynı kod yolundan geçer.
- 0008'in gerekçeleri ana dashboard için geçerli kalır: eğitim UI'dan bağımsızdır ve uzun eğitimler CLI'dan yapılır.
- Demo sayfası uzun eğitimler için tasarlanmadı. Süre 31x31'de ~5–10 sn, sayfa bu sırada bekler. Daha uzun bir eğitim gerekirse (ör. "Daha uzun eğit"), yine bellekte ama ilerleme çubuğuyla yapılır.
- **Yeniden açılma koşulu:** demo sayfasının kalıcı sonuç üretmesi gerekirse (ör. demodaki run'ı dashboard'da incelemek), sayfa CLI'a devretmeli ve 0008'e dönülmelidir.
