# Dokumen tugas besar

| Dokumen | Kegunaan |
|---|---|
| [Cara menjalankan Serial, OpenMP, dan MPI](CARA_MENJALANKAN.md) | Kompilasi C++, perintah executable langsung, contoh input kecil, dan ekspor hasil |
| [Dokumentasi seluruh fungsi C++](kode/DOKUMENTASI_SOURCE.md) dan [Word](kode/DOKUMENTASI_SOURCE.docx) | Parameter, keluaran, alur, error, kode asli, dan penjelasan presentasi untuk 13 fungsi dan 3 lambda |
| [Presentasi terbaru](presentasi/README.md) | PPTX 28 slide, screenshot kode asli VS Code, PDF, dan naskah presenter lengkap |
| [LAPORAN_DRAFT.docx](LAPORAN_DRAFT.docx) | Draft Word yang dapat diedit setelah eksperimen lengkap selesai |
| [LAPORAN_DRAFT.md](LAPORAN_DRAFT.md) | Sumber draft laporan Bab I–V dengan tabel dan tautan grafik |
| [PANDUAN_PENGUJIAN.md](PANDUAN_PENGUJIAN.md) | Persiapan, perintah pengujian, struktur log, dan pemeriksaan hash |
| [METODOLOGI.md](METODOLOGI.md) | Variabel, batas timer, cache, pengulangan, dan batas interpretasi |
| [LAPORAN_TEMPLATE.md](LAPORAN_TEMPLATE.md) | Template untuk regenerasi laporan dari hasil terukur |
| [TOP50_TERVERIFIKASI.csv](TOP50_TERVERIFIKASI.csv) | Frekuensi dihitung dari TSV referensi, tersedia setelah finalisasi |
| [report_provenance.json](report_provenance.json) | Hubungan hash laporan, template, generator, dan hasil eksperimen |
| [VERIFIKASI_AKHIR.json](VERIFIKASI_AKHIR.json) | Status audit akhir paket laporan, tersedia setelah finalisasi |
| [SHA256SUMS](SHA256SUMS) | Checksum dokumen, kode, dan manifest bukti |

Bukti eksperimen berada pada [run PG-19](../statistic/runs/2026-11-30-pg19/).
Lihat [status runner](../statistic/runs/2026-11-30-pg19/status.json) sebelum memakai
ringkasan sebagai hasil akhir. Status run harus complete, dan VERIFIKASI_AKHIR.json
harus menunjukkan finalisasi laporan lulus.

Verifikasi dari root repositori:

```bash
sha256sum -c docs/SHA256SUMS
python3 scripts/verify_artifacts.py statistic/runs/2026-11-30-pg19 --dataset Dataset/pg19_all
python3 scripts/audit_report.py statistic/runs/2026-11-30-pg19
```

Identitas administratif (NIM, dosen, semester, format sampul) tetap perlu dilengkapi
anggota. Klaim eksperimen hanya berlaku pada satu host dan matriks yang dicatat;
tidak ada klaim pengujian cluster antarkomputer.
