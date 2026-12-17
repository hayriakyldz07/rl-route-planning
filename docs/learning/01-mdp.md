# 01 — Markov Karar Süreci (MDP): problemi RL diline çevirmek

Pekiştirmeli öğrenme (RL) algoritmaları "bir haritada yol bul" gibi bir problemi doğrudan anlamaz. Problemi önce bir **Markov Karar Süreci**ne (MDP, *Markov Decision Process*) çevirmemiz gerekir. Q-learning dahil hemen her RL yöntemi bu çerçeve üzerine kuruludur.

## MDP'nin beş parçası

Bir MDP şu beşliyle tanımlanır: **(S, A, P, R, γ)**

| Parça | Anlamı | Bizim gridimizde |
|---|---|---|
| **S** — durumlar | Ajanın içinde bulunabileceği tüm durumlar | Ajanın bulunduğu hücre `(r, c)`. Sayı olarak `state = r·W + c` |
| **A** — aksiyonlar | Her durumda seçilebilecek hamleler | 4 aksiyon: 0=yukarı, 1=sağ, 2=aşağı, 3=sol |
| **P** — geçiş | `s` durumunda `a` yapılınca hangi `s'` durumuna gidilir? | Deterministik: `GridMap.move(cell, action)` |
| **R** — ödül | Geçişin hemen ardından alınan sayı | Hedef +1, normal adım −0.01, duvar −0.1 (bkz. `04-reward-design.md`) |
| **γ** — indirim | Gelecekteki ödüllerin bugünkü değeri | 0.99 |

### 4x4 haritamız üzerinde

```
      c=0 c=1 c=2 c=3
r=0    S   .   .   #        durum numaraları:   0  1  2  3
r=1    .   #   .   .                            4  5  6  7
r=2    .   #   G   #                            8  9 10 11
r=3    .   .   .   #                           12 13 14 15
```

- Başlangıç durumu: `S = (0,0)` → durum **0**
- Hedef (terminal) durum: `G = (2,2)` → durum `2·4 + 2 = ` **10**
- Ajan `(0,1)`'de (durum 1) "aşağı" (2) derse: `(1,1)` duvardır, yerinde kalır → `s' = 1`, ödül −0.1
- Ajan `(0,1)`'de "sağ" (1) derse: `(0,2)`'ye geçer → `s' = 2`, ödül −0.01

> **Not:** Duvar hücreleri (3, 5, 9, 11, 15) de numaralandırılır ama ajan oraya hiç giremez. Q-table'da bu satırlar hiç güncellenmez ve 0 olarak kalır. Bu basitlik bize `state = r·W + c` gibi düz bir formül kazandırıyor. Bunun bedeli de birkaç boş satır.

## "Markov" ne demek?

**Markov özelliği:** Gelecek, sadece *şu anki* duruma (ve seçilen aksiyona) bağlıdır. Oraya nasıl gelindiğine bağlı değildir.

Bizim gridde bu özellik sağlanıyor: `(2,0)` hücresindeyseniz, oraya hangi yoldan geldiğiniz bir sonraki adımı etkilemez. Bu yüzden durum olarak sadece konumu tutmamız **yeterli**.

Markov özelliğini bozan bir örnek: "Her hücreden en fazla bir kez geçebilirsin" kuralı. O zaman ajanın konumu yetmez, ziyaret edilen hücreler de durumun parçası olmalıdır. Çok noktalı rotanın (TSP) neden ertelendiği de buradan anlaşılıyor (bkz. ADR 0001): durum uzayı patlıyor.

## Episode, politika ve getiri

- **Episode:** `reset()` ile S'den başlayıp hedefe varana (veya adım sınırı dolana) kadar süren tek bir deneme.
- **Politika π(s):** "Bu durumda hangi aksiyonu seçeyim?" sorusunun cevabı. Öğrenmek istediğimiz şey tam olarak bu.
- **Getiri (return) G:** Bir episode boyunca toplanan indirimli ödül toplamı:

  `G = r₁ + γ·r₂ + γ²·r₃ + …`

  γ<1 olduğu için uzaktaki ödüller biraz daha az değerlidir. "Şimdi alınan +1, 10 adım sonra alınan +1'den iyidir."

- **Optimal politika π\*:** Her durumdan başlayınca beklenen getiriyi en büyük yapan politika. Ödülümüz öyle tasarlandı ki π\* = en kısa yol olsun (bkz. `04-reward-design.md`).

## Deterministik geçiş: neden önemli?

Genel MDP'de `P(s' | s, a)` bir olasılık dağılımıdır. Örneğin buzlu zeminde %80 istenen yöne, %20 yana kayılabilir. Bizim ortamımızda bu dağılım tek bir noktadan oluşur: `move(cell, action)` her seferinde aynı sonucu verir. Bunun iki faydası var:

1. "En kısa yol" kesin bir kavram olur ve BFS ile birebir doğrulanabilir.
2. Öğrenme daha kolaydır, çünkü aynı deneyim hep aynı sonucu verir.

## Kodda nerede?

| Kavram | Kod |
|---|---|
| Durum uzayı, duvarlar, S, G | `GridMap` (`src/routeplan/maps.py`) |
| Aksiyonların yön karşılıkları | `ACTION_DELTAS = ((-1,0), (0,1), (1,0), (0,-1))` |
| Geçiş fonksiyonu P | `GridMap.move(cell, action)`: hedef hücre boşsa oraya gider, değilse yerinde kalır |
| Grid dışı = duvar | `GridMap.is_free`: önce sınır içinde mi, sonra duvar mı diye bakar |
| Ödül R, episode sonu | `GridWorldEnv.step` (Adım 4) |

## Kendini test et

1. 8x8 haritada `(4,5)` hücresinin durum numarası kaç? *(Cevap: 4·8+5 = 37)*
2. 4x4 haritada ajan `(0,0)`'da "yukarı" derse ne olur? *(Grid dışı = duvar. Yerinde kalır, −0.1 alır.)*
3. Ajan bir duvara 3 kez üst üste çarparsa, bu bilgi durumda saklanır mı? *(Hayır. Durum sadece konumdur. Markov özelliği gereği buna gerek de yok.)*
