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

## Uygulama notları (Faz 2, Adım 6)
- **Uçurum ve `move`:** `GridMap.move` uçurum hücresini engel saymaz, yani ajan oraya fiziksel olarak adım atabilir. Düşmeyi env yönetir. `GridMap.neighbors` ise uçurumu atlar. BFS ve `parse_map`'in yol kontrolü `neighbors` kullandığı için uçurumdan geçmez. S'den G'ye yalnızca uçurumdan geçen bir yol varsa hata mesajı "that avoids the cliffs" der.
- **Düşme sonrası `info["cell"]` S'dir.** Trajektoride ajan uçurum kenarından S'ye "sıçrar". Dashboard'un adım adım görünümü bunu bir açıklamayla belirtir.
- **SARSA kod yolu:** `run_episode(..., algorithm="sarsa")`. Q-learning yolu RNG'yi v1'deki sırayla tüketmeye devam ediyor. v1 regresyon testi geçiyor. Greedy rollout (ε = 0, öğrenme yok) iki algoritmada da aynı yörüngeyi verir.
- **`algorithm` hâlâ `QLearningAgent` sınıfında.** İki yöntem aynı Q-table'ı, aynı ε-greedy seçimini ve aynı kaydetmeyi paylaşıyor. Ayrı bir sınıf yalnızca isim değiştirirdi. Sınıf adı geriye uyum için korundu.
- **(b)'nin ölçülebilir tanımı:** "uçuruma bitişik sıradan geçmez" yerine "**kenar adımı yok**". Kenar adımı, iki ucu da uçuruma bitişik olan adımdır. Güvenli yol da G'ye inmek zorunda ve G son uçurumun yanında. Yol bir hücre önce inerse bitişik bir hücreye dokunur ama kenar boyunca yürümez.
- **Episode sayısı 500 değil 5000** ([deney günlüğü](../experiments/2026-12-22-ucurum-sarsa.md)). 500'de (a) ve (c) 20/20 sağlandı, (b) 11/20 kaldı: SARSA'nın 15 adımlık yolları 9 seed'de kenarda 1–4 adım yürüyordu. (b) 2000'de 17/20, 5000'de 20/20 oldu, 10000'de de 20/20. α = 0.5 denendi ve reddedildi: Q-learning 3 seed'de BFS yolunu kaybetti, SARSA'nın greedy politikası bazı seed'lerde döngüye girdi.
- **Sonuç:** üç öngörü de 20/20 sağlandı. Faz 2 başarı kriteri #3 tamam. Seed 42'de `evaluate` SARSA run'ı için 1 dönüyor, bu beklenen sonuç.
- **Eski run'lar:** `falls` alanı yoksa dashboard 0 kabul eder. `algorithm` yoksa `q_learning` varsayılır. Eski config'lerde `rewards.cliff` yoksa `Rewards` varsayılanı (−1) kullanılır, uçurumsuz haritada da hiç kullanılmaz.

## Sonuçlar
- Uçurumsuz haritalarda hiçbir şey değişmez (`cliffs` boş, `falls` = 0).
- Uçurum deneyinde `train` "NOT OPTIMAL" uyarısı verebilir, `evaluate` 1 dönebilir. SARSA için bu **beklenen** sonuçtur. CLI'ların davranışı bilerek değiştirilmedi, çünkü onların ölçütü hâlâ BFS.
- Dashboard'a düşme sayısı grafiği ve uçurum hücrelerinin ayrı rengi eklenir.
- Off-policy / on-policy ayrımı Faz 4'te önemli hâle gelecek: DQN off-policy bir yöntemdir ve replay buffer bu özelliğe dayanır.
- Ayrıntılı açıklama: [08-sarsa.md](../learning/08-sarsa.md).
