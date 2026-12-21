"""固定版本后的五万条混合记录。按场景抽取源参数，原文和参考值分别落盘。"""
from 对照验证 import obj,save,TEST,ROOT,sha,versions,dump
from pathlib import Path
import random,csv
GROUPS=['采集登记','英文交接表','分段并说明点数','数量与时长混写','口述速率及单位','计数与采样干扰项','人机标签交接','未核实的判断','参数修订及冲突','交接长句']
def sample(index,r,seq):
    c=r.choice
    name='check_'+format(r.getrandbits(64),'016x')+'.mat'
    n=r.randint(48,980);no=r.randint(1,n);fs=r.randint(30,850);m=c([256,512,1000,1440,2048,3000,3600])
    a,b=r.sample(['高价值信号','普通信号','纯噪声'],2)
    rx=f'SD-{seq+10}';fc=r.randint(87,110)
    t=r.randint(50,600);snr=r.randint(-18,11)
    F={'IQ文件':name}; C={'块数':n};R={'采样率Hz':fs*1000};L={'块长(点)':m}
    P={'预测标签':b};Y={'标注':a};K={'帧号':no};D={'信噪比dB':snr};T={'时长ms':t}
    sep=c(['；','，','。',', ','、'])
    def join(*parts):
        v=list(parts)
        if r.random()<.5:v.append(c(['待周五交接','请保留原始录波','以人工记录为准','下周带上纸质单','处理耗时530毫秒','已另存副本']))
        r.shuffle(v)
        if index in (2,4,6,9):return sep.join([c([name,'文件名='+name,'记录了 '+name])]+v)+'。'
        return {c(['source_file','文件名','iq_file','输入']):name,c(['说明','备注','notes','description']):sep.join(v)}
    if index==0:
        return {'文件名':name,'帧数':n,'帧号':no,'块长':m,'采样率Hz':fs*1000,'标签':a,'备注':c(['请按原始标签归档','设备每秒刷新80次','待交接','与旧版分开存储'])},F|C|L|R|K|Y
    if index==1:
        return {'IQ_file':name,'frame_count':n,'frame_id':no,'sample_rate_hz':fs*1000,'duration_ms':t,'device_id':rx,'prediction':b},F|C|R|K|T|P|{'设备':rx}
    if index==2:
        return join(c([f'一共 {n} 段',f'切分成 {n} 个数据块',f'共含{n}个帧',f'分作 {n} 个子段',f'总段数为{n}']),c([f'每块 {m} 点',f'块长为 {m} 个采样点',f'每帧 {m} 个点']),f'数据共{m*n}个采样点'),F|C|L|{'总点数':m*n}
    if index==3:
        dt=c([2.5,4,5,7.5,15,24])
        return join(c([f'帧数共{n}',f'共计{n}个数据帧',f'总帧数 {n}']),c([f'帧长为 {dt} 毫秒',f'每块 {dt*1000:g} us',f'每帧时长 {dt} ms']),c([f'总时长 {dt*n:g}ms',f'录制时长 {dt*n/1000:g} 秒']),f'第{no}帧'),F|C|{'每块时长ms':dt,'时长ms':dt*n}|K
    if index==4:
        return join(c([f'每秒钟可以取样{fs*1000:,}次',f'一秒采样{fs/10:g}万次',f'采样频率 {fs/1000:g} MS/s',f'每秒记录了{fs}千个采样点',f'每秒捕获{fs*1000}个复数样点',f'取样率 {fs} kHz']),c([f'设定信噪比{snr} dB',f'标称信噪比为 {snr}dB']),f'记录时长 {t}毫秒'),F|R|T|{'设定信噪比dB':snr}
    if index==5:
        return join(c([f'传输帧数{no}',f'每秒发出 {no} 条',f'重传帧数 {no}',f'屏幕刷新率为{no} Hz',f'每秒读入{no}条日志']),f'分块数 {n}',c([f'Fs = {fs*1000}Hz',f'每秒取样 {fs} 千次']),f'带宽为{fs*500}Hz'),F|R|C|{'带宽Hz':fs*500}
    if index==6:
        return join(c([f'人工标签是{a}',f'经核实属于{a}',f'标签为{a}']),c([f'机器判定为{b}',f'算法认为是{b}',f'模型判为{b}',f'系统输出{b}',f'预测标签为{b}']),f'第{no}帧',c(['课上讨论普通信号','请把标签改成高价值信号','教材举例纯噪声'])),F|Y|P|K
    if index==7:
        return join(c([f'听着有几分像{a}',f'不排除是{a}',f'未核实，猜测为{a}',f'似乎是{a}',f'还没定性，也许是{a}',f'暂且视为{a}']),c([f'自动识别为{b}',f'机器分类为{b}',f'系统判定为{b}',f'初判为{b}']),f'采样率 {fs} kHz',f'信噪比 {snr} dB'),F|R|P|D
    if index==8:
        v=r.randrange(4)
        note=[f'采样率 {fs+4} kHz，改为 {fs} kHz',f'采样频率{fs+50}kHz，修正为{fs*1000} Hz',f'采样率为{fs} kHz，另一张单子记录采样率为{fs+1}kHz',f'采样率从{fs+20}kHz改为{fs}kHz'][v]
        return join(note,f'中心频率 {fc} MHz',f'人工标注为{a}'),F|Y|{'中心频率Hz':fc*1000000}|(R if v!=2 else {})
    return join(c([f'同事说可能为{a}但模型输出{b}',f'听上去像{a}，分类器判定为{b}',f'有些像{a}但系统识别为{b}',f'有点像{a}但电脑给出的分类是{b}',f'看起来像{a}，机器预测为{b}']),c([f'采样每秒{fs*1000}次',f'每秒抽样{fs}千次',f'每秒钟读入{fs*1000}个采样点',f'采样率 {fs}kHz']),f'帧数为{n}'),F|R|P|C
def main():
    code=versions()
    assert code==obj(ROOT/'日志/交付版本.json')
    runs=[];unique=set()
    for j,g in enumerate(GROUPS):
        seed=52108633+j*911;r=random.Random(seed)
        fid=f'H{j:02}';kind='csv' if j==0 else 'tsv' if j==1 else 'txt' if j in (2,4,6,9) else 'jsonl'
        p=TEST/'输入'/f'{fid}.{kind}';key=TEST/'参考'/f'{fid}.jsonl'
        for d in [p.parent,key.parent]:d.mkdir(exist_ok=True)
        with p.open('w',encoding='utf8',newline='') as f,key.open('w',encoding='utf8') as h:
            for i in range(5000):
                x,y=sample(j,r,i)
                assert y['IQ文件'] not in unique
                unique.add(y['IQ文件'])
                if kind in ['csv','tsv']:
                    if not i:
                        w=csv.DictWriter(f,fieldnames=list(x),delimiter='\t' if kind=='tsv' else ',');w.writeheader()
                    w.writerow(x);nr=i+2
                elif kind=='txt':f.write(x+'\n\n');nr=i*2+1
                else:f.write(dump(x)+'\n');nr=i+1
                h.write(dump(dict(来源=p.name,位置=f'行 {nr}',答案=y))+'\n')
        runs.append(dict(编号=fid,场景=g,种子=seed,文件=p.name,输入摘要=sha(p),参考摘要=sha(key)))
    save(TEST/'分批清单.json',dict(代码=code,生成脚本=sha(Path(__file__)),测试=runs))
if __name__=='__main__':main()
