# 02 — Q-learning: deneyimden "bu hamle ne kadar iyi?" tablosu çıkarmak

## Q değeri nedir?

**Q(s, a)** şu sorunun cevabıdır: *"s durumundayken a aksiyonunu yaparsam ve **sonrasında hep en iyi şekilde** davranırsam, toplamda ne kadar (indirimli) ödül toplarım?"*

Bu değerleri bilseydik politika çok basit olurdu: Her durumda Q'su en büyük aksiyonu seç (**greedy** politika). Bütün problem, bu tabloyu **haritayı bilmeden**, sadece deneyerek doldurmaktır.

Bizim Q-table'ımız `(H·W) × 4` boyutunda bir matris. Her satır bir hücre, her sütun bir yön:

```
         up      right   down    left
s=0   [ 0.8312, 0.9406, 0.9020, 0.8312 ]   ← S hücresi (4x4, 2000 episode sonrası, gerçek değerler)
s=1   [  ...                           ]
```

Bu sayıları okumayı öğrenmek çok faydalı:
- **right = 0.9406:** En kısa yol (4 adım): `2·γ³ − 1`.
- **down = 0.9020:** Aşağı inince soldan dolanan yola girilir (toplam 6 adım): `2·γ⁵ − 1`.
- **up = left = 0.8312:** Duvara çarpar (−0.1) ve yerinde kalır, **ama sonra en iyi şekilde devam eder**: `−0.1 + γ·0.9406`. Q değeri "bu hamleden sonra hep en iyisini yaparsam" sorusunu cevapladığı için duvar aksiyonu bile pozitif. Sadece doğru yoldan daha düşük.

## Bellman denklemi: Q'nun kendisiyle ilişkisi

Optimal Q (Q\*) şu tutarlılık koşulunu sağlar:

> **Q\*(s, a) = r + γ · max_a' Q\*(s', a')**

Anlamı şu: "Bu hamlenin değeri = hemen aldığım ödül + gittiğim yerden itibaren yapabileceğim en iyinin indirimli değeri."

Hedefe varan bir hamle için gelecek yoktur, o zaman `Q*(s, a) = r` olur.

## Q-learning güncelleme kuralı

Q\*'ı bilmiyoruz, ama Bellman denklemini bir **hedef** olarak kullanabiliriz. Her adımdan sonra elimizde bir `(s, a, r, s')` deneyimi vardır. Tahminimizi bu hedefe doğru biraz kaydırırız:

```
hedef     = r + γ · max_a' Q(s', a') · (1 − terminated)
TD hatası = hedef − Q(s, a)
Q(s, a)  ← Q(s, a) + α · TD hatası
```

- **α (öğrenme oranı, 0.1):** Tahminimizi hedefe doğru ne kadar kaydıracağımızı belirler. α=1 olsaydı eski bilgiyi tamamen silip son deneyime göre yazardık. α=0.1 ise her deneyim tahmini sadece %10 oranında hedefe yaklaştırır.
- **TD hatası (*temporal difference*):** "Tahminim ile bir adım sonra gördüğüm arasındaki fark." Bu fark sıfıra yaklaştıkça öğrenme durulur.
- **`(1 − terminated)`:** Hedefe varıldıysa gelecek değer 0'dır (bkz. `04-reward-design.md`). **Truncation bu formüle girmez.** Zaman dolması ajanın konumunu değersiz yapmaz.

### Elle bir örnek (`test_single_update_hand_computed`)

`Q[1] = [0.5, 0.2, −0.3, 0.0]`, ajan `s=0`'da `a=1` yaptı, `r = −0.01` aldı ve `s'=1`'e geçti. α=0.1, γ=0.99:

```
hedef     = −0.01 + 0.99 · max(0.5, 0.2, −0.3, 0.0) = −0.01 + 0.495 = 0.485
TD hatası = 0.485 − 0 = 0.485
Q[0,1]    = 0 + 0.1 · 0.485 = 0.0485
```

Tablonun sadece **tek bir hücresi** değişti. Q-learning her adımda tek bir (s, a) değerini günceller.

## Bilgi nasıl yayılır? (Neden çok episode gerekir?)

Başta bütün Q değerleri 0'dır. Ajan ilk kez rastgele dolaşırken G'ye bitişik bir hücreden G'ye adım atarsa, sadece **o** `Q(s, a)` değeri +1'e doğru artar. Bir sonraki episode'da bu hücrenin bir önceki komşusu, `max Q(s')` üzerinden bu bilgiyi "görür" ve onun değeri de artar. Bilgi böylece hedeften başlangıca doğru **her episode bir halka** yayılır. Yol 16 adımsa (8x8), bilginin S'ye ulaşması için en az 16 "başarılı geçiş" gerekir. α=0.1 ile her geçiş de bilginin sadece bir kısmını taşıdığı için gereken sayı çok daha fazladır.

## Off-policy: keşif yaparken bile en iyiyi öğrenmek

Ajan eğitim sırasında ε-greedy davranır, yani bazen bilerek kötü hamleler yapar (bkz. `03-epsilon-greedy.md`). Yine de hedefte `max_a' Q(s', a')` kullanılır. Yani **"bir sonraki adımda en iyisini yapacağım"** varsayılır, ajanın gerçekte ne yapacağı dikkate alınmaz. Bu yüzden Q-learning **off-policy**'dir: Davrandığı politika (ε-greedy) ile öğrendiği politika (greedy) farklıdır.

SARSA (ertelendi) ise hedefte ajanın gerçekte seçtiği bir sonraki aksiyonu kullanır (on-policy). Kaygan veya tehlikeli ortamlarda daha "temkinli" yollar öğrenir. Deterministik gridimizde ikisi de aynı en kısa yola yakınsar.

## Gerçek sonuçlarımız: teori tutuyor mu?

`04-reward-design.md` notunda, k adımlık en kısa yolun getirisini **G(k) = 2·γ^(k−1) − 1** olarak türetmiştik. Q\*(S, en iyi aksiyon) tam olarak bu olmalı. Eğitilen ajanlarda (seed 42, SPEC'teki varsayılan ayarlar):

| Harita | Episode | BFS k | Teori 2·0.99^(k−1) − 1 | Öğrenilen max Q(S) | Greedy uzunluk |
|---|---|---|---|---|---|
| 2x2 | 300 | 2 | 0.9800 | 0.9800 | 2 ✓ |
| 4x4 | 2000 | 4 | 0.9406 | 0.9406 | 4 ✓ |
| 8x8 | 10000 | 16 | 0.7201 | 0.7201 | 16 ✓ |

Q-table, Bellman denkleminin çözümüne yakınsamış. Bu, hem ödül tasarımımızın hem de güncelleme kodumuzun doğru olduğunun güçlü bir kanıtı.

## Q-learning'in yakınsama koşulları (kısaca)

Tabular Q-learning, şu koşullarda Q\*'a yakınsar:
1. Her (s, a) çifti **sonsuz kez** denenir. Bunu keşif sağlar, ε hiçbir zaman 0'a inmez (min 0.05).
2. α uygun şekilde küçülür. Pratikte sabit küçük bir α (0.1) deterministik ortamda yeterlidir.

Deterministik bir ortamda tek bir geçiş her zaman aynı sonucu verdiği için gürültü yoktur. Bu yüzden sabit α ile bile değerler tam noktaya oturur.

## Kodda nerede?

| Kavram | Kod (`src/routeplan/agent.py`) |
|---|---|
| Q-table (sıfırla başlar) | `QLearningAgent.q`: `np.zeros((n_states, 4))` |
| Güncelleme kuralı | `QLearningAgent.update(s, a, r, s', terminated)` → TD hatasını döner |
| Greedy aksiyon, eşitlikte rastgele seçim | `greedy_action(state)` |
| Bir episode oyna (+ öğren) | `run_episode(env, agent, epsilon, learn=True)` |
| Değerlendirme (ε=0, öğrenmeden) | `greedy_path(env)` |
| Kaydet / yükle | `save(path)` / `load(path)` → `.npy` |

## Kendini test et

1. `Q[s] = [0, 0, 0, 0]` iken ajan hedefe bir adımla varıp `r = +1` alırsa (α=0.1), yeni `Q(s, a)` kaç olur? *(0 + 0.1·(1 − 0) = 0.1)*
2. Aynı geçiş 500 kez tekrarlanırsa Q nereye yakınsar? *(1.0, bkz. `test_converges_to_fixed_point`.)*
3. `update`'e `terminated` yerine `terminated or truncated` verseydik ne bozulurdu? *(Zamanı dolan konumlar "geleceği olmayan" yer sanılırdı. Q değerleri yanlış biçimde düşük öğrenilirdi.)*
