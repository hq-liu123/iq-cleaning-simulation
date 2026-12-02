"""从已落盘的 IQ、判决和独立保留块重绘对照图。"""
import csv
from pathlib import Path
import numpy as np
from scipy.io import loadmat
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from 运行实验 import BASE, OUT, spectrum, WIN, OFFSETS, TILE, torch

torch.set_num_threads(1)
plt.rcParams.update({"font.family":"Microsoft YaHei","axes.unicode_minus":False,"font.size":10})
rows=list(csv.DictReader((OUT/"逐块判决.csv").open(encoding="utf-8-sig")))
folder=OUT/"图";folder.mkdir(exist_ok=True)
colors={"保留":"#22795D","复核":"#CE860E","剔除":"#C7CDD4"}
for fid in dict.fromkeys(r["file"] for r in rows):
    local=[r for r in rows if r["file"]==fid]
    m=loadmat(BASE/"输入数据"/(fid+".mat"))
    raw=m["iq"].ravel()
    fs=float(m["fs"].item())
    fig,axs=plt.subplots(4,1,figsize=(12,6.3),gridspec_kw={"height_ratios":[2.1,.7,2.1,1.1]},layout="constrained")
    fig.suptitle(f"{fid} · 原始时间轴上的清洗前后对照",fontsize=16)
    for ax in axs[:3]: ax.set_xlim(0,int(local[min(11,len(local)-1)]["stop"])*1000/fs)
    for r in local[:12]:
        start,stop=int(r["start"]),int(r["stop"])
        t=np.arange(start,stop)*1000/fs
        for ax,x in [(axs[0],raw[start:stop].real),(axs[2],loadmat(OUT/r["output"])["iq"].ravel().real if r["output"] else None)]:
            if x is None:
                ax.axvspan(start*1000/fs,stop*1000/fs,color=colors["剔除"])
            else:
                bins=np.linspace(0,len(x),81,dtype=int)
                ax.fill_between((bins+start)*1000/fs,np.r_[np.minimum.reduceat(x,bins[:-1]),x[-1]],np.r_[np.maximum.reduceat(x,bins[:-1]),x[-1]],step="post",color="#316DA0",linewidth=0)
        axs[1].axvspan(start*1000/fs,stop*1000/fs,color=colors[r["判决"]],ec="white")
        axs[1].text(t.mean(),.5,f'{r["block"]} {r["判决"]}',ha="center",va="center",fontsize=8)
    ylim=axs[0].get_ylim()
    axs[2].set_ylim(*ylim);axs[0].set_ylabel("输入 I");axs[2].set_ylabel("保留 I")
    axs[1].set(yticks=[],ylabel="判决");axs[2].set_xlabel("原始时间（ms）")
    for ax in axs[:2]:ax.tick_params(labelbottom=False)
    for i,r in enumerate(local):
        axs[3].axvspan(i+.5,i+1.5,color=colors[r["判决"]],linewidth=0)
    axs[3].set(xlim=(.5,len(local)+.5),yticks=[],xlabel="全记录原始块号",ylabel="全记录")
    axs[3].legend(handles=[Patch(color=v,label=k) for k,v in colors.items()],loc="upper right",ncol=3,fontsize=8)
    fig.savefig(folder/f"{fid}_清洗前后.png",dpi=150);plt.close(fig)
# 从测试组挑取同一文件的两类样本，使用统一频率和颜色刻度。
fid="F16"; m=loadmat(BASE/"输入数据"/(fid+".mat"))
fs=float(m["fs"].item());raw=m["iq"].ravel()
fig,axs=plt.subplots(2,1,figsize=(9.8,5.8),layout="constrained")
for truth,ax in enumerate(axs):
    r=next(r for r in rows if r["file"]==fid and int(r["truth"])==truth and r["split"]=="测试组")
    start=int(r["start"]);x=raw[start:start+TILE]
    amp=spectrum(x,fs)
    valid=np.abs(np.arange(WIN)-WIN//2)[None,:]+OFFSETS[:,None]/2 < WIN/2
    vals=np.ma.masked_where(~valid,10*np.log10(np.maximum(amp/amp[0].mean(),1e-12)))
    dx=fs/WIN/1000
    im=ax.imshow(vals,origin="lower",aspect="auto",extent=(-fs/2000-dx/2,fs/2000-dx/2,-.5,len(OFFSETS)-.5),vmin=-18,vmax=12,cmap="viridis",interpolation="nearest")
    ax.set_yticks(range(len(OFFSETS)),[f"{n*dx:g}" for n in OFFSETS]);ax.set_ylabel("α（kHz，离散行）")
    ax.set_title(f'F16 第 {r["block"]} 块 · '+("含信号" if truth else "纯噪声")+" · 首 1024 点")
axs[-1].set_xlabel("基带频率 f（kHz）")
fig.colorbar(im,ax=axs,label="相对本片段平均功率谱密度（dB）")
fig.savefig(folder/"两块循环谱对照.png",dpi=160);plt.close(fig)
