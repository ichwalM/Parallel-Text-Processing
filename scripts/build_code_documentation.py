#!/usr/bin/env python3
"""Generate Indonesian function documentation with verbatim, line-addressed source."""
from pathlib import Path
import hashlib, html, json, re
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'docs/kode'
FILES = ['src/wordcount.hpp', 'src/serial.cpp', 'src/openmp.cpp', 'src/mpi_wordcount.cpp']
SOURCES = {name: (ROOT/name).read_text() for name in FILES}
RECORDS = []

def entry(id, file, pattern, purpose, params, returns, steps, errors, effects, cost, spoken):
    RECORDS.append(dict(id=id, file=file, pattern=pattern, purpose=purpose, params=params, returns=returns, steps=steps, errors=errors, effects=effects, cost=cost, spoken=spoken))

entry('wc::seconds',FILES[0],r'inline double seconds\(',
 'Mengubah selisih dua titik waktu steady_clock menjadi detik bertipe double.',
 [('a','Clock::time_point','Awal interval.'),('b','Clock::time_point','Akhir interval.')],
 'double: durasi b − a dalam detik; dapat negatif jika urutan argumen terbalik.',
 ['Kurangi a dari b.','Konversi duration ke satuan detik pecahan melalui chrono::duration<double>.','Kembalikan count().'],
 'Tidak memvalidasi urutan a dan b. Tidak ada penanganan error khusus di fungsi ini.',
 'Tidak mengubah input. Dipanggil dari timer program dan timer worker; fungsi ini sendiri tidak melakukan sinkronisasi.',
 'Waktu dan memori tambahan O(1).',
 'Fungsi seconds mengubah selisih waktu menjadi detik. Sumber waktunya adalah steady clock, sehingga pengukuran durasi tidak mengikuti perubahan jam kalender.')
entry('wc::options',FILES[0],r'inline Options options\(',
 'Mengurai argumen command line menjadi Options yang dipakai ketiga executable.',
 [('argc','int','Jumlah argumen, termasuk nama executable.'),('argv','char**','Daftar argumen; argv[0] dilewati.'),('openmp','bool = false','Aktifkan worker posisi kedua, --schedule, dan --chunk untuk OpenMP.')],
 'Options berisi directory, counts_path, metrics_path, workers, chunk, dan schedule.',
 ['Mulai dengan nilai default dari struct Options.','Jika argumen awal tidak diawali --, gunakan sebagai directory.','Pada mode OpenMP, baca worker posisi berikutnya menggunakan stoi bila ada.','Baca opsi berpasangan: --counts dan --metrics; mode OpenMP juga menerima --schedule dan --chunk.','Tolak nilai opsi yang hilang, opsi tidak dikenal, worker/chunk nonpositif, dan schedule di luar static/dynamic/guided.','Bandingkan absolute path yang dinormalisasi secara leksikal agar counts dan metrics tidak menunjuk path leksikal yang sama.'],
 'Melempar runtime_error untuk pelanggaran yang diperiksa; stoi dapat melempar invalid_argument atau out_of_range. Penguraian bilangan tidak memeriksa seluruh karakter dikonsumsi: misalnya "4abc" dapat dibaca sebagai 4. Perbandingan path bukan pemeriksaan inode/hardlink atau resolusi symlink.',
 'Tidak menulis file. Default workers=4 tetap ada pada Serial/MPI, tetapi jumlah worker aktual Serial ditetapkan 1 dan MPI mengikuti communicator, bukan nilai default ini.',
 'Lintasan utama linear terhadap banyak argumen dan panjang string/path; Options menyimpan salinan string/path.',
 'Fungsi options membaca lokasi dataset dan opsi ekspor. Khusus OpenMP, fungsi ini juga membaca jumlah thread dan scheduling. MPI memperoleh jumlah proses dari mpirun, bukan dari argumen worker OpenMP.')
entry('wc::discover',FILES[0],r'inline std::vector<fs::path> discover\(',
 'Menemukan dan mengurutkan semua file regular berekstensi tepat .txt pada direktori input.',
 [('dir','const fs::path&','Direktori yang ditelusuri secara rekursif.')],
 'vector<fs::path> terurut untuk menjadi daftar pekerjaan deterministik.',
 ['Jalankan recursive_directory_iterator pada dir.','Simpan entry yang merupakan regular file dan berekstensi persis .txt.','Urutkan path memakai std::sort.','Tolak hasil kosong, lalu kembalikan daftar file.'],
 'Runtime_error jika tidak ada .txt. Kegagalan filesystem seperti direktori tidak ada atau izin penelusuran dapat melempar filesystem_error. Tidak ada skip_permission_denied atau opsi follow_directory_symlink yang diaktifkan.',
 'Hanya membaca metadata filesystem; tidak membaca isi buku. .TXT tidak sama dengan .txt. Setiap rank MPI menjalankannya sendiri sehingga daftar dan konten input harus terlihat sama oleh seluruh rank.',
 'Penelusuran O(D), penyortiran O(F log F) perbandingan path, memori O(F) path; D jumlah entry direktori dan F jumlah file terpilih.',
 'Discover membentuk daftar file yang akan diproses. Pengurutan penting agar pembagian file mengikuti urutan yang konsisten, terutama pada MPI yang membagi indeks secara siklik.')
entry('wc::process_file',FILES[0],r'inline void process_file\(',
 'Membaca satu file utuh, membentuk token ASCII, menyaring token, lalu menambahkan frekuensi ke map dan statistik worker.',
 [('path','const fs::path&','Lokasi satu file yang akan dibaca.'),('buffer','std::string&','Buffer baca yang dipakai ulang oleh satu worker.'),('counts','Counts&','Map frekuensi yang ditambahkan secara in-place.'),('w','Worker&','Statistik file, byte, token valid, dan error worker pemanggil.')],
 'void; hasil ditulis melalui counts, buffer, dan w.',
 ['Buka file dengan binary | ate; tellg memperoleh ukuran, lalu seekg kembali ke awal.','Resize buffer dan baca seluruh byte; file kosong tetap berhasil diproses.','Tambahkan w.files dan w.bytes setelah pembacaan berhasil.','Siapkan word dan lambda flush yang menambahkan token panjang ≥3 yang bukan stopword.','Huruf A–Z diubah menjadi a–z; a–z langsung ditambahkan; byte lain menjadi pemisah.','Panggil flush untuk token terakhir meskipun EOF tidak diakhiri newline.','Tangkap semua exception di dalam try dan tambahkan w.errors.'],
 'Error open/tellg/read maupun exception lain ditangkap catch (...), sehingga tidak dilempar ulang oleh fungsi. Caller wajib memeriksa w.errors. Counter/map mungkin sudah berubah jika error terjadi setelah pembacaan atau ketika counting; keseluruhan hasil kemudian harus ditolak, bukan dianggap sukses parsial.',
 'Tidak thread-safe bila counts, buffer, atau w dibagi untuk ditulis bersamaan. OpenMP menyediakan objek per thread; MPI menyediakan objek per proses. Non-ASCII menjadi pemisah byte, bukan dinormalisasi Unicode. Seluruh file berada dalam buffer, bukan streaming per blok.',
 'Secara rata-rata mendekati O(B) byte plus hashing token dengan unordered_map; kasus terburuk bergantung tabrakan hash. Memori meliputi kapasitas buffer file terbesar yang pernah dibaca worker, word, dan vocabulary lokal.',
 'Process file adalah inti yang dipakai semua paradigma. Fungsi ini membaca satu buku dan menghitung kata ke map lokal. Kesamaan fungsi ini membantu menjaga kontrak tokenisasi tetap sama meskipun pembagian pekerjaan berbeda.')
entry('lambda flush',FILES[0],r'auto flush = \[&\]\(\)',
 'Menyelesaikan token yang sudah terkumpul di variabel word.',[],
 'void; mengubah word, counts, dan w melalui capture [&].',
 ['Periksa panjang word minimal tiga karakter.','Cari word pada STOPWORDS dan lanjutkan hanya bila tidak ditemukan.','Tambahkan counts[word] dan w.words untuk token yang lolos.','Kosongkan word, termasuk ketika token dibuang.'],
 'Alokasi atau akses hash map dapat melempar; exception berada dalam try milik process_file dan menjadi penambahan w.errors.',
 'Lambda lokal milik satu pemanggilan process_file; dipanggil pada pemisah dan pada akhir buffer. Ini bukan fungsi global terpisah.',
 'Pencarian dan penambahan hash rata-rata konstan dalam jumlah entri, tetapi biaya hashing bergantung panjang token.',
 'Flush mengecek apakah satu kata layak dihitung. Setelah diproses, word selalu dikosongkan agar karakter berikutnya memulai token baru.')
entry('wc::check_workers',FILES[0],r'inline void check_workers\(',
 'Menolak hasil bila setidaknya satu worker mencatat kegagalan.',
 [('workers','const std::vector<Worker>&','Statistik seluruh worker yang akan diperiksa.')],
 'void ketika total errors nol.',
 ['Jumlahkan errors seluruh elemen workers.','Jika jumlahnya bukan nol, lempar runtime_error yang memuat jumlah kegagalan file.'],
 'Melempar runtime_error bila ada error; tidak memperbaiki atau mengulang file. Vector kosong sendiri tidak ditolak fungsi ini.',
 'Tidak mengubah workers. Dipakai sebelum ekspor pada Serial/OpenMP dan dipanggil lagi di report; MPI juga melakukan reduksi error kolektif sebelum pengiriman payload.',
 'Waktu O(P), memori tambahan O(1), P jumlah worker.',
 'Check workers adalah pagar validasi. Jika ada kegagalan, hasil tidak dilanjutkan sebagai tabel yang seolah-olah lengkap.')
entry('wc::merge',FILES[0],r'inline void merge\(',
 'Menambahkan frekuensi dari satu map lokal ke map global.',
 [('global','Counts&','Tujuan yang diperbarui.'),('local','const Counts&','Sumber frekuensi yang hanya dibaca.')],
 'void; global berubah, local tetap.',
 ['Iterasi setiap pasangan kata dan frekuensi pada local.','Akses global[kata], membuat entri nol bila belum ada.','Tambahkan frekuensi lokal ke entri global.'],
 'Tidak ada pengecekan overflow uint64_t; alokasi map dapat melempar exception. Bukan primitive atomik atau mekanisme penguncian.',
 'Pemanggil harus menjamin global tidak ditulis paralel oleh thread lain. Dalam OpenMP, pemanggilan berlangsung setelah region paralel. MPI memakai akumulasi sendiri di receive_merge.',
 'Rata-rata O(Ulokal) operasi map ditambah hashing karakter; global dapat tumbuh hingga vocabulary gabungan.',
 'Merge menjumlahkan frekuensi yang sama dari map berbeda. Pada OpenMP, tahap ini berjalan satu per satu setelah semua thread selesai.')
entry('wc::export_counts',FILES[0],r'inline void export_counts\(',
 'Menyimpan seluruh tabel frekuensi dalam format TSV kanonis yang dapat dibandingkan byte dan hash-nya.',
 [('counts','const Counts&','Map frekuensi akhir.'),('path','const fs::path&','Path keluaran; kosong berarti ekspor dilewati.')],
 'void; menulis file ketika path tidak kosong.',
 ['Jika path kosong, langsung return.','Bangun vector pointer ke setiap pasangan pada map agar tidak menyalin semua string.','Urutkan pointer berdasarkan kata melalui lambda pembanding.','Buka file binary dan tulis kata, TAB, frekuensi, LF tanpa header.','Tutup stream dan periksa status penulisan.'],
 'Melempar runtime_error bila open atau status setelah close gagal. Tidak membuat direktori induk dan tidak menulis secara atomik; file parsial dapat tersisa jika penulisan gagal.',
 'counts tidak diubah selama penyortiran; pointer valid selama map tidak dimutasi. Ekspor kanonis tidak bergantung urutan iterasi unordered_map. Hash dihitung runner Python, bukan fungsi ini.',
 'O(U log U) perbandingan kata dan O(U) pointer, ditambah panjang byte output; U jumlah kata unik.',
 'Export counts membuat hasil dapat diverifikasi. Semua kata diurutkan dan ditulis dengan format tetap, sehingga perbedaan urutan internal map tidak mengubah hash hasil.')
entry('lambda pembanding kata',FILES[0],r'\[\]\(auto a, auto b\)',
 'Membandingkan dua pointer pasangan map berdasarkan string kata untuk std::sort.',
 [('a','pointer ke Counts::value_type','Entri pertama.'),('b','pointer ke Counts::value_type','Entri kedua.')],
 'bool: true bila a->first lebih kecil secara leksikografis daripada b->first.',
 ['Dereferensi field first dari kedua pointer.','Kembalikan hasil perbandingan string dengan operator <.'],
 'Mengasumsikan pointer valid. Tidak menangani null pointer; semua pointer disiapkan export_counts dari entri map yang ada.',
 'Capture kosong; tidak mengubah entri maupun map.',
 'Satu perbandingan dapat membaca hingga panjang prefix bersama kedua kata.',
 'Lambda ini hanya menentukan urutan alfabet kata untuk ekspor. Ini tidak mengurutkan berdasarkan frekuensi dan bukan proses memilih Top sepuluh.')
entry('wc::report',FILES[0],r'inline void report\(',
 'Memvalidasi total token lalu mencetak metrik JSON ke stdout dan opsional ke file.',
 [('paradigm','const std::string&','Label internal Serial, OpenMP, atau MPI.'),('o','const Options&','Lokasi metrics serta schedule/chunk OpenMP.'),('requested','int','Worker yang diminta menurut pemanggil.'),('counts','const Counts&','Hasil frekuensi global.'),('workers','const std::vector<Worker>&','Statistik worker aktual.'),('t','const Timings&','Durasi fase yang sudah dihitung main.')],
 'void; menghasilkan satu objek JSON, tidak mengembalikan string JSON.',
 ['Panggil check_workers.','Jumlahkan files, bytes, dan words seluruh worker.','Jumlahkan semua frekuensi counts dan pastikan sama dengan total words worker.','Definisikan lambda write untuk menulis JSON dengan precision 12.','Jika metrics_path terisi, buka stream, write, tutup, dan periksa status.','Panggil write pada std::cout.'],
 'Runtime_error bila ada error worker, total frekuensi berbeda dari total token, atau file metrics gagal ditulis. Ini validasi konsistensi jumlah, bukan pengganti kesetaraan seluruh TSV. Status stdout tidak diperiksa eksplisit. String paradigm ditulis langsung tanpa escaping JSON umum; penggunaan saat ini memakai label internal tetap.',
 'Tidak mengubah counts/workers. actual_workers berasal dari ukuran vector. Menghitung kernel sebagai compute+aggregation; pipeline diambil dari t.pipeline. Tidak mengukur wall, menghitung speedup, atau membuat SHA-256.',
 'O(U+P), serta panjang JSON. Lambda writer dipanggil dua kali jika ekspor metrics aktif.',
 'Report mengubah hasil program menjadi metrik yang bisa dibaca runner. Fungsi ini memastikan jumlah seluruh frekuensi sama dengan token valid, kemudian menulis waktu fase dan statistik setiap worker.')
entry('lambda write',FILES[0],r'auto write = \[&\]\(std::ostream& out\)',
 'Menulis objek JSON metrik yang sama ke stream pilihan pemanggil.',
 [('out','std::ostream&','Tujuan penulisan; dapat berupa ofstream atau cout.')],
 'void; menambah data ke stream.',
 ['Tulis field tingkat atas, termasuk schema_version, paradigma, worker, volume data, dan durasi.','Pilih schedule menurut paradigma; chunk hanya dilaporkan untuk OpenMP.','Iterasi statistik worker dan pisahkan elemen dengan koma.','Tutup array workers dan objek JSON dengan newline.'],
 'Tidak memeriksa status stream sendiri. report memeriksa file metrics sesudah close; stdout tidak diperiksa eksplisit.',
 'Capture [&] membaca hasil agregasi dan parameter report; mengubah stream tujuan. Tidak memakai library serializer JSON.',
 'O(P) entri dan jumlah byte teks JSON.',
 'Writer dipakai ulang agar format JSON pada file metrics dan terminal berasal dari kode penulisan yang sama.')
entry('Serial::main',FILES[1],r'int main\(',
 'Mengorkestrasi pemrosesan sekuensial dan menghasilkan baseline.',
 [('argc','int','Jumlah argumen command line.'),('argv','char**','Nama program, directory, dan opsi ekspor.')],
 'int 0 bila sukses; 1 jika exception std::exception ditangkap.',
 ['Baca Options; ambil waktu begin; discover; simpan scan_end.','Buat Counts dan vector berisi satu Worker.','Catat CPU awal; reserve map; siapkan buffer.','Panggil process_file untuk setiap file secara berurutan.','Catat compute_end, durasi worker, dan CPU akhir.','Check workers; export counts; ambil end.','Report dengan aggregation=0; tangkap error ke stderr dan return 1.'],
 'Exception std::exception dari penguraian, filesystem, alokasi, ekspor, dan report ditangkap. Error proses file diterjemahkan oleh check_workers. Return 0 tidak berarti file counts ditulis bila --counts tidak diberikan.',
 'Satu worker dan satu map; tidak ada paralelisasi. check_workers sebelum ekspor termasuk fase sort/export menurut batas timer yang dipakai. report berjalan sesudah end, sehingga penulisan JSON tidak termasuk pipeline.',
 'Sejalan ukuran seluruh input dan vocabulary; buffer dipakai ulang lintas file. Tidak ada biaya agregasi map terpisah.',
 'Main Serial menjalankan seluruh tahapan pada satu alur. Waktu kernel menjadi pembanding bagi speedup implementasi OpenMP dan MPI pada cakupan dataset yang sama.')
entry('OpenMP::main',FILES[2],r'int main\(',
 'Mengatur runtime OpenMP, memproses file dengan map per thread, lalu menggabungkan hasil.',
 [('argc','int','Jumlah argumen command line.'),('argv','char**','Directory, worker posisi, serta opsi scheduling dan ekspor.')],
 'int 0 bila sukses; 1 jika std::exception ditangkap oleh catch di main.',
 ['Baca Options mode OpenMP; nonaktifkan dynamic team; set jumlah thread dan runtime schedule.','Static memakai chunk 0 pada omp_set_schedule; nilai --chunk positif tetap divalidasi parser tetapi tidak dipakai untuk scheduling static.','Discover file; buat vector maps dan workers berdasarkan jumlah yang diminta.','Masuk omp parallel; setiap thread memperoleh tid. omp single merekam jumlah thread aktual dan memiliki barrier implisit.','Reserve map lokal dan buffer; omp for schedule(runtime) nowait membagi file.','Catat durasi dan CPU tiap worker tanpa barrier loop akhir; region parallel tetap memiliki barrier akhir.','Resize worker aktual; periksa error; std::move map pertama lalu merge dan clear map thread lainnya.','Ekspor; report waktu scan/compute/agregasi/export/pipeline.'],
 'Error process_file disimpan per worker dan diperiksa setelah region. Exception sebelum/sesudah region ditangkap main. Exception seperti bad_alloc dari reserve di dalam region tidak dijamin dapat ditangani oleh catch di luar region OpenMP; kode tidak menyediakan penangkapan per thread untuk reserve tersebut.',
 'File list dibaca bersama, tetapi map/buffer/statistik ditulis per thread. Tidak ada critical pada loop merge: merge sekuensial setelah region. nowait hanya menghapus barrier pada akhir for, bukan barrier akhir region. clear map setelah merge termasuk agregasi.',
 'Compute bergantung distribusi input; tidak dijamin O(B/P). Memori: P map lokal yang dapat memuat kata sama, P buffer, daftar file, dan metadata; agregasi mengunjungi seluruh entri lokal.',
 'Main OpenMP membagi indeks file ke thread dan menjaga map masing-masing. Sesudah semua thread keluar dari region paralel, hasil digabungkan. Karena itu, fase compute bisa dipercepat sementara merge tetap menjadi pekerjaan sekuensial.')
entry('MPI::send_payload',FILES[3],r'static void send_payload\(',
 'Mengirim string hasil serialisasi map ke rank 0 menggunakan pesan panjang dan potongan data.',
 [('payload','const std::string&','Teks pasangan kata dan frekuensi yang dibuat rank nonzero.')],
 'void; mengirim pesan MPI, tidak menulis file.',
 ['Simpan panjang payload ke uint64_t n.','MPI_Send satu MPI_UINT64_T ke rank 0 dengan tag 0.','Selama offset<n, pilih potongan maksimal 64×1024×1024 byte.','Kirim MPI_CHAR dengan tag 1, kemudian tambah offset.'],
 'Tidak memeriksa return code MPI_Send secara eksplisit; perilaku kegagalan MPI juga mengikuti error handler runtime. Ukuran panjang pesan dikirim 64 bit, sedangkan count per potongan aman diturunkan ke int karena dibatasi 64 MiB.',
 'Blocking send: penyelesaiannya tidak menjamin receiver sudah menyelesaikan seluruh merge. Pemanggil harus memiliki pasangan receive yang sesuai. Payload kosong tetap mengirim pesan panjang, tanpa pesan data.',
 'Transfer O(L) byte dan sekitar ceil(L/64 MiB) pesan data + satu pesan panjang; string payload sudah dibangun di caller, tidak di-stream langsung dari map.',
 'Send payload mengirim panjang data lebih dahulu, kemudian isi dalam potongan maksimal 64 MiB. Cara ini menghindari konversi panjang seluruh payload menjadi satu count bertipe int.')
entry('MPI::receive_merge',FILES[3],r'static void receive_merge\(',
 'Menerima payload dari satu rank dan mengakumulasikan pasangan kata/frekuensi ke map rank 0.',
 [('rank','int','Rank sumber yang ditunggu.'),('counts','wc::Counts&','Map global pada rank 0 yang ditambah secara in-place.')],
 'void; counts diperbarui.',
 ['Terima panjang uint64_t dengan tag 0 dari rank tertentu.','Alokasikan string sepanjang n byte.','Terima potongan MPI_CHAR dengan tag 1 hingga n byte terpenuhi.','Buat istringstream; baca word dan count, kemudian tambahkan ke counts.','Setelah loop parser berhenti, lempar runtime_error jika stream tidak berada pada EOF.'],
 'Dapat melempar akibat alokasi atau pesan parse tidak valid yang terdeteksi. Return code MPI_Recv tidak diperiksa eksplisit. Pemeriksaan !eof() bukan validator format lengkap: payload terpotong pada EOF dapat lolos cek ini; validasi total token di report dan hash di runner menjadi pemeriksaan tambahan pada alur yang diuji.',
 'Blocking receive dari rank spesifik. Map berubah saat parsing, tanpa rollback jika kegagalan terjadi. Rank 0 menerima rank lain satu per satu. Bukan MPI_Reduce untuk map; seluruh payload rank disimpan di memori sebelum diurai.',
 'O(L) parsing ditambah operasi hash per entri; memori meliputi payload penuh dan representasi stream serta pertumbuhan map global.',
 'Receive merge menerima data dari satu rank dan menjumlahkan frekuensinya ke map rank nol. Penerimaan berlangsung per rank, sehingga waktu ini termasuk bagian agregasi MPI.')
entry('MPI::main',FILES[3],r'int main\(',
 'Mengorkestrasi pemrosesan siklik per rank, validasi kolektif, pengumpulan statistik, dan agregasi pusat.',
 [('argc','int','Jumlah argumen; alamatnya juga diserahkan ke MPI_Init.'),('argv','char**','Argumen program; alamatnya diserahkan ke MPI_Init.')],
 'int 0 setelah MPI_Finalize pada jalur sukses. Jalur catch memanggil MPI_Abort lalu memiliki return 1 yang biasanya tidak tercapai setelah abort.',
 ['MPI_Init; ambil rank dan size. Ketiga pemanggilan ini berada sebelum try.','Setiap rank membaca Options dan discover; barrier setelah discover masuk fase scan.','Buat map/Worker lokal; reserve dan siapkan buffer.','Proses file dengan i=rank; i<files.size(); i+=size.','Catat waktu lokal, lalu barrier sebelum compute_end milik tiap rank.','Allreduce errors; tolak jika jumlah error tidak nol.','Gather struct Worker sebagai MPI_BYTE ke rank 0.','Rank 0 receive_merge setiap rank nonzero, catat agg_end, ekspor, dan report. Rank lain menyerialisasi map sebagai teks dan send_payload.','Semua rank menuju Finalize. Exception std::exception dalam try dicetak dengan rank dan diikuti MPI_Abort.'],
 'Error MPI di API tidak diperiksa melalui return code. MPI_Init/Comm_rank/Comm_size berada di luar try. Struktur Worker dikirim sebagai byte: dibutuhkan layout/ABI homogen; pengujian hanya satu host. Tidak ada broadcast daftar file, sehingga filesystem input harus konsisten untuk seluruh rank.',
 'Setiap proses memiliki memori sendiri. Gather hanya mengumpulkan statistik, bukan counts. Hitungan rank 0 sendiri sudah ada pada map tujuan. Agregasi meliputi reduksi error, gather, serialisasi/kirim/terima/merge, dan koordinasi yang teramati. MPI_Init dan Finalize berada di luar pipeline; pelepasan map rank nonzero terjadi saat scope berakhir, sehingga tidak termasuk kernel rank 0.',
 'Distribusi jumlah file siklik tidak menjamin ukuran byte atau waktu seimbang. Memori setiap rank mencakup vocabulary dan buffer; rank nonzero juga membuat payload teks, sedangkan rank 0 mengumpulkan vocabulary global.',
 'Main MPI membagi file berdasarkan rank. Setelah setiap proses selesai, error dijumlahkan bersama, statistik dikumpulkan, dan map rank lain dikirim ke rank nol. Implementasi ini memakai message passing, tetapi eksperimen yang tersedia tetap dijalankan di satu komputer.')

# Brace scanner ignores comments and quoted literals; source has no C++ raw strings.
def closing_brace(text, start):
    level=0; i=start; state='code'
    while i<len(text):
        c=text[i]; n=text[i:i+2]
        if state=='line':
            if c=='\n': state='code'
        elif state=='block':
            if n=='*/': state='code';i+=1
        elif state in ['"', "'"]:
            if c=='\\': i+=1
            elif c==state: state='code'
        elif n=='//': state='line';i+=1
        elif n=='/*': state='block';i+=1
        elif c in ['"', "'"]: state=c
        elif c=='{': level+=1
        elif c=='}':
            level-=1
            if level==0:return i+1
        i+=1
    raise ValueError('Unbalanced source')

def enrich(rec):
    src=SOURCES[rec['file']]; matches=list(re.finditer(rec['pattern'],src)); assert len(matches)==1,(rec['id'],matches)
    start=matches[0].start(); opening=src.index('{',matches[0].end()); end=closing_brace(src,opening)
    # Lambda comparator begins inside a line; other definitions begin at the matched token.
    rec['code']=src[start:end]
    rec['line_start']=src.count('\n',0,start)+1;rec['line_end']=src.count('\n',0,end)+1
    rec['anchor']='function-'+re.sub('[^a-z0-9]+','-',rec['id'].lower()).strip('-')
    rec['signature']=src[start:opening].strip()
    rec['source_sha256']=hashlib.sha256(src.encode()).hexdigest()

INTRO='''# Dokumentasi source code — Parallel Text Processing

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

'''


def build():
    OUT.mkdir(parents=True,exist_ok=True)
    for rec in RECORDS: enrich(rec)
    md=[INTRO,'| Simbol | File | Baris |\n|---|---|---|']
    for rec in RECORDS:md.append(f"| [{rec['id']}](#{rec['anchor']}) | `{rec['file']}` | {rec['line_start']}–{rec['line_end']} |")
    cards=[]
    for i,rec in enumerate(RECORDS,1):
        link=f"../../{rec['file']}#L{rec['line_start']}"
        parts=[f"\n<a id=\"{rec['anchor']}\"></a>\n\n## {i:02}. {rec['id']}\n",f"Sumber: [{rec['file']}:{rec['line_start']}]({link}), baris {rec['line_start']}–{rec['line_end']}.\n",f"**Tujuan:** {rec['purpose']}\n",'### Parameter\n']
        if rec['params']:
            parts+=['| Nama | Tipe | Makna |','|---|---|---|']+[f'| `{n}` | `{t}` | {desc} |' for n,t,desc in rec['params']]
        else:parts+=['Tidak ada parameter eksplisit; lihat capture dan efek samping.']
        parts += [f"\n**Keluaran:** {rec['returns']}\n",'### Alur kerja\n']+[f'{j}. {s}' for j,s in enumerate(rec['steps'],1)]
        parts += [f"\n**Error dan batas perilaku:** {rec['errors']}\n",f"**Efek samping dan paralelisme:** {rec['effects']}\n",f"**Biaya:** {rec['cost']}\n",'### Kode asli\n','```cpp',rec['code'],'```',f"\n**Kalimat untuk presentasi:** {rec['spoken']}\n"]
        md.extend(parts)
        params=''.join(f'<tr><td><code>{html.escape(n)}</code></td><td><code>{html.escape(t)}</code></td><td>{html.escape(d)}</td></tr>' for n,t,d in rec['params'])
        code=''.join(f'<span class="code-line"><span class="ln">{rec["line_start"]+j}</span>{html.escape(line)}</span>' for j,line in enumerate(rec['code'].splitlines()))
        body=f'<article id="{rec["anchor"]}" data-search="{html.escape(rec["id"]+" "+rec["file"]+" "+rec["purpose"],quote=True)}"><p class="eyebrow">{html.escape(rec["file"])} · baris {rec["line_start"]}–{rec["line_end"]}</p><h2>{i:02}. {html.escape(rec["id"])}</h2><p>{html.escape(rec["purpose"])}</p><h3>Parameter</h3>'
        body += '<table><tr><th>Nama</th><th>Tipe</th><th>Makna</th></tr>'+params+'</table>' if params else '<p>Tidak ada parameter eksplisit; perhatikan capture.</p>'
        body+=f'<p><b>Keluaran:</b> {html.escape(rec["returns"])}</p><h3>Alur kerja</h3><ol>'+''.join('<li>'+html.escape(t)+'</li>' for t in rec['steps'])+'</ol>'
        for title,key in [('Error dan batas perilaku','errors'),('Efek samping dan paralelisme','effects'),('Biaya','cost')]:body+=f'<p><b>{title}:</b> {html.escape(rec[key])}</p>'
        body+=f'<h3>Kode asli</h3><pre><code>{code}</code></pre><blockquote><b>Kalimat untuk presentasi</b><p>{html.escape(rec["spoken"])}</p></blockquote></article>'
        cards.append(body)
    md += ['\n## Identitas dan pemutakhiran dokumentasi\n','Source aktif kini dilengkapi komentar langsung pada setiap fungsi C++. Snapshot benchmark tetap menyimpan versi sebelum penambahan komentar. Nomor baris mengikuti sumber saat generator dijalankan. `FUNCTION_INDEX.json` menyimpan signature, rentang, kode asli, dan hash setiap file. `VERIFIKASI.json` mencatat pemeriksaan cakupan; `SHA256SUMS` mencakup artefak dokumentasi ini. Jika sumber berubah, bangun ulang dan periksa penjelasan manual agar tetap sesuai.\n','```bash','build/report-venv/bin/python scripts/build_code_documentation.py','```','\nKode sumber dan binary tidak diubah. Dokumentasi menerangkan perilaku yang ada, termasuk batas parser, penanganan error, dan perbedaan cakupan timer.']
    (OUT/'DOKUMENTASI_SOURCE.md').write_text('\n'.join(md)+'\n')
    # Full source appendix preserves the entire file, including includes, declarations and pragmas.
    full=['# Source lengkap dengan nomor baris\n','Seluruh kode berikut diambil verbatim dari empat file src; nomor baris ditampilkan oleh viewer HTML dan metadata indeks.\n']
    for file,source in SOURCES.items():full.extend([f'## {file}\n',f'SHA-256: `{hashlib.sha256(source.encode()).hexdigest()}`\n','```cpp',source.rstrip('\n'),'```',''])
    (OUT/'SOURCE_LENGKAP.md').write_text('\n'.join(full))
    (OUT/'FUNCTION_INDEX.json').write_text(json.dumps(RECORDS,ensure_ascii=False,indent=2)+'\n')
    nav=''.join(f'<a href="#{r["anchor"]}">{html.escape(r["id"])}</a>' for r in RECORDS)
    source_html=''
    for file,source in SOURCES.items():
        lines=''.join(f'<span class="code-line"><span class="ln">{j}</span>{html.escape(line)}</span>' for j,line in enumerate(source.splitlines(),1))
        source_html+=f'<details><summary>{file} — {len(source.splitlines())} baris</summary><pre><code>{lines}</code></pre></details>'
    page='''<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Dokumentasi kode · Kelompok 7</title><style>
:root{--navy:#122359;--paper:#f9f8f6;--red:#c83e2b}*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:#202020;font:17px/1.65 system-ui,sans-serif}aside{position:fixed;top:0;bottom:0;width:290px;padding:25px;background:var(--navy);color:white;overflow:auto}aside a{display:block;color:#fff;padding:6px 0;font-size:14px;text-decoration:none}aside input{width:100%;padding:12px;border:0;border-radius:5px;font:inherit}main{max-width:1180px;margin-left:290px;padding:45px 50px}h1,h2,h3{color:var(--navy);line-height:1.3}h1{font-size:40px}h2{font-size:29px}article{padding:25px 0 45px;border-bottom:1px solid #dcd8d0;scroll-margin-top:20px}article[hidden]{display:none}.eyebrow{color:var(--red);font:14px ui-monospace,monospace}table{table-layout:fixed;overflow-wrap:anywhere;border-collapse:collapse;width:100%;margin:20px 0;font-size:15px}td,th{border-bottom:1px solid #ddd;text-align:left;padding:10px;vertical-align:top}th{color:var(--navy)}pre{background:#1e1e1e;color:#d4d4d4;padding:20px 12px;overflow:auto;border-radius:7px;font:13px/1.6 ui-monospace,Consolas,monospace;tab-size:4}.code-line{display:block;min-height:1.6em}.ln{display:inline-block;color:#858585;width:48px;user-select:none;text-align:right;margin-right:18px}blockquote{border-left:4px solid var(--red);margin:25px 0;padding:15px 22px;background:#eeece8}details{margin:20px 0}summary{cursor:pointer;color:var(--navy);font-weight:700}.muted{color:#57534e}button{padding:10px;border:0;background:var(--red);color:white;border-radius:5px;cursor:pointer}@media(max-width:900px){aside{position:static;width:100%;max-height:340px}main{margin:0;padding:25px}h1{font-size:30px}}@media print{aside,button{display:none}main{margin:0;padding:0;max-width:none}article[hidden]{display:block}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;color:black;font-size:9px}article{break-before:page}}
</style><aside><h2 style="color:white">Kelompok 7</h2><p>Dokumentasi setiap fungsi</p><input id="q" type="search" placeholder="Cari nama, file, atau peran…" aria-label="Cari fungsi"><p id="count" aria-live="polite">16 callable</p>NAV<a href="#source-lengkap">Source lengkap</a><a href="DOKUMENTASI_SOURCE.md">Panduan teknis lengkap (MD)</a><a href="DOKUMENTASI_SOURCE.docx">Unduh Word</a></aside><main><header><p class="eyebrow">PARALLEL TEXT PROCESSING · SOURCE ASLI</p><h1>Memahami setiap fungsi,<br>dari input sampai agregasi.</h1><p>Empat file C++ · 13 fungsi bernama/entry point · 3 lambda. Kode ditampilkan langsung dari berkas sumber, dengan nomor baris dan dokumentasi parameter, keluaran, alur, serta batas perilakunya.</p><p class="muted">Panduan lengkap juga memuat struktur data, CLI, timer, JSON, dan protokol MPI. Penjelasan untuk dibacakan tersedia di setiap bagian.</p><button onclick="window.print()">Cetak dokumentasi fungsi</button></header>CARDS<section id="source-lengkap"><h2>Source lengkap</h2><p>Seluruh isi asli, termasuk include, tipe, dan pragma. Buka file yang ingin dibaca.</p>SOURCE</section></main><script>const q=document.querySelector('#q');q.addEventListener('input',()=>{let n=0;for(const el of document.querySelectorAll('article')){el.hidden=!el.textContent.toLowerCase().includes(q.value.toLowerCase());if(!el.hidden)n++;}document.querySelector('#count').textContent=n+' callable ditampilkan';});</script></html>'''
    (OUT/'index.html').write_text(page.replace('NAV',nav).replace('CARDS',''.join(cards)).replace('SOURCE</section>',source_html+'</section>'))
    write_docx('\n'.join(md))
    audit()
    (OUT/'README.md').write_text('''# Dokumentasi kode Kelompok 7

- [Baca dokumentasi fungsi di browser](index.html): pencarian lokal, kode asli bernomor baris, dan naskah penjelasan.
- [Panduan lengkap Markdown](DOKUMENTASI_SOURCE.md): struktur data, CLI, timer, JSON, protokol MPI, serta 16 callable.
- [Versi Word](DOKUMENTASI_SOURCE.docx): dapat dicetak atau diberi catatan.
- [Seluruh source asli](SOURCE_LENGKAP.md): isi empat file tanpa pengubahan kode.
- [Indeks terstruktur](FUNCTION_INDEX.json): signature, nomor baris, hash, dan penjelasan.
- [Hasil pemeriksaan](VERIFIKASI.json): cakupan seluruh fungsi/lambda dan identitas sumber.

Bangun ulang dari root proyek: `build/report-venv/bin/python scripts/build_code_documentation.py`. Dependensi dokumen Word: python-docx di report-venv. HTML berjalan lokal tanpa CDN, server, atau plugin. Dokumentasi tidak mengubah sumber atau paket benchmark. Jika sumber berubah, periksa kembali penjelasan manual sebelum membangun ulang.
''')
    files=sorted(p for p in OUT.iterdir() if p.is_file() and p.name!='SHA256SUMS')
    (OUT/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in files))
    print('PASS: documentation for 13 named functions and 3 lambdas in 4 source files')


def write_docx(markdown):
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    doc=Document();section=doc.sections[0];section.top_margin=section.bottom_margin=Inches(.7)
    normal=doc.styles['Normal'];normal.font.name='Arial';normal.font.size=Pt(10);normal.paragraph_format.space_after=Pt(6)
    code_style=doc.styles.add_style('Source Code',1);code_style.font.name='Consolas';code_style.font.size=Pt(7.5);code_style.font.color.rgb=RGBColor.from_string('122359');code_style.paragraph_format.space_after=Pt(0)
    section.header.paragraphs[0].text='KELOMPOK 7 · DOKUMENTASI FUNGSI SOURCE CODE'
    code=False;table_rows=[]
    def clean(t):return re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',t).replace('**','').replace('`','')
    def flush_table():
        if not table_rows:return
        rows=[row for row in table_rows if not re.match(r'^\|[\s:|\-]+\|$',row)]
        tab=doc.add_table(rows=0,cols=len(rows[0].strip('|').split('|')));tab.style='Light Shading Accent 1'
        for row in rows:
            cells=tab.add_row().cells
            for cell,value in zip(cells,row.strip('|').split('|')):cell.text=clean(value.strip())
        table_rows.clear()
    for line in markdown.splitlines():
        if line.startswith('```'):
            flush_table();code=not code;continue
        if code:
            doc.add_paragraph(line,style='Source Code');continue
        if line.startswith('|'):
            table_rows.append(line);continue
        flush_table()
        if re.match(r'<a id=',line):continue
        if line.startswith('#'):
            level=len(line)-len(line.lstrip('#'));title=line[level:].strip()
            if level==2 and re.match(r'\d+\.',title):doc.add_page_break()
            doc.add_heading(clean(title),level=min(level-1,3))
        elif line.strip():doc.add_paragraph(clean(line))
    flush_table();doc.save(OUT/'DOKUMENTASI_SOURCE.docx')



def cpp_tokens(source):
    """Compare active source to the tested snapshot, preserving string literals."""
    pattern = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*[\s\S]*?\*/|\s+|[^\s]', re.M)
    return [m.group() for m in pattern.finditer(source)
            if not m.group().isspace() and not m.group().startswith(('//', '/*'))]


def audit():
    # Independent inventory pattern: every top-level named definition plus every lambda expression.
    found=[]
    named_pattern=r'^(?:inline|static|int)\s+(?:[^\n{]*?\s+)?([A-Za-z_]\w*)\([^;]*?\)\s*\{'
    for file,src in SOURCES.items():
        for m in re.finditer(named_pattern,src,re.M):found.append((file,src.count('\n',0,m.start())+1))
    documented=[(r['file'],r['line_start']) for r in RECORDS if not r['id'].startswith('lambda')]
    assert sorted(found)==sorted(documented),(found,documented)
    lambdas=[]
    for file,src in SOURCES.items():
        for m in re.finditer(r'\[(?:&)?\]\([^)]*\)\s*\{',src):lambdas.append((file,src.count('\n',0,m.start())+1))
    documented_lambdas=[(r['file'],r['line_start']) for r in RECORDS if r['id'].startswith('lambda')]
    assert sorted(lambdas)==sorted(documented_lambdas),(lambdas,documented_lambdas)
    for r in RECORDS:
        assert r['code'] in SOURCES[r['file']]
        assert all(r[field] for field in ['purpose','returns','steps','errors','effects','cost','spoken'])
    from lxml import html as html_parser
    from docx import Document
    page=html_parser.fromstring((OUT/'index.html').read_text())
    doc_text='\n'.join(p.text for p in Document(OUT/'DOKUMENTASI_SOURCE.docx').paragraphs)
    assert len(page.xpath('//article'))==len(RECORDS)
    for rec in RECORDS:
        article=page.get_element_by_id(rec['anchor']); extracted=[]
        for span in article.xpath('.//span[@class="code-line"]'):
            ln=span.find('span'); tail=ln.tail or '';span.remove(ln);span.text=(span.text or '')+tail
            extracted.append(span.text_content())
        assert '\n'.join(extracted)==rec['code']
        assert rec['code'] in doc_text and rec['spoken'] in doc_text and rec['purpose'] in doc_text
    assert len(page.xpath('//section[@id="source-lengkap"]/details'))==len(FILES)
    hashes={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES}
    assert all(hashes[f]==hashlib.sha256(src.encode()).hexdigest() for f,src in SOURCES.items())
    snapshot=ROOT/'statistic/runs/2026-11-30-pg19/source_snapshot'
    matches={f:(snapshot/f).exists() and (snapshot/f).read_bytes()==(ROOT/f).read_bytes() for f in FILES}
    comments_only={f:(snapshot/f).exists() and cpp_tokens((snapshot/f).read_text())==cpp_tokens((ROOT/f).read_text()) for f in FILES}
    report=dict(code_tokens_match_benchmark_snapshot=comments_only,named_functions=len(found),lambdas=len(lambdas),source_files=len(FILES),all_callables_documented=True,all_snippets_verbatim=True,all_sections_have_contract_flow_errors_and_presenter_notes=True,source_unchanged_during_generation=True,html_and_word_snippets_verified=True,word_presenter_explanations_verified=True,source_sha256=hashes,matches_benchmark_snapshot=matches,scope='All C++ application code in src/. Python scripts and tests are supporting tools, not part of this function inventory.')
    (OUT/'VERIFIKASI.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':build()
