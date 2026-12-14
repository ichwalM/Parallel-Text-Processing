#!/usr/bin/env python3
"""Build an editable evidence-based deck using the supplied PPTX theme/assets."""
from pathlib import Path
import json, hashlib, copy
from zipfile import ZipFile
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.chart.data import CategoryChartData

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/presentasi'; OUT.mkdir(parents=True,exist_ok=True)
RUN=ROOT/'statistic/runs/2026-11-30-pg19'
TEMPLATE=ROOT/'Parallel-Text-Processing-Kelompok-7.pptx.pptx'
rows=json.loads((RUN/'summary.json').read_text()); lookup={(r['scope'],r['configuration']):r for r in rows}
validation=json.loads((RUN/'validation.json').read_text())
assert json.loads((RUN/'status.json').read_text())['state']=='complete'
p=Presentation(TEMPLATE)
for sid in list(p.slides._sldIdLst):
 p.part.drop_rel(sid.rId); p.slides._sldIdLst.remove(sid)
BG='F9F8F6'; NAVY='122359'; RED='C83E2B'; INK='141413'; MUTED='57534E'; LINE='DCD8D0'; TEAL='264653'; WHITE='FFFFFF'
with ZipFile(TEMPLATE) as z:
 for name in ['image1.png','image3.png']:
  (OUT/name).write_bytes(z.read('ppt/media/'+name))
flow=[]
def rect(s,x,y,w,h,color):
 sh=s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); sh.fill.solid(); sh.fill.fore_color.rgb=RGBColor.from_string(color); sh.line.fill.background(); return sh

def text(s,x,y,w,h,txt,size=28,color=INK,bold=False,font='Arial',align=None):
 sh=s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf=sh.text_frame; tf.word_wrap=True
 tf.margin_left=tf.margin_right=0; tf.margin_top=tf.margin_bottom=0
 for i,line in enumerate(txt.split('\n')):
  pa=tf.paragraphs[0] if i==0 else tf.add_paragraph(); pa.text=line; pa.font.name=font; pa.font.size=Pt(size); pa.font.bold=bold; pa.font.color.rgb=RGBColor.from_string(color); pa.space_after=Pt(12)
  if align is not None: pa.alignment=align
 return sh

def slide(title,tag,note,source='summary.json · run 2026-11-30-pg19',dark=False):
 s=p.slides.add_slide(p.slide_layouts[6]); bg=NAVY if dark else BG
 s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(bg)
 s.shapes.add_picture(str(OUT/('image1.png' if dark else 'image3.png')), Inches(.8),Inches(.4),height=Inches(.65))
 text(s,1.65,.49,15,.35,'UNIVERSITAS MUSLIM INDONESIA  /  TEKNIK INFORMATIKA',16,WHITE if dark else NAVY,True)
 text(s,.9,1.55,18,.35,tag.upper(),17,'DCD8D0' if dark else RED,True,font='Courier New')
 text(s,.9,2.15,18.2,1.2,title,42,WHITE if dark else NAVY,True)
 rect(s,.9,10.35,18.2,.015,LINE)
 text(s,.9,10.55,16.8,.35,source,13,LINE if dark else MUTED)
 text(s,18,10.5,1.1,.4,f'{len(p.slides):02}',18,WHITE if dark else NAVY,True,align=PP_ALIGN.RIGHT)
 s.notes_slide.notes_text_frame.text=note+'\nSumber: '+source
 flow.append((title,tag,note,source)); return s

def cards(s,items,y=4.0):
 w=(18.2-.4*(len(items)-1))/len(items)
 for i,(num,title,body) in enumerate(items):
  x=.9+i*(w+.4); rect(s,x,y,w,4.8,'F0EEEA'); rect(s,x,y,.055,4.8,RED if i==0 else NAVY)
  text(s,x+.3,y+.3,w-.6,.9,num,44,NAVY,True)
  text(s,x+.3,y+1.5,w-.6,.8,title,27,INK,True)
  text(s,x+.3,y+2.6,w-.6,2,body,23,MUTED)

def takeaway(s,t):
 rect(s,.9,9.25,18.2,.7,NAVY); text(s,1.15,9.4,17.7,.45,t,22,WHITE,True)

def table(s,headers,data,widths=None,y=3.75):
 widths=widths or [18.2/len(headers)]*len(headers); x0=.9; rowh=.64
 for j,row in enumerate([headers]+data):
  x=x0
  for k,cell in enumerate(row):
   rect(s,x,y+j*rowh,widths[k],rowh-.025,NAVY if j==0 else ('F0EEEA' if j%2 else 'FFFFFF'))
   text(s,x+.15,y+j*rowh+.13,widths[k]-.3,rowh-.12,str(cell),19,WHITE if j==0 else INK,j==0)
   x+=widths[k]

def chart(s,x,y,w,h,cats,series,line=True):
 d=CategoryChartData(); d.categories=cats
 for name,values,col in series: d.add_series(name,values)
 ch=s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS if line else XL_CHART_TYPE.COLUMN_CLUSTERED,Inches(x),Inches(y),Inches(w),Inches(h),d).chart
 ch.has_legend=True; ch.legend.position=XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout=False; ch.legend.font.size=Pt(18)
 ch.chart_style=10
 for ser,(_,_,col) in zip(ch.series,series):
  if line: ser.format.line.color.rgb=RGBColor.from_string(col); ser.format.line.width=Pt(3)
  else: ser.format.fill.solid(); ser.format.fill.fore_color.rgb=RGBColor.from_string(col)
 for ax in [ch.category_axis,ch.value_axis]: ax.tick_labels.font.size=Pt(17); ax.tick_labels.font.name='Arial'
 ch.value_axis.minimum_scale=0
 return ch

def r(scope,name): return lookup[(scope,name)]
def f(v,n=2): return f'{v:.{n}f}'.replace('.',',')

s=slide('Parallel Text Processing','Kelompok 7 · Kelas A3','Buka dengan pertanyaan: seberapa cepat word count dapat berjalan ketika jumlah worker ditambah? Jelaskan bahwa semua hasil MPI berasal dari satu komputer.','Template asli · implementasi dan hasil eksperimen proyek',True)
text(s,.95,3.85,16,1.4,'Pengujian Serial, OpenMP, dan MPI\npada korpus PG-19',36,WHITE)
text(s,.95,6.2,16,1,'28.752 file  /  10,93 GiB  /  satu komputer',29,'DCD8D0')
text(s,.95,8.2,16,1,'Ichwal · Ikhsan Qowiyyun\nFachrul Rezky · Fathur Rahmansyah',23,WHITE)
s=slide('Dari kebenaran hasil ke performa','01 · Alur presentasi','Jelaskan urutan presentasi. Validasi hasil didahulukan agar percepatan hanya dibandingkan pada keluaran yang identik.','docs/METODOLOGI.md · docs/PANDUAN_PENGUJIAN.md')
cards(s,[('01','Definisikan tugas','Dataset, aturan tokenisasi, dan pembagian pekerjaan.'),('02','Uji & ukur','Oracle, hash hasil, matriks worker, dan timer.'),('03','Baca hasil','Waktu, speedup, efisiensi, scheduling, dan batas kesimpulan.')])
s=slide('Satu kontrak pemrosesan untuk tiga program','02 · Masalah & kesetaraan','Terangkan bahwa pembagian kerja berbeda, tetapi tokenisasi dan stopwords sama karena memakai wordcount.hpp. Contoh: Hello, HELLO! menghasilkan hello dua kali.','README.md · src/wordcount.hpp')
cards(s,[('INPUT','File .txt rekursif','Path diurutkan. File kosong tetap dihitung sebagai file yang diproses.'),('PROSES','Aturan token sama','Huruf ASCII → lowercase; minimal 3 huruf; buang 125 stopwords.'),('OUTPUT','Tabel frekuensi','uint64_t; semua kata diurutkan ke TSV kanonis untuk validasi.')])
s=slide('Map lokal, kemudian agregasi akhir','03 · Rancangan implementasi','Koreksi uraian template lama: OpenMP merge setelah region paralel, bukan critical per worker. MPI tidak membagi potongan teks dari rank 0: setiap rank menggunakan indeks siklik pada daftar file yang sama.','src/serial.cpp · src/openmp.cpp · src/mpi_wordcount.cpp')
table(s,['Program','Distribusi pekerjaan','Penggabungan'],[['Serial','File diproses berurutan','Satu map'],['OpenMP','Thread: dynamic, chunk 4 (default)','Map lokal → merge sekuensial'],['MPI','Rank r: r, r+p, r+2p, …','Payload teks → rank 0']], [2.5,8,7.7],4)
takeaway(s,'MPI memakai memori per proses; eksperimen tetap berjalan di localhost.')
# Authentic screenshots captured from original source files in VS Code.
captures=json.loads((OUT/'kode-vscode/capture_manifest.json').read_text())
for item in captures:
 # Screenshots document the tested version retained in source_snapshot.
 source_path=ROOT/item.get('source_snapshot', item['source'])
 assert hashlib.sha256(source_path.read_bytes()).hexdigest()==item['source_sha256'], 'Recapture changed source'
 screenshot=OUT/'kode-vscode'/item['image']
 assert hashlib.sha256(screenshot.read_bytes()).hexdigest()==item['image_sha256']
 s=slide(item['title'],'Kode asli · tangkapan langsung VS Code',item['caption'],item['source']+' · screenshot VS Code · sumber SHA-256 '+item['source_sha256'][:12])
 # Give source screenshots nearly the full slide width; preserve image aspect ratio.
 for sh in s.shapes:
  if sh.has_text_frame and sh.text==item['title']: sh.top=Inches(1.72); sh.height=Inches(.72); sh.text_frame.paragraphs[0].font.size=Pt(36)
  if sh.has_text_frame and sh.text=='KODE ASLI · TANGKAPAN LANGSUNG VS CODE': sh.top=Inches(1.22)
 s.shapes.add_picture(str(screenshot), Inches(.9), Inches(2.52), width=Inches(18.2))
s=slide('Dua scope, ukuran input tetap per scope','04 · Dataset PG-19','Sampel terstratifikasi menurut ukuran, seed 20261130, mencakup minimum dan maksimum. Jangan menyatakan sampel mewakili seluruh karakteristik linguistik.','dataset_statistics.json · validation.json · protocol.json')
cards(s,[('512','Sampel terstratifikasi','232.728.813 byte\n≈ 221,95 MiB\n17.757.935 token valid'),('28.752','Korpus penuh','11.737.206.770 byte\n≈ 10,93 GiB\n880.026.908 token valid')])
s=slide('Lingkungan uji dicatat, bukan diasumsikan','05 · Perangkat & kontrol','CPU hybrid memiliki 20 core dan 28 logical CPU. Worker tidak berarti core fisik yang identik. Mesin dipakai sebagai desktop; cache OS tidak dibersihkan.','environment.json · Makefile · protocol.json')
cards(s,[('CPU','Intel i7-14700HX','20 core / 28 logical CPU\nRAM ≈ 15,32 GiB\nSatu host Linux'),('BUILD','C++17 · GCC 13.3','-O2; OpenMP: -fopenmp\nOpen MPI 4.1.6\nProgram dijalankan bergiliran'),('KONTROL','Binding dinonaktifkan','OMP_DYNAMIC=FALSE\nCache dikelola OS\nTidak ada drop_caches')])
s=slide('156 eksekusi, 130 pengukuran dianalisis','06 · Matriks eksperimen','Rinci 15 konfigurasi sampel dan 11 penuh. Masing-masing satu warmup dan lima ulangan. Randomisasi urutan dilakukan per blok ulangan. Tidak ada outlier dibuang.','protocol.json · sample_configurations.json · full_configurations.json')
table(s,['Scope','Konfigurasi','Eksekusi'],[['Sampel','Serial 1; OpenMP & MPI: 1, 2, 4, 8, 16','11 × 6 = 66'],['Sampel tambahan','OpenMP 8: static, guided-4, dynamic-1/16','4 × 6 = 24'],['Penuh','Serial 1; OpenMP & MPI: 1, 2, 4, 8, 16','11 × 6 = 66']], [3,11.2,4],4)
takeaway(s,'Per konfigurasi: 1 warmup + 5 ulangan; warmup dikeluarkan dari statistik.')
s=slide('Urutan pengujian yang dapat ditelusuri','07 · Alur pengujian','Sebelum benchmark: build dan uji fungsi; manifest dan fingerprint dibentuk. Runner menolak direktori output yang sudah ada. Sesudah seluruh eksekusi, input dihash ulang dan artefak diverifikasi.','scripts/benchmark.py · scripts/verify_artifacts.py')
table(s,['Tahap','Tindakan','Bukti'],[['1 · Persiapan','make -j3 → make test','functional_tests.log'],['2 · Identitas','Manifest input + fingerprint sumber/binary','manifest JSONL; fingerprints.json'],['3 · Eksekusi','Warmup → blok ulangan acak → cek hash TSV','measurements.jsonl; logs/'],['4 · Finalisasi','Hash ulang input → analisis → verifikasi','status.json; summary.json; SHA256SUMS']], [3,9.8,5.4],3.9)
s=slide('Hasil identik sebelum waktu dibandingkan','08 · Validasi kebenaran','Oracle Python memeriksa seluruh TSV fixture. Benchmark memakai referensi serial per scope. SHA-256 yang sama membuktikan identitas byte keluaran, bukan ketepatan untuk semua kebutuhan NLP. Verifier paket dijalankan lagi saat pembuatan presentasi.','functional_tests.log · validation.json · verify_artifacts.py')
cards(s,[('13','Kombinasi uji fungsi','Dibandingkan oracle Python; mencakup kapital, UTF-8, NUL, file kosong, dan kasus error.'),('156','Eksekusi tervalidasi','Hash seluruh tabel frekuensi harus sama dengan serial pada scope yang sama.'),('681','Artefak lolos verifier','Paket run berstatus complete; identitas sumber, log, dan manifest diperiksa.')])
s=slide('Kernel menjadi metrik utama scaling','09 · Definisi pengukuran','Kernel membandingkan implementasi yang terinstrumentasi. OpenMP clear map lokal masuk agregasi; pelepasan map nonzero MPI masuk wall. Pipeline memuat ekspor TSV penuh; wall juga memuat launcher dan teardown.','docs/METODOLOGI.md · summary.json')
table(s,['Metrik','Cakupan'],[['Kernel','Compute + agregasi; termasuk baca file dan counting'],['Pipeline','Scan + kernel + sort / ekspor TSV lengkap'],['Wall','Durasi eksternal: startup, launcher, pelaporan, teardown'],['Statistik','Median waktu; SD sampel dari 5 ulangan']], [3.6,14.6],3.8)
text(s,1.1,7.4,17.6,1.1,'S(p) = median(Tserial) / median(Tp)\nE(p) = S(p) / p × 100%',29,NAVY,True)
s=slide('Korpus penuh: 122,37 s → 13,88 s','10 · Hasil utama','Ini median kernel, bukan wall. OpenMP 16 dan MPI 16 adalah konfigurasi tercepat masing-masing paradigma di matriks penuh yang diuji. SD bukan confidence interval.','summary.json · scope full')
base=r('full','serial-1'); om=r('full','openmp-16'); mp=r('full','mpi-16')
cards(s,[(f(base['kernel_sec_median'])+' s','Serial','Baseline · 5 ulangan\nSD '+f(base['kernel_sec_std'])+' s'),(f(om['kernel_sec_median'])+' s','OpenMP · 16 thread',f(om['speedup'])+'× speedup\n'+f(om['efficiency_pct'])+'% efisiensi\nSD '+f(om['kernel_sec_std'])+' s'),(f(mp['kernel_sec_median'])+' s','MPI · 16 proses',f(mp['speedup'])+'× speedup\n'+f(mp['efficiency_pct'])+'% efisiensi\nSD '+f(mp['kernel_sec_std'])+' s')])
s=slide('Waktu turun saat jumlah worker bertambah','11 · Performa korpus penuh','Sumbu vertikal dalam detik, titik adalah median lima ulangan. Baseline serial 122,37 detik. Rincian SD ada di lampiran.','summary.json · median kernel · full')
chart(s,1,3.6,12.5,5.4,[1,2,4,8,16],[(name,[r('full',key+'-'+str(w))['kernel_sec_median'] for w in [1,2,4,8,16]],col) for name,key,col in [('OpenMP','openmp',RED),('MPI','mpi',TEAL)]])
text(s,14,4.1,4.7,3.6,'Waktu kernel (s)\n\nPada 16 worker:\nOpenMP 13,88 s\nMPI 16,30 s',27,NAVY,True)
takeaway(s,'Kedua implementasi mempercepat korpus penuh pada seluruh konfigurasi p ≥ 2.')
s=slide('Speedup meningkat, efisiensi menurun','12 · Strong scaling','Garis ideal hanya pembanding linear. Efisiensi OpenMP menurun dari 95,45 persen pada dua thread menjadi 55,11 persen pada 16 thread. Ini deskripsi hasil satu host.','summary.json · speedup dan efficiency_pct · full')
chart(s,1,3.5,11.9,5.6,[1,2,4,8,16],[(name,[r('full',key+'-'+str(w))['speedup'] for w in [1,2,4,8,16]],col) for name,key,col in [('OpenMP','openmp',RED),('MPI','mpi',TEAL)]]+[('Linear ideal',[1,2,4,8,16],'A8A49B')])
text(s,13.5,4,5.4,4.5,'Efisiensi pada p = 16\n\nOpenMP  55,11%\nMPI          46,92%\n\nSpeedup belum linear.',27,NAVY,True)
s=slide('Input kecil: lebih banyak worker belum tentu cepat','13 · Sampel vs korpus penuh','Pada sampel OpenMP 8 adalah yang tercepat di matriks. OpenMP 16 lebih lambat walau worker dua kali lipat. MPI 16 sedikit lebih cepat dari MPI 8, tetapi SD besar sehingga jangan menyatakan perbedaan ini stabil.','summary.json · scope sample')
table(s,['Konfigurasi sampel','Median kernel (s)','SD (s)','Speedup'],[[name,f(r('sample',key)['kernel_sec_median'],4),f(r('sample',key)['kernel_sec_std'],4),f(r('sample',key)['speedup'])+'×'] for name,key in [('Serial','serial-1'),('OpenMP 8','openmp-8'),('OpenMP 16','openmp-16'),('MPI 8','mpi-8'),('MPI 16','mpi-16')]], [6,4.2,4,4],3.7)
takeaway(s,'OpenMP sampel: 8 thread = 0,4389 s; 16 thread = 0,4564 s.')
s=slide('Dynamic chunk 4 tercepat pada sampel ini','14 · Scheduling OpenMP · 8 thread','Static memakai tanpa chunk eksplisit walau ID konfigurasi bernama openmp-8-static-4. Selisih dynamic chunk 1, 4, dan 16 kecil; lima ulangan tidak cukup untuk mengklaim terbaik universal.','summary.json · sample_configurations.json · sample')
keys=['openmp-8-static-4','openmp-8-guided-4','openmp-8-dynamic-1','openmp-8','openmp-8-dynamic-16']
table(s,['Schedule','Median kernel (s)','SD (s)','Maks/rerata waktu worker'],[[label,f(r('sample',key)['kernel_sec_median'],4),f(r('sample',key)['kernel_sec_std'],4),f(r('sample',key)['worker_compute_sec_max_over_mean_median'],3)] for label,key in zip(['Static (chunk default)','Guided · chunk 4','Dynamic · chunk 1','Dynamic · chunk 4','Dynamic · chunk 16'],keys)], [6,4,3.5,4.7],3.7)
takeaway(s,'Dynamic-4 ≈ 22,5% lebih singkat daripada static pada median kernel sampel.')
s=slide('Agregasi makin terlihat pada 16 worker','15 · Overhead & batas interpretasi','Persentase agregasi adalah median rasio per eksekusi, bukan rasio dari median fase. OpenMP dan MPI berbeda dalam cakupan cleanup. Jangan menyimpulkan bandwidth memori atau cache sebagai penyebab pasti karena tidak ada hardware profiling.','summary.json · aggregation_pct_median · full; docs/METODOLOGI.md')
chart(s,1,3.6,12,5.5,[2,4,8,16],[(name,[r('full',key+'-'+str(w))['aggregation_pct_median'] for w in [2,4,8,16]],col) for name,key,col in [('OpenMP','openmp',RED),('MPI','mpi',TEAL)]],False)
text(s,13.6,4,5.1,4.7,'Bagian agregasi (%)\n\nPada 16 worker:\nOpenMP 12,01%\nMPI 20,01%\n\nPenyebab hardware perlu profiling.',26,NAVY,True)
s=slide('Demo: jalankan, cocokkan hash, baca metrik','16 · Alur demonstrasi · ±3 menit','Gunakan sampel 512 file dari manifest, bukan seluruh korpus saat demo singkat. Build dan uji fungsi lebih dulu. Jalankan serial, OpenMP, MPI secara berurutan. Bandingkan hash seluruh TSV; tampilkan kernel, pipeline, wall. Perintah siap salin ada di panduan pendamping.','docs/presentasi/ALUR_PRESENTASI.md · README.md')
table(s,['Waktu','Tindakan presenter','Yang diperlihatkan'],[['0:00–0:40','make -j3; make test','Validasi fungsi / oracle'],['0:40–1:50','Serial → OpenMP 8 → MPI 8 pada sampel','File sama; counts dan metrics tersimpan'],['1:50–2:20','sha256sum ketiga counts.tsv','Tiga hash identik'],['2:20–3:00','Buka metrics; hubungkan dengan grafik','Kernel vs pipeline vs wall']], [3,8.2,7],3.85)
s=slide('Kesimpulan mengikuti ukuran input dan bukti','17 · Kesimpulan','Tutup dengan tiga jawaban: korpus penuh mendapat percepatan; konfigurasi terbaik berubah menurut input; correctness dan provenance tetap perlu. Batasi kesimpulan pada satu host, lima ulangan, cache OS, tanpa profiling hardware.','summary.json · docs/METODOLOGI.md')
cards(s,[('8,82×','OpenMP pada korpus penuh','16 thread: 13,88 s. MPI 16 proses: 7,51× dan 16,30 s.'),('8 THREAD','Tercepat pada sampel','OpenMP 8: 0,4389 s. Penambahan worker perlu diuji pada ukuran input target.'),('SATU HOST','Batas kesimpulan','Belum mengukur jaringan cluster. Desktop dan cache OS dapat menambah variasi.')])
s=slide('Diskusi & tanya jawab','Kelompok 7 · Terima kasih','Siapkan jawaban: mengapa kernel dan wall berbeda, mengapa MPI bukan cluster, bagaimana hash membuktikan hasil sama, dan mengapa dynamic tidak selalu terbaik.','Kode, journal, dan manifest tersedia di repositori proyek',True)
text(s,1,4.2,17,2,'Apakah percepatan tetap sama\njika ukuran input dan mesin berubah?',43,WHITE,True)
text(s,1,7.4,16,1,'Langkah berikut: profiling, binding terkontrol,\ndan eksperimen MPI lintas host.',28,'DCD8D0')
s=slide('Angka korpus penuh untuk sesi tanya jawab','Lampiran A · Rekap numerik','Semua nilai waktu adalah median kernel. SD adalah standar deviasi sampel lima ulangan. Worker 1 tersedia di summary.json; tabel ini fokus pada scaling 2 hingga 16.','summary.json · scope full')
rr=[r('full','serial-1')]+[r('full',k+'-'+str(w)) for k in ['openmp','mpi'] for w in [2,4,8,16]]
table(s,['Konfigurasi','Kernel (s)','SD (s)','Speedup','Efisiensi'],[[a['configuration'],f(a['kernel_sec_median'],4),f(a['kernel_sec_std'],4),f(a['speedup'],3)+'×',f(a['efficiency_pct'])+'%'] for a in rr],[5,3.8,3.2,3.2,3],3.5)
s=slide('Kernel, pipeline, dan wall tidak sama','Lampiran B · Cakupan waktu','Tabel membandingkan scope penuh dan p=16 dengan baseline serial. Pipeline memuat ekspor seluruh tabel; wall mencakup startup dan teardown. Selisih tidak semata biaya komunikasi API.','summary.json · scope full')
table(s,['Konfigurasi','Kernel (s)','Pipeline (s)','Wall (s)'],[[name]+[f(a[key+'_sec_median'],4) for key in ['kernel','pipeline','wall']] for name,a in [('Serial',base),('OpenMP 16',om),('MPI 16',mp)]],[5,4.4,4.4,4.4],4)
text(s,1,7,17.6,1.4,'Jangan menjumlah median tiap fase untuk mengklaim median total.\nDefinisi cleanup berbeda; gunakan wall untuk latensi proses lengkap.',27,NAVY,True)
s=slide('Jejak bukti dan bahan pengujian','Lampiran C · Sumber lokal','Gunakan referensi ini untuk menelusuri setiap angka. Hash penuh dan perintah demo ada di dokumen alur. Angka legacy tidak dipakai.','statistic/runs/2026-11-30-pg19/ · docs/METODOLOGI.md')
table(s,['Sumber','Kegunaan'],[['summary.json / measurements.jsonl','Angka ringkasan / setiap eksekusi mentah'],['protocol.json / environment.json','Matriks, kebijakan timer, mesin dan toolchain'],['validation.json / reference_counts.tsv','Identitas hasil serial per scope'],['fingerprints.json / source_snapshot/','Versi kode dan binary yang diuji'],['SHA256SUMS / verify_artifacts.py','Integritas paket: 156 percobaan, 681 artefak']], [8.2,10],3.7)
filename=OUT/'Parallel-Text-Processing-Kelompok-7-Pengujian.pptx'
from add_presentation_notes import apply_notes, write_docx
if (OUT/'NASKAH_PRESENTER.md').exists():
 apply_notes(p)
 write_docx()
p.save(filename)
md=['# Alur presentasi pengujian — Kelompok 7','', 'Target: ±22–26 menit + demo ±3 menit + diskusi. Slide 26–28 adalah lampiran.', '', 'Dibangun dari template asli; warna krem, navy, merah dan identitas UMI dipertahankan. Semua teks, tabel, dan grafik utama dapat diedit di PowerPoint.', '', '## Urutan slide dan catatan presenter','']
for i,(title,tag,note,source) in enumerate(flow,1): md += [f'### {i:02}. {title}', '',note,'',f'Bukti: `{source}`.','']
md+=['## Perintah demo siap salin','','Jalankan dari root proyek. Sampel dibuat sebagai symlink dari manifest eksperimen. Gunakan direktori output baru bila menjalankan demo ulang. Tidak perlu menjalankan korpus penuh saat presentasi.','', '```bash','make -j3','make test','python3 - <<\'PYDEMO\'','import json','from pathlib import Path',"source = Path('Dataset/pg19_all').resolve()", "target = Path('build/demo-presentasi/sample')",'target.mkdir(parents=True, exist_ok=True)',"for line in Path('statistic/runs/2026-11-30-pg19/sample_manifest.jsonl').read_text().splitlines():",'    item = json.loads(line)',"    rel = Path(item['path'])",'    dest = target / rel','    dest.parent.mkdir(parents=True, exist_ok=True)','    if not dest.exists():','        dest.symlink_to(source / rel)','PYDEMO','./build/serial build/demo-presentasi/sample --counts build/demo-presentasi/serial.tsv --metrics build/demo-presentasi/serial.json','./build/openmp build/demo-presentasi/sample 8 --schedule dynamic --chunk 4 --counts build/demo-presentasi/openmp.tsv --metrics build/demo-presentasi/openmp.json','OMPI_MCA_btl=self,vader,tcp mpirun --host localhost:8 --bind-to none --mca pml ob1 -np 8 ./build/mpi_wordcount build/demo-presentasi/sample --counts build/demo-presentasi/mpi.tsv --metrics build/demo-presentasi/mpi.json','sha256sum build/demo-presentasi/serial.tsv build/demo-presentasi/openmp.tsv build/demo-presentasi/mpi.tsv','```','','Hash hasil sampel yang diharapkan (jika input sesuai manifest):',f"`{validation['sample']['counts_sha256']}`",'', '## Membangun ulang presentasi','','```bash','build/report-venv/bin/pip install python-pptx','build/report-venv/bin/python scripts/build_presentation.py','```','','Pembuatan PPTX tidak menjalankan benchmark baru. Hasil berasal dari run complete 2026-11-30-pg19. Perubahan generator presentasi tidak mengubah paket bukti run tersebut.']
(OUT/'ALUR_PRESENTASI.md').write_text('\n'.join(md)+'\n')
prov={'template':TEMPLATE.name,'template_sha256':hashlib.sha256(TEMPLATE.read_bytes()).hexdigest(),'run':str(RUN.relative_to(ROOT)),'summary_sha256':hashlib.sha256((RUN/'summary.json').read_bytes()).hexdigest(),'slides':len(p.slides),'pptx_sha256':hashlib.sha256(filename.read_bytes()).hexdigest(),'run_verifier':'PASS: 156 percobaan; 681 artefak','benchmark_rerun':False}
(OUT/'presentation_provenance.json').write_text(json.dumps(prov,indent=2)+'\n')
print(filename, len(p.slides),'slides')
