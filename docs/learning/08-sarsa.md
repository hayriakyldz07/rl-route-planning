# 08 — SARSA: on-policy ve off-policy öğrenme

> Kod: [`agent.py`](../../src/routeplan/agent.py) (`update_sarsa`, `run_episode(algorithm=...)`) · Deney: [2026-12-22 uçurum](../experiments/2026-12-22-ucurum-sarsa.md) · Karar: [ADR 0017](../decisions/0017-sarsa-ve-ucurum.md)

## Tek harflik fark
Q-learning'in güncelleme kuralını hatırlayalım ([02-q-learning](02-q-learning.md)):

```
Q-learning:  Q[s,a] ← Q[s,a] + α · ( r + γ · max_a' Q[s', a'] − Q[s,a] )
SARSA:       Q[s,a] ← Q[s,a] + α · ( r + γ ·        Q[s', a'] − Q[s,a] )
```

Fark sadece hedefin ikinci terimi, yani "bir sonraki durumun değeri":
- **Q-learning** `max` alır: "s'den sonra **en iyi** hamleyi yapacağım."
- **SARSA** `a'`yi kullanır: "s'den sonra **gerçekten yapacağım** hamleyi yapacağım." a', ε-greedy ile seçilir. Yani %ε olasılıkla rastgele bir hamle olabilir.

İsim de buradan geliyor. Bir güncelleme için gereken beş şey **S**tate, **A**ction, **R**eward, **S**tate', **A**ction': `(s, a, r, s', a')`.

## Sıra önemli
SARSA'da a' güncellemeden **önce** seçilir ve bir sonraki adımda **gerçekten oynanır**:

```
s ← reset();  a ← ε-greedy(s)
döngü:
    s', r ← adım(a)
    a' ← ε-greedy(s')           # G'ye vardıysa seçilmez
    Q[s,a] ← ... Q[s',a'] ...   # güncelleme bu a' ile
    s, a ← s', a'               # ve sonraki adımda oynanan da bu a'
```

Q-learning'de ise hamle her adımın başında seçilir ve güncelleme hangi hamlenin oynanacağını bilmez. Bizim kodda bu sıra `run_episode(..., algorithm="sarsa")` içinde. `test_sarsa_updates_with_the_action_it_then_plays` testi, güncellemede kullanılan a''nün bir sonraki adımda oynanan hamle olduğunu doğruluyor.

İki ince nokta:
- **G'ye varınca a' seçilmez.** Terminal durumdan sonra hamle yoktur, hedef sadece `r`.
- **Süre dolunca (truncation) a' yine seçilir ve kullanılır.** Süre sınırı ortamın gerçek bir sonu değil, bizim koyduğumuz bir kesinti. Q-learning'de de truncation'da bootstrap yapıyorduk (v1 kuralı).

## On-policy / off-policy
Her RL ajanında iki politika vardır:
- **Davranış politikası:** eğitim sırasında gerçekten oynanan. Bizde ε-greedy.
- **Hedef politika:** değerlerini öğrendiğimiz, sonunda kullanacağımız. Bizde greedy (ε = 0).

| | Hangi politikanın değerini öğrenir? | Tür |
|---|---|---|
| Q-learning | Greedy politikanın (`max`), davranış ne olursa olsun | **Off-policy**: hedef ≠ davranış |
| SARSA | Gerçekten oynadığı ε-greedy politikanın | **On-policy**: hedef = davranış |

Günlük dille:
- Q-learning **iyimser bir planlamacı**: "Ben hata yapmam, en kısa yolu bileyim yeter."
- SARSA **kendini tanıyan bir yürüyüşçü**: "Arada sendeliyorum, bunu hesaba katayım."

## Uçurum: farkın görüldüğü yer
Bizim labirentlerde iki yöntem neredeyse aynı yolu öğrenir. Duvara çarpmanın cezası küçük (−0.1, ajan yerinde kalır), "sendelemenin" bedeli yok. Farkı görmek için ciddi bir tehlike gerekiyor. Bu yüzden `~` **uçurum** hücresini ekledik: basınca −1 ceza ve S'ye geri dönüş.

```
. . . . . . . . . . . .
. . . . . . . . . . . .
. . . . . . . . . . . .
S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G
```

En kısa yol (BFS, 13 adım) uçurumun hemen üstündeki sıradan geçer. Sabit ε = 0.1 ile 5000 episode, 20 seed:

```
Q-learning (13 adım)          SARSA (15 adım)
. . . . . . . . . . . .       . . . . . . . . . . . .
. . . . . . . . . . . .       * * * * * * * * * * * *
* * * * * * * * * * * *       * . . . . . . . . . . *
S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G       S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G
```

| | Greedy yol | Ort. return (eğitim) | Düşme / episode |
|---|---|---|---|
| Q-learning | 13, kenardan | 0.473 | 0.352 |
| SARSA | 15, bir sıra içeriden | **0.744** | **0.066** |

![Q-learning ve SARSA: return ve düşme sayısı](../images/cliff-compare.png)

| Q-learning politikası (seed 42) | SARSA politikası (seed 42) |
|---|---|
| ![](../images/cliff-q-policy.png) | ![](../images/cliff-sarsa-policy.png) |

SARSA'nın politikasında kenar sırasındaki (satır 2) okların hiçbiri uçuruma, yani aşağıya bakmıyor. Yarısı **yukarı**, yani uçurumdan uzağa bakıyor. Bir rastgele hamleyle bu sıraya inen ajan çoğu hücrede önce bir sıra yukarı çıkıyor. Q-learning'de ise bu sıra yolun kendisi, bütün oklar sağa bakıyor.

**Hangisi "daha iyi"?** Soruya bağlı:
- **"En iyi yol hangisi?"** Q-learning haklı. ε = 0 ile, yani hiç sendelemeyen bir ajan için kenardaki 13 adım en iyisi. `evaluate` (ε = 0) Q-learning'e "optimal" diyor.
- **"Eğitim sırasında kim daha iyi yaşadı?"** SARSA haklı. %10 sendeleyen bir ajan için kenarda yürümek pahalı: her rastgele hamlenin 1/4'ü uçuruma düşürüyor. Q-learning bunu bilmediği için eğitim boyunca SARSA'nın 5 katı düştü.

Gerçek dünyada bu ayrım önemlidir. Bir robot **öğrenirken** de hata yapar. Öğrenme sırasında düşmek pahalıysa (gerçek bir uçurum, bozulan bir donanım), on-policy bir yöntemin temkinli politikası tercih edilebilir.

## Neden ε'yi sabit tuttuk?
SARSA'nın hedefi `Q[s', a']`. ε → 0 olunca a' greedy hamle olur, `Q[s', a']` da `max Q[s']`'e eşit olur. Bu durumda SARSA ile Q-learning aynı güncellemeyi yapar ve SARSA da sonunda kenardan gider. Labirent config'lerinde yaptığımız gibi ε'yi 0.05'e indirseydik fark eğitim ilerledikçe kaybolurdu. Deneyde farkı görmek için ε'yi 0.1'de sabit tuttuk (kitapta da öyle).

## SARSA daha yavaş "karar veriyor"
Deneyin sürprizi şuydu: 500 episode'da SARSA'nın yolları zaten 15 adımdı. Ama 20 seed'in 9'unda yol yukarı çıkmadan önce 1–4 adım kenarda yürüyordu. Bu seçim yol uzunluğunu değiştirmiyor ama riski artırıyor. Hepsinin kenardan tamamen uzaklaşması 5000 episode aldı. Sebebi şu:
- Kenarda bir adım atmanın ek beklenen maliyeti çok küçük: `0.1 · 1/4 · ~1.1 ≈ 0.03`.
- SARSA bunu gürültülü örneklerden öğreniyor: a' bazen rastgele bir hamle, hedef her seferinde farklı.
- α = 0.1 ile bu gürültünün ortalaması yavaş alınıyor.

α'yı 0.5'e çıkarmak işe yaramadı. Değerler tek tek örneklere fazla tepki verip salındı, bazı seed'lerde greedy politika döngüye girdi. **On-policy öğrenme, davranışın rastgeleliğini değerlere kattığı için daha gürültülüdür.** Bunun bedeli daha uzun eğitim.

## Kodda neler değişti?
| Yer | Değişiklik |
|---|---|
| `maps.py` | `~` karakteri, `GridMap.cliffs`. `neighbors` uçurumu atlar, BFS ve "S→G yolu var mı" kontrolü uçurumdan geçmez |
| `env.py` | Uçuruma adım: `rewards.cliff` (vars. −1), ajan S'ye döner, `info["fell"] = True`, episode devam eder |
| `agent.py` | `update_sarsa(s, a, r, s', a', terminated)`, `run_episode(..., algorithm)`, `EpisodeResult.falls` |
| `train.py` | `algorithm: q_learning \| sarsa`. `episode` olayında `falls`, metrics'te `falls_total` ve `mean_falls_last_100` |
| Grafikler, dashboard | Uçurum hücreleri açık kırmızı ve `~` ile gösterilir. Düşme grafiği eklendi. Karşılaştır sekmesinde "Düşme sayısı" ölçüsü |

Q-learning'in kod yolu değişmedi: v1 config'leri birebir aynı `q_table.npy`'yi üretiyor (regresyon testi).

## Kısaca
- SARSA, Q-learning'den tek bir terimle ayrılır: `max Q[s']` yerine `Q[s', a']`.
- Q-learning **off-policy**: davranışından bağımsız olarak en iyi politikayı öğrenir.
- SARSA **on-policy**: gerçekten izlediği (keşif yapan) politikanın değerini öğrenir.
- Keşif tehlikeliyse SARSA temkinli bir yol seçer ve öğrenirken daha az zarar görür. Q-learning daha kısa yolu bulur ama öğrenirken o yolda çok düşer.
- ε → 0 olunca ikisi aynı yere varır.
- **Sonraki fazlar:** off-policy öğrenme eski deneyimi yeniden kullanmayı mümkün kılar. DQN'in "replay buffer"ı buna dayanır (Faz 4).
