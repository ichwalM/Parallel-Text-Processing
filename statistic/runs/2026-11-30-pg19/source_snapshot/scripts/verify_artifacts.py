#!/usr/bin/env python3
"""Verifikasi integritas artefak, kelengkapan percobaan, dan identitas seluruh hasil."""
import argparse
import collections
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import sha256

def require(condition, message):
    if not condition: raise RuntimeError(message)

def verify(run, dataset=None):
    out = run.resolve()
    status = json.loads((out/'status.json').read_text())
    require(status['state']=='complete' and status['input_rehashed_after'], 'Run belum selesai/rehash belum lulus')
    listed=set()
    for line in (out/'SHA256SUMS').read_text().splitlines():
        digest, name=line.split('  ',1)
        p=out/name
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(out), f'Path tidak valid: {name}')
        require(sha256(p)==digest, f'Hash artefak berbeda: {name}')
        listed.add(name)
    actual={p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file() and p.name!='SHA256SUMS'}
    require(listed==actual, 'Daftar SHA256SUMS tidak mencakup seluruh artefak')
    protocol=json.loads((out/'protocol.json').read_text())
    validation=json.loads((out/'validation.json').read_text())
    rows=[json.loads(line) for line in (out/'measurements.jsonl').read_text().splitlines()]
    require(len(rows)==status['completed'], 'Jumlah log berbeda dari status')
    ids=[r['run_id'] for r in rows]; require(len(ids)==len(set(ids)), 'run_id duplikat')
    all_manifest=[json.loads(line) for line in (out/'dataset_manifest.jsonl').read_text().splitlines()]
    for scope in protocol['scopes']:
        v=validation[scope]
        reference=out/v['reference']
        require(sha256(reference)==v['counts_sha256'], 'Hash referensi berbeda')
        words=0; unique=0; previous=''
        with reference.open() as f:
            for line in f:
                word, count=line.rstrip('\n').split('\t')
                require(word>previous and word.isascii() and word.isalpha() and word.islower() and len(word)>=3, 'TSV tidak kanonis')
                require(int(count)>0, 'Frekuensi tidak positif')
                previous=word; words+=int(count); unique+=1
        require(words==v['valid_words'], 'Jumlah kata referensi berbeda')
        scope_manifest=out/f'{scope}_manifest.jsonl'
        require(sha256(scope_manifest)==v['manifest_sha256'], 'Hash manifest scope berbeda')
        entries=[json.loads(line) for line in scope_manifest.read_text().splitlines()]
        require(len(entries)==v['files'] and sum(r['bytes'] for r in entries)==v['bytes'], 'Ukuran manifest berbeda')
        source_entries={r['path']:r for r in all_manifest}
        require(all(source_entries.get(r['path'])==r for r in entries), 'Scope berisi file di luar manifest input')
        selected=[r for r in rows if r['scope']==scope]
        configs=json.loads((out/f'{scope}_configurations.json').read_text())
        require(len(selected)==v['runs']==len(configs)*(protocol['repeats']+protocol['warmups']), 'Jumlah percobaan tidak lengkap')
        for c in configs:
            group=[r for r in selected if r['configuration']==c['id']]
            for warmup, n in [(False,protocol['repeats']),(True,protocol['warmups'])]:
                require(sorted(r['repeat'] for r in group if r['warmup']==warmup)==list(range(1,n+1)), 'Ulangan tidak lengkap')
        config_by_id={c['id']:c for c in configs}
        for r in selected:
            c=config_by_id[r['configuration']]
            require((r['paradigm'],r['actual_workers'],r['schedule'],r['chunk'])==(c['paradigm'],c['workers'],c['schedule'],c['chunk']), 'Konfigurasi berbeda dari rencana')
            require(r['counts_sha256']==v['counts_sha256'], 'Hasil seluruh map berbeda')
            require((r['files'],r['bytes'],r['valid_words'],r['unique_words'])==(v['files'],v['bytes'],words,unique), 'Metadata hasil berbeda')
            require(r['actual_workers']==r['requested_workers'], 'Jumlah worker tidak sesuai')
            require(sum(w['files'] for w in r['workers'])==v['files'] and sum(w['bytes'] for w in r['workers'])==v['bytes'], 'Statistik worker berbeda')
            require(sum(w['words'] for w in r['workers'])==words and not any(w['errors'] for w in r['workers']), 'Statistik kata/error worker berbeda')
            prefix=out/'logs'/r['run_id']
            m=json.loads(prefix.with_suffix('.metrics.json').read_text())
            require(m==json.loads(prefix.with_suffix('.stdout.json').read_text()), 'stdout dan metrics berbeda')
            require(all(r[k]==value for k,value in m.items()), 'Journal berbeda dari log metrics')
            require(abs(r['kernel_sec']-r['compute_sec']-r['aggregation_sec'])<1e-6, 'Fase kernel tidak menjumlah')
            require(abs(r['pipeline_sec']-r['scan_sec']-r['kernel_sec']-r['sort_export_sec'])<1e-6, 'Fase pipeline tidak menjumlah')
    if dataset:
        dataset=dataset.resolve()
        require(sorted(p.relative_to(dataset).as_posix() for p in dataset.rglob('*.txt') if p.is_file())==[r['path'] for r in all_manifest], 'Daftar input berubah')
        for r in all_manifest:
            require(sha256(dataset/r['path'])==r['sha256'], 'Hash input berubah: '+r['path'])
    print(f'PASS: {len(rows)} percobaan; {len(listed)} artefak; scope={list(validation)}')
    print('SHA256SUMS SHA-256:',sha256(out/'SHA256SUMS'))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('run',type=Path); ap.add_argument('--dataset',type=Path)
    args=ap.parse_args(); verify(args.run,args.dataset)
