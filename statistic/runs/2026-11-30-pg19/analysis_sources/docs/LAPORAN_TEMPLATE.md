# DRAFT LAPORAN TUGAS BESAR KOMPUTASI PARALEL

## Analisis Perbandingan Word Count Skala Besar Menggunakan Serial, OpenMP, dan MPI pada Korpus PG-19

Kelompok 7 — Kelas A3  
Program Studi Teknik Informatika, Fakultas Ilmu Komputer  
Universitas Muslim Indonesia  
Tanggal eksperimen: 30 November 2026

| Anggota | NIM |
|---|---|
| Ichwal | Belum diberikan |
| Ikhsan Qowiyyun | Belum diberikan |
| Fachrul Rezky | Belum diberikan |
| Fathur Rahmansyah | Belum diberikan |

Nama dosen, NIM, semester, dan ketentuan sampul perlu dilengkapi anggota berdasarkan
pedoman mata kuliah. Dokumen ini adalah draft ilmiah yang dapat diedit; belum
menyatakan persetujuan dosen atau pengesahan institusi.

## Abstrak

{{ABSTRACT}}

Kata kunci: komputasi paralel, word count, OpenMP, MPI, strong scaling, SHA-256, PG-19.

## Daftar isi

1. Bab I Pendahuluan
2. Bab II Landasan Teori
3. Bab III Metodologi dan Perancangan
4. Bab IV Hasil dan Pembahasan
5. Bab V Penutup
6. Daftar Pustaka
7. Lampiran Reproduksibilitas dan Integritas

# BAB I — PENDAHULUAN

## 1.1 Latar belakang

Penghitungan frekuensi kata merupakan operasi dasar analisis teks. Ketika kumpulan
teks terdiri dari puluhan ribu dokumen dan berukuran gigabyte, pembacaan file,
normalisasi token, pencarian kata dalam tabel hash, dan penggabungan hasil menjadi
pekerjaan komputasi yang cukup besar. Pemrosesan sekuensial mudah dipahami, tetapi
hanya mengeksekusi satu alur counting pada satu waktu.

Komputer multicore memungkinkan dokumen yang berbeda diproses secara bersamaan.
Karena counting tiap file tidak bergantung pada hasil file lain, beban ini cocok
untuk dekomposisi data. Kesulitannya berpindah ke pembagian pekerjaan dan
penggabungan kosakata. Ukuran file yang tidak seragam dapat menimbulkan perbedaan
waktu penyelesaian worker. Di sisi lain, lebih banyak worker juga menghasilkan
lebih banyak map lokal yang harus digabungkan.

Penelitian ini mengimplementasikan tiga pendekatan untuk masalah yang sama:
Serial sebagai baseline, OpenMP untuk memori bersama, dan MPI untuk proses dengan
ruang alamat terpisah. Tujuan evaluasi adalah memahami manfaat serta biaya masing-
masing implementasi pada satu komputer. MPI diuji sebagai pemrograman pertukaran
pesan pada satu host, sehingga hasilnya tidak dipakai untuk menyimpulkan kinerja
jaringan atau cluster antarkomputer.

PG-19 dipilih karena menyediakan kumpulan buku panjang dari Project Gutenberg yang
terbit sebelum 1919, sesuai deskripsi sumber resminya [1]. Penggunaan PG-19 pada
penelitian ini terbatas pada counting token; tidak ada pelatihan model bahasa,
pengukuran perplexity, atau evaluasi semantik.

## 1.2 Rumusan masalah

1. Seberapa besar percepatan dan efisiensi OpenMP serta MPI terhadap Serial pada input yang sama?
2. Bagaimana pengaruh scheduling dan ukuran chunk terhadap waktu serta keseimbangan kerja OpenMP?
3. Berapa proporsi biaya agregasi terhadap kernel untuk masing-masing implementasi paralel?
4. Bagaimana peningkatan jumlah worker memengaruhi waktu eksekusi dan efisiensi?

## 1.3 Tujuan penelitian

Penelitian bertujuan menghasilkan implementasi yang konsisten secara fungsional,
mengukur strong scaling dengan pengulangan, memisahkan waktu komputasi dan agregasi,
serta menyediakan artefak pengujian yang dapat ditelusuri. Validasi memakai seluruh
tabel kata–frekuensi, sehingga tidak bergantung pada kesamaan beberapa kata teratas.

## 1.4 Batasan penelitian

Eksperimen menggunakan satu komputer Linux, satu korpus penuh, dan satu sampel
teridentifikasi. Jumlah worker dibatasi 1, 2, 4, 8, dan 16. Tokenisasi hanya
mengenali huruf ASCII. Filter panjang minimum tiga huruf serta 125 stopwords
merupakan keputusan preprocessing proyek, bukan definisi universal kata bahasa
Inggris. Seluruh direktori korpus diperlakukan sebagai satu input; tidak dilakukan
perbandingan pembelajaran antara partisi train, test, dan validation.

Penelitian tidak mengukur bandwidth RAM, cache miss, daya, suhu, maupun utilisasi
core secara berkelanjutan. Karena itu, pembahasan sebab keterbatasan scaling
berfokus pada bukti waktu dan struktur algoritma; penjelasan hardware yang belum
diukur dinyatakan sebagai kemungkinan untuk penelitian lanjutan.

## 1.5 Manfaat penelitian

Proyek menyediakan contoh dekomposisi data pada dokumen teks, pembandingan dua model
pemrograman paralel, dan penerapan pengujian yang dapat diulang. Manifest input,
log mentah, serta hash keluaran memungkinkan pembaca memeriksa hubungan antara
input, program yang diuji, dan angka yang disajikan dalam laporan.

# BAB II — LANDASAN TEORI

## 2.1 Word count dan preprocessing

Word count memetakan setiap token valid ke bilangan kemunculannya. Dalam proyek ini,
fungsi pemrosesan membaca isi file ke buffer, mengubah huruf kapital ASCII menjadi
huruf kecil, memecah token pada karakter lain, kemudian menerapkan filter. Angka
`valid_words` adalah jumlah kemunculan setelah filter; `unique_words` adalah jumlah
kunci berbeda dalam map. Keduanya memiliki makna yang berbeda.

Penggunaan tabel hash memberi operasi akses rata-rata konstan, tetapi tidak
menjamin biaya setiap operasi sama. Panjang token, alokasi node, rehashing, dan
lokalitas memori dapat memengaruhi waktu. Karena itu, kesamaan jumlah byte antarworker
hanya pendekatan terhadap kesamaan beban, bukan pengukuran sempurna biaya komputasi.

## 2.2 Dekomposisi data dan agregasi

Dokumen diperlakukan sebagai unit pekerjaan. Setiap worker melakukan tahap map
berupa tokenisasi dan counting pada map lokal. Tahap reduce menjumlahkan nilai
untuk kata yang sama. Istilah pola map/reduce di sini menjelaskan organisasi kerja;
implementasi tidak memakai framework Hadoop maupun layanan MapReduce eksternal.

Untuk N byte input dan total M entri pada seluruh map lokal, counting memiliki biaya
pemindaian O(N) di luar variasi biaya hashing, sedangkan merge menelusuri O(M) entri
rata-rata. Ekspor kanonis mengurutkan V kata unik dengan biaya O(V log V). Kosakata
lokal dapat tumpang tindih, sehingga M tidak selalu sama dengan V dan dapat membesar
ketika worker ditambah.

## 2.3 OpenMP

OpenMP mendukung worksharing pada kumpulan thread di ruang alamat bersama.
Penjadwalan static membagikan iterasi berdasarkan kebijakan statis; dynamic meminta
chunk berikutnya ketika thread menyelesaikan pekerjaan; guided menggunakan chunk
yang berubah selama pembagian kerja. Proyek menggunakan `schedule(runtime)` dan
mengatur jenis schedule melalui `omp_set_schedule` [2][3].

Setiap thread memiliki map, buffer, dan penghitung lokal sendiri. Map global baru
dibentuk setelah region paralel selesai. Dengan cara ini, fase counting tidak
memerlukan penguncian untuk menulis map bersama. Penggabungan tetap sekuensial:
`std::move` hanya memindahkan map pertama, sedangkan entri dari map lain dijumlahkan
satu per satu. Hal ini perlu dibedakan dari penggabungan seluruh map dengan biaya
konstan atau jaminan algoritma lock-free formal.

## 2.4 MPI

MPI menyediakan komunikasi antarproses; dokumentasi standarnya diterbitkan oleh
MPI Forum [4]. Implementasi ini menggunakan satu ruang alamat lokal per rank.
Setelah setiap rank menemukan daftar file yang sama, rank r mengerjakan indeks
r, r+p, r+2p, dan seterusnya. Rank 0 juga menghitung file, kemudian menjadi penerima
hasil rank lain.

Map lokal rank nonzero diserialisasi menjadi teks dan dikirim ke rank 0. Rank 0
menerima berdasarkan urutan rank dan menjumlahkan frekuensi. Penerimaan terpusat
mempermudah validasi tetapi menambah tahap yang tidak dibagi ke seluruh worker.
Pengujian satu host mencakup biaya komunikasi lokal; tidak mengukur latensi jaringan
antarkomputer. Open MPI adalah runtime yang dipakai, sedangkan MPI adalah model/API.

## 2.5 Speedup, efisiensi, dan strong scaling

Untuk ukuran input tetap, speedup dihitung sebagai S(p)=Tserial/Tp. Efisiensi
dihitung sebagai E(p)=S(p)/p×100%. Penelitian menggunakan rasio median waktu kernel
hasil lima pengulangan. Baseline serial dihitung ulang pada scope yang sama;
baseline sampel tidak digunakan untuk konfigurasi korpus penuh.

Efisiensi adalah metrik relatif terhadap worker yang diminta, bukan persentase CPU
usage yang diukur sistem operasi. Pada CPU hybrid, worker juga tidak dapat dianggap
memiliki kemampuan identik tanpa pengaturan dan pengukuran penempatan core.

## 2.6 Amdahl dan fraksi serial efektif

Kerangka Amdahl menjelaskan keterbatasan percepatan akibat pekerjaan sekuensial dan
ketidakteraturan beban [5]. Bentuk ideal yang digunakan sebagai acuan adalah
S(p)=1/(s+(1−s)/p), dengan s fraksi serial tetap. Model tersebut tidak dengan sendirinya
membuktikan bahwa penurunan efisiensi berasal dari bottleneck hardware tertentu.

Metrik Karp–Flatt e=(1/S−1/p)/(1−1/p) membantu mengamati fraksi serial efektif [6].
Nilainya juga dipengaruhi overhead dan ketidakseimbangan beban. Oleh karena itu,
penelitian tidak menetapkan persentase serial murni dari rasio agregasi paralel
terhadap baseline serial, dan tidak menggunakan dua nilai fraksi serial berbeda
untuk menyatakan satu batas teoretis yang sama.

## 2.7 Hash dan reproduksibilitas

SHA-256 digunakan untuk membandingkan identitas byte input dan output. Tabel hasil
diekspor secara kanonis dengan urutan kata leksikografis, frekuensi desimal, pemisah
tab, dan newline LF. Informasi waktu serta jumlah worker tidak dimasukkan ke TSV.
Akibatnya, perubahan urutan internal tabel hash tidak mengubah identitas keluaran.

Kesamaan hash menunjukkan keluaran antarpercobaan identik dengan kemungkinan
kolisi kriptografis yang diabaikan untuk validasi ini. Kesamaan tersebut tidak
membuktikan aturan preprocessing sesuai untuk semua analisis bahasa. Kebenaran
fungsi juga diperiksa dengan oracle independen pada fixture yang hasilnya dapat
dihitung secara langsung. Manifest hash lokal merupakan alat pemeriksaan integritas,
bukan tanda tangan digital dari pihak ketiga.

# BAB III — METODOLOGI DAN PERANCANGAN

## 3.1 Rancangan eksperimen

Penelitian menerapkan eksperimen komparatif pada satu host. Variabel bebas adalah
paradigma, jumlah worker, serta schedule dan chunk pada eksperimen tambahan OpenMP.
Variabel terikat meliputi waktu kernel, pipeline, wall, proporsi agregasi, speedup,
efisiensi, dan ketimpangan beban. Dataset, fungsi tokenisasi, stopwords, tipe data,
serta optimasi kompilasi dikontrol agar perbandingan memiliki kontrak kerja sama.

Hipotesis awal dievaluasi dengan batas berikut:

- H1: paralelisasi dapat mempercepat counting dan mempertahankan seluruh frekuensi.
- H2: dynamic scheduling diharapkan menyeimbangkan beban; evaluasi mencakup static/dynamic pada OpenMP serta perbandingan deskriptif OpenMP dynamic dan MPI siklik.
- H3: MPI memiliki biaya agregasi tambahan; dugaan OpenMP selalu lebih cepat diuji terpisah terhadap waktu kernel.
- H4: penambahan worker memberikan speedup sublinear dan dapat mengurangi efisiensi.

Hasil yang bertentangan dengan dugaan tetap dilaporkan. Lima pengulangan dipakai
untuk mendeskripsikan variasi lokal, bukan untuk menyatakan semua perbedaan sebagai
signifikan secara statistik.

## 3.2 Perangkat dan perangkat lunak

{{ENVIRONMENT}}

Metadata mesin ditangkap saat eksperimen, bukan disalin dari spesifikasi README
lama. Semua program menggunakan GCC C++17 dengan optimasi O2. OpenMP menambahkan
flag `-fopenmp`. CPU affinity host, governor yang dapat dibaca, command compiler,
runtime MPI, dan hash wrapper lokal disimpan dalam environment.json.

## 3.3 Dataset dan pemilihan sampel

{{DATASET}}

Manifest input menyimpan path relatif, ukuran, dan hash isi. Sampel memilih satu
file per strata pada urutan ukuran dengan seed 20261130, serta menyertakan kedua
nilai ekstrem. Teknik ini menjaga rentang ukuran, tetapi tidak mengklaim sampel
acak sederhana atas karakter linguistik. Symlink dipakai selama pengujian sampel;
seluruh referensi kontennya menunjuk file dalam manifest korpus asal.

![Distribusi ukuran korpus](../statistic/runs/2026-11-30-pg19/dataset_distribution.png)

Gambar 3.1. Distribusi dan CDF ukuran file berdasarkan manifest input eksperimen.

## 3.4 Implementasi dan instrumentasi

Ketiga program menggunakan `src/wordcount.hpp` agar kontrak tokenisasi tidak menyimpang
antarversi. File gagal dibaca menyebabkan eksperimen ditolak; file kosong tetap
dihitung sebagai file berhasil dengan nol token. Setiap map diberi reserve awal
200.000 entri dalam fase compute, termasuk baseline Serial.

OpenMP menyimpan statistik per worker dan memisahkan waktu counting dari merge.
MPI menunggu semua rank menyelesaikan counting sebelum memasuki fase agregasi.
Reduksi error dan pengumpulan statistik MPI dimasukkan ke agregasi, sehingga
komunikasi tersebut tidak diberi label compute murni. Payload besar dipecah menjadi
pesan berukuran maksimal 64 MiB agar ukuran byte tidak langsung dipersempit menjadi
count int yang melampaui kapasitas.

Ekspor TSV dilakukan setelah kernel. Program memeriksa bahwa jumlah seluruh nilai
map sama dengan total token valid. Perhitungan Top-50 laporan dilakukan dari TSV
referensi yang benar-benar dihasilkan, bukan konstanta pada skrip pembuat grafik.

## 3.5 Prosedur pengujian

1. Kompilasi seluruh program dan jalankan pengujian fungsi dengan oracle Python.
2. Rekam lingkungan dan fingerprint SHA-256 sumber, skrip eksperimen, tes, dan binary.
3. Hitung manifest SHA-256 seluruh input serta tentukan sampel terstratifikasi.
4. Jalankan satu warmup untuk setiap konfigurasi.
5. Jalankan lima blok ulangan; acak urutan konfigurasi di setiap blok menggunakan seed tetap.
6. Simpan command, stdout, stderr, metrik, resource usage, dan SHA-256 keluaran setiap run.
7. Tolak hasil jika worker aktual, jumlah file, ukuran input, atau hash hasil berbeda.
8. Periksa kembali fingerprint program dan SHA-256 seluruh konten input setelah eksperimen.
9. Hitung ringkasan dari log, hasilkan grafik, lalu verifikasi kelengkapan serta checksum artefak.

Semua proses benchmark dijalankan berurutan. Tidak dilakukan drop_caches. Satu warmup
mengurangi sebagian efek awal, tetapi tidak menjamin korpus penuh berada seluruhnya
di RAM. Kebijakan cache disebut dikelola OS. Aktivitas latar, turbo, dan suhu tidak
diisolasi sepenuhnya; keterbatasan ini berlaku bagi interpretasi hasil.

## 3.6 Definisi metrik dan batas waktu

| Metrik | Cakupan |
|---|---|
| scan_sec | Penemuan dan pengurutan file; sinkronisasi setelah scan pada MPI |
| compute_sec | Setup map lokal, pembacaan, tokenisasi, counting, dan koordinasi akhir compute |
| aggregation_sec | Merge OpenMP atau reduksi/gather/serialisasi/komunikasi/merge MPI |
| kernel_sec | compute + aggregation, sebagai metrik utama |
| sort_export_sec | Validasi error dan ekspor seluruh frekuensi terurut |
| pipeline_sec | Scan sampai ekspor selesai |
| wall_sec | Waktu eksternal termasuk launcher, pelaporan, dan teardown proses |

Waktu worker berhenti sebelum barrier akhir. Rasio maksimum/rata-rata waktu worker
menjadi indikator ketimpangan penyelesaian. Rasio byte dan jumlah file disajikan
sebagai indikator distribusi data. SD dihitung sebagai standar deviasi sampel
antarulangan. Diagram error bar waktu tidak diperlakukan sebagai interval keyakinan
speedup. Proporsi agregasi dihitung per run lalu diringkas dengan median.


Pada implementasi OpenMP, `clear()` map lokal setelah merge termasuk fase agregasi.
Pada MPI, pelepasan map lokal nonzero terjadi saat objek dibersihkan di akhir proses
dan tercakup waktu wall, bukan kernel rank 0. Karena itu, kernel membandingkan
implementasi yang terinstrumentasi, bukan biaya murni API dengan seluruh pekerjaan
pembersihan yang identik. Waktu wall disediakan sebagai perbandingan latensi proses
yang juga mencakup startup launcher dan teardown. Perbedaan ini perlu diperhitungkan
ketika menginterpretasikan selisih OpenMP dan MPI.

# BAB IV — HASIL DAN PEMBAHASAN

## 4.1 Validasi fungsional dan identitas keluaran

{{VALIDATION}}

Fixture independen mencakup huruf kapital, kata yang diulang, stopwords, apostrof,
tanda hubung, angka, byte UTF-8, NUL, EOF tanpa newline, file kosong, subdirektori,
dan ekstensi yang diabaikan. Oracle memakai regex byte serta Counter Python,
sedangkan implementasi memakai pemindaian karakter dan unordered_map C++. Seluruh
pasangan kata–frekuensi dibandingkan, bukan hanya total dan Top-10.

## 4.2 Kinerja korpus penuh

{{FULL_RESULTS}}

![Grafik performa korpus penuh](../statistic/runs/2026-11-30-pg19/full_performance_report.png)

Gambar 4.1. Speedup, efisiensi, dan median waktu kernel dengan SD antarulangan.

![Dekomposisi korpus penuh](../statistic/runs/2026-11-30-pg19/full_breakdown_report.png)

Gambar 4.2. Rata-rata waktu compute dan agregasi korpus penuh. Penjumlahan rata-rata
fase digunakan pada stacked bar; tabel memakai median total yang dihitung langsung.

## 4.3 Kinerja sampel dan scheduling

{{SAMPLE_RESULTS}}

![Grafik performa sampel](../statistic/runs/2026-11-30-pg19/sample_performance_report.png)

Gambar 4.3. Strong scaling pada sampel teridentifikasi; baseline hanya berasal dari
sampel yang sama, bukan baseline korpus penuh.

{{SCHEDULING}}

## 4.4 Biaya agregasi, skalabilitas, dan evaluasi hipotesis

{{DISCUSSION}}

Agregasi OpenMP menelusuri entri map thread lain secara sekuensial. Pada MPI,
serialisasi dan penerimaan terpusat menambah pekerjaan yang tidak tersedia pada
Serial. Semakin banyak map lokal, semakin besar kemungkinan kata yang sama hadir
pada beberapa map dan harus digabungkan kembali. Struktur kode mendukung adanya
biaya tersebut, sedangkan besarnya ditunjukkan oleh hasil instrumentasi.

Hasil waktu tidak cukup untuk memastikan bahwa bandwidth DDR, cache miss, atau
penempatan pada E-Core menjadi penyebab dominan. Snapshot CPU worker hanya
menunjukkan posisi awal dan akhir. Pengukuran hardware counter dan tracing
penempatan diperlukan untuk menguji dugaan tersebut secara langsung.

## 4.5 Frekuensi kata dan interpretasi preprocessing

{{TOP_WORDS}}

![Frekuensi Top-15](../statistic/runs/2026-11-30-pg19/top_words_bar.png)

Gambar 4.4. Frekuensi token valid dari tabel hasil referensi terverifikasi.

Daftar di atas menggambarkan token yang bertahan setelah filter proyek. Kata umum
yang dibuang tidak muncul dalam ranking. Pemisahan ASCII dapat memecah kata
beraksen atau kontraksi, sehingga hasil tidak boleh disebut representasi semantik
sempurna seluruh buku. Analisis bahasa yang lebih luas memerlukan tokenizer Unicode
dan evaluasi stopword yang sesuai, diikuti benchmark ulang karena beban kerjanya berubah.

## 4.6 Ancaman terhadap validitas

Validitas internal dibatasi aktivitas desktop dan cache yang tidak direset. Runner
mengacak konfigurasi per blok dan merekam kondisi memori untuk membantu membaca
variasi, tetapi tidak menghilangkan seluruh faktor gangguan. Penggunaan satu mesin
dan lima ulangan membatasi generalisasi terhadap hardware lain.

Validitas konstruk bergantung pada definisi token valid dan pilihan metrik utama.
Kernel memasukkan I/O pembacaan file serta agregasi, tetapi tidak memasukkan scan,
ekspor kanonis, startup launcher, dan teardown. Karena itu, speedup kernel tidak
boleh disamakan dengan percepatan seluruh pengalaman pengguna. Waktu pipeline dan
wall disediakan sebagai pemeriksaan pelengkap.

Validitas eksternal dibatasi satu korpus dan satu sampel berdasarkan strata ukuran.
Performa MPI pada satu host tidak membuktikan manfaat antarnode. Statistik memori
GNU time pada MPI tidak memberikan jumlah puncak serentak seluruh rank. Tidak ada
klaim konsumsi RAM total antarparadigma yang dibuat dari metrik tersebut.

Kesamaan hash antarkeluaran diperiksa pada semua run, sedangkan oracle independen
diterapkan pada fixture kecil. Dengan demikian, validasi korpus penuh memastikan
konsistensi implementasi terhadap serial; tidak ada oracle linguistik independen
atas semua kata dalam korpus penuh.

# BAB V — PENUTUP

## 5.1 Kesimpulan

{{CONCLUSIONS}}

## 5.2 Saran pengembangan

Pengembangan berikutnya dapat membandingkan struktur hash yang lebih rapat,
serialisasi biner, dan strategi merge paralel. Perubahan tersebut perlu diukur satu
per satu dengan kontrak hasil yang sama. Evaluasi profiling dapat menambahkan
hardware counter, utilisasi worker, konsumsi memori seluruh proses, serta pengaruh
binding core. Pengujian cluster memerlukan persiapan filesystem yang konsisten,
validasi ABI atau serialisasi statistik portabel, serta variasi jumlah node dan jaringan.

Penambahan worker hingga 20 atau 28 dapat memperluas kurva strong scaling pada
mesin ini. Konfigurasi tercepat pada rentang 1–16 tidak otomatis menjadi optimum
global. Tokenisasi Unicode merupakan pengembangan fungsional yang memerlukan
baseline dan manifest hasil baru karena mengubah definisi token.

# DAFTAR PUSTAKA

[1] Google DeepMind. PG-19 Language Modelling Benchmark. Repositori dataset resmi.
https://github.com/google-deepmind/pg19 . Diakses 30 November 2026.

[2] OpenMP Architecture Review Board. OpenMP API Specification 5.2: omp_set_schedule.
https://openmp.org/spec-html/5.2/openmpsu147.html . Diakses 30 November 2026.

[3] OpenMP Architecture Review Board. OpenMP Application Programming Interface,
Version 5.2, November 2021.
https://www.openmp.org/wp-content/uploads/OpenMP-API-Specification-5-2.pdf .

[4] MPI Forum. MPI Documents, sumber dokumen standar MPI.
https://www.mpi-forum.org/docs/ . Diakses 30 November 2026. Versi runtime eksperimen
mengikuti environment.json, bukan diasumsikan sama dengan standar terbaru.

[5] Amdahl, G. M. (1967). Validity of the single processor approach to achieving
large scale computing capabilities. AFIPS Spring Joint Computer Conference,
483–485. https://doi.org/10.1145/1465482.1465560 . Salinan artikel:
https://www.cs.cmu.edu/~18742/papers/Amdahl1967.pdf .

[6] Karp, A. H., dan Flatt, H. P. (1990). Measuring parallel processor performance.
Communications of the ACM, 33(5), 539–543. https://doi.org/10.1145/78607.78614 .
Salinan artikel: https://parallelcomp.github.io/speedup-karp-flatt-cacm90.pdf .

[7] Tunguz, B. The PG-19 Language Modeling Benchmark Dataset, salinan Kaggle yang
digunakan proyek. https://www.kaggle.com/datasets/tunguz/the-pg19-language-modeling-benchmark-dataset .
Identitas konten lokal dibuktikan melalui manifest eksperimen, bukan hanya judul sumber.

# LAMPIRAN A — REPRODUKSI PENGUJIAN

```bash
make -j3
make test
python3 scripts/benchmark.py --dataset Dataset/pg19_all --output statistic/runs/ulangan-baru --scopes sample full --workers 1,2,4,8,16 --sample-files 512 --seed 20261130 --repeats 5 --warmups 1
python3 scripts/analyze_results.py statistic/runs/ulangan-baru
python3 scripts/plot_corpus.py statistic/runs/ulangan-baru
python3 scripts/verify_artifacts.py statistic/runs/ulangan-baru --dataset Dataset/pg19_all
```

Gunakan direktori baru setiap kali menjalankan eksperimen. Untuk pengujian yang
sudah disimpan, jalankan verifier tanpa mengulang benchmark. Dokumentasi terperinci
ada pada PANDUAN_PENGUJIAN.md dan METODOLOGI.md.

# LAMPIRAN B — IDENTITAS DAN INTEGRITAS BUKTI

{{HASHES}}

Perintah pemeriksaan cepat:

```bash
(cd statistic/runs/2026-11-30-pg19 && sha256sum -c SHA256SUMS)
python3 scripts/verify_artifacts.py statistic/runs/2026-11-30-pg19 --dataset Dataset/pg19_all
```

Tabel frekuensi per run selain referensi dihapus setelah hash diperiksa, untuk
menghemat penyimpanan. Journal menyimpan hash masing-masing eksekusi. Paket bukti
menyimpan TSV referensi per scope, metadata, command, log, dan statistik. Generator
lama serta angka historis dipisahkan pada statistic/legacy dan tidak digabungkan
ke ringkasan penelitian ini.

# LAMPIRAN C — PENYELESAIAN ADMINISTRATIF

Sebelum dikumpulkan: lengkapi NIM dan nama dosen, cocokkan format dengan rubrik mata
kuliah, konfirmasikan kontribusi anggota, dan selaraskan slide presentasi dengan
implementasi serta hasil baru. Bila pengujian antarkomputer menjadi kewajiban
rubrik, diperlukan eksperimen tambahan; laporan ini hanya mengklaim satu host.
