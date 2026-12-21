"""第四轮固定配置。修改输出根目录请通过环境变量 IQ4_RUN 指定新目录。"""
import sys,hashlib,json,csv,os
from pathlib import Path
HOME=Path(__file__).resolve().parents[1]
ROOT=Path(os.environ.get('IQ4_RUN',str(HOME))).resolve()
BASE=HOME.parent
V2=BASE/'第三轮改进验证'
sys.path.insert(0,str(V2/'代码'))
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(p.read_text('utf8'))
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def sheet(p,data,fields=None):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields or list(data[0]));writer.writeheader();writer.writerows(data)
def batch(i):return ROOT/'输入数据'/f'批次{i}'
JAR=BASE/'JavaDaima_new/Link/target/link-0.0.1-SNAPSHOT.jar'
SEEDS=[941215000,941225000,941235000]
NAMES={'link4a':'Link4A','link11':'Link11','link16':'Link16','link22':'Link22','starlink':'Starlink'}
SNR=[-16,-8,0,8]
DIR=ROOT/'统计'
LOG=ROOT/'日志'
def freeze():
    spec=j(V2/'模型/冻结记录.json')
    hashes={f.relative_to(BASE).as_posix():digest(f) for f in [BASE/'模型/方案三.pt',V2/'模型/增强校准.npz',V2/'代码/refine.py',V2/'代码/03_预测.py',BASE/'signal_core.py',BASE/'adaptive.py',BASE/'test_model.py',JAR]}
    assert spec['基础权重']==hashes['模型/方案三.pt'] and spec['增强权重']==hashes['第三轮改进验证/模型/增强校准.npz']
    assert spec['推理文件']==hashes['第三轮改进验证/代码/refine.py']
    assert digest(JAR)==j(V2/'新批盲测/批次1/日志/实验配置.json')['生成器SHA256']
    history={int(v['主种子']) for v in rows(BASE/'输入划分.csv')} | {int(v['主种子']) for v in rows(V2/'对照/逐块对照.csv')}
    seeds=[s+100*k+i for s in SEEDS for k in range(5) for i in range(2)]
    assert len(set(seeds))==30 and not history.intersection(seeds)
    config=dict(版本='方案三 V2.0',用途='第四轮冻结模型仿真盲测',主种子=seeds,每批块数=1000,批次=3,档位=SNR,每个文件块数=25,
        指标='按全部3000块统计准确率，严格大于97%为达标。单列按批次、信噪比和数据组的分项指标。',历史主种子=len(history),文件校验=hashes)
    p=LOG/'实验设计.json'
    if p.exists():assert j(p)==config
    else:dump(p,config)
    return config
if __name__=='__main__':
    print('预先登记',freeze()['主种子'])
