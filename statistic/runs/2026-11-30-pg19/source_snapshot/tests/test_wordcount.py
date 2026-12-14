#!/usr/bin/env python3
"""Oracle independen dan pengujian lintas paradigma untuk kontrak tokenisasi."""
import collections
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STOPWORDS = set(re.findall(r'"([a-z]+)"', (ROOT / 'src/wordcount.hpp').read_text().split('STOPWORDS = {')[1].split('};')[0]))

class WordCountTest(unittest.TestCase):
    def test_oracle_and_all_frequencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data = tmp / 'input'; data.mkdir(); (data / 'nested').mkdir()
            for i in range(41):
                payload = (b'THE Apple apple banana. cat CAT! a an is\n' +
                           b"don't mother-in-law caf\xc3\xa9 na\xc3\xafve XYZ123ABC\x00tail" * (i + 1))
                (data / ('nested' if i % 2 else '') / f'{i:03}.txt').write_bytes(payload)
            (data / 'empty.txt').write_bytes(b'')
            (data / 'ignored.csv').write_text('ignored ignored')
            oracle = collections.Counter()
            for p in data.rglob('*.txt'):
                oracle.update(w.decode() for w in re.findall(rb'[a-z]+', p.read_bytes().lower())
                              if len(w) >= 3 and w.decode() not in STOPWORDS)
            expected = ''.join(f'{w}\t{n}\n' for w, n in sorted(oracle.items())).encode()
            commands = [[str(ROOT / 'build/serial'), str(data)]]
            commands += [[str(ROOT / 'build/openmp'), str(data), str(n), '--schedule', s, '--chunk', '4']
                         for n in [1, 2, 4] for s in ['static', 'dynamic', 'guided']]
            commands += [['mpirun', '--host', f'localhost:{n}', '--bind-to', 'none', '--mca', 'pml', 'ob1', '-np', str(n), str(ROOT / 'build/mpi_wordcount'), str(data)]
                         for n in [1, 2, 4]]
            for i, command in enumerate(commands):
                with self.subTest(command=command):
                    counts = tmp / f'{i}.tsv'; metrics = tmp / f'{i}.json'
                    p = subprocess.run([*command, '--counts', str(counts), '--metrics', str(metrics)],
                                       capture_output=True, text=True, timeout=30, env={**os.environ, 'LC_ALL': 'C'})
                    self.assertEqual(p.returncode, 0, p.stderr)
                    self.assertEqual(counts.read_bytes(), expected)
                    m = json.loads(metrics.read_text())
                    self.assertEqual(m['files'], 42)
                    self.assertEqual(m['valid_words'], sum(oracle.values()))
                    self.assertEqual(sum(w['files'] for w in m['workers']), 42)
                    self.assertEqual(m['bytes'], sum(p.stat().st_size for p in data.rglob('*.txt')))
                    self.assertAlmostEqual(m['kernel_sec'], m['compute_sec'] + m['aggregation_sec'], places=7)
                    self.assertAlmostEqual(m['pipeline_sec'], m['scan_sec'] + m['kernel_sec'] + m['sort_export_sec'], places=7)
    def test_invalid_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ['serial', 'openmp', 'mpi_wordcount']:
                command = [str(ROOT / 'build' / name), tmp]
                if name == 'mpi_wordcount': command = ['mpirun', '-np', '2', *command]
                p = subprocess.run(command, capture_output=True, timeout=30)
                self.assertNotEqual(p.returncode, 0)
            p = subprocess.run([str(ROOT / 'build/openmp'), tmp, '0'], capture_output=True)
            self.assertNotEqual(p.returncode, 0)
    def test_read_failure_rejected(self):
        # Symlink menuju /proc/self/mem tampak sebagai file regular, tetapi seek/read gagal.
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'bad.txt'; p.symlink_to('/proc/self/mem')
            result = subprocess.run([str(ROOT / 'build/serial'), tmp], capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)

if __name__ == '__main__':
    unittest.main(verbosity=2)
