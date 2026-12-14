#!/usr/bin/env python3
"""Tunggu run aktif, lalu hasilkan dan verifikasi paket laporan tanpa mengulang benchmark."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import ROOT, sha256, dump

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('run',type=Path)
    args=ap.parse_args();out=args.run.resolve()
    runner_pid = None
    while True:
        state=json.loads((out/'status.json').read_text())
        if state['state']=='complete':
            # Status complete ditulis sesaat sebelum manifest artefak selesai.
            # Tunggu proses runner benar-benar keluar agar tidak menulis bersamaan.
            while runner_pid and Path(f'/proc/{runner_pid}').exists():
                if Path(f'/proc/{runner_pid}/stat').read_text().split()[2] == 'Z': break
                time.sleep(1)
            break
        if state['state']=='failed': raise RuntimeError('Benchmark gagal: '+str(state))
        pid=state.get('pid')
        if pid: runner_pid = pid
        if pid and not Path(f'/proc/{pid}').exists(): raise RuntimeError('Runner tidak lagi hidup: '+str(state))
        time.sleep(5)
    print('Run complete; membangun hasil dan laporan',flush=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/archive_run_sources.py'),str(out)],check=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/analyze_results.py'),str(out)],check=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/plot_corpus.py'),str(out)],check=True)
    for source in [*sorted((ROOT/'scripts').glob('*.py')), ROOT/'docs/LAPORAN_TEMPLATE.md', ROOT/'docs/METODOLOGI.md', ROOT/'docs/PANDUAN_PENGUJIAN.md', ROOT/'requirements-analysis.txt', ROOT/'requirements-report.txt', ROOT/'docs/requirements-report.lock.txt']:
        target=out/'analysis_sources'/source.relative_to(ROOT)
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    from benchmark import artifact_checksums
    artifact_checksums(out)
    subprocess.run([sys.executable,str(ROOT/'scripts/verify_artifacts.py'),str(out),'--dataset',json.loads((out/'protocol.json').read_text())['dataset']],check=True)
    subprocess.run([str(ROOT/'build/report-venv/bin/python'),str(ROOT/'scripts/build_report.py'),str(out)],check=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/audit_report.py'),str(out)],check=True)
    markdown=(ROOT/'docs/LAPORAN_DRAFT.md').read_text()
    if '{{' in markdown: raise RuntimeError('Placeholder laporan belum terisi')
    with zipfile.ZipFile(ROOT/'docs/LAPORAN_DRAFT.docx') as z:
        if z.testzip(): raise RuntimeError('DOCX rusak')
        document=ET.fromstring(z.read('word/document.xml'))
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        paragraphs=len(document.findall('.//w:p',ns)); tables=len(document.findall('.//w:tbl',ns))
        images=len([name for name in z.namelist() if name.startswith('word/media/')])
        if paragraphs<100 or tables<8 or images<3: raise RuntimeError('Struktur laporan Word tidak lengkap')
    fingerprint=json.loads((out/'fingerprints.json').read_text())
    if not all(sha256(out/'source_snapshot'/name)==digest for name,digest in fingerprint.items()):
        raise RuntimeError('Arsip sumber tidak sesuai fingerprint')
    dump(ROOT/'docs/VERIFIKASI_AKHIR.json', {'state':'complete','verified_utc':datetime.now(timezone.utc).isoformat(),
         'run':str(out.relative_to(ROOT)), 'run_sha256sums_sha256':sha256(out/'SHA256SUMS'),
         'source_snapshot_matches_fingerprints':True, 'input_content_reverified':True,
         'docx_paragraphs':paragraphs,'docx_tables':tables,'docx_images':images,
         'report_no_unfilled_data_markers':True})
    files=[ROOT/'README.md',ROOT/'Makefile',ROOT/'.gitignore',ROOT/'requirements-analysis.txt',ROOT/'requirements-report.txt',
           *sorted((ROOT/'docs').glob('*')),*sorted((ROOT/'src').glob('*')),
           *sorted((ROOT/'scripts').glob('*.py')),*sorted((ROOT/'tests').glob('*.py')),
           ROOT/'statistic/README.md',ROOT/'statistic/generate_statistics.py',out/'SHA256SUMS']
    with (ROOT/'docs/SHA256SUMS').open('w') as f:
        for p in files:
            if p.is_file() and p!=ROOT/'docs/SHA256SUMS':
                f.write(f'{sha256(p)}  {p.relative_to(ROOT).as_posix()}\n')
    subprocess.run(['sha256sum','-c',str(ROOT/'docs/SHA256SUMS')],cwd=ROOT,check=True)
    print('FINAL COMPLETE',flush=True)
    print('SHA-256 docs/SHA256SUMS:',sha256(ROOT/'docs/SHA256SUMS'),flush=True)

if __name__=='__main__': main()
