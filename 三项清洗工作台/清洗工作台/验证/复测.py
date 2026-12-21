from pathlib import Path
import sys,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.argv.append('--test')
import server as s
def run(opts,tag):
    job=s.start(dict(name='自检 '+tag,**opts))
    folder=s.STORE/job['id']
    while s.active:time.sleep(.25)
    stat=s.stat(folder)
    if stat['status']!='done':
        print(stat, (folder/'运行日志.txt').read_text('utf8')[-1300:],flush=True);return {}
    result=s.read(folder/'结果.json')
    print(tag,result['stats'],job['id'],flush=True)
    return result['stats']
if __name__=='__main__':
    dem=s.demo()
    items={'demo':dict(mats=dem['mats'],docs=dem['docs'],paste=dem['paste']),
           'dupSmall':dict(iq=False,text=False,mats=[dem['tiny']]),'dup':dict(mode='dup'),
           'text':dict(mode='text'),'iq':dict(mode='iq',export=False)}
    for k,v in items.items():
        if len(sys.argv)==2 or k in sys.argv:run(v,k)
