#!/usr/bin/env python3
"""Audit angka ringkasan dan hubungan laporan dengan bukti eksperimen terukur."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys
import zipfile
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import ROOT, sha256
from verify_artifacts import require

def audit(run):
    run=run.resolve()
    raw=[json.loads(line) for line in (run/'measurements.jsonl').read_text().splitlines()]
    summary=json.loads((run/'summary.json').read_text())
    protocol=json.loads((run/'protocol.json').read_text())
    groups=collections.defaultdict(list)
    for r in raw:
        if not r['warmup']: groups[(r['scope'],r['configuration'])].append(r)
    baseline={scope:statistics.median(r['kernel_sec'] for r in groups[scope,'serial-1']) for scope in protocol['scopes']}
    require(len(summary)==len(groups),'Ringkasan tidak mencakup seluruh konfigurasi')
    for s in summary:
        group=groups[s['scope'],s['configuration']]
        require(s['n']==len(group)==protocol['repeats'],'n ringkasan tidak sesuai')
        for name in ['scan_sec','compute_sec','aggregation_sec','kernel_sec','sort_export_sec','pipeline_sec','wall_sec']:
            values=[r[name] for r in group]
            expected={'median':statistics.median(values),'mean':statistics.mean(values),'std':statistics.stdev(values),
                      'min':min(values),'max':max(values)}
            for suffix,expected_value in expected.items():
                require(math.isclose(s[f'{name}_{suffix}'],expected_value,rel_tol=1e-10,abs_tol=1e-10),'Statistik salah: '+s['configuration']+'/'+name+'/'+suffix)
        expected_speedup=baseline[s['scope']]/statistics.median(r['kernel_sec'] for r in group)
        require(math.isclose(s['speedup'],expected_speedup,rel_tol=1e-10),'Speedup salah')
        require(math.isclose(s['efficiency_pct'],100*expected_speedup/s['workers'],rel_tol=1e-10),'Efisiensi salah')
    md=(ROOT/'docs/LAPORAN_DRAFT.md').read_text()
    require('{{' not in md and 'sedang disusun' not in md,'Draft belum terisi')
    for phrase in ['BAB I — PENDAHULUAN','BAB II — LANDASAN TEORI','BAB III — METODOLOGI DAN PERANCANGAN',
                   'BAB IV — HASIL DAN PEMBAHASAN','BAB V — PENUTUP','Abstrak','DAFTAR PUSTAKA','LAMPIRAN B']:
        require(phrase in md,'Bagian laporan tidak ada: '+phrase)
    for s in summary:
        row=f"| {s['configuration']} | {s['n']} | {s['kernel_sec_median']:.4f} | {s['kernel_sec_std']:.4f} | {s['speedup']:.3f}× | {s['efficiency_pct']:.2f} | {s['aggregation_pct_median']:.2f} |"
        require(row in md,'Angka tabel laporan berbeda: '+s['scope']+'/'+s['configuration'])
    validation=json.loads((run/'validation.json').read_text())
    for value in validation.values():
        require(value['counts_sha256'] in md and value['manifest_sha256'] in md,'Hash bukti tidak tercantum di laporan')
    require(sha256(run/'SHA256SUMS') in md,'Hash paket bukti di laporan berbeda')
    images=[]
    for target in re.findall(r'!\[[^]]*\]\(([^)]+)\)',md):
        p=(ROOT/'docs'/target).resolve();require(p.is_file(),'Gambar laporan tidak tersedia: '+target)
        images.append(sha256(p))
    with zipfile.ZipFile(ROOT/'docs/LAPORAN_DRAFT.docx') as z:
        require(z.testzip() is None,'DOCX tidak valid')
        embedded=[hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist() if name.startswith('word/media/')]
        require(set(images)==set(embedded),'Gambar Word berbeda dari sumber laporan')
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        document=ET.fromstring(z.read('word/document.xml'))
        text='\n'.join(e.text or '' for e in document.findall('.//w:t',ns))
        for value in validation.values(): require(value['counts_sha256'] in text,'Hash hasil tidak ada dalam Word')
        for s in summary: require(f"{s['kernel_sec_median']:.4f}" in text,'Angka Word berbeda dari ringkasan')
    provenance=json.loads((ROOT/'docs/report_provenance.json').read_text())
    require(provenance['summary_sha256']==sha256(run/'summary.json'),'Provenance summary berbeda')
    require(provenance['markdown_sha256']==sha256(ROOT/'docs/LAPORAN_DRAFT.md'),'Provenance Markdown berbeda')
    print(f'PASS: {len(groups)} konfigurasi, statistik seluruh fase, tabel laporan, hash, dan {len(images)} gambar Word sesuai bukti')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('run',type=Path)
    audit(ap.parse_args().run)
