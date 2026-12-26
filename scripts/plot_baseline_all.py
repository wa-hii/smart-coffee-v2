"""Plot all baseline CSVs offline; source CSVs remain read-only."""
import argparse
from pathlib import Path
from datetime import datetime
import hashlib, json
from collections import defaultdict
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, ScalarFormatter
from PIL import Image

COLS = ["adc_tgs822","adc_mq135","adc_mq3","adc_tgs2611","adc_tgs2620",
        "adc_tgs2600","adc_tgs2602","adc_mq8","adc_tgs813","adc_tgs816","temperature","humidity"]
STYLES = ["-","--","-.",":"]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def label(c):
    return c[4:].upper() if c.startswith("adc_") else {"temperature":"Temperatur","humidity":"Kelembapan"}[c]


def units(c, delta):
    if c.startswith("adc_"):
        return "Delta ADC (count)" if delta else "ADC (count)"
    if c == "temperature":
        return "Delta suhu (deg C)" if delta else "Suhu (deg C)"
    return "Delta RH (poin %)" if delta else "RH (%)"


def read_sessions(source):
    sessions = []
    for i, p in enumerate(sorted(source.rglob("*.csv")), 1):
        d = pd.read_csv(p)
        required = ["timestamp","sample_idx"]+COLS
        if not set(required).issubset(d.columns) or len(d)<2:
            raise ValueError(f"Invalid schema or empty session: {p}")
        if not np.isfinite(d[required].to_numpy(dtype=float)).all():
            raise ValueError(f"Nonfinite value: {p}")
        if d.sample_idx.tolist() != list(range(1,len(d)+1)):
            raise ValueError(f"Invalid sample_idx: {p}")
        dt = np.diff(d.timestamp.to_numpy(dtype=float))
        if not np.all(dt>0):
            raise ValueError(f"Invalid timestamps: {p}")
        part = p.stem.split("_")
        t = datetime.strptime(part[1]+part[2],"%Y%m%d%H%M%S")
        qcpath = p.with_suffix(".baseline_qc.json")
        qc = json.loads(qcpath.read_text(encoding="utf-8")) if qcpath.is_file() else {}
        h = digest(p)
        sessions.append(dict(id=f"S{i:02d}",path=p,d=d,t=t,hash=h,dt=dt,
            legend=f"S{i:02d} | {t:%d/%m %H:%M:%S}",
            qc=qc.get("status","QC_NOT_AVAILABLE"),
            hash_match=(qc["sha256"]==h if qc.get("sha256") else None),
            fw=qc.get("fw_build_id_from_start_event","")))
    if not sessions:
        raise ValueError("No CSV files found")
    return sessions


def line_style(i):
    colors=plt.get_cmap("tab20").colors
    order=list(range(0,20,2))+list(range(1,20,2))
    return colors[order[i%20]],STYLES[(i//5)%4]


def draw(ax, sessions, c, delta):
    handles=[]
    for s in sessions:
        color,ls=line_style(int(s["id"][1:])-1)
        d=s["d"]; y=d[c].to_numpy(dtype=float)
        if delta:
            y=y-y[0]
        line,=ax.plot(d.sample_idx,y,color=color,ls=ls if len(sessions)>1 else "-",
                      lw=1.45,label=s["legend"],alpha=.93)
        handles.append(line)
    ax.set_title(label(c),loc="left",weight="bold",pad=6)
    ax.set_ylabel(units(c,delta))
    mx=max(len(s["d"]) for s in sessions);ax.set_xlim(1,mx)
    if mx==60: ax.set_xticks([1,10,20,30,40,50,60])
    fmt=ScalarFormatter(useOffset=False);fmt.set_scientific(False);ax.yaxis.set_major_formatter(fmt)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.grid(alpha=.25,linewidth=.6);ax.margins(y=.1)
    if delta:ax.axhline(0,c="#999999",lw=.8,zorder=0)
    return handles


def grid(sessions,path,title,delta=False):
    n=len(sessions)
    fig,axs=plt.subplots(4,3,figsize=(15.5,12.6 if n>6 else 11.5),sharex=True)
    fig.text(.5,.975,title,ha="center",va="top",fontsize=19,weight="bold")
    fig.text(.5,.949,"Selisih tiap sesi terhadap sampel pertama" if delta else "Data mentah ADC dan kondisi lingkungan",ha="center",va="top",fontsize=11.5,color="#4b5563")
    for i,(ax,c) in enumerate(zip(axs.flat,COLS)):
        lines=draw(ax,sessions,c,delta)
        if i==0: handles=lines
    for ax in axs[-1]:ax.set_xlabel("Indeks sampel")
    fig.legend(handles=handles,loc="upper center",bbox_to_anchor=(.5,.924),
               ncol=min(n,4),fontsize=9.5,frameon=False,handlelength=2.5,columnspacing=1.5)
    fig.subplots_adjust(top=.805 if n>6 else .86,bottom=.075,left=.085,right=.976,hspace=.43,wspace=.34)
    fig.text(.5,.023,"Delta = X(n) - X(1) pada masing-masing sesi; bukan kalibrasi lintas alat." if delta else "Seluruh sampel ditampilkan tanpa filtering, interpolasi, atau normalisasi.",ha="center",fontsize=9,color="#4b5563")
    fig.savefig(path,dpi=200,facecolor="white");plt.close(fig)


def per_channel(sessions,c,path):
    fig,axs=plt.subplots(2,1,figsize=(12,9.4),sharex=True)
    fig.text(.5,.98,f"Perbandingan {label(c)} - seluruh sesi baseline",ha="center",va="top",fontsize=17,weight="bold")
    h=draw(axs[0],sessions,c,False);draw(axs[1],sessions,c,True)
    axs[0].set_title("Nilai mentah",loc="left",weight="bold")
    axs[1].set_title("Selisih terhadap sampel pertama (per sesi)",loc="left",weight="bold")
    axs[1].set_xlabel("Indeks sampel")
    fig.legend(handles=h,loc="upper center",bbox_to_anchor=(.5,.938),ncol=3,fontsize=9.4,frameon=False,handlelength=2.8,columnspacing=1.2)
    fig.subplots_adjust(top=.76,bottom=.085,left=.12,right=.97,hspace=.25)
    fig.savefig(path,dpi=200,facecolor="white");plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=Path("data/baseline"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();sessions=read_sessions(a.input)
    o=a.output;o.mkdir(parents=True,exist_ok=False)
    dirs=[o/x for x in ("01_per_file_raw","02_merge_semua","03_merge_per_tanggal","04_merge_per_sensor")]
    for d in dirs:d.mkdir()
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10.5,"axes.labelsize":10.5,
       "xtick.labelsize":9,"ytick.labelsize":9,"axes.spines.top":False,"axes.spines.right":False})
    groups=defaultdict(list);manifest=[];metrics=[]
    for s in sessions:
        d=s["d"];groups[s["t"].strftime("%Y%m%d")].append(s)
        f=f'{s["id"]}_{s["path"].stem}.png'
        grid([s],dirs[0]/f,f'Respons baseline {s["t"]:%d/%m/%Y %H:%M:%S}')
        manifest.append(dict(session_id=s["id"],source_csv=s["path"].relative_to(a.input).as_posix(),
            time_from_filename=s["t"].isoformat(),sha256=s["hash"],samples=len(d),
            structure="COMPLETE_60" if len(d)==60 else "NONSTANDARD_COUNT",missing_values=0,
            timestamp_interval_min_ms=float(s["dt"].min()),timestamp_interval_median_ms=float(np.median(s["dt"])),
            timestamp_interval_max_ms=float(s["dt"].max()),first_to_last_ms=int(d.timestamp.iloc[-1]-d.timestamp.iloc[0]),
            qc_status=s["qc"],qc_hash_matches=s["hash_match"],fw_build_id=s["fw"],plot=f"01_per_file_raw/{f}"))
        for c in COLS:
            y=d[c].to_numpy(dtype=float)
            metrics.append(dict(session_id=s["id"],channel=c,n=len(y),mean=np.mean(y),
                sample_std=np.std(y,ddof=1),min=np.min(y),max=np.max(y),first_sample=y[0],last_sample=y[-1],
                delta_last_first=y[-1]-y[0],first10_median=np.median(y[:10]),last10_median=np.median(y[-10:])))
        print(f'Plotted {s["id"]}: {s["path"].name}',flush=True)
    grid(sessions,dirs[1]/"MERGE_ALL_BASELINE_RAW.png","Perbandingan seluruh sesi baseline")
    grid(sessions,dirs[1]/"MERGE_ALL_BASELINE_DELTA.png","Perbandingan seluruh sesi baseline",True)
    for date,g in groups.items():
        grid(g,dirs[2]/f"MERGE_{date}_RAW.png",f"Perbandingan baseline {g[0]['t']:%d/%m/%Y}")
    for c in COLS:
        per_channel(sessions,c,dirs[3]/f"MERGE_{label(c).upper()}_RAW_DELTA.png")
    pd.DataFrame(manifest).to_csv(o/"manifest.csv",index=False)
    pd.DataFrame(metrics).to_csv(o/"baseline_summary_per_channel.csv",index=False)
    expected=len(sessions)+2+len(groups)+len(COLS)
    images=list(o.rglob("*.png"));assert len(images)==expected
    for f in images:
        with Image.open(f) as im:
            assert im.width>=2000 and im.height>=1600
            im.verify()
    for s in sessions:
        assert digest(s["path"])==s["hash"],f"Source modified: {s['path']}"
    summary=dict(csv_count=len(sessions),total_samples=sum(len(s["d"]) for s in sessions),
        complete_60_sessions=sum(len(s["d"])==60 for s in sessions),channels=COLS,
        day_counts={k:len(v) for k,v in groups.items()},plots=expected,
        individual=len(sessions),merged_all=2,merged_per_date=len(groups),merged_per_channel=len(COLS),
        all_png_verified=True,source_sha256_unchanged=True,
        qc_hash_mismatch=sum(s["hash_match"] is False for s in sessions),
        no_qc_hash=sum(s["hash_match"] is None for s in sessions),
        air_quality_and_device_identity_verified=False)
    (o/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    readme = f"""# Plot seluruh CSV baseline E-Nose

Input: {a.input.as_posix()} (rekursif). {len(sessions)} sesi, {summary['total_samples']} sampel, {len(COLS)} kanal pengukuran, {expected} PNG.

- 01_per_file_raw/: satu gambar 12 panel per CSV.
- 02_merge_semua/: overlay raw dan delta seluruh sesi.
- 03_merge_per_tanggal/: overlay raw per tanggal.
- 04_merge_per_sensor/: overlay raw dan delta per kanal.
- manifest.csv: sumber, checksum SHA-256, struktur, timing, status QC dan ID sesi.
- baseline_summary_per_channel.csv: statistik deskriptif per sesi dan kanal.
- summary.json: hasil pemeriksaan sumber dan output.

Indeks sampel sebagai sumbu X; delta = X(n) - X(1) pada masing-masing sesi. Tanpa smoothing, imputasi, interpolasi atau modifikasi CSV. Skala Y pada gambar individual mengikuti kisaran kanal masing-masing; sumbu Y overlay sama untuk tiap kanal. Tanggal dan jam berasal dari nama file. Identitas perangkat dan kualitas udara tidak terverifikasi: jangan menyimpulkan kalibrasi lintas alat hanya dari plot. Catatan QC sumber tidak diubah.

Reproduksi: python scripts/plot_baseline_all.py --input {a.input.as_posix()} --output <folder_baru>.
"""
    (o/"README.md").write_text(readme,encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)


if __name__=="__main__":
    main()
