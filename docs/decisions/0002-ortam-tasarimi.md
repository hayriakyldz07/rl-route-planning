# 0002 — Ortam: kendi Gymnasium env'imiz, deterministik, boyutla ölçeklenen episode sınırı

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #4 Env API, #6 Dinamik, #8 Episode sonu

## Bağlam
RL'de ajan bir **ortamla** (environment) etkileşir: ortam bir durum verir, ajan bir aksiyon seçer, ortam yeni durumu ve ödülü döner. Bu arayüzün standart bir biçimi var (Gymnasium: `reset()` / `step()`). Ortamın deterministik olup olmayacağına ve bir episode'un ne zaman biteceğine de karar vermemiz gerekiyor.

## Seçenekler
**API:**
1. **Kendi `gymnasium.Env` alt sınıfımız (seçildi).** Standart API'yi öğreniriz. Harita, ödül ve sınırlar tamamen bizim kontrolümüzde olur.
2. **Hazır `FrozenLake`.** Harita formatı, ödül yapısı ve kaygan zemin bizim ihtiyacımıza uymaz. Özelleştirmesi zordur.
3. **Gymnasium'suz düz Python sınıfı.** Daha basittir ama standart öğrenilmez ve `check_env` ile doğrulama yapılamaz.

**Dinamik:**
1. **Deterministik (seçildi).** Aynı durumda aynı aksiyon her zaman aynı sonucu verir.
2. **Stokastik (slip).** Ajan bazen istediği yönden başka yöne kayar. Bu durumda "en kısa yol" yerine "beklenen en iyi getiri" konuşulur ve BFS ile birebir karşılaştırma bozulur.

**Episode sonu:**
1. **Hedefe varış (`terminated`) veya `max_steps = 4·H·W` (`truncated`) (seçildi).**
2. **Sabit 100 adım.** 2x2 için gereksiz uzun, 8x8'de keşif sırasında yetersiz kalabilir.

## Karar
`GridWorldEnv(gymnasium.Env)`: `Discrete(H·W)` gözlem (`state = r·W + c`), `Discrete(4)` aksiyon (0=yukarı, 1=sağ, 2=aşağı, 3=sol), deterministik geçiş. Episode hedefte **terminated**, `max_steps_factor·H·W` adımda **truncated** olur.

## Sonuçlar
- `terminated` ve `truncated` ayrımı Q-learning için önemlidir. Hedefe varınca gelecek değer gerçekten 0'dır. Zaman dolunca ise ajan "hâlâ yolda"dır ve gelecek değer bootstrap edilmeye devam eder (bkz. 0003 ve `02-q-learning.md`).
- **Uygulama ayrıntısı (Adım 4):** Hedefe tam `max_steps`'inci adımda varılırsa sadece `terminated=True` döner, `truncated` False kalır. Gerçek son, zaman sınırından önceliklidir. Böylece ajan son adımda hedefe vardığında gelecek değer doğru şekilde sıfırlanır.
- Gymnasium'un `check_env` aracıyla env'in API'ye uyduğu otomatik test edilir.
- **Yeniden açma koşulu:** Slip eklenirse başarı ölçütü "BFS'ye eşit uzunluk"tan "en yüksek başarı oranı / beklenen getiri"ye değişmelidir.
