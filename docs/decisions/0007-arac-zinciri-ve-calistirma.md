# 0007 — Araçlar: venv + pyproject, CLI + YAML config, isimlendirme

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-15
- **İlgili SPEC kararları:** #15 Python ortamı, #16 Çalıştırma, #20 İsim

## Bağlam
Deneylerin tekrarlanabilir olması gerekiyor: aynı config ve aynı seed aynı Q-table'ı üretmeli. Ayrıca kurulum, makinede ek bir araç gerektirmemeli.

## Seçenekler
**Ortam yönetimi:**
1. **`venv` + `pyproject.toml` + `pip` (seçildi).** Python ile birlikte gelir. `pip install -e .[dev]` ile paket düzenlenebilir modda kurulur.
2. **uv.** Hızlıdır ama ayrıca kurulması gerekir.
3. **conda.** Ağırdır ve bu proje için gereksizdir.

**Çalıştırma:**
1. **CLI + YAML config (seçildi).** `python -m routeplan.train --config configs/4x4.yaml`. Config run dizinine kopyalanır, böylece her sonuç kendi ayarlarıyla birlikte saklanır.
2. **Jupyter notebook.** Keşif için rahattır ama hücre sırası ve gizli durum yüzünden tekrarlanabilirlik zayıftır.

## Karar
`src/` düzeninde `routeplan` paketi oluşturulur. Dağıtım adı `rl-route-planning`'dir. Bağımlılıklar: numpy, gymnasium, matplotlib, pyyaml, streamlit, pandas. Geliştirme bağımlılığı: pytest.

## Sonuçlar
- `src/` düzeni, testlerin kurulu paketi kullanmasını sağlar ("benim makinemde çalışıyordu" hatalarını azaltır).
- Her run dizini `config.yaml` kopyasını içerir. Bir sonucun hangi ayarlarla üretildiği her zaman bellidir.
- **Python 3.14 riski (kapandı, 2026-12-15):** Python 3.14.0 üzerinde tüm bağımlılıklar hazır tekerleklerle sorunsuz kuruldu (streamlit 1.68.0, pyarrow 26.0.1, gymnasium 1.4.0, numpy 2.5.5, pandas 3.1.2). 3.12'ye geçmeye gerek kalmadı.
