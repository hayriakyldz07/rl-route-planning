# 0014 — Labirent üretimi: döngülü recursive backtracker, dosyaya üretim

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili Faz 2 kararları:** #2–#9 ([faz-2.md](../specs/faz-2.md))

## Bağlam
v1'in haritaları elle çizildi (en büyüğü 8x8). Ölçeklemeyi ölçmek için büyük, tekrar üretilebilir ve parametreleri değiştirilebilen haritalar gerekiyor. Elle 31x31 harita çizmek hem zahmetli hem de deneyde "5 farklı labirent" gibi tekrarları imkânsız kılar.

## Seçenekler
**Döngüler:**
1. **Mükemmel labirent** (her iki hücre arasında tek yol). Reddedildi: "en kısa yolu bul" problemi "yolu bul"a dönüşür, ajan hiçbir zaman kısa ve uzun yol arasında seçim yapmaz.
2. **Mükemmel labirent + duvar kaldırma (seçildi).** `loop_ratio` ile ayarlanır. Kullanıcı daha az duvar önerdi. Bu yüzden varsayılan 0.25 oldu (ilk öneri 0.1'di), deneyde 0 / 0.25 / 0.5 karşılaştırılır.

**Algoritma:**
1. **Recursive backtracker / DFS (seçildi).** Uzun, kıvrımlı koridorlar üretir; keşfi zorlaştırdığı için deney açısından ilginç. BFS'i bilen biri için anlaşılır.
2. **Prim.** Kısa ve çok sayıda çıkmaz sokak üretir, daha "dağınık" görünür. Reddedildi.

**Nerede üretilir:**
1. **Ayrı CLI, `maps/` altına `.txt` (seçildi).** env, eğitim ve dashboard değişmez. Labirent gözle okunur ve dokümana kopyalanabilir (v1 kararı #10 ile tutarlı).
2. **Config'te `map: {generate: ...}` ile eğitim anında.** Her run'ın haritası görünmez olur. Reddedildi.

## Karar
- **Hücre düzeni:**
  - **Odalar** `(çift, çift)` hücreler.
  - **Ara duvarlar** `(çift, tek)` ve `(tek, çift)` hücreler.
  - **Direkler** `(tek, tek)` hücreler.

  Bu düzen **tek sayılı** boyut ister. Grid kenarı env'de zaten duvar gibi davrandığı için dışa çerçeve eklenmez. Bu yüzden boyutlar 16x16 / 32x32 yerine **15x15 / 31x31** oldu. Sadece kare labirent desteklenir.
- **DFS:** `(0,0)`'dan başlar. Seed'li `numpy.random.default_rng(seed)` ile komşular karıştırılır. İteratif yığın kullanılır; özyineleme 31x31'de derinlik sınırına takılabilirdi.
- **Döngüler:** DFS'ten sonra kalan ara duvarların `round(loop_ratio · adet)` tanesi kaldırılır. **Direkler hiç kaldırılmaz.** Böylece `loop_ratio = 1`'de bile harita açık bir alana dönmez, direkli bir ızgara olarak kalır.
- **S ve G:** S = `(0,0)` (sol üst), G = `(N−1, N−1)` (sağ alt). İkisi de odadır.
- **Dosya adı:** `maze-{N}x{N}-s{seed}-l{100·loop_ratio:02d}.txt`, örneğin `maze-15x15-s1-l25.txt`. Harita formatına yorum satırı eklemek yerine parametreler dosya adında kayıtlıdır.
- **Üzerine yazma:** Aynı isimde dosya varsa `--force` verilmedikçe hata verilir (run dizinindeki kuralla aynı).

## Sonuçlar
- `(size, seed, loop_ratio)` üçlüsü bir labirenti tam olarak tanımlar. Deney 5 farklı labirenti geçici dizine üretebilir; `maps/` kirlenmez.
- `loop_ratio = 0` iken serbest hücre sayısı tam olarak `2·oda − 1` olur (ağaç: oda sayısı kadar düğüm, bir eksiği kadar kenar). Bu, testte doğrulanabilir bir değişmezdir.
- Harita formatı ve doğrulama değişmez. Üretilen her labirent `parse_map`'ten geçer.
- Yeniden açma koşulu: Faz 3–4'te episode başına rastgele harita gerekirse aynı `generate_maze` fonksiyonu bellekte çağrılır; dosya yazımı zorunlu değildir.
- Ayrıntılı açıklama: `docs/learning/06-labirent-uretimi.md` (Faz 2, Adım 2).
