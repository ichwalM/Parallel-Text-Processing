# Panduan menjalankan pengujian dan menghasilkan hash

Jalankan perintah dari root repositori. Pengujian korpus penuh membutuhkan waktu
lebih lama daripada sampel; jangan menjalankan benchmark lain bersamaan. Hasil
pengujian yang berbeda tetap disimpan dalam direktori berbeda.

## 1. Prasyarat dan kompilasi

```bash
sudo apt update
sudo apt install build-essential openmpi-bin libopenmpi-dev python3 python3-venv time
make -j3
make test
```

Perintah apt hanya diperlukan bila paket belum terpasang. Pengujian fungsi tidak
memerlukan dataset PG-19. `make test` memeriksa 13 kombinasi eksekusi terhadap oracle
Python, penolakan direktori kosong, argumen tidak valid, dan kegagalan baca file.

Skrip runner hanya memakai pustaka standar Python dan GNU time. Untuk grafik:

```bash
python3 -m venv .venv
.venv/bin/pip install numpy matplotlib
```

Gunakan `.venv/bin/python` untuk analyzer bila matplotlib dipasang pada venv.

## 2. Dataset

Sediakan `.txt` pada `Dataset/pg19_all/`, atau arahkan `--dataset` ke direktori
alternatif. Penelusuran rekursif mendukung struktur subfolder. Pastikan direktori
benar-benar berisi file; direktori `Dataset/pg19/` pada pemeriksaan awal lokal tidak
berisi `.txt`, sehingga default baru diarahkan ke `pg19_all`.

```bash
python3 - <<'PY'
from pathlib import Path
files = [p for p in Path('Dataset/pg19_all').rglob('*.txt') if p.is_file()]
print('File:', len(files))
print('Byte:', sum(p.stat().st_size for p in files))
PY
```

Jangan menggabungkan folder train/test/validation menggunakan copy dengan nama file
yang bertabrakan tanpa pengecekan; lebih aman menunjuk direktori induk partisi jika
file asli tersedia.

## 3. Pengujian sampel terlebih dahulu

```bash
python3 scripts/benchmark.py --dataset Dataset/pg19_all --output statistic/runs/sampel-baru --scopes sample --workers 1,2,4,8,16 --sample-files 512 --repeats 5 --warmups 1
python3 scripts/analyze_results.py statistic/runs/sampel-baru
python3 scripts/verify_artifacts.py statistic/runs/sampel-baru --dataset Dataset/pg19_all
```

Meskipun scope hanya sampel, runner membuat manifest konten seluruh dataset asal
untuk memastikan pemilihan sampel dapat ditelusuri. Data sampel berupa symlink
sementara dan dibersihkan setelah selesai. Jangan mengubah sumber atau binary
selama runner aktif karena fingerprint diperiksa kembali pada akhir eksperimen.

## 4. Matriks lengkap untuk laporan

```bash
python3 scripts/benchmark.py --dataset Dataset/pg19_all --output statistic/runs/eksperimen-baru --scopes sample full --workers 1,2,4,8,16 --sample-files 512 --seed 20261130 --repeats 5 --warmups 1
python3 scripts/analyze_results.py statistic/runs/eksperimen-baru
python3 scripts/plot_corpus.py statistic/runs/eksperimen-baru
python3 scripts/verify_artifacts.py statistic/runs/eksperimen-baru --dataset Dataset/pg19_all
```

Untuk menyimpan progres di terminal dan berkas:

```bash
set -o pipefail
python3 scripts/benchmark.py --output statistic/runs/eksperimen-lain --scopes sample full --repeats 5 --warmups 1 2>&1 | tee statistic/progres-eksperimen-lain.log
```

Nama output harus baru. Runner sengaja tidak melanjutkan log yang terputus: jika
proses gagal atau dihentikan, status menjadi failed sejauh handler dapat berjalan;
simpan bukti yang ada dan jalankan eksperimen baru. Jangan menyatakan run selesai
hanya karena sebagian pengukuran sudah berhasil. Jika timeout, grup proses
percobaan dihentikan dan runner menolak hasil tersebut.

## 5. Memantau dan membaca hasil

```bash
cat statistic/runs/eksperimen-baru/status.json
cat statistic/runs/eksperimen-baru/validation.json
```

`state=complete` berarti semua konfigurasi, pengulangan, validasi hash keluaran,
fingerprint sumber/binary, dan hash ulang input berhasil. Analyzer menolak run
belum complete secara default. `--allow-partial` hanya untuk inspeksi sementara;
grafik parsial tidak dijadikan hasil akhir laporan.

| Berkas | Isi |
|---|---|
| protocol.json | Parameter, seed, scope, kebijakan timer/cache/binding |
| environment.json | CPU, OS aktual, RAM, compiler/runtime, affinity, governor, wrapper MPI |
| fingerprints.json | SHA-256 sumber, Makefile, skrip eksperimen, tes, dan executable saat diuji |
| functional_tests.log | Hasil pengujian fungsi sebelum benchmark |
| dataset_manifest.jsonl | Daftar seluruh file input, ukuran, SHA-256 konten |
| sample_manifest.jsonl / full_manifest.jsonl | Daftar input yang benar-benar digunakan tiap scope |
| dataset_statistics.json | Statistik ukuran korpus yang dihitung langsung |
| measurements.jsonl | Satu rekaman per eksekusi, termasuk warmup, command, metrik, hash |
| logs/*.stdout.json | JSON keluaran proses |
| logs/*.metrics.json | JSON metrik tersimpan dari program |
| logs/*.stderr.log | Peringatan atau error runtime |
| logs/*.resources.txt | Resource usage GNU time |
| sample_reference_counts.tsv / full_reference_counts.tsv | Seluruh frekuensi referensi serial |
| validation.json | Hash referensi dan metadata validasi per scope |
| summary.csv / summary.json | Statistik antarulangan, speedup, efisiensi, ketimpangan |
| RESULTS.md | Tabel siap dibaca dan identitas hasil |
| *_performance.png / *_breakdown.png | Grafik baru dari log pengukuran |
| dataset_distribution.png / top_words_bar.png | Grafik dari manifest dan TSV referensi |
| source_snapshot/ | Sumber dan binary yang cocok dengan fingerprint saat diarsipkan |
| analysis_sources/ | Salinan generator dan template yang dipakai finalisasi paket laporan |
| SHA256SUMS | Hash seluruh artefak run selain manifest itu sendiri |

## 6. Tiga jenis hash yang perlu dibedakan

**Hash input:** setiap file memiliki SHA-256 pada dataset manifest. Hash manifest
merangkum identitas korpus berdasarkan path, ukuran, dan konten. Manifest diurutkan
secara deterministik dan tidak memuat timestamp filesystem.

**Hash hasil:** TSV kanonis berisi seluruh tabel frekuensi, diurutkan alfabet,
format ASCII `kata<TAB>bilangan_desimal<LF>`, tanpa header. Perbedaan urutan internal
unordered_map tidak memengaruhi hasil. Semua run dalam scope sama harus memiliki
hash sama. Hash sampel dan korpus penuh secara normal berbeda.

```bash
sha256sum statistic/runs/eksperimen-baru/sample_reference_counts.tsv
sha256sum statistic/runs/eksperimen-baru/full_reference_counts.tsv
```

**Hash paket bukti:** `SHA256SUMS` meliputi log dan artefak hasil. Verifikasi cepat:

```bash
(cd statistic/runs/eksperimen-baru && sha256sum -c SHA256SUMS)
sha256sum statistic/runs/eksperimen-baru/SHA256SUMS
```

Verifikasi semantik dan kelengkapan, termasuk hitung ulang konten input:

```bash
python3 scripts/verify_artifacts.py statistic/runs/eksperimen-baru --dataset Dataset/pg19_all
```

Pemeriksaan hash atas manifest hanya berguna bila pembanding manifest dipercaya.
Manifest lokal bukan tanda tangan digital. Tidak ada layanan pengesahan pihak ketiga.
Keluaran tiap run di-hash sebelum dihapus; hanya TSV referensi disimpan agar disk
hemat. Klaim identitas tiap eksekusi ditelusuri melalui journal dan log yang di-hash.

## 7. Bila lingkungan MPI berbeda

Runner ditujukan untuk Open MPI; opsi MCA tidak berlaku untuk MPICH. Periksa:

```bash
command -v mpirun
mpirun --version
mpic++ --showme
```

Lingkungan awal proyek memiliki wrapper lokal yang sudah menambahkan `--mca btl`.
Karena itu runner mengatur transport melalui `OMPI_MCA_btl=self,vader,tcp` dan hanya
menambahkan opsi `--mca pml ob1` pada command. Jangan menambahkan `--mca btl` lagi
bila wrapper Anda sudah memakainya. Host ditulis `localhost:N` agar jumlah slot
sesuai proses. File stderr tetap disimpan, termasuk peringatan komponen opsional.

## 8. Menyiapkan laporan

Ambil angka dari summary dan metadata run yang complete. Gunakan scope sama untuk
menghitung speedup. Jangan menjumlah median tiap fase untuk mengklaim median total,
karena median penjumlahan tidak selalu sama dengan penjumlahan median. Tampilkan SD
antarulangan dan jelaskan bahwa mesin dipakai sebagai desktop, tanpa isolasi total.
Jangan mengklaim hardware bottleneck spesifik tanpa profiling pendukung.

Artefak `statistic/runs/smoke/` adalah pengujian alur pada 20 file sintetis sementara;
label scope full di sana berarti keseluruhan fixture tersebut, bukan PG-19. Hasil
itu tidak dimasukkan ke laporan performa PG-19.

## 9. Mengarsipkan kode dan membangun laporan Word

Untuk menyimpan versi kode yang diuji bersama bukti eksperimen, jalankan setelah
runner membuat fingerprints.json dan sebelum mengubah kode:

```bash
python3 scripts/archive_run_sources.py statistic/runs/eksperimen-baru
```

Salinan pada source_snapshot diperiksa terhadap fingerprint; kode atau binary yang
sudah berubah akan ditolak. Setelah run complete, analyzer selesai, dan verifier
lulus, buat draft laporan (matriks lengkap 5 ulangan dan worker 1,2,4,8,16):

```bash
python3 -m venv build/report-venv
build/report-venv/bin/pip install -r requirements-report.txt
build/report-venv/bin/python scripts/build_report.py statistic/runs/eksperimen-baru
```

Keluaran: docs/LAPORAN_DRAFT.md, docs/LAPORAN_DRAFT.docx, daftar Top-50, dan
report_provenance.json. Template berada di docs/LAPORAN_TEMPLATE.md. Generator
memeriksa paket bukti terlebih dahulu. Berkas laporan lama akan diperbarui ketika
generator dijalankan; salin jika ingin menyimpan versi sebelumnya.

Pemeriksaan tambahan yang digunakan untuk paket laporan:

```bash
python3 tests/test_evidence.py
python3 scripts/audit_report.py statistic/runs/eksperimen-baru
```

Tes integritas memakai fixture paket smoke yang tersimpan di repositori. Auditor
laporan menghitung ulang statistik dari journal, memeriksa angka tabel, dan
membandingkan hash gambar yang ditanam dalam Word dengan grafik aslinya.

## 10. Paket berbagi laporan dan bukti

Setelah seluruh finalisasi dan checksum dokumen lulus, paket lokal dapat dibuat:

```bash
python3 scripts/package_deliverables.py statistic/runs/2026-11-30-pg19
sha256sum -c deliverables/SHA256SUMS
```

ZIP berisi draft Word/Markdown, panduan, kode, manifest input, TSV frekuensi
referensi, grafik, dan log. Dataset mentah tidak dimasukkan; untuk mengulang
benchmark, siapkan kembali PG-19 sesuai panduan dan periksa hash input. ZIP memuat
PACKAGE_CONTENTS.sha256 untuk memeriksa seluruh isi setelah diekstrak:

```bash
sha256sum -c PACKAGE_CONTENTS.sha256
```

Jalankan perintah terakhir dari direktori hasil ekstraksi. Bila laporan atau kode
diedit, perbarui provenance dan manifest terkait sebelum membentuk paket baru.
