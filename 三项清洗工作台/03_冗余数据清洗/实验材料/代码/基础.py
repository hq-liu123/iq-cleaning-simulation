from pathlib import Path
import csv,json,hashlib,os,time,sys
CODE=Path(__file__).resolve().parent
HOME=CODE.parent
PROJECT=HOME.parents[1]/'01_IQ数据清洗'
OLD=HOME.parents[1]/'02_文本清洗/实验材料/文本清洗/文本清洗V2'
ROUND=PROJECT/'方案三_神经网络自适应门限/第四轮IQ数据清洗仿真实验/文本与冗余清洗'
OUT=Path(os.environ.get('LAB_OUT',HOME)).resolve()
DATA=OUT/'数据'; RES=OUT/'结果'; LOG=OUT/'运行记录'
for d in [DATA,RES,LOG]: d.mkdir(exist_ok=True,parents=True)
def js(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def load(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def lines(p):
    with p.open(encoding='utf-8-sig') as f:
        for row in f:yield json.loads(row)
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sheet(p,rows,fields=None):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]))
        w.writeheader();w.writerows(rows)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rate(a,b):return round(a/b,9) if b else None
