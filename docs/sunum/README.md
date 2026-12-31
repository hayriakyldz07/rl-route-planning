# Sunum malzemesi

Faz 3 ([spec](../specs/faz-3-sunum.md)). Bu klasörde slaytlar (`sunum.pptx`), slaytları üreten script (`build_deck.js`) ve görseller (`img/`) bulunur. Konuşma metninin uzun hâli [rapor](../rapor.md)'dadır.

## Slaytlar (`sunum.pptx`)

16 slayt, 16:9, **İngilizce** (sunum İngilizce yapılır; 2026-12-24'te Türkçeden çevrildi, Türkçe hâli git geçmişinde). Her slaydın konuşmacı notunda konuşmacı (MUSTAFA = K1, HAYRI = K2), dakika ve söylenecek metin İngilizce yazar. Akış ve dakikalar [rapor §7](../rapor.md)'deki tabloyla aynıdır:

| Slayt | Bölüm | Konuşmacı | Tablodaki madde |
|---|---|---|---|
| 1–3 | Başlık, problem, ödül → en kısa yol | K1 · 0–2 dk | 1. Problem |
| 4–5 | Veri seti, ön işleme | K1 · 2–4 dk | 2, 3 |
| 6–7 | Değer yayılması (GIF), Q-learning ve SARSA | K1 · 4–6 dk | 4. Model |
| 8–10 | Canlı demo, evreler (demonun yedeği), 20 run'lık karşılaştırma | K2 · 6–10 dk | 4, 5, 7 |
| 11–14 | Ana bulgu: SARSA'nın çöküşü, nedeni, uçurumda tersi, hangi model daha iyi | K2 · 10–13 dk | 6. Sonuçlar |
| 15–16 | Sınırlar, sorular | K2 · 13–15 dk | 6, 7 |

- 10. slayttaki iki grafik PowerPoint'in kendi grafikleridir. Sayılar karşılaştırma CSV'sinden okunur; PowerPoint'te "Verileri düzenle" ile görülebilir. Diğer görseller `img/`'den gelen resimlerdir.
- 6. slayttaki GIF yalnızca **slayt gösterisinde** oynar; düzenleme görünümünde ilk karesi görünür.
- Başlık slaytının alt başlığında konuşmacıların adları var ("Mustafa & Hayri").
- Tema (renkler, Cambria/Calibri) slayt ana sayfasındadır. Tasarım → Varyantlar → Renkler ile tek yerden değiştirilebilir.

### Yeniden üretme

Slaytları `build_deck.js` üretir. pptxgenjs projenin bağımlılığı **değildir** (spec karar #21, `pyproject.toml` değişmez). Bu yüzden Node ve pptxgenjs repo dışında kurulur:
```powershell
npm install pptxgenjs                        # herhangi bir klasörde, ör. C:\araclar\deck
$env:NODE_PATH = "C:\araclar\deck\node_modules"
$env:PPTX_THEME_HELPER = "<pptx skill'inin scripts\apply_theme.js yolu>"   # tema renklerini yazar
node docs/sunum/build_deck.js                # → docs/sunum/sunum.pptx
```
**Uyarı:** Yeniden üretmek, PowerPoint'te elle yapılan değişikliklerin üzerine yazar. Dosya PowerPoint'te açıksa yazma başarısız olur (EBUSY). Önce `img/` güncellenmeli (aşağıda).

## Görseller (`img/`)

Görsellerdeki bütün yazılar İngilizcedir (dosya adları Türkçe kaldı).

Görsellerin hepsi tek komutla, sabit seed'lerle yeniden üretilir:
```powershell
python docs/sunum/export_figures.py                    # hepsi (~2 dk)
python docs/sunum/export_figures.py --only film cokus  # bir kısmı
```
`--only` seçenekleri: `harita`, `labirent`, `film`, `gif`, `karsilastirma`, `cokus`, `ucurum`, `olcekleme`.

`karsilastirma` için önce [algo_compare.py](../experiments/scripts/algo_compare.py) `--csv` ile çalıştırılmış olmalı. CSV yoksa script çıkış kodu 2 ile durur.

| Dosya | Ne gösteriyor? | Kaynak | Tablodaki madde |
|---|---|---|---|
| `harita-seti.png` | Projedeki 5 ortam: serbest hücre sayısı ve BFS uzunluğu | `maps/` | 2. Veri seti |
| `labirent-15x15.png` | Demo labirenti #1 boş hâliyle (S, G, duvarlar) | `routeplan.demo.make_maze` | 1. Problem |
| `film-seridi-15x15.png` | Demo labirentinde (#1, Az döngü) öğrenmenin evreleri: kayıp → değer yayılıyor → ilk varış → bozuldu → kalıcı optimal | `routeplan.demo`, seed 42 | 4. Model, 7. Sunum |
| `film-seridi-31x31.png` | Aynı hikâye 31×31'de | aynı | 4, 7 |
| `deger-yayilmasi-15x15.gif` | 41 snapshot'lık animasyon. Canlı demo bozulursa yedek | aynı | 7. Sunum |
| `deger-yayilmasi-15x15-son.png` | GIF'in son karesi: öğrenilmiş değerler ve 60 adımlık yol | aynı | 4 |
| `algo-karsilastirma.png` | Rastgele ajan / Q-learning / SARSA: greedy = BFS oranı ve son 100 episode'da hedefe varma | [karşılaştırma günlüğü](../experiments/2026-12-24-algoritma-karsilastirma.md) | 4. Karşılaştırma, 5. Metrikler |
| `sarsa-cokus.png` | **Ana bulgu:** 31×31 labirent #5'te SARSA ep ~618'de çöküyor, Q-learning %100'de kalıyor; altta ε | aynı günlük, yorum 2 | 6. Sonuçlar ve tartışma |
| `sarsa-cokus-politika.png` | Çöküşün sonu: Q-learning 132 adımda varıyor; SARSA 14 adım sonra iki hücre arasında dönüyor, değerleri soluk | aynı | 6 |
| `ucurum-yollar.png` | Uçurumda Q-learning kenardan gidiyor (13 adım), SARSA bir sıra içeriden (15 adım) | [uçurum günlüğü](../experiments/2026-12-22-ucurum-sarsa.md), seed 42 | 4, 6 |
| `olcekleme.png` | Öğrenme süresini yol uzunluğu belirliyor (Q-learning, 118 run) | [ölçekleme günlüğü](../experiments/2026-12-22-olcekleme.md) | 6. Tartışma (sınırlar) |

Renkler `routeplan.plots` tokenlarından gelir ve bütün sunumda aynı anlamı taşır:
- Q-learning **mavi** (kategorik slot 1)
- SARSA **turuncu** (slot 2)
- Rastgele ajan **gri** (model değil, referans)
- Değerler tek tonlu mavi skalada, koyu = yüksek
- Greedy yol turuncu çerçeveyle çizilir

Demo sayfasıyla aynı çizim kuralları kullanılır (`routeplan.demo.draw_grid`).
