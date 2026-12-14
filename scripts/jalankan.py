#!/usr/bin/env python3
"""Jalankan word count Serial, OpenMP, dan MPI; kompilasi otomatis jika perlu."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('Nilai harus bilangan bulat positif.')
    return number


def arguments():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        'Contoh cepat: python3 scripts/jalankan.py demo\n'
        'Dataset sendiri: python3 scripts/jalankan.py semua --dataset Dataset/pg19_all --workers 8'),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('mode', choices=['demo', 'serial', 'openmp', 'mpi', 'semua'],
                        help='demo: ketiganya pada data kecil bawaan; semua: ketiganya pada dataset pilihan')
    parser.add_argument('--dataset', type=Path, help='Folder .txt; default Dataset/pg19_all (tidak berlaku untuk demo)')
    parser.add_argument('--workers', type=positive, default=4, help='Thread OpenMP / proses MPI (default: 4); Serial selalu 1')
    parser.add_argument('--schedule', choices=['static', 'dynamic', 'guided'], default='dynamic', help='Schedule OpenMP (default: dynamic)')
    parser.add_argument('--chunk', type=positive, default=4, help='Chunk OpenMP (default: 4; diabaikan scheduling static)')
    parser.add_argument('--output', type=Path, help='Direktori output BARU; default unik di build/hasil-jalankan/')
    args = parser.parse_args()
    if args.mode == 'demo' and args.dataset:
        parser.error('Mode demo memakai data kecil bawaan. Gunakan mode semua untuk --dataset.')
    return args


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def make_demo(directory):
    """Fixture kecil untuk mencoba program tanpa mengunduh PG-19."""
    (directory / 'nested').mkdir(parents=True)
    for index in range(16):
        parent = directory / 'nested' if index % 2 else directory
        text = 'Hello HELLO! apple banana cats. THE a 123 world.\n' * (index + 1)
        (parent / f'{index:02}.txt').write_text(text, encoding='ascii')
    (directory / 'empty.txt').write_text('')
    (directory / 'ignored.csv').write_text('ignored,ignored\n')


def main():
    args = arguments()
    modes = ['serial', 'openmp', 'mpi'] if args.mode in ['demo', 'semua'] else [args.mode]
    required = ['make', 'g++'] + (['mpic++', 'mpirun'] if 'mpi' in modes else [])
    missing = [command for command in required if not shutil.which(command)]
    if missing:
        raise RuntimeError('Perintah belum tersedia: ' + ', '.join(missing) +
                           '. Lihat docs/CARA_MENJALANKAN.md untuk prasyarat.')
    if 'mpi' in modes:
        version = subprocess.run(['mpirun', '--version'], capture_output=True, text=True, check=True)
        if not any(name in version.stdout + version.stderr for name in ['Open MPI', 'OpenRTE']):
            raise RuntimeError('Script ini memakai opsi Open MPI; mpirun yang ditemukan bukan Open MPI.')
    dataset = (args.dataset or ROOT / 'Dataset/pg19_all').expanduser().resolve()
    if args.mode != 'demo':
        if not dataset.is_dir():
            raise RuntimeError(f'Direktori dataset tidak ditemukan: {dataset}\nCoba tanpa dataset: python3 scripts/jalankan.py demo')
        if not any(p.is_file() for p in dataset.rglob('*.txt')):
            raise RuntimeError(f'Tidak ada file berekstensi .txt di {dataset}')
    output = (args.output or ROOT / 'build/hasil-jalankan' /
              (datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid4().hex[:8])).expanduser().resolve()
    if output.exists():
        raise RuntimeError(f'Output sudah ada: {output}\nPilih direktori --output baru agar hasil lama tersimpan.')
    names = {'serial': 'serial', 'openmp': 'openmp', 'mpi': 'mpi_wordcount'}
    print('Kompilasi (hanya target yang diperlukan)...', flush=True)
    subprocess.run(['make', '-j3', *['build/' + names[m] for m in modes]], cwd=ROOT, check=True)
    output.mkdir(parents=True, exist_ok=False)
    if args.mode == 'demo':
        dataset = output / 'input-demo'
        make_demo(dataset)
        print('Demo menggunakan 17 file .txt sintetis, termasuk satu file kosong; bukan PG-19.', flush=True)
    print(f'Dataset : {dataset}\nOutput  : {output}', flush=True)
    results = []
    for mode in modes:
        counts, metrics = output / f'{mode}.tsv', output / f'{mode}.json'
        command = [str(ROOT / 'build' / names[mode]), str(dataset)]
        env = dict(os.environ)
        if mode == 'openmp':
            command += [str(args.workers), '--schedule', args.schedule, '--chunk', str(args.chunk)]
            env.update(OMP_DYNAMIC='FALSE', OMP_PROC_BIND='FALSE')
        if mode == 'mpi':
            command = ['mpirun', '--host', f'localhost:{args.workers}', '--bind-to', 'none',
                       '--mca', 'pml', 'ob1', '-np', str(args.workers), *command]
            # Environment avoids a duplicate --mca btl in local mpirun wrappers.
            env['OMPI_MCA_btl'] = 'self,vader,tcp'
        command += ['--counts', str(counts), '--metrics', str(metrics)]
        print(f'\n[{mode.upper()}] {shlex.join(command)}', flush=True)
        started = time.perf_counter()
        with (output / f'{mode}.stdout.json').open('w') as stdout, (output / f'{mode}.stderr.log').open('w') as stderr:
            run = subprocess.run(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr)
        wall = time.perf_counter() - started
        if run.returncode:
            raise RuntimeError(f'{mode} gagal, exit code {run.returncode}. Lihat {output / (mode + ".stderr.log")}')
        data = json.loads(metrics.read_text())
        expected_workers = 1 if mode == 'serial' else args.workers
        if data['actual_workers'] != expected_workers:
            raise RuntimeError(f'{mode}: worker aktual {data["actual_workers"]}, diminta {expected_workers}.')
        row = dict(program=mode, workers=data['actual_workers'], files=data['files'],
                   valid_words=data['valid_words'], unique_words=data['unique_words'],
                   kernel_sec=data['kernel_sec'], pipeline_sec=data['pipeline_sec'],
                   wall_sec=wall, counts_sha256=file_hash(counts), command=command)
        results.append(row)
        print(f'Selesai: {row["files"]} file; {row["valid_words"]} token valid; '
              f'kernel {row["kernel_sec"]:.6f} s', flush=True)
    hashes = {row['counts_sha256'] for row in results}
    summary = dict(mode=args.mode, dataset=str(dataset), output=str(output), runs=results,
                   counts_identical=(len(hashes) == 1) if len(results) > 1 else None,
                   note='Satu eksekusi per program; bukan benchmark lima ulangan.')
    (output / 'ringkasan.json').write_text(json.dumps(summary, indent=2) + '\n')
    print('\nProgram   Worker  Kernel (s)   Pipeline (s)  Wall proses (s)')
    for row in results:
        print(f'{row["program"]:<9} {row["workers"]:>5} {row["kernel_sec"]:>12.6f} '
              f'{row["pipeline_sec"]:>13.6f} {row["wall_sec"]:>16.6f}')
    print('\nSHA-256 tabel frekuensi:')
    for row in results:
        print(f'{row["counts_sha256"]}  {row["program"]}.tsv')
    if len(results) > 1:
        if len(hashes) != 1:
            raise RuntimeError(f'HASH BERBEDA: hasil antarpogram tidak identik. Bukti tersimpan di {output}')
        print('PASS: tabel frekuensi Serial, OpenMP, dan MPI identik.')
    print(f'\nHasil tersimpan: {output}\nIni satu kali eksekusi; gunakan scripts/benchmark.py untuk benchmark berulang.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'GAGAL: {error}', file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print('\nDihentikan oleh pengguna.', file=sys.stderr)
        sys.exit(130)
