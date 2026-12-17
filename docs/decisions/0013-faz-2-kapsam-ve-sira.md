# 0013 — Faz 2: kapsam, faz sırası ve çalışma şekli

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-17
- **İlgili Faz 2 kararları:** #1, #17, #20, #21, #22, #23 ([faz-2.md](../specs/faz-2.md))

## Bağlam
v1 tamamlandı. Kullanıcı RL çalışmasını ilerletmek istiyor ve üç isteği var:
1. Eğitimi dashboard'dan canlı izlemek.
2. Daha kapsamlı ortamlar.
3. Engelleri ve hedefi değişen rastgele ortamlar.

Bu istekler aynı anda yapılırsa birçok yeni kavram (sinir ağları, yeni gözlem yapısı, stokastiklik, rastgele ortam) birden gelir. O durumda bir şey çalışmadığında sebebini ayırt etmek zorlaşır.

Temel kısıt şu: tabular Q'nun durumu sadece `(satır, sütun)`. Hedef veya engeller değişirse aynı durum farklı anlamlara gelir (Markov özelliği bozulur). Rastgele engeller tabular yöntemle hiç çözülemez, DQN gerekir.

## Seçenekler
1. **Doğrudan DQN + rastgele harita.** Kullanıcının asıl hedefi, ama bir anda çok fazla yenilik getirir. Reddedildi.
2. **Her fazda tek yenilik (seçildi):**
   - Faz 2: büyük haritalarda ölçekleme ve keşif.
   - Faz 3: rastgele hedef (tabular, durum = konum + hedef).
   - Faz 4: rastgele engeller + DQN.
3. **Faz 2'ye slip eklemek.** Kullanıcı sordu: "slip eklemeden Faz 2 mantıklı mı?" Slip, BFS'i hakem olmaktan çıkarır. Yerine value iteration ve yeni bir başarı ölçütü gerekir; bu da iki ek kavram demek. Üstelik rastgele harita hedefine katkısı yok. Slip sonraya bırakıldı.

## Karar
- Faz 2 = labirent üretici, ölçekleme ve keşif deneyi, canlı dashboard, son adımda SARSA. Slip yok.
- Faz 2 kendi belgesinde tanımlanır: `docs/specs/faz-2.md`. v1'in `SPEC.md`'si kapanmış kayıt olarak kalır, yalnızca başına Faz 2 linki eklendi.
- **SARSA** son ve bağımsız adımdır. Önceki adımlar ona bağlı değil, gerekirse çıkarılabilir.
- **Dashboard'dan eğitim başlatma** kapsam dışında kalır. [ADR 0008](0008-arayuz-streamlit-ve-gevsek-bag.md) geçerli: dashboard salt-okunur, eğitim terminalden başlatılır.
- **Yeni bağımlılık yok.** Labirent üretimi saf Python ile yazılır. Deney paralelliği stdlib `concurrent.futures` ile sağlanır. Ölçülen hız (~185k adım/sn) yeterli.
- **Test:** 15x15 e2e eğitimi pytest'te. 31x31 testte çok yavaş, yalnızca deneyde ve elle çalıştırılır.
- **Çalışma şekli:** v1'deki gibi her adımdan sonra durulur, açıklanır, doküman yazılır, onay alınır ([ADR 0009](0009-dokumantasyon-dil-ve-calisma-sekli.md)).
- **Adım sırası:** dashboard'un canlı görünümü ölçekleme deneyinden **önce** yapılır. Böylece kullanıcı 31x31 eğitimlerini ilk çalıştırdığında canlı izleyebilir.

## Sonuçlar
- Her faz tek bir soruya cevap verir. Faz 2'nin sorusu: "tabular Q-learning harita büyüdükçe nasıl zorlanıyor ve keşif nasıl yardım eder?"
- Faz 3'te "durum neden hedefi içermeli?" sorusu, Faz 4'te "neden tablo yerine sinir ağı?" sorusu, önceki fazın sonuçlarıyla gerekçelendirilir.
- Slip ve value iteration listede bekliyor. DQN fazından sonra veya kullanıcı isterse araya alınabilir.
- Yeniden açma koşulu: Faz 2'de canlı izleme yetersiz kalırsa (ör. eğitimi durdurup yeniden başlatma ihtiyacı) dashboard'dan eğitim başlatma ADR 0008 ile birlikte yeniden değerlendirilir.
