#!/usr/bin/env python3
"""Pastikan verifier menolak paket bukti rusak walau checksum dibuat ulang."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from benchmark import ROOT, artifact_checksums
from verify_artifacts import verify

class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.out=Path(self.temp.name)/'run'
        shutil.copytree(ROOT/'statistic/runs/smoke',self.out)
    def tearDown(self): self.temp.cleanup()
    def test_complete_package_passes(self):
        with contextlib.redirect_stdout(io.StringIO()): verify(self.out)
    def test_changed_reference_rejected(self):
        p=self.out/'full_reference_counts.tsv'
        p.write_text(p.read_text()+'zzzz\t1\n')
        with self.assertRaisesRegex(RuntimeError,'Hash artefak berbeda'): verify(self.out)
    def test_missing_repetition_rejected_after_rehash(self):
        p=self.out/'measurements.jsonl'; rows=p.read_text().splitlines();p.write_text('\n'.join(rows[:-1])+'\n')
        status=json.loads((self.out/'status.json').read_text());status['completed']-=1
        (self.out/'status.json').write_text(json.dumps(status))
        artifact_checksums(self.out)
        with self.assertRaisesRegex(RuntimeError,'Jumlah percobaan tidak lengkap'): verify(self.out)
    def test_mismatched_run_digest_rejected_after_rehash(self):
        p=self.out/'measurements.jsonl';rows=[json.loads(l) for l in p.read_text().splitlines()]
        rows[0]['counts_sha256']='0'*64;p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
        artifact_checksums(self.out)
        with self.assertRaisesRegex(RuntimeError,'Hasil seluruh map berbeda'):verify(self.out)
    def test_incomplete_run_rejected(self):
        p=self.out/'status.json';status=json.loads(p.read_text());status['state']='running';p.write_text(json.dumps(status))
        with self.assertRaisesRegex(RuntimeError,'Run belum selesai'):verify(self.out)

if __name__=='__main__': unittest.main(verbosity=2)
