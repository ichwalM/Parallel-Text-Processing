# Hasil eksperimen terukur

Status run: **complete**. Warmup dikeluarkan dari ringkasan.

Speedup adalah rasio median baseline serial terhadap median kernel konfigurasi pada scope yang sama.

| Dataset | Konfigurasi | n | Median kernel (s) | SD (s) | Speedup | Efisiensi (%) | Agregasi (%) |
|---|---|---:|---:|---:|---:|---:|---:|
| full | mpi-1 | 5 | 124.3598 | 4.5724 | 0.984 | 98.40 | 0.00 |
| full | mpi-16 | 5 | 16.3018 | 0.0710 | 7.507 | 46.92 | 20.01 |
| full | mpi-2 | 5 | 63.8038 | 2.4270 | 1.918 | 95.90 | 1.21 |
| full | mpi-4 | 5 | 36.4683 | 3.2941 | 3.356 | 83.89 | 3.73 |
| full | mpi-8 | 5 | 22.7224 | 0.1962 | 5.386 | 67.32 | 9.79 |
| full | openmp-1 | 5 | 122.1593 | 3.9034 | 1.002 | 100.17 | 0.00 |
| full | openmp-16 | 5 | 13.8777 | 0.1996 | 8.818 | 55.11 | 12.01 |
| full | openmp-2 | 5 | 64.1040 | 5.3718 | 1.909 | 95.45 | 0.75 |
| full | openmp-4 | 5 | 35.4399 | 0.6390 | 3.453 | 86.32 | 2.69 |
| full | openmp-8 | 5 | 21.1689 | 0.5617 | 5.781 | 72.26 | 6.46 |
| full | serial-1 | 5 | 122.3728 | 2.8590 | 1.000 | 100.00 | 0.00 |
| sample | mpi-1 | 5 | 1.8937 | 0.1512 | 0.988 | 98.81 | 0.00 |
| sample | mpi-16 | 5 | 0.7218 | 0.1444 | 2.592 | 16.20 | 25.11 |
| sample | mpi-2 | 5 | 1.1143 | 0.0613 | 1.679 | 83.96 | 3.17 |
| sample | mpi-4 | 5 | 0.8157 | 0.0453 | 2.294 | 57.35 | 9.45 |
| sample | mpi-8 | 5 | 0.7318 | 0.0719 | 2.557 | 31.96 | 18.62 |
| sample | openmp-1 | 5 | 1.9375 | 0.1153 | 0.966 | 96.58 | 0.00 |
| sample | openmp-16 | 5 | 0.4564 | 0.0190 | 4.100 | 25.63 | 18.37 |
| sample | openmp-2 | 5 | 0.9640 | 0.0166 | 1.941 | 97.05 | 2.81 |
| sample | openmp-4 | 5 | 0.5587 | 0.0369 | 3.349 | 83.73 | 9.27 |
| sample | openmp-8 | 5 | 0.4389 | 0.0089 | 4.263 | 53.29 | 15.12 |
| sample | openmp-8-dynamic-1 | 5 | 0.4482 | 0.0335 | 4.175 | 52.18 | 16.18 |
| sample | openmp-8-dynamic-16 | 5 | 0.4423 | 0.0317 | 4.230 | 52.88 | 15.89 |
| sample | openmp-8-guided-4 | 5 | 0.5338 | 0.0111 | 3.505 | 43.82 | 13.12 |
| sample | openmp-8-static-4 | 5 | 0.5667 | 0.0324 | 3.302 | 41.27 | 12.09 |
| sample | serial-1 | 5 | 1.8711 | 0.1024 | 1.000 | 100.00 | 0.00 |

SD adalah standar deviasi sampel waktu kernel antarulangan. Kolom agregasi adalah median rasio per percobaan.

## Identitas hasil lengkap

| Dataset | SHA-256 counts TSV kanonis |
|---|---|
| full | `ff52a8d8b14fd7b2fdabc19d943341e1b7b018619e2eb7231bf5e7d2b58747ab` |
| sample | `1bfd761cb9209b7ed5eb42934c76fda95894923892d92c6727ca26e75264567d` |

## Keseimbangan beban

| Dataset | Konfigurasi | Maks/rata-rata waktu worker | Maks/rata-rata byte |
|---|---|---:|---:|
| full | mpi-1 | 1.000 | 1.000 |
| full | mpi-16 | 1.071 | 1.046 |
| full | mpi-2 | 1.003 | 1.008 |
| full | mpi-4 | 1.020 | 1.009 |
| full | mpi-8 | 1.043 | 1.028 |
| full | openmp-1 | 1.000 | 1.000 |
| full | openmp-16 | 1.002 | 1.050 |
| full | openmp-2 | 1.000 | 1.009 |
| full | openmp-4 | 1.000 | 1.014 |
| full | openmp-8 | 1.000 | 1.017 |
| full | serial-1 | 1.000 | 1.000 |
| sample | mpi-1 | 1.000 | 1.000 |
| sample | mpi-16 | 2.884 | 2.903 |
| sample | mpi-2 | 1.120 | 1.093 |
| sample | mpi-4 | 1.449 | 1.275 |
| sample | mpi-8 | 2.069 | 1.870 |
| sample | openmp-1 | 1.000 | 1.000 |
| sample | openmp-16 | 2.121 | 2.198 |
| sample | openmp-2 | 1.006 | 1.015 |
| sample | openmp-4 | 1.013 | 1.064 |
| sample | openmp-8 | 1.323 | 1.199 |
| sample | openmp-8-dynamic-1 | 1.318 | 1.220 |
| sample | openmp-8-dynamic-16 | 1.312 | 1.165 |
| sample | openmp-8-guided-4 | 1.673 | 1.580 |
| sample | openmp-8-static-4 | 1.789 | 1.777 |
| sample | serial-1 | 1.000 | 1.000 |

Nilai waktu worker mendekati 1 menandakan waktu selesai lebih seragam. Metrik ini mencakup reserve map dan pembacaan file, tanpa waktu tunggu barrier akhir.

Karp–Flatt pada summary.json adalah fraksi serial efektif yang juga menangkap overhead dan ketidakseimbangan; bukan pengukuran bagian serial murni.
