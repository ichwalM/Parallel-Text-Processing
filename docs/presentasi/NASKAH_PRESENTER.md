# Naskah presenter — Parallel Text Processing, Kelompok 7

Naskah ini dapat dibaca langsung. Kalimat dalam tanda kurung siku adalah petunjuk gerak atau demonstrasi dan tidak perlu dibacakan. Sesuaikan salam dengan waktu presentasi. Target sekitar 22–26 menit dengan jeda penjelasan, ditambah demo sekitar 3 menit. Slide 26–28 merupakan lampiran: gunakan hanya jika diperlukan saat tanya jawab.

Untuk membaca catatan di PowerPoint, buka tab **Slide Show**, aktifkan **Use Presenter View**, lalu mulai presentasi. Saat memakai proyektor, pilih mode layar **Extend/Perluas** dan pastikan proyektor hanya menampilkan slide. Catatan tampil pada layar presenter. Jika hanya memakai satu layar, buka panel **Notes/Catatan** untuk latihan, atau baca dokumen naskah ini dari perangkat lain.

## Slide 01 — Parallel Text Processing

[Durasi: ±50 detik. Tatap audiens sebelum mulai.]

Assalamu’alaikum warahmatullahi wabarakatuh. Selamat pagi atau siang, Bapak/Ibu dosen serta teman-teman. Kami dari Kelompok 7, kelas A3, akan mempresentasikan proyek Parallel Text Processing, yaitu penghitungan frekuensi kata menggunakan Serial, OpenMP, dan MPI.

Pertanyaan utama kami adalah: seberapa besar waktu pemrosesan dapat dipersingkat ketika pekerjaan dibagi ke beberapa worker? Untuk menjawabnya, kami menggunakan korpus PG-19 berisi 28.752 file dengan ukuran sekitar 10,93 GiB. Seluruh eksperimen, termasuk MPI, dilakukan pada satu komputer. Jadi, hasil yang kami sampaikan menggambarkan performa lokal pada mesin pengujian tersebut.

Sebagai pembuka, kami jelaskan terlebih dahulu urutan pembahasannya.

## Slide 02 — Dari kebenaran hasil ke performa

[Durasi: ±45 detik. Tunjuk tiga bagian alur.]

Presentasi kami dibagi menjadi tiga bagian. Pertama, kami menjelaskan tugas yang diselesaikan, dataset yang dipakai, dan cara pekerjaan dibagi pada ketiga program.

Kedua, kami membahas pengujian. Di sini, kami memastikan bahwa hasil perhitungan benar dan sama sebelum membandingkan kecepatannya. Setelah itu, kami menjelaskan konfigurasi worker dan cara mengukur waktu.

Ketiga, kami membaca hasil eksperimen: waktu eksekusi, speedup, efisiensi, dan pengaruh scheduling. Kami juga menunjukkan batas kesimpulan agar angka yang diperoleh tidak digeneralisasi ke semua perangkat.

Sekarang, kita mulai dari aturan pengolahan teks yang digunakan bersama.

## Slide 03 — Satu kontrak pemrosesan untuk tiga program

[Durasi: ±60 detik. Beri penekanan pada aturan yang sama.]

Agar perbandingan adil, ketiga program memakai aturan pengolahan teks yang sama. Program mencari file berekstensi titik txt secara rekursif, lalu mengurutkan daftar path-nya.

Token hanya dibentuk dari huruf ASCII, kemudian diubah menjadi huruf kecil. Angka, tanda baca, dan karakter non-ASCII menjadi pemisah. Token yang kurang dari tiga huruf serta 125 stopwords dibuang. Contohnya, teks “Hello, HELLO!” menghasilkan kata hello dengan frekuensi dua.

Frekuensi disimpan dengan bilangan unsigned 64 bit. Untuk validasi, seluruh tabel kata diurutkan dan diekspor menjadi TSV dengan format yang sama. Jadi, yang berbeda antarpogram adalah pembagian pekerjaannya, sedangkan aturan hasilnya tetap sama.

Berikutnya, kami jelaskan pembagian pekerjaan tersebut.

## Slide 04 — Map lokal, kemudian agregasi akhir

[Durasi: ±70 detik. Tunjuk setiap baris tabel.]

Pada program Serial, file dibaca satu per satu dan semua frekuensi masuk ke satu map.

Pada OpenMP, pekerjaan dibagi ke beberapa thread. Setiap thread memiliki map lokal, sehingga tidak perlu mengubah map global secara bersamaan saat menghitung kata. Konfigurasi utamanya memakai dynamic scheduling dengan chunk empat. Setelah region paralel selesai, map lokal digabungkan secara sekuensial.

Pada MPI, setiap proses memiliki memori sendiri. Rank r mengerjakan indeks file r, kemudian r ditambah jumlah proses, dan seterusnya. Semua rank melihat daftar file yang sama. Hasil lokal kemudian dikirim sebagai payload teks dan digabungkan oleh rank nol.

Walaupun MPI mendukung penggunaan lintas mesin, pada pengujian ini semua proses tetap dijalankan di localhost. Selanjutnya, kami jelaskan ukuran inputnya.

## Slide 05 — Tokenisasi dan filter kata

[Durasi: ±50 detik. Tunjuk lambda flush dan loop karakter pada tangkapan VS Code.]

Ini adalah tangkapan langsung file wordcount.hpp di VS Code. Pada bagian flush, program memeriksa panjang kata minimal tiga huruf dan memastikan kata tersebut tidak masuk daftar stopwords. Jika lolos, frekuensi kata dan jumlah token valid ditambah.

Di bawahnya, loop membaca karakter dari buffer. Huruf kapital ASCII diubah menjadi huruf kecil, sedangkan huruf kecil langsung ditambahkan ke kata. Karakter lain memicu penyelesaian token. Setelah loop, sisa kata terakhir juga diproses.

Fungsi ini dipakai bersama oleh Serial, OpenMP, dan MPI. Artinya, kita membandingkan pembagian kerja yang berbeda dengan aturan tokenisasi yang sama.

## Slide 06 — Serial: baseline satu alur

[Durasi: ±45 detik. Tunjuk workers(1) dan loop process_file.]

Pada file serial.cpp, kita dapat melihat bahwa program menyiapkan satu map counts dan satu worker. Loop kemudian mengambil setiap path dalam daftar files dan memanggil process_file secara berurutan.

Semua hasil masuk ke map yang sama karena hanya ada satu alur pengolahan. Setelah pekerjaan selesai, program mencatat waktu, memeriksa error, dan mengekspor tabel hasil.

Implementasi ini menjadi baseline untuk menghitung speedup. Baseline tetap melakukan tokenisasi dan ekspor dengan kontrak yang sama seperti implementasi paralel, sehingga hasilnya dapat dibandingkan.

## Slide 07 — OpenMP: thread dan map lokal

[Durasi: ±60 detik. Tunjuk pragma parallel, tid, dan maps[tid].]

Pada file openmp.cpp, pragma omp parallel membentuk region paralel. Setiap thread mengambil identitasnya melalui omp_get_thread_num, lalu menggunakan identitas tersebut untuk mengakses map lokalnya.

Pragma omp for schedule runtime membagi iterasi file berdasarkan pengaturan scheduling yang sebelumnya dipilih. Dalam konfigurasi utama, pengaturannya adalah dynamic dengan chunk empat.

Perhatikan pemanggilan process_file: hasil masuk ke maps dengan indeks tid, bukan langsung ke satu map global. Karena setiap thread menghitung pada map masing-masing, pembaruan frekuensi saat compute tidak saling menimpa. Bagian nowait membuat pencatatan waktu lokal tidak menunggu barrier loop, sedangkan akhir region paralel tetap menunggu semua thread selesai.

## Slide 08 — OpenMP: merge setelah region paralel

[Durasi: ±50 detik. Tunjuk kurung penutup region dan loop merge.]

Bagian ini melanjutkan kode OpenMP yang tadi. Setelah region paralel berakhir, program memeriksa worker, lalu memindahkan map pertama ke counts menggunakan std move.

Berikutnya, loop menggabungkan map thread lain satu per satu melalui fungsi merge dan membersihkan map lokal tersebut. Jadi, pada kode asli ini, penggabungan dilakukan secara sekuensial setelah pekerjaan paralel selesai.

Waktu setelah compute sampai agg_end dicatat sebagai agregasi. Hubungannya dengan hasil eksperimen adalah bahwa fase penggabungan ini tetap perlu dibayar ketika jumlah thread bertambah, meskipun fase compute menjadi lebih singkat.

## Slide 09 — MPI: pembagian file secara siklik

[Durasi: ±55 detik. Tunjuk nilai awal rank dan penambahan size pada loop.]

Pada MPI, pembagian tugas terlihat langsung di loop ini. Indeks awal adalah rank, kemudian setiap iterasi menambah indeks sebesar size, yaitu jumlah proses.

Sebagai contoh, jika ada empat proses, rank nol mengerjakan indeks nol, empat, delapan, dan seterusnya. Rank satu mengerjakan satu, lima, sembilan, dan seterusnya. Setiap proses memiliki map counts sendiri dan membaca file yang menjadi bagiannya.

Setelah compute lokal dicatat, MPI Barrier menyelaraskan akhir fase compute. Selanjutnya, MPI Allreduce menjumlah error dari seluruh rank. Jika ada kegagalan membaca file, hasil ditolak. Dengan demikian, program tidak menerima hasil yang ternyata kehilangan sebagian input.

## Slide 10 — MPI: penggabungan hasil di rank 0

[Durasi: ±55 detik. Tunjuk if rank nol dan cabang else.]

Pada tahap ini, MPI Gather mengumpulkan statistik worker. Perintah tersebut bukan penggabungan tabel frekuensi kata. Penggabungan kata terlihat pada cabang rank nol, yang memanggil receive_merge untuk setiap rank lainnya.

Pada cabang else, setiap rank menuliskan pasangan kata dan frekuensi ke stream teks, kemudian mengirimkannya melalui send_payload. Rank nol menerima payload dan mengakumulasikan frekuensi ke map hasilnya.

Setelah seluruh hasil digabungkan, rank nol mencatat batas agregasi, mengekspor counts, dan melaporkan metrik waktu. Inilah bagian kode yang berkaitan dengan biaya serialisasi, pengiriman, serta merge pada eksperimen MPI.

Setelah melihat implementasi aslinya, berikutnya kami menjelaskan dataset dan skenario pengujiannya.

## Slide 11 — Dua scope, ukuran input tetap per scope

[Durasi: ±60 detik. Bedakan sampel dan korpus penuh.]

Kami memakai dua cakupan pengujian. Yang pertama adalah sampel sebanyak 512 file, berukuran sekitar 221,95 MiB. Sampel dipilih secara terstratifikasi berdasarkan ukuran file, menggunakan seed tetap dan memasukkan file berukuran minimum serta maksimum.

Cakupan kedua adalah seluruh korpus, yaitu 28.752 file dengan ukuran sekitar 10,93 GiB. Setelah penyaringan kata, korpus penuh menghasilkan sekitar 880 juta token valid. Token valid berarti jumlah kemunculan kata yang lolos filter, bukan jumlah kata unik.

Dalam setiap cakupan, ukuran input dibuat tetap ketika jumlah worker ditambah. Ini yang kami gunakan untuk mengamati strong scaling. Sampel membantu membandingkan perilaku pada input lebih kecil, tetapi tidak kami klaim mewakili seluruh karakteristik linguistik korpus.

## Slide 12 — Lingkungan uji dicatat, bukan diasumsikan

[Durasi: ±60 detik. Tunjuk CPU, build, lalu kontrol.]

Eksperimen berjalan pada Intel Core i7-14700HX dengan 20 core dan 28 logical CPU, serta RAM sekitar 15,32 GiB. Karena prosesor ini memiliki susunan core yang tidak seluruhnya identik, jumlah worker tidak otomatis berarti jumlah core fisik dengan kemampuan yang sama.

Program dikompilasi menggunakan GCC 13.3, standar C++17, dan optimasi O dua. OpenMP memakai flag fopenmp, sedangkan runtime MPI yang tercatat adalah Open MPI 4.1.6.

Konfigurasi dijalankan bergiliran. Binding dinonaktifkan dan cache dikelola oleh sistem operasi. Komputer juga masih digunakan sebagai desktop. Kondisi tersebut perlu disebutkan karena proses latar dan keadaan cache dapat memengaruhi variasi waktu.

Dengan lingkungan ini, kami menyusun matriks pengujian berikut.

## Slide 13 — 156 eksekusi, 130 pengukuran dianalisis

[Durasi: ±65 detik. Jelaskan hitungan warmup secara perlahan.]

Pada sampel dan korpus penuh, kami menguji Serial satu worker, serta OpenMP dan MPI dengan satu, dua, empat, delapan, dan enam belas worker.

Khusus sampel, ada empat konfigurasi tambahan untuk membandingkan scheduling OpenMP pada delapan thread. Tambahannya adalah static, guided chunk empat, dynamic chunk satu, dan dynamic chunk enam belas. Dynamic chunk empat sudah termasuk matriks utama.

Setiap konfigurasi dijalankan satu kali untuk warmup dan lima kali untuk pengukuran. Secara total, ada 156 eksekusi. Sebanyak 26 di antaranya merupakan warmup, sehingga 130 pengukuran masuk ke analisis.

Urutan konfigurasi diacak dalam setiap blok ulangan dengan seed tetap. Tidak ada pengukuran yang dibuang sebagai outlier setelah melihat hasil. Selanjutnya, kami jelaskan urutan pelaksanaannya.

## Slide 14 — Urutan pengujian yang dapat ditelusuri

[Durasi: ±65 detik. Ikuti tabel dari atas ke bawah.]

Pengujian dimulai dengan kompilasi dan uji fungsi. Tujuannya memastikan program dapat berjalan dan mengikuti aturan pemrosesan sebelum diuji pada dataset besar.

Berikutnya, runner membuat manifest input serta fingerprint sumber dan binary. Manifest mencatat file, ukuran, dan hash isinya, sedangkan fingerprint membantu mengidentifikasi versi program yang benar-benar diuji.

Setelah itu, program menjalankan warmup dan blok ulangan secara berurutan. Pada setiap eksekusi, keluaran frekuensi diperiksa dan log pengukuran disimpan.

Terakhir, input di-hash ulang, hasil dianalisis, dan paket bukti diverifikasi. Jadi, grafik yang kami tampilkan dapat ditelusuri kembali ke rekaman pengukuran dan inputnya. Setelah alur ini, pertanyaan berikutnya adalah bagaimana kami memastikan hasilnya sama.

## Slide 15 — Hasil identik sebelum waktu dibandingkan

[Durasi: ±70 detik. Jangan membacakan nilai hash panjang.]

Validasi dilakukan dalam dua tingkat. Pada tingkat uji fungsi, 13 kombinasi eksekusi dibandingkan dengan oracle Python, yaitu program pembanding independen untuk kasus uji yang telah disiapkan. Kasusnya mencakup huruf kapital, karakter UTF-8, file kosong, dan penanganan input bermasalah. Yang dibandingkan adalah seluruh tabel frekuensi.

Pada benchmark, keluaran Serial pertama menjadi referensi untuk setiap cakupan input. Seluruh keluaran berikutnya harus memiliki hash SHA-256 yang sama dengan referensi pada cakupan tersebut.

Paket eksperimen berhasil diverifikasi untuk 156 eksekusi dan 681 artefak. Kesamaan hash menunjukkan identitas byte keluaran. Hal itu mendukung kesetaraan hasil antarpogram pada input yang diuji, tetapi tidak berarti aturan tokenisasi ini cocok untuk semua kebutuhan pemrosesan bahasa.

Setelah hasilnya setara, barulah waktunya dibandingkan.

## Slide 16 — Kernel menjadi metrik utama scaling

[Durasi: ±80 detik. Beri jeda sebelum menjelaskan rumus.]

Kami membedakan tiga jenis waktu. Waktu kernel mencakup compute dan agregasi. Di dalam compute sudah ada pembacaan file, tokenisasi, dan penghitungan kata. Jadi, kernel di sini bukan hanya operasi CPU tanpa input-output.

Waktu pipeline mencakup scan, kernel, serta pengurutan dan ekspor seluruh tabel TSV. Sementara itu, waktu wall adalah durasi proses dari luar, termasuk startup, launcher, pelaporan, dan teardown.

Metrik utama scaling kami adalah median waktu kernel dari lima ulangan. Speedup dihitung dengan membagi median waktu Serial dengan median waktu paralel pada input yang sama. Efisiensi adalah speedup dibagi jumlah worker, kemudian dikalikan seratus persen.

Cakupan pembersihan map pada OpenMP dan MPI juga berbeda, sehingga perbandingan kernel harus dibaca sesuai instrumentasi ini. Dengan definisi tersebut, kita masuk ke hasil utama.

## Slide 17 — Korpus penuh: 122,37 s → 13,88 s

[Durasi: ±65 detik. Tunjuk baseline, OpenMP, kemudian MPI.]

Pada korpus penuh, median waktu kernel Serial adalah 122,37 detik. Dengan OpenMP enam belas thread, waktunya turun menjadi 13,88 detik. Perbandingan ini menghasilkan speedup sekitar 8,82 kali dan efisiensi 55,11 persen.

MPI enam belas proses mencatat median 16,30 detik, dengan speedup sekitar 7,51 kali dan efisiensi 46,92 persen. Dalam matriks korpus penuh yang diuji, enam belas worker memberikan median tercepat untuk masing-masing paradigma.

Angka SD pada slide menunjukkan variasi waktu antarulangan, bukan rentang kepastian speedup. Dan sekali lagi, angka utama ini adalah waktu kernel. Waktu pipeline dan wall tersedia pada lampiran.

Untuk melihat pola penurunannya, kita perhatikan grafik berikut.

## Slide 18 — Waktu turun saat jumlah worker bertambah

[Durasi: ±60 detik. Tunjuk sumbu dan ujung kanan kurva.]

Sumbu mendatar menunjukkan jumlah worker, sedangkan sumbu tegak menunjukkan median waktu kernel dalam detik. Setiap titik merangkum lima pengukuran.

Pada korpus penuh, waktu OpenMP dan MPI sama-sama turun ketika worker ditambah dari satu hingga enam belas. Kedua implementasi lebih cepat daripada baseline Serial pada konfigurasi dua worker atau lebih.

Jika dilihat di sisi kanan grafik, OpenMP enam belas thread mencatat 13,88 detik, sedangkan MPI enam belas proses mencatat 16,30 detik. Namun, penurunan waktu tidak terus mengikuti perbandingan jumlah worker secara sempurna.

Karena itu, selain membaca waktu mentah, kita perlu melihat speedup dan efisiensi pada slide berikutnya.

## Slide 19 — Speedup meningkat, efisiensi menurun

[Durasi: ±65 detik. Tunjuk garis ideal lalu kurva aktual.]

Garis ideal menunjukkan kondisi pembanding ketika speedup sama dengan jumlah worker. Sebagai contoh, enam belas worker secara ideal memberikan speedup enam belas kali.

Pada hasil aktual, kedua kurva berada di bawah pembanding tersebut. OpenMP enam belas thread mencapai 8,82 kali, sedangkan MPI enam belas proses mencapai 7,51 kali. Jadi, penambahan worker masih membantu, tetapi manfaatnya tidak linear.

Efisiensi juga menurun. Pada OpenMP, efisiensi dua thread sekitar 95,45 persen, kemudian menjadi 55,11 persen pada enam belas thread. Artinya, penambahan kapasitas worker tidak seluruhnya berubah menjadi percepatan yang sebanding.

Hasil ini menggambarkan eksperimen satu host. Berikutnya, kami menunjukkan bahwa ukuran input juga memengaruhi konfigurasi yang paling cepat.

## Slide 20 — Input kecil: lebih banyak worker belum tentu cepat

[Durasi: ±70 detik. Tunjuk baris OpenMP 8 dan 16.]

Pada sampel 512 file, pola hasilnya berbeda dari korpus penuh. OpenMP delapan thread mencatat median sekitar 0,4389 detik, sedangkan enam belas thread sekitar 0,4564 detik. Jadi, pada sampel ini, menambah thread dari delapan menjadi enam belas tidak memperbaiki median waktu.

Pada MPI, median enam belas proses sedikit lebih rendah daripada delapan proses. Namun, variasi waktunya cukup besar dibanding selisih tersebut. Karena itu, kami tidak menyatakan bahwa perbedaan kecil itu merupakan keunggulan yang stabil.

Pesan dari tabel ini adalah bahwa jumlah worker sebaiknya dipilih berdasarkan ukuran input dan hasil pengukuran. Konfigurasi yang tercepat pada korpus penuh belum tentu tercepat pada sampel.

Selain jumlah worker, kami juga menguji cara pembagian tugasnya.

## Slide 21 — Dynamic chunk 4 tercepat pada sampel ini

[Durasi: ±75 detik. Jelaskan arti chunk sebelum membaca hasil.]

Scheduling menentukan cara indeks file diberikan kepada thread. Chunk adalah jumlah iterasi dalam satu paket penugasan. Pada dynamic scheduling, thread mengambil paket pekerjaan berikutnya setelah menyelesaikan paket sebelumnya.

Pengujian ini memakai delapan thread pada sampel yang sama. Dynamic chunk empat mencatat median terendah, sekitar 0,4389 detik. Static mencatat sekitar 0,5667 detik, sehingga median dynamic chunk empat sekitar 22,5 persen lebih singkat pada percobaan ini.

Rasio maksimum terhadap rata-rata waktu worker juga lebih dekat ke satu pada dynamic chunk empat dibanding static. Ini menunjukkan waktu selesai worker yang lebih seragam menurut metrik tersebut.

Meski begitu, selisih antarkonfigurasi dynamic cukup kecil. Kami tidak menyimpulkan bahwa chunk empat akan selalu terbaik pada semua dataset dan mesin.

## Slide 22 — Agregasi makin terlihat pada 16 worker

[Durasi: ±70 detik. Tunjuk batang pada 16 worker.]

Grafik ini menunjukkan persentase waktu kernel yang digunakan untuk agregasi. Pada enam belas worker, bagian agregasi OpenMP sekitar 12,01 persen, sedangkan MPI sekitar 20,01 persen.

Ketika compute menjadi lebih singkat karena dibagi ke lebih banyak worker, pekerjaan penggabungan hasil semakin terlihat dalam keseluruhan waktu. Hasil ini sejalan dengan kebutuhan untuk memperhatikan bagian yang masih harus digabungkan secara terpusat.

Persentase yang ditampilkan adalah median rasio dari setiap eksekusi. Kami juga perlu memperhitungkan bahwa cakupan cleanup kedua implementasi tidak sepenuhnya sama.

Grafik ini belum cukup untuk memastikan apakah hambatannya berasal dari bandwidth memori atau cache, karena kami belum melakukan profiling hardware. Selanjutnya, kami perlihatkan alur demonstrasi yang menghubungkan program dengan bukti hasilnya.

## Slide 23 — Demo: jalankan, cocokkan hash, baca metrik

[Durasi: ±3 menit. Buka terminal. Perintah tersedia di ALUR_PRESENTASI.md.]

Sekarang kami mendemonstrasikan pengujian pada sampel 512 file agar waktunya lebih singkat. Pertama, kami melakukan kompilasi dan menjalankan uji fungsi.

[Jalankan make -j3 dan make test. Tunjukkan status kelulusan.]

Setelah itu, kami menjalankan Serial, OpenMP delapan thread, dan MPI delapan proses secara bergiliran pada sampel yang sama. Setiap program menyimpan tabel frekuensi dan metrik waktunya.

[Jalankan ketiga program. Tunggu sampai setiap program selesai sebelum menjalankan berikutnya.]

Berikutnya, kami membandingkan hash ketiga tabel hasil. Jika ketiganya identik, tabel frekuensi yang dihasilkan juga identik pada tingkat byte.

[Jalankan sha256sum. Tunjuk ketiga hash dan cocokkan dengan referensi sampel.]

Terakhir, kami melihat waktu kernel, pipeline, dan wall. Waktu satu kali demo ini dapat berbeda dari tabel benchmark karena kondisi mesin berubah. Kesimpulan performa tetap menggunakan lima ulangan yang telah dianalisis.

[Jika demo tidak dapat dijalankan saat presentasi, buka DEMO_VERIFICATION.log dan jelaskan bahwa itu rekaman pengujian sebelumnya.]

## Slide 24 — Kesimpulan mengikuti ukuran input dan bukti

[Durasi: ±65 detik. Ringkas dengan tiga pesan.]

Dari eksperimen ini, ada tiga hal yang kami simpulkan. Pertama, paralelisasi berhasil mempercepat pengolahan korpus penuh. OpenMP enam belas thread mencapai speedup sekitar 8,82 kali, sedangkan MPI enam belas proses sekitar 7,51 kali.

Kedua, konfigurasi tercepat bergantung pada ukuran input. Pada sampel, OpenMP delapan thread memiliki median lebih rendah daripada enam belas thread. Karena itu, memilih worker perlu didasarkan pada pengukuran.

Ketiga, perbandingan performa perlu didukung validasi hasil dan jejak bukti. Pada proyek ini, seluruh keluaran dibandingkan dan artefak eksperimen disimpan untuk ditelusuri.

Batasnya adalah pengujian pada satu komputer, lima ulangan, dan cache yang dikelola sistem operasi. Kami belum menguji jaringan cluster atau melakukan profiling hardware berkelanjutan.

## Slide 25 — Diskusi & tanya jawab

[Durasi: ±30 detik. Berhenti dan beri kesempatan audiens bertanya.]

Demikian presentasi dari Kelompok 7. Pertanyaan lanjutan yang ingin kami teliti adalah apakah pola percepatan yang sama akan tetap muncul ketika ukuran input, kebijakan penempatan worker, atau perangkatnya diubah.

Pengembangan berikutnya dapat mencakup profiling, pengaturan binding yang lebih terkontrol, dan eksperimen MPI lintas host.

Terima kasih atas perhatian Bapak/Ibu dosen dan teman-teman. Kami membuka sesi pertanyaan dan diskusi. Wassalamu’alaikum warahmatullahi wabarakatuh.

[Slide berikutnya merupakan lampiran. Buka sesuai pertanyaan, tidak perlu dibacakan seluruhnya.]

## Slide 26 — Angka korpus penuh untuk sesi tanya jawab

[Gunakan saat diminta menjelaskan detail angka. Durasi: ±45 detik.]

Tabel lampiran ini memperlihatkan rincian korpus penuh untuk baseline Serial serta OpenMP dan MPI pada dua hingga enam belas worker. Seluruh waktu kernel yang ditampilkan merupakan median lima ulangan, sedangkan SD adalah standar deviasi sampel antarulangan.

Sebagai contoh, OpenMP delapan thread memerlukan sekitar 21,17 detik dan enam belas thread sekitar 13,88 detik. Jadi, penambahan thread masih menurunkan waktu, tetapi tidak menjadi tepat setengahnya.

Kolom speedup membandingkan setiap konfigurasi dengan Serial pada input penuh yang sama. Kolom efisiensi kemudian membaginya dengan jumlah worker. Jika diperlukan, data satu worker dan rekaman pengukuran lengkap tersedia di summary serta journal eksperimen.

## Slide 27 — Kernel, pipeline, dan wall tidak sama

[Gunakan untuk pertanyaan tentang perbedaan timer. Durasi: ±60 detik.]

Tabel ini memperlihatkan bahwa waktu kernel, pipeline, dan wall memiliki cakupan berbeda. Kernel dipakai untuk analisis scaling, pipeline menambahkan scan serta ekspor hasil, sedangkan wall juga mencakup startup dan penyelesaian proses dari luar program.

Pada MPI, launcher serta tahap inisialisasi dan finalisasi turut memengaruhi waktu wall. Selain itu, cakupan pembersihan map lokal tidak persis sama dengan OpenMP. Karena itu, selisih kernel antarpogram tidak boleh langsung disebut sebagai biaya murni komunikasi atau API.

Jika pertanyaannya adalah berapa lama pengguna menunggu satu perintah selesai, wall lebih sesuai dengan pertanyaan tersebut. Jika membahas kernel, gunakan definisi instrumentasi yang sudah kami jelaskan. Kami juga tidak menjumlah median setiap fase untuk mengklaim median total.

## Slide 28 — Jejak bukti dan bahan pengujian

[Gunakan untuk pertanyaan tentang reproduksibilitas. Durasi: ±60 detik.]

Setiap bagian hasil memiliki sumber yang dapat diperiksa. Angka tabel berasal dari summary, sedangkan rekaman setiap eksekusi ada di measurements dan log program. Matriks pengujian serta kebijakan pengukuran tersimpan dalam protocol, dan spesifikasi lingkungan ada di environment.

Untuk kebenaran hasil, tersedia tabel frekuensi referensi dan metadata validasi. Untuk versi program, tersedia fingerprint serta arsip sumber dan binary yang sesuai dengan eksperimen.

Manifest SHA256SUMS dan verifier digunakan untuk mendeteksi perubahan artefak terhadap paket yang diperiksa. Hash lokal ini bukan tanda tangan atau pengesahan pihak ketiga. Angka dokumentasi lama tidak digunakan sebagai bukti performa presentasi ini. Dengan berkas tersebut, proses pengujian dapat ditelusuri dan diulang pada input yang cocok.

