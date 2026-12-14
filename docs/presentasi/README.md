# Presentasi pengujian Kelompok 7

- `Parallel-Text-Processing-Kelompok-7-Pengujian.pptx`: 25 slide utama + 3 lampiran; teks, tabel, grafik dan catatan presenter dapat diedit.
- `Parallel-Text-Processing-Kelompok-7-Pengujian.pdf`: pratinjau hasil render 28 halaman.
- `NASKAH_PRESENTER.docx`: naskah lengkap siap dibaca, satu slide per bagian, beserta petunjuk demo.
- `NASKAH_PRESENTER.md`: sumber naskah untuk 28 slide; tersimpan juga di Notes PPTX.
- `ALUR_PRESENTASI.md`: narasi per slide, sumber angka, dan perintah demo.
- `APERCU_SLIDES.jpg`: pratinjau seluruh slide.
- `PRESENTATION_CHECK.json`: hasil pemeriksaan presentasi.
- `DEMO_VERIFICATION.log`: uji fungsi dan demo sampel yang dijalankan saat persiapan.
- `presentation_provenance.json`: hash template, ringkasan eksperimen dan PPTX.

Dibuat dari template PPTX di root proyek; template asli tetap tersedia. Hasil performa diambil dari run `2026-11-30-pg19`, bukan angka legacy. Demo sampel baru memeriksa pengoperasian dan hash; waktu satu kali demo tidak menggantikan statistik lima ulangan.

Generator: `scripts/build_presentation.py`. Dependensi: `python-pptx` pada `build/report-venv`. PDF dan gambar pratinjau dirender dengan LibreOffice 24.2.7. Berkas `image1.png` dan `image3.png` adalah aset kampus dari template asli.

Untuk membaca saat presentasi: aktifkan **Slide Show → Use Presenter View** di PowerPoint. Gunakan mode layar **Extend/Perluas** saat terhubung ke proyektor. Naskah dapat diperbarui di `NASKAH_PRESENTER.md`, lalu jalankan `build/report-venv/bin/python scripts/add_presentation_notes.py`. Generator utama juga memasukkan naskah saat PPTX dibangun ulang. Pembuatan dokumen naskah memerlukan `python-docx`, yang sudah tersedia di lingkungan report-venv.

Enam slide kode (slide 5–10) memuat tangkapan langsung jendela VS Code dari file asli `src/wordcount.hpp`, `src/serial.cpp`, `src/openmp.cpp`, dan `src/mpi_wordcount.cpp`. Gambar tidak digambar ulang atau dihasilkan AI. Tangkapan dipasang utuh sesuai berkas PNG hasil capture, dengan rasio aspek dipertahankan. File asli tangkapan dan hash sumber tersedia di `kode-vscode/capture_manifest.json`. Pembahasan kode menambah sekitar 5–6 menit.

Komentar penjelasan kini ditambahkan langsung pada file C++ di `src/`. Screenshot slide tetap merekam versi eksperimen asli, yang tersimpan pada `source_snapshot` sebagaimana ditunjuk `kode-vscode/capture_manifest.json`; nomor barisnya mengikuti versi arsip itu. Dokumentasi fungsi di `docs/kode/` mengikuti source aktif beserta komentar dan nomor baris terbaru.
