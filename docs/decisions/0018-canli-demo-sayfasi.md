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

## Uygulama notları (Faz 3, Adım 3–4)
- **Labirent, kontrollerin saf bir fonksiyonu.** Labirent `make_maze(boyut, döngü, labirent no)` ile her yeniden çizimde üretilir. Oturumda yalnızca labirent no ve son eğitim (`run`, `run_key`) tutulur.
  - 🎲 yalnızca labirent no'yu değiştirir. Bu bir callback ile yapılır, çünkü Streamlit bir widget'ın değerini, widget çizildikten sonra değiştirmeye izin vermez.
  - Bu tasarımla "ekrandaki labirent ile eğitilen labirent farklı" durumu oluşamaz. Kontrol değişince `run_key` tutmaz ve eski sonuç gizlenir.
- **İki hata türü ayrılır** (`DemoRun.outcome`). Kararı [demo episode günlüğü](../experiments/2026-12-22-demo-episodes.md) belirledi:
  - `loop`: G'ye varamıyor, bütçe yetmedi. "Daha uzun eğit (2×)" butonu çıkar.
  - `longer`: G'ye varıyor ama BFS'ten uzun, yani iki neredeyse eşit yol var. Buton çıkmaz, çünkü daha uzun eğitim bunu düzeltmiyor (31x31 Çok döngüde 6000 episode, 2000'den daha kötüydü). Yerine bir açıklama gösterilir.
- **Ölçülen süreler** (AppTest, sayfa uçtan uca, 31x31): Tek yol 7.6 sn, Az döngü 5.5 sn, Çok döngü 4.4 sn. Eğitim dışındaki iş ~0.3 sn (snapshot yollarının yeniden hesabı ve HTML).
- **İlerleme çubuğu** her %1'de güncellenir, her episode'da değil. 4000 episode'da 4000 kez çizim yapmak eğitimi yavaşlatırdı.
- **Oynatma** bütün snapshot'ları baştan sona gösterir ve son karede durur. Slider elle gezinmek içindir. Sayfada başka bir kontrole basılırsa Streamlit sayfayı yeniden çalıştırır ve döngü kesilir. Bu, dashboard'daki "Adım adım" görünümüyle aynı davranış.
- **Toplanan veri ekranda:** sonuç satırının altında "N ortam adımı, yani o kadar (s, a, r, s′) geçişi toplandı" yazar. Değerlendirme tablosunun 2. maddesine (veri seti) canlı bir gönderme (ADR 0019).
- **Testler:** [`tests/test_demo_page.py`](../../tests/test_demo_page.py) AppTest ile şunları kontrol eder:
  - ilk görünüm
  - 🎲 butonu
  - 9×9'da eğitim, film şeridi ve slider
  - kontrol değişince eski sonucun gizlenmesi
  - döngü hatasında "Daha uzun eğit" butonu
  - oynatma
  - `outcome` ayrımı

  Her test boş bir çalışma dizininde koşar ve sonunda dizinin boş kaldığı doğrulanır.

## Uygulama notları (Faz 3, Adım 4: tarayıcı testi)
AppTest sayfanın mantığını sınar, ama ekranda nasıl göründüğünü sınamaz. Bu yüzden sayfa gerçek bir tarayıcıda (Chrome) ayrıca denendi. Bunun için Playwright MCP projeye bağlandı (`.mcp.json`, `npx @playwright/mcp`). Node.js yalnızca bu araç için kuruldu, projenin bağımlılığı değil. Ekran görüntüleri ve günlükler `.playwright-mcp/` klasörüne yazılır ve git dışında tutulur.

AppTest'in göremediği dört sorun bulundu ve düzeltildi:
- **Oynatırken sayfa soluk görünüyordu ve iki "Episode" satırı vardı.** Streamlit öğeleri çizim sırasına göre eşler. İlerleme çubuğu yalnızca eğitimin yapıldığı çizimde vardı, bu yüzden sonraki çizimlerde bütün öğelerin sırası bir kayıyordu. Eski öğeler de "bayat" (`data-stale`) olarak ekranda kalıyordu.
  - Düzeltme 1: ilerleme her zaman var olan tek bir `st.empty()` yuvasında gösterilir.
  - Düzeltme 2: film şeridi, oynatma döngüsünden *önce* çizilir. Sayfadaki yeri yine de altta kalır, çünkü iki `st.container()` sırayla açılıp sonra doldurulur.
  - Düzeltme 3: CSS ile bayat öğelerin soluklaşması kapatılır. Oynatma bilerek uzun süren bir çizimdir.
- **15x15 ve 31x31'de G satırı ekran dışındaydı.** Hücre boyutu artık pencere yüksekliğine göre ayarlanıyor: `min(cell_px, (100vh − 500px) / N)`, en az 10 px. Ölçüm (1920×1080, 31x31 sonuç ekranı): ızgaranın alt kenarı 1051 px'te, yani 29 px pay var.
- **Butonlar ve etiketler projeksiyonda küçüktü.** CSS ile büyütüldü.
- **Kenar çubuğu ızgaranın yerini alıyordu.** Sayfa kenar çubuğu kapalı açılır (`initial_sidebar_state="collapsed"`). Sayfa menüsü `»` ile açılır.

Tarayıcıda doğrulananlar:
- Ana sayfadan Demo'ya geçiş: konsolda 0 hata, 0 uyarı.
- Eğitimler:

  | Boyut | Döngü | Süre | Sonuç |
  |---|---|---|---|
  | 15x15 | — | 1.1 sn | ✅ 60 = 60 |
  | 31x31 | Tek yol | 7.9 sn | ✅ 140 = 140 |
  | 31x31 | Az döngü | 5.5 sn | ✅ 116 = 116 |
  | 9x9 | — | 0.2 sn | ✅ 28 = 28 |
- Oynatma sırasında tek bir canlı kare ve tek bir "Episode" satırı var. Bayat öğe yok.
- Kontrol değişince eski sonuç gizleniyor.
- Hücrenin üzerine gelince 4 Q değeri görünüyor.
- Film şeridi evreleri doğru seçiyor: 15x15'te 7 kare.

Bilinen sınırlar:
- **768 px yükseklikte 31x31 sığmıyor.** Hücre 10 px'lik alt sınıra dayanıyor ve ızgara 44 px taşıyor. Oynat butonu da kaydırınca görünüyor. Çözüm sunum günü uygulanır: tarayıcı tam ekran (F11) ve gerekirse %80–90 yakınlaştırma. Hücreyi 10 px'ten küçültmek projeksiyonda okunamaz.
- **Oynatma sırasında slider yerinde kalır.** Streamlit, çizilmiş bir widget'ın değerini aynı çizim içinde değiştiremez. Bu yüzden canlı episode bilgisi slider'ın altındaki "Episode N / M" satırında gösterilir.
- **Doğrudan `/Demo` adresi açılınca konsolda iki 404 görünür** (`/Demo/_stcore/health`, `/Demo/_stcore/host-config`). Bu, Streamlit'in alt yol yoklamasıdır, sayfanın çalışmasını etkilemez. Ana sayfadan geçişte görünmez.

## Sonuçlar
- Sunumda terminal gerekmez. Bütün demo tek bir sayfadan yapılır.
- `run_training` iç yapısı değişir, dış davranışı değişmez. Karşılaştırma script'i (`algo_compare.py`) de aynı çekirdeği kullanır. Böylece deney ile CLI aynı kod yolundan geçer.
- 0008'in gerekçeleri ana dashboard için geçerli kalır: eğitim UI'dan bağımsızdır ve uzun eğitimler CLI'dan yapılır.
- Demo sayfası uzun eğitimler için tasarlanmadı. Süre 31x31'de ~5–10 sn, sayfa bu sırada bekler. Daha uzun bir eğitim gerekirse (ör. "Daha uzun eğit"), yine bellekte ama ilerleme çubuğuyla yapılır.
- **Yeniden açılma koşulu:** demo sayfasının kalıcı sonuç üretmesi gerekirse (ör. demodaki run'ı dashboard'da incelemek), sayfa CLI'a devretmeli ve 0008'e dönülmelidir.
