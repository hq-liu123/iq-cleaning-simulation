"""V4.2 固定后的独立组合测试，未读取其他测试集。预测端只能看到输入资料。"""
import random,csv
from pathlib import Path
from 对照验证 import ROOT,TEST,versions,obj,save,dump,sha
PLAN=[('表格参数','csv'),('中英标签表','tsv'),('采样单位','txt'),('分段与总量','jsonl'),('干扰项','txt'),
      ('预测来源','txt'),('人工复核','jsonl'),('不确定表述','txt'),('跨句更正','jsonl'),('自由交接','txt')]
def sample(group,r,i):
    pick=r.choice
    f='shift_'+format(r.getrandbits(80),'020x')+'.mat'
    fs=r.randint(48,900);peak=r.randint(10,fs-10);dur=r.randint(50,720);sn=r.randint(-20,12)
    device='M'+str(r.randint(200,3000))
    n=r.randint(8,350);b=r.randint(1,n);w=pick([384,512,720,1440,4096]);dt=pick([3.5,8,16,20,25])
    y,pred=r.sample(['普通信号','高价值信号','纯噪声'],2)
    gold={'IQ文件':f}
    rate={'采样率Hz':fs*1000}; nb={'块数':n}; size={'块长(点)':w};time={'时长ms':dur}
    human={'标注':y};model={'预测标签':pred};snr={'信噪比dB':sn}
    machine=pick(['机器','算法','分类器','识别系统','模型','电脑','软件','检测器','网络'])
    verdict=pick(['判为','给出的结论是','输出为','判断结果是','给的类别为','认为是','认定为','识别为'])
    judge=pick(['人工','操作员','复核人员','标注员','审核员'])
    result=machine+verdict+pred
    comment=pick(['请保留源文件','当天移交','已另存一份','明天取回','备份完成','交接完毕','单位见原表','场地已归还'])
    def record(*facts):
        parts=[]
        for text,sub in facts:
            assert not set(gold)&set(sub)
            gold.update(sub);parts.append(text)
        if r.random()<.65:parts.append(comment)
        r.shuffle(parts)
        sep=pick(['。','，','；',', ','、'])
        if PLAN[group][1]=='txt':
            return sep.join([pick([f,'原始文件 '+f,'文件名='+f])]+parts)+'。',gold
        return {pick(['file','源文件','iq_file']):f,pick(['note','采集说明','备注','description']):sep.join(parts)},gold
    if group==0:
        return {'源文件':f,'总块数':n,'每块点数':w,'总点数':n*w,'采样率(kHz)':fs,'备注':comment},gold|rate|size|nb|{'总点数':n*w}
    if group==1:
        return {'filename':f,'frame_id':b,'label':y,'predicted_label':pred,'采样率Hz':fs*1000,'时长(ms)':dur,'备注':comment},gold|rate|time|model|human|{'帧号':b}
    if group==2:
        return record((pick([f'每秒钟收集{fs}千个数据点',f'取样每秒{fs*1000:,}次',f'每秒获取{fs*1000}个复数点',f'Fs {fs/1000:g} MS/s',f'采集速率为每秒{fs}千次']),rate),(f'带宽{peak/1000:g} MHz',{'带宽Hz':peak*1000}),(f'实测信噪比 {sn} dB',{'实测信噪比dB':sn}))
    if group==3:
        return record((pick([f'文件划为{n}个子段',f'切分为{n}块',f'总块数为{n}',f'共计{n}段数据',f'全部帧数{n}']),nb),(f'每块 {w}个采样点',size),(f'总采样点数为{n*w}',{'总点数':n*w}),(f'第{b}块',{'块号':b}))
    if group==4:
        return record((f'每帧时长{dt*1000:g}微秒',{'每块时长ms':dt}),(f'共 {n} 帧',nb),(pick([f'重传帧数为{b}',f'每秒传输{b}次',f'复制耗时{dur}ms',f'每秒抓取{b}个数据包',f'刷新率{fs} Hz']),{}),(f'时长 {dt*n:g}毫秒',{'时长ms':dt*n}))
    if group==5:
        return record((result,model),(f'真实标签为{y}',human),(f'SNR为 {sn}dB',snr),(f'帧号是{b}',{'帧号':b}))
    if group==6:
        return record((f'{judge}'+pick(['确认是','复核后判为','认定为','标注为'])+y,human),(result,model),(f'采样率为 {fs} kHz',rate))
    if group==7:
        guess=pick(['听起来有点像','初步认为是','怀疑属于','看着像','不排除是','大概率是','据说是'])+y
        return record((guess+pick(['，','但是','不过','，另有'])+result,model),(f'第 {b} 帧',{'帧号':b}),(f'记录时长 {dur} ms',time))
    if group==8:
        return record((pick([f'采样率由{fs+30}kHz改成{fs}kHz',f'采样率 {2*fs}kHz，更正为{fs*1000} Hz',f'原先采样频率{fs*3} kHz，现在采样频率为 {fs} kHz']),rate),(f'设备编号 {device}',{'设备':device}),(f'信噪比 {sn} dB',snr))
    return record((pick([f'每秒取样{fs*1000}次',f'采样每秒{fs}千次',f'取样速度为{fs} kHz',f'采样速率为 {fs*1000} Hz',f'采样每秒{fs/10:g}万次']),rate),(pick([f'这段共{n}帧',f'总共{n}个块',f'分成{n}段',f'共含{n}个小段',f'块数={n}']),nb),(f'算法判断结果是{pred}',model),(f'设备为 {device}',{'设备':device}))
def main():
    hashes=versions();assert hashes==obj(ROOT/'日志/最终版本.json')
    info=[];ids=set()
    for i,(title,ext) in enumerate(PLAN):
        seed=19372373+831*i
        rng=random.Random(seed);id_=f'Z{i+1:02}'
        p=TEST/'输入'/f'{id_}.{ext}';ref=TEST/'参考'/f'{id_}.jsonl'
        for d in [p.parent,ref.parent]:d.mkdir(exist_ok=True)
        with p.open('w',encoding='utf8',newline='') as txt,ref.open('w',encoding='utf8') as gold:
            for k in range(5000):
                row,expect=sample(i,rng,k)
                assert expect['IQ文件'] not in ids
                ids.add(expect['IQ文件'])
                if ext in ('csv','tsv'):
                    if k==0:
                        wr=csv.DictWriter(txt,fieldnames=list(row),delimiter=',' if ext=='csv' else '\t')
                        wr.writeheader()
                    wr.writerow(row);num=k+2
                if ext=='txt':txt.write(row+'\n\n');num=k*2+1
                if ext=='jsonl':txt.write(dump(row)+'\n');num=k+1
                gold.write(dump(dict(来源=p.name,位置=f'行 {num}',答案=expect))+'\n')
        info.append(dict(编号=id_,场景=title,文件=p.name,种子=seed,条数=5000,输入摘要=sha(p),参考摘要=sha(ref)))
    save(TEST/'最后测试清单.json',dict(测试=info,代码=hashes,生成脚本=sha(Path(__file__))))
if __name__=='__main__':main()