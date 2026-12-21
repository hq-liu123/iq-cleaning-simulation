from 版式 import *
from 配置 import rows,DIR,LOG
d=load('统计/核验汇总.json')
t=d['总体'];old=d['基线'];groups=d['类别'];snr=d['信噪比'];batches=d['批次'];proof=load('日志/预测完成.json')
source=rows(DIR/'逐文件.csv')
issues=rows(DIR/'误判明细.csv')
baseS=rows(DIR/'V1分信噪比.csv')
case=next(m for m in load('统计/绘图数据.json') if m['id']=='B2_F17')
assert (t['块数'],t['误删'],t['误留'],t['正确保留'],t['正确剔除'])==(3000,4,8,793,2195)
assert proof['增强启用']==3000 and d['校验']['回读通过']==801
assert [z['误删'] for z in snr]==[4,0,0,0] and len(issues)==12
assert [z['误留'] for z in snr]==[3,1,1,3] and old['误删']==64 and old['误留']==66
assert d['变化']['改正']==123 and d['变化']['新增错误']==5
assert d['校验']['有误判文件数']==10
head(1,'结果概览    /    2026.12.15','第四轮 IQ 数据清洗仿真报告','本轮沿用方案三 V2.0 的训练权重和判决参数，以 3,000 个新生成数据块的整体准确率高于 97% 为目标。')
box(L,136,U,110,N,9)
text(L+16,163,'本轮逐块准确率',10.5,'#C8DEF2','B')
text(L+14,218,pct(t['准确率']),39,white,'D')
line(L+183,152,L+183,230,'#426783',.8)
text(L+201,167,'三批均超过 97% 的目标',15.6,white,'B')
text(L+201,194,'判对 2,988 块，误删 4 块信号，误留 8 块噪声。',10.9,'#E8F1FB')
text(L+201,216,'同批输入下，V1.0 准确率为 95.67%。',10.9,'#E8F1FB')
sec(282,'清洗后保留了什么？')
table(303,['生成器真值','V2.0 保留','V2.0 剔除','合计'],[
['含信号','793    正确保留','4    误删','797'],['纯噪声','8    误留','2,195    正确剔除','2,203'],['合计','801','2,199','3,000']],[118,149,151,99],28.5,(),[(1,2),(2,1)],10.5)
for i,(tag,frac,val) in enumerate([('信号保留率','793 / 797',t['信号保留率']),('噪声剔除率','2,195 / 2,203',t['噪声剔除率']),('输出中含信号的比例','793 / 801',t['保留集信号占比'])]):
    x=L+(U+10)/3*i
    box(x,433,(U-20)/3,76,'#F0F6FB',6)
    text(x+12,453,tag,9.9,grey,'B')
    text(x+11,478,pct(val),19.5,blue if i!=1 else aqu,'D')
    text(x+12,497,frac,9.2,grey,'A')
sec(546,'三批独立生成的数据')
table(564,['批次','输入块','含信号','实际保留','误删','误留','准确率'],[[f"第 {z['批次']} 批",'1,000',z['含信号'],z['保留'],z['误删'],z['误留'],pct(z['准确率'])] for z in batches],[78,75,75,84,55,55,95],25,[6],(),10.2)
note(687,90,'整体达标，10 份文件出现过误判','120 份文件中，110 份全部判对，8 份各错 1 块，2 份各错 2 块。每份只有 25 块，错 1 块时文件准确率为 96%。因此，本轮结果支持按全体数据块验收，无法保证每份文件都高于 97%。','blue')
end()

head(2,'分组核验','误删的 4 块信号都在 -16 dB','每档共 750 块。准确率按全部数据块计算，信号保留率只统计该档真实含信号的块。')
sec(148,'按信噪比统计')
table(167,['信噪比','信号保留数','误删','误留','信号保留率','V1.0 准确率','V2.0 准确率'],[[signed(z['信噪比dB']),f"{z['正确保留']} / {z['含信号']}",z['误删'],z['误留'],pct(z['信号保留率']),pct(float(baseS[i]['准确率'])),pct(z['准确率'])] for i,z in enumerate(snr)],[66,84,43,43,87,96,98],26,[6],[(1,2)],9.6)
sec(329,'-16 dB 下的有效信号保留情况')
for i,(lab,num,color) in enumerate([('V1.0',134,'#7590AC'),('V2.0',194,aqu)]):
    y=362+i*34
    text(L,y,lab,11.5,N,'D')
    box(L+48,y-11,315,12,lt,4);box(L+48,y-11,315*num/198,12,color,4)
    text(R-68,y,f'{num} / 198',10.8,grey,'A','right')
    text(R,y,pct(num/198),11.8,color,'D','right')
p(425,'在这 198 个含信号块中，V2.0 比 V1.0 多保留 60 个。该档误留噪声也从 26 个降至 3 个。',10.4)
sec(464,'按生成类别统计')
table(482,['类别','输入块','含信号','实际保留','误删','误留','准确率'],[[z['类别'],z['块数'],z['含信号'],z['保留'],z['误删'],z['误留'],pct(z['准确率'])] for z in groups],[91,64,69,81,60,60,92],25.7,[6],[],10)
text(L,657,'这些名称对应仿真数据组。模型只判别是否保留一块数据，不负责判断信号类别或价值。',9.7,grey)
note(685,93,'同批 3,000 块，V2.0 比 V1.0 少错 118 块','V1.0 共错 130 块。V2.0 改正了其中 123 块，仍有 7 块判错，并新增 5 次误留。最终 V2.0 共错 12 块，准确率从 95.67% 提高到 99.60%，提升 3.93 个百分点。','green')
end()
head(3,'逐块复核','保留数量相同，留下的块却不同','示例 B2_F17 来自第 2 批、-16 dB 档。特意选取同时存在误删和误留的文件，方便逐块复核。')
ex=case['rows']
assert [r['i'] for r in ex if r['p']]==[5,6,10] and [r['i'] for r in ex if r['y']]==[5,10,18]
sec(149,'按原始时间查看清洗前后')
text(L,172,'上图为输入 IQ 幅度包络，下图只显示保留块。两图共用相同的纵轴尺度，时间轴未压缩。',10.1,grey)
x0=L+52;ww=U-55;bw=ww/25;mx=max(max(r['amp']) for r in ex)*1.05
palette={'正确保留':aqu,'正确剔除':'#D6E1EC','误删信号':red,'误留噪声':'#BC6C14'}
for keepOnly,title,base,col in [(False,'输入',249,blue),(True,'输出',322,aqu)]:
    text(L,base-28,title,10.4,N,'B')
    text(L,base-10,'|IQ|',9.6,grey,'A')
    for i,z in enumerate(ex):
        x=x0+i*bw
        box(x,base-57,bw,57,'#F0F5FA' if i%2==0 else '#F9FBFD')
        if keepOnly and not z['p']:continue
        pp=c.beginPath();pp.moveTo(x,H-base)
        for a,b in enumerate(z['amp']):pp.lineTo(x+(a+.5)*bw/len(z['amp']),H-base+54*b/mx)
        pp.lineTo(x+bw,H-base);pp.close();c.setFillColor(HexColor(col));c.drawPath(pp,stroke=0,fill=1)
    for i in range(0,26,5):line(x0+i*bw,base-57,x0+i*bw,base,'#C1D3E6',.45)
    line(x0,base,x0+ww,base,'#748AA5')
text(L,338,'毫秒',8.5,grey)
for i in range(0,26,5):
    text(x0+i*bw,338,f"{i*1000*case['n']/case['fs']:.2f}" if i else '0',8.8,grey,'A','center' if i!=25 else 'right')
text(L,366,'块号',10.3,N,'B')
for i,z in enumerate(ex):
    box(x0+i*bw+.5,352,bw-1,21,palette[z['v']],2)
    text(x0+(i+.5)*bw,366,i+1,8.8,ink if z['v']=='正确剔除' else white,'D','center')
for i,(typ,co) in enumerate(palette.items()):
    xx=x0+i*115
    box(xx,387,10,10,co,2);text(xx+16,396,typ+' '+str(sum(z['v']==typ for z in ex)),9.2,ink)
p(424,'真实信号在第 5、10、18 块。V2.0 保留了第 5、6、10 块。第 6 块噪声被误留，第 18 块信号被误删。虽然输入中有 3 个有效块，输出也有 3 块，逐块准确率仍只有 92%。',10.3)
sec(486,'为什么这两块会判错？')
rr=[ex[i-1] for i in (5,6,18,20)]
table(502,['块号','真实类别','得分 S','门限 T','余量 S - T','判决','核验'],[[z['i'],'含信号' if z['y'] else '纯噪声',f"{z['s']:.4f}",f"{z['t']:.4f}",f"{z['s']-z['t']:.4f}",'保留' if z['p'] else '剔除',z['v']] for z in rr],[49,81,78,78,83,58,90],25.2,[],[(2,6),(3,6)],9.8)
p(651,'程序在 S > T 时保留该块。第 6 块得分高于门限，第 18 块得分低于门限。两块得分相近，门限差异决定了最终判决。得分和门限均为无量纲数值。',10.2)
note(700,75,'怎样核对原始数据','打开“第四轮清洗前后对照.html”，从“误判定位”跳到任意错误。选中块号后可查看采样区间并打开对应的原始 MAT。被剔除块的位置仍保留在索引里。')
end()

head(4,'实验设置与复现','如何避免把标签带进清洗过程','本轮使用原有 V2.0 程序。基础模型、增强校准参数和推理代码均按冻结记录核对，未重新训练或调整门限。')
sec(151,'生成 120 份新的合成数据')
p(175,'JavaDaima_new 使用 30 个新主种子，每个种子生成 4 个信噪比档。每批包含 5 类信号，每类每档有 2 份文件，每份 25 块。各类分开生成，Starlink 独立存放。',10.3)
layout=[]
for typ in groups:
    r=next(a for a in source if a['类别']==typ['类别'])
    fs=int(r['采样率Hz'])
    layout.append([r['类别'],f'{fs/1e6:g} MHz' if fs>=1e6 else f'{fs/1e3:g} kHz',f"{int(r['块长']):,}",f"{float(r['时长ms']):.4f}".rstrip('0').rstrip('.'),'24','600'])
table(213,['类别','采样率','每块采样点','块长 / ms','文件数','块数'],layout,[94,100,97,96,70,60],24.8,[],[],10)
sec(397,'从生成到核验')
for i,(lab,content) in enumerate([
('去掉标签','保留带标签的原件。临时输入统一命名为 input.mat，只包含 iq、fs 和 blockSamples。文件名、标签、设定信噪比均不参与判决。'),
('计算门限','用 CycloTorch 计算循环谱得分。原网络先估计门限，V2.0 再结合相对功率、整块能量分布和适用的波形投影特征校准。'),
('独立输出','全部 3,000 块均启用了 V2.0。保留块按原始位置单独导出，未拼接。输入文件保持不变。判决用时约 '+str(round(proof['耗时秒']))+' 秒，含匿名文件读写与输出。'),
('事后核验','先固定预测表并记录文件摘要，再读取标签逐块核对。新数据互不重复，与已核对的 16,800 个历史块无相同样值。801 个输出均已回读验证。')]):
    y=428+i*49
    box(L,y-13,24,20,'#E8F2FF',4);text(L+12,y+1,f'0{i+1}',10.2,blue,'D','center')
    text(L+32,y+1,lab,10.4,N,'B')
    last=p(y,content,9.95,ink,L+109,U-109,16)
    assert last<=y+33
sec(635,'结果目录')
for i,(loc,explain) in enumerate([('清洗结果 / 文件编号 / 保留块','保存 801 个独立 MAT，采样点和起止位置与输入一致。'),('统计 / 逐块核验.csv','可按编号、块号查回原始采样区间、真值和输出路径。')]):
    y=660+21*i;text(L,y,loc,9.9,blue,'B');text(L+172,y,explain,9.9,ink)
note(701,76,'结论适用范围','本轮测得的是同一生成器、相同采样率和块长配置下的新样本表现。真实录波中的频偏、接收机噪声和分块边界可能不同，仍需用独立标注数据验证。','blue')
end()
c.save()
print(pdf)