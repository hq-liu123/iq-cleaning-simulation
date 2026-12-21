"""生成 10 万条单独测试记录。在解析规则固定后按源参数造句，不从提取结果构建参考字段。"""
from 对照验证 import TEST,ROOT,save,sha,dump,obj,versions
import random,csv
from pathlib import Path
# 每类 5000 条。表格有独立列，自由文本用一个段落或备注字段表示一份文件。
GROUPS=[
('中文数量表','csv'),('英文数量表','tsv'),('物理单位表','csv'),('采集记录表','jsonl'),
('帧序与总量','txt'),('分块说明','jsonl'),('时长与点数','txt'),('计数干扰','jsonl'),
('每秒采样','txt'),('每秒次数与单位','jsonl'),('中文数词','txt'),('非采样速率','jsonl'),
('推测与判决','jsonl'),('核实与推测','txt'),('人工与模型','jsonl'),('空缺和口头备注','txt'),
('来源冲突','jsonl'),('明确变更','txt'),('口头交接压力','jsonl'),('长句压力','txt')]
N=5000
def generate(j,r,i):
    pick=r.choice
    f=f'unit_{r.getrandbits(64):016x}.mat'
    frames=r.randint(6,800); k=r.randint(1,frames)
    length=pick([256,384,720,1024,1440,2048,3600,4096,8192])
    fs=r.randint(25,490);snr=r.randint(-27,23);freq=r.randint(915,987)
    dt=pick([1.25,2.5,5,8.75,16,20,30]);dur=r.randint(10,300)
    lab,pred=r.sample(['高价值信号','普通信号','纯噪声'],2)
    F={'IQ文件':f};C={'块数':frames};K={'帧号':k};L={'块长(点)':length}
    R={'采样率Hz':fs*1000};DB={'信噪比dB':snr};T={'时长ms':dur}
    Y={'标注':lab};P={'预测标签':pred}; M={'每块时长ms':dt}
    sep=pick(['。','；','，',', ','、'])
    comment=pick(['交接值班员','本次只保留原始文件','明天拷贝到硬盘','本地已留备份','以人工标注为准','上传耗时 210 ms','文档已归档','原件另存','本周五交付'])
    def free(*parts):
        a=[f,*parts]
        if r.random()<.6:a.append(comment)
        r.shuffle(a)
        t=sep.join(a)+'。'
        return t if GROUPS[j][1]=='txt' else {pick(['备注','说明','采集说明','notes','description']):t}
    if j==0:
        return {'源文件':f,'总帧数':frames,'帧号':k,'每块点数':length,'人工标签':lab,'备注':comment},F|C|K|L|Y
    if j==1:
        return {'filename':f,'num_frames':frames,'frame_id':k,'samples_per_frame':length,'fs_hz':fs*1000,'prediction':pred},F|C|K|L|R|P
    if j==2:
        return {'file_name':f,'采样频率(kHz)':fs,'时长(ms)':dur,'fc_MHz':freq/10,'SNR_dB':snr},F|R|T|DB|{'中心频率Hz':freq*100000}
    if j==3:
        return {'输入':f,pick(['blocks','block_count','总块数','frameCount']):frames,pick(['fs','sample_rate_hz']):fs*1000,'label':lab,'predicted_label':pred,'备注':comment},F|C|R|Y|P
    if j==4:
        return free(pick([f'本文件总帧数是{frames}',f'帧总数 {frames}',f'总共 {frames} 个数据帧',f'帧数: {frames}',f'帧数为{frames}帧']),pick([f'帧号 {k}',f'帧序号为 {k}',f'第{k}帧']),f'标签为{lab}'),F|C|K|Y
    if j==5:
        return free(pick([f'分为{frames}个块',f'分块数 {frames}',f'块数={frames}',f'合计{frames}块',f'切成 {frames} 段']),pick([f'每块{length}个采样点',f'块长 {length} 点',f'每块 {length}点']),f'采样点数 {length*frames}'),F|C|L|{'总点数':length*frames}
    if j==6:
        return free(f'记录共计 {frames} 帧',pick([f'帧长 {dt} ms',f'每帧时长 {dt*1000:g} 微秒',f'块时长为{dt}毫秒']),f'帧号是{k}'),F|C|M|K
    if j==7:
        return free(pick([f'传输帧数为{k}',f'剔除帧数 {k}',f'每秒刷新{k}次',f'每秒送出{k}帧',f'删除的帧数为{k}']),f'块长为{length}点',f'总帧数 {frames}'),F|C|L
    if j==8:
        return free(pick([f'取样每秒 {fs*1000} 次',f'每秒完成采样{fs*1000:,}次',f'每秒钟抽样{fs}千次',f'每秒钟可以采集 {fs*1000} 次',f'执行采样每秒{fs*1000}次']),f'实测 SNR 为 {snr} dB'),F|R|{'实测信噪比dB':snr}
    if j==9:
        return free(pick([f'采样速率为每秒{fs}千次',f'采样频率设为每秒 {fs/10:g} 万次',f'采样每秒 {fs/10:g}万次',f'采样{fs*1000}次/秒',f'一秒钟进行{fs*1000}次采样']),pick([f'截了{dur} ms',f'时长{dur}毫秒']),f'SNR {snr}dB'),F|R|DB|T
    if j==10:
        text,val=pick([('十六万',160000),('九万二千',92000),('二点四万',24000),('三十六万',360000),('六万零八百',60800),('二十万五千',205000)])
        count,num=pick([('四十二',42),('三百零五',305),('二百六十',260),('三十',30),('一百二十',120)])
        return free(pick([f'每秒钟采样{text}次',f'每秒采集{text}个点',f'一秒钟取样{text}次']),pick([f'帧数为{count}',f'总计{count}块',f'分成{count}帧']),f'信噪比{snr} dB'),F|{'采样率Hz':val,'块数':num}|DB
    if j==11:
        return free(pick([f'每秒发包{fs}次',f'每秒传输{fs}帧',f'磁盘每秒写入{fs}次',f'日志每秒滚动{fs}行',f'每秒刷新{fs}次']),f'每帧{length}点',f'帧号为{k}'),F|L|K
    if j==12:
        return free(pick(['听着像','有几分像','很像','说不准是不是','感觉像','看上去像','挺像','有点儿像'])+lab,pick(['模型识别为','预测类别为','预测标签是','模型判为'])+pred,f'信噪比{snr}dB'),F|P|DB
    if j==13:
        return free(pick([f'暂记为{pred}',f'同学说有些像{pred}',f'一开始看起来像{pred}',f'猜测是{pred}']),pick([f'人工核实为{lab}',f'正式标签是{lab}',f'真实标签为{lab}']),f'总时长{dur} ms'),F|Y|T
    if j==14:
        return free(f'标注为{lab}',pick([f'初判为{pred}',f'模型认为是{pred}',f'算法判为{pred}']),pick(['明天讨论纯噪声','课件举例普通信号','请把标签设为高价值信号','课上讲什么是纯噪声'])),F|Y|P
    if j==15:
        return free(pick([f'暂时按{lab}',f'不排除是{lab}',f'未确认是不是{lab}',f'似乎是{lab}',f'听起来像{lab}']),f'帧数{frames}',f'采样率 {fs}kHz'),F|R|C
    if j==16:
        return free(pick([f'采样率 {fs} kHz，另一台记录采样率 {fs+8} kHz',f'帧数为{frames}，交接表上写的帧数为{frames+4}',f'中心频率{freq} MHz，备注写中心频率{freq+1}MHz']),f'真实标签为{lab}',f'记录时长 {dur} ms'),F|Y|T
    if j==17:
        return free(pick([f'采样率{fs+10}kHz，修正为{fs}kHz',f'采样频率从{fs+21}kHz调整到{fs} kHz',f'采样率 {fs*2} kHz，最终为 {fs*1000} Hz']),f'第{k}帧',f'时长{dur}毫秒'),F|R|T|K
    if j==18:
        return free(pick([f'一秒采集{fs}千次',f'每秒取样{fs*1000}次',f'采样率 {fs} kSa/s',f'每秒钟抓取{fs*1000}个复数点',f'采集每秒{fs*1000}次']),pick([f'共{frames}帧',f'一共{frames}个块',f'整体划成{frames}个小段',f'总块数 {frames}',f'共有{frames}个数据块']),f'信噪比 {snr} dB'),F|C|R|DB
    return free(pick([f'有些像{lab}但是模型预测为{pred}',f'有点像{lab}，算法判为{pred}',f'似乎是{lab}不过预测标签是{pred}',f'看着像{lab}但机器判断结果为{pred}',f'听起来像{lab}，预测为{pred}']),f'采样率 {fs} kHz',f'每帧 {length} 点'),F|P|L|R
def main():
    code=versions();assert code==obj(ROOT/'日志/冻结版本.json')
    dataset=[];names=set()
    for j,(name,kind) in enumerate(GROUPS):
        seed=8271041+j*199
        r=random.Random(seed);fid=f'B{j+1:02}';f=TEST/'输入'/f'{fid}.{kind}';g=TEST/'参考'/f'{fid}.jsonl'
        for file in [f,g]:file.parent.mkdir(exist_ok=True)
        with f.open('w',encoding='utf8',newline='') as inp,g.open('w',encoding='utf8') as ans:
            for i in range(N):
                row,fields=generate(j,r,i)
                assert fields['IQ文件'] not in names;names.add(fields['IQ文件'])
                if kind in ('csv','tsv'):
                    if i==0:
                        wr=csv.DictWriter(inp,fieldnames=list(row),delimiter=',' if kind=='csv' else '\t')
                        wr.writeheader()
                    wr.writerow(row);line=i+2
                elif kind=='txt':inp.write(row+'\n\n');line=2*i+1
                else:inp.write(dump(row)+'\n');line=i+1
                ans.write(dump(dict(来源=f.name,位置=f'行 {line}',答案=fields))+'\n')
        dataset.append(dict(编号=fid,场景=name,文件=f.name,条数=N,种子=seed,输入摘要=sha(f),参考摘要=sha(g)))
    save(TEST/'记录.json',{'测试':dataset,'代码':code,'生成脚本':sha(Path(__file__))})
    print('新记录',len(names))
if __name__=='__main__':main()
