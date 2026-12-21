"""冻结模型后，按固定种子进行盲测。仅启动本机生成器，指定新目标路径时可重复实验。"""
import sys,json,subprocess,socket,time,os,csv,hashlib,shutil
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,Request
from urllib.error import HTTPError,URLError

HERE=Path(__file__).resolve().parents[1]
BASE=HERE.parent
idx=int(sys.argv[1])
assert idx in (1,2,3)
seedbase=json.loads((HERE/'模型/冻结记录.json').read_text('utf8'))['盲测种子起点'][idx-1]
ROOT=HERE/'新批盲测'/f'批次{idx}'
OUT=ROOT/"原始IQ"
LOG=ROOT/"日志"
LOG.mkdir(parents=True,exist_ok=True)
for sub in ("统计","tmp/pdfs","output/pdf"): (ROOT/sub).mkdir(parents=True,exist_ok=True)
jar=BASE/"JavaDaima_new/Link/target/link-0.0.1-SNAPSHOT.jar"
java=Path(os.environ.get("JAVA_HOME",""))/"bin/java.exe"
if not java.exists(): java=Path(shutil.which("java") or "java.exe")
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,v): p.write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf8')
with (BASE/"输入划分.csv").open(encoding='utf-8-sig') as f:
    prev={int(x["主种子"]) for x in csv.DictReader(f)}
codes=['link4a','link11','link16','link22','starlink']
seeds={c:[seedbase+i*100+j for j in range(2)] for i,c in enumerate(codes)}
assert not prev.intersection(v for ss in seeds.values() for v in ss)
config={'生成器':jar.relative_to(BASE).as_posix(),'生成器SHA256':digest(jar),'模型SHA256':digest(BASE/'模型/方案三.pt'),
        '主种子':seeds,'SNR_dB':[-16,-8,0,8],'每文件块数':25,'总块数':1000,'冻结模型':True,'原始数据划分种子重叠':0}
pc=LOG/'实验配置.json'
config['校准SHA256']=digest(HERE/'模型/增强校准.npz')
if pc.exists():assert json.loads(pc.read_text('utf8'))==config
else:
    if OUT.exists(): raise RuntimeError("请传入新目录，避免覆盖原始数据")
    dump(pc,config)
runsfile=LOG/'生成记录.json'
runs=json.loads(runsfile.read_text('utf8')) if runsfile.exists() else []
with socket.socket() as sk:
    sk.bind(('127.0.0.1',0));port=sk.getsockname()[1]
web=build_opener(ProxyHandler({}))
def api(path,obj=None):
    data=json.dumps(obj,ensure_ascii=False).encode('utf8') if obj is not None else None
    req=Request(f'http://127.0.0.1:{port}/api/{path}',data=data,headers={'Content-Type':'application/json'})
    try:
        with web.open(req,timeout=240) as r:return json.load(r)
    except HTTPError as err:raise RuntimeError(err.read().decode('utf8')) from err
with (LOG/'Java生成器.log').open('a',encoding='utf8') as fp:
    p=subprocess.Popen([str(java),'-Xmx1400m','-jar',str(jar),f'--server.port={port}','--server.address=127.0.0.1'],cwd=ROOT,stdout=fp,stderr=subprocess.STDOUT)
    try:
        for _ in range(150):
            if p.poll() is not None: raise RuntimeError('检查 Java生成器.log')
            try:
                links=api('links')
                break
            except URLError: time.sleep(0.4)
        else:raise TimeoutError('Java 未启动')
        assert set(codes)<={i['value'] for i in links}
        for code in codes:
            fs=int(api(code+'/config')['sampleRate']['defaultValue'])
            query=dict(sampleRate=fs,durationMs=10,options={})
            prelim=api(code+'/plan',query)
            assert prelim['valid']
            n=prelim['totalSamples']//prelim['blocks']
            query.update(durationMs=25000*n/fs)
            plan=api(code+'/plan',query)
            assert plan['valid'] and plan['blocks']==25 and n>=1024,plan
            for rep,seed in enumerate(seeds[code],1):
                if any(v['seed']==seed for v in runs):continue
                args=dict(query,snrMode='SWEEP',snrStart=-16,snrStop=8,snrStep=8,seed=seed,payloadMode='RANDOM',outputPath='原始IQ/'+code)
                resp=api(code+'/simulate',args)
                assert resp['fileCount']==4 and resp['totalBlocks']==100,resp
                runs.append(dict(code=code,rep=rep,seed=seed,request=args,response=resp))
                dump(runsfile,runs)
                print(code,rep,fs,n,'完成',len(runs)*100,flush=True)
    finally:
        if p.poll() is None:p.terminate()
        p.wait(timeout=30)
files=[]
for r in runs:
    paths=sorted((OUT/r['code']).rglob('*seed'+str(r['seed'])+'.mat'))
    assert len(paths)==4,paths
    for db in config['SNR_dB']:
        entry,=[z for z in r['response']['files'] if z['snrDb']==db]
        f,=[p for p in paths if p.name==entry['fileName']]
        files.append(dict(id=f"F{len(files)+1:02}",code=r['code'],rep=r['rep'],seed=r['seed'],db=db,src=f.relative_to(ROOT).as_posix(),hash=digest(f)))
assert len(files)==len(list(OUT.rglob('*.mat')))==40
dump(LOG/'输入清单.json',files)
print('文件',len(files),'生成完成')