"""分层按主种子整组有放回重采样。同一种子的四个信噪比档不拆开。"""
import csv,json,numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with (root/'对照/逐块对照.csv').open(encoding='utf-8-sig') as f:rows=[r for r in csv.DictReader(f) if r['批次'].startswith('盲测')]
rng=np.random.default_rng(351017)
pair=np.zeros((10000,2))
for g in sorted({r['数据组'] for r in rows}):
    a=[r for r in rows if r['数据组']==g]
    keys=sorted({r['主种子'] for r in a})
    assert len(keys)==6 and all(sum(r['主种子']==k for r in a)==100 for k in keys)
    res=np.array([[sum(r['真值']==r[m] and r['主种子']==k for r in a) for m in ['原版','增强版']] for k in keys])
    pair+=res[rng.integers(0,len(keys),size=(len(pair),len(keys)))].sum(1)
pair/=len(rows)
q=lambda x: np.quantile(x,[.025,.975]).tolist()
check=dict(盲测主种子=30,每个主种子块数=100,重采样次数=len(pair),旧版分位区间=q(pair[:,0]),增强版分位区间=q(pair[:,1]),提升分位区间=q(pair[:,1]-pair[:,0]))
(root/'对照/按种子重采样.json').write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding='utf8')
print(check)
