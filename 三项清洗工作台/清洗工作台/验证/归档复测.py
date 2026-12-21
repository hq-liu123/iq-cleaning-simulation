"""按工作台默认参数复测三组归档样本，并与原始结果进行逐项核对。"""
import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as s

def verify(name,c):
    rec=s.start(dict(name=name,**c))
    folder=s.STORE/rec['id']
    while s.active:time.sleep(.25)
    if s.stat(folder)['status']!='done':raise RuntimeError((folder/'运行日志.txt').read_text('utf8')[-1500:])
    res=s.read(folder/'结果.json')
    print(name,res['stats'],rec['id'],flush=True)
    return folder,res['stats']

if __name__=='__main__':
    summary={}
    for k,name in [('iq','IQ 复测 · 第四轮 3,000 块'),('text','文本复测 · 50,000 条'),('dup','增强去重复测 · 60,000 块')]:
        folder,stats=verify(name,dict(mode=k,export=False))
        summary[k]=dict(id=folder.name,stats=stats)
        if k=='iq':
            a=s.rows(folder/'01_IQ清洗/逐块判决.csv')
            b=s.rows(s.FOUR/'统计/逐块核验.csv')
            assert len(a)==len(b)==3000
            assert all(x['判决']==y['判决'] and x['块号']==y['块号'] and x['文件']==Path(y['输入']).name for x,y in zip(a,b))
        if k=='text':
            assert stats[k]['整条正确']==48752 and stats[k]['记录数']==50000
            assert len(s.rows(folder/'02_文本清洗/提取差异.csv'))==1248
        if k=='dup':
            rows=s.rows(folder/'03_冗余清洗/全量记录.csv')
            assert len(rows)==60000
            for j in range(3):
                ref=s.rows(s.DU/f'结果/IQ批次{j+1}判决.csv')
                assert all(int(v['增强保留行'])+1+j*20000==int(rows[i+j*20000]['最终编号']) for i,v in enumerate(ref))
    d=s.demo()
    folder,out=verify('联合示例 · 50 块 IQ 与 6 条说明',dict(mats=d['mats'],docs=d['docs'],paste=d['paste']))
    assert out['iq']['保留']==out['dup']['输入块数']==14 and out['text']['关联MAT记录']==2
    assert len(list((folder/'03_冗余清洗/唯一IQ').glob('*.mat')))==14
    assert all(v['同文件文本记录号'] in ['[5]','[6]'] for v in s.rows(folder/'03_冗余清洗/唯一块清单.csv'))
    summary['demo']=dict(id=folder.name,stats=out)
    s.save(Path(__file__).parent/'复测记录.json',summary)
    print('全部通过')
