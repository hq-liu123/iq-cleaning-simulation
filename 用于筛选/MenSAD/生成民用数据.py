"""生成 MenSAD 民用合成波形子集。保存带内 SNR、损伤真值和划分。"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import fft
from scipy.ndimage import gaussian_filter1d
from scipy.io import loadmat, savemat

SEED = 184261208
SNRS = (-15,-10,-5,0)
# 每一档的记录数。普通与测试族也均等覆盖四档。
COUNTS = {"starlink":10, "entel_fm":20, "ordinary_fm":20, "ordinary_digital":20,
          "ordinary_noise":10, "ordinary_tone":10, "ordinary_ofdm":10, "ordinary_hard":5,
          "unseen_ordinary_lora":8,"unseen_ordinary_ble":8,"unseen_ordinary_adsb":8}
PHASE_DENSITY = -80
DURATION = .020

def gaussian_iq(r,n):
    return (r.standard_normal(n,dtype=np.float32)+1j*r.standard_normal(n,dtype=np.float32))/np.sqrt(np.float32(2))

def ofdm(r,n,size,cp,active,pilot):
    ns = (n+size+cp-1)//(size+cp)
    bins = np.r_[np.arange(-active//2,0),np.arange(1,active//2+1)] % size
    grid = np.zeros((ns,size),np.complex64)
    symbols = (2*r.integers(0,2,(ns,active),dtype=np.int8)-1) + 1j*(2*r.integers(0,2,(ns,active),dtype=np.int8)-1)
    pilot_idx = np.linspace(0,active-1,pilot,dtype=int)
    symbols[:,pilot_idx] = 1
    grid[:,bins] = symbols
    td = fft.ifft(grid,axis=1)
    return np.concatenate((td[:,-cp:],td),axis=1).reshape(-1)[:n]

def make(fam,r,k):
    p={}
    if fam in ("starlink","ordinary_ofdm"):
        sat = fam=="starlink"
        cp_fraction = ([.07,.125,.25] if sat else [.125,.15,.1875])[k%3]
        size = (800 if k%3==0 else 1024) if sat else 160
        scs = float(r.choice([156250,234375,312500])) if sat and k%3 else (234375. if sat else 312500.)
        fs = int(size*scs)
        active = 2*int(r.integers(int(np.ceil(100e6/scs/2)) if sat else 32,
                                 min(size//2-1,int(255e6/scs/2)) if sat else 73))
        cp = round(cp_fraction*size)
        pilots = max(1,round(r.uniform(.03,.13)*active))
        fc = r.uniform(*((10.7e9,12.7e9) if k%2==0 else (17.8e9,20.2e9))) if sat else r.uniform(*((2.4e9,2.4835e9) if k%2==0 else (5.15e9,5.85e9)))
        bw=active*scs
        p.update(model="parameterized satellite OFDM" if sat else "WiFi-like OFDM",n_fft=size,
                 scs_hz=scs,n_active=active,cp_samples=cp,cp_ratio=cp/size,pilot_ratio=pilots/active,pilot_count=pilots)
        x=ofdm(r,round(fs*DURATION)+96,size,cp,active,pilots)
    elif fam in ("entel_fm","ordinary_fm"):
        fs=500000
        fc=r.uniform(156e6,163e6) if fam=="entel_fm" else r.uniform(*((88e6,108e6) if k%2==0 else (156e6,174e6)))
        if fam=="entel_fm":
            tone,dev=r.uniform(2100,3000),r.uniform(4000,5000)
        else:
            tone,dev=(r.uniform(3500,15000),r.uniform(30000,75000)) if k%2==0 else (r.uniform(2000,4000),r.uniform(4500,7000))
        bw=2*(tone+dev)
        p.update(model="analog FM laboratory profile",mod_hz=tone,dev_hz=dev,bw_basis="Carson estimate")
        t=np.arange(round(fs*DURATION)+96)/fs
        x=np.exp(1j*(dev/tone)*np.sin(2*np.pi*tone*t+r.uniform(-np.pi,np.pi)))
    elif fam in ("ordinary_digital","ordinary_hard","unseen_ordinary_ble"):
        hard = fam=="ordinary_hard"
        ble = fam=="unseen_ordinary_ble"
        if hard:
            fs=256000000
            baud=r.uniform(101e6,120e6)
            fc=r.uniform(10.7e9,12.7e9)
            # 带宽由下方实际离散符号数与总时长确定。
            n=round(fs*DURATION)+96
            # 单载波宽带 QPSK 基带，傅里叶插值限定带宽。
            ns=int(np.ceil(n*baud/fs))
            s=(2*r.integers(0,2,ns,dtype=np.int8)-1)+1j*(2*r.integers(0,2,ns,dtype=np.int8)-1)
            from scipy.signal import resample
            x=resample(s.astype(np.complex64),n)
            baud=ns*fs/n
            bw=baud
            p.update(model="single-carrier bandlimited QPSK",symbol_rate_bd=baud,shaping="Fourier interpolation, rectangular spectrum")
        else:
            baud=1e6 if ble else 270833.3333333333
            fs=8000000 if ble else 2166667
            bw=1.5e6 if ble else r.uniform(220000,300000)
            fc=r.uniform(2408e6,2472e6) if ble else r.uniform(*((890e6,960e6) if k%2==0 else (1710e6,1880e6)))
            n=round(fs*DURATION)+96
            idx=(np.arange(n)*baud/fs).astype(int)
            symbols=2*r.integers(0,2,idx[-1]+1,dtype=np.int8)-1
            dev=baud*(.25 if not ble else r.uniform(.23,.26))
            bt=.5 if ble else .3
            filt=gaussian_filter1d(symbols[idx].astype(float),np.sqrt(np.log(2))*fs/(2*np.pi*bt*baud))
            offsets=dev*filt
            p.update(model="BLE-like GFSK" if ble else "GSM-like GMSK",symbol_rate_bd=baud,dev_hz=dev,bt=bt)
            if ble:
                hop=np.array([-1,0,1,0,-1,0,1])*2e6
                dwell=round(fs*.004)
                offsets=offsets+hop[(np.arange(n)//dwell)%hop.size]
                p.update(channel_offsets_hz=hop.tolist(),dwell_s=dwell/fs,channel_bw_hz=bw)
            x=np.exp(2j*np.pi*np.cumsum(offsets)/fs)
    elif fam=="unseen_ordinary_lora":
        fs=2000000; fc=r.uniform(433.05e6,434.79e6); bw=float(r.choice([125e3,250e3,500e3]))
        sf=int(r.choice([7,8,9])); symbols=2**sf; samples=round(fs*symbols/bw)
        t=np.arange(round(fs*DURATION)+96); shift=r.integers(0,symbols,t[-1]//samples+1)
        freq=bw*((t%samples/samples+shift[t//samples]/symbols)%1-.5)
        x=np.exp(2j*np.pi*np.cumsum(freq)/fs); p.update(model="LoRa-like cyclic chirp symbols",spreading_factor=sf)
    elif fam=="unseen_ordinary_adsb":
        fs=8000000;fc=1090e6;bw=2e6;n=round(fs*DURATION)+96
        x=np.zeros(n,np.complex64)
        # 合成 1090ES 物理层脉冲包络，载荷随机，不对应航班。
        start=int(r.integers(0,800)); bursts=0
        while start+960<n:
            for pos in [0,8,28,36]:
                x[start+pos:start+pos+4]=1
            bits=r.integers(0,2,112)
            for j,b in enumerate(bits):
                pos=start+64+8*j+4*int(1-b)
                x[pos:pos+4]=1
            bursts+=1; start+=int(r.integers(12000,30000))
        p.update(model="1090ES-like PPM envelope; synthetic bits",burst_count=bursts)
    else:
        fs=500000;fc=r.uniform(88e6,108e6);n=round(fs*DURATION)+96
        if fam=="ordinary_noise":
            bw=fs;x=None;p["model"]="complex Gaussian receiver noise"
        else:
            bw=r.uniform(3000,18000)
            tones=r.uniform(-.45*bw,.45*bw,1+k%5)
            t=np.arange(n)/fs
            x=sum(np.exp(2j*np.pi*f*t+1j*r.uniform(0,2*np.pi)) for f in tones)
            p.update(model="CW or multitone",tone_offsets_hz=tones.tolist())
    p["bw_hz"]=float(bw)
    return fs,fc,p,x

def segment(fam,r,k,snr):
    fs,fc,p,base=make(fam,r,k)
    n=round(fs*DURATION)
    target=r.uniform(-20,0)
    p.update(level_dbfs_rms=target,bandwidth_definition=p.get("bw_basis","generation channel bandwidth"))
    if base is None:
        mix=gaussian_iq(r,n)
        p.update(measured_snr_db=None,snr_applicable=False,noise_location="receiver output")
    else:
        base=np.asarray(base,np.complex64)
        ppm=r.uniform(-5,5); cfo=r.uniform(-10,10)*fc/1e6
        gain=r.uniform(-.5,.5); phase=r.uniform(-3,3)
        t=np.arange(n,dtype=float)
        pos=40+t*(1+ppm*1e-6)
        j=pos.astype(np.int64); frac=(pos-j).astype(np.float32)
        x=base[j]*(1-frac)+base[j+1]*frac
        # Wiener 相位随机游走，按 L(f)=D/(2*(2*pi*f)^2) 的近似指定扩散率。
        diffusion=2*(2*np.pi*10000)**2*10**(PHASE_DENSITY/10)
        theta=np.cumsum(r.normal(0,np.sqrt(diffusion/fs),n))+2*np.pi*cfo*t/fs+r.uniform(-np.pi,np.pi)
        x*=np.exp(1j*theta).astype(np.complex64)
        del base,j,frac,pos,theta,t
        x=(10**(gain/20)*x.real+1j*np.exp(1j*np.deg2rad(phase))*x.imag).astype(np.complex64)
        freq=fft.fftfreq(n,1/fs)
        mask=abs(freq-cfo)<=p["bw_hz"]/2
        if fam=="unseen_ordinary_ble":
            mask=np.zeros(n,bool)
            for offset in set(p["channel_offsets_hz"]):
                mask |= abs(freq-cfo-offset)<=p["channel_bw_hz"]/2
        spectrum=fft.fft(x)
        ps=float(np.vdot(spectrum[mask],spectrum[mask]).real)
        noise_freq=np.zeros(n,np.complex64);noise_freq[mask]=gaussian_iq(r,int(mask.sum()))
        pn=float(np.vdot(noise_freq,noise_freq).real)
        noise_freq*=np.sqrt(ps/(pn*10**(snr/10)))
        actual=10*np.log10(ps/float(np.vdot(noise_freq,noise_freq).real))
        assert abs(actual-snr)<.01
        mix=x+fft.ifft(noise_freq)
        p.update(measured_snr_db=float(actual),snr_applicable=True,cfo_hz=float(cfo),cfo_ppm=cfo/fc*1e6,
                 phase_noise_dbc_hz=PHASE_DENSITY,phase_noise_offset_hz=10000,iq_gain_imb_db=gain,
                 iq_phase_imb_deg=phase,timing_offset_ppm=ppm,noise_location="in-band after signal impairments")
    mix*=10**(target/20)/np.sqrt(np.mean(abs(mix)**2,dtype=np.float64))
    return fs,float(fc),p,mix.astype(np.complex64)

def write_mat(path,x,fs,fc):
    savemat(path,dict(iq=x[:,None],fs_hz=fs,fc_hz=fc))
    # 固定 MAT 描述区，避免 SciPy 写入当前时间。
    with path.open("r+b") as f:
        f.write(b"MATLAB 5.0 MAT-file, MenSAD synthetic civilian IQ".ljust(116,b" "))

def split_for(fam,key,count):
    if fam.startswith("unseen_"):
        return "test"
    seed,i,a,k=key
    order=np.random.default_rng(np.random.SeedSequence([seed,i,a,74293])).permutation(count)
    pos=int(order[k])
    hold=max(1,round(count*.15))
    return "test" if pos<hold else ("validation" if pos<2*hold else "train")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"数据")
    parser.add_argument("--seed",type=int,default=SEED)
    args=parser.parse_args()
    root=args.out
    root.mkdir(parents=True,exist_ok=False)
    manifests={"开发与测试":[],"仅开集测试":[]}
    for i,(fam,count) in enumerate(COUNTS.items()):
        unseen=fam.startswith("unseen_")
        group="仅开集测试" if unseen else "开发与测试"
        label="high_value" if fam in ("starlink","entel_fm") else ("noise" if fam=="ordinary_noise" else "ordinary")
        folder=root/group/fam/label
        folder.mkdir(parents=True)
        for a,snr in enumerate(SNRS):
            for k in range(count):
                key=[args.seed,i,a,k]
                fs,fc,p,x=segment(fam,np.random.default_rng(np.random.SeedSequence(key)),k,snr)
                rel=Path(fam)/label/f"{a*count+k+1:04d}.mat"
                dest=root/group/rel
                write_mat(dest,x,fs,fc)
                m=loadmat(dest)
                assert m["iq"].dtype==np.complex64 and np.array_equal(m["iq"][:,0],x)
                assert m["fs_hz"].item()==fs and m["fc_hz"].item()==fc
                assert len(x)==round(fs*DURATION) and np.isfinite(x).all()
                split=split_for(fam,key,count)
                manifests[group].append(dict(file=rel.as_posix(),family=fam,label=label,fc_hz=fc,fs_hz=fs,
                    snr_db=snr,duration_s=DURATION,params=p,split=split,seed_key=key))
        print(fam,count*4,flush=True)
    for group,records in manifests.items():
        manifest=dict(schema="memsad-dataset-v1",generator="civilian-physical-layer-sim 1.0",seed=args.seed,
                 impairments=dict(cfo_ppm=[-10,10],phase_noise_dbc_hz=PHASE_DENSITY,iq_gain_imb_db=.5,
                                  iq_phase_imb_deg=3,timing_offset_ppm=[-5,5]),records=records)
        (root/group/"dataset.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf8")
if __name__=="__main__":
    main()
