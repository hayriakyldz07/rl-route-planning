# 03 — ε-greedy: keşif mi, sömürü mü?

## İkilem

Ajanın elinde, şu ana kadar öğrendiklerinden oluşan bir Q-table var. Her adımda iki seçeneği var:

- **Sömürü (exploitation):** Şu an en iyi görünen aksiyonu seçmek. Bildiğini kullanır.
- **Keşif (exploration):** Başka bir şey denemek. Belki daha iyisi vardır.

Sadece sömürü yapan bir ajan, ilk bulduğu yola takılıp kalabilir. 4x4'te ilk episode'larda soldan dolanan 6 adımlık yolu bulursa, sağdaki 4 adımlık yolu **hiç denemeyebilir**. Sadece keşif yapan bir ajan ise hiçbir zaman öğrendiğini kullanmaz ve rastgele dolaşmaya devam eder.

## ε-greedy kuralı

Her adımda:
- **ε** olasılıkla: tamamen rastgele bir aksiyon
- **1 − ε** olasılıkla: greedy aksiyon (`argmax Q(s, ·)`)

ε=1 tamamen rastgele davranış, ε=0 tamamen greedy davranış demek.

## Neden azalan ε?

| Eğitimin başı | Eğitimin sonu |
|---|---|
| Q-table boş, "en iyi" aksiyon anlamsız | Q-table neredeyse doğru |
| → Bol keşif gerekli (ε ≈ 1) | → Keşif gereksiz gürültü (ε küçük) |

Sabit ε=0.1 başta yetersiz kalır, sonda ise her 10 adımdan birini boşa harcar. Bu yüzden ε'yi eğitim boyunca **azaltıyoruz** (ADR 0005).

## Bizim takvimimiz: üstel azalma

```
decay  = (end / start) ^ (1 / (decay_fraction · n_episodes))
ε(ep)  = max(end, start · decay^ep)
```

`decay` öyle seçiliyor ki ε, tam `decay_fraction · n_episodes` episode'unda `end` değerine iniyor ve sonra orada kalıyor. Varsayılanlar: `start=1.0`, `end=0.05`, `decay_fraction=0.7`.

**Takvim episode sayısıyla ölçekleniyor.** Hangi boyutta olursa olsun eğri aynı şekle sahip:

| Eğitimin yüzde kaçı | ε | 2x2 (300 ep) | 4x4 (2000 ep) | 8x8 (10000 ep) |
|---|---|---|---|---|
| %0 | 1.000 | ep 0 | ep 0 | ep 0 |
| %10 | 0.652 | ep 30 | ep 200 | ep 1000 |
| %35 | 0.224 | ep 105 | ep 700 | ep 3500 |
| %50 | 0.118 | ep 150 | ep 1000 | ep 5000 |
| %70 | 0.050 | ep 210 | ep 1400 | ep 7000 |
| %70–100 | 0.050 | sabit | sabit | sabit |

İlginç bir özellik: Azalma penceresinin tam ortasında (burada %35) ε, start ile end'in **geometrik ortalaması** olan `√(1.0 · 0.05) ≈ 0.224` değerine eşit oluyor. Üstel azalmanın bir sonucu bu (`test_epsilon_schedule_halfway_is_geometric_mean`).

### Neden end = 0.05 ve 0 değil?

- Q-learning'in yakınsama garantisi, her (s, a) çiftinin sonsuz kez denenmesini ister. ε>0 bunu sağlar.
- Değerlendirme zaten ayrı yapılıyor: `greedy_path` ε=0 kullanıyor. Yani eğitimin sonunda biraz keşif yapılması sonucu bozmuyor.
- Teknik bir neden de var: `end=0` olursa `end/start = 0` olur, `decay = 0` çıkar ve ε ilk episode'dan sonra aniden sıfıra düşer. Bu yüzden `EpsilonSchedule` `end > 0` şartı koyuyor.

## Eşitlik bozma (tie-break): küçük ama önemli bir ayrıntı

Başta Q-table'ın tamamı 0'dır, dolayısıyla dört aksiyonun hepsi "en iyi". `np.argmax` eşitlikte her zaman **ilk** indeksi (0 = yukarı) döner. Bu durumda ε'nin rastgele olmayan kısmında ajan sistematik olarak hep yukarı gider. S sol üst köşede olduğu için bu da sürekli duvara çarpmak demek.

Bu yüzden `greedy_action`, en büyük değere sahip **bütün** aksiyonları bulup aralarından seed'li RNG ile rastgele seçiyor:

```python
best = np.flatnonzero(row == row.max())     # ör. [0, 1, 3]
return int(self.rng.choice(best))           # aralarından rastgele, ama tekrarlanabilir
```

RNG seed'li olduğu için aynı seed ile eğitim her zaman aynı kararları verir. SPEC'teki tekrarlanabilirlik şartı (aynı config + seed → aynı `q_table.npy`) da buna dayanıyor (`test_training_is_reproducible`).

## Q=0 başlangıcı ve "hafif iyimserlik"

Ödüllerimizin çoğu negatif (−0.01, −0.1). Bir aksiyon denendiği anda Q değeri genelde 0'ın altına düşer. **Hiç denenmemiş** aksiyonlar ise 0'da kalır ve greedy seçimde *daha iyi görünür*. Ajan böylece kendiliğinden denemediği şeylere yönelir. Buna **iyimser başlangıç** (*optimistic initialization*) etkisi denir. Biz bunu ayrıca ayarlamadık, ödül tasarımından bedavaya geliyor (ADR 0005).

## Kodda nerede?

| Kavram | Kod (`src/routeplan/agent.py`) |
|---|---|
| ε takvimi | `EpsilonSchedule(start, end, decay_fraction, n_episodes)`: `sched(ep)` ile çağrılır |
| ε-greedy seçim | `QLearningAgent.act(state, epsilon)` |
| Rastgele tie-break | `QLearningAgent.greedy_action(state)` |
| Testler | `tests/test_agent.py`: uç değerler, monotonluk, geometrik ortalama, geçersiz parametreler, tie-break determinizmi |

## Kendini test et

1. 4x4'te (2000 episode) 1000. episode'da ε yaklaşık kaçtır? *(≈0.118)*
2. `decay_fraction=1.0` olsaydı ε minimum değere ne zaman inerdi? *(Son episode'da. Hiç "sakin" dönem kalmazdı.)*
3. Tie-break hep ilk aksiyonu seçseydi, 4x4'te başta ne olurdu? *(Greedy adımlarda hep "yukarı" seçilir, S'den yukarı gitmek duvara çarpmak demek. Keşif sadece ε kısmından gelir ve öğrenme yavaşlar.)*
