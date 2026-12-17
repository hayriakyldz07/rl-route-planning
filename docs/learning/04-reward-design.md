# 04 — Ödül tasarımı: ajana "en kısa yolu" nasıl söyleriz?

RL ajanına ne istediğimizi söylemenin **tek** yolu ödüldür. Ajan kuralları, haritayı veya amacı bilmez. Sadece toplam (indirimli) ödülü en büyütmeye çalışır. Bu yüzden ödül tasarımı, RL'de belki de en önemli karardır. Ödül yanlış tasarlanırsa ajan, istemediğimiz bir şeyi **mükemmel şekilde** öğrenir.

## Bizim ödülümüz

| Olay | Ödül | Ajan nerede kalır? |
|---|---|---|
| Hedefe varış | **+1** | G (episode biter: `terminated`) |
| Normal adım | **−0.01** | Yeni hücre |
| Duvara / sınıra çarpma | **−0.1** | Yerinde kalır, adım yine sayılır |

Değerler `configs/*.yaml` içindeki `rewards: {goal, step, wall}` alanından gelir.

## Neden bu ödül en kısa yolu verir? Hesaplayalım

Ajan, hiç duvara çarpmadan **k adımda** hedefe varsın. Aldığı ödüller sırasıyla: önce (k−1) kez −0.01, son adımda +1.

**γ = 1 (indirimsiz) olsaydı:**

`G = −0.01·(k−1) + 1 = 1 − 0.01·(k−1)`

k büyüdükçe G **kesin olarak** azalır. Her fazladan adım tam 0.01 kaybettirir.

**Gerçek ayarımız (γ = 0.99) ile:**

`G = −0.01·(1 + γ + … + γ^(k−2)) + γ^(k−1)·1`

Geometrik toplamı açınca `−0.01·(1 − γ^(k−1)) / (1 − γ)` çıkıyor. Bizde `1 − γ = 0.01` olduğu için bu ifade `−(1 − γ^(k−1))` olur ve formül çok sadeleşir:

> **G(k) = 2·γ^(k−1) − 1**

| Yol uzunluğu k | Getiri (γ=0.99) | Nerede? |
|---|---|---|
| 2 | 0.980 | 2x2 en kısa yol |
| 4 | 0.941 | 4x4 en kısa yol |
| 6 | 0.902 | 4x4'te soldan dolanan yol |
| 16 | 0.720 | 8x8 en kısa yol |
| 18 | 0.686 | 8x8'de 2 adım fazlası |

γ^(k−1) k ile azaldığı için G(k) de azalır. **Getiriyi en büyütmek = en kısa yolu bulmak.** Ödülü tam olarak bunu sağlayacak şekilde seçtik.

> İki kuvvet aynı yöne çekiyor: adım cezası (her adım −0.01) ve indirim (hedefteki +1, ne kadar geç gelirse o kadar az değerli). Biri olmasa bile diğeri tek başına yeterli olurdu. İkisi birlikte sinyali güçlendiriyor.

### Duvara çarpmak neden hiç kârlı değil?

Duvara çarpmak ajanı ilerletmez, bir adım harcatır ve normal adımdan 10 kat fazla ceza verir. Örneğin 4x4'te en kısa yola başlamadan önce bir kez duvara çarpmak getiriyi 0.941'den **0.831**'e düşürür. Yani bu ceza, "boşa giden adım"ın üstüne bir de "duvara gitme" uyarısı ekliyor. Bu ceza olmasa da duvar sadece bir adım kaybı olurdu ve optimum değişmezdi. Ama ceza öğrenmeyi hızlandırır: ajan duvarların "kötü" olduğunu daha erken fark eder.

## Reddettiğimiz alternatifler

1. **Sadece hedefte +1, gerisi 0 (seyrek ödül).** γ<1 sayesinde kısa yol yine biraz daha değerlidir (γ^(k−1)). Ama ajan ilk kez hedefe rastlayana kadar Q-table'da hiçbir şey değişmez. 8x8'de bu çok uzun sürebilir.
2. **Her adım −1, hedefte 0.** Doğru optimumu verir ama ölçek farklıdır. Q=0 başlangıcıyla birlikte aşırı güçlü bir "denenmemiş = iyi" etkisi yaratır. Değerler de +1'li yorumlarla karşılaştırılamaz.

## Klasik tuzaklar (ve bizde neden yok)

- **Pozitif adım ödülü** (örneğin her adım +0.01): Ajan hedefe *hiç gitmemeyi* öğrenir. Dolaşmak puan getirir, hedef ise oyunu bitirir.
- **Sonsuz döngü:** Her adım negatif olduğu için döngüde dolaşmak her zaman getiriyi düşürür. Döngü asla optimal olamaz.
- **Uzun yollarda getiri negatife düşebilir mi?** `2·γ^(k−1) − 1 < 0` ancak k ≥ 70 olursa. 8x8'deki 16 adımlık yol için bu sorun değil. Ama 16x16 gibi büyük gridlere geçince (sonraki faz) akılda tutulmalı.

## terminated ve truncated: ödülle ilgisi

`step()` iki ayrı "bitti" bayrağı döner:

- **`terminated=True`**: Hedefe varıldı. Bu, MDP'nin **gerçek** sonu. Bundan sonra gelecek ödül yok, gelecek değer **0**.
- **`truncated=True`**: `max_steps` (= 4·H·W) doldu. Dünya bitmedi, biz deneyi kestik. Ajan hâlâ yolda ve o konumun gelecek değeri 0 **değil**.

Q-learning'de bu ayrım güncelleme formülüne doğrudan giriyor (bkz. `02-q-learning.md`): `(1 − terminated)` çarpanı sadece gerçek sonda gelecek değeri siler. İkisini karıştırmak, ajana "zaman dolduğu yer de bir tür hedeftir" gibi yanlış bir şey öğretir.

Bir ayrıntı daha: Ajan hedefe **tam son adımda** varırsa sadece `terminated=True` döner, `truncated=False` kalır. Hedefe varmak her zaman önceliklidir (`test_goal_on_last_step_is_terminated_not_truncated`).

## Kodda nerede?

| Kavram | Kod |
|---|---|
| Ödül değerleri | `Rewards(goal, step, wall)` (`src/routeplan/env.py`), config'ten `Rewards.from_mapping` ile |
| Adım sırası (duvar → hedef → normal → süre) | `GridWorldEnv.step` |
| Episode sınırı | `max_steps = max_steps_factor · H · W` → 2x2: 16, 4x4: 64, 8x8: 256 |
| Testler | `tests/test_env.py`: her ödül türü, son adımda hedef, truncation, `check_env` |

## Kendini test et

1. 8x8'de ajan en kısa yolu bulup bir kez duvara çarparsa getiri 0.720'den yükselir mi, düşer mi? *(Düşer: hem −0.1 alır hem de +1 bir adım daha gecikir.)*
2. `goal: 1.0` yerine `goal: 0.0` yazsaydık ajan ne öğrenirdi? *(Bütün ödüller negatif olurdu, episode'u bitirmek cezayı durdururdu. Bu yüzden yine en kısa yolu öğrenirdi. Ama hedef değeri sinyali zayıflardı.)*
3. Neden `truncated` olunca Q-learning gelecek değeri sıfırlamamalı? *(Ajan hedefe varmadı. O konumdan sonra hâlâ ödüller gelecekti, sadece biz izlemeyi bıraktık.)*
