#!/usr/bin/env python3
"""Bangun draft Markdown dan Word dari run complete yang lolos verifikasi."""
import argparse
import collections
from datetime import datetime, timezone
import heapq
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from benchmark import sha256, dump
from verify_artifacts import verify

def number(value): return f'{value:,}'.replace(',', '.')
def table(items):
    lines=['| Konfigurasi | n | Median kernel (s) | SD (s) | Speedup | Efisiensi (%) | Agregasi (%) |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for s in items:
        lines.append(f"| {s['configuration']} | {s['n']} | {s['kernel_sec_median']:.4f} | {s['kernel_sec_std']:.4f} | {s['speedup']:.3f}× | {s['efficiency_pct']:.2f} | {s['aggregation_pct_median']:.2f} |")
    return '\n'.join(lines)

def docx_export(markdown, destination):
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc=Document(); section=doc.sections[0]
    section.page_height=Cm(29.7); section.page_width=Cm(21)
    section.top_margin=Cm(2.5); section.bottom_margin=Cm(2.5)
    section.left_margin=Cm(3); section.right_margin=Cm(2.5)
    normal=doc.styles['Normal']; normal.font.name='Times New Roman'; normal.font.size=Pt(12)
    normal.paragraph_format.line_spacing=1.5
    normal.paragraph_format.space_after=Pt(6)
    for name in ['Title','Heading 1','Heading 2','Heading 3']:
        doc.styles[name].font.name='Times New Roman'; doc.styles[name].font.color.rgb=RGBColor(0,0,0)
    footer=section.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement('w:fldSimple'); field.set(qn('w:instr'),'PAGE'); footer._p.append(field)
    def text_clean(s):
        s=re.sub(r'\[([^]]+)\]\(([^)]+)\)',r'\1 (\2)',s)
        return s.replace('**','').replace('`','')
    lines=markdown.splitlines(); i=0; first=True
    while i<len(lines):
        line=lines[i]
        if not line.strip(): i+=1; continue
        if line.startswith('```'):
            block=[]; i+=1
            while i<len(lines) and not lines[i].startswith('```'): block.append(lines[i]); i+=1
            p=doc.add_paragraph(); p.paragraph_format.line_spacing=1
            run=p.add_run('\n'.join(block)); run.font.name='Courier New'; run.font.size=Pt(7)
            i+=1; continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                cells=[s.strip() for s in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',s or '-') for s in cells): rows.append(cells)
                i+=1
            t=doc.add_table(rows=1,cols=len(rows[0])); t.style='Table Grid'
            for k,c in enumerate(rows[0]): t.rows[0].cells[k].text=text_clean(c)
            for row in rows[1:]:
                cells=t.add_row().cells
                for k,c in enumerate(row): cells[k].text=text_clean(c)
            for rindex,row in enumerate(t.rows):
                for cell in row.cells:
                    for p in cell.paragraphs:
                        p.paragraph_format.line_spacing=1.0; p.paragraph_format.space_after=Pt(3)
                        for run in p.runs: run.font.size=Pt(8 if len(row.cells)>5 else 10); run.bold=rindex==0
            trpr=t.rows[0]._tr.get_or_add_trPr(); repeat=OxmlElement('w:tblHeader'); trpr.append(repeat)
            doc.add_paragraph(); continue
        image=re.fullmatch(r'!\[([^]]*)\]\(([^)]+)\)',line)
        if image:
            path=(ROOT/'docs'/image.group(2)).resolve()
            doc.add_picture(str(path),width=Cm(15.3)); i+=1; continue
        heading=re.match(r'^(#{1,3})\s+(.*)',line)
        if heading:
            level=len(heading.group(1)); content=text_clean(heading.group(2))
            if first:
                p=doc.add_paragraph(content,'Title'); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; first=False
            else:
                if level==1 and (content.startswith('BAB ') or content.startswith('DAFTAR PUSTAKA') or content.startswith('LAMPIRAN')):
                    doc.add_page_break()
                doc.add_heading(content,level=min(level,3))
            i+=1; continue
        if re.match(r'^\d+\.\s',line) or line.startswith('- '):
            style='List Number' if re.match(r'^\d+\.\s',line) else 'List Bullet'
            doc.add_paragraph(text_clean(re.sub(r'^(\d+\.\s+|-\s+)', '',line)),style)
            i+=1; continue
        paragraph=[line.rstrip()]; i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|!\[|- |\d+\. )',lines[i]):
            paragraph.append(lines[i].rstrip()); i+=1
        p=doc.add_paragraph(text_clean(' '.join(paragraph)))
        p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    doc.core_properties.title='Draft Laporan Komputasi Paralel — Word Count PG-19'
    doc.core_properties.author='Kelompok 7 — Kelas A3'
    doc.core_properties.subject='Eksperimen Serial, OpenMP, MPI pada satu host'
    doc.save(destination)

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('run',type=Path)
    ap.add_argument('--skip-docx',action='store_true'); args=ap.parse_args()
    out=args.run.resolve(); verify(out)
    summary=json.loads((out/'summary.json').read_text())
    rows=[json.loads(l) for l in (out/'measurements.jsonl').read_text().splitlines()]
    protocol=json.loads((out/'protocol.json').read_text())
    validation=json.loads((out/'validation.json').read_text())
    stats=json.loads((out/'dataset_statistics.json').read_text())
    env=json.loads((out/'environment.json').read_text())
    def require(cond, msg):
        if not cond: raise RuntimeError(msg)
    require(set(validation)=={'sample','full'},'Laporan memerlukan scope sample dan full')
    require(protocol['repeats']==5 and protocol['workers']==[1,2,4,8,16], 'Template laporan ini ditujukan untuk matriks 5 ulangan dan worker 1,2,4,8,16')
    lookup={(s['scope'],s['configuration']):s for s in summary}
    def get(scope,c): return lookup[scope,c]
    def main_items(scope):
        return [get(scope,'serial-1')]+[get(scope,f'{p}-{n}') for p in ['openmp','mpi'] for n in protocol['workers']]
    full=main_items('full'); sample=main_items('sample')
    best_omp=min([s for s in full if s['paradigm']=='OpenMP'],key=lambda s:s['kernel_sec_median'])
    best_mpi=min([s for s in full if s['paradigm']=='MPI'],key=lambda s:s['kernel_sec_median'])
    serial=get('full','serial-1'); v=validation['full']; vs=validation['sample']
    unique=next(r['unique_words'] for r in rows if r['scope']=='full')
    full_text=table(full)+f"\n\nBaseline serial memiliki median {serial['kernel_sec_median']:.4f} detik. OpenMP tercepat dalam rentang uji adalah {best_omp['workers']} thread ({best_omp['kernel_sec_median']:.4f} detik; {best_omp['speedup']:.3f}×), sedangkan MPI tercepat adalah {best_mpi['workers']} proses ({best_mpi['kernel_sec_median']:.4f} detik; {best_mpi['speedup']:.3f}×)."
    full_text+='\n\n| Konfigurasi | Median pipeline (s) | Median wall (s) | Speedup pipeline | Speedup wall | CV kernel (%) |\n|---|---:|---:|---:|---:|---:|'
    for s in full:
        full_text+=f"\n| {s['configuration']} | {s['pipeline_sec_median']:.4f} | {s['wall_sec_median']:.4f} | {s['pipeline_speedup']:.3f}× | {serial['wall_sec_median']/s['wall_sec_median']:.3f}× | {s['kernel_cv_pct']:.2f} |"
    ablations=[get('sample',c) for c in ['openmp-8','openmp-8-static-4','openmp-8-guided-4','openmp-8-dynamic-1','openmp-8-dynamic-16']]
    scheduling=table(ablations)+'\n\n| Konfigurasi | Maks/rata-rata waktu worker | Maks/rata-rata byte |\n|---|---:|---:|'
    for s in ablations:
        scheduling+=f"\n| {s['configuration']} | {s['worker_compute_sec_max_over_mean_median']:.3f} | {s['worker_bytes_max_over_mean_median']:.3f} |"
    d=get('sample','openmp-8'); st=get('sample','openmp-8-static-4')
    scheduling+=f"\n\nDynamic chunk 4 memiliki median {d['kernel_sec_median']:.4f} detik dibanding static {st['kernel_sec_median']:.4f} detik. Rasio static/dynamic adalah {st['kernel_sec_median']/d['kernel_sec_median']:.3f}. Ketimpangan waktu masing-masing {d['worker_compute_sec_max_over_mean_median']:.3f} dan {st['worker_compute_sec_max_over_mean_median']:.3f}. Angka ini mengevaluasi H2 pada sampel yang sama; tidak membuktikan static selalu gagal pada semua korpus. Pada static, label chunk 4 pada ID konfigurasi merupakan parameter CLI yang diabaikan untuk memakai static default tanpa chunk eksplisit."
    for scope in ['sample', 'full']:
        a, b = get(scope, 'openmp-8'), get(scope, 'mpi-8')
        scheduling += f"\n\nPerbandingan awal OpenMP dynamic dengan MPI siklik pada {scope}, 8 worker: rasio maksimum/rata-rata waktu worker masing-masing {a['worker_compute_sec_max_over_mean_median']:.3f} dan {b['worker_compute_sec_max_over_mean_median']:.3f}. Perbandingan ini bersifat deskriptif karena model memori dan runtime juga berbeda; eksperimen static/dynamic di OpenMP membantu memisahkan pengaruh kebijakan scheduling."

    h1=[s for s in full if s['workers']>1 and s['speedup']>1]
    h2=d['worker_compute_sec_max_over_mean_median']<st['worker_compute_sec_max_over_mean_median']
    compare=[]
    for scope in ['sample','full']:
        omp_wins=[]; mpi_wins=[]
        for n in protocol['workers']:
            a,b=get(scope,f'openmp-{n}'),get(scope,f'mpi-{n}')
            (omp_wins if a['kernel_sec_median']<b['kernel_sec_median'] else mpi_wins).append(str(n))
        compare.append(f"Pada {scope}, median kernel OpenMP lebih rendah pada p={','.join(omp_wins) or 'tidak ada'}, sedangkan MPI lebih rendah atau sama pada p={','.join(mpi_wins) or 'tidak ada'}.")
        omp_wall=[str(n) for n in protocol['workers'] if get(scope,f'openmp-{n}')['wall_sec_median'] < get(scope,f'mpi-{n}')['wall_sec_median']]
        mpi_wall=[str(n) for n in protocol['workers'] if str(n) not in omp_wall]
        compare.append(f"Untuk median wall pada {scope}, OpenMP lebih rendah pada p={','.join(omp_wall) or 'tidak ada'}; MPI lebih rendah atau sama pada p={','.join(mpi_wall) or 'tidak ada'}. Perbandingan wall mencakup startup dan pembersihan proses.")

    discussion=f"H1: {len(h1)} dari 8 konfigurasi paralel penuh dengan p>1 memberikan speedup di atas 1; semua keluaran identik terhadap referensi serial. Klaim percepatan dibatasi konfigurasi yang terukur.\n\nH2: dugaan pengurangan ketimpangan waktu oleh dynamic dibanding static {'didukung secara deskriptif' if h2 else 'tidak didukung'} pada sampel ini. Perbandingan hanya menggunakan 8 thread dan lima ulangan.\n\nH3: "+' '.join(compare)+' Biaya agregasi dan waktu total harus dinilai terpisah; tidak ada asumsi bahwa salah satu paradigma selalu unggul.'
    discussion+='\n\n| Worker | Agregasi OpenMP penuh (%) | Agregasi MPI penuh (%) | Karp–Flatt OpenMP | Karp–Flatt MPI |\n|---:|---:|---:|---:|---:|'
    for n in protocol['workers']:
        a,b=get('full',f'openmp-{n}'),get('full',f'mpi-{n}')
        k=lambda s: f"{s['karp_flatt_effective_serial_fraction']:.5f}" if s['workers']>1 else '—'
        discussion+=f"\n| {n} | {a['aggregation_pct_median']:.2f} | {b['aggregation_pct_median']:.2f} | {k(a)} | {k(b)} |"
    sublinear=sum(s['speedup']<s['workers'] for s in full if s['workers']>1)
    discussion+=f"\n\nH4: {sublinear} dari 8 konfigurasi penuh dengan p>1 menunjukkan S(p)<p. Efisiensi OpenMP 16 thread adalah {get('full','openmp-16')['efficiency_pct']:.2f}%, dan MPI 16 proses {get('full','mpi-16')['efficiency_pct']:.2f}%. Nilai maksimum worker yang diuji bukan bukti optimum global. Parameter Karp–Flatt di atas adalah indikator efektif, bukan fraksi serial murni atau pembuktian penyebab hardware."
    top=[]
    with (out/v['reference']).open() as f:
        top=heapq.nsmallest(50,((int(count),word) for word,count in (line.rstrip('\n').split('\t') for line in f)),key=lambda p:(-p[0],p[1]))
    top_lines=['| Peringkat | Kata | Frekuensi | Persentase token valid |','|---:|---|---:|---:|']
    for i,(count,word) in enumerate(top[:15],1):
        top_lines.append(f'| {i} | {word} | {number(count)} | {100*count/v["valid_words"]:.4f}% |')
    import csv
    with (ROOT/'docs/TOP50_TERVERIFIKASI.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['rank','word','frequency','percentage_valid_words'])
        for i,(count,word) in enumerate(top,1): w.writerow([i,word,count,100*count/v['valid_words']])
    hashes=[]
    for scope,sv in validation.items():
        hashes += [f"Dataset {scope}: {number(sv['files'])} file; {number(sv['bytes'])} byte.", '',
                   f"SHA-256 manifest {scope}:", '',f"`{sv['manifest_sha256']}`",'',
                   f"SHA-256 seluruh frekuensi {scope}:",'',f"`{sv['counts_sha256']}`",'']
    hashes += ['SHA-256 manifest paket bukti SHA256SUMS:', '',f"`{sha256(out/'SHA256SUMS')}`",'',
               'Fingerprint sumber dan executable tercantum per file pada fingerprints.json. Hash dokumen laporan dan paket bukti diperiksa melalui docs/SHA256SUMS.']
    cpu=json.loads(env['system'][0]['stdout'])['lscpu']
    cpu_data={item['field'].rstrip(':'):item['data'] for item in cpu}
    environment='| Komponen | Nilai aktual |\n|---|---|\n'
    environment+=f"| CPU | {cpu_data.get('Model name','lihat environment.json')} |\n| Logical CPU | {cpu_data.get('CPU(s)','')} |\n| Core/socket | {cpu_data.get('Core(s) per socket','')} |\n| RAM | MemTotal dari free -b: {env['system'][2]['stdout'].splitlines()[1].split()[1]} byte |\n| OS/kernel | {env['platform']} |\n| Compiler | {env['toolchain'][0]['stdout'].splitlines()[0]} |\n| MPI | {env['toolchain'][2]['stdout'].splitlines()[0]} |\n| Python runner | {env['python'].split()[0]} |"
    dataset_text='| Scope | File | Ukuran byte | Token valid |\n|---|---:|---:|---:|'
    for scope,sv in validation.items(): dataset_text+=f"\n| {scope} | {number(sv['files'])} | {number(sv['bytes'])} | {number(sv['valid_words'])} |"
    dataset_text+=f"\n\nKorpus penuh berukuran {stats['bytes']/1024**3:.4f} GiB. Ukuran file minimum {number(stats['min_bytes'])} byte, maksimum {number(stats['max_bytes'])} byte, rata-rata {stats['mean_bytes']:.2f} byte, median {stats['median_bytes']:.2f} byte, dan SD populasi {stats['std_bytes']:.2f} byte. CV ukuran {stats['cv']:.4f} menunjukkan variasi ukuran tinggi, tetapi tidak sendiri membuktikan tingkat ketimpangan pembagian pada konfigurasi tertentu."
    memory=[]
    for r in rows:
        for which in ['memory_before','memory_after']:
            memory.append(r[which])
    available=[int(m['MemAvailable'].split()[0])/1024**2 for m in memory]
    swapused=[(int(m['SwapTotal'].split()[0])-int(m['SwapFree'].split()[0]))/1024**2 for m in memory]
    environment+=f"\n\nSnapshot MemAvailable selama seluruh run berkisar {min(available):.2f}–{max(available):.2f} GiB. Swap terpakai berkisar {min(swapused):.2f}–{max(swapused):.2f} GiB. Ini snapshot batas proses, bukan trace puncak sesaat."
    conclusions=[f"1. Implementasi Serial, OpenMP, dan MPI menghasilkan seluruh frekuensi identik pada {len(rows)} eksekusi termasuk warmup; korpus penuh menghasilkan {number(v['valid_words'])} token valid dan {number(unique)} kata unik.",
                 f"2. Pada korpus penuh, OpenMP terbaik dalam rentang uji adalah {best_omp['workers']} thread dengan median {best_omp['kernel_sec_median']:.4f} detik dan speedup {best_omp['speedup']:.3f}×. MPI terbaik adalah {best_mpi['workers']} proses dengan median {best_mpi['kernel_sec_median']:.4f} detik dan speedup {best_mpi['speedup']:.3f}×.",
                 f"3. Pada sampel, dynamic chunk 4 terhadap static memiliki rasio waktu static/dynamic {st['kernel_sec_median']/d['kernel_sec_median']:.3f}. Bukti scheduling terbatas satu scope, satu jumlah thread, dan kebijakan mesin yang dicatat.",
                 '4. Agregasi merupakan biaya tambahan yang terukur. Pembahasan menggunakan hasil tiap konfigurasi dan tidak menyatakan OpenMP atau MPI selalu lebih cepat tanpa mempertimbangkan scope serta jumlah worker.',
                 '5. Paket pengujian menyimpan manifest input, log mentah, variasi antarulangan, fingerprint program, dan hash hasil lengkap. Generalisasi ke cluster, core binding tertentu, atau penyebab hardware spesifik memerlukan eksperimen tambahan.']
    abstract=f"Penelitian ini membandingkan word count Serial, OpenMP, dan MPI pada korpus PG-19 sebanyak {number(v['files'])} file ({stats['bytes']/1024**3:.2f} GiB) pada satu komputer Intel Core i7-14700HX. Pengujian strong scaling menggunakan 1, 2, 4, 8, dan 16 worker, satu warmup, dan lima pengulangan per konfigurasi. Sampel {number(vs['files'])} file digunakan untuk eksperimen scheduling tambahan. Waktu pemindaian, komputasi, agregasi, dan ekspor dipisahkan; median waktu kernel menjadi metrik utama. Seluruh tabel frekuensi diekspor secara kanonis dan dibandingkan dengan SHA-256. Korpus penuh menghasilkan {number(v['valid_words'])} token valid dan {number(unique)} kata unik. Median Serial adalah {serial['kernel_sec_median']:.4f} detik. OpenMP tercepat pada {best_omp['workers']} thread mencapai {best_omp['kernel_sec_median']:.4f} detik ({best_omp['speedup']:.3f}×), sedangkan MPI tercepat pada {best_mpi['workers']} proses mencapai {best_mpi['kernel_sec_median']:.4f} detik ({best_mpi['speedup']:.3f}×). Semua {len(rows)} eksekusi termasuk warmup memiliki hash keluaran yang konsisten dalam scope masing-masing. Hasil berlaku pada satu host dengan cache yang dikelola OS; pembatas hardware spesifik dan kinerja cluster tidak disimpulkan tanpa pengukuran tambahan."
    validation_text=f"Sebanyak {len(rows)} eksekusi diselesaikan: {sum(r['warmup'] for r in rows)} warmup dan {sum(not r['warmup'] for r in rows)} pengukuran. Setiap konfigurasi memiliki lima ulangan terukur. Seluruh keluaran dalam scope yang sama memiliki SHA-256 identik. Korpus penuh menghasilkan {number(v['valid_words'])} token valid dan {number(unique)} kata unik. Input di-hash ulang setelah semua run, serta fingerprint sumber dan binary tidak berubah selama eksperimen. Log fungsi sebelum benchmark menyatakan seluruh pengujian lulus. Pemeriksa artefak juga memeriksa kelengkapan matriks dan konsistensi statistik worker."
    substitutions={'ABSTRACT':abstract,'ENVIRONMENT':environment,'DATASET':dataset_text,'VALIDATION':validation_text,
                   'FULL_RESULTS':full_text,'SAMPLE_RESULTS':table(sample),'SCHEDULING':scheduling,'DISCUSSION':discussion,
                   'TOP_WORDS':'\n'.join(top_lines),'CONCLUSIONS':'\n\n'.join(conclusions),'HASHES':'\n'.join(hashes)}
    template=ROOT/'docs/LAPORAN_TEMPLATE.md'; markdown=template.read_text()
    for key,value in substitutions.items(): markdown=markdown.replace('{{'+key+'}}',value)
    # Path grafik mengikuti lokasi run yang diberikan, bukan hanya run bawaan.
    import os
    relative=os.path.relpath(out,ROOT/'docs')
    markdown=markdown.replace('../statistic/runs/2026-11-30-pg19/',relative+'/')
    markdown=markdown.replace('statistic/runs/2026-11-30-pg19',out.relative_to(ROOT).as_posix())
    require(not re.search(r'\{\{[A-Z_]+\}\}',markdown),'Placeholder belum terisi')
    destination=ROOT/'docs/LAPORAN_DRAFT.md'; destination.write_text(markdown)
    if not args.skip_docx: docx_export(markdown,ROOT/'docs/LAPORAN_DRAFT.docx')
    dump(ROOT/'docs/report_provenance.json', {'generated_utc':datetime.now(timezone.utc).isoformat(),
        'run':str(out.relative_to(ROOT)), 'run_sha256sums_sha256':sha256(out/'SHA256SUMS'),
        'template_sha256':sha256(template),'generator_sha256':sha256(Path(__file__)),
        'summary_sha256':sha256(out/'summary.json'),'markdown_sha256':sha256(destination),
        'report_status':'Draft berdasarkan seluruh eksperimen complete; identitas administratif belum lengkap'})
    print(destination)

if __name__=='__main__': main()
