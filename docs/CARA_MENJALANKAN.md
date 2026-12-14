# Menjalankan hasil kompilasi C++ — Serial, OpenMP, dan MPI

Buka terminal di root proyek `Komputasi-Pararel-2026`. Tiga program yang dijalankan adalah executable C++ Linux berikut:

| Source | Hasil kompilasi | Cara menjalankan |
|---|---|---|
| `src/serial.cpp` | `build/serial` | Langsung melalui `./build/serial` |
| `src/openmp.cpp` | `build/openmp` | Langsung melalui `./build/openmp` dengan jumlah thread |
| `src/mpi_wordcount.cpp` | `build/mpi_wordcount` | Melalui `mpirun` dengan jumlah proses |

Dokumentasi seluruh fungsi C++ tersedia dalam [Markdown](kode/DOKUMENTASI_SOURCE.md), [Word](kode/DOKUMENTASI_SOURCE.docx), dan [HTML dengan pencarian](kode/index.html). Dokumentasi membahas empat file src, termasuk fungsi bersama pada `wordcount.hpp`, dengan parameter, keluaran, alur, error, kode asli, dan penjelasan presentasi.

## 1. Kompilasi

Prasyarat: Linux, Make, GCC dengan dukungan C++17/OpenMP, serta Open MPI untuk program MPI. Pada Ubuntu, jika belum tersedia:

```bash
sudo apt update
sudo apt install build-essential openmpi-bin libopenmpi-dev
```

Kompilasi ketiga program menggunakan Makefile proyek:

```bash
make -j3
```

Perintah tersebut membuat tiga executable dalam `build/`. Jika source tidak berubah, Make tidak mengompilasi ulang target yang sudah mutakhir.

Jika ingin melihat perintah compiler secara langsung, ketiganya setara dengan aturan Makefile berikut:

```bash
mkdir -p build
g++ -O2 -std=c++17 -Wall -Wextra -Wpedantic src/serial.cpp -o build/serial
g++ -O2 -std=c++17 -Wall -Wextra -Wpedantic -fopenmp src/openmp.cpp -o build/openmp
mpic++ -O2 -std=c++17 -Wall -Wextra -Wpedantic -DOMPI_SKIP_MPICXX=1 src/mpi_wordcount.cpp -o build/mpi_wordcount
```

Gunakan Makefile untuk pekerjaan sehari-hari agar dependensi header ikut diperiksa.

## 2. Jalankan Serial

```bash
./build/serial Dataset/pg19_all
```

Program memproses file `.txt` secara berurutan dengan satu worker. Direktori input wajib tersedia; program mencari file secara rekursif. Bila direktori tidak ditulis, default Serial adalah `Dataset/pg19_all`.

## 3. Jalankan paralel OpenMP

```bash
./build/openmp Dataset/pg19_all 8 --schedule dynamic --chunk 4
```

- `Dataset/pg19_all`: direktori input.
- `8`: jumlah thread; berupa argumen posisi setelah direktori, bukan `--workers`.
- `--schedule dynamic`: cara membagi iterasi file ke thread.
- `--chunk 4`: empat iterasi file per paket pada dynamic.

Pilihan schedule lain:

```bash
./build/openmp Dataset/pg19_all 4 --schedule static
./build/openmp Dataset/pg19_all 4 --schedule guided --chunk 4
```

Pada static, implementasi menggunakan pembagian static default dan mengabaikan nilai chunk. Untuk menyamakan kebijakan penempatan thread dengan eksperimen, gunakan:

```bash
OMP_DYNAMIC=FALSE OMP_PROC_BIND=FALSE ./build/openmp Dataset/pg19_all 8 --schedule dynamic --chunk 4
```

## 4. Jalankan paralel MPI

```bash
OMPI_MCA_btl=self,vader,tcp mpirun \
  --host localhost:8 --bind-to none --mca pml ob1 \
  -np 8 ./build/mpi_wordcount Dataset/pg19_all
```

- `mpirun`: launcher dari Open MPI.
- `-np 8`: menjalankan delapan proses, masing-masing dengan rank sendiri.
- `--host localhost:8`: seluruh proses berjalan pada satu komputer dengan delapan slot yang dinyatakan.
- `--bind-to none`: menonaktifkan binding proses.
- `OMPI_MCA_btl=self,vader,tcp` dan `--mca pml ob1`: pengaturan runtime yang digunakan proyek. Environment transport dipakai agar tidak menduplikasi opsi `--mca btl` pada wrapper lokal.

Jumlah proses MPI diatur melalui `-np`, bukan argumen posisi setelah direktori. Saat mengubah jumlah proses, ubah juga slot localhost agar konsisten. Opsi ini ditujukan untuk Open MPI; bukan konfigurasi MPICH.

## 5. Apa yang muncul di terminal?

Ketiga executable mencetak objek JSON metrik saat selesai. Field yang perlu dilihat:

| Field | Makna |
|---|---|
| `paradigm` | Serial, OpenMP, atau MPI |
| `actual_workers` | Jumlah worker aktual |
| `files`, `bytes` | Volume input yang berhasil dibaca |
| `valid_words` | Jumlah kemunculan token yang lolos filter |
| `unique_words` | Jumlah kata unik setelah filter |
| `compute_sec` | Baca file, tokenisasi, counting, dan koordinasi compute |
| `aggregation_sec` | Penggabungan hasil; Serial nol |
| `kernel_sec` | Compute + agregasi |
| `pipeline_sec` | Scan + kernel + sort/ekspor sesuai opsi |

Program tidak menampilkan seluruh daftar kata secara otomatis. Gunakan `--counts` untuk menyimpannya. `wall_sec`, speedup, efisiensi, dan hash tidak dihitung oleh empat source C++ ini; metrik tersebut berasal dari runner/analyzer atau perintah eksternal. Pengujian sekali jalan tidak menggantikan benchmark berulang untuk laporan.

## 6. Simpan tabel frekuensi dan metrik

```bash
mkdir -p build/hasil-manual

./build/serial Dataset/pg19_all \
  --counts build/hasil-manual/serial.tsv \
  --metrics build/hasil-manual/serial.json

./build/openmp Dataset/pg19_all 8 --schedule dynamic --chunk 4 \
  --counts build/hasil-manual/openmp.tsv \
  --metrics build/hasil-manual/openmp.json

OMPI_MCA_btl=self,vader,tcp mpirun \
  --host localhost:8 --bind-to none --mca pml ob1 \
  -np 8 ./build/mpi_wordcount Dataset/pg19_all \
  --counts build/hasil-manual/mpi.tsv \
  --metrics build/hasil-manual/mpi.json
```

Folder induk output harus dibuat terlebih dahulu. `--counts` menyimpan seluruh pasangan kata dan frekuensi dalam TSV terurut alfabet tanpa header, sedangkan `--metrics` menyimpan salinan JSON yang juga tercetak di terminal. Jika opsi ekspor tidak diberikan, penulisan file tersebut dilewati.

Untuk memeriksa identitas seluruh tabel hasil:

```bash
sha256sum build/hasil-manual/serial.tsv build/hasil-manual/openmp.tsv build/hasil-manual/mpi.tsv
```

Ketiga hash harus sama jika input dan seluruh pemrosesan berhasil. Ini bukan pemeriksaan hanya jumlah kata atau Top-10. Menjalankan ulang dengan path output yang sama menimpa file sebelumnya; gunakan folder hasil baru jika ingin menyimpan percobaan terpisah.

## 7. Coba executable langsung pada input kecil

PG-19 tidak disertakan sebagai dataset mentah di GitHub. Untuk mencoba alur tanpa dataset besar, buat satu file teks:

```bash
mkdir -p build/input-kecil
printf 'Hello HELLO apple banana cats THE a 123\n' > build/input-kecil/contoh.txt

./build/serial build/input-kecil --counts build/hasil-serial-kecil.tsv
./build/openmp build/input-kecil 4 --counts build/hasil-openmp-kecil.tsv
OMPI_MCA_btl=self,vader,tcp mpirun --host localhost:4 --bind-to none --mca pml ob1 -np 4 ./build/mpi_wordcount build/input-kecil --counts build/hasil-mpi-kecil.tsv

cat build/hasil-serial-kecil.tsv
sha256sum build/hasil-serial-kecil.tsv build/hasil-openmp-kecil.tsv build/hasil-mpi-kecil.tsv
```

Jika folder `build/input-kecil` hanya berisi file contoh tersebut, hasilnya adalah:

```text
apple	1
banana	1
cats	1
hello	2
```

Kolom dipisahkan oleh karakter TAB. `the` dibuang sebagai stopword; `a` terlalu pendek; angka menjadi pemisah. Input kecil berguna untuk memeriksa fungsi program, bukan menyimpulkan performa paralel.

## 8. Pengujian fungsi dan benchmark

```bash
make test
```

Tes membandingkan seluruh frekuensi dengan oracle Python untuk kasus uji proyek. Aplikasi word count yang dijalankannya tetap executable C++.

Untuk benchmark satu warmup dan lima ulangan sesuai metodologi, gunakan [panduan pengujian](PANDUAN_PENGUJIAN.md) dan `scripts/benchmark.py`. Script benchmark adalah pengatur eksperimen di luar executable C++.

## 9. Wrapper otomatis opsional

Script `scripts/jalankan.py` tetap tersedia jika ingin kompilasi otomatis, folder hasil unik, ringkasan waktu, serta perbandingan hash sekaligus:

```bash
python3 scripts/jalankan.py demo
python3 scripts/jalankan.py semua --dataset Dataset/pg19_all --workers 8
python3 scripts/jalankan.py --help
```

Pada wrapper, jumlah worker memakai `--workers`. Pada executable OpenMP langsung, jumlah thread memakai argumen posisi. Output wrapper tersimpan di folder unik `build/hasil-jalankan/`, atau folder baru yang dipilih melalui `--output`.
