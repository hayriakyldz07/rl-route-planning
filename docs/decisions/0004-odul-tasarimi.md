# 0004 — Ödül: hedef +1, adım −0.01, duvar −0.1

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #7 Ödül

## Bağlam
RL'de ajana "ne istediğimizi" sadece ödül fonksiyonu söyler. Ajan getiriyi (indirimli ödül toplamını) en büyütmeye çalışır. Ödül yanlış tasarlanırsa ajan istemediğimiz bir şeyi mükemmel şekilde öğrenebilir. Bizim istediğimiz şey **en kısa** yol.

## Seçenekler
1. **Sadece hedefte +1, diğer her şey 0.** Seyrek ödüldür. γ<1 olduğu için kısa yol hâlâ biraz daha değerlidir (γ^k), ama başta ajan hiçbir sinyal almadan rastgele dolaşır ve öğrenme yavaşlar.
2. **Her adım −1, hedefte 0.** Kısa yolu doğrudan teşvik eder. Ancak Q=0 başlangıcı ile birlikte çok güçlü bir "iyimser başlangıç" etkisi yaratır ve ölçekler +1'li haritalarla karşılaştırılamaz hale gelir.
3. **Hedef +1, adım −0.01, duvar/sınır çarpması −0.1 ve yerinde kalma (seçildi).**

## Karar
Seçenek 3. Neden en kısa yolu verir: k adımda hedefe varan bir yolun getirisi (γ'yi bir an için 1 kabul edersek) `1 − 0.01·(k−1)` olur. k arttıkça getiri **kesin olarak azalır**. Duvara çarpmak hem bir adım harcar hem de ek ceza getirir, yani asla kârlı değildir. Dolayısıyla getiriyi en büyüten politika en kısa yoldur. γ<1 bu sıralamayı bozmaz, aksine güçlendirir.

## Sonuçlar
- Değerler config'ten gelir (`rewards: {goal, step, wall}`), bu yüzden deneylerde değiştirilebilir.
- Adım cezası küçüktür, böylece 8x8'deki uzun yollarda bile hedefe varmak her zaman pozitif getiri verir (max_steps içinde).
- Q=0 başlangıcı ve negatif adım ödülü birlikte hafif bir iyimserlik sağlar: denenmemiş aksiyonların değeri (0), denenip ceza alınanlardan yüksek görünür. Bu da keşfi teşvik eder (bkz. 0005).
- Ayrıntılı açıklama: `docs/learning/04-reward-design.md` (Adım 4).
