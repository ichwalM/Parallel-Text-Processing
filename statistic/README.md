# Statistik eksperimen

Hasil baru disimpan per eksperimen dalam `runs/`. Setiap run memuat input manifest,
log mentah, hash hasil lengkap, metadata lingkungan, dan status penyelesaian.

- [Run PG-19 30 November 2026](runs/2026-11-30-pg19/)
- [Status run](runs/2026-11-30-pg19/status.json)
- [Ringkasan hasil](runs/2026-11-30-pg19/RESULTS.md) — tersedia setelah analyzer dijalankan.
- [Validasi hash](runs/2026-11-30-pg19/validation.json)
- [Panduan pengujian](../docs/PANDUAN_PENGUJIAN.md)
- [Metodologi](../docs/METODOLOGI.md)

`runs/smoke/` hanya memvalidasi alur pada fixture sintetis dan tidak menjadi bukti
performa PG-19. `legacy/` menyimpan semua artefak sebelum audit. CSV/JSON/PNG historis telah dipindahkan dari root `statistic/` ke `legacy/`. Jangan memakai angka dari generator lama sebagai hasil eksekusi saat ini.

Generator utama sekarang memerlukan lokasi run:

```bash
python3 statistic/generate_statistics.py statistic/runs/2026-11-30-pg19
```

Perintah tersebut memproses journal pengukuran; tidak mengisi angka benchmark dari
konstanta, dan tidak menggantikan perintah benchmark. Seluruh pembuktian integritas
tersedia melalui `scripts/verify_artifacts.py`.

Untuk run yang mencakup korpus penuh, buat ulang distribusi ukuran dan grafik kata
langsung dari manifest serta TSV referensi:

```bash
python3 scripts/plot_corpus.py statistic/runs/2026-11-30-pg19
```

Paket final juga menyimpan source_snapshot (kode/binary eksperimen) dan
analysis_sources (generator/template laporan) untuk menelusuri versi yang digunakan.
