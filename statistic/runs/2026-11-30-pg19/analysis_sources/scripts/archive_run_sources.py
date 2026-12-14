#!/usr/bin/env python3
"""Simpan salinan sumber/binary yang cocok persis dengan fingerprint suatu run."""
import argparse
import json
from pathlib import Path
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import ROOT, sha256, artifact_checksums

def archive(run):
    out=run.resolve()
    fingerprints=json.loads((out/'fingerprints.json').read_text())
    for name,digest in fingerprints.items():
        source=ROOT/name; target=out/'source_snapshot'/name
        if target.exists():
            if sha256(target)!=digest: raise RuntimeError('Arsip berbeda: '+name)
            continue
        if sha256(source)!=digest: raise RuntimeError('Sumber telah berubah: '+name)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
        if sha256(target)!=digest: raise RuntimeError('Penyalinan gagal: '+name)
    if json.loads((out/'status.json').read_text())['state']=='complete': artifact_checksums(out)
    print(f'Arsip tervalidasi: {len(fingerprints)} berkas, {out}/source_snapshot')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('run',type=Path)
    archive(ap.parse_args().run)
