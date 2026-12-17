# 0006 — Harita: ASCII `.txt` formatı ve eğitim öncesi doğrulama

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #10 Harita formatı, #19 Hatalı harita

## Bağlam
Haritalar elle yazılacak, dokümanlarda gösterilecek ve deneylerde değiştirilecek. Hatalı bir harita (ör. hedefe yol yok) fark edilmezse ajan binlerce episode boyunca imkânsız bir görevi öğrenmeye çalışır. Ortaya çıkan "öğrenemedi" sonucu da yanlış yorumlanır.

## Seçenekler
**Format:**
1. **ASCII `.txt` (seçildi):** `S` başlangıç, `G` hedef, `#` duvar, `.` boş. Gözle okunur ve markdown'a doğrudan kopyalanabilir.
2. **YAML/JSON (koordinat listeleri).** Makine için kolaydır ama haritayı görmek için zihinde çizmek gerekir.

**Hata yönetimi:**
1. **Eğitimden önce tam doğrulama (BFS dahil), açık hatayla durma (seçildi).**
2. **Eğitim sırasında fark etme.** Boşa hesaplama yapılır ve hata belirsiz kalır.

## Karar
`load_map(path)` şunları kontrol eder: satırlar eşit uzunlukta mı, karakterler `{S,G,#,.}` içinde mi, tam olarak bir `S` ve bir `G` var mı, BFS ile S→G yolu var mı. Herhangi bir ihlalde satır/sütun ve neden bilgisini içeren bir `MapError` fırlatılır. Grid'in dışı duvar gibi davranır.

## Sonuçlar
- Eğitim yalnızca çözülebilir haritalarla başlar.
- Hata mesajları kullanıcıyı doğrudan sorunlu hücreye yönlendirir.
- `maps.py` doğrulama için BFS'ye ihtiyaç duyar. Bu yüzden `bfs.py` grid mantığını, harita yüklemeden bağımsız olarak çalışabilecek şekilde sunmalıdır.
