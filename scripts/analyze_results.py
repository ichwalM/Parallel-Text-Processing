#!/usr/bin/env python3
"""Ringkasan dan grafik hanya dari log pengukuran, tanpa angka benchmark tetap."""
import argparse
import collections
import csv
import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import artifact_checksums, dump

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('run', type=Path)
    ap.add_argument('--allow-partial', action='store_true')
    args = ap.parse_args()
    out = args.run.resolve()
    status = json.loads((out / 'status.json').read_text())
    if status['state'] != 'complete' and not args.allow_partial:
        ap.error('Run belum complete; --allow-partial hanya untuk inspeksi sementara')
    rows = [json.loads(line) for line in (out / 'measurements.jsonl').read_text().splitlines()]
    measured = [r for r in rows if not r['warmup']]
    grouped = collections.defaultdict(list)
    for r in measured:
        grouped[(r['scope'], r['configuration'])].append(r)
    summary = []
    for (scope, config), group in sorted(grouped.items()):
        item = {'scope': scope, 'configuration': config, 'paradigm': group[0]['paradigm'],
                'workers': group[0]['actual_workers'], 'schedule': group[0]['schedule'],
                'chunk': group[0]['chunk'], 'n': len(group), 'counts_sha256': group[0]['counts_sha256']}
        for key in ['scan_sec', 'compute_sec', 'aggregation_sec', 'kernel_sec', 'sort_export_sec', 'pipeline_sec', 'wall_sec']:
            values = [r[key] for r in group]
            for suffix, value in [('median', statistics.median(values)), ('mean', statistics.mean(values)),
                                  ('std', statistics.stdev(values) if len(values) > 1 else 0),
                                  ('min', min(values)), ('max', max(values))]:
                item[f'{key}_{suffix}'] = value
        item['kernel_cv_pct'] = 100 * item['kernel_sec_std'] / item['kernel_sec_mean']
        for key in ['compute_sec', 'bytes', 'files']:
            imbalances = []
            for r in group:
                values = [w[key] for w in r['workers']]
                mean = statistics.mean(values)
                imbalances.append(max(values) / mean if mean else 1)
            item[f'worker_{key}_max_over_mean_median'] = statistics.median(imbalances)
        item['aggregation_pct_median'] = statistics.median(100*r['aggregation_sec']/r['kernel_sec'] for r in group)
        summary.append(item)
    baselines = {s['scope']: s for s in summary if s['paradigm'] == 'Serial'}
    for item in summary:
        baseline = baselines.get(item['scope'])
        if not baseline: continue
        item['speedup'] = baseline['kernel_sec_median'] / item['kernel_sec_median']
        item['efficiency_pct'] = 100 * item['speedup'] / item['workers']
        item['pipeline_speedup'] = baseline['pipeline_sec_median'] / item['pipeline_sec_median']
        p, speedup = item['workers'], item['speedup']
        item['karp_flatt_effective_serial_fraction'] = ((1/speedup - 1/p)/(1 - 1/p)) if p > 1 else None
    dump(out / 'summary.json', summary)
    if summary:
        with (out / 'summary.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(summary[0]))
            writer.writeheader(); writer.writerows(summary)
    md = ['# Hasil eksperimen terukur', '', f"Status run: **{status['state']}**. Warmup dikeluarkan dari ringkasan.", '',
          'Speedup adalah rasio median baseline serial terhadap median kernel konfigurasi pada scope yang sama.', '',
          '| Dataset | Konfigurasi | n | Median kernel (s) | SD (s) | Speedup | Efisiensi (%) | Agregasi (%) |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    for s in summary:
        md.append(f"| {s['scope']} | {s['configuration']} | {s['n']} | {s['kernel_sec_median']:.4f} | {s['kernel_sec_std']:.4f} | {s.get('speedup',0):.3f} | {s.get('efficiency_pct',0):.2f} | {s['aggregation_pct_median']:.2f} |")
    md += ['', 'SD adalah standar deviasi sampel waktu kernel antarulangan. Kolom agregasi adalah median rasio per percobaan.', '',
           '## Identitas hasil lengkap', '', '| Dataset | SHA-256 counts TSV kanonis |', '|---|---|']
    for scope in sorted({r['scope'] for r in rows}):
        digests = {r['counts_sha256'] for r in rows if r['scope'] == scope}
        for digest in sorted(digests): md.append(f'| {scope} | `{digest}` |')
    md += ['', '## Keseimbangan beban', '',
           '| Dataset | Konfigurasi | Maks/rata-rata waktu worker | Maks/rata-rata byte |', '|---|---|---:|---:|']
    for s in summary:
        md.append(f"| {s['scope']} | {s['configuration']} | {s['worker_compute_sec_max_over_mean_median']:.3f} | {s['worker_bytes_max_over_mean_median']:.3f} |")
    md += ['', 'Nilai waktu worker mendekati 1 menandakan waktu selesai lebih seragam. Metrik ini mencakup reserve map dan pembacaan file, tanpa waktu tunggu barrier akhir.', '',
           'Karp–Flatt pada summary.json adalah fraksi serial efektif yang juga menangkap overhead dan ketidakseimbangan; bukan pengukuran bagian serial murni.', '']
    (out / 'RESULTS.md').write_text('\n'.join(md))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for scope in sorted({s['scope'] for s in summary}):
        base = [s for s in summary if s['scope'] == scope and s['configuration'] in
                ['serial-1'] + [f'{p}-{n}' for p in ['openmp', 'mpi'] for n in [1,2,4,8,16,20,28]]]
        fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), constrained_layout=True)
        max_p = max(s['workers'] for s in base)
        axes[0].plot([1, max_p], [1, max_p], '--', color='gray', label='Ideal S=p')
        for paradigm in ['OpenMP', 'MPI']:
            data = sorted([s for s in base if s['paradigm'] == paradigm], key=lambda s:s['workers'])
            if not data: continue
            p = [s['workers'] for s in data]
            axes[0].plot(p, [s['speedup'] for s in data], 'o-', label=paradigm)
            axes[1].plot(p, [s['efficiency_pct'] for s in data], 'o-', label=paradigm)
            axes[2].errorbar(p, [s['kernel_sec_median'] for s in data], yerr=[s['kernel_sec_std'] for s in data],
                             fmt='o-', capsize=4, label=paradigm)
        for ax, title, ylabel in zip(axes, ['Speedup', 'Efisiensi', 'Median waktu kernel ± SD'], ['Tserial/Tp', '%', 'detik']):
            ax.set(title=title, xlabel='Worker', ylabel=ylabel); ax.grid(alpha=.3); ax.legend()
        fig.suptitle(f'PG-19 — {scope} — hasil baru; {len(measured)} pengukuran seluruh scope')
        fig.savefig(out / f'{scope}_performance.png', dpi=200); plt.close(fig)
        fig, ax = plt.subplots(figsize=(10,5), constrained_layout=True)
        data = sorted([s for s in summary if s['scope']==scope], key=lambda s:(s['paradigm'],s['workers'],s['configuration']))
        labels=[s['configuration'] for s in data]
        compute=[s['compute_sec_mean'] for s in data]; agg=[s['aggregation_sec_mean'] for s in data]
        ax.bar(labels, compute, label='Compute (rata-rata)'); ax.bar(labels, agg, bottom=compute, label='Agregasi (rata-rata)')
        ax.set(ylabel='detik',title=f'Dekomposisi kernel — {scope}'); ax.tick_params(axis='x',rotation=75); ax.legend()
        fig.savefig(out / f'{scope}_breakdown.png',dpi=200); plt.close(fig)
    if status['state'] == 'complete': artifact_checksums(out)
    print(out / 'RESULTS.md')

if __name__ == '__main__': main()
