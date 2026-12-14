#!/usr/bin/env python3
"""Grafik korpus dan Top-15 dari manifest input serta TSV keluaran terverifikasi."""
import argparse
import csv
import heapq
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import artifact_checksums, dump

def report_performance(summary, out, plt):
    """Varian gambar selebar halaman A4, dengan font pada ukuran cetak."""
    for scope in sorted({s['scope'] for s in summary}):
        main=[s for s in summary if s['scope']==scope and
              s['configuration']==f"{s['paradigm'].lower()}-{s['workers']}"]
        parallel=[s for s in main if s['paradigm']!='Serial']
        if not parallel: continue
        workers=sorted({s['workers'] for s in parallel})
        fig=plt.figure(figsize=(6.2,6.8),constrained_layout=True)
        grid=fig.add_gridspec(2,2)
        axes=[fig.add_subplot(grid[0,0]),fig.add_subplot(grid[0,1]),fig.add_subplot(grid[1,:])]
        axes[0].plot(workers,workers,'--',color='gray',label='Ideal S=p')
        for paradigm,color in [('OpenMP','#2563eb'),('MPI','#c2410c')]:
            group=sorted([s for s in parallel if s['paradigm']==paradigm],key=lambda s:s['workers'])
            if not group: continue
            p=[s['workers'] for s in group]
            axes[0].plot(p,[s['speedup'] for s in group],'o-',color=color,label=paradigm,markersize=4)
            axes[1].plot(p,[s['efficiency_pct'] for s in group],'o-',color=color,label=paradigm,markersize=4)
            axes[2].errorbar(p,[s['kernel_sec_median'] for s in group],yerr=[s['kernel_sec_std'] for s in group],
                             fmt='o-',color=color,capsize=4,label=paradigm,markersize=4)
        for ax,title,ylabel in zip(axes,['Speedup','Efisiensi','Median waktu kernel ± SD'],['Tserial/Tp','%','detik']):
            ax.set(title=title,xlabel='Worker',ylabel=ylabel,xticks=workers)
            ax.grid(alpha=.25);ax.legend(fontsize=8)
        fig.suptitle(f'PG-19 — {scope} — lima pengulangan terukur',fontsize=11)
        fig.savefig(out/f'{scope}_performance_report.png',dpi=220);plt.close(fig)
        fig,ax=plt.subplots(figsize=(6.2,6),constrained_layout=True)
        ordered=sorted(main,key=lambda s:(s['paradigm'],s['workers']))
        labels=[s['configuration'] for s in ordered]
        compute=[s['compute_sec_mean'] for s in ordered]
        aggregation=[s['aggregation_sec_mean'] for s in ordered]
        ax.barh(labels,compute,label='Compute',color='#2563eb')
        ax.barh(labels,aggregation,left=compute,label='Agregasi',color='#d97706')
        ax.invert_yaxis();ax.grid(axis='x',alpha=.25)
        ax.set(xlabel='Rata-rata waktu (detik)',title=f'Dekomposisi kernel — {scope}')
        ax.legend(fontsize=9,loc='upper center',bbox_to_anchor=(.5,-.1),ncol=2,frameon=False)
        fig.savefig(out/f'{scope}_breakdown_report.png',dpi=220);plt.close(fig)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('run',type=Path)
    out=ap.parse_args().run.resolve()
    if json.loads((out/'status.json').read_text())['state']!='complete':
        ap.error('Grafik akhir membutuhkan run complete')
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9, 'axes.titlesize': 10})
    records=[json.loads(line) for line in (out/'dataset_manifest.jsonl').read_text().splitlines()]
    sizes=np.array([r['bytes'] for r in records],dtype=np.float64)/1024
    positive=sizes[sizes>0]
    fig,(ax1,ax2)=plt.subplots(2,1,figsize=(6.2,7),constrained_layout=True)
    bins=np.geomspace(positive.min(),positive.max(),61)
    ax1.hist(positive,bins=bins,color='#2563eb',edgecolor='white',linewidth=.3)
    ax1.axvline(np.median(sizes),color='#b91c1c',linestyle='--',label='Median')
    ax1.axvline(np.mean(sizes),color='#a16207',label='Rata-rata')
    ax1.set(xscale='log',xlabel='Ukuran (KiB, log)',ylabel='Jumlah file',title=f'Distribusi {len(sizes):,} file')
    ax1.legend();ax1.grid(alpha=.2)
    ordered=np.sort(positive)
    ax2.plot(ordered,100*np.arange(1,len(ordered)+1)/len(sizes),color='#047857')
    ax2.set(xscale='log',xlabel='Ukuran (KiB, log)',ylabel='Kumulatif (%)',title='CDF ukuran file positif')
    ax2.grid(alpha=.2)
    fig.suptitle('PG-19 — ukuran dihitung dari manifest input eksperimen')
    fig.savefig(out/'dataset_distribution.png',dpi=200);plt.close(fig)
    validation=json.loads((out/'validation.json').read_text())['full']
    with (out/validation['reference']).open() as f:
        top=heapq.nsmallest(50,((int(count),word) for word,count in (line.rstrip('\n').split('\t') for line in f)),key=lambda pair:(-pair[0],pair[1]))
    with (out/'top_words.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['rank','word','frequency','percentage_valid_words'])
        for i,(count,word) in enumerate(top,1):w.writerow([i,word,count,100*count/validation['valid_words']])
    selected=top[:15][::-1]
    fig,ax=plt.subplots(figsize=(6.2,5.8),constrained_layout=True)
    bars=ax.barh([word for count,word in selected],[count/1e6 for count,word in selected],color='#2563eb')
    ax.bar_label(bars,fmt='%.3f',padding=3,fontsize=8)
    ax.set(xlabel='Frekuensi (juta kemunculan)',title='Top-15 token valid PG-19 — hasil TSV terverifikasi')
    ax.set_xlim(0,max(count for count,word in selected)/1e6*1.18);ax.grid(axis='x',alpha=.2)
    fig.savefig(out/'top_words_bar.png',dpi=200);plt.close(fig)
    dump(out/'plot_environment.json',{'numpy':np.__version__,'matplotlib':matplotlib.__version__,
        'backend':matplotlib.get_backend(),'zero_byte_files':int(np.sum(sizes==0)),
        'source':'dataset_manifest.jsonl and full_reference_counts.tsv'})
    summary=json.loads((out/'summary.json').read_text())
    report_performance(summary,out,plt)
    artifact_checksums(out)
    print('Grafik korpus dan Top-15 dibuat dari input/output run')

if __name__=='__main__':main()
