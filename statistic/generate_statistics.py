#!/usr/bin/env python3
"""Kompatibilitas entrypoint lama; grafik bersumber dari run terukur."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/analyze_results.py'), run_name='__main__')
