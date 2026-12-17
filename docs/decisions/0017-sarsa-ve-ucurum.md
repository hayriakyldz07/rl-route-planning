# 0017 — SARSA ve uçurum hücresi

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili Faz 2 kararları:** #17–#19 ([faz-2.md](../specs/faz-2.md))

## Bağlam
SARSA, Q-learning'in **on-policy** kardeşidir. Tek fark güncellemedeki "sonraki adımın değeri"dir:
- **Q-learning** `max Q[s']` kullanır: "sonra en iyi hamleyi yapacağım".
- **SARSA** `Q[s', a']` kullanır: "sonra gerçekten seçeceğim hamleyi yapacağım", buna ε olasılıklı rastgele hamle de dahildir.

Kullanıcı karar vermeden önce kavramın anlatılmasını istedi. 2. turda klasik uçurum örneğiyle anlatıldı, ardından karar soruldu.

Bizim haritalarda duvara çarpmanın cezası hafif (−0.1, ajan yerinde kalır). Bu yüzden iki yöntem neredeyse aynı yolu öğrenir. Farkın görülmesi için ciddi bir "tehlike" gerekir.

## Seçenekler
**Tehlike nasıl modellenir:**
1. **Duvar cezasını büyütmek.** Duvara çarpmak yerinde kalmak demek. Uçurumdaki "başa dön" bedelini taşımaz, fark zayıf kalır.
2. **Yeni hücre türü: uçurum `~` (seçildi).** Sutton & Barto'daki kural: büyük ceza ve S'ye dönüş, episode devam eder.
3. **Uçurumda episode'u bitirmek (terminal).** Kitaptakinden farklı. Ayrıca "düşünce her şey biter" türünden bir kaçış yolu yaratır. Reddedildi.

**Uçurum deneyinde ε:**
1. Azalan ε (v1). ε → 0 olunca SARSA da kısa yola döner, fark kaybolur.
2. **Sabit ε = 0.1 (seçildi).** Kitaptaki gibi.

**Başarı ölçütü:**
1. Greedy == BFS. SARSA'nın uzun ama güvenli yolu "başarısız" sayılırdı. Oysa bu hata değil, dersin kendisi. Reddedildi.
2. **Teorinin öngörüleri (seçildi).** Aşağıda (a), (b), (c).

## Karar
- **Config:** `algorithm: q_learning | sarsa`, varsayılan `q_learning`.
- **SARSA güncellemesi:** `Q[s,a] += α·(r + γ·Q[s',a']·(1−terminated) − Q[s,a])`. `a'` güncellemeden **önce** ε-greedy ile seçilir ve bir sonraki adımda gerçekten oynanır. Truncation'da da `a'` seçilir ve bootstrap yapılır (v1 truncation kuralı).
- **Uçurum `~`:** basınca `rewards.cliff` (varsayılan −1.0, adım cezasının 100 katı; kitaptaki −100 / −1 oranı) uygulanır. Ajan S'ye döner, `terminated = False`. Adım sayılır. `info["fell"] = True`, episode olayına `falls` sayısı yazılır.
- **BFS ve harita doğrulaması** uçurumu **geçilmez** sayar. Yoksa BFS'in "en kısa yolu" doğrudan uçurumların üstünden geçerdi.
- **Deney:** klasik 4x12 harita (alt sıra `S ~~~~~~~~~~ G`), sabit ε = 0.1, 20 seed. Doğrulanacak öngörüler:
  - (a) Q-learning'in greedy yolu == BFS (uçurum kenarından, 13 adım).
  - (b) SARSA'nın greedy yolu daha uzun ve uçuruma bitişik sıradan geçmez.
  - (c) Eğitim boyunca SARSA'nın ortalama return'ü daha yüksek, düşme sayısı daha az.

## Sonuçlar
- Uçurumsuz haritalarda hiçbir şey değişmez (`cliffs` boş, `falls` = 0).
- Uçurum deneyinde `train` "NOT OPTIMAL" uyarısı verebilir, `evaluate` 1 dönebilir. SARSA için bu **beklenen** sonuçtur. CLI'ların davranışı bilerek değiştirilmedi, çünkü onların ölçütü hâlâ BFS.
- Dashboard'a düşme sayısı grafiği ve uçurum hücrelerinin ayrı rengi eklenir.
- Off-policy / on-policy ayrımı Faz 4'te önemli hâle gelecek: DQN off-policy bir yöntemdir ve replay buffer bu özelliğe dayanır.
- Ayrıntılı açıklama: `docs/learning/08-sarsa.md` (Faz 2, Adım 6).
