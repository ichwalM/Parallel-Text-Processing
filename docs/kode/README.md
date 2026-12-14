# Dokumentasi kode Kelompok 7

- [Baca dokumentasi fungsi di browser](index.html): pencarian lokal, kode asli bernomor baris, dan naskah penjelasan.
- [Panduan lengkap Markdown](DOKUMENTASI_SOURCE.md): struktur data, CLI, timer, JSON, protokol MPI, serta 16 callable.
- [Versi Word](DOKUMENTASI_SOURCE.docx): dapat dicetak atau diberi catatan.
- [Seluruh source asli](SOURCE_LENGKAP.md): isi empat file tanpa pengubahan kode.
- [Indeks terstruktur](FUNCTION_INDEX.json): signature, nomor baris, hash, dan penjelasan.
- [Hasil pemeriksaan](VERIFIKASI.json): cakupan seluruh fungsi/lambda dan identitas sumber.

Bangun ulang dari root proyek: `build/report-venv/bin/python scripts/build_code_documentation.py`. Dependensi dokumen Word: python-docx di report-venv. HTML berjalan lokal tanpa CDN, server, atau plugin. Dokumentasi tidak mengubah sumber atau paket benchmark. Jika sumber berubah, periksa kembali penjelasan manual sebelum membangun ulang.
