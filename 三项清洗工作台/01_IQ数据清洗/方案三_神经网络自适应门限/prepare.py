"""提取 400 份既有 MAT 的无标签统计量。每份一个缓存，读取标签只用于监督与冻结后的计分。"""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
from concurrent.futures import ProcessPoolExecutor
from signal_core import BASE,OLD,features,sha,source_iq,NAMES,table,np,hashlib,csv
import time

CACHE=BASE/"特征缓存"
def worker(item):
    i,src=item
    path=OLD/src
    out=CACHE/f"{i:04}.npz"
    digest=hashlib.sha256((BASE/"signal_core.py").read_bytes()).hexdigest()
    st=path.stat()
    if out.exists():
        with np.load(out) as a:
            if str(a["src"])==src and int(a["mtime"])==st.st_mtime_ns and str(a["algorithm"])==digest:
                return
    blocks,fs=source_iq(path)
    v,s=features(blocks,fs)
    ids=np.array([sha(x) for x in blocks])
    assert len(ids)==32
    np.savez(out,src=src,context=v,score=s,hashes=ids,fs=fs,n=blocks.shape[1],algorithm=digest,mtime=st.st_mtime_ns)

def manifest():
    with (OLD/"清洗逐块记录.csv").open(encoding="utf-8-sig") as f:
        # 此时只取来源、主种子与划分，沿用方案一训练集、验证集和测试集。
        rows={}
        for r in csv.DictReader(f):
            src=r['源文件']
            seed=int(r['主种子'])
            split='train' if seed%100<14 else ('validation' if seed%100<17 else 'test')
            assert r['集合']==split
            rows[src]=(seed,split)
    assert len(rows)==400 and len({s for s,k in rows.values()})==100
    return [(i,src,seed,split) for i,(src,(seed,split)) in enumerate(rows.items())]

if __name__=="__main__":
    CACHE.mkdir(exist_ok=True)
    jobs=manifest()
    start=time.monotonic()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for i,_ in enumerate(pool.map(worker,[(i,s) for i,s,_,_ in jobs]),1):
            if i%20==0: print(i,"/ 400",round(time.monotonic()-start,1),"s",flush=True)
    known=set()
    summary=[]
    for i,src,seed,split in jobs:
        with np.load(CACHE/f"{i:04}.npz") as a:
            ids=a["hashes"].tolist()
            assert len(ids)==len(set(ids))==32 and not known.intersection(ids)
            known.update(ids)
            summary.append({"文件":src,"主种子":seed,"划分":split,"块数":len(ids),"块长":int(a["n"]),"采样率":float(a["fs"])})
    table(BASE/"输入划分.csv",summary)
    print("唯一块",len(known))

