# Alur presentasi pengujian — Kelompok 7

Target: ±22–26 menit + demo ±3 menit + diskusi. Slide 26–28 adalah lampiran.

Dibangun dari template asli; warna krem, navy, merah dan identitas UMI dipertahankan. Semua teks, tabel, dan grafik utama dapat diedit di PowerPoint.

## Urutan slide dan catatan presenter

### 01. Parallel Text Processing

Buka dengan pertanyaan: seberapa cepat word count dapat berjalan ketika jumlah worker ditambah? Jelaskan bahwa semua hasil MPI berasal dari satu komputer.

Bukti: `Template asli · implementasi dan hasil eksperimen proyek`.

### 02. Dari kebenaran hasil ke performa

Jelaskan urutan presentasi. Validasi hasil didahulukan agar percepatan hanya dibandingkan pada keluaran yang identik.

Bukti: `docs/METODOLOGI.md · docs/PANDUAN_PENGUJIAN.md`.

### 03. Satu kontrak pemrosesan untuk tiga program

Terangkan bahwa pembagian kerja berbeda, tetapi tokenisasi dan stopwords sama karena memakai wordcount.hpp. Contoh: Hello, HELLO! menghasilkan hello dua kali.

Bukti: `README.md · src/wordcount.hpp`.

### 04. Map lokal, kemudian agregasi akhir

Koreksi uraian template lama: OpenMP merge setelah region paralel, bukan critical per worker. MPI tidak membagi potongan teks dari rank 0: setiap rank menggunakan indeks siklik pada daftar file yang sama.

Bukti: `src/serial.cpp · src/openmp.cpp · src/mpi_wordcount.cpp`.

### 05. Tokenisasi dan filter kata

Aturan bersama: ASCII, lowercase, minimal 3 huruf, dan stopwords.

Bukti: `src/wordcount.hpp · screenshot VS Code · sumber SHA-256 7da4aa7ce23e`.

### 06. Serial: baseline satu alur

Satu worker dan satu map; file diproses berurutan.

Bukti: `src/serial.cpp · screenshot VS Code · sumber SHA-256 c3745f9ad8fd`.

### 07. OpenMP: thread dan map lokal

schedule(runtime) membagi loop; setiap thread menulis ke maps[tid].

Bukti: `src/openmp.cpp · screenshot VS Code · sumber SHA-256 30f7a4b9d163`.

### 08. OpenMP: merge setelah region paralel

Map pertama dipindah; map thread lainnya diakumulasi secara sekuensial.

Bukti: `src/openmp.cpp · screenshot VS Code · sumber SHA-256 30f7a4b9d163`.

### 09. MPI: pembagian file secara siklik

Rank r memproses indeks r, r+p, r+2p; barrier menutup fase compute.

Bukti: `src/mpi_wordcount.cpp · screenshot VS Code · sumber SHA-256 3347b59c8946`.

### 10. MPI: penggabungan hasil di rank 0

Rank lain menyerialisasi map dan mengirim payload; rank 0 menerima dan merge.

Bukti: `src/mpi_wordcount.cpp · screenshot VS Code · sumber SHA-256 3347b59c8946`.

### 11. Dua scope, ukuran input tetap per scope

Sampel terstratifikasi menurut ukuran, seed 20261130, mencakup minimum dan maksimum. Jangan menyatakan sampel mewakili seluruh karakteristik linguistik.

Bukti: `dataset_statistics.json · validation.json · protocol.json`.

### 12. Lingkungan uji dicatat, bukan diasumsikan

CPU hybrid memiliki 20 core dan 28 logical CPU. Worker tidak berarti core fisik yang identik. Mesin dipakai sebagai desktop; cache OS tidak dibersihkan.

Bukti: `environment.json · Makefile · protocol.json`.

### 13. 156 eksekusi, 130 pengukuran dianalisis

Rinci 15 konfigurasi sampel dan 11 penuh. Masing-masing satu warmup dan lima ulangan. Randomisasi urutan dilakukan per blok ulangan. Tidak ada outlier dibuang.

Bukti: `protocol.json · sample_configurations.json · full_configurations.json`.

### 14. Urutan pengujian yang dapat ditelusuri

Sebelum benchmark: build dan uji fungsi; manifest dan fingerprint dibentuk. Runner menolak direktori output yang sudah ada. Sesudah seluruh eksekusi, input dihash ulang dan artefak diverifikasi.

Bukti: `scripts/benchmark.py · scripts/verify_artifacts.py`.

### 15. Hasil identik sebelum waktu dibandingkan

Oracle Python memeriksa seluruh TSV fixture. Benchmark memakai referensi serial per scope. SHA-256 yang sama membuktikan identitas byte keluaran, bukan ketepatan untuk semua kebutuhan NLP. Verifier paket dijalankan lagi saat pembuatan presentasi.

Bukti: `functional_tests.log · validation.json · verify_artifacts.py`.

### 16. Kernel menjadi metrik utama scaling

Kernel membandingkan implementasi yang terinstrumentasi. OpenMP clear map lokal masuk agregasi; pelepasan map nonzero MPI masuk wall. Pipeline memuat ekspor TSV penuh; wall juga memuat launcher dan teardown.

Bukti: `docs/METODOLOGI.md · summary.json`.

### 17. Korpus penuh: 122,37 s → 13,88 s

Ini median kernel, bukan wall. OpenMP 16 dan MPI 16 adalah konfigurasi tercepat masing-masing paradigma di matriks penuh yang diuji. SD bukan confidence interval.

Bukti: `summary.json · scope full`.

### 18. Waktu turun saat jumlah worker bertambah

Sumbu vertikal dalam detik, titik adalah median lima ulangan. Baseline serial 122,37 detik. Rincian SD ada di lampiran.

Bukti: `summary.json · median kernel · full`.

### 19. Speedup meningkat, efisiensi menurun

Garis ideal hanya pembanding linear. Efisiensi OpenMP menurun dari 95,45 persen pada dua thread menjadi 55,11 persen pada 16 thread. Ini deskripsi hasil satu host.

Bukti: `summary.json · speedup dan efficiency_pct · full`.

### 20. Input kecil: lebih banyak worker belum tentu cepat

Pada sampel OpenMP 8 adalah yang tercepat di matriks. OpenMP 16 lebih lambat walau worker dua kali lipat. MPI 16 sedikit lebih cepat dari MPI 8, tetapi SD besar sehingga jangan menyatakan perbedaan ini stabil.

Bukti: `summary.json · scope sample`.

### 21. Dynamic chunk 4 tercepat pada sampel ini

Static memakai tanpa chunk eksplisit walau ID konfigurasi bernama openmp-8-static-4. Selisih dynamic chunk 1, 4, dan 16 kecil; lima ulangan tidak cukup untuk mengklaim terbaik universal.

Bukti: `summary.json · sample_configurations.json · sample`.

### 22. Agregasi makin terlihat pada 16 worker

Persentase agregasi adalah median rasio per eksekusi, bukan rasio dari median fase. OpenMP dan MPI berbeda dalam cakupan cleanup. Jangan menyimpulkan bandwidth memori atau cache sebagai penyebab pasti karena tidak ada hardware profiling.

Bukti: `summary.json · aggregation_pct_median · full; docs/METODOLOGI.md`.

### 23. Demo: jalankan, cocokkan hash, baca metrik

Gunakan sampel 512 file dari manifest, bukan seluruh korpus saat demo singkat. Build dan uji fungsi lebih dulu. Jalankan serial, OpenMP, MPI secara berurutan. Bandingkan hash seluruh TSV; tampilkan kernel, pipeline, wall. Perintah siap salin ada di panduan pendamping.

Bukti: `docs/presentasi/ALUR_PRESENTASI.md · README.md`.

### 24. Kesimpulan mengikuti ukuran input dan bukti

Tutup dengan tiga jawaban: korpus penuh mendapat percepatan; konfigurasi terbaik berubah menurut input; correctness dan provenance tetap perlu. Batasi kesimpulan pada satu host, lima ulangan, cache OS, tanpa profiling hardware.

Bukti: `summary.json · docs/METODOLOGI.md`.

### 25. Diskusi & tanya jawab

Siapkan jawaban: mengapa kernel dan wall berbeda, mengapa MPI bukan cluster, bagaimana hash membuktikan hasil sama, dan mengapa dynamic tidak selalu terbaik.

Bukti: `Kode, journal, dan manifest tersedia di repositori proyek`.

### 26. Angka korpus penuh untuk sesi tanya jawab

Semua nilai waktu adalah median kernel. SD adalah standar deviasi sampel lima ulangan. Worker 1 tersedia di summary.json; tabel ini fokus pada scaling 2 hingga 16.

Bukti: `summary.json · scope full`.

### 27. Kernel, pipeline, dan wall tidak sama

Tabel membandingkan scope penuh dan p=16 dengan baseline serial. Pipeline memuat ekspor seluruh tabel; wall mencakup startup dan teardown. Selisih tidak semata biaya komunikasi API.

Bukti: `summary.json · scope full`.

### 28. Jejak bukti dan bahan pengujian

Gunakan referensi ini untuk menelusuri setiap angka. Hash penuh dan perintah demo ada di dokumen alur. Angka legacy tidak dipakai.

Bukti: `statistic/runs/2026-11-30-pg19/ · docs/METODOLOGI.md`.

## Perintah demo siap salin

Jalankan dari root proyek. Sampel dibuat sebagai symlink dari manifest eksperimen. Gunakan direktori output baru bila menjalankan demo ulang. Tidak perlu menjalankan korpus penuh saat presentasi.

```bash
make -j3
make test
python3 - <<'PYDEMO'
import json
from pathlib import Path
source = Path('Dataset/pg19_all').resolve()
target = Path('build/demo-presentasi/sample')
target.mkdir(parents=True, exist_ok=True)
for line in Path('statistic/runs/2026-11-30-pg19/sample_manifest.jsonl').read_text().splitlines():
    item = json.loads(line)
    rel = Path(item['path'])
    dest = target / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        dest.symlink_to(source / rel)
PYDEMO
./build/serial build/demo-presentasi/sample --counts build/demo-presentasi/serial.tsv --metrics build/demo-presentasi/serial.json
./build/openmp build/demo-presentasi/sample 8 --schedule dynamic --chunk 4 --counts build/demo-presentasi/openmp.tsv --metrics build/demo-presentasi/openmp.json
OMPI_MCA_btl=self,vader,tcp mpirun --host localhost:8 --bind-to none --mca pml ob1 -np 8 ./build/mpi_wordcount build/demo-presentasi/sample --counts build/demo-presentasi/mpi.tsv --metrics build/demo-presentasi/mpi.json
sha256sum build/demo-presentasi/serial.tsv build/demo-presentasi/openmp.tsv build/demo-presentasi/mpi.tsv
```

Hash hasil sampel yang diharapkan (jika input sesuai manifest):
`1bfd761cb9209b7ed5eb42934c76fda95894923892d92c6727ca26e75264567d`

## Membangun ulang presentasi

```bash
build/report-venv/bin/pip install python-pptx
build/report-venv/bin/python scripts/build_presentation.py
```

Pembuatan PPTX tidak menjalankan benchmark baru. Hasil berasal dari run complete 2026-11-30-pg19. Perubahan generator presentasi tidak mengubah paket bukti run tersebut.
