# Hasil eksperimen terukur

Status run: **complete**. Warmup dikeluarkan dari ringkasan.

Speedup adalah rasio median baseline serial terhadap median kernel konfigurasi pada scope yang sama.

| Dataset | Konfigurasi | n | Median kernel (s) | SD (s) | Speedup | Efisiensi (%) | Agregasi (%) |
|---|---|---:|---:|---:|---:|---:|---:|
| full | mpi-1 | 2 | 0.0005 | 0.0001 | 1.551 | 155.05 | 0.72 |
| full | mpi-2 | 2 | 0.0005 | 0.0000 | 1.533 | 76.63 | 4.50 |
| full | openmp-1 | 2 | 0.0008 | 0.0000 | 0.983 | 98.26 | 0.01 |
| full | openmp-2 | 2 | 0.0010 | 0.0002 | 0.770 | 38.49 | 9.25 |
| full | serial-1 | 2 | 0.0008 | 0.0000 | 1.000 | 100.00 | 0.00 |
| sample | mpi-1 | 2 | 0.0005 | 0.0000 | 1.419 | 141.94 | 1.06 |
| sample | mpi-2 | 2 | 0.0005 | 0.0000 | 1.480 | 74.00 | 4.41 |
| sample | openmp-1 | 2 | 0.0007 | 0.0000 | 1.042 | 104.19 | 0.02 |
| sample | openmp-2 | 2 | 0.0011 | 0.0002 | 0.661 | 33.05 | 10.69 |
| sample | openmp-2-dynamic-1 | 2 | 0.0010 | 0.0000 | 0.739 | 36.97 | 10.16 |
| sample | openmp-2-dynamic-16 | 2 | 0.0010 | 0.0002 | 0.769 | 38.47 | 7.40 |
| sample | openmp-2-guided-4 | 2 | 0.0011 | 0.0001 | 0.694 | 34.72 | 9.58 |
| sample | openmp-2-static-4 | 2 | 0.0011 | 0.0000 | 0.695 | 34.75 | 8.13 |
| sample | serial-1 | 2 | 0.0008 | 0.0001 | 1.000 | 100.00 | 0.00 |

SD adalah standar deviasi sampel waktu kernel antarulangan. Kolom agregasi adalah median rasio per percobaan.

## Identitas hasil lengkap

| Dataset | SHA-256 counts TSV kanonis |
|---|---|
| full | `24b11d9ecd2bd736846c86e8517e25f914680f2f08e639c86206e4b46b08511f` |
| sample | `343b089ba0f140c62663a99bba9317cec013c17ff6e41fdf836c44657e4d8481` |

## Keseimbangan beban

| Dataset | Konfigurasi | Maks/rata-rata waktu worker | Maks/rata-rata byte |
|---|---|---:|---:|
| full | mpi-1 | 1.000 | 1.000 |
| full | mpi-2 | 1.005 | 1.048 |
| full | openmp-1 | 1.000 | 1.000 |
| full | openmp-2 | 1.016 | 1.648 |
| full | serial-1 | 1.000 | 1.000 |
| sample | mpi-1 | 1.000 | 1.000 |
| sample | mpi-2 | 1.003 | 1.157 |
| sample | openmp-1 | 1.000 | 1.000 |
| sample | openmp-2 | 1.007 | 1.494 |
| sample | openmp-2-dynamic-1 | 1.056 | 1.578 |
| sample | openmp-2-dynamic-16 | 1.096 | 2.000 |
| sample | openmp-2-guided-4 | 1.019 | 2.000 |
| sample | openmp-2-static-4 | 1.119 | 1.494 |
| sample | serial-1 | 1.000 | 1.000 |

Nilai waktu worker mendekati 1 menandakan waktu selesai lebih seragam. Metrik ini mencakup reserve map dan pembacaan file, tanpa waktu tunggu barrier akhir.

Karp–Flatt pada summary.json adalah fraksi serial efektif yang juga menangkap overhead dan ketidakseimbangan; bukan pengukuran bagian serial murni.
