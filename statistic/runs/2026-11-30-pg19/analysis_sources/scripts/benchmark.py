#!/usr/bin/env python3
"""Benchmark berurutan, hasil lengkap kanonis, manifest input, dan SHA-256."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import signal
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def dump(path, value):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    tmp.replace(path)

def capture(command):
    p = subprocess.run(command, capture_output=True, text=True)
    return {'command': command, 'returncode': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}

def fingerprints():
    paths = [*sorted((ROOT / 'src').glob('*')), ROOT / 'Makefile',
             ROOT / 'scripts/benchmark.py', ROOT / 'scripts/analyze_results.py',
             ROOT / 'scripts/verify_artifacts.py', ROOT / 'tests/test_wordcount.py',
             *[ROOT / 'build' / name for name in ('serial', 'openmp', 'mpi_wordcount')]]
    return {str(p.relative_to(ROOT)): sha256(p) for p in paths if p.is_file()}

def memory_state():
    wanted = {'MemAvailable', 'SwapTotal', 'SwapFree'}
    return {k: v.strip() for k, v in (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines()) if k in wanted}

def build_manifest(dataset, destination):
    files = sorted(p for p in dataset.rglob('*.txt') if p.is_file())
    if not files:
        raise RuntimeError('Dataset tidak berisi .txt')
    records = []
    with destination.open('w') as f:
        for i, p in enumerate(files):
            stat = p.stat()
            row = {'path': p.relative_to(dataset).as_posix(), 'bytes': stat.st_size,
                   'sha256': sha256(p)}
            records.append(row)
            f.write(json.dumps(row, sort_keys=True) + '\n')
            if (i + 1) % 5000 == 0:
                print(f'Manifest: {i+1}/{len(files)} file', flush=True)
    sizes = [r['bytes'] for r in records]
    return records, {'files': len(files), 'bytes': sum(sizes), 'min_bytes': min(sizes),
                     'max_bytes': max(sizes), 'mean_bytes': statistics.mean(sizes),
                     'median_bytes': statistics.median(sizes), 'std_bytes': statistics.pstdev(sizes),
                     'cv': statistics.pstdev(sizes) / statistics.mean(sizes),
                     'manifest_sha256': sha256(destination)}

def sample_manifest(records, n, seed):
    ordered = sorted(records, key=lambda r: (r['bytes'], r['path']))
    n = min(n, len(ordered))
    rng = random.Random(seed)
    # Satu file per strata ukuran, termasuk kedua ekstrem secara eksplisit.
    indexes = [rng.randrange(i * len(ordered) // n, (i + 1) * len(ordered) // n) for i in range(n)]
    indexes[0], indexes[-1] = 0, len(ordered) - 1
    return sorted([ordered[i] for i in indexes], key=lambda r: r['path'])

def configs(workers, ablation):
    result = [{'id': 'serial-1', 'paradigm': 'Serial', 'workers': 1, 'schedule': 'serial', 'chunk': 0}]
    for paradigm in ('OpenMP', 'MPI'):
        for n in workers:
            result.append({'id': f'{paradigm.lower()}-{n}', 'paradigm': paradigm, 'workers': n,
                           'schedule': 'dynamic' if paradigm == 'OpenMP' else 'cyclic',
                           'chunk': 4 if paradigm == 'OpenMP' else 0})
    if ablation:
        n = min(8, max(workers))
        for schedule, chunk in [('static', 4), ('guided', 4), ('dynamic', 1), ('dynamic', 16)]:
            result.append({'id': f'openmp-{n}-{schedule}-{chunk}', 'paradigm': 'OpenMP',
                           'workers': n, 'schedule': schedule, 'chunk': chunk})
    return result

def artifact_checksums(out):
    with (out / 'SHA256SUMS').open('w') as f:
        for p in sorted(out.rglob('*')):
            if p.is_file() and p.name != 'SHA256SUMS' and '.sample' not in p.relative_to(out).parts:
                f.write(f'{sha256(p)}  {p.relative_to(out).as_posix()}\n')

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dataset', type=Path, default=ROOT / 'Dataset/pg19_all')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--scopes', nargs='+', choices=['sample', 'full'], default=['sample', 'full'])
    ap.add_argument('--workers', default='1,2,4,8,16')
    ap.add_argument('--repeats', type=int, default=5)
    ap.add_argument('--warmups', type=int, default=1)
    ap.add_argument('--sample-files', type=int, default=512)
    ap.add_argument('--seed', type=int, default=20261130)
    ap.add_argument('--timeout', type=int, default=1200)
    args = ap.parse_args()
    if args.repeats < 2 or args.warmups < 0 or args.sample_files < 2:
        ap.error('repeats >= 2, warmups >= 0, sample-files >= 2')
    workers = sorted(set(map(int, args.workers.split(','))))
    if not workers or min(workers) < 1:
        ap.error('Jumlah worker harus positif')
    out, dataset = args.output.resolve(), args.dataset.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'logs').mkdir()
    subprocess.run(['make', '-j3'], cwd=ROOT, check=True)
    with (out / 'functional_tests.log').open('w') as test_log:
        subprocess.run(['make', 'test'], cwd=ROOT, check=True, stdout=test_log, stderr=subprocess.STDOUT)
    protocol = vars(args).copy()
    protocol.update(dataset=str(dataset), output=str(out), workers=workers,
                    order='randomized configurations within repetition; sequential execution; fixed seed',
                    cache_policy='No cache drop; one warmup per configuration; OS-managed cache; not guaranteed fully warm',
                    mpi_binding='--bind-to none; single host; --mca btl self,vader,tcp --mca pml ob1',
                    omp_binding='OMP_PROC_BIND=false, OMP_DYNAMIC=false',
                    timing_primary='kernel_sec = compute_sec + aggregation_sec; excludes scan and canonical export',
                    timing_secondary='pipeline_sec includes scan+kernel+canonical export; wall_sec includes launcher and process teardown',
                    created_utc=datetime.now(timezone.utc).isoformat())
    dump(out / 'protocol.json', protocol)
    before = fingerprints()
    dump(out / 'fingerprints.json', before)
    env_info = {'platform': platform.platform(), 'python': sys.version, 'hostname': platform.node(),
                'cpu_affinity': sorted(os.sched_getaffinity(0)), 'memory_before': memory_state(),
                'toolchain': [capture(['g++', '--version']), capture(['mpic++', '--showme']), capture(['mpirun', '--version'])],
                'system': [capture(['lscpu', '--json']), capture(['uname', '-a']), capture(['free', '-b']),
                           capture(['lsblk', '-o', 'NAME,TYPE,SIZE,MODEL,MOUNTPOINTS']), capture(['git', 'rev-parse', 'HEAD'])],
                'launcher_path': shutil.which('mpirun'),
                'launcher_wrapper_sha256': sha256(shutil.which('mpirun')),
                'governors': {p.as_posix(): p.read_text().strip() for p in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_governor')}}
    dump(out / 'environment.json', env_info)
    dump(out / 'status.json', {'state': 'hashing_input', 'pid': os.getpid()})
    records, dataset_stats = build_manifest(dataset, out / 'dataset_manifest.jsonl')
    dump(out / 'dataset_statistics.json', dataset_stats)
    env = os.environ.copy()
    env.update(LC_ALL='C', OMP_DYNAMIC='FALSE', OMP_PROC_BIND='FALSE', OMP_NUM_THREADS='1', OMPI_MCA_btl='self,vader,tcp', OMPI_MCA_pml='ob1')
    # Hindari runtime mencari provider transport yang tidak terpasang; perintah tetap dicatat.
    sample_dir = out / '.sample'
    completed = 0
    validation = {}
    try:
        for scope in args.scopes:
            selected = sample_manifest(records, args.sample_files, args.seed) if scope == 'sample' else records
            scope_manifest = out / f'{scope}_manifest.jsonl'
            scope_manifest.write_text(''.join(json.dumps(r, sort_keys=True) + '\n' for r in selected))
            data_path = dataset
            if scope == 'sample':
                sample_dir.mkdir()
                for r in selected:
                    link = sample_dir / r['path']
                    link.parent.mkdir(parents=True, exist_ok=True)
                    link.symlink_to(dataset / r['path'])
                data_path = sample_dir
            configurations = configs(workers, scope == 'sample')
            dump(out / f'{scope}_configurations.json', configurations)
            expected_hash = None
            expected_words = None
            reference = out / f'{scope}_reference_counts.tsv'
            target_files = len(selected)
            target_bytes = sum(r['bytes'] for r in selected)
            jobs = []
            for warmup in range(args.warmups):
                jobs.extend((c, True, warmup + 1) for c in configurations)
            rng = random.Random(args.seed)
            for repeat in range(1, args.repeats + 1):
                shuffled = configurations.copy()
                rng.shuffle(shuffled)
                # Baseline pertama dibutuhkan untuk validasi meskipun tanpa warmup.
                if repeat == 1 and not args.warmups:
                    shuffled.sort(key=lambda c: c['paradigm'] != 'Serial')
                jobs.extend((c, False, repeat) for c in shuffled)
            for c, warmup, repeat in jobs:
                run_id = f"{scope}-{c['id']}-{'warmup' if warmup else 'run'}-{repeat}"
                prefix = out / 'logs' / run_id
                counts = prefix.with_suffix('.counts.tsv')
                metrics = prefix.with_suffix('.metrics.json')
                name = {'Serial': 'serial', 'OpenMP': 'openmp', 'MPI': 'mpi_wordcount'}[c['paradigm']]
                cmd = [str(ROOT / 'build' / name), str(data_path)]
                if c['paradigm'] == 'OpenMP':
                    cmd += [str(c['workers']), '--schedule', c['schedule'], '--chunk', str(c['chunk'])]
                cmd += ['--counts', str(counts), '--metrics', str(metrics)]
                if c['paradigm'] == 'MPI':
                    cmd = ['mpirun', '--host', f'localhost:{c["workers"]}', '--bind-to', 'none', '--mca', 'pml', 'ob1', '-np', str(c['workers']), *cmd]
                resource_path = prefix.with_suffix('.resources.txt')
                timed_cmd = ['/usr/bin/time', '-v', '-o', str(resource_path), *cmd]
                dump(out / 'status.json', {'state': 'running', 'pid': os.getpid(), 'run_id': run_id,
                                          'completed': completed, 'scope_total_runs': len(jobs)})
                print(f'[{datetime.now().isoformat(timespec="seconds")}] START {run_id}', flush=True)
                wall_start = time.perf_counter()
                memory_before = memory_state()
                with prefix.with_suffix('.stdout.json').open('w') as stdout, prefix.with_suffix('.stderr.log').open('w') as stderr:
                    p = subprocess.Popen(timed_cmd, env=env, stdout=stdout, stderr=stderr, start_new_session=True)
                    try:
                        p.wait(timeout=args.timeout)
                    except BaseException:
                        os.killpg(p.pid, signal.SIGTERM)
                        try: p.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(p.pid, signal.SIGKILL); p.wait()
                        raise
                wall = time.perf_counter() - wall_start
                if p.returncode:
                    raise RuntimeError(f'{run_id}: exit={p.returncode}; lihat stderr')
                m = json.loads(metrics.read_text())
                digest = sha256(counts)
                if expected_hash is None:
                    if c['paradigm'] != 'Serial': raise RuntimeError('Referensi harus serial')
                    expected_hash, expected_words = digest, m['valid_words']
                    counts.replace(reference)
                else:
                    if digest != expected_hash: raise RuntimeError(f'Hash hasil berbeda: {run_id}')
                    counts.unlink()
                if (m['files'], m['bytes'], m['actual_workers'], m['valid_words']) != (target_files, target_bytes, c['workers'], expected_words):
                    raise RuntimeError(f'Metadata hasil tidak sesuai: {run_id}')
                record = {'run_id': run_id, 'scope': scope, 'configuration': c['id'], 'warmup': warmup,
                          'repeat': repeat, 'command': cmd, 'wall_sec': wall, 'counts_sha256': digest,
                          'memory_before': memory_before, 'memory_after': memory_state(), **m}
                with (out / 'measurements.jsonl').open('a') as f:
                    f.write(json.dumps(record, sort_keys=True) + '\n'); f.flush(); os.fsync(f.fileno())
                completed += 1
                print(f'  PASS kernel={m["kernel_sec"]:.4f}s wall={wall:.4f}s hash={digest}', flush=True)
            validation[scope] = {'files': target_files, 'bytes': target_bytes, 'valid_words': expected_words,
                                 'counts_sha256': expected_hash, 'reference': reference.name,
                                 'manifest_sha256': sha256(scope_manifest), 'runs': len(jobs)}
            dump(out / 'validation.json', validation)
            if sample_dir.exists(): shutil.rmtree(sample_dir)
        if before != fingerprints(): raise RuntimeError('Sumber/binary berubah selama pengujian')
        print('Memverifikasi ulang seluruh hash input...', flush=True)
        if sorted(p.relative_to(dataset).as_posix() for p in dataset.rglob('*.txt') if p.is_file()) != [r['path'] for r in records]:
            raise RuntimeError('Daftar file input berubah')
        for r in records:
            p = dataset / r['path']
            if p.stat().st_size != r['bytes'] or sha256(p) != r['sha256']:
                raise RuntimeError('Input berubah: ' + r['path'])
        dump(out / 'status.json', {'state': 'complete', 'completed': completed, 'input_rehashed_after': True,
                                  'completed_utc': datetime.now(timezone.utc).isoformat()})
        artifact_checksums(out)
        print('COMPLETE', str(out), flush=True)
    except BaseException as e:
        dump(out / 'status.json', {'state': 'failed', 'completed': completed, 'error': repr(e)})
        if sample_dir.exists(): shutil.rmtree(sample_dir)
        raise

if __name__ == '__main__':
    main()
