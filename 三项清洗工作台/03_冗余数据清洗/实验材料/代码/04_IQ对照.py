"""检测时只提供 IQ、采样率。预测写盘后再根据生成记录评分。"""
from 基础 import *
from 相似去重 import detect,LIMITS
from 精确去重 import readblocks
from collections import Counter,defaultdict
from scipy.io import loadmat
import numpy as np
def records(base,main,details):
    return [dict(行=i,精确保留行=int(b),增强保留行=int(c),相关值=details.get(i,('','',''))[0],偏移=details.get(i,('','',''))[1],细节相关=details.get(i,('','',''))[2]) for i,(b,c) in enumerate(zip(base,main))]
def predict():
    files=[CODE/k for k in ['精确去重.py','相似去重.py','04_IQ对照.py']]
    save(LOG/'冻结去重.json',dict(参数=LIMITS,代码={p.name:sha(p) for p in files}))
    for j in (1,2,3):
        start=time.perf_counter()
        root=DATA/f'IQ批次{j}'
        rate=np.load(root/'采样率.npy',allow_pickle=False)
        x=np.load(root/'IQ.npy',mmap_mode='r',allow_pickle=False)
        assert x.shape==(20000,1024)
        rr=records(*detect(rate,x.__getitem__))
        sheet(RES/f'IQ批次{j}判决.csv',rr)
        print('批次',j,'耗时',round(time.perf_counter()-start,2),flush=True)
def metrics(q,k,v,c):
    tp=c['tp'];fp=c['fp'];tn=c['tn'];fn=c['fn'];n=tp+fp+tn+fn
    return dict(分组=q,项目=k,方法=v,总块数=n,重复块=tp+fn,应保留=tn+fp,正确去重=tp,正确保留=tn,误删=fp,漏删=fn,保留数=tn+fn,判决准确率=rate(tp+tn,n),重复检出率=rate(tp,tp+fn),去重精确率=rate(tp,tp+fp),误删率=rate(fp,fp+tn),F1=rate(2*tp,2*tp+fp+fn),误配到其他来源=c['误配'],对应准确率=rate(tn+tp-c['错配重复'],n))
def score():
    c=defaultdict(Counter);wrong=[];cases={};index=[]
    for item in load(DATA/'IQ生成记录.json'):
        j=item['批次']
        root=DATA/f'IQ批次{j}';path=RES/f'IQ批次{j}判决.csv'
        for k,f in [('输入','IQ.npy'),('采样率','采样率.npy'),('真值','参考.csv')]:assert item[k]==sha(root/f)
        refs=read(root/'参考.csv');pred=read(path)
        assert len(pred)==len(refs)==20000 and sum(int(a['真重复']) for a in refs)==8000
        for i,(x,y) in enumerate(zip(pred,refs,strict=True)):
            assert int(x['行'])==i==int(y['行'])
            exp=int(y['应保留行']);isdup=exp!=i
            for m,v in [('精确保留行','原精确'),('增强保留行','增强')]:
                hit=int(x[m]);yes=hit!=i
                assert 0<=hit<=i and int(pred[hit][m])==hit
                move='tp' if yes and isdup else 'fp' if yes else 'fn' if isdup else 'tn'
                cross=yes and hit!=exp
                groups=[('总体','全体'),('批次',str(j)),('来源',y['来源']),('场景',y['组'])]
                if y['组']=='相同副本' or not isdup:groups.append(('仅原样副本和非重复','基础检查'))
                for q,k in groups:
                    cc=c[q,k,v];cc[move]+=1;cc['误配']+=int(cross);cc['错配重复']+=int(cross and isdup)
                if v=='增强':
                    state='误删' if move=='fp' else '漏删' if move=='fn' else '误配' if cross else '正确去重' if yes else '正确保留'
                    detail=dict(批次=j,行=i,场景=y['组'],来源=y['来源'],真值行=exp,判定行=hit,判定=state,相关值=x['相关值'],偏移=x['偏移'],附加信噪比dB=y['附加信噪比dB'])
                    if hit!=exp:wrong.append(detail)
                    if isdup or yes:cases.setdefault((y['组'],state),detail)
        index.append(dict(批次=j,判决摘要=sha(path)))
    tab=[metrics(q,k,v,t) for (q,k,v),t in c.items()]
    sheet(RES/'IQ分组.csv',tab)
    save(RES/'IQ汇总.json',tab)
    sheet(RES/'IQ错误.csv',wrong,list(next(iter(cases.values()))))
    save(RES/'IQ例子.json',list(cases.values()));save(LOG/'IQ核对.json',index)
    print(tab[:1],[q for q in tab if q['分组']=='总体' and q['方法']=='增强'],flush=True)
def project():
    # 使用原有的实际第四轮长块，未调整长度。另用历史通信_混合的 600 个含信号块核验。
    p=ROUND/'最终结果'
    inputfiles=read(p/'唯一块清单.csv')
    rows=records(*detect([float(q['采样率Hz']) for q in inputfiles],lambda i:readblocks(p/inputfiles[i]['MAT相对路径'])[0][0]))
    sheet(RES/'第四轮801复测.csv',[dict(**row,样本ID=r['样本ID'],对应样本=inputfiles[row['增强保留行']]['样本ID']) for r,row in zip(inputfiles,rows,strict=True)])
    samples=[];expected=[];bank={};sources=[]
    for j in range(1,4):
        f=PROJECT/f'第一轮数据清洗仿真实验/通信_混合_{j}.mat'
        arr,fs,_,_=readblocks(f)
        labels=loadmat(f,variable_names=['frame_labels'])['frame_labels'].ravel()
        for i in np.flatnonzero(labels>0):
            expected.append(bank.setdefault((fs,arr[i].tobytes()),len(samples)))
            sources.append(f'{f.name} 第{i+1}块')
            samples.append((fs,arr[i]))
    rr=records(*detect([a for a,b in samples],lambda i:samples[i][1]))
    assert len(rr)==600 and len(bank)==360 and len(rows)==801
    sheet(RES/'历史600复测.csv',[dict(**q,来源=sources[i],原样应保留行=expected[i],对应来源=sources[q['增强保留行']]) for i,q in enumerate(rr)])
    data=[dict(项目=k,输入=len(s),原样重复=sum(a['精确保留行']!=i for i,a in enumerate(s)),合并数=sum(a['增强保留行']!=i for i,a in enumerate(s)),保留=sum(a['增强保留行']==i for i,a in enumerate(s)),额外相似=sum(a['增强保留行']!=a['精确保留行'] for a in s)) for k,s in [('第四轮',rows),('历史通信',rr)]]
    print(data);save(RES/'项目复测.json',data)
if __name__=='__main__':
    if '--project' not in sys.argv:predict();score()
    project()
