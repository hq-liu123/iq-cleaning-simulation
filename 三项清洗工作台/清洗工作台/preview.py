"""只读抽查用户文件，在正式判决前说明格式、采样参数和可核验范围。"""
from common import *
from engine import load_blocks, truth
import numpy as np
import 文本清洗 as extract

def examine(cfg):
    result=[]
    if cfg['iq'] or cfg['dup']:
        paths=inputs(cfg,'mats')
        if not paths:raise ValueError('没有可用的 MAT 输入')
        banks={}
        if cfg['iq']:
            with np.load(IQ/'第三轮改进验证/模型/增强校准.npz',allow_pickle=False) as dat:
                banks={int(k.split('_')[0]):float(dat[k].item()) for k in dat.files if k.endswith('_fs')}
        checked=[]
        for p in paths[:5]:
            try:
                x,fs,off,first,changed=load_blocks(p,cfg)
                n=x.shape[1]
                d={'文件':p.name,'分块':f'{len(x):,} 块 × {n:,} 点','采样率':f'{fs:,} Hz'}
                if cfg['iq']:
                    d['核验条件']=truth(p,cfg,len(x),changed)[1].replace('已核验','可用逐块标签')
                    ok=banks.get(n)==fs
                    d['判决模型']='V1.0' if cfg['model']=='base' else 'V2.0' if ok else '自动回退至 V1.0' if cfg['model']=='auto' else '当前设置不兼容，请改用自动适配'
                if cfg['dup']:
                    d['去重方式']='精确匹配' if cfg['method']=='exact' or n<cfg['limits']['最少点数'] else '精确与相似匹配'
                checked.append(d)
                del x
            except Exception as e:checked.append({'文件':p.name,'读取提示':str(e) or type(e).__name__})
        result.append(dict(title='IQ 输入',n=len(paths),items=checked))
    if cfg['text']:
        paths=inputs(cfg,'docs')
        entries=[(p.name,p) for p in paths]
        if cfg['paste'].strip():entries.insert(0,('粘贴文本',None))
        checked=[]
        for name,p in entries[:5]:
            try:
                s=extract.read_text(p) if p else cfg['paste']
                ext=p.suffix.lower() if p else '.txt'
                items=extract.records(s,ext)
                if ext in ('.txt','.md','.log'):
                    keys=[t.strip() for t in cfg['ignore'].splitlines() if t.strip()]
                    if keys:s='\n'.join('' if any(k in v for k in keys) else v for v in s.splitlines())
                    if cfg['split']=='line':items=((str(i),v) for i,v in enumerate(s.splitlines(),1) if v.strip())
                    elif cfg['split']=='file':items=[('全文',s)]
                    else:items=extract.records(s,ext)
                first=next(iter(items),None)
                if first is None:raise ValueError('未读到有效记录')
                r=extract.extract(name,*first)
                f={k:v for k,v in r['字段'].items() if v is not None and (not cfg['fields'] or k in cfg['fields'])}
                sample=dict(文件=name,首条字段='　'.join(f'{k} = {v}' for k,v in f.items())[:500] or '无可用字段')
                missing=[key for key in cfg['required'] if key not in f]
                notes=r['问题']+(['缺少必填项 '+'、'.join(missing)] if missing else [])
                if notes:sample['提示']=' / '.join(notes)[:300]
                checked.append(sample)
            except Exception as e:checked.append({'文件':name,'读取提示':str(e) or type(e).__name__})
        result.append(dict(title='说明与标签',n=len(entries),items=checked))
    return result

if __name__=='__main__':
    try:print(dumps({'preview':examine(validate(json.load(sys.stdin)))}))
    except Exception as exc:print(dumps({'error':str(exc) or type(exc).__name__}))
