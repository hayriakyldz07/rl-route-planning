# 2026-12-22 — Uçurum: Q-learning ve SARSA aynı haritada neden farklı yol öğreniyor?

## Amaç
Faz 2'nin son deneyi ([faz-2.md](../specs/faz-2.md) karar #19, [ADR 0017](../decisions/0017-sarsa-ve-ucurum.md)). Klasik "uçurum yürüyüşü" haritasında (Sutton & Barto, Örnek 6.6) teorinin üç öngörüsünü 20 seed ile sınıyoruz:

- **(a)** Q-learning'in greedy yolu == BFS: uçurumun hemen kenarından gider, 13 adım.
- **(b)** SARSA'nın greedy yolu daha uzundur ve uçurum boyunca yürümez.
- **(c)** Eğitim boyunca SARSA'nın ortalama return'ü daha yüksektir, daha az düşer.

## Config
Harita [`maps/cliff-4x12.txt`](../../maps/cliff-4x12.txt):
```
. . . . . . . . . . . .
. . . . . . . . . . . .
. . . . . . . . . . . .
S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G
```
`~` uçurum. Basınca −1 ceza ve S'ye dönüş, episode devam eder. BFS uçurumu geçilmez sayar, bu yüzden en kısa yol 13 adım: yukarı, 11 × sağa, aşağı.

[`configs/cliff-q.yaml`](../../configs/cliff-q.yaml) ve [`configs/cliff-sarsa.yaml`](../../configs/cliff-sarsa.yaml) yalnızca `algorithm` ile ayrılır:

| Anahtar | Değer | Not |
|---|---|---|
| `epsilon` | start = end = **0.1** | Sabit. ε → 0 olursa iki yöntemin farkı kaybolur |
| `episodes` | **5000** | İlk değer 500 idi, aşağıdaki ayar bölümüne bakın |
| `alpha`, `gamma` | 0.1, 0.99 | Diğer config'lerle aynı |
| `rewards` | goal 1, step −0.01, wall −0.1, **cliff −1** | Uçurum / adım = 100, kitaptaki oran |

Her algoritma için seed 0–19 kullanıldı.

**(b)'nin ölçülebilir tanımı.** "Uçurum boyunca yürümez" sözünü şöyle tanımladık: yolda **kenar adımı** yok. Kenar adımı, başladığı ve bittiği hücrenin ikisi de bir uçuruma bitişik olan adımdır.
- Neden "uçuruma bitişik hiçbir hücreye girmez" değil? Güvenli bir yol da G'ye inmek zorunda ve G son uçurumun hemen yanında. Yol bir hücre önce inerse tek bir bitişik hücreye dokunur, ama kenarda yürümüş olmaz.
- Riski yaratan, kenar boyunca ilerlemek. O sırada atılan her ε hamlesinin 1/4'ü ajanı uçuruma düşürür.
- Q-learning'in yolunda 9 kenar adımı var.

## Komut
```powershell
python docs/experiments/scripts/cliff_compare.py --plot docs/images/cliff-compare.png

# Ayar denemeleri (aynı script, config değerlerini ezerek)
python docs/experiments/scripts/cliff_compare.py --episodes 500
python docs/experiments/scripts/cliff_compare.py --episodes 1000
python docs/experiments/scripts/cliff_compare.py --episodes 2000
python docs/experiments/scripts/cliff_compare.py --episodes 3000
python docs/experiments/scripts/cliff_compare.py --episodes 10000
python docs/experiments/scripts/cliff_compare.py --episodes 500 --alpha 0.5
python docs/experiments/scripts/cliff_compare.py --episodes 1000 --alpha 0.5

# Seed 42
python -m routeplan.train --config configs/cliff-q.yaml
python -m routeplan.train --config configs/cliff-sarsa.yaml
python -m routeplan.evaluate --run runs/<her biri>
```
Script: [scripts/cliff_compare.py](scripts/cliff_compare.py). Eğitimle aynı kod yolunu (env + ajan + `run_episode`) ve config'lerin kendi değerlerini kullanır, run dizini yazmaz. Üç öngörüden biri sağlanmazsa çıkış kodu 1 olur.

## Sonuç

### Ana sonuç (5000 episode, 20 seed)
| Algoritma | Greedy uzunluk | Kenar adımı | Ort. return (tüm eğitim) | Ort. düşme / episode | Toplam düşme / run |
|---|---|---|---|---|---|
| Q-learning | 13 (20/20 seed) | 9 (20/20) | 0.473 ± 0.010 | 0.352 | 1758 |
| SARSA | 15 (20/20 seed) | 0 (20/20) | 0.744 ± 0.031 | 0.066 | 330 |

| Öngörü | Sonuç |
|---|---|
| (a) Q-learning greedy == BFS | ✅ 20/20 |
| (b) SARSA greedy > BFS ve kenar adımı yok | ✅ 20/20 |
| (c) SARSA'nın return'ü daha yüksek, daha az düşüyor | ✅ Ortalamada evet. Aynı seed çiftlerinde return 20/20, düşme 20/20 |

Greedy yollar (seed 0):
```
Q-learning (13 adım)          SARSA (15 adım)
. . . . . . . . . . . .       . . . . . . . . . . . .
. . . . . . . . . . . .       * * * * * * * * * * * *
* * * * * * * * * * * *       * . . . . . . . . . . *
S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G       S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G
```

![Q-learning ve SARSA: return ve düşme sayısı](../images/cliff-compare.png)

### Seed 42 (config'lerle `routeplan.train`)
| Config | Greedy | BFS | `train` | `evaluate` | Toplam düşme | Son 100 ep.: ort. düşme / return | Süre |
|---|---|---|---|---|---|---|---|
| `cliff-q.yaml` | 13 | 13 | OPTIMAL | 0 | 1738 | 0.30 / 0.527 | 0.58 sn |
| `cliff-sarsa.yaml` | 15 | 13 | NOT OPTIMAL (uyarı) | **1** | 222 | 0.01 / 0.812 | 0.55 sn |

SARSA'da `train`'in uyarısı ve `evaluate`'in 1 dönmesi **beklenen** sonuç (ADR 0017). Bu iki CLI'ın ölçütü hâlâ BFS. SARSA'nın uzun yolu bir hata değil, deneyin dersi.

### Ayar: kaç episode? (20 seed, ε = 0.1)
| Episode | α | (a) | (b) | SARSA greedy uzunlukları | Ort. return Q / SARSA | Ort. düşme Q / SARSA |
|---|---|---|---|---|---|---|
| 500 | 0.1 | 20/20 | **11/20** | 15 | 0.384 / 0.595 | 0.379 / 0.148 |
| 1000 | 0.1 | 20/20 | 13/20 | 15, 17 | 0.442 / 0.662 | 0.356 / 0.118 |
| 2000 | 0.1 | 20/20 | 17/20 | 15 | 0.459 / 0.705 | 0.355 / 0.092 |
| 3000 | 0.1 | 20/20 | 18/20 | 15, **192** | 0.467 / 0.724 | 0.352 / 0.079 |
| **5000** | 0.1 | 20/20 | **20/20** | 15 | 0.473 / 0.744 | 0.352 / 0.066 |
| 10000 | 0.1 | 20/20 | 20/20 | 15 | 0.478 / 0.761 | 0.350 / 0.054 |
| 500 | 0.5 | **17/20** | 18/20 | 15, 17, 19, **192** | 0.478 / 0.532 | 0.321 / 0.125 |
| 1000 | 0.5 | 17/20 | 19/20 | 17, 19, **192** | 0.507 / 0.585 | 0.307 / 0.091 |

192 = `max_steps` (4 · 4 · 12), yani greedy politika bir döngüde.

## Yorum

**1. Üç öngörü de sağlandı, ama (b) için sabır gerekti.** (a) ve (c) daha 500 episode'da 20/20 doğruydu. (b) ise ancak 5000'de 20/20 oldu. 500 episode'da SARSA'nın bütün yolları zaten 15 adımdı (Q-learning'den uzun). Ama 9 seed'de yol, yukarı çıkmadan önce 1–4 adım kenarda yürüyordu. Bu, uzunluğu değiştirmeyen ama riski artıran bir seçim. Uzunluk aynı kaldığı için SARSA'nın bundan kaçınması gerekir. Yine de bunu öğrenmesi zaman alıyor:
- Fark küçük. Bir kenar adımının beklenen maliyeti yaklaşık `0.1 · 1/4 · ~1.1 ≈ 0.03`.
- SARSA'nın hedefi `Q[s', a']` gürültülü bir örnek: a' bazen rastgele bir hamle. α = 0.1 ile bu gürültünün ortalaması yavaş alınıyor.

**2. α'yı büyütmek çözüm değil.** α = 0.5 öğrenmeyi hızlandırdı ama iki yöntemi de bozdu:
- Q-learning 3 seed'de BFS yolunu kaybetti.
- SARSA'da greedy politika bazı seed'lerde döngüye girdi (192).

Büyük α ile her güncelleme son tek örneğe çok ağırlık veriyor. Sabit ε = 0.1 her zaman rastgele hamle ürettiği için Q değerleri bir değere oturmuyor, salınıyor. Bu yüzden α = 0.1'de kalıp episode sayısını artırdık.

**3. Q-learning daha iyi yolu öğreniyor, ama o yolda daha kötü yürüyor.** Dersin özü bu:
- **Q-learning** (off-policy) `max Q[s']` ile öğrenir, yani "bundan sonra hep en iyi hamleyi yapacağım" varsayımıyla. Bu varsayım altında kenardaki 13 adımlık yol gerçekten en iyisi, öğrendiği şey doğru.
- Ama eğitim sırasında ajan bu varsayıma uymuyor: %10 olasılıkla rastgele hamle yapıyor. Kenarda her rastgele hamlenin 1/4'ü uçuruma düşürüyor. Q-learning episode başına ~0.35 kez düşüyor.
- **SARSA** (on-policy) `Q[s', a']` ile öğrenir, a' gerçekten oynayacağı hamle (rastgele olanlar dahil). Yani "ben dikkatsiz bir ajanım" bilgisini değerlerine katıyor. Bu yüzden 2 adım uzun ama bir sıra içeride kalan yolu seçiyor: oradan tek bir rastgele hamle uçuruma düşürmez. Sonuç: düşme 5 kat az (0.066), return çok daha yüksek (0.744'e karşı 0.473).

**4. SARSA neden en üst sıraya değil, ortadaki sıraya çıkıyor?** Kitaptaki şekilde SARSA en üst sıradan gider. Bizde 2. sıra (satır 1) yetiyor, çünkü oradan bir rastgele hamle ajanı en fazla kenar sırasına indirir, uçuruma değil. Bir sonraki adımda yine %90 olasılıkla geri çıkar. En üst sıra 2 adım daha uzun ve ek güvenliği bu bedele değmiyor. Kitapta ödüller farklı (her adım −1, uçurum −100, indirim yok). Hangi sıranın "yeterince güvenli" olduğu ödüllerin oranına bağlı.

**5. ε → 0 olsaydı fark kaybolurdu.** SARSA'nın hedefi `Q[s', a']`. ε = 0 olunca a' zaten greedy hamle, yani `max Q[s']`. Bu durumda SARSA ile Q-learning aynı güncellemeyi yapar. Deneyde ε'nin sabit tutulmasının sebebi bu (ADR 0017). Labirent config'lerinde ε 0.05'e iniyor ve uçurum yok, bu yüzden orada iki yöntem pratikte aynı sonucu verirdi.

**6. Off-policy'nin değeri sonraki fazlarda.** Q-learning'in davranışından bağımsız olarak "en iyi politikayı" öğrenebilmesi, eski deneyimden öğrenmeyi mümkün kılar. DQN'in replay buffer'ı buna dayanır (Faz 4). Burada bu özelliğin bedelini gördük: öğrenilen politika ile eğitimdeki davranış farklı ve aradaki fark uçuruma düşmek demek.

## Karar: config değerleri (uygulandı)
- `cliff-q.yaml` ve `cliff-sarsa.yaml`: **5000 episode**, `snapshot_every` 100 (50 snapshot), sabit ε = 0.1, α = 0.1.
- 500 → 5000 artışı (b)'nin 20/20 olması için gerekli. Süre run başına ~0.6 sn, maliyet önemsiz.
- 10000'de de 20/20, yani 5000 bir sınır değeri değil.
- **Faz 2 başarı kriteri #3** (uçurum deneyinde üç öngörü, 20 seed): sağlandı.
