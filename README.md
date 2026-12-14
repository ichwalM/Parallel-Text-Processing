# Parallel Text Processing — Kelompok 7

Tugas besar Komputasi Paralel, Kelas A3, Teknik Informatika, Fakultas Ilmu Komputer,
Universitas Muslim Indonesia. Proyek membandingkan word count Serial, OpenMP, dan
MPI pada korpus PG-19. Evaluasi MPI yang tersedia dilakukan pada **satu komputer**.

| Anggota | Peran yang tercatat pada dokumentasi awal |
|---|---|
| Ichwal | Arsitektur dan implementasi |
| Ikhsan Qowiyyun | Benchmarking dan pengujian |
| Fachrul Rezky | Analisis performa |
| Fathur Rahmansyah | Dokumentasi dan presentasi |

Peran di atas perlu disesuaikan anggota sebelum laporan dikumpulkan.

## Dokumen utama

- [Dokumentasi setiap fungsi source code](docs/kode/DOKUMENTASI_SOURCE.md), [versi Word](docs/kode/DOKUMENTASI_SOURCE.docx), dan [viewer HTML lokal](docs/kode/index.html)
- [PPTX terbaru: 28 slide](docs/presentasi/Parallel-Text-Processing-Kelompok-7-Pengujian.pptx), [PDF](docs/presentasi/Parallel-Text-Processing-Kelompok-7-Pengujian.pdf), dan [naskah presenter](docs/presentasi/NASKAH_PRESENTER.docx)
- [Draft laporan Bab I–V](docs/LAPORAN_DRAFT.md) dan [versi Word](docs/LAPORAN_DRAFT.docx)
- [Panduan pengujian dan verifikasi hash](docs/PANDUAN_PENGUJIAN.md)
- [Metodologi dan batas interpretasi](docs/METODOLOGI.md)
- [Status eksperimen baru](statistic/runs/2026-11-30-pg19/status.json)
- [Hasil dan grafik eksperimen](statistic/README.md)
- [Arsip sebelum audit](statistic/legacy/STATUS.md)

Dokumentasi dan angka lama dipertahankan dalam `statistic/legacy/`. Angka benchmark
lama ditulis sebagai konstanta dalam generator dan tidak memiliki log mentah di
repositori. Angka tersebut tidak digunakan sebagai bukti eksperimen baru.

## Dataset dan kontrak pemrosesan

Direktori korpus: `Dataset/pg19_all/`. Pemeriksaan awal menemukan **28.752 file**
berjumlah **11.737.206.770 byte** atau sekitar **10,93 GiB**. Identitas konten input
tercantum pada manifest SHA-256 eksperimen; jumlah file saja bukan bukti identitas.

Sumber korpus adalah [PG-19 dari Google DeepMind](https://github.com/google-deepmind/pg19),
dengan salinan yang digunakan proyek berasal dari
[Kaggle](https://www.kaggle.com/datasets/tunguz/the-pg19-language-modeling-benchmark-dataset).
PG-19 berisi buku Project Gutenberg terbitan sebelum 1919; pengujian proyek ini
mengukur word count, bukan kualitas pemodelan bahasa.

Aturan program:

1. Temukan file dengan ekstensi tepat `.txt` secara rekursif dan urutkan path.
2. Token hanya terdiri dari huruf ASCII `A–Z` dan `a–z`; ubah ke huruf kecil.
3. Angka, tanda baca, apostrof, tanda hubung, dan byte non-ASCII menjadi pemisah.
4. Buang token kurang dari tiga huruf dan 125 stopwords pada `src/wordcount.hpp`.
5. Akumulasikan frekuensi menggunakan `uint64_t`.

`valid_words` adalah jumlah token **setelah filter**, dan sama dengan jumlah seluruh
frekuensi dalam tabel hasil. Sebuah file kosong tetap dihitung sebagai file yang
berhasil diproses. Kegagalan pembacaan menyebabkan hasil eksperimen ditolak.

## Implementasi

| Paradigma | Distribusi pekerjaan | Penggabungan hasil |
|---|---|---|
| Serial | Urutan file | Satu map |
| OpenMP | Default dynamic chunk 4; static/guided tersedia untuk eksperimen | Map lokal per thread, merge sekuensial setelah region paralel |
| MPI | Siklik: indeks rank, rank+p, … | Payload teks ke rank 0, diterima dan digabung per rank |

Hanya map thread pertama OpenMP yang dipindahkan dengan `std::move`. Map lain
memerlukan lookup dan akumulasi per entri. Desain ini menghindari mutasi map bersama
pada fase komputasi; dokumentasi tidak mengklaim algoritma lock-free dalam pengertian
jaminan kemajuan formal.

MPI mengasumsikan semua proses melihat daftar file dan isi yang sama. Runner mengunci
host ke localhost. Struktur statistik worker dikumpulkan sebagai byte dengan ABI
homogen; implementasi dan eksperimen ini belum memvalidasi cluster heterogen.

## Kompilasi dan uji fungsi

Prasyarat: Linux, GNU Make, C++17, GCC dengan OpenMP, Open MPI, Python 3, dan GNU time.

```bash
make -j3
make test
```

Dependensi grafik terpisah dari runner: `numpy` dan `matplotlib`.

```bash
python3 -m venv .venv
.venv/bin/pip install numpy matplotlib
```

## Menjalankan executable C++

Kompilasi dari root proyek dengan `make -j3`. Hasilnya adalah tiga executable Linux:
`build/serial`, `build/openmp`, dan `build/mpi_wordcount`.

```bash
# Serial: satu alur
./build/serial Dataset/pg19_all

# OpenMP: 8 thread
./build/openmp Dataset/pg19_all 8 --schedule dynamic --chunk 4

# MPI: 8 proses pada satu komputer
OMPI_MCA_btl=self,vader,tcp mpirun --host localhost:8 --bind-to none --mca pml ob1 -np 8 ./build/mpi_wordcount Dataset/pg19_all
```

Program langsung mencetak metrik JSON di terminal. Tambahkan opsi ekspor jika ingin
menyimpan seluruh frekuensi dan metrik:

```bash
mkdir -p build/hasil-manual
./build/serial Dataset/pg19_all --counts build/hasil-manual/serial.tsv --metrics build/hasil-manual/serial.json
./build/openmp Dataset/pg19_all 8 --schedule dynamic --chunk 4 --counts build/hasil-manual/openmp.tsv --metrics build/hasil-manual/openmp.json
OMPI_MCA_btl=self,vader,tcp mpirun --host localhost:8 --bind-to none --mca pml ob1 -np 8 ./build/mpi_wordcount Dataset/pg19_all --counts build/hasil-manual/mpi.tsv --metrics build/hasil-manual/mpi.json
sha256sum build/hasil-manual/serial.tsv build/hasil-manual/openmp.tsv build/hasil-manual/mpi.tsv
```

`--counts` berisi semua kata yang diurutkan alfabet dalam format
`kata<TAB>frekuensi<LF>`, tanpa header. `--metrics` menyimpan salinan JSON.
Angka `8` setelah direktori pada OpenMP adalah jumlah thread; `-np 8` pada
mpirun adalah jumlah proses MPI. Berkas keluaran pada path yang sama akan ditulis
ulang jika perintah diulangi. Lihat [panduan executable C++](docs/CARA_MENJALANKAN.md)
untuk kompilasi manual dan contoh input kecil.

Wrapper Python tetap tersedia sebagai pilihan otomatis:
`python3 scripts/jalankan.py demo` atau `python3 scripts/jalankan.py --help`.
Program pengolah katanya tetap ketiga executable C++ di atas.

## Benchmark yang dapat direproduksi

Gunakan direktori keluaran baru untuk setiap eksperimen. Runner menolak penimpaan
run yang sudah ada, menguji fungsi terlebih dahulu, dan menjalankan konfigurasi
secara berurutan agar tidak saling berebut sumber daya.

```bash
python3 scripts/benchmark.py --dataset Dataset/pg19_all --output statistic/runs/ulangan-baru --scopes sample full --workers 1,2,4,8,16 --sample-files 512 --repeats 5 --warmups 1
python3 scripts/analyze_results.py statistic/runs/ulangan-baru
python3 scripts/plot_corpus.py statistic/runs/ulangan-baru
python3 scripts/verify_artifacts.py statistic/runs/ulangan-baru --dataset Dataset/pg19_all
```

Panduan terperinci, struktur log, kebijakan cache, dan arti masing-masing hash ada
pada [panduan pengujian](docs/PANDUAN_PENGUJIAN.md). Kesimpulan performa harus mengikuti
hasil baru, termasuk bila MPI lebih cepat pada konfigurasi tertentu atau dynamic
scheduling tidak mengungguli static pada eksperimen yang dilakukan.

## Sumber teknis

- [PG-19: repositori resmi](https://github.com/google-deepmind/pg19)
- [OpenMP 5.2: penentuan runtime schedule](https://openmp.org/spec-html/5.2/openmpsu147.html)
- [OpenMP 5.2: spesifikasi](https://www.openmp.org/wp-content/uploads/OpenMP-API-Specification-5-2.pdf)
- [MPI Forum: dokumen standar](https://www.mpi-forum.org/docs/)

Slide Canva yang tercatat sebelumnya: https://canva.link/hu7d4ab83c0o3jv . Isi slide
belum disinkronkan atau diaudit dalam pekerjaan ini; gunakan kode dan hasil eksperimen
baru sebagai acuan laporan.
