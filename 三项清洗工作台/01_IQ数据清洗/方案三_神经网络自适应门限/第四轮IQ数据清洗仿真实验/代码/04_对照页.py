from pathlib import Path
import sys
from 配置 import ROOT as root
html="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>第四轮 IQ 清洗前后对照</title><style>
*{box-sizing:border-box}body{margin:0;background:#f2f6fa;font:15px "Microsoft YaHei",sans-serif;color:#122f4b;font-variant-numeric:tabular-nums}main{max-width:1250px;margin:0 auto;padding:22px 28px}header,.row,nav,aside{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header,.row{justify-content:space-between}header{margin-bottom:17px}h1{display:inline;margin:0 0 0 13px;font-size:25px}header span{background:#122f4b;color:white;padding:7px 12px;border-radius:7px;font-weight:bold;vertical-align:4px}
a{color:#1458ad;text-decoration:none}a:hover{text-decoration:underline}
nav a{font-size:14px}button,select{font:inherit;cursor:pointer;border:1px solid #cddce9;color:#143355;background:white;border-radius:7px;padding:8px 13px}button:hover,select:hover{background:#edf4ff}section{padding:19px 24px;margin:14px 0;background:white;border:1px solid #d9e4ee;border-radius:13px}
.sub,small{color:#546b81;font-size:13px;line-height:1.65}.sub{margin-top:8px}b{font-weight:650}#overview{font-size:14px}#overview b{color:#145aaa}
h2{font-size:16px;margin:11px 0 7px}h2 span{font-size:13px;font-weight:400;color:#62788d;margin-left:13px}canvas{width:100%;height:73px;display:block;cursor:crosshair}#grid{display:grid;grid-template-columns:repeat(25,minmax(0,1fr));gap:3px;margin-top:9px}#grid button{padding:7px 0;border:none;border-radius:4px;font:bold 14px Arial}#grid .sel{outline:2px solid #102d4e;outline-offset:2px}aside{justify-content:center;font-size:13px;margin-top:15px;gap:18px}aside i{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:6px}
#tick{display:flex;justify-content:space-between;font-size:12px;color:#526a7e;margin-top:6px}#tick span{display:inline-block;flex:1;text-align:center}#tick span:first-child,#tick span:last-child{flex:.5}#tick span:first-child{text-align:left}#tick span:last-child{text-align:right}
#detail{display:grid;grid-template-columns:1fr 1fr 1.2fr 1.3fr 1fr;margin-top:15px;gap:10px}#detail b{display:block;font-size:17px;margin-top:2px}#block{font-size:18px;font-weight:bold}#step{background:#174f97;color:white;border-color:#174f97}#step:hover{background:#123768}
@media(max-width:760px){main{padding:10px}section{padding:13px}#detail{grid-template-columns:repeat(2,1fr)}#grid{gap:2px}#grid button{font-size:10px}h1{font-size:19px}nav{gap:7px}select,button{font-size:13px}aside{gap:8px}#grid button.sel{outline-offset:0}}

#top{display:grid;grid-template-columns:1.1fr 1.1fr 1.1fr 1fr 1fr;gap:10px;background:#102e4a;border-radius:12px;padding:15px 20px;margin:10px 0 16px}
#top div{padding:0 12px;color:#ccdeee;font-size:13px;border-left:1px solid #3d5775}
#top div:first-child{border:none;padding-left:2px}
#top strong{color:white;display:block;font-size:22px;padding-top:4px}
#top div:first-child strong{color:#85efdf}
#jump{max-width:100%;font-size:14px}
#details{margin-bottom:9px}
#overview{font-size:14px}
#grid button{font-size:13px}
#errors{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
a:hover{text-decoration:underline}
@media(max-width:770px){#top{grid-template-columns:repeat(2,1fr);padding:10px}#top div{border:none;padding:0}#choose{max-width:88vw}#jump{max-width:85vw}#grid button{font-size:10px}#detail b{font-size:15px}h1{display:block;margin:9px 0 0}#detail{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style><main>
<header><div><span>方案三 V2.0</span><h1>第四轮 IQ 清洗前后对照</h1></div><nav><a href="output/pdf/第四轮IQ数据清洗仿真报告.pdf">实验报告</a><a href="统计/逐块核验.csv">逐块核验表</a><a href="统计/误判明细.csv">误判明细</a></nav></header><div id="top"></div>
<div class="row"><nav><select id="choose" aria-label="选择输入文件"></select><button id="prev">上一份</button><button id="next">下一份</button></nav><nav><select id="mode" aria-label="误判筛选"><option value="误">V2.0 误判</option><option value="fixed">改正的块</option><option value="new">新增错误</option><option>误删信号</option><option>误留噪声</option></select><button id="step">下一个匹配块</button></nav></div>
<section>
<div class="row"><strong id="title"></strong><div id="overview"></div></div>
<div class="sub" id="info"></div>
<h2>清洗前<span>原始 IQ 幅度包络</span></h2><canvas id="a"></canvas>
<h2>V1.0<span>同批输入下的原版对照</span></h2><canvas id="old"></canvas><h2>V2.0<span>保留原始时间位置，空白表示未导出</span></h2><canvas id="b"></canvas>
<div id="tick"></div><div id="grid"></div><aside id="legend"></aside>
</section><section id="details"><div class="row"><div id="block"></div><nav><a id="raw" download>原始 MAT</a><a id="exported" download>保留块 MAT</a></nav></div>
<div id="detail"></div><div class="sub" id="range"></div></section>
<div id="errors"><b>误判定位</b><select id="jump" aria-label="直接跳转到误判块"></select><a href="统计/保留块索引.csv">保留块索引</a><a href="统计/分信噪比.csv">分信噪比统计</a></div><p><small>点击波形或块号查看判决。色块按 V2.0判断标注。得分高于对应门限时保留，门限不是概率。标签仅用于事后核验。所有文件均为本地合成数据。</small></p>
</main>
<script>
const D=__DATA__,el=id=>document.getElementById(id),colors={'正确保留':'#007768','正确剔除':'#d9e3ed','误删信号':'#b33b33','误留噪声':'#aa5d05'};

const all=D.flatMap(z=>z.rows),n=all.length,kept=all.filter(z=>z.p).length,miss=all.filter(z=>z.y&&!z.p).length,over=all.filter(z=>!z.y&&z.p).length;
el('top').innerHTML=[['全轮准确率',((n-miss-over)*100/n).toFixed(2)+'%'],['总输入 / 文件',n.toLocaleString()+' 块 / '+D.length+' 份'],['保留 / 剔除',kept+' / '+(n-kept)],['误删信号',miss+' 块'],['误留噪声',over+' 块']].map(a=>'<div>'+a[0]+'<strong>'+a[1]+'</strong></div>').join('');
el('jump').add(new Option('查看全部 '+(miss+over)+' 处误判',''));
D.forEach((f,i)=>f.rows.forEach((r,j)=>{if(r.p!==r.y)el('jump').add(new Option(f.id+'   /   第 '+r.i+' 块   ·   '+r.v+'   ·   '+f.name+'   '+f.db+' dB',i+','+j))}));
el('jump').onchange=e=>{if(e.target.value)openFile(...e.target.value.split(',').map(Number))};
let fi=D.findIndex(f=>f.id==='B2_F17'),idx=5;
if(fi<0){fi=0;idx=0}

const sign=x=>(x>0?'+':'')+x+' dB', fmt=x=>Math.abs(x)>10000?x.toExponential(4):x.toFixed(4);
D.forEach((f,i)=>el('choose').add(new Option(f.id+'   ·   '+f.name+'   /   '+sign(f.db)+'   /   第 '+f.rep+' 组',i)));
function draw(){
const f=D[fi],z=f.rows,peak=Math.max(...z.flatMap(r=>r.amp))*1.05;
['a','old','b'].forEach((id,after)=>{
const c=el(id),w=c.clientWidth,h=c.clientHeight,bw=w/25,q=window.devicePixelRatio||1;
c.width=w*q;c.height=h*q;const g=c.getContext('2d');g.scale(q,q);
z.forEach((r,i)=>{
const x=i*bw;g.fillStyle=i%2?'#f9fbfd':'#f0f5fa';g.fillRect(x,0,bw,h);
if(!after||(after===1?r.old:r.p)){g.fillStyle=after===2?'#008070':after?'#69819e':'#2a64bb';g.beginPath();g.moveTo(x,h);r.amp.forEach((v,k)=>g.lineTo(x+(k+.5)*bw/r.amp.length,h-h*v/peak));g.lineTo(x+bw,h);g.closePath();g.fill()}
if(i===idx){g.lineWidth=2;g.strokeStyle='#122f4b';g.strokeRect(x+1,1,bw-2,h-2)}
});});}
function show(){
const f=D[fi],z=f.rows,v=z[idx],ms=1000*f.n/f.fs,num=z.filter(r=>r.p).length,bad=z.filter(r=>r.p!==r.y).length;
el('choose').value=fi;el('jump').value=v.p!==v.y?fi+','+idx:'';
el('title').textContent=f.id+'   '+f.name+'   /   '+sign(f.db)+'   /   第 '+f.rep+' 组';
el('overview').innerHTML='本文件 25 块　V2.0 保留 '+num+'　剔除 '+(25-num)+'　误判 '+bad+'　V1.0 '+(100-4*z.filter(r=>r.old!==r.y).length)+'%　<b>V2.0 '+(100-4*bad)+'%</b>';
el('info').textContent='采样率 '+f.fs.toLocaleString()+' Hz　每块 '+f.n.toLocaleString()+' 点　块长 '+Number(ms.toFixed(5))+' ms';
el('tick').innerHTML=Array.from({length:6},(_,j)=>'<span>'+Number((j*ms*5).toFixed(3))+(j===5?' ms':'')+'</span>').join('');
el('grid').replaceChildren(...z.map((r,i)=>{let b=document.createElement('button');b.textContent=i+1;b.title='第 '+(i+1)+' 块 · '+r.v;b.style.background=colors[r.v];b.style.color=r.v==='正确剔除'?'#18364e':'white';if(i===idx)b.className='sel';b.onclick=()=>{idx=i;show()};return b}));
el('legend').innerHTML=Object.keys(colors).map(k=>'<span><i style="background:'+colors[k]+'"></i>'+k+' '+z.filter(r=>r.v===k).length+'</span>').join('');
el('block').innerHTML='第 '+v.i+' 块　<span style="color:'+(v.v==='正确剔除'?'#526a7e':colors[v.v])+'">'+v.v+'</span>';
el('detail').innerHTML=[['循环谱得分 S',fmt(v.s)],['V1.0 门限',fmt(v.t0)],['V2.0 等效门限',fmt(v.t)],['V1.0 → V2.0',(v.old?'保留':'剔除')+' → '+(v.p?'保留':'剔除')],['生成器真值',v.y?'含信号':'纯噪声']].map(a=>'<div><small>'+a[0]+'</small><b>'+a[1]+'</b></div>').join('');
el('range').textContent='原始时间 '+Number((ms*idx).toFixed(5))+' 至 '+Number((ms*(idx+1)).toFixed(5))+' ms　采样区间 ['+f.n*idx+', '+f.n*(idx+1)+')　'+(v.p?'保留原始 IQ 样值，已独立导出。':'该块未导出，可从原始 MAT 查回。');
el('raw').href=f.src;el('exported').hidden=!v.p;el('exported').href=v.dest||'#';
draw()}
function openFile(i,k=0){fi=(i+D.length)%D.length;idx=k;show()}
el('choose').onchange=e=>openFile(+e.target.value);el('prev').onclick=()=>openFile(fi-1);el('next').onclick=()=>openFile(fi+1);
el('step').onclick=()=>{const m=el('mode').value;for(let j=1;j<=D.length*25;j++){const n=(fi*25+idx+j)%(D.length*25),k=Math.floor(n/25);let q=D[k].rows[n%25];if(m==='fixed'?(q.old!==q.y&&q.p===q.y):m==='new'?(q.old===q.y&&q.p!==q.y):q.v.startsWith(m)){openFile(k,n%25);break}}};
for(const id of ['a','old','b'])el(id).onclick=e=>{idx=Math.min(24,Math.floor(e.offsetX*25/el(id).clientWidth));show()};
window.addEventListener('resize',draw);show()</script></html>"""
(root/'第四轮清洗前后对照.html').write_text(html.replace('__DATA__',(root/'统计/绘图数据.json').read_text('utf8')),encoding='utf8')
