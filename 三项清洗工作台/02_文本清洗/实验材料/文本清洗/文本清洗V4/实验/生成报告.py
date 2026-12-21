from 对照验证 import *
def build():
    old,new=obj(RES/'最终测试汇总.json')
    counts=obj(LOG/'独立复算.json')
    assert new['整条正确']==counts['独立计数']['V4']['整条正确']
    data=read(RES/'最终测试分组.csv')
    paired={}
    for r in data:
        if r['场景']=='合计':continue
        paired.setdefault(r['场景'],{})[r['版本']]=float(r['整条准确率'])
    cases=[]
    for fid,g,k,src,root,ref,oldfile in finalset():
        a=b=0
        for y,z,u in zip(lines(ref),lines(oldfile),lines(RES/'V4'/f'{fid}.jsonl.gz'),strict=True):
            ok=(y['答案']==u['字段']);fixed=ok and y['答案']!=z['字段']
            if ok and ((fixed and a>=4) or (not fixed and b>=1)):continue
            if ok:
                if fixed:a+=1
                else:b+=1
            cases.append([k,'改对' if fixed else '正确' if ok else '漏提',u['来源']+' · '+u['位置'],u['原文'],y['答案'],z['字段'],u['字段'],u['问题']])
    assert sum(x[1]=='漏提' for x in cases)==counts['错误总数']
    cases.sort(key=lambda r:(r[1]!='改对',r[0]!='预测来源'))
    obj1={'rows':paired,'cases':cases,'metrics':[old,new]}
    tpl=(ROOT/'实验/模板.html').read_text('utf8')
    (ROOT/'文本清洗实验报告.html').write_text(tpl.replace('__ALL__',dump(obj1).replace('<',r'\u003c')),encoding='utf8')
if __name__=='__main__':build()
