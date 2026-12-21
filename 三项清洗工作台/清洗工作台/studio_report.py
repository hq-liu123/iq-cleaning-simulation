"""根据本次实际结果绘制内嵌 SVG。打印时隐藏操作区，报告可离线阅读。"""
from common import *
from html import escape
from collections import Counter
from urllib.parse import quote

def fmt(k,v):
    if v is None:return '未核验'
    if k.endswith(('率','F1','占比')):return f'{v:.2%}'
    return f'{v:,}'

def waveform(plots):
    if not plots:return ''
    # 取首个可核验的错例，若所有判决均相同则显示第一份。
    f=next((p for p in plots if any(r[2] in ('误留','误删') for r in p['data'])),plots[0])
    ix=next((i for i,r in enumerate(f['data']) if r[2] in ('误留','误删')),0)
    start=max(0,min(ix-12,len(f['data'])-32));group=f['data'][start:start+32]
    if not group:return ''
    top=max(max(max(r[5]) for r in group),1.e-24)
    step=776/len(group)
    out=['<svg viewBox="0 0 864 207" role="img" aria-label="清洗前后逐块幅值对照">']
    for after,y in enumerate([87,178]):
        out.append(f'<text x="0" y="{y-30}">{"清洗后" if after else "清洗前"}</text>')
        for j,(n,keep,case,score,limit,peak) in enumerate(group):
            x=78+j*step
            stroke='#db7a19' if case in ('误留','误删') else 'none'
            fill='#eef3fa' if not after else '#e0f5ef' if keep else '#edf0f3'
            out.append(f'<g><title>块 {n} · {case} · 得分 {score:.4g} · 门限 {limit:.4g}</title><rect x="{x:.2f}" y="{y-76}" width="{step-1:.1f}" height="76" rx="1" fill="{fill}"/>')
            if not after or keep:
                xy=' '.join(f'{x+1+i*(step-2)/len(peak):.2f},{y-73*a/top:.2f}' for i,a in enumerate(peak))
                color='#4382d7' if not after else '#169b81'
                out.append(f'<polygon fill="{color}" points="{x+1:.2f},{y} {xy} {x+step-1:.2f},{y}"/>')
            if stroke!='none':out.append(f'<rect x="{x:.2f}" y="{y-76}" width="{step-1:.1f}" height="76" stroke="{stroke}" stroke-width="2" fill="none"/>')
            if after and (len(group)<26 or j%3==0):
                out.append(f'<text x="{x+step/2:.2f}" y="{y+19}" text-anchor="middle">{n}</text>')
            out.append('</g>')
    out.append('</svg>')
    return (f'<figure><h3>清洗前后对照　{escape(f["id"])} · {escape(f["model"])}</h3>'
            f'<small>{escape(f["name"])}　/　采样率 {f["fs"]:,} Hz　/　每块 {f["n"]:,} 点</small>'
            +''.join(out)+'<figcaption>横轴为原始块号，纵轴为 |IQ| 的分段峰值。绿色为保留块，灰色为剔除位置，橙框标记误判。优先展示有误判的文件，最多显示 32 块。</figcaption></figure>')

def bars(title,items,total,note):
    if not items or not total:return ''
    out=[f'<figure><h3>{escape(title)}</h3><svg viewBox="0 0 864 {33*len(items)+6}" role="img">']
    for i,(key,value) in enumerate(items):
        y=5+33*i
        out.append(f'<text x="0" y="{y+16}">{escape(key)}</text><rect x="158" y="{y}" width="510" height="19" rx="3" fill="#eef2f7"/><rect x="158" y="{y}" width="{510*value/total:.2f}" height="19" rx="3" fill="#168f80"/><text x="852" y="{y+15}" text-anchor="end">{value:,}　{value/total:.2%}</text>')
    return ''.join(out)+'</svg><figcaption>'+escape(note)+'</figcaption></figure>'

def frequencies(folder,s):
    counts=Counter()
    with (folder/'02_文本清洗/关键信息.jsonl').open(encoding='utf8') as inp:
        for line in inp:
            counts.update(k for k in json.loads(line) if k not in ('位置','提示','来源','记录号'))
    return bars('导出记录中最常见的字段',counts.most_common(6),s['实际导出'],'每个字段的占比均以实际导出的记录数为分母，一条记录可以有多个字段。')

def render(folder,res,c,plots=None):
    blocks=[]
    config=[]
    for k,s in res['stats'].items():
        if k=='iq':
            graph=waveform(plots)
            desc='整块判决保留或剔除，未消除信号块中叠加的噪声。'
            if s['已核验']:
                desc+=f'按 {s["已核验"]:,} 个带有效标签的块计算准确率。模型判决后才读取标签。'
            else:desc+='无可用逐块标签或已关闭核验，无法给出准确率。'
            model={'auto':'自动适配','enhanced':'仅 V2.0','base':'仅 V1.0'}[c['model']]
            label={'auto':'自动读取','off':'关闭','labels':'labels','frame_labels':'frame_labels'}[c['label']]
            config.append(f'IQ 采用{model}，门限偏移量 {c["bias"]:g}。采样率 {str(c["fs"])+" Hz" if c["fs"] else "按文件读取"}，块长 {str(c["block"])+" 点" if c["block"] else "按文件读取"}。标签核验{label}。')
        elif k=='text':
            graph=frequencies(folder,s)
            desc='需核对项包括字段冲突、缺失或语义提示，可能与已导出的记录重叠。'
            desc+='整条正确要求所选字段及取值全部相符，按导出筛选前的结果统计。' if '整条准确率' in s else '未提供标准答案，不能用提取比例代替准确率。'
            split={'auto':'自动分段','line':'按行分段','file':'每份文件一条'}[c['split']]
            config.append(f'文本使用{split}。提取范围为{"、".join(c["fields"]) or "全部识别字段"}，必填项为{"、".join(c["required"]) or "无"}。')
        else:
            graph=bars('去重判决分布',[(name,s[name]) for name in ['唯一块','精确副本','相似副本']],s['输入块数'],'按去重输入块数统计。相似副本的输出指向对应保留块。')
            desc='对 IQ 判决保留的块去重。' if c['iq'] else '只核对重复关系，未对输入做信号与噪声分类。'
            desc+='增强模式的相似副本建议按来源和偏移量回查。' if c['method']=='similar' else '精确模式仅归并采样率、块长和采样值均相等的记录。'
            if '判决准确率' in s:desc+='判决准确率按重复与否计算，重复检出率按已知副本数量计算。'
            scope='按批次' if c['mode']=='dup' else ('跨所选文件' if c['scope']=='all' else '按文件')
            config.append(scope+('增强去重。'+'，'.join(f'{k} {v}' for k,v in c['limits'].items())+'。' if c['method']=='similar' else '精确去重。'))
        badges=''.join(f'<div><small>{a}</small><b>{fmt(a,v)}</b></div>' for a,v in s.items())
        blocks.append(f'<section><h2>{TITLES[k]}</h2><article>{badges}</article><p>{desc}</p>{graph}</section>')
    links=''.join(f'<a href="{quote(p.relative_to(folder).as_posix())}">{escape(p.name)}</a>' for p in sorted(folder.glob('*/*.csv')))
    warnings=''.join(f'<li>{escape(x)}</li>' for x in res['warnings'][:20])
    params=''.join(f'<p>{escape(z)}</p>' for z in config)
    note='使用固定仿真样本复测，结果只适用于当前数据和参数。' if c['mode']!='normal' else '使用自选文件或示例数据。'
    name=escape(c['name'])
    (folder/'清洗报告.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{name} · 清洗报告</title>
<style>body{{font:15px/1.7 "Microsoft YaHei",sans-serif;background:#f3f6fa;color:#172f43;margin:0 auto;max-width:960px;padding:34px;overflow-wrap:anywhere}}
h1,h2,h3{{margin:5px 0 10px;line-height:1.4}}h2{{font-size:20px}}h3{{font-size:16px}}section{{background:white;border:1px solid #d9e3e9;padding:22px;border-radius:14px;margin:16px 0;break-inside:avoid}}
article{{display:grid;grid-template-columns:repeat(auto-fit,minmax(136px,1fr));gap:10px}}article div{{background:#f4f8fb;border-radius:8px;padding:10px 13px}}b{{display:block;font:600 22px Arial,"Microsoft YaHei";color:#087763;margin-top:5px}}small,p,figcaption{{color:#51677a}}p{{margin:10px 0 0}}figure{{border-top:1px solid #dae3eb;margin:16px 0 0;padding-top:10px}}figcaption{{font-size:13px}}svg{{width:100%;display:block;margin:8px 0}}text{{fill:#354e65;font-size:14px}}
a{{display:inline-block;margin:6px 15px 6px 0;color:#175c99}}button{{float:right;padding:10px 18px;color:white;background:#1465db;border:0;border-radius:8px;cursor:pointer}}
@page{{size:A4;margin:13mm}}@media print{{button,.resources{{display:none}}body{{padding:0;background:white;font-size:12px;print-color-adjust:exact;-webkit-print-color-adjust:exact}}article{{grid-template-columns:repeat(4,1fr)}}section{{padding:12px}}article div{{padding:7px}}b{{font-size:18px}}}}</style>
<button onclick="window.print()">打印 / 保存 PDF</button><small>数据清洗工作台　·　{res['time']}　·　耗时 {res['elapsed']} 秒</small><h1>{name}</h1>
<p>{note} 各模块分别统计。输入保留原样，IQ 块未拼接。</p>{''.join(blocks)}
<section><h2>配置摘要</h2>{params}</section>
{('<section><h2>运行提示</h2><ul>'+warnings+'</ul><p>最多展示前 20 条。详情请查看运行日志。</p></section>') if warnings else ''}
<section class="resources"><h2>结果文件</h2>{links}<p>输入清单.csv 保存来源和 SHA-256 摘要，完整配置见任务参数.json。工作台历史页可回查逐条记录和波形。</p></section></html>''',encoding='utf8')
