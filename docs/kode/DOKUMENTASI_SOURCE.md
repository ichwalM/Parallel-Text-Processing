# Dokumentasi source code — Parallel Text Processing

Dokumen ini membahas seluruh empat file dalam `src/`: **13 fungsi bernama/entry point dan 3 lambda**. Struktur data, aturan tokenisasi, argumen CLI, batas waktu, dan komunikasi MPI juga dijelaskan. Potongan kode diambil langsung dari file lokal oleh generator; tidak diketik ulang, digambar, atau dihasilkan sebagai gambar. Nomor baris dan hash menunjukkan versi sumber yang didokumentasikan.

Baca berurutan: struktur bersama → fungsi `wordcount.hpp` → Serial → OpenMP → MPI. Untuk penjelasan lisan, setiap fungsi memiliki bagian **Kalimat untuk presentasi**. Daftar sumber lengkap ada di `SOURCE_LENGKAP.md`; versi HTML menyediakan navigasi dan pencarian lokal. Kode sumber dan paket bukti eksperimen tidak diubah oleh generator dokumentasi.

## Peta file

| File | Peran |
|---|---|
| `src/wordcount.hpp` | Kontrak bersama: tipe, parsing CLI, penemuan file, tokenisasi, merge, ekspor, JSON |
| `src/serial.cpp` | Entry point baseline sekuensial |
| `src/openmp.cpp` | Entry point thread, scheduling runtime, map lokal dan merge sekuensial |
| `src/mpi_wordcount.cpp` | Transfer payload, penerimaan/merge, entry point distribusi siklik per rank |

## Struktur, alias, dan konstanta

| Simbol | Field / makna | Catatan |
|---|---|---|
| `wc` | Namespace fungsi dan tipe bersama | Menghindari benturan nama global |
| `fs` | Alias `std::filesystem` | Path dan penelusuran direktori |
| `Clock` | Alias `std::chrono::steady_clock` | Mengukur interval, bukan tanggal |
| `Counts` | `unordered_map<string, uint64_t>` | Key kata lowercase ASCII, value frekuensi; bukan map terurut |
| `STOPWORDS` | `unordered_set<string>` berisi 125 kata | Token yang cocok dibuang; tidak bergantung locale |
| `Options` | `directory`, `counts_path`, `metrics_path` | Default directory `Dataset/pg19_all`; dua path keluaran default kosong |
| `Options` | `workers=4`, `chunk=4`, `schedule="dynamic"` | Worker posisi dan opsi scheduling hanya diaktifkan parser mode OpenMP |
| `Worker` | `files`, `bytes`, `words`, `errors` : uint64_t | Nilai awal nol; words adalah token valid, bukan vocabulary unik |
| `Worker` | `compute_sec` : double; `cpu_start`, `cpu_end` : int | Durasi lokal dan snapshot CPU; snapshot bukan jaminan tidak terjadi migrasi |
| `Worker` | `alignas(64)` | Mengatur alignment struct; bukan bukti pengukuran cache-line atau jaminan hilangnya semua contention |
| `Timings` | `scan`, `compute`, `aggregation`, `export_sec`, `pipeline` | Semua double detik, nilai awal nol; tidak menyimpan wall |

`#pragma once` mencegah header didefinisikan berulang dalam satu translation unit. Fungsi bersama diberi `inline` karena definisinya berada di header yang dimasukkan ke beberapa executable; ini bukan jaminan compiler akan melakukan inline optimization. `static` pada fungsi payload MPI memberi internal linkage di translation unit tersebut.

## Aliran pemanggilan

```text
Serial::main
  options → discover → process_file (berulang) → check_workers → export_counts → report
OpenMP::main
  options → pengaturan OpenMP → discover
  parallel { process_file ke map/worker per thread }
  check_workers → move map pertama → merge map lain → export_counts → report
MPI::main
  Init → rank/size → options → discover → barrier
  process_file (indeks siklik) → barrier → Allreduce error → Gather statistik
  rank ≠ 0: serialisasi → send_payload ──→ rank 0: receive_merge
  rank 0: export_counts → report; seluruh rank: Finalize
```

`process_file` memakai lambda `flush`. `export_counts` memakai lambda pembanding kata. `report` memanggil `check_workers` dan lambda `write`. Rincian setiap callable berikut diurutkan menurut perannya.

## Kontrak data dan contoh

Input `Hello, HELLO! THE a 12 cats` menghasilkan frekuensi `cats=1` dan `hello=2`. `the` dibuang sebagai stopword, `a` terlalu pendek, dan angka menjadi pemisah. Apostrof dan tanda hubung juga memisahkan: ini bukan tokenizer Unicode atau tokenizer linguistik yang menjaga kata berapostrof.

File kosong tetap dihitung sebagai satu file sukses dan nol byte. EOF tanpa newline tetap menutup token terakhir. `valid_words` sama dengan jumlah seluruh frekuensi, sedangkan `unique_words` adalah ukuran map. Counter uint64_t tidak memiliki pemeriksaan overflow eksplisit.

## Argumen dan cara penggunaan

```bash
./build/serial Dataset/pg19_all --counts /tmp/serial.tsv --metrics /tmp/serial.json
./build/openmp Dataset/pg19_all 8 --schedule dynamic --chunk 4 --counts /tmp/openmp.tsv --metrics /tmp/openmp.json
OMPI_MCA_btl=self,vader,tcp mpirun --host localhost:8 --bind-to none --mca pml ob1 -np 8 ./build/mpi_wordcount Dataset/pg19_all --counts /tmp/mpi.tsv --metrics /tmp/mpi.json
```

Folder induk output harus sudah ada. Parser tidak mendukung `--key=value`, flag tanpa nilai, atau `--help` khusus. Counts dan metrics dapat dihilangkan; counts yang dihilangkan juga menghilangkan kerja sort/ekspor. Nama direktori adalah argumen posisi sebelum opsi; worker posisi OpenMP mengikuti direktori. `std::stoi` tidak digunakan dengan pemeriksaan konsumsi penuh, sehingga parser belum merupakan validator bilangan yang ketat.

## Definisi timer

| Metrik | Batas dalam program |
|---|---|
| `scan_sec` | begin → scan_end: discover; MPI juga mencakup barrier sesudah discover |
| `compute_sec` | scan_end → compute_end: setup map, baca file, tokenisasi, counting, dan koordinasi akhir |
| `aggregation_sec` | compute_end → agg_end pada OpenMP/MPI; Serial diisi nol |
| `kernel_sec` | compute_sec + aggregation_sec, dihitung oleh report |
| `sort_export_sec` | agg_end → end pada OpenMP/MPI; compute_end → end pada Serial |
| `pipeline_sec` | begin → end; sebelum penulisan JSON report |
| `wall_sec` | Dicatat runner eksternal, bukan oleh fungsi C++ di empat file ini |

Durasi worker lokal berbeda dari compute global: pada OpenMP, `nowait` memungkinkan snapshot selesai sebelum barrier akhir region. Pada MPI, durasi worker berhenti sebelum barrier akhir, tetapi compute global rank 0 mencakup barrier tersebut. Sebagian setup OpenMP dimulai sebelum worker_start. OpenMP memasukkan clear map lokal dalam agregasi; pembersihan map nonzero MPI berada di akhir scope. Median tiap fase tidak selalu dapat dijumlahkan untuk memperoleh median total.

## Keluaran JSON

Field tingkat atas yang ditulis `report`: `schema_version`, `paradigm`, `requested_workers`, `actual_workers`, `schedule`, `chunk`, `files`, `bytes`, `valid_words`, `unique_words`, `scan_sec`, `compute_sec`, `aggregation_sec`, `kernel_sec`, `sort_export_sec`, `pipeline_sec`, dan `workers`. Setiap elemen workers memiliki `id`, `files`, `bytes`, `words`, `errors`, `compute_sec`, `cpu_start`, dan `cpu_end`.

ID worker berasal dari indeks vector (thread ID pada OpenMP, urutan rank hasil Gather pada MPI). `wall_sec`, hash, speedup, dan efisiensi merupakan hasil runner/analyzer, bukan field yang ditulis report C++.

## Protokol komunikasi MPI

| Operasi | Isi | Pasangan / tujuan |
|---|---|---|
| `MPI_Barrier` sesudah discover | Sinkronisasi daftar yang sudah ditemukan | Semua rank; tidak mengirim daftar file |
| `MPI_Barrier` sesudah compute | Menunggu worker terakhir | Semua rank |
| `MPI_Allreduce` | Jumlah errors dengan MPI_UINT64_T dan MPI_SUM | Hasil diketahui semua rank |
| `MPI_Gather` | Struct Worker sebagai MPI_BYTE | Statistik ke rank 0; bukan tabel frekuensi |
| `MPI_Send` tag 0 / `MPI_Recv` tag 0 | Panjang payload uint64_t | Rank nonzero → rank 0 |
| `MPI_Send` tag 1 / `MPI_Recv` tag 1 | Potongan teks maksimal 64 MiB | Rank sumber spesifik → rank 0 |

Payload teks adalah `kata spasi frekuensi LF`; TSV kanonis adalah `kata TAB frekuensi LF` dalam urutan alfabet. Payload tidak harus terurut, sebab rank 0 melakukan akumulasi lalu export_counts mengurutkan hasil. MPI tidak memindahkan isi buku dari rank 0 ke worker. Semua rank membutuhkan akses ke input yang sama, dan transfer raw Worker mengasumsikan ABI homogen.

## Kompilasi dan verifikasi yang tersedia

Makefile memakai `-O2 -std=c++17 -Wall -Wextra -Wpedantic`. OpenMP menambah `-fopenmp`, MPI memakai `mpic++` dan `-DOMPI_SKIP_MPICXX=1`. Lingkungan saat ini Linux; `sched_getcpu` dan runtime Open MPI mengikuti prasyarat proyek.

`make test` menjalankan tiga metode uji pada `tests/test_wordcount.py`. Metode oracle menguji 13 kombinasi program dan membandingkan seluruh TSV serta beberapa metrik. Ada uji penolakan direktori kosong, worker nol, dan kegagalan baca Serial. Ini bukan pengujian exhaustive seluruh cabang parser, kegagalan MPI, overflow, atau batas memori. Dokumentasi ini tidak memperluas klaim cakupan tes tersebut.

## Indeks fungsi dan lambda


| Simbol | File | Baris |
|---|---|---|
| [wc::seconds](#function-wc-seconds) | `src/wordcount.hpp` | 21–23 |
| [wc::options](#function-wc-options) | `src/wordcount.hpp` | 50–72 |
| [wc::discover](#function-wc-discover) | `src/wordcount.hpp` | 74–81 |
| [wc::process_file](#function-wc-process-file) | `src/wordcount.hpp` | 91–120 |
| [lambda flush](#function-lambda-flush) | `src/wordcount.hpp` | 105–111 |
| [wc::check_workers](#function-wc-check-workers) | `src/wordcount.hpp` | 122–126 |
| [wc::merge](#function-wc-merge) | `src/wordcount.hpp` | 128–130 |
| [wc::export_counts](#function-wc-export-counts) | `src/wordcount.hpp` | 135–146 |
| [lambda pembanding kata](#function-lambda-pembanding-kata) | `src/wordcount.hpp` | 140–140 |
| [wc::report](#function-wc-report) | `src/wordcount.hpp` | 149–183 |
| [lambda write](#function-lambda-write) | `src/wordcount.hpp` | 157–175 |
| [Serial::main](#function-serial-main) | `src/serial.cpp` | 4–27 |
| [OpenMP::main](#function-openmp-main) | `src/openmp.cpp` | 5–49 |
| [MPI::send_payload](#function-mpi-send-payload) | `src/mpi_wordcount.cpp` | 7–15 |
| [MPI::receive_merge](#function-mpi-receive-merge) | `src/mpi_wordcount.cpp` | 17–31 |
| [MPI::main](#function-mpi-main) | `src/mpi_wordcount.cpp` | 34–86 |

<a id="function-wc-seconds"></a>

## 01. wc::seconds

Sumber: [src/wordcount.hpp:21](../../src/wordcount.hpp#L21), baris 21–23.

**Tujuan:** Mengubah selisih dua titik waktu steady_clock menjadi detik bertipe double.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `a` | `Clock::time_point` | Awal interval. |
| `b` | `Clock::time_point` | Akhir interval. |

**Keluaran:** double: durasi b − a dalam detik; dapat negatif jika urutan argumen terbalik.

### Alur kerja

1. Kurangi a dari b.
2. Konversi duration ke satuan detik pecahan melalui chrono::duration<double>.
3. Kembalikan count().

**Error dan batas perilaku:** Tidak memvalidasi urutan a dan b. Tidak ada penanganan error khusus di fungsi ini.

**Efek samping dan paralelisme:** Tidak mengubah input. Dipanggil dari timer program dan timer worker; fungsi ini sendiri tidak melakukan sinkronisasi.

**Biaya:** Waktu dan memori tambahan O(1).

### Kode asli

```cpp
inline double seconds(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double>(b - a).count();
}
```

**Kalimat untuk presentasi:** Fungsi seconds mengubah selisih waktu menjadi detik. Sumber waktunya adalah steady clock, sehingga pengukuran durasi tidak mengikuti perubahan jam kalender.


<a id="function-wc-options"></a>

## 02. wc::options

Sumber: [src/wordcount.hpp:50](../../src/wordcount.hpp#L50), baris 50–72.

**Tujuan:** Mengurai argumen command line menjadi Options yang dipakai ketiga executable.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `argc` | `int` | Jumlah argumen, termasuk nama executable. |
| `argv` | `char**` | Daftar argumen; argv[0] dilewati. |
| `openmp` | `bool = false` | Aktifkan worker posisi kedua, --schedule, dan --chunk untuk OpenMP. |

**Keluaran:** Options berisi directory, counts_path, metrics_path, workers, chunk, dan schedule.

### Alur kerja

1. Mulai dengan nilai default dari struct Options.
2. Jika argumen awal tidak diawali --, gunakan sebagai directory.
3. Pada mode OpenMP, baca worker posisi berikutnya menggunakan stoi bila ada.
4. Baca opsi berpasangan: --counts dan --metrics; mode OpenMP juga menerima --schedule dan --chunk.
5. Tolak nilai opsi yang hilang, opsi tidak dikenal, worker/chunk nonpositif, dan schedule di luar static/dynamic/guided.
6. Bandingkan absolute path yang dinormalisasi secara leksikal agar counts dan metrics tidak menunjuk path leksikal yang sama.

**Error dan batas perilaku:** Melempar runtime_error untuk pelanggaran yang diperiksa; stoi dapat melempar invalid_argument atau out_of_range. Penguraian bilangan tidak memeriksa seluruh karakter dikonsumsi: misalnya "4abc" dapat dibaca sebagai 4. Perbandingan path bukan pemeriksaan inode/hardlink atau resolusi symlink.

**Efek samping dan paralelisme:** Tidak menulis file. Default workers=4 tetap ada pada Serial/MPI, tetapi jumlah worker aktual Serial ditetapkan 1 dan MPI mengikuti communicator, bukan nilai default ini.

**Biaya:** Lintasan utama linear terhadap banyak argumen dan panjang string/path; Options menyimpan salinan string/path.

### Kode asli

```cpp
inline Options options(int argc, char** argv, bool openmp = false) {
    Options o;
    int i = 1;
    if (i < argc && std::string(argv[i]).rfind("--", 0) != 0) o.directory = argv[i++];
    if (openmp && i < argc && std::string(argv[i]).rfind("--", 0) != 0) o.workers = std::stoi(argv[i++]);
    while (i < argc) {
        std::string key = argv[i++];
        if (i == argc) throw std::runtime_error("Nilai opsi tidak tersedia: " + key);
        std::string value = argv[i++];
        if (key == "--counts") o.counts_path = value;
        else if (key == "--metrics") o.metrics_path = value;
        else if (key == "--schedule" && openmp) o.schedule = value;
        else if (key == "--chunk" && openmp) o.chunk = std::stoi(value);
        else throw std::runtime_error("Opsi tidak dikenal: " + key);
    }
    if (o.workers < 1 || o.chunk < 1) throw std::runtime_error("Worker/chunk harus positif");
    if (o.schedule != "dynamic" && o.schedule != "static" && o.schedule != "guided")
        throw std::runtime_error("Schedule harus static, dynamic, atau guided");
    if (!o.counts_path.empty() && !o.metrics_path.empty() &&
        fs::absolute(o.counts_path).lexically_normal() == fs::absolute(o.metrics_path).lexically_normal())
        throw std::runtime_error("Berkas counts dan metrics harus berbeda");
    return o;
}
```

**Kalimat untuk presentasi:** Fungsi options membaca lokasi dataset dan opsi ekspor. Khusus OpenMP, fungsi ini juga membaca jumlah thread dan scheduling. MPI memperoleh jumlah proses dari mpirun, bukan dari argumen worker OpenMP.


<a id="function-wc-discover"></a>

## 03. wc::discover

Sumber: [src/wordcount.hpp:74](../../src/wordcount.hpp#L74), baris 74–81.

**Tujuan:** Menemukan dan mengurutkan semua file regular berekstensi tepat .txt pada direktori input.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `dir` | `const fs::path&` | Direktori yang ditelusuri secara rekursif. |

**Keluaran:** vector<fs::path> terurut untuk menjadi daftar pekerjaan deterministik.

### Alur kerja

1. Jalankan recursive_directory_iterator pada dir.
2. Simpan entry yang merupakan regular file dan berekstensi persis .txt.
3. Urutkan path memakai std::sort.
4. Tolak hasil kosong, lalu kembalikan daftar file.

**Error dan batas perilaku:** Runtime_error jika tidak ada .txt. Kegagalan filesystem seperti direktori tidak ada atau izin penelusuran dapat melempar filesystem_error. Tidak ada skip_permission_denied atau opsi follow_directory_symlink yang diaktifkan.

**Efek samping dan paralelisme:** Hanya membaca metadata filesystem; tidak membaca isi buku. .TXT tidak sama dengan .txt. Setiap rank MPI menjalankannya sendiri sehingga daftar dan konten input harus terlihat sama oleh seluruh rank.

**Biaya:** Penelusuran O(D), penyortiran O(F log F) perbandingan path, memori O(F) path; D jumlah entry direktori dan F jumlah file terpilih.

### Kode asli

```cpp
inline std::vector<fs::path> discover(const fs::path& dir) {
    std::vector<fs::path> files;
    for (const auto& e : fs::recursive_directory_iterator(dir))
        if (e.is_regular_file() && e.path().extension() == ".txt") files.push_back(e.path());
    std::sort(files.begin(), files.end());
    if (files.empty()) throw std::runtime_error("Tidak ada file .txt: " + dir.string());
    return files;
}
```

**Kalimat untuk presentasi:** Discover membentuk daftar file yang akan diproses. Pengurutan penting agar pembagian file mengikuti urutan yang konsisten, terutama pada MPI yang membagi indeks secara siklik.


<a id="function-wc-process-file"></a>

## 04. wc::process_file

Sumber: [src/wordcount.hpp:91](../../src/wordcount.hpp#L91), baris 91–120.

**Tujuan:** Membaca satu file utuh, membentuk token ASCII, menyaring token, lalu menambahkan frekuensi ke map dan statistik worker.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `path` | `const fs::path&` | Lokasi satu file yang akan dibaca. |
| `buffer` | `std::string&` | Buffer baca yang dipakai ulang oleh satu worker. |
| `counts` | `Counts&` | Map frekuensi yang ditambahkan secara in-place. |
| `w` | `Worker&` | Statistik file, byte, token valid, dan error worker pemanggil. |

**Keluaran:** void; hasil ditulis melalui counts, buffer, dan w.

### Alur kerja

1. Buka file dengan binary | ate; tellg memperoleh ukuran, lalu seekg kembali ke awal.
2. Resize buffer dan baca seluruh byte; file kosong tetap berhasil diproses.
3. Tambahkan w.files dan w.bytes setelah pembacaan berhasil.
4. Siapkan word dan lambda flush yang menambahkan token panjang ≥3 yang bukan stopword.
5. Huruf A–Z diubah menjadi a–z; a–z langsung ditambahkan; byte lain menjadi pemisah.
6. Panggil flush untuk token terakhir meskipun EOF tidak diakhiri newline.
7. Tangkap semua exception di dalam try dan tambahkan w.errors.

**Error dan batas perilaku:** Error open/tellg/read maupun exception lain ditangkap catch (...), sehingga tidak dilempar ulang oleh fungsi. Caller wajib memeriksa w.errors. Counter/map mungkin sudah berubah jika error terjadi setelah pembacaan atau ketika counting; keseluruhan hasil kemudian harus ditolak, bukan dianggap sukses parsial.

**Efek samping dan paralelisme:** Tidak thread-safe bila counts, buffer, atau w dibagi untuk ditulis bersamaan. OpenMP menyediakan objek per thread; MPI menyediakan objek per proses. Non-ASCII menjadi pemisah byte, bukan dinormalisasi Unicode. Seluruh file berada dalam buffer, bukan streaming per blok.

**Biaya:** Secara rata-rata mendekati O(B) byte plus hashing token dengan unordered_map; kasus terburuk bergantung tabrakan hash. Memori meliputi kapasitas buffer file terbesar yang pernah dibaca worker, word, dan vocabulary lokal.

### Kode asli

```cpp
inline void process_file(const fs::path& path, std::string& buffer, Counts& counts, Worker& w) {
    try {
        std::ifstream f(path, std::ios::binary | std::ios::ate);
        if (!f) throw std::runtime_error("open");
        auto n = f.tellg();
        if (n < 0) throw std::runtime_error("tellg");
        f.seekg(0);
        buffer.resize(static_cast<size_t>(n));
        if (n > 0 && !f.read(buffer.data(), n)) throw std::runtime_error("read");
        w.files++;
        w.bytes += static_cast<uint64_t>(n);
        std::string word;
        word.reserve(32);
        // Hitung token yang lolos filter, lalu kosongkan word untuk token berikutnya.
        auto flush = [&]() {
            if (word.size() >= 3 && STOPWORDS.find(word) == STOPWORDS.end()) {
                counts[word]++;
                w.words++;
            }
            word.clear();
        };
        // Kontrak eksplisit ASCII: huruf beraksen UTF-8 menjadi pemisah byte.
        for (unsigned char ch : buffer) {
            if (ch >= 'A' && ch <= 'Z') word.push_back(static_cast<char>(ch + ('a' - 'A')));
            else if (ch >= 'a' && ch <= 'z') word.push_back(static_cast<char>(ch));
            else if (!word.empty()) flush();
        }
        if (!word.empty()) flush();
    } catch (...) { w.errors++; }
}
```

**Kalimat untuk presentasi:** Process file adalah inti yang dipakai semua paradigma. Fungsi ini membaca satu buku dan menghitung kata ke map lokal. Kesamaan fungsi ini membantu menjaga kontrak tokenisasi tetap sama meskipun pembagian pekerjaan berbeda.


<a id="function-lambda-flush"></a>

## 05. lambda flush

Sumber: [src/wordcount.hpp:105](../../src/wordcount.hpp#L105), baris 105–111.

**Tujuan:** Menyelesaikan token yang sudah terkumpul di variabel word.

### Parameter

Tidak ada parameter eksplisit; lihat capture dan efek samping.

**Keluaran:** void; mengubah word, counts, dan w melalui capture [&].

### Alur kerja

1. Periksa panjang word minimal tiga karakter.
2. Cari word pada STOPWORDS dan lanjutkan hanya bila tidak ditemukan.
3. Tambahkan counts[word] dan w.words untuk token yang lolos.
4. Kosongkan word, termasuk ketika token dibuang.

**Error dan batas perilaku:** Alokasi atau akses hash map dapat melempar; exception berada dalam try milik process_file dan menjadi penambahan w.errors.

**Efek samping dan paralelisme:** Lambda lokal milik satu pemanggilan process_file; dipanggil pada pemisah dan pada akhir buffer. Ini bukan fungsi global terpisah.

**Biaya:** Pencarian dan penambahan hash rata-rata konstan dalam jumlah entri, tetapi biaya hashing bergantung panjang token.

### Kode asli

```cpp
auto flush = [&]() {
            if (word.size() >= 3 && STOPWORDS.find(word) == STOPWORDS.end()) {
                counts[word]++;
                w.words++;
            }
            word.clear();
        }
```

**Kalimat untuk presentasi:** Flush mengecek apakah satu kata layak dihitung. Setelah diproses, word selalu dikosongkan agar karakter berikutnya memulai token baru.


<a id="function-wc-check-workers"></a>

## 06. wc::check_workers

Sumber: [src/wordcount.hpp:122](../../src/wordcount.hpp#L122), baris 122–126.

**Tujuan:** Menolak hasil bila setidaknya satu worker mencatat kegagalan.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `workers` | `const std::vector<Worker>&` | Statistik seluruh worker yang akan diperiksa. |

**Keluaran:** void ketika total errors nol.

### Alur kerja

1. Jumlahkan errors seluruh elemen workers.
2. Jika jumlahnya bukan nol, lempar runtime_error yang memuat jumlah kegagalan file.

**Error dan batas perilaku:** Melempar runtime_error bila ada error; tidak memperbaiki atau mengulang file. Vector kosong sendiri tidak ditolak fungsi ini.

**Efek samping dan paralelisme:** Tidak mengubah workers. Dipakai sebelum ekspor pada Serial/OpenMP dan dipanggil lagi di report; MPI juga melakukan reduksi error kolektif sebelum pengiriman payload.

**Biaya:** Waktu O(P), memori tambahan O(1), P jumlah worker.

### Kode asli

```cpp
inline void check_workers(const std::vector<Worker>& workers) {
    uint64_t errors = 0;
    for (const auto& w : workers) errors += w.errors;
    if (errors) throw std::runtime_error("Gagal memproses " + std::to_string(errors) + " file; hasil ditolak");
}
```

**Kalimat untuk presentasi:** Check workers adalah pagar validasi. Jika ada kegagalan, hasil tidak dilanjutkan sebagai tabel yang seolah-olah lengkap.


<a id="function-wc-merge"></a>

## 07. wc::merge

Sumber: [src/wordcount.hpp:128](../../src/wordcount.hpp#L128), baris 128–130.

**Tujuan:** Menambahkan frekuensi dari satu map lokal ke map global.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `global` | `Counts&` | Tujuan yang diperbarui. |
| `local` | `const Counts&` | Sumber frekuensi yang hanya dibaca. |

**Keluaran:** void; global berubah, local tetap.

### Alur kerja

1. Iterasi setiap pasangan kata dan frekuensi pada local.
2. Akses global[kata], membuat entri nol bila belum ada.
3. Tambahkan frekuensi lokal ke entri global.

**Error dan batas perilaku:** Tidak ada pengecekan overflow uint64_t; alokasi map dapat melempar exception. Bukan primitive atomik atau mekanisme penguncian.

**Efek samping dan paralelisme:** Pemanggil harus menjamin global tidak ditulis paralel oleh thread lain. Dalam OpenMP, pemanggilan berlangsung setelah region paralel. MPI memakai akumulasi sendiri di receive_merge.

**Biaya:** Rata-rata O(Ulokal) operasi map ditambah hashing karakter; global dapat tumbuh hingga vocabulary gabungan.

### Kode asli

```cpp
inline void merge(Counts& global, const Counts& local) {
    for (const auto& kv : local) global[kv.first] += kv.second;
}
```

**Kalimat untuk presentasi:** Merge menjumlahkan frekuensi yang sama dari map berbeda. Pada OpenMP, tahap ini berjalan satu per satu setelah semua thread selesai.


<a id="function-wc-export-counts"></a>

## 08. wc::export_counts

Sumber: [src/wordcount.hpp:135](../../src/wordcount.hpp#L135), baris 135–146.

**Tujuan:** Menyimpan seluruh tabel frekuensi dalam format TSV kanonis yang dapat dibandingkan byte dan hash-nya.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `counts` | `const Counts&` | Map frekuensi akhir. |
| `path` | `const fs::path&` | Path keluaran; kosong berarti ekspor dilewati. |

**Keluaran:** void; menulis file ketika path tidak kosong.

### Alur kerja

1. Jika path kosong, langsung return.
2. Bangun vector pointer ke setiap pasangan pada map agar tidak menyalin semua string.
3. Urutkan pointer berdasarkan kata melalui lambda pembanding.
4. Buka file binary dan tulis kata, TAB, frekuensi, LF tanpa header.
5. Tutup stream dan periksa status penulisan.

**Error dan batas perilaku:** Melempar runtime_error bila open atau status setelah close gagal. Tidak membuat direktori induk dan tidak menulis secara atomik; file parsial dapat tersisa jika penulisan gagal.

**Efek samping dan paralelisme:** counts tidak diubah selama penyortiran; pointer valid selama map tidak dimutasi. Ekspor kanonis tidak bergantung urutan iterasi unordered_map. Hash dihitung runner Python, bukan fungsi ini.

**Biaya:** O(U log U) perbandingan kata dan O(U) pointer, ditambah panjang byte output; U jumlah kata unik.

### Kode asli

```cpp
inline void export_counts(const Counts& counts, const fs::path& path) {
    if (path.empty()) return;
    std::vector<const Counts::value_type*> sorted;
    sorted.reserve(counts.size());
    for (const auto& kv : counts) sorted.push_back(&kv);
    std::sort(sorted.begin(), sorted.end(), [](auto a, auto b) { return a->first < b->first; });
    std::ofstream out(path, std::ios::binary);
    if (!out) throw std::runtime_error("Tidak bisa menulis counts: " + path.string());
    for (auto kv : sorted) out << kv->first << '\t' << kv->second << '\n';
    out.close();
    if (!out) throw std::runtime_error("Penulisan counts gagal");
}
```

**Kalimat untuk presentasi:** Export counts membuat hasil dapat diverifikasi. Semua kata diurutkan dan ditulis dengan format tetap, sehingga perbedaan urutan internal map tidak mengubah hash hasil.


<a id="function-lambda-pembanding-kata"></a>

## 09. lambda pembanding kata

Sumber: [src/wordcount.hpp:140](../../src/wordcount.hpp#L140), baris 140–140.

**Tujuan:** Membandingkan dua pointer pasangan map berdasarkan string kata untuk std::sort.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `a` | `pointer ke Counts::value_type` | Entri pertama. |
| `b` | `pointer ke Counts::value_type` | Entri kedua. |

**Keluaran:** bool: true bila a->first lebih kecil secara leksikografis daripada b->first.

### Alur kerja

1. Dereferensi field first dari kedua pointer.
2. Kembalikan hasil perbandingan string dengan operator <.

**Error dan batas perilaku:** Mengasumsikan pointer valid. Tidak menangani null pointer; semua pointer disiapkan export_counts dari entri map yang ada.

**Efek samping dan paralelisme:** Capture kosong; tidak mengubah entri maupun map.

**Biaya:** Satu perbandingan dapat membaca hingga panjang prefix bersama kedua kata.

### Kode asli

```cpp
[](auto a, auto b) { return a->first < b->first; }
```

**Kalimat untuk presentasi:** Lambda ini hanya menentukan urutan alfabet kata untuk ekspor. Ini tidak mengurutkan berdasarkan frekuensi dan bukan proses memilih Top sepuluh.


<a id="function-wc-report"></a>

## 10. wc::report

Sumber: [src/wordcount.hpp:149](../../src/wordcount.hpp#L149), baris 149–183.

**Tujuan:** Memvalidasi total token lalu mencetak metrik JSON ke stdout dan opsional ke file.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `paradigm` | `const std::string&` | Label internal Serial, OpenMP, atau MPI. |
| `o` | `const Options&` | Lokasi metrics serta schedule/chunk OpenMP. |
| `requested` | `int` | Worker yang diminta menurut pemanggil. |
| `counts` | `const Counts&` | Hasil frekuensi global. |
| `workers` | `const std::vector<Worker>&` | Statistik worker aktual. |
| `t` | `const Timings&` | Durasi fase yang sudah dihitung main. |

**Keluaran:** void; menghasilkan satu objek JSON, tidak mengembalikan string JSON.

### Alur kerja

1. Panggil check_workers.
2. Jumlahkan files, bytes, dan words seluruh worker.
3. Jumlahkan semua frekuensi counts dan pastikan sama dengan total words worker.
4. Definisikan lambda write untuk menulis JSON dengan precision 12.
5. Jika metrics_path terisi, buka stream, write, tutup, dan periksa status.
6. Panggil write pada std::cout.

**Error dan batas perilaku:** Runtime_error bila ada error worker, total frekuensi berbeda dari total token, atau file metrics gagal ditulis. Ini validasi konsistensi jumlah, bukan pengganti kesetaraan seluruh TSV. Status stdout tidak diperiksa eksplisit. String paradigm ditulis langsung tanpa escaping JSON umum; penggunaan saat ini memakai label internal tetap.

**Efek samping dan paralelisme:** Tidak mengubah counts/workers. actual_workers berasal dari ukuran vector. Menghitung kernel sebagai compute+aggregation; pipeline diambil dari t.pipeline. Tidak mengukur wall, menghitung speedup, atau membuat SHA-256.

**Biaya:** O(U+P), serta panjang JSON. Lambda writer dipanggil dua kali jika ekspor metrics aktif.

### Kode asli

```cpp
inline void report(const std::string& paradigm, const Options& o, int requested,
                   const Counts& counts, const std::vector<Worker>& workers, const Timings& t) {
    check_workers(workers);
    uint64_t files = 0, bytes = 0, words = 0;
    for (const auto& w : workers) { files += w.files; bytes += w.bytes; words += w.words; }
    uint64_t sum = 0;
    for (const auto& kv : counts) sum += kv.second;
    if (sum != words) throw std::runtime_error("Jumlah frekuensi tidak sama dengan total kata");
    auto write = [&](std::ostream& out) {
        out << std::setprecision(12) << "{\n  \"schema_version\": 1,\n  \"paradigm\": \"" << paradigm
            << "\",\n  \"requested_workers\": " << requested << ",\n  \"actual_workers\": " << workers.size()
            << ",\n  \"schedule\": \"" << (paradigm == "OpenMP" ? o.schedule : (paradigm == "MPI" ? "cyclic" : "serial"))
            << "\",\n  \"chunk\": " << (paradigm == "OpenMP" ? o.chunk : 0)
            << ",\n  \"files\": " << files << ",\n  \"bytes\": " << bytes << ",\n  \"valid_words\": " << words
            << ",\n  \"unique_words\": " << counts.size()
            << ",\n  \"scan_sec\": " << t.scan << ",\n  \"compute_sec\": " << t.compute
            << ",\n  \"aggregation_sec\": " << t.aggregation << ",\n  \"kernel_sec\": " << t.compute + t.aggregation
            << ",\n  \"sort_export_sec\": " << t.export_sec << ",\n  \"pipeline_sec\": " << t.pipeline << ",\n  \"workers\": [";
        for (size_t i = 0; i < workers.size(); ++i) {
            const auto& w = workers[i];
            if (i) out << ',';
            out << "\n    {\"id\":" << i << ",\"files\":" << w.files << ",\"bytes\":" << w.bytes
                << ",\"words\":" << w.words << ",\"errors\":" << w.errors << ",\"compute_sec\":" << w.compute_sec
                << ",\"cpu_start\":" << w.cpu_start << ",\"cpu_end\":" << w.cpu_end << '}';
        }
        out << "\n  ]\n}\n";
    };
    if (!o.metrics_path.empty()) {
        std::ofstream out(o.metrics_path);
        if (!out) throw std::runtime_error("Tidak bisa menulis metrics");
        write(out); out.close();
        if (!out) throw std::runtime_error("Penulisan metrics gagal");
    }
    write(std::cout);
}
```

**Kalimat untuk presentasi:** Report mengubah hasil program menjadi metrik yang bisa dibaca runner. Fungsi ini memastikan jumlah seluruh frekuensi sama dengan token valid, kemudian menulis waktu fase dan statistik setiap worker.


<a id="function-lambda-write"></a>

## 11. lambda write

Sumber: [src/wordcount.hpp:157](../../src/wordcount.hpp#L157), baris 157–175.

**Tujuan:** Menulis objek JSON metrik yang sama ke stream pilihan pemanggil.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `out` | `std::ostream&` | Tujuan penulisan; dapat berupa ofstream atau cout. |

**Keluaran:** void; menambah data ke stream.

### Alur kerja

1. Tulis field tingkat atas, termasuk schema_version, paradigma, worker, volume data, dan durasi.
2. Pilih schedule menurut paradigma; chunk hanya dilaporkan untuk OpenMP.
3. Iterasi statistik worker dan pisahkan elemen dengan koma.
4. Tutup array workers dan objek JSON dengan newline.

**Error dan batas perilaku:** Tidak memeriksa status stream sendiri. report memeriksa file metrics sesudah close; stdout tidak diperiksa eksplisit.

**Efek samping dan paralelisme:** Capture [&] membaca hasil agregasi dan parameter report; mengubah stream tujuan. Tidak memakai library serializer JSON.

**Biaya:** O(P) entri dan jumlah byte teks JSON.

### Kode asli

```cpp
auto write = [&](std::ostream& out) {
        out << std::setprecision(12) << "{\n  \"schema_version\": 1,\n  \"paradigm\": \"" << paradigm
            << "\",\n  \"requested_workers\": " << requested << ",\n  \"actual_workers\": " << workers.size()
            << ",\n  \"schedule\": \"" << (paradigm == "OpenMP" ? o.schedule : (paradigm == "MPI" ? "cyclic" : "serial"))
            << "\",\n  \"chunk\": " << (paradigm == "OpenMP" ? o.chunk : 0)
            << ",\n  \"files\": " << files << ",\n  \"bytes\": " << bytes << ",\n  \"valid_words\": " << words
            << ",\n  \"unique_words\": " << counts.size()
            << ",\n  \"scan_sec\": " << t.scan << ",\n  \"compute_sec\": " << t.compute
            << ",\n  \"aggregation_sec\": " << t.aggregation << ",\n  \"kernel_sec\": " << t.compute + t.aggregation
            << ",\n  \"sort_export_sec\": " << t.export_sec << ",\n  \"pipeline_sec\": " << t.pipeline << ",\n  \"workers\": [";
        for (size_t i = 0; i < workers.size(); ++i) {
            const auto& w = workers[i];
            if (i) out << ',';
            out << "\n    {\"id\":" << i << ",\"files\":" << w.files << ",\"bytes\":" << w.bytes
                << ",\"words\":" << w.words << ",\"errors\":" << w.errors << ",\"compute_sec\":" << w.compute_sec
                << ",\"cpu_start\":" << w.cpu_start << ",\"cpu_end\":" << w.cpu_end << '}';
        }
        out << "\n  ]\n}\n";
    }
```

**Kalimat untuk presentasi:** Writer dipakai ulang agar format JSON pada file metrics dan terminal berasal dari kode penulisan yang sama.


<a id="function-serial-main"></a>

## 12. Serial::main

Sumber: [src/serial.cpp:4](../../src/serial.cpp#L4), baris 4–27.

**Tujuan:** Mengorkestrasi pemrosesan sekuensial dan menghasilkan baseline.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `argc` | `int` | Jumlah argumen command line. |
| `argv` | `char**` | Nama program, directory, dan opsi ekspor. |

**Keluaran:** int 0 bila sukses; 1 jika exception std::exception ditangkap.

### Alur kerja

1. Baca Options; ambil waktu begin; discover; simpan scan_end.
2. Buat Counts dan vector berisi satu Worker.
3. Catat CPU awal; reserve map; siapkan buffer.
4. Panggil process_file untuk setiap file secara berurutan.
5. Catat compute_end, durasi worker, dan CPU akhir.
6. Check workers; export counts; ambil end.
7. Report dengan aggregation=0; tangkap error ke stderr dan return 1.

**Error dan batas perilaku:** Exception std::exception dari penguraian, filesystem, alokasi, ekspor, dan report ditangkap. Error proses file diterjemahkan oleh check_workers. Return 0 tidak berarti file counts ditulis bila --counts tidak diberikan.

**Efek samping dan paralelisme:** Satu worker dan satu map; tidak ada paralelisasi. check_workers sebelum ekspor termasuk fase sort/export menurut batas timer yang dipakai. report berjalan sesudah end, sehingga penulisan JSON tidak termasuk pipeline.

**Biaya:** Sejalan ukuran seluruh input dan vocabulary; buffer dipakai ulang lintas file. Tidak ada biaya agregasi map terpisah.

### Kode asli

```cpp
int main(int argc, char** argv) {
    try {
        const auto o = wc::options(argc, argv);
        const auto begin = wc::Clock::now();
        const auto files = wc::discover(o.directory);
        const auto scan_end = wc::Clock::now();
        wc::Counts counts;
        std::vector<wc::Worker> workers(1);
        auto& w = workers[0];
        w.cpu_start = sched_getcpu();
        counts.reserve(200000);
        std::string buffer;
        for (const auto& path : files) wc::process_file(path, buffer, counts, w);
        const auto compute_end = wc::Clock::now();
        w.compute_sec = wc::seconds(scan_end, compute_end);
        w.cpu_end = sched_getcpu();
        wc::check_workers(workers);
        wc::export_counts(counts, o.counts_path);
        const auto end = wc::Clock::now();
        wc::report("Serial", o, 1, counts, workers, {wc::seconds(begin, scan_end),
            wc::seconds(scan_end, compute_end), 0, wc::seconds(compute_end, end), wc::seconds(begin, end)});
        return 0;
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
```

**Kalimat untuk presentasi:** Main Serial menjalankan seluruh tahapan pada satu alur. Waktu kernel menjadi pembanding bagi speedup implementasi OpenMP dan MPI pada cakupan dataset yang sama.


<a id="function-openmp-main"></a>

## 13. OpenMP::main

Sumber: [src/openmp.cpp:5](../../src/openmp.cpp#L5), baris 5–49.

**Tujuan:** Mengatur runtime OpenMP, memproses file dengan map per thread, lalu menggabungkan hasil.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `argc` | `int` | Jumlah argumen command line. |
| `argv` | `char**` | Directory, worker posisi, serta opsi scheduling dan ekspor. |

**Keluaran:** int 0 bila sukses; 1 jika std::exception ditangkap oleh catch di main.

### Alur kerja

1. Baca Options mode OpenMP; nonaktifkan dynamic team; set jumlah thread dan runtime schedule.
2. Static memakai chunk 0 pada omp_set_schedule; nilai --chunk positif tetap divalidasi parser tetapi tidak dipakai untuk scheduling static.
3. Discover file; buat vector maps dan workers berdasarkan jumlah yang diminta.
4. Masuk omp parallel; setiap thread memperoleh tid. omp single merekam jumlah thread aktual dan memiliki barrier implisit.
5. Reserve map lokal dan buffer; omp for schedule(runtime) nowait membagi file.
6. Catat durasi dan CPU tiap worker tanpa barrier loop akhir; region parallel tetap memiliki barrier akhir.
7. Resize worker aktual; periksa error; std::move map pertama lalu merge dan clear map thread lainnya.
8. Ekspor; report waktu scan/compute/agregasi/export/pipeline.

**Error dan batas perilaku:** Error process_file disimpan per worker dan diperiksa setelah region. Exception sebelum/sesudah region ditangkap main. Exception seperti bad_alloc dari reserve di dalam region tidak dijamin dapat ditangani oleh catch di luar region OpenMP; kode tidak menyediakan penangkapan per thread untuk reserve tersebut.

**Efek samping dan paralelisme:** File list dibaca bersama, tetapi map/buffer/statistik ditulis per thread. Tidak ada critical pada loop merge: merge sekuensial setelah region. nowait hanya menghapus barrier pada akhir for, bukan barrier akhir region. clear map setelah merge termasuk agregasi.

**Biaya:** Compute bergantung distribusi input; tidak dijamin O(B/P). Memori: P map lokal yang dapat memuat kata sama, P buffer, daftar file, dan metadata; agregasi mengunjungi seluruh entri lokal.

### Kode asli

```cpp
int main(int argc, char** argv) {
    try {
        const auto o = wc::options(argc, argv, true);
        omp_set_dynamic(0);
        omp_set_num_threads(o.workers);
        // static,0 = blok kontigu; static dengan --chunk sengaja tidak digunakan.
        omp_set_schedule(o.schedule == "static" ? omp_sched_static :
            (o.schedule == "guided" ? omp_sched_guided : omp_sched_dynamic), o.schedule == "static" ? 0 : o.chunk);
        const auto begin = wc::Clock::now();
        const auto files = wc::discover(o.directory);
        const auto scan_end = wc::Clock::now();
        std::vector<wc::Counts> maps(o.workers);
        std::vector<wc::Worker> workers(o.workers);
        int actual = 0;
        #pragma omp parallel
        {
            const int tid = omp_get_thread_num();
            #pragma omp single
            actual = omp_get_num_threads();
            auto& w = workers[tid];
            const auto worker_start = wc::Clock::now();
            w.cpu_start = sched_getcpu();
            maps[tid].reserve(200000);
            std::string buffer;
            #pragma omp for schedule(runtime) nowait
            for (size_t i = 0; i < files.size(); ++i)
                wc::process_file(files[i], buffer, maps[tid], w);
            w.compute_sec = wc::seconds(worker_start, wc::Clock::now());
            w.cpu_end = sched_getcpu();
        }
        const auto compute_end = wc::Clock::now();
        workers.resize(actual);
        wc::check_workers(workers);
        // Region paralel sudah selesai; merge map dilakukan sekuensial tanpa critical.
        wc::Counts counts = std::move(maps[0]);
        for (int t = 1; t < actual; ++t) { wc::merge(counts, maps[t]); maps[t].clear(); }
        const auto agg_end = wc::Clock::now();
        wc::export_counts(counts, o.counts_path);
        const auto end = wc::Clock::now();
        wc::report("OpenMP", o, o.workers, counts, workers, {wc::seconds(begin, scan_end),
            wc::seconds(scan_end, compute_end), wc::seconds(compute_end, agg_end),
            wc::seconds(agg_end, end), wc::seconds(begin, end)});
        return 0;
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
```

**Kalimat untuk presentasi:** Main OpenMP membagi indeks file ke thread dan menjaga map masing-masing. Sesudah semua thread keluar dari region paralel, hasil digabungkan. Karena itu, fase compute bisa dipercepat sementara merge tetap menjadi pekerjaan sekuensial.


<a id="function-mpi-send-payload"></a>

## 14. MPI::send_payload

Sumber: [src/mpi_wordcount.cpp:7](../../src/mpi_wordcount.cpp#L7), baris 7–15.

**Tujuan:** Mengirim string hasil serialisasi map ke rank 0 menggunakan pesan panjang dan potongan data.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `payload` | `const std::string&` | Teks pasangan kata dan frekuensi yang dibuat rank nonzero. |

**Keluaran:** void; mengirim pesan MPI, tidak menulis file.

### Alur kerja

1. Simpan panjang payload ke uint64_t n.
2. MPI_Send satu MPI_UINT64_T ke rank 0 dengan tag 0.
3. Selama offset<n, pilih potongan maksimal 64×1024×1024 byte.
4. Kirim MPI_CHAR dengan tag 1, kemudian tambah offset.

**Error dan batas perilaku:** Tidak memeriksa return code MPI_Send secara eksplisit; perilaku kegagalan MPI juga mengikuti error handler runtime. Ukuran panjang pesan dikirim 64 bit, sedangkan count per potongan aman diturunkan ke int karena dibatasi 64 MiB.

**Efek samping dan paralelisme:** Blocking send: penyelesaiannya tidak menjamin receiver sudah menyelesaikan seluruh merge. Pemanggil harus memiliki pasangan receive yang sesuai. Payload kosong tetap mengirim pesan panjang, tanpa pesan data.

**Biaya:** Transfer O(L) byte dan sekitar ceil(L/64 MiB) pesan data + satu pesan panjang; string payload sudah dibangun di caller, tidak di-stream langsung dari map.

### Kode asli

```cpp
static void send_payload(const std::string& payload) {
    uint64_t n = payload.size();
    MPI_Send(&n, 1, MPI_UINT64_T, 0, 0, MPI_COMM_WORLD);
    for (uint64_t offset = 0; offset < n;) {
        int chunk = static_cast<int>(std::min<uint64_t>(n - offset, 64 * 1024 * 1024));
        MPI_Send(payload.data() + offset, chunk, MPI_CHAR, 0, 1, MPI_COMM_WORLD);
        offset += chunk;
    }
}
```

**Kalimat untuk presentasi:** Send payload mengirim panjang data lebih dahulu, kemudian isi dalam potongan maksimal 64 MiB. Cara ini menghindari konversi panjang seluruh payload menjadi satu count bertipe int.


<a id="function-mpi-receive-merge"></a>

## 15. MPI::receive_merge

Sumber: [src/mpi_wordcount.cpp:17](../../src/mpi_wordcount.cpp#L17), baris 17–31.

**Tujuan:** Menerima payload dari satu rank dan mengakumulasikan pasangan kata/frekuensi ke map rank 0.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `rank` | `int` | Rank sumber yang ditunggu. |
| `counts` | `wc::Counts&` | Map global pada rank 0 yang ditambah secara in-place. |

**Keluaran:** void; counts diperbarui.

### Alur kerja

1. Terima panjang uint64_t dengan tag 0 dari rank tertentu.
2. Alokasikan string sepanjang n byte.
3. Terima potongan MPI_CHAR dengan tag 1 hingga n byte terpenuhi.
4. Buat istringstream; baca word dan count, kemudian tambahkan ke counts.
5. Setelah loop parser berhenti, lempar runtime_error jika stream tidak berada pada EOF.

**Error dan batas perilaku:** Dapat melempar akibat alokasi atau pesan parse tidak valid yang terdeteksi. Return code MPI_Recv tidak diperiksa eksplisit. Pemeriksaan !eof() bukan validator format lengkap: payload terpotong pada EOF dapat lolos cek ini; validasi total token di report dan hash di runner menjadi pemeriksaan tambahan pada alur yang diuji.

**Efek samping dan paralelisme:** Blocking receive dari rank spesifik. Map berubah saat parsing, tanpa rollback jika kegagalan terjadi. Rank 0 menerima rank lain satu per satu. Bukan MPI_Reduce untuk map; seluruh payload rank disimpan di memori sebelum diurai.

**Biaya:** O(L) parsing ditambah operasi hash per entri; memori meliputi payload penuh dan representasi stream serta pertumbuhan map global.

### Kode asli

```cpp
static void receive_merge(int rank, wc::Counts& counts) {
    uint64_t n = 0;
    MPI_Recv(&n, 1, MPI_UINT64_T, rank, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
    std::string payload(n, '\0');
    for (uint64_t offset = 0; offset < n;) {
        int chunk = static_cast<int>(std::min<uint64_t>(n - offset, 64 * 1024 * 1024));
        MPI_Recv(payload.data() + offset, chunk, MPI_CHAR, rank, 1, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        offset += chunk;
    }
    std::istringstream in(payload);
    std::string word;
    uint64_t count;
    while (in >> word >> count) counts[word] += count;
    if (!in.eof()) throw std::runtime_error("Payload MPI tidak valid");
}
```

**Kalimat untuk presentasi:** Receive merge menerima data dari satu rank dan menjumlahkan frekuensinya ke map rank nol. Penerimaan berlangsung per rank, sehingga waktu ini termasuk bagian agregasi MPI.


<a id="function-mpi-main"></a>

## 16. MPI::main

Sumber: [src/mpi_wordcount.cpp:34](../../src/mpi_wordcount.cpp#L34), baris 34–86.

**Tujuan:** Mengorkestrasi pemrosesan siklik per rank, validasi kolektif, pengumpulan statistik, dan agregasi pusat.

### Parameter

| Nama | Tipe | Makna |
|---|---|---|
| `argc` | `int` | Jumlah argumen; alamatnya juga diserahkan ke MPI_Init. |
| `argv` | `char**` | Argumen program; alamatnya diserahkan ke MPI_Init. |

**Keluaran:** int 0 setelah MPI_Finalize pada jalur sukses. Jalur catch memanggil MPI_Abort lalu memiliki return 1 yang biasanya tidak tercapai setelah abort.

### Alur kerja

1. MPI_Init; ambil rank dan size. Ketiga pemanggilan ini berada sebelum try.
2. Setiap rank membaca Options dan discover; barrier setelah discover masuk fase scan.
3. Buat map/Worker lokal; reserve dan siapkan buffer.
4. Proses file dengan i=rank; i<files.size(); i+=size.
5. Catat waktu lokal, lalu barrier sebelum compute_end milik tiap rank.
6. Allreduce errors; tolak jika jumlah error tidak nol.
7. Gather struct Worker sebagai MPI_BYTE ke rank 0.
8. Rank 0 receive_merge setiap rank nonzero, catat agg_end, ekspor, dan report. Rank lain menyerialisasi map sebagai teks dan send_payload.
9. Semua rank menuju Finalize. Exception std::exception dalam try dicetak dengan rank dan diikuti MPI_Abort.

**Error dan batas perilaku:** Error MPI di API tidak diperiksa melalui return code. MPI_Init/Comm_rank/Comm_size berada di luar try. Struktur Worker dikirim sebagai byte: dibutuhkan layout/ABI homogen; pengujian hanya satu host. Tidak ada broadcast daftar file, sehingga filesystem input harus konsisten untuk seluruh rank.

**Efek samping dan paralelisme:** Setiap proses memiliki memori sendiri. Gather hanya mengumpulkan statistik, bukan counts. Hitungan rank 0 sendiri sudah ada pada map tujuan. Agregasi meliputi reduksi error, gather, serialisasi/kirim/terima/merge, dan koordinasi yang teramati. MPI_Init dan Finalize berada di luar pipeline; pelepasan map rank nonzero terjadi saat scope berakhir, sehingga tidak termasuk kernel rank 0.

**Biaya:** Distribusi jumlah file siklik tidak menjamin ukuran byte atau waktu seimbang. Memori setiap rank mencakup vocabulary dan buffer; rank nonzero juga membuat payload teks, sedangkan rank 0 mengumpulkan vocabulary global.

### Kode asli

```cpp
int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);
    int rank = 0, size = 1;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);
    try {
        const auto o = wc::options(argc, argv);
        const auto begin = wc::Clock::now();
        const auto files = wc::discover(o.directory);
        MPI_Barrier(MPI_COMM_WORLD);
        const auto scan_end = wc::Clock::now();
        wc::Counts counts;
        wc::Worker local;
        local.cpu_start = sched_getcpu();
        const auto worker_start = wc::Clock::now();
        counts.reserve(200000);
        std::string buffer;
        for (size_t i = static_cast<size_t>(rank); i < files.size(); i += static_cast<size_t>(size))
            wc::process_file(files[i], buffer, counts, local);
        local.compute_sec = wc::seconds(worker_start, wc::Clock::now());
        local.cpu_end = sched_getcpu();
        MPI_Barrier(MPI_COMM_WORLD);
        const auto compute_end = wc::Clock::now();
        // Reduksi error, pengumpulan statistik, serialisasi, dan merge termasuk agregasi.
        uint64_t errors = 0;
        MPI_Allreduce(&local.errors, &errors, 1, MPI_UINT64_T, MPI_SUM, MPI_COMM_WORLD);
        if (errors) throw std::runtime_error("Pembacaan file MPI gagal; hasil ditolak");
        std::vector<wc::Worker> workers;
        if (rank == 0) workers.resize(size);
        // Worker adalah trivially copyable; pengujian dibatasi satu host/toolchain yang sama.
        MPI_Gather(&local, sizeof(wc::Worker), MPI_BYTE, rank == 0 ? workers.data() : nullptr,
                   sizeof(wc::Worker), MPI_BYTE, 0, MPI_COMM_WORLD);
        if (rank == 0) {
            for (int src = 1; src < size; ++src) receive_merge(src, counts);
            const auto agg_end = wc::Clock::now();
            wc::export_counts(counts, o.counts_path);
            const auto end = wc::Clock::now();
            wc::report("MPI", o, size, counts, workers, {wc::seconds(begin, scan_end),
                wc::seconds(scan_end, compute_end), wc::seconds(compute_end, agg_end),
                wc::seconds(agg_end, end), wc::seconds(begin, end)});
        } else {
            std::ostringstream out;
            for (const auto& kv : counts) out << kv.first << ' ' << kv.second << '\n';
            send_payload(out.str());
        }
        MPI_Finalize();
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "Rank " << rank << ": " << e.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }
}
```

**Kalimat untuk presentasi:** Main MPI membagi file berdasarkan rank. Setelah setiap proses selesai, error dijumlahkan bersama, statistik dikumpulkan, dan map rank lain dikirim ke rank nol. Implementasi ini memakai message passing, tetapi eksperimen yang tersedia tetap dijalankan di satu komputer.


## Identitas dan pemutakhiran dokumentasi

Source aktif kini dilengkapi komentar langsung pada setiap fungsi C++. Snapshot benchmark tetap menyimpan versi sebelum penambahan komentar. Nomor baris mengikuti sumber saat generator dijalankan. `FUNCTION_INDEX.json` menyimpan signature, rentang, kode asli, dan hash setiap file. `VERIFIKASI.json` mencatat pemeriksaan cakupan; `SHA256SUMS` mencakup artefak dokumentasi ini. Jika sumber berubah, bangun ulang dan periksa penjelasan manual agar tetap sesuai.

```bash
build/report-venv/bin/python scripts/build_code_documentation.py
```

Kode sumber dan binary tidak diubah. Dokumentasi menerangkan perilaku yang ada, termasuk batas parser, penanganan error, dan perbedaan cakupan timer.
