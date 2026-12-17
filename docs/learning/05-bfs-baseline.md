# 05 — BFS: doğru cevabı bilen hakem

Bir RL ajanını eğittik ve ajan hedefe 16 adımda ulaştı. Bu iyi bir sonuç mu? Ancak gerçek en kısa yolun kaç adım olduğunu bilirsek söyleyebiliriz. Bu projede o "doğru cevabı" **BFS** (*Breadth-First Search*, genişlik öncelikli arama) veriyor.

## BFS nasıl çalışır?

BFS, başlangıçtan dışa doğru **katman katman** yayılır. Suya atılan taşın oluşturduğu halkalar gibi düşünebilirsiniz:

1. Kuyruğa S'yi koy. S'yi "görüldü" olarak işaretle.
2. Kuyruğun başından bir hücre al.
3. Bu hücrenin henüz görülmemiş her komşusunu "görüldü" olarak işaretle, nereden gelindiğini kaydet ve kuyruğun **sonuna** ekle.
4. Hedef kuyruktan çıkana kadar 2–3'ü tekrarla.

Kuyruk FIFO (ilk giren ilk çıkar) olduğu için önce 1 adım uzaktaki hücrelerin hepsi işlenir, sonra 2 adım uzaktakiler, sonra 3… Bu yüzden G'ye **ilk** ulaşıldığı anda kullanılan yol en kısa yoldur. Daha kısa bir yol olsaydı G daha önceki bir katmanda görülmüş olurdu.

### 4x4 haritamızda katmanlar

Her hücrede S'den kaç adım uzakta olduğu yazıyor:

```
harita        BFS mesafeleri
S . . #       0  1  2  #
. # . .       1  #  3  4
. # G #       2  #  4  #
. . . #       3  4  5  #
```

G, 4. katmanda bulunuyor, yani en kısa yol **4 adım**. Yolu bulmak için G'den geriye, "nereden geldim?" kayıtlarını (`parents`) takip ediyoruz: G(2,2) ← (1,2) ← (0,2) ← (0,1) ← S(0,0).

Soldan aşağı inen yol da G'ye ulaşıyor (0→1→2→3→4→5 → G), ama 6 adımda. BFS bu yolu hiç seçmez, çünkü G daha önce 4. katmanda görülmüş olur.

## Neden en kısa yol için yeterli?

BFS'nin en kısa yolu garanti etmesi için bir koşul var: **her adımın maliyeti aynı olmalı.** Bizim gridde her hamle tam 1 adımdır. Hamlelerin farklı maliyetleri olsaydı (çamurlu hücreye girmek 3 adım sayılsaydı gibi) Dijkstra veya A\* gerekirdi.

Karmaşıklık O(V + E). V hücre sayısı, E komşuluk sayısı (≤ 4V). 8x8 için bu ~64 hücre demek ve BFS mikrosaniyeler içinde bitiyor.

## Peki BFS bu kadar kolaysa neden RL kullanıyoruz?

Güzel bir soru, cevabı da RL'nin özünü anlatıyor:

| | BFS | Q-learning |
|---|---|---|
| Haritayı biliyor mu? | **Evet.** Bütün duvarları ve komşulukları baştan görüyor | **Hayır.** Sadece denediği hamlelerin sonucunu görüyor |
| Ödül kavramı var mı? | Hayır, sadece adım sayısı | Evet, ödül toplamını en büyütmeye çalışıyor |
| Türü | Planlama (model biliniyor) | **Model-free** öğrenme (model bilinmiyor) |
| Neye genellenir? | Grafiği tam bilinen problemlere | Kuralları bilinmeyen, sadece deneyimlenebilen dünyalara (oyunlar, robotlar…) |

Yani BFS **hile yaparak** çözüyor: haritanın tamamını görüyor. Q-learning ajanı ise gözü kapalı, deneme-yanılmayla aynı cevaba ulaşmaya çalışıyor. Bu projede amaç en kısa yolu bulmak değil, **bir ajanın bunu deneyimden öğrenebildiğini görmek ve doğrulamak.** BFS de bu doğrulamada hakem görevini görüyor.

## Projede BFS'nin iki görevi

1. **Eğitim öncesi kapı bekçisi:** `parse_map`, BFS `None` dönerse `MapError` fırlatıyor. Çözümü olmayan haritada eğitim hiç başlamıyor (ADR 0006).
2. **Başarı ölçütü:** Eğitim sonunda greedy ajanın adım sayısı `shortest_path_length` ile karşılaştırılıyor. Eşitse `optimal = true` (ADR 0003).

## Dikkat: birden fazla en kısa yol olabilir

Duvarsız 2x2'de iki en kısa yol var: sağ→aşağı ve aşağı→sağ. İkisi de 2 adım. BFS komşuları sabit bir sırada (yukarı, sağ, aşağı, sol) gezdiği için her seferinde **aynı** yolu döndürüyor (sağ→aşağı). Ajan ise diğerini öğrenebilir. Bu yüzden başarı ölçütümüz yolun kendisine değil **uzunluğuna** bakıyor.

## Kodda nerede?

| Kavram | Kod |
|---|---|
| BFS, yolu geri kurma | `shortest_path(grid_map)` (`src/routeplan/bfs.py`) |
| Adım sayısı | `shortest_path_length(grid_map)`: `len(path) - 1`, çünkü yol hem S'yi hem G'yi içeriyor |
| Komşular | `GridMap.neighbors(cell)`: env ile aynı `move` kuralını kullanıyor |
| Testler | `tests/test_bfs.py`: bilinen uzunluklar, duvarsız gridde Manhattan mesafesi, duvarın zorladığı dolambaç, ulaşılamaz durum |

## Kendini test et

1. `len(path) - 1` neden −1? *(Yol 5 hücre içeriyorsa aralarında 4 adım vardır.)*
2. Kuyruk yerine yığın (LIFO) kullansaydık ne olurdu? *(Bu DFS olurdu. Bir yol bulur ama en kısasını garanti etmez.)*
3. 8x8 haritada kuş uçuşu (Manhattan) mesafesi 14, BFS 16 diyor. Fark nereden geliyor? *(Duvarlar ajanı iç kısımdan kıvrılmaya zorluyor. Sol kenar boyunca inen "kestirme" bir çıkmaz sokakta bitiyor.)*
