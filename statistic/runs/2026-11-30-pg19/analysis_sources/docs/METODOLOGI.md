# Metodologi eksperimen

## Tujuan dan pertanyaan penelitian

Penelitian ini mengevaluasi strong scaling word count pada ukuran input tetap untuk
setiap scope. Fokusnya adalah perbandingan implementasi pada satu komputer, bukan
pembuktian skalabilitas jaringan cluster.

- Q1: Berapa speedup dan efisiensi OpenMP dan MPI terhadap serial pada dataset sama?
- Q2: Bagaimana pengaruh scheduling dan chunk terhadap waktu kernel dan ketimpangan worker?
- Q3: Berapa bagian waktu yang digunakan komputasi dan agregasi tiap konfigurasi?
- Q4: Bagaimana waktu dan efisiensi berubah ketika jumlah worker bertambah?

Hipotesis dievaluasi secara terbuka: paralelisasi diharapkan mempercepat kernel;
dynamic diharapkan mengurangi ketimpangan waktu dibanding static; MPI diperkirakan
memiliki biaya agregasi tambahan; speedup diperkirakan sublinear. Biaya agregasi
lebih besar tidak otomatis berarti waktu total lebih lambat. Hipotesis yang tidak
sesuai data dilaporkan sebagai tidak didukung pada scope pengujian tersebut.

## Variabel dan kontrol

| Jenis | Variabel |
|---|---|
| Bebas | Paradigma, jumlah worker 1/2/4/8/16, schedule, chunk |
| Terikat | Waktu kernel, pipeline, wall; speedup; efisiensi; ketimpangan worker |
| Kontrol | Dataset per scope, kontrak tokenisasi, stopwords, flags kompilasi, host, kebijakan binding |
| Gangguan yang dicatat/dibatasi | Memori tersedia, swap, urutan eksperimen, cache OS, proses lain, turbo/thermal |

Semua implementasi memakai fungsi tokenisasi bersama, tipe frekuensi sama, dan
`reserve(200000)` per map. GCC dikompilasi dengan `-O2 -std=c++17`; OpenMP menambah
`-fopenmp`. ASCII eksplisit menggantikan ketergantungan klasifikasi karakter pada
locale C. Perubahan instrumentasi dan baseline ini membuat angka lama tidak boleh
diperlakukan sebagai baseline eksperimen baru.

OpenMP: `OMP_DYNAMIC=FALSE`, `OMP_PROC_BIND=FALSE`; jumlah thread aktual dicatat.
MPI: satu host eksplisit, `--bind-to none`, transport self/vader/tcp dan pml ob1.
Kebijakan tanpa binding dipilih sama-sama memberi penjadwal OS keleluasaan; ini
bukan jaminan pemetaan core identik antarparadigma. `cpu_start` dan `cpu_end` hanya
snapshot, tidak membuktikan tidak terjadi migrasi di antaranya.

## Identitas dataset

Manifest JSONL berisi path relatif, ukuran byte, dan SHA-256 isi setiap file dalam
urutan path. Hash manifest menandai dataset termasuk nama/path dan konten; lokasi
absolut serta timestamp tidak memengaruhinya. Hash file diperiksa ulang setelah
semua percobaan dan dapat diperiksa lagi dengan verifier.

Scope penuh menggunakan seluruh `.txt` rekursif. Scope sampel memilih 512 file
secara terstratifikasi berdasarkan urutan ukuran: satu file per strata dengan seed
20261130, serta memasukkan ukuran minimum dan maksimum. Nama file sampel dicatat
pada manifest; symlink sementara menghindari salinan data tambahan. Sampel tidak
diklaim mewakili seluruh karakteristik linguistik PG-19. Seed adalah kontrol
pemilihan sampel dan urutan konfigurasi, bukan kontrol penjadwal thread.

## Matriks pengujian

Pada kedua scope: Serial 1; OpenMP 1, 2, 4, 8, 16; MPI 1, 2, 4, 8, 16.
Pada sampel ditambah OpenMP 8: static tanpa chunk eksplisit, guided chunk 4,
dynamic chunk 1, dan dynamic chunk 16. Dynamic chunk 4 sudah ada pada matriks utama.

Setiap konfigurasi mendapat satu warmup, kemudian lima pengukuran. Urutan konfigurasi
diacakan dalam setiap blok ulangan memakai seed tetap. Semua konfigurasi dijalankan
satu per satu. Total rencana: 90 eksekusi sampel dan 66 eksekusi penuh, termasuk
26 warmup; 130 pengukuran masuk ringkasan.

## Definisi waktu

| Metrik | Cakupan |
|---|---|
| scan_sec | Penemuan dan pengurutan file; MPI mencakup barrier setelah penemuan |
| compute_sec | Alokasi/reserve map, baca file, tokenisasi, counting, koordinasi akhir compute |
| aggregation_sec | Merge map OpenMP; MPI termasuk reduksi error, gather statistik, serialisasi, pengiriman, deserialisasi, merge |
| kernel_sec | compute_sec + aggregation_sec; metrik utama strong scaling |
| sort_export_sec | Pemeriksaan error hasil dan penulisan tabel frekuensi kanonis, termasuk pengurutan |
| pipeline_sec | scan_sec + kernel_sec + sort_export_sec; waktu pipeline yang terinstrumentasi |
| wall_sec | Waktu proses eksternal, mencakup launcher, startup, pelaporan, teardown/finalize |

Serial tidak memiliki fase agregasi terpisah. Semua reserve map dimasukkan ke fase
compute. Pada OpenMP, pembuatan vektor map dan worker juga masuk compute. Pada MPI,
fase compute rank 0 mencakup barrier akhir agar durasi mencerminkan worker yang
terakhir selesai. Waktu worker lokal berhenti sebelum barrier akhir; OpenMP memakai
`nowait` sebelum snapshot akhir worker. Boundary compute/aggregation dapat bergeser
sedikit akibat penjadwalan dan kedatangan barrier; total kernel lebih dapat
 dibandingkan daripada penjumlahan maksimum fase dari worker yang berbeda.

Timer C++ memakai `steady_clock`, sedangkan wrapper Python memakai `perf_counter`.
MPI_Init tidak masuk pipeline, MPI_Finalize dan destructor tidak masuk kernel/pipeline;
keduanya tercakup wall. Validasi hash Python juga di luar waktu program. Ekspor TSV
menambah kerja validasi yang biasanya tidak diperlukan jika aplikasi hanya menampilkan
Top-10. Waktu pipeline harus diinterpretasikan sebagai pipeline dengan ekspor penuh.


Pada implementasi OpenMP, `clear()` map lokal setelah merge termasuk fase agregasi.
Pada MPI, pelepasan map lokal nonzero terjadi saat objek dibersihkan di akhir proses
dan tercakup waktu wall, bukan kernel rank 0. Karena itu, kernel membandingkan
implementasi yang terinstrumentasi, bukan biaya murni API dengan seluruh pekerjaan
pembersihan yang identik. Waktu wall disediakan sebagai perbandingan latensi proses
yang juga mencakup startup launcher dan teardown. Perbedaan ini perlu diperhitungkan
ketika menginterpretasikan selisih OpenMP dan MPI.

## Cache dan sumber daya

Cache tidak dibersihkan dengan drop_caches. Satu warmup per konfigurasi mengurangi
sebagian efek startup tetapi **tidak menjamin korpus 10,93 GiB seluruhnya berada di
RAM**. Kondisi pengujian disebut cache dikelola OS, bukan cold-cache atau warm-cache
penuh. Ketersediaan memori dan swap direkam sebelum/sesudah setiap proses.

GNU time merekam resource usage. Maximum RSS pada MPI bukan penjumlahan puncak
seluruh rank, sehingga tidak boleh digunakan untuk menyimpulkan total memori MPI.
Tidak ada pengukuran hardware counter, bandwidth DDR, atau rekaman frekuensi/thermal
berkelanjutan. Penyebab keterbatasan scaling tidak boleh dipastikan dari grafik
waktu saja. Aktivitas pengguna dan proses latar dapat menambah variasi.

## Validitas hasil dan integritas

Oracle Python menggunakan regex byte ASCII dan Counter pada fixture yang mencakup
huruf kapital, apostrof, tanda hubung, angka, UTF-8, NUL, EOF tanpa newline, file
kosong, subdirektori, dan ekstensi yang diabaikan. Perbandingan dilakukan terhadap
seluruh TSV, bukan hanya jumlah token atau Top-10.

Dalam benchmark, keluaran serial pertama menjadi referensi per scope. Setiap
keluaran berikutnya di-hash sebelum dihapus untuk menghemat ruang. Semua hash harus
sama, metadata ukuran/jumlah input harus sesuai manifest, dan jumlah worker aktual
harus sesuai permintaan. Referensi penuh disimpan, log dan journal per-run dipertahankan.

SHA-256 kesamaan hasil adalah bukti identitas byte antarkeluaran; bukan bukti bahwa
kontrak tokenisasi tepat untuk semua tujuan NLP. SHA256SUMS mendeteksi perubahan
artefak terhadap manifest yang dipercaya. Manifest ini tidak memiliki tanda tangan
atau timestamp pihak ketiga sehingga bukan bukti keaslian independen.

## Statistik dan interpretasi

Untuk setiap konfigurasi: n, rata-rata, median, standar deviasi sampel (ddof=1),
minimum, maksimum, dan CV waktu. Warmup tidak dimasukkan. Tidak ada pembuangan outlier
setelah melihat data. Median digunakan untuk perhitungan:

`S(p) = median(T_serial) / median(T_p)`

`E(p) = S(p) / p × 100%`

Rasio median dihitung hanya dalam scope sama. Speedup pipeline disajikan terpisah.
Diagram error bar menunjukkan SD waktu kernel, bukan confidence interval speedup.
Ketimpangan worker adalah maksimum/rata-rata waktu worker, byte, dan jumlah file.
Nilai ideal mendekati 1; jumlah byte sama tidak selalu berarti waktu sama.

Amdahl dipakai sebagai kerangka: `S(p)=1/(s+(1-s)/p)` dengan asumsi fraksi serial tetap,
worker homogen, dan overhead diabaikan. Tidak dipasang nilai s arbitrer sebagai
batas terukur. Ringkasan menyediakan fraksi serial efektif Karp–Flatt
`e=(1/S-1/p)/(1-1/p)`; nilai ini menangkap overhead serta ketimpangan dan tidak
boleh disamakan dengan pengukuran bagian serial murni. Lima ulangan pada satu host
mendukung deskripsi lokal, bukan generalisasi inferensial semua sistem.

## Sumber acuan

- [PG-19 resmi](https://github.com/google-deepmind/pg19): asal dan karakter dataset.
- [OpenMP 5.2 omp_set_schedule](https://openmp.org/spec-html/5.2/openmpsu147.html): schedule runtime dan default chunk.
- [Spesifikasi OpenMP 5.2](https://www.openmp.org/wp-content/uploads/OpenMP-API-Specification-5-2.pdf): worksharing dan scheduling.
- [MPI Forum](https://www.mpi-forum.org/docs/): sumber standar MPI; runtime aktual dicatat dari Open MPI yang terpasang.

Referensi daring diperiksa 30 November 2026. Proyek ini tidak mengklaim implementasi
seluruh spesifikasi OpenMP 5.2 atau versi MPI terbaru; hanya fitur yang dipakai kode.
