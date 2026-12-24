# rl-route-planning — Grid üzerinde Q-learning ile en kısa rota

> **Durum:** Bu belge v1'in (Faz 1) tanımıdır ve tamamlandı (2026-12-17). Sonraki fazlar: [Faz 2 — Labirentler, ölçekleme ve keşif, canlı dashboard, SARSA](docs/specs/faz-2.md) (tamamlandı), [Faz 3 — Sunum](docs/specs/faz-3-sunum.md) (tamamlandı).

## Goal
Sabit bir grid haritasında başlangıçtan (S) hedefe (G) en kısa yolu bulmayı tabular Q-learning ile öğrenen bir ajan eğitmek. Ajan 2x2, 4x4 ve 8x8 boyutlarında, her boyut için ayrı ayrı eğitilecek. Eğitim bir Streamlit web arayüzünden canlı izlenebilecek. Projenin ikinci amacı, sahibinin RL'yi öğrenmesi: her karar ve kavram Türkçe olarak dokümante edilir.
**Başarı kriteri:** Her v1 haritasında eğitim sonrası greedy politika (ε=0) hedefe ulaşmalı ve adım sayısı BFS en kısa yol uzunluğuna **birebir eşit** olmalı (%100).

## Scope
- **Kapsamda:**
  - Gymnasium uyumlu deterministik GridWorld env
  - ASCII haritalar ve bunların doğrulaması
  - Referans olarak BFS
  - Azalan ε-greedy ile Q-learning ajanı
  - YAML config ile çalışan CLI eğitimi
  - `events.jsonl` loglama
  - PNG çıktılar: öğrenme eğrisi, politika okları, Q ısı haritası
  - Değerlendirme komutu
  - Salt-okunur Streamlit dashboard: canlı metrikler, yol oynatma, Q-table/ısı haritası/oklar, run karşılaştırma
  - pytest testleri
  - ADR'ler, öğrenme notları ve deney günlüğü
- **Kapsam dışı (v1):**
  - Tek modelin farklı/büyük gridlere genelleşmesi (DQN vb.)
  - Episode başına değişen rastgele haritalar
  - Stokastik geçişler (slip)
  - Çok noktalı rota (TSP/VRP)
  - SARSA
  - 16x16 ve üstü gridler
  - UI'dan eğitim başlatma
  - Git/GitHub (kullanıcı istediğinde ayrı iş)
  - Jupyter notebook

## Decisions
| # | Karar | Seçim | Neden / reddedilenler |
|---|---|---|---|
| 1 | Problem | Grid'de A→B en kısa yol | Klasik, öğretici. Çok noktalı rota üstel durum uzayı getirir, ertelendi |
| 2 | Ölçekleme | Her boyut ayrı eğitilir | Tabular Q konuma bağlıdır, genelleşemez. Genelleme DQN ister ve fazla karmaşık |
| 3 | Ortam | Sabit harita, sabit S/G | Tabular için doğal ve tekrarlanabilir. Rastgele harita tabular ile çalışmaz |
| 4 | Env API | Kendi `gymnasium.Env` alt sınıfımız | Standart reset/step öğrenilir. FrozenLake özelleştirilemez |
| 5 | Algoritma | Q-learning + doğruluk referansı olarak BFS | Klasik off-policy yöntem. BFS optimum uzunluğu kesin verir |
| 6 | Dinamik | Deterministik | "En kısa yol" tanımı net kalır, BFS ile birebir karşılaştırılabilir |
| 7 | Ödül | Hedefe varış +1, normal adım −0.01, duvar/sınır çarpması −0.1 (yerinde kalır) | Adım cezası kısa yolu teşvik eder: getiri yol uzunluğuyla kesin olarak azalır, yani optimum politika = en kısa yol. Sadece +1 (seyrek, yavaş) ve −1/adım reddedildi |
| 8 | Episode sonu | Hedefe varış (terminated) veya `max_steps = 4·H·W` (truncated) | Boyutla ölçeklenir. Sabit 100 adım büyük gridde yetersiz kalır |
| 9 | Keşif | Üstel azalan ε: 1.0 → 0.05, eğitimin `epsilon_decay_fraction` (vars. 0.7) kısmında min değere iner | Sabit ε başta yetersiz, sonda gereksiz. İyimser başlangıç ertelendi (Q=0 ve negatif adım ödülü zaten hafif iyimserlik sağlıyor) |
| 10 | Harita formatı | ASCII `.txt`: `S` `G` `#` `.` | Gözle okunur, dokümana kopyalanabilir. YAML/JSON daha az görsel |
| 11 | v1 boyutları | 2x2, 4x4, 8x8 | 2x2 aklı başındalık testi, 4x4 ana hedef, 8x8 ölçekleme gözlemi |
| 12 | Başarı | Greedy yol uzunluğu == BFS, %100 | Deterministik ortamda kesin ve otomatik test edilebilir |
| 13 | Dil | Dokümanlar Türkçe, kod/yorumlar İngilizce | Öğrenme rahatlığı + kodun standart kalması |
| 14 | Dokümantasyon | ADR + öğrenme notları + deney günlüğü | Her kararın gerekçesi, her kavramın açıklaması ve her deneyin sonucu ayrı yerde |
| 15 | Python ortamı | venv + `pyproject.toml` + pip | Ek kurulum gerektirmez. uv/conda reddedildi |
| 16 | Çalıştırma | CLI + YAML config | Tekrarlanabilir deneyler. Notebook reddedildi |
| 17 | UI | Streamlit, salt-okunur, `events.jsonl` okur | Sadece Python. FastAPI+JS fazla iş, TensorBoard özel görünümlere uygun değil |
| 18 | Eğitim↔UI bağı | Eğitim dosyaya yazar, UI dosyayı okur (gevşek bağ) | Her adımı canlı yayınlamak eğitimi yavaşlatır. UI çökerse eğitim etkilenmez |
| 19 | Hatalı harita | Eğitimden önce doğrula (BFS dahil), açık hatayla dur | Boşa eğitim yapılmaz |
| 20 | İsim | Repo `rl-route-planning`, paket `routeplan` | Kullanıcı tercihi |
| 21 | Çalışma şekli | Her implementasyon adımından sonra dur, açıkla, dokümanı yaz, onay al | Öğrenme hedefi |

## Design

### Dizin yapısı
```
pyproject.toml            # name=rl-route-planning; deps: numpy, gymnasium, matplotlib, pyyaml, streamlit, pandas; dev: pytest
README.md                 # TR (kısa EN özet): kurulum, eğitim, dashboard, doküman haritası
.gitignore                # .venv/, runs/, __pycache__/
SPEC.md
maps/2x2.txt  maps/4x4.txt  maps/8x8.txt
configs/2x2.yaml  configs/4x4.yaml  configs/8x8.yaml
src/routeplan/
  __init__.py
  maps.py        # GridMap dataclass, load_map(path), validate
  bfs.py         # shortest_path(grid_map) -> list[(r,c)] | None
  env.py         # GridWorldEnv(gymnasium.Env)
  agent.py       # QLearningAgent, EpsilonSchedule
  events.py      # EventWriter (JSONL, flush per line), read_events(path, from_offset)
  plots.py       # learning_curve, policy_arrows, q_heatmap -> PNG
  train.py       # CLI: python -m routeplan.train --config ...
  evaluate.py    # CLI: python -m routeplan.evaluate --run runs/<id>
dashboard/app.py # streamlit run dashboard/app.py
tests/
docs/
  decisions/0000-template.md, 0001-...md   # ADR: Bağlam / Seçenekler / Karar / Sonuçlar
  learning/      # 01-mdp.md, 02-q-learning.md, 03-epsilon-greedy.md, 04-reward-design.md, 05-bfs-baseline.md
  experiments/   # YYYY-MM-DD-<konu>.md: config, komut, sonuç, grafik, yorum
runs/            # gitignored çıktılar
```

### Harita (`maps.py`)
- Satırlar eşit uzunlukta olmalı. Karakterler `{S,G,#,.}` dışında olamaz. Tam olarak bir `S` ve bir `G` bulunmalı. BFS ile S→G yolu olmalı.
- Herhangi biri ihlal edilirse `MapError` fırlatılır. Mesajda satır/sütun ve neden yazar.
- `GridMap(height, width, walls: frozenset[(r,c)], start, goal, name)`.
- Grid dışı ızgara sınırı da duvar gibi davranır.

### Env (`env.py`)
- `observation_space = Discrete(H*W)`, state = `r*W + c`.
- `action_space = Discrete(4)`: 0=up, 1=right, 2=down, 3=left.
- `step` şu sırayla çalışır:
  1. Hedef hücre duvar veya sınırsa ajan yerinde kalır, r=−0.1.
  2. Değilse hareket eder. Hedefe vardıysa r=+1 ve `terminated=True`.
  3. Diğer durumda r=−0.01.
  4. Adım sayısı `max_steps`'e ulaştıysa `truncated=True`.
- Ödül değerleri ve `max_steps_factor` (varsayılan 4) config'ten gelir.
- `render()` ASCII çıktı verir (ajan `A`).
- `reset(seed)` desteklenir.

### Ajan (`agent.py`)
- `Q = zeros(n_states, 4)`.
- Güncelleme kuralı: `Q[s,a] += α·(r + γ·max(Q[s'])·(1−terminated) − Q[s,a])`. Truncation durumunda bootstrap sıfırlanmaz.
- `act(s, ε)`: ε olasılıkla rastgele aksiyon, değilse `argmax`. Eşitlikte seçim seed'li RNG ile rastgele yapılır.
- `EpsilonSchedule(start, end, decay_fraction, n_episodes)`: `decay = (end/start)^(1/(decay_fraction·n_episodes))`, ε = `max(end, start·decay^ep)`.
- `greedy_path(env)`: ε=0 ile tek rollout; `max_steps` içinde biter.
- `save(path)` / `load(path)`: `.npy`.

### Config (YAML)
```yaml
map: maps/4x4.txt
seed: 42
episodes: 2000            # öneri: 2x2=300, 4x4=2000, 8x8=10000
alpha: 0.1
gamma: 0.99
epsilon: {start: 1.0, end: 0.05, decay_fraction: 0.7}
rewards: {goal: 1.0, step: -0.01, wall: -0.1}
max_steps_factor: 4
snapshot_every: 50        # bu aralıkta trajectory + Q snapshot loglanır
```
Değerler v1 başlangıç tahminidir. İlk deneylerde ayarlanır ve deney günlüğüne yazılır.

### Run çıktısı: `runs/<YYYYmmdd-HHMMSS>_<config-adı>/`
- `config.yaml`: kopya
- `events.jsonl`: her satır bir JSON objesi, her yazımdan sonra flush edilir
  - `{"type":"run_start","config":{...},"map":["S..",...],"height":H,"width":W,"bfs_length":L,"started_at":...}`
  - `{"type":"episode","episode":i,"return":R,"steps":n,"epsilon":e,"success":bool}`: her episode için
  - `{"type":"snapshot","episode":i,"trajectory":[[r,c],...],"q":[[...]]}`: her `snapshot_every`'de, ilk ve son episode'da
  - `{"type":"run_end","greedy_length":k,"bfs_length":L,"optimal":bool,"duration_s":t}`
- `q_table.npy`, `metrics.json` (son metrikler + optimal bayrağı)
- `learning_curve.png` (return, steps, ε; hareketli ortalama), `policy.png` (oklar + greedy yol), `q_heatmap.png` (max-Q)
- Terminale ASCII politika haritası ve özet yazdırılır.

### CLI
- `python -m routeplan.train --config configs/4x4.yaml [--run-dir runs/x]` → run dizinini yazdırır. Çıkış kodu 0 döner; optimal değilse yine 0 döner ama uyarı basar.
- `python -m routeplan.evaluate --run runs/<id>` → Q yüklenir, greedy yol BFS ile karşılaştırılır. Optimalse çıkış kodu 0, değilse 1.

### Dashboard (`dashboard/app.py`, salt-okunur)
- Kenar çubuğunda `runs/` altındaki run seçilir (tek veya çoklu). Otomatik yenileme açılıp kapanabilir (varsayılan 2 sn).
- `read_events` dosyayı offset'ten artımlı okur. Yarım yazılmış son satır atlanır ve bir sonraki okumada yeniden denenir.
- **Metrikler sekmesi:** return/steps/ε/başarı oranı grafikleri, durum (çalışıyor/bitti), BFS ve greedy uzunluğu.
- **Yol oynatma sekmesi:** snapshot seçilir (slider). Grid üzerinde adım adım trajectory gösterilir (adım slider'ı + oynat).
- **Q sekmesi:** seçili snapshot'ın Q-table tablosu (durum × aksiyon), max-Q ısı haritası ve politika okları.
- **Karşılaştır sekmesi:** çoklu seçili run'ların öğrenme eğrileri aynı grafikte (episode ekseni normalize edilebilir).
- Boş durum: `runs/` boşsa "Henüz run yok — `python -m routeplan.train --config ...` ile başlatın" yazar.

## Edge cases
- Haritada S/G eksik ya da birden fazla, satırlar eşit değil, geçersiz karakter var veya S→G yolu yok → `MapError` ile açık mesaj verilir, eğitim başlamaz.
- 2x2'de hiç duvar yok → geçerli harita, BFS uzunluğu 2.
- Duvara/sınıra çarpma → ajan yerinde kalır, −0.1 ödül alır, adım sayılır.
- Ajan `max_steps` içinde hedefe varmazsa → `truncated`, `success=false`, Q bootstrap'ı sıfırlanmaz.
- Eğitim bittiğinde greedy politika döngüye giriyorsa → `greedy_path` `max_steps`'te kesilir, `optimal=false` olur, `evaluate` çıkış kodu 1 verir.
- Q değerleri eşitse → seed'li rastgele tie-break yapılır (aynı seed ile tekrarlanabilir).
- Dashboard eğitim sürerken dosyayı okur → yarım satır atlanır. Run dizininde `events.jsonl` yoksa → run listede "geçersiz" olarak işaretlenir.
- Var olan `--run-dir` verilirse → üzerine yazılmaz, hata verilir.
- Aynı config ve seed ile iki çalıştırma → aynı `q_table.npy` üretilir.

## Implementation steps
Her adımdan sonra: testler çalıştırılır, kod kullanıcıya açıklanır, ilgili ADR/öğrenme notu yazılır, **kullanıcı onayı beklenir**.

1. **İskelet:** `pyproject.toml`, `.gitignore`, README taslağı, `src/routeplan/__init__.py`, `docs/` yapısı + `0000-template.md` ve Decisions tablosundaki kararlar için ADR'ler (0001–0021 ya da konuya göre gruplanmış). Venv kurulup `pip install -e .[dev]` çalıştırılır. Kontrol: `python -c "import routeplan"` ve `pytest` (0 test) çalışıyor.
2. **Haritalar:** `maps.py` + `maps/*.txt` (4x4 ve 8x8'de duvarlar olur, en kısa yol tek düz çizgi olmaz) + `tests/test_maps.py`. Öğrenme notu: `01-mdp.md`.
3. **BFS:** `bfs.py` + `tests/test_bfs.py` (bilinen uzunluklar, ulaşılamaz durum). Not: `05-bfs-baseline.md`.
4. **Env:** `env.py` + `tests/test_env.py` (hareket, duvar, sınır, ödüller, terminated/truncated, `gymnasium.utils.env_checker.check_env`). Not: `04-reward-design.md`.
5. **Ajan:** `agent.py` + `tests/test_agent.py` (tek güncellemenin elle hesaplanan değeri, ε takvimi uç değerleri, tie-break determinizmi). Notlar: `02-q-learning.md`, `03-epsilon-greedy.md`.
6. **Events + eğitim CLI:** `events.py`, `train.py`, `configs/*.yaml` + `tests/test_events.py` (yarım satır), `tests/test_train_e2e.py`.
7. **Çıktılar + evaluate:** `plots.py`, `evaluate.py`. Üç boyutta eğitim yapılır. İlk deney günlüğü yazılır (`docs/experiments/`): ayarlanan hiperparametreler ve gerekçeleri.
8. **Dashboard:** `dashboard/app.py` + `tests/test_dashboard.py` (`streamlit.testing.v1.AppTest`: boş durum ve örnek run ile render, hata yok).
9. **README finali:** kurulum, komutlar, ekran görüntüsü yeri, doküman haritası.

## Verification
- `pytest -q` → tümü geçmeli. Kapsananlar: harita doğrulama, BFS, env dinamiği + `check_env`, Q güncellemesi, ε takvimi, events okuma, e2e eğitim, dashboard AppTest.
- `tests/test_train_e2e.py`: 2x2 ve 4x4 config'leri (gerekirse azaltılmış episode ile) eğitilir. `metrics.json["optimal"] == True` ve `greedy_length == bfs_length` olmalı.
- Uçtan uca elle kontrol:
  ```
  python -m routeplan.train --config configs/2x2.yaml
  python -m routeplan.train --config configs/4x4.yaml
  python -m routeplan.train --config configs/8x8.yaml
  python -m routeplan.evaluate --run runs/<her biri>   # üçü de exit 0
  streamlit run dashboard/app.py                       # 8x8 eğitimi sürerken metrikler canlı artmalı
  ```
- Tekrarlanabilirlik: aynı config ile iki eğitimin `q_table.npy` dosyaları `numpy.array_equal` testinden geçmeli.

## Open questions
- ~~**Git/GitHub public repo**~~ **Kapandı (2026-12-17):**
  - git 2.56 ve gh 2.108 winget ile kuruldu.
  - Repo public olarak oluşturuldu: `hayriakyldz07/rl-route-planning`.
  - Lisans: MIT.
  - Commit yazarı GitHub noreply adresi. Bu sayede gerçek e-posta görünmez.
  - Satır sonları `.gitattributes` ile LF.
  - `.claude/` (grill-me skill'i) kullanıcı tercihiyle repoya dahil edildi.
- **Python 3.14 uyumu:** streamlit/pyarrow tekerlekleri 3.14'te sorun çıkarırsa 3.12 venv'e geçilir ve ADR yazılır.
- **Hiperparametreler:** episode sayıları ve `decay_fraction` ilk deneyde ayarlanacak. Sonuç deney günlüğüne yazılır.
- **Sonraki fazlar (ertelendi):** 16x16+, SARSA karşılaştırması, slip, rastgele haritalar + DQN ile genelleme, çok noktalı rota.
