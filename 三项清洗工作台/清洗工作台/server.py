"""仅绑定本机回环地址。网页只调度固定的工作台任务。"""
from common import *
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
import threading, subprocess, sqlite3, secrets, traceback, webbrowser, shutil
from contextlib import closing
TOKEN=secrets.token_urlsafe(32)
LOCK=threading.RLock()
PICK=threading.Lock()
active=None
last=time.monotonic()
silent='--test' in sys.argv
if silent:
    STORE=APP/'验证'/'运行结果'
    STORE.mkdir(exist_ok=True)
REGISTRY=APP/('验证/连接.json' if silent else '连接.json')
from common import read as raw_read
def read(p):
    # 只转换随包分发的历史任务的资源路径，用户后来提交的内容不替换。
    value=raw_read(p)
    if Path(p).parent.name not in ['20261218_193459_414865', '20261218_193546_797916', '20261218_193607_106020', '20261218_193617_197490']:return value
    if Path(p).name=='任务.json':value['path']=str(Path(p).parent)
    if Path(p).name=='配置.json':
        for key in ('mats','docs'):
            value[key]=[s.replace('@ROOT@',str(ROOT),1) if s.startswith('@ROOT@') else s for s in value.get(key,[])]
    return value
def pathof(i):
    if not re.fullmatch(r'\d{8}_\d{6}_\d{6}',i) or not (STORE/i/'任务.json').is_file():raise ValueError('找不到该任务')
    return STORE/i
def stat(job):
    m=read(job/'任务.json')
    if m['status']=='running':
        if (job/'进度.json').exists():m.update(read(job/'进度.json'))
        if active is None or active[0]!=job:m.update(status='failed',message='上次程序退出，任务中断')
    return m
def watch(job,proc,fp):
    global active
    rc=proc.wait()
    with LOCK:
        fp.close()
        record=read(job/'任务.json')
        out=Path(record['path'])
        if record['status']=='cancelled':msg='已取消，部分输出未完成';state='cancelled'
        elif rc==0 and (job/'结果.json').exists():
            msg='任务完成';state='done'
        else:
            state='failed'
            msg=read(job/'错误.json')['message'] if (job/'错误.json').exists() else '运行失败，检查运行日志'
        record.update(status=state,message=msg,end=now(),pct=100 if state=='done' else 0)
        if out!=job:
            try:shutil.copyfile(job/'运行日志.txt',out/'运行日志.txt')
            except OSError:pass
        save(job/'任务.json',record)
        active=None
def start(config):
    global active
    with LOCK:
        if active:raise ValueError('已有任务正在运行，请等待或取消后再试')
        c=validate(config)
        i=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        job=STORE/i
        out=Path(c['out'])/('清洗_'+i) if c['out'] else job
        if c['mode']=='normal':
            for group in (['mats'] if c['iq'] or c['dup'] else [])+(['docs'] if c['text'] else []):
                for name in c[group]:
                    src=Path(name.strip().strip('"')).resolve()
                    if src.is_dir() and (out.is_relative_to(src) or job.is_relative_to(src)):
                        raise ValueError('输入目录包含输出目录，请选择具体的数据文件夹')
        job.mkdir()
        if out!=job:out.mkdir()
        save(job/'配置.json',c)
        save(out/'任务参数.json',c)
        rec=dict(id=i,name=c['name'],status='running',time=now(),message='正在初始化',pct=0,path=str(out),
                 modules=[k for k in TITLES if c[k]],mode=c['mode'])
        save(job/'任务.json',rec)
        fp=(job/'运行日志.txt').open('w',encoding='utf8')
        try:
            proc=subprocess.Popen([sys.executable,'-s','-E','-B','-u','-X','utf8',str(APP/'engine.py'),str(job)],
                     cwd=APP,stdout=fp,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,
                     env=dict(os.environ,PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONPATH=str(LIB)))
        except Exception:
            fp.close();raise
        active=(job,proc)
        threading.Thread(target=watch,args=(job,proc,fp),daemon=True).start()
        return rec
def pick(what):
    if not PICK.acquire(blocking=False):raise ValueError('已有选择窗口，请先完成选择')
    try:
        q=subprocess.run([sys.executable,'-s','-E','-X','utf8','-B',str(APP/'picker.py'),what],capture_output=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW)
        if q.returncode:raise ValueError('系统文件选择器无法打开，请改用手动输入路径。')
        return json.loads(q.stdout.strip() or '[]')
    finally:PICK.release()
def listing():
    with LOCK:
        jobs=[stat(p) for p in sorted(STORE.iterdir(),reverse=True) if (p/'任务.json').is_file() and re.fullmatch(r'\d{8}_\d{6}_\d{6}',p.name)]
    return jobs
def details(job,d):
    kind=d['kind']
    if kind not in TITLES:raise ValueError('模块无效')
    args=[kind];query='kind=?'
    for col in ('state','doc'):
        if d.get(col):query+=' AND '+col+'=?';args.append(d[col])
    if d.get('bad'):query+=' AND bad=1'
    if d.get('find'):
        query+=' AND instr(lower(data),lower(?))>0';args.append(str(d['find'])[:200])
    with closing(sqlite3.connect((job/'明细.db').as_uri()+'?mode=ro',uri=True)) as db:
        n=db.execute('select count(*) from detail where '+query,args).fetchone()[0]
        start=min(max(0,int(d.get('offset',0))),max(0,(n-1)//30*30))
        page=db.execute('select data from detail where '+query+' order by rowid limit 30 offset ?',args+[start])
        return dict(n=n,offset=start,items=[json.loads(v[0]) for v in page])
def api(cmd,d):
    if cmd=='statusPing':return True
    if cmd=='init':
        try:samples=demo()
        except (OSError,KeyError):samples=None
        return dict(defaults=DEFAULT,fields=FIELDS,limits=LIMITS,demo=samples,jobs=listing(),base=str(STORE),
               env=dict(模型=(IQ/'模型/方案三.pt').is_file(),校准=(IQ/'第三轮改进验证/模型/增强校准.npz').is_file(),
                        文本=(TEXT/'文本清洗.py').is_file(),去重=(DU/'代码/相似去重.py').is_file(),依赖=(LIB/'scipy').is_dir() and (IQ.parent/'第一轮数据清洗仿真实验/运行依赖/torch').is_dir()))
    if cmd=='pick':
        if d['type'] not in ('mats','docs','dir'):raise ValueError('不支持此类型')
        return pick(d['type'])
    if cmd=='preview':
        c=validate(d)
        if c['mode']!='normal':raise ValueError('请在任务配置页检查输入')
        q=subprocess.run([sys.executable,'-s','-E','-X','utf8','-B',str(APP/'preview.py')],input=dumps(c),capture_output=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW,timeout=150)
        if q.returncode:raise ValueError('无法读取输入，检查文件结构和运行依赖。')
        response=json.loads(q.stdout)
        if 'error' in response:raise ValueError(response['error'])
        return response['preview']
    if cmd=='start':return start(d)
    if cmd=='jobs':return listing()
    if cmd=='quit':
        with LOCK:
            if active:raise ValueError('仍有任务在运行')
            threading.Thread(target=server.shutdown,daemon=True).start()
            return True
    if cmd=='openStore':os.startfile(STORE);return True
    if cmd=='manual':os.startfile(ROOT/'先看这里.html');return True
    job=pathof(d['id'])
    with LOCK:m=stat(job)
    if cmd=='status':return m
    if cmd=='config':return read(job/'配置.json')
    if cmd=='log':return (job/'运行日志.txt').read_text('utf8',errors='replace')[-10000:]
    if cmd=='cancel':
        with LOCK:
            if active and job==active[0] and active[1].poll() is None:
                m.update(status='cancelled',message='正在取消');save(job/'任务.json',m);active[1].terminate()
        return True
    if cmd=='folder':
        target=Path(m['path'])
        if not target.is_dir():raise ValueError('结果目录已移动')
        os.startfile(target);return True
    if m['status']!='done':raise ValueError('该任务没有完整结果')
    if cmd=='summary':return read(job/'结果.json')
    if cmd=='result':return dict(**read(job/'结果.json'),**read(job/'图表.json'),job=m)
    if cmd=='rows':return details(job,d)
    if cmd=='report':
        path=Path(m['path'])/'清洗报告.html'
        if not path.is_file():raise ValueError('找不到报告')
        os.startfile(path);return True
    raise ValueError('未知请求')
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,code,content,typ='application/json'):
        body=content if isinstance(content,bytes) else content.encode('utf8')
        self.send_response(code)
        self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if self.headers.get('Host')!=HOST:return self.send(403,'{}')
        url=urlsplit(self.path).path
        if url=='/':return self.send(200,(APP/'index.html').read_text('utf8').replace('SESSION_TOKEN',TOKEN),'text/html')
        if url=='/ping':return self.send(200,dumps({'service':'iqstudio1','pid':os.getpid()}))
        types={'/app.js':'application/javascript','/style.css':'text/css','/mark.svg':'image/svg+xml'}
        if url in types:return self.send(200,(APP/url[1:]).read_bytes(),types[url])
        self.send(404,'{}')
    def do_POST(self):
        global last
        if self.headers.get('Host')!=HOST or self.headers.get('Origin','http://'+HOST)!='http://'+HOST or self.headers.get('X-Session')!=TOKEN:
            return self.send(403,dumps(dict(error='连接已过期，请刷新页面')))
        last=time.monotonic()
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<12000000:raise ValueError('请求过大或为空')
            payload=json.loads(self.rfile.read(n))
            data=api(self.path.removeprefix('/api/'),payload)
            self.send(200,dumps({'value':data}))
        except Exception as ex:self.send(400,dumps({'error':str(ex) or type(ex).__name__}))
def open_app(url):
    for browser in (Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'),Path('C:/Program Files/Google/Chrome/Application/chrome.exe')):
        if browser.exists():
            subprocess.Popen([str(browser),'--app='+url,'--window-size=1400,930'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);return
    webbrowser.open(url)
def monitor():
    while True:
        time.sleep(30)
        if not active and time.monotonic()-last>600:server.shutdown();break
if __name__=='__main__':
    if REGISTRY.exists() and not silent:
        try:
            from urllib.request import build_opener,ProxyHandler
            reg=read(REGISTRY);url='http://127.0.0.1:'+str(int(reg['port']))
            with build_opener(ProxyHandler({})).open(url+'/ping',timeout=.7) as r:same=json.load(r)=={'service':'iqstudio1','pid':reg['pid']}
            if same:open_app(url);sys.exit()
        except Exception:pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    HOST='127.0.0.1:'+str(server.server_port)
    save(REGISTRY,dict(port=server.server_port,pid=os.getpid()))
    if not silent:open_app('http://'+HOST)
    threading.Thread(target=monitor,daemon=True).start()
    try:server.serve_forever()
    finally:
        server.server_close()
        try:
            if read(REGISTRY).get('pid')==os.getpid():REGISTRY.unlink(missing_ok=True)
        except (ValueError,OSError):pass
