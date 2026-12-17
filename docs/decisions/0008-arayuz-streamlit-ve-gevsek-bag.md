# 0008 — Arayüz: salt-okunur Streamlit, eğitimle dosya üzerinden gevşek bağ

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #17 UI, #18 Eğitim↔UI bağı

## Bağlam
Öğrenmenin en etkili yolu ajanın gelişimini **görmek**tir: getiri artıyor mu, yol kısalıyor mu, Q-table nasıl şekilleniyor? Bunun için canlı bir arayüz istiyoruz. Ancak arayüz eğitimi yavaşlatmamalı ve arayüz çökerse eğitim etkilenmemeli.

## Seçenekler
**Teknoloji:**
1. **Streamlit (seçildi).** Saf Python'dur, grafik ve tablo bileşenleri hazırdır.
2. **FastAPI + JavaScript.** Esnektir ama iki dil ve çok daha fazla kod gerektirir.
3. **TensorBoard.** Skaler metrikler için iyidir ama grid üzerinde yol oynatma veya politika okları gibi özel görünümlere uygun değildir.

**Bağ:**
1. **Eğitim `events.jsonl`'e yazar, UI okur (seçildi).** Her satır bir JSON olaydır ve her yazımdan sonra flush edilir.
2. **Eğitim ile UI arasında canlı soket/kuyruk.** Her adımı yayınlamak eğitimi yavaşlatır ve iki süreci birbirine bağımlı yapar.

## Karar
Dashboard salt-okunurdur, eğitim başlatmaz. `runs/<id>/events.jsonl` dosyasını offset'ten artımlı okur. Yarım yazılmış son satırı atlar ve bir sonraki okumada yeniden dener.

## Sonuçlar
- Eğitim UI'dan tamamen bağımsızdır. Dashboard açık olmasa da aynı çıktılar üretilir.
- Tam Q-table her episode'da değil, `snapshot_every` aralığında loglanır. Böylece dosya boyutu makul kalır.
- Bitmiş run'lar da aynı şekilde incelenebilir ve karşılaştırılabilir.
- UI'dan eğitim başlatmak v1 kapsamı dışındadır.
