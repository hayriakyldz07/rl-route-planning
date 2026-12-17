# 06 — Labirent üretimi: DFS ile "mükemmel labirent" ve döngüler

> Kod: [`src/routeplan/mazegen.py`](../../src/routeplan/mazegen.py) · Karar: [ADR 0014](../decisions/0014-labirent-uretimi.md)

## Neden labirent üretiyoruz?
v1'in haritalarını elle çizdik. En büyüğü 8x8'di ve ajan onu 100 episode'da öğrendi. Tabular Q-learning'in **büyük haritada nasıl zorlandığını** görmek için 15x15 ve 31x31 haritalar gerekiyor. Ayrıca sonucun tek bir haritaya özgü olmadığını göstermek için aynı boyutta birçok farklı harita lazım. Bunları elle çizmek pratik değil, o yüzden bir program üretiyor.

## Izgara düzeni: odalar, ara duvarlar, direkler
Labirenti bir "oda" ızgarası gibi düşünelim. Tek sayılı N boyutlu bir haritada:

| Hücre türü | Konum (satır, sütun) | Ne olur? |
|---|---|---|
| **Oda** | (çift, çift) | Her zaman boş |
| **Ara duvar** | (çift, tek) veya (tek, çift) | İki odanın arasında. Ya yıkılır (geçit olur) ya da durur |
| **Direk** | (tek, tek) | Her zaman duvar |

7x7 için düzen şöyle (`o` oda, `?` ara duvar, `#` direk):
```
o ? o ? o ? o
? # ? # ? # ?
o ? o ? o ? o
? # ? # ? # ?
o ? o ? o ? o
? # ? # ? # ?
o ? o ? o ? o
```
Bu düzen yüzünden boyut **tek sayı** olmak zorunda: en sağ sütun ve en alt satır da oda olmalı ki G köşede bir odada dursun. Haritanın kenarı env'de zaten duvar gibi davrandığı için dışa ayrıca çerçeve eklemiyoruz.

## 1. adım: DFS ile mükemmel labirent
"Recursive backtracker", aslında **derinlik öncelikli arama (DFS)**. BFS'in kardeşi sayılır:
- **BFS** bir kuyruk kullanır, önce yakın hücrelere yayılır.
- **DFS** bir yığın (stack) kullanır, bir yönde gidebildiği kadar derine dalar.

Algoritma şöyle çalışır:
1. Sol üst odadan başla ve onu yığına koy.
2. Yığının en üstündeki odanın **ziyaret edilmemiş** komşu odalarına bak (2 hücre ötede).
3. Varsa birini **rastgele** seç, aradaki duvarı yık, o odaya geç, yığına ekle.
4. Yoksa (çıkmaz sokak) yığından bir oda çıkar: **geri dön** (backtrack).
5. Yığın boşalınca bitir.

Sonuç bir **mükemmel labirent** olur: her odaya ulaşılır ve **iki hücre arasında tam olarak tek bir yol** vardır. Matematikte buna **ağaç** (tree) denir. Bir ağaçta düğüm sayısı N ise kenar sayısı her zaman N−1'dir. Bu yüzden serbest hücre sayısı tam olarak `oda + (oda − 1) = 2·oda − 1` çıkar. 15x15'te 64 oda var, yani 127 serbest hücre. Testimiz bunu kontrol ediyor.

DFS "gidebildiği kadar derine dalma" eğiliminde olduğu için **uzun, kıvrımlı koridorlar** üretir. Bu, keşfi zorlaştırır. Bizim deney için istediğimiz de bu.

> Özyinelemeli (recursive) bir fonksiyon yerine açık bir yığın kullanıyoruz. 31x31'de 256 oda var. DFS'in derinliği oda sayısına kadar çıkabilir. Özyinelemeli sürüm daha büyük haritalarda Python'un özyineleme sınırına (~1000) takılırdı.

## 2. adım: döngüler (`loop_ratio`)
Mükemmel labirentte "en kısa yol" problemi yoktur, çünkü zaten tek yol vardır. Ajanın kısa ve uzun yol arasında seçim yapması için **döngü** gerekir. DFS'ten sonra hâlâ duran ara duvarların `loop_ratio` kadarını rastgele yıkıyoruz. Direklere hiç dokunmuyoruz.

7x7, seed 3: solda `loop_ratio = 0` (tek yol), sağda `0.5`:
```
S # . . . . .        S . . . . . .
. # . # # # .        . # . # # # .
. . . # . # .        . . . . . . .
# # # # . # .        # # # # . # .
. . . . . . .        . . . . . . .
. # # # # # #        . # . # # # #
. . . . . . G        . . . . . . G
```

## Ölçüm: `loop_ratio` yolu ne kadar kısaltıyor?
5 farklı labirentte (seed 1–5) BFS en kısa yol uzunluğu. Manhattan mesafesi, hiç duvar olmasaydı gidilecek düz yoldur.

| Boyut | Manhattan | 0 | 0.02 | 0.05 | 0.1 | 0.25 | 0.5 | 1.0 |
|---|---|---|---|---|---|---|---|---|
| 15x15 | 28 | 61 | 54 | 50 | 41 | 37 | 29 | 28 |
| 31x31 | 60 | **211** | 157 | 106 | 87 | **63** | 60 | 60 |

(Değerler 5 labirentin ortalaması.)

**Ne görüyoruz?**
- Döngüsüz 31x31'de yol, düz mesafenin 3.5 katı. Bazı labirentlerde 352 adıma kadar çıkıyor.
- **31x31'de 0.25 bile yolu neredeyse düz çizgiye indiriyor** (63 / 60). 0.5'te ise tam düz.
- Sebep: `loop_ratio` bir **oran**. 31x31'de 225 ara duvar ayakta kalıyor, %25'i 56 kısayol demek. Harita büyüdükçe aynı oran mutlak olarak çok daha fazla kısayol açıyor ve labirent "labirent" olmaktan çıkıyor.
- Aynı seed'de DFS ağacı aynı kalır, döngüler sadece duvar yıkar. Bu yüzden döngülü bir labirent döngüsüz hâlinden **asla daha uzun olamaz**. Bunu da test ediyoruz.

**RL açısından anlamı:** Kısa yol düz bir çizgiye yaklaştıkça hem "doğru yolu bulma" problemi kolaylaşır hem de rastgele dolaşan ajanın hedefe tesadüfen ulaşması kolaylaşır. Keşif zorluğunu ölçmek istiyorsak `loop_ratio`, haritayı açık alana çevirmeyecek kadar küçük seçilmeli.

**Karar:** Bu ölçüm yüzünden varsayılan 0.25'ten **0.05**'e düşürüldü ([ADR 0014](../decisions/0014-labirent-uretimi.md)). 0.05'te 31x31'in yolu düz mesafenin ~1.8 katı kalıyor, yani labirent hâlâ labirent. Döngüler de var, yani birden fazla yol var. Ölçekleme deneyinde 0 / 0.05 / 0.25 karşılaştırılacak.

## Kullanım
```powershell
python -m routeplan.mazegen --size 15 --seed 1                    # maps/maze-15x15-s1-l05.txt
python -m routeplan.mazegen --size 31 --seed 2 --loop-ratio 0.05  # maps/maze-31x31-s2-l05.txt
python -m routeplan.mazegen --size 15 --seed 1 --force            # var olan dosyanın üzerine yazar
```
- Aynı `(size, seed, loop_ratio)` her zaman **aynı** labirenti üretir.
- Parametreler dosya adında saklanır: `s` = seed, `l` = loop_ratio yüzde olarak. Bu yüzden `loop_ratio` en fazla 2 ondalık olabilir (ör. 0.125 reddedilir).
- Üretilen her harita, elle çizilenlerle aynı doğrulamadan (`parse_map`, BFS dahil) geçer.
