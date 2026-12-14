#!/usr/bin/env python3
"""Bungkus laporan, kode, dan bukti yang telah final; dataset mentah dikecualikan."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import ROOT, sha256, dump

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('run',type=Path)
    args=ap.parse_args();run=args.run.resolve()
    final=json.loads((ROOT/'docs/VERIFIKASI_AKHIR.json').read_text())
    if final['state']!='complete' or final['run']!=run.relative_to(ROOT).as_posix():
        ap.error('Finalisasi laporan belum lulus atau run berbeda')
    subprocess.run(['sha256sum','-c',str(ROOT/'docs/SHA256SUMS')],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    paths=[ROOT/'README.md',ROOT/'Makefile',ROOT/'.gitignore',ROOT/'requirements-analysis.txt',ROOT/'requirements-report.txt',
           ROOT/'statistic/README.md',ROOT/'statistic/generate_statistics.py',ROOT/'statistic/benchmark_progress.log',ROOT/'statistic/finalization.log']
    for folder in [ROOT/'docs',ROOT/'src',ROOT/'scripts',ROOT/'tests',ROOT/'statistic/legacy',ROOT/'statistic/runs/smoke',run]:
        paths.extend(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    paths=sorted(set(p for p in paths if p.is_file()),key=lambda p:p.relative_to(ROOT).as_posix())
    destination=ROOT/'deliverables';destination.mkdir(exist_ok=True)
    archive=destination/'kelompok7-laporan-dan-bukti.zip';temporary=archive.with_suffix('.zip.tmp')
    manifest=[]
    with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in paths:
            name=p.relative_to(ROOT).as_posix();manifest.append(f'{sha256(p)}  {name}\n');z.write(p,name)
        z.writestr('PACKAGE_CONTENTS.sha256',''.join(manifest))
    with zipfile.ZipFile(temporary) as z:
        if z.testzip(): raise RuntimeError('ZIP tidak lolos pemeriksaan CRC')
        if len(z.namelist())!=len(paths)+1: raise RuntimeError('Jumlah berkas ZIP berbeda')
    temporary.replace(archive)
    digest=sha256(archive)
    (destination/'SHA256SUMS').write_text(f'{digest}  {archive.relative_to(ROOT).as_posix()}\n')
    dump(destination/'PACKAGE_INFO.json', {'created_utc':datetime.now(timezone.utc).isoformat(),
         'archive':archive.name,'sha256':digest,'files_including_internal_manifest':len(paths)+1,
         'bytes':archive.stat().st_size,'dataset_included':False,
         'input_manifest_included':True,'full_reference_counts_included':True,
         'report_manifest_sha256':sha256(ROOT/'docs/SHA256SUMS')})
    print(archive);print('SHA-256:',digest)

if __name__=='__main__':main()
