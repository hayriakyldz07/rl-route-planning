# 0001 — Problem ve kapsam: sabit haritada A→B en kısa yol, her boyut ayrı

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #1 Problem, #2 Ölçekleme, #3 Ortam, #11 v1 boyutları

## Bağlam
Projenin iki amacı var: (1) çalışan bir RL rota planlayıcısı, (2) sahibinin RL'yi öğrenmesi. Bu yüzden problem hem öğretici hem de sonucu kesin olarak doğrulanabilir olmalı. "Rota planlama" geniş bir alan: tek hedefe en kısa yol, çok noktalı tur (TSP/VRP), değişen haritalar…

## Seçenekler
1. **Tek başlangıç → tek hedef, sabit harita (seçildi).** Durum = ajanın konumu. Durum sayısı H·W, yani tabular Q-table'a sığar. Doğru cevap BFS ile kesin bilinir.
2. **Çok noktalı rota (TSP/VRP).** Durum = konum + ziyaret edilen noktalar kümesi → 2^k ile büyür. Öğrenmenin ilk adımı için fazla karmaşık.
3. **Episode başına rastgele harita.** Durum artık haritayı da içermeli. Tabular Q bunu temsil edemez, DQN gibi fonksiyon yaklaştırıcı gerekir.
4. **Tek model ile tüm boyutlar.** Tabular Q-table'ın satırları belirli bir hücreye karşılık gelir. 4x4'te öğrenilen tablo 8x8'de anlamsızdır.

## Karar
Sabit harita, sabit S ve G. Her grid boyutu (2x2, 4x4, 8x8) için **ayrı** bir ajan eğitilir.
- 2x2: aklı başındalık testi (BFS uzunluğu 2). Bu bile bozuksa kodda hata vardır.
- 4x4: ana hedef. Duvarlar en kısa yolu dolambaçlı yapar.
- 8x8: ölçekleme gözlemi. Durum sayısı 16 kat artınca kaç episode gerektiği görülür.

## Sonuçlar
- Sonuç her zaman BFS ile birebir karşılaştırılabilir.
- Q-table küçüktür ve tamamı dashboard'da gösterilebilir. Bu, öğrenme için büyük avantajdır.
- Genelleme yoktur. Harita değişirse yeniden eğitmek gerekir. Bu bilinçli bir sınırdır.
- **Yeniden açma koşulu:** v1 hedefleri tutturulduğunda 16x16, rastgele haritalar + DQN veya çok noktalı rota sonraki faz olarak ele alınır.
