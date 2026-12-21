"""已知与新增批次共用推理过程，先完成并冻结预测，再用 04 评分。也可直接传入任意合规 MAT。"""
from refine import *
import time,datetime,argparse
from scipy.io import savemat
def run(bundle,net,src,out,key,fs=None,block=None):
    x,fs=source_iq(src,fs,block)
    n=x.shape[1]
    s,t0,t,ok=scoreblocks(bundle,net,x,fs)
    assert np.isfinite(t).all()
    keep=s>t
    target=out/'保留块'
    target.mkdir(parents=True,exist_ok=True)
    rows=[]
    for i,b in enumerate(x):
        name=''
        if keep[i]:
            path=target/f'block_{i+1:05d}.mat'
            savemat(path,dict(iq=b[:,None],fs=fs,block=i+1,start=i*n,stop=(i+1)*n,blockSamples=n))
            name=path.relative_to(out).as_posix()
        rows.append(dict(编号=key,块号=i+1,起点=i*n,终点不含=(i+1)*n,起始毫秒=i*n*1000/fs,结束毫秒=(i+1)*n*1000/fs,
            循环谱对数得分=float(s[i]),动态门限=float(t[i]),余量=float(s[i]-t[i]),判决='保留' if keep[i] else '剔除',
            均方功率=float(np.mean(np.abs(b)**2)),IQ摘要=sha(b),输出文件=name,原门限=float(t0[i]),原判决=int(s[i]>t0[i]),增强启用=int(ok)))
    table(out/'判决.csv',rows)
    save_json(out/'摘要.json',dict(来源=str(src),块数=len(x),保留=int(keep.sum()),剔除=int((~keep).sum()),增强启用=ok,每块点数=n,采样率=fs))
    return rows
def group(bundle,net,idx):
    dest=OUT/'原批复测' if not idx else OUT/f'新批盲测/批次{idx}'
    srcroot=dest if idx else BASE/'第三轮仿真实验'
    lg=dest/'日志'
    for p in (lg,dest/'统计'):p.mkdir(parents=True,exist_ok=True)
    inputs=readj(srcroot/'日志/输入清单.json')
    if idx:
        cfg=readj(lg/'实验配置.json')
        assert cfg['校准SHA256']==digest(MD/'增强校准.npz')
    assert len(inputs)==40
    start=time.monotonic()
    rows=[]
    for m in inputs:
        src=srcroot/m['src']
        key=m['id']
        assert digest(src)==m['hash']
        rec=run(bundle,net,src,dest/'清洗结果'/key,key)
        assert len(rec)==25 and all(r['增强启用'] for r in rec)
        rows+=rec
        if len(rows)%250==0:print('批次',idx,'完成',len(rows),'耗时',round(time.monotonic()-start,1),flush=True)
    pred=lg/'读标签前判决.csv'
    table(pred,rows)
    save_json(lg/'预测完成.json',dict(基础权重=digest(BASE/'模型/方案三.pt'),增强权重=digest(MD/'增强校准.npz'),预测摘要=digest(pred),
        输入清单摘要=digest(srcroot/'日志/输入清单.json'),数量=len(rows),清洗用时秒=round(time.monotonic()-start,2)))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mat',nargs='?');p.add_argument('--fs',type=float);p.add_argument('--block',type=int)
    p.add_argument('--batch',type=int,nargs='+',choices=range(4))
    arg=p.parse_args()
    freeze=readj(MD/'冻结记录.json')
    assert freeze['推理文件']==digest(OUT/'代码/refine.py')
    bundle,net=load_v2()
    if arg.batch:
        for idx in arg.batch:group(bundle,net,idx)
    else:
        f=arg.mat
        if not f:
            import tkinter as tk
            from tkinter import filedialog
            ins=tk.Tk();ins.withdraw()
            f=filedialog.askopenfilename(title='选择待清洗的 IQ MAT 文件',filetypes=[('MAT','*.mat')]);ins.destroy()
            if not f:sys.exit(0)
        f=Path(f).resolve()
        target=OUT/'新数据输出'/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+f.stem[:42])
        rows=run(bundle,net,f,target,'USER',arg.fs,arg.block)
        print('使用增强校准' if rows[0]['增强启用'] else '采样率与块长未在校准范围内，使用原方案三',flush=True)
        print('共',len(rows),'块，保留',sum(d['判决']=='保留' for d in rows),'块。',target)
        if not arg.mat: os.startfile(target)
