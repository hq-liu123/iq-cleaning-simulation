'use strict';
const $=id=>document.getElementById(id), esc=s=>String(s??'').replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
const clone=structuredClone, names={iq:'IQ 数据清洗',text:'文本清洗',dup:'冗余数据清洗'}, labels={iq:'IQ 清洗',text:'文本提取',dup:'信号去重'};
const paths={
 sliders:'M4 6h4m4 0h8M4 12h10m4 0h2M4 18h6m4 0h6M8 4h4v4H8zM14 10h4v4h-4zM10 16h4v4h-4z',
 chart:'M3 3v18h18M7 16v-5m5 5V6m5 10v-8', clock:'M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3 2',
 flask:'M9 3h6m-5 0v7L4 20q0 1 1 1h14q1 0 1-1L14 10V3M7 15h10',book:'M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2q-2 1-2 3m0 3h.01',
 exit:'M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5',folder:'M3 5h7l2 2h9v13H3zM3 10h18',
 iq:'M2 10v4m4-8v12m4-16v20m4-15v10m4-13v16m4-10v4',text:'M5 2h10l4 4v16H5zM14 2v5h5M8 11h8m-8 4h8m-8 3h5',
 dup:'m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',play:'M7 4v16l13-8z',plus:'M12 5v14M5 12h14',
 x:'M6 6l12 12M18 6 6 18',down:'M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4',refresh:'M3 11a9 9 0 1 1 2 7M3 5v6h6',
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6',check:'M4 12l5 5L20 6',save:'M4 3h13l4 4v14H4zM8 3v7h8V3M8 21v-7h9v7'
};
const icon=k=>`<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const btn=(act,title,ico='',cls='',attrs='')=>`<button type="button" data-act="${act}" class="${cls}" ${attrs}>${ico?icon(ico):''}${esc(title)}</button>`;
const fmt=(k,v)=>v==null?'—':/率$|F1$|占比$/.test(k)?(v*100).toFixed(2)+'%':typeof v==='number'?v.toLocaleString('zh-CN'):esc(v);
const tag=(txt,cls='')=>`<span class="tag ${cls}">${esc(txt)}</span>`;
const title=(h,p,a='')=>`<div class="title"><div><h1>${esc(h)}</h1><p>${esc(p)}</p></div><div class="actions">${a}</div></div>`;
const head=(ico,h,a='')=>`<div class="cardhead"><h2>${icon(ico)}${esc(h)}</h2>${a}</div>`;
const hint=(text,cls='')=>`<div class="hint ${cls}">${text}</div>`;
const baseName=v=>v.replace(/[\\\/]+$/,'').split(/[\\\/]/).pop();
let data,c,page='setup',tab='iq',current=null,run=null,result=null,kind='iq',bench='iq',pageRows=[],filters={},plot=0,offset=0,seq=0,timer,watching=false,plotStart=0;
const token=document.querySelector('meta[name=session]').content;
async function api(cmd,d={}){
 let r=await fetch('/api/'+cmd,{method:'POST',headers:{'X-Session':token,'Content-Type':'application/json'},body:JSON.stringify(d)});
 let body=await r.json();if(!r.ok)throw Error(body.error||'请刷新工作台重试');return body.value;
}
const showError=e=>{console.error(e);toast(e.message||'操作未完成')};
function toast(s){$('toast').textContent=s;$('toast').className='show';clearTimeout(timer);timer=setTimeout(()=>$('toast').className='',4400)}
function modal(t,body,action=''){
 $('inside').innerHTML=`<div class="between"><h2>${esc(t)}</h2>${btn('close','','x','quiet','aria-label="关闭"')}</div>${body}${action?'<div class="pager">'+action+'</div>':''}`;
 if(!$('modal').open)$('modal').showModal()
}
function view(k,html,footer=''){
 page=k;document.querySelectorAll('nav button').forEach(v=>v.classList.toggle('active',v.dataset.act===k));
 $('main').className=footer?'pad':'';$('main').innerHTML=html;$('bottom').innerHTML=footer;
 $('crumb').innerHTML='工作区　/ <strong>'+({setup:'任务配置',bench:'仿真复测',result:'结果分析',history:'任务记录'})[k]+'</strong>';
}
function check(k,label,cls=''){return `<label class="check"><input type="checkbox" class="${cls}" data-key="${k}" ${c[k]?'checked':''}>${esc(label)}</label>`}
function field(key,label,placeholder='',type='text',attrs=''){
 let v=key.startsWith('limits.')?c.limits[key.slice(7)]:c[key];
 return `<label class="field"><span>${esc(label)}</span><input data-key="${key}" type="${type}" value="${esc(v)}" placeholder="${esc(placeholder)}" ${attrs}></label>`
}
const select=(k,label,options)=>`<label class="field"><span>${label}</span><select data-key="${k}">${Object.entries(options).map(([a,b])=>`<option value="${a}" ${String(c[k])===a?'selected':''}>${b}</option>`).join('')}</select></label>`;
const area=(k,h)=>`<textarea data-key="${k}" rows="3" placeholder="${esc(h)}">${esc(c[k])}</textarea>`;
function tabs(keys,on,prefix){return `<div class="tabs">${keys.map(k=>btn(prefix+':'+k,labels[k],'',k===on?'active':'')).join('')}</div>`}
function files(k){
 const mat=k==='mats',list=c[k];
 return `<div class="source"><div class="between"><h3>${mat?'IQ 文件':'说明与标签'} ${list.length?tag(list.length+' 项'):''}</h3><div class="row">${list.length?btn('clear:'+k,'清空','','link'):''}${btn('paths:'+k,'输入路径','','link')}</div></div>
 <div class="box">${btn('choose:'+k,'选择文件','plus')+btn('dir:'+k,'文件夹','folder')}<small>${mat?'MAT · 可多选':'TXT / CSV / JSON 等'}</small></div>
 <div class="files">${list.map((s,i)=>`<div class="file" title="${esc(s)}">${icon('text')}<span>${esc(baseName(s))}</span>${btn('remove:'+k+':'+i,'','x','quiet','aria-label="移除"')}</div>`).join('')}</div>
 ${mat?'':`<details ${c.paste?'open':''}><summary>直接粘贴文本</summary>${area('paste','说明、标签或备注，多条记录可用空行分隔')}</details>`}</div>`
}
function chips(k){
 return `<div class="chips">${data.fields.filter(f=>k==='fields'||!c.fields.length||c.fields.includes(f)).map(f=>btn('chip:'+k+':'+f,f,'',c[k].includes(f)?'active':'')).join('')}</div>`
}
function settings(k){
 if(k==='iq')return select('model','判决模型',{auto:'方案三 V2.0 · 自动适配',enhanced:'仅使用 V2.0 · 不兼容时报错',base:'方案三 V1.0 · 基础门限'})+
 field('bias','门限偏移量','0','number','step="0.1"')+
 '<p>得分大于模型门限加偏移量时保留。调高会剔除更多块，调低会保留更多块。默认值为 0。</p>'+
 sampling()+select('label','核验标签',{auto:'自动读取 labels / frame_labels',labels:'固定使用 labels',frame_labels:'固定使用 frame_labels',off:'不读标签'})+
 check('invert','反转二值标签，0 表示含信号，1 表示噪声')+
 hint('默认 0 为噪声，1 或 2 为信号。没有有效标签时只给出判决。自动模式遇到未覆盖的采样率和块长，会回退至 V1.0。');
 if(k==='text')return select('split','自由文本分段方式',{auto:'自动识别文件、帧号和段落',line:'每个非空行一条记录',file:'整个文件一条记录'})+
 `<div class="between"><h3>提取字段</h3>${btn('allfields',c.fields.length?'恢复全部':'全部字段','','link')}</div><p>未指定时保留全部识别字段，点击选择可限定范围。</p>${chips('fields')}
 <details id="req"><summary>必填检查 · 已选 ${c.required.length} 项</summary>${chips('required')}<p>缺项会进入需核对清单。</p></details>
 <details id="ignore"><summary>忽略包含指定词的行</summary>${area('ignore','每行一个关键词，仅用于 TXT、MD、LOG')}<p>匹配整行将被跳过，注意避免删掉同一行的关键信息。</p></details>
 <div class="stack" style="margin-top:16px">${check('raw','在明细中保留原文和提取依据')+check('cleanOnly','仅导出无提示记录')}</div>`+hint('人工标注与模型预测分别保留。文件名唯一匹配时生成文本与 IQ 关联表。清洗结果不会用于 IQ 模型判决。');
 const exact=c.method==='exact';
 return select('method','去重方式',{similar:'增强去重 · 精确匹配 + 相似比较',exact:'精确去重 · 逐点相等'})+
 (page==='bench'?'':select('scope','比较范围',{all:'所有所选文件之间',file:'仅在每份文件内部'}))+
 (!c.iq&&page!=='bench'?sampling():'')+
 (exact?hint('同采样率、同长度并且复数采样逐点相等才归并。需要保留独立采集的相似波形时建议使用。'):
 `<div class="grid2">${Object.entries(data.limits).map(([key,[v,lo,hi,step]])=>field('limits.'+key,key,'','number',`min="${lo}" max="${hi}" step="${step}"`)).join('')}</div>`+
 hint('先筛选频谱相似的候选块，再比较时移对齐后的整体、分段和细节相关性。调高相关性门限会减少相似归并。最少点数以下只做精确匹配。'));
}
function sampling(){return `<div class="grid2" style="margin-top:13px">${field('fs','采样率 Hz','从文件读取','number','min="0.000001"')+field('block','每块采样点数','从文件读取','number','min="2"')}</div><p style="margin-top:-6px;margin-bottom:12px">填写后覆盖文件参数。修改块长将影响标签核验，不整除时报错，不截断尾部。</p>`}
function options(){
 return `<div class="card">${head('save','输出设置')}
 ${field('name','任务名称','自动命名')}<div class="row"><input aria-label="输出目录" data-key="out" value="${esc(c.out)}" placeholder="默认保存到工作台的运行结果目录">${btn('pickout','更改','folder')}</div>
 <div class="checks" style="margin-top:16px">${(c.iq||c.dup)&&!(page==='bench'&&bench==='dup')?check('export','导出保留块 MAT'):''}${c.iq?check('removed','另存剔除块 MAT'):''}${page!=='bench'?check('skip','跳过异常文件并记录原因'):''}</div><p style="margin-top:10px">每次运行新建独立目录，原文件不变。自定义输出时，工作台仍在本机保留查询索引和参数。</p></div>`
}
function bottom(){
 const n=Object.keys(names).filter(k=>c[k]).length;
 return `<div class="between"><div><span class="label">${page==='bench'?'使用存档样本复测':'已启用 '+n+' 项清洗'}</span><small>${c.iq&&c.dup?'IQ 判决后只对保留块去重。':''} ${c.iq||c.dup?'每块独立保存，不拼接。':'按记录提取，原文件不变。'}</small></div><div class="actions">${(page==='setup'?btn('inspect','检查输入','check','',n?'':'disabled'):'')+btn('profile','参数方案','save')+btn(run?'result':'start',run?'查看进度':page==='bench'?'开始复测':'开始清洗','play','blue',n?'':'disabled')}</div></div>`
}
function panel(keys){
 return `<section class="card" id="settings">${head('sliders','清洗参数',btn('reset','恢复默认值','refresh','link'))}
 ${keys.length>1?tabs(keys,tab,'tab'):''}<div id="params">${keys.length?settings(tab):'<p>先启用一个模块。</p>'}</div></section>`
}
function setup(){
 page='setup';c.mode='normal';
 const enabled=Object.keys(names).filter(k=>c[k]);if(!enabled.includes(tab))tab=enabled[0]||'iq';
 let cards=Object.keys(names).map((k,i)=>`<label class="module ${k} ${c[k]?'on':''}"><div class="symbol">${icon(k)}</div><div class="words"><h3>${names[k]}</h3><small>${['循环谱与自适应门限','说明与标签提取','精确与相似去重'][i]}</small></div><input data-key="${k}" aria-label="${names[k]}" type="checkbox" class="switch" ${c[k]?'checked':''}></label>`).join('');
 let left=`<section class="card">${head('folder','输入数据',check('recursive','包含子目录'))}
 ${c.iq||c.dup?files('mats'):''}${c.text?files('docs'):''}${enabled.length?'':'<p>请选择需要清洗的内容。</p>'}</section>`;
 view('setup',title('新建清洗任务','单独使用任一模块，或将三项清洗放在同一次任务中。',btn('new','清空配置','refresh','quiet')+btn('demo','载入示例','flask'))+
 `<div class="modules">${cards}</div><div class="split"><div class="stack">${left+options()}</div>${panel(enabled)}</div>`,bottom())
}
function benchmark(){
 page='bench';tab=c.mode=bench;for(let k in names)c[k]=k===bench;
 const grids=Object.keys(names).map((k,i)=>`<div tabindex="0" role="button" data-act="benchset:${k}" class="card ${k} ${k===bench?'active':''}"><div class="between"><div class="symbol">${icon(k)}</div>${tag(bench===k?'已选择':'选择复测',bench===k?'':'gray')}</div><h2>${names[k]}</h2><p>${['第四轮 · 120 份 MAT','V4.2 · 10 类模拟文本','3 批独立的变换副本'][i]}</p><b>${['3,000 块','50,000 条','60,000 块'][i]}</b></div>`).join('');
 const l=`<div class="stack"><section class="card">${head('flask','复测范围')}
 ${bench!=='text'?select('batch','批次',{0:'全部三批',1:'仅第 1 批',2:'仅第 2 批',3:'仅第 3 批'}):'<p>固定使用最终测试集。选择字段会同时限定答案范围，改变分段后若原文无法对应将停止核验。</p>'}
 <p>${({iq:'模型只读波形、采样率和块长，给出判决后再对照标签。开启保留块导出会占用额外磁盘空间。',text:'比较字段集合和取值，同时给出整条准确率和字段 F1。核验发生在导出筛选前。',dup:'每批单独检测，不跨批次匹配。输出逐块判决和重复映射，不额外生成六万个 MAT。'})[bench]}</p>
 ${hint('这是对已有仿真数据的复测。更改参数后，结果不可作为新数据上的盲测成绩。')}</section>${options()}</div>`;
 view('bench',title('仿真复测','IQ 与去重全量复测需解压对应样本包。文本复测数据已包含在 Windows 主包内。',btn('manual','查看原实验','book'))+`<div class="benchgrid">${grids}</div><div class="split">${l}${panel([bench])}</div>`,bottom())
}
function drawConfig(){page==='bench'?benchmark():setup()}

function loading(m){
 const id=m.id;
 view('result',title(m.name,'任务开始于 '+m.time,btn('log:'+id,'运行日志','text')+btn('folder:'+id,'结果目录','folder'))+
 `<div class="card"><div class="between"><h2 id="stage">正在清洗</h2><b id="percent"></b></div><div class="progress"><div id="progress"></div></div><p id="message"></p><div class="pager">${btn('cancel:'+id,'取消任务','','danger')}</div></div>`);
 paint(m);
}
function paint(m){
 if(!$('progress'))return;
 $('progress').style.width=(m.pct||0)+'%';$('percent').textContent=(m.pct||0)+'%';$('message').textContent=m.message
}
async function watch(){
 if(watching)return;watching=true;
 try{
 while(run){
    let m=await api('status',{id:run.id});
    if(m.status!=='running'){
        run=null;current=m.id;
        if(page==='result'&&$('progress'))await showJob(m.id);
        else{toast(m.status==='done'?'清洗完成，进入结果分析查看':'任务已停止');if(page==='history')await historyPage();if($('bottom').innerHTML)$('bottom').innerHTML=bottom()}
        break
    }
    run=m;paint(m);await new Promise(r=>setTimeout(r,650));
 }
 }catch(e){showError(e);setTimeout(watch,2500)}finally{watching=false}
}
function empty(titleText,tip){view('result',`<div class="card empty"><h2>${titleText}</h2><p>${tip}</p>${btn('setup','去配置任务','sliders','blue')}</div>`)}
async function showJob(id){
 if(!id){empty('还没有运行记录','载入示例或选择自己的数据后，即可查看分析结果。');return}
 const m=await api('status',{id});current=id;
 if(m.status==='running'){run=m;loading(m);watch();return}
 if(m.status!=='done'){
    view('result',title(m.name,m.time,btn('log:'+id,'运行日志','text')+btn('folder:'+id,'结果目录','folder'))+
    `<div class="card"><h2>${m.status==='cancelled'?'任务已取消':'本次任务未完成'}</h2>${hint(esc(m.message),'warn')}<p>已写入的部分结果不参与完整任务统计。重新运行将另建一个目录。</p><br>${btn('reuse:'+id,'修改参数后重试','refresh','blue')}</div>`);return
 }
 result=await api('result',{id});kind=Object.keys(result.stats)[0];renderResult();
}
function renderResult(){
 filters={};offset=0;plot=0;plotStart=0;
 const s=result.stats[kind]; const id=result.job.id;
 const metric=Object.entries(s).map(([k,v])=>`<div class="metric ${['误留','误删','漏删'].includes(k)&&v?'err':''}"><small>${k}</small><b>${fmt(k,v)}</b></div>`).join('');
 const note=kind==='iq'?(s.已核验?'仅按有有效标签的 '+s.已核验+' 块计算准确率，标签不参与判决。':'没有可用的逐块标签，未计算准确率。'):kind==='text'?'需核对项含冲突、缺失或语义提示，不能直接视为提取错误。'+(result.mode==='text'?' 以选定字段在导出前的值核验。':' 外部说明没有标准答案，不计算准确率。'):'重复占比为检测出的副本数除以总块数。'+(result.mode==='dup'?' 判决准确率按重复与否计算，误配另列。':' 建议核对相似副本的来源和映射。');
 const warnings=result.warnings.length?`<details><summary>查看 ${result.warnings.length} 条运行提示</summary><pre>${esc(result.warnings.join('\n'))}</pre></details>`:'';
 const actions=btn('compare:'+id,'任务对比','chart')+btn('reuse:'+id,'复用配置','refresh')+btn('report:'+id,'打开报告','text')+btn('folder:'+id,'结果目录','folder','blue');
 view('result',title(result.name,`${result.time}　·　耗时 ${result.elapsed} 秒　·　${result.mode==='normal'?'自选数据':'仿真复测'}`,actions)+
 `<div class="stack"><section class="card">${tabs(Object.keys(result.stats),kind,'kind')}${head(kind,names[kind],btn('log:'+id,'运行日志','','link'))}<div class="metrics">${metric}</div><p>${note}</p>${warnings}</section>
 <div id="viz"></div><div class="card">${head('text',kind==='text'?'文本提取明细':kind==='dup'?'重复映射与保留记录':'逐块判决',tag('点击行查看详情','gray'))}
 <div class="filters"><input id="find" placeholder="搜索文件名、编号或记录内容"><select id="state" aria-label="筛选结果"><option value="">全部状态</option>${({iq:['保留','剔除'],text:['已提取','需核对'],dup:['保留','精确副本','相似副本']})[kind].map(x=>'<option>'+x+'</option>').join('')}</select>
 ${kind==='iq'?'<label class="check"><input type="checkbox" id="onlyfile">仅当前文件</label>':''}
 ${(kind==='iq'&&s.已核验)||result.mode==='dup'||result.mode==='text'?'<label class="check"><input type="checkbox" id="bad">仅错误</label>':''}
 ${btn('search','筛选','','blue')}</div><div id="records"></div></div></div>`)
 drawPlot();getPage().catch(showError)
}
function drawPlot(){
 if(kind==='text'||(kind==='dup'&&!result.pairs.length)){$('viz').hidden=true;return}
 const iq=kind==='iq';const list=iq?result.plots:result.pairs;
 const f=list[plot];let chart='';
 const opts=list.map((p,i)=>`<option value="${i}" ${i===plot?'selected':''}>${esc(iq?p.id+' · '+p.name:'第 '+p.id+' 块 → 第 '+p.to+' 块 · '+p.why)}</option>`).join('');
 if(iq){
 const L=65,W=928,z=f.data.slice(plotStart,plotStart+50),dx=W/z.length;
 let high=Math.max(...z.map(a=>Math.max(...a[5])),1e-15);
 for(let k=0;k<2;k++){
    const floor=112+133*k;
    chart+=`<text x="0" y="${floor-43}" font-size="13" fill="#536e86">${k?'清洗后':'清洗前'}</text><path stroke="#cfdce9" d="M65 ${floor}h${W}"/>`;
    z.forEach(([id,keep,state,s,t,v],j)=>{
      const x=L+j*dx,color=!k?'#3779dc':keep?'#0b987c':'#becbda',bad=['误删','误留'].includes(state);
      chart+=`<g data-act="point:${plotStart+j}"><title>${esc('块 '+id+' · '+state+' · 得分 '+s.toFixed(4)+' · 门限 '+t.toFixed(4))}</title><rect x="${x+.5}" y="${floor-99}" width="${dx-1}" height="98" fill="${k&&!keep?'#f0f3f6':k?'#e5f7f2':'#edf5ff'}" stroke="${bad?'#e09445':'none'}"/>`;
      if(!k||keep){
        const xy=v.map((a,i)=>(x+dx*i/v.length).toFixed(2)+','+(floor-a/high*92).toFixed(2)).join(' ');
        chart+=`<polygon points="${x},${floor} ${xy} ${x+dx-.6},${floor}" fill="${color}" opacity=".77"/>`
      }
      chart+='</g>';
      if(k&&(z.length<27||j%5===0))chart+=`<text x="${x+dx/2}" y="262" font-size="11" text-anchor="middle" fill="#5d7185">${id}</text>`;
    });
 }
 chart=`<div class="between wrap"><small>${f.model}　·　${f.fs.toLocaleString()} Hz　·　每块 ${f.n.toLocaleString()} 点　·　共 ${f.data.length} 块</small><div class="legend"><span style="--col:#0b987c">保留</span><span style="--col:#c9d4e1">剔除</span><span style="--col:#df9240">误判边框</span></div></div>
 <svg class="wave" viewBox="0 0 1000 276">${chart}</svg><div class="between wrap"><small>纵轴为 |IQ| 分段峰值，横轴为原始块号。点击波形查看判决，不拼接。</small>${f.data.length>50?`<div class="actions compact">${btn('plotprev','上一段','','',plotStart?'':'disabled')+btn('plotnext','下一段','','',plotStart+50>=f.data.length?'disabled':'')}</div>`:''}</div>`;
 }else{
 const H=Math.max(1e-15,...f.a,...f.b);
 chart=`<div class="legend"><span style="--col:#2567d6">副本 #${f.id}</span><span style="--col:#069d80">保留块 #${f.to}</span></div>
 <svg class="wave" viewBox="0 0 1000 185">${[f.a,f.b].map((vals,i)=>`<polyline fill="none" stroke="${i?'#069d80':'#2567d6'}" stroke-width="2.2" stroke-dasharray="${i?'5,3':'none'}" points="${vals.map((v,j)=>(5+j*985/(vals.length-1))+','+(178-v*165/H)).join(' ')}"/>`).join('')}</svg><p>原始幅值包络，未对齐。${f.corr!==''?'相关值 '+f.corr+'，偏移 '+f.lag+' 点。':'精确副本逐点相同。'} 展示前 30 对，完整映射见结果表。</p>`;
 }
 $('viz').innerHTML=`<div class="card">${head('chart',iq?'清洗前后对照':'副本与保留块对照',iq?btn('trial','试调门限','sliders'):'')}<label class="field"><select id="plotSelect" aria-label="选择对照数据">${opts}</select></label>${chart}</div>`;
}
function info(row){
 return '<dl>'+Object.entries(row).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${v===null||v===''?'—':esc(typeof v==='object'?JSON.stringify(v,null,2):v)}</dd>`).join('')+'</dl>'
}
async function getPage(){
 let id=++seq;
 const f={...filters,kind,offset,id:result.job.id};
 if($('onlyfile')?.checked)f.doc=result.plots[plot].id;
 const q=await api('rows',f);if(id!==seq||!$('records'))return;
 offset=q.offset;pageRows=q.items;
 let cols=kind==='iq'?['文件编号','块号','判决','核验','得分','门限','余量','模式']:kind==='text'?['记录号','来源','位置','字段','提示','已导出']:['编号','文件','块号','判定','最终编号','相关值','偏移点数'];
 if(kind!=='iq'&&result.mode!=='normal')cols.push('核验');
 const value=(k,r)=>{
    let v=r[k];if(v===''||v==null)return '—';
    if(k==='来源')return esc(baseName(v));
    if(k==='字段')return esc(Object.entries(v).map(([a,b])=>a+' '+b).join(' · ')||'无');
    if(['判决','判定','核验'].includes(k))return tag(v,['不符','误删','误留','误配','漏删'].includes(v)?'bad':v==='保留'||v==='正确'?'good':'gray');
    return typeof v==='number'&&!Number.isInteger(v)?v.toFixed(4):esc(v);
 };
 const grid=`<div class="table"><table><thead><tr>${cols.map(k=>'<th>'+k+'</th>').join('')}</tr></thead><tbody>${pageRows.map((r,i)=>`<tr data-act="detail:${i}" class="detail" tabindex="0">${cols.map(k=>'<td>'+value(k,r)+'</td>').join('')}</tr>`).join('')}</tbody></table></div>`;
 $('records').innerHTML=(q.n?grid:hint('没有符合筛选条件的记录。'))+
 `<div class="pager"><small>共 ${q.n.toLocaleString()} 条　${q.n?offset+1:0}–${offset+pageRows.length}</small>${btn('prev','上一页','','',offset?'':'disabled')+btn('next','下一页','','',offset+30<q.n?'':'disabled')}</div>`
}
async function historyPage(){
 const jobs=await api('jobs');data.jobs=jobs;
 const cols=['任务名称','开始时间','模块','状态','操作'];
 let grid=`<div class="table"><table><thead><tr>${cols.map(k=>'<th>'+k+'</th>').join('')}</tr></thead><tbody>${jobs.map(j=>`<tr><td>${esc(j.name)}</td><td>${j.time}</td><td>${j.modules.map(k=>tag(labels[k],'gray')).join(' ')}</td><td>${tag(({done:'已完成',running:'运行中',cancelled:'已取消',failed:'未完成'})[j.status],j.status==='done'?'good':j.status==='failed'?'bad':'')}</td><td class="compact">${btn('view:'+j.id,'查看','','link')+btn('reuse:'+j.id,'复用','','link')+btn('folder:'+j.id,'目录','','link')}</td></tr>`).join('')}</tbody></table></div>`;
 view('history',title('任务记录','每次运行保留独立的参数、结果和日志，可复用配置重新运行。',btn('history','刷新','refresh')+btn('setup','新建任务','plus','blue'))+`<div class="card">${jobs.length?grid:'<p>尚无清洗记录。</p>'}</div>`)
}

let work,tests;
function setConfig(cfg){
 c=cfg;
 if(c.mode==='normal'){work=c;tab=Object.keys(names).find(k=>c[k])||'iq';setup()}
 else{tests=c;bench=c.mode;benchmark()}
 window.scrollTo(0,0)
}
async function action(act){
 const [a,k,i]=act.split(':');
 const close=()=>$('modal').close();
 switch(a){
 case 'setup':c=work;setup();break;
 case 'bench':c=tests;benchmark();break;
 case 'benchset':bench=k;benchmark();break;
 case 'history':await historyPage();break;
 case 'result':await showJob(run?.id||current||(await api('jobs'))[0]?.id);break;
 case 'close':close();break;
 case 'openStore':case 'manual':await api(a);break;
 case 'tab':tab=k;drawConfig();break;
 case 'clear':c[k]=[];drawConfig();break;
 case 'remove':c[k].splice(Number(i),1);drawConfig();break;
 case 'choose':case 'dir':case 'pickout':{
    const target=c;
    const choices=await api('pick',{type:a==='choose'?k:'dir'});
    if(!choices.length)break;
    if(a==='pickout')target.out=choices[0];
    else target[k]=[...new Set([...target[k],...choices])];
    if(c===target&&['setup','bench'].includes(page))drawConfig();break
 }
 case 'paths':modal('文件或文件夹路径',`<p>每行一个完整路径，修改后会替换本组选择。</p><textarea id="paths" rows="6" placeholder="D:\数据\样本">${esc(c[k].join('\n'))}</textarea>`,btn('usepaths:'+k,'应用','','blue'));break;
 case 'usepaths':c[k]=[...new Set($('paths').value.split(/\r?\n/).map(v=>v.trim().replace(/^"|"$/g,'')).filter(Boolean))];close();drawConfig();break;
 case 'demo':if(!data.demo){toast('未找到第四轮仿真索引，请检查 01 模块目录');break}modal('载入一组示例','<p>示例使用独立结果目录，原始资料不会改变。载入后可以调整参数，再点击开始清洗。</p><div class="stack" style="margin-top:18px">'+
    btn('sample:all','三项联动 · IQ 文件与说明','iq')+btn('sample:dup','去重对照 · 4 个含副本的块','dup')+btn('sample:text','文本提取 · 4 条交接备注','text')+'</div>');break;
 case 'sample':{
    const d=data.demo,opts=k==='all'?{name:'联合示例 · '+(25*d.mats.length)+' 块 IQ',mats:d.mats,docs:d.docs,paste:d.paste}:k==='text'?{name:'文本提取示例',iq:false,dup:false,docs:d.docs}:{name:'相似副本示例',iq:false,text:false,mats:[d.tiny]};
    close();setConfig({...clone(data.defaults),...clone(opts)});break
 }
 case 'new':modal('清空当前设置？','已保存的任务不会受到影响。',btn('confirmnew','清空','','blue'));break;
 case 'confirmnew':close();setConfig(clone(data.defaults));break;
 case 'reset':{
    const keys={iq:['model','bias','fs','block','label','invert'],text:['split','fields','required','ignore','raw','cleanOnly'],dup:['method','scope','limits',...(!c.iq?['fs','block']:[])]};
    for(const name of keys[tab])c[name]=clone(data.defaults[name]);
    drawConfig();toast('已恢复当前模块的默认参数');break
 }
 case 'allfields':c.fields=[];drawConfig();break;
 case 'chip':{
    c[k]=c[k].includes(i)?c[k].filter(x=>x!==i):[...c[k],i];
    if(c.fields.length)c.required=c.required.filter(x=>c.fields.includes(x));
    drawConfig();if(k==='required')$('req').open=true;break
 }
 case 'profile':modal('参数方案',`<p>保存启用模块、算法参数和导出选项。方案文件不含输入路径和粘贴的文本。读取方案保留当前选择的输入文件。</p>
 <div class="stack" style="margin-top:18px">${btn('download','导出 JSON 参数','down')+btn('upload','读取 JSON 参数','upload')}<input type="file" id="configFile" accept=".json" hidden></div>`);break;
 case 'download':{
    const opts=clone(c);for(const key of ['mats','docs','paste','out','name','mode'])delete opts[key];
    const url=URL.createObjectURL(new Blob([JSON.stringify({format:'IQStudio1',options:opts},null,2)],{type:'application/json'}));
    let link=document.createElement('a');link.href=url;link.download='清洗参数.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),3000);close();break
 }
 case 'upload':$('configFile').click();break;
 case 'inspect':{
    const b=$('bottom').querySelector('[data-act="inspect"]');b.disabled=true;b.textContent='正在检查…';
    try{
      const response=await api('preview',c);
      let body='<p>每类最多检查前 5 份文件。正式运行时会逐份处理；本次预览不写文件。</p>';
      for(const group of response){
        body+='<h3>'+esc(group.title)+' · 共 '+group.n+' 项</h3>';
        for(const r of group.items)body+=info(r);
      }
      modal('输入检查',body);
    }finally{b.disabled=false;b.innerHTML=icon('check')+'检查输入'}
    break
 }
 case 'start':{
    if(run)break;
    const b=$('bottom').querySelector('button.blue');if(!b||b.disabled)return;b.disabled=true;
    try{run=await api('start',c);current=run.id;loading(run);watch();window.scrollTo(0,0)}finally{b.disabled=false}
    break
 }
 case 'cancel':modal('取消本次任务？','已经写入的文件会保留，并标为未完成。',btn('confirmcancel:'+k,'确认取消','','danger'));break;
 case 'confirmcancel':close();await api('cancel',{id:k});break;
 case 'log':modal('运行日志','<pre>'+esc((await api('log',{id:k}))||'任务正在初始化…')+'</pre>');break;
 case 'view':await showJob(k);window.scrollTo(0,0);break;
 case 'folder':case 'report':await api(a,{id:k});break;
 case 'trial':await tryThreshold();break;
 case 'trialReset':$('trialRange').value=$('trialValue').value=trial.original;updateTrial(trial.original);break;
 case 'trialUse':{
   const cfg=clone(trial.config);cfg.bias=trial.value;cfg.name=('试调 '+trial.value+' · '+cfg.name).slice(0,60);close();setConfig(cfg);
   tab='iq';drawConfig();toast('已带入门限参数，启动后另存为新任务');break
 }
 case 'compare':await compareList(k);break;
 case 'compareto':await compareTo(k,$('oldJob').value);break;
 case 'reuse':setConfig(await api('config',{id:k}));toast('已载入任务参数和输入位置');break;
 case 'kind':kind=k;renderResult();break;
 case 'prev':case 'next':offset+=a==='prev'?-30:30;await getPage();break;
 case 'search':filters={find:$('find').value.trim(),bad:$('bad')?.checked||false,state:$('state').value};offset=0;await getPage();break;
 case 'detail':modal('记录详情',info(pageRows[i??k]));break;
 case 'point':{
    const f=result.plots[plot],v=f.data[Number(k)];
    modal('块 '+v[0]+' · '+(v[1]?'保留':'剔除'),info({原文件:f.name,模式:f.model,块号:v[0],核验:v[2],得分:v[3],门限:v[4],余量:v[3]-v[4],起始点:f.start+Number(k)*f.n,采样点数:f.n,时长毫秒:(f.n/f.fs*1000).toFixed(5)}));break
 }
 case 'plotprev':case 'plotnext':plotStart+=a==='plotprev'?-50:50;drawPlot();break;
 case 'quit':modal('退出工作台','将停止本机服务，已完成的任务会保留。',btn('shutdown','退出','','danger'));break;
 case 'shutdown':close();await api('quit');document.body.innerHTML='<div class="empty"><h2>工作台已退出</h2><p>可以关闭此窗口。需要继续时，请重新双击启动程序。</p></div>';break;
 case 'help':modal('清洗工作台 · 使用说明',`<h3>第一次使用</h3><p>在任务配置中点击载入示例，选择三项联动，再点击开始清洗。完成后可切换三个结果页，点击波形或任一表格行查看明细。</p>
 <h3>导入自己的数据</h3><p>IQ 支持传统 MAT 和部分 v7.3 顶层数值数组。使用一维复数 iq / IQ 或两个等长实数 I、Q 向量。采样率读取 fs、Fs、fs_hz、sample_rate_hz，原块长读取 blockSamples 或 frame_samples。每个文件独立计算特征。IQ 判决至少每块 1024 点。</p>
 <p>文本支持 TXT、MD、LOG、CSV、TSV、JSON、JSONL。提取说明和标注信息，不根据文本影响 IQ 判决。匹配多个同名文件时不自动关联。</p>
 <h3>运行和保存</h3><p>输入只读，输出按时间单独存放。联合模式先判决 IQ，去重仅比较保留块。关闭导出保留块可节省空间。所有结果保存在本机，任务参数包含输入路径和粘贴原文，请注意隐私。</p>
 <h3>比较实验</h3><p>在 IQ 结果的波形上方点击“试调门限”，拖动滑块即可试算保留、剔除和误判变化。“带入新任务”会复制原配置，正式运行前不写结果。仿真复测使用原有带真值样本。默认参数对应原实验。可从任务记录复用配置，更改一个参数后重复测试。真实无标签数据不显示准确率。附带说明网页可在原实验资料中查阅。</p>`);break;
 }
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]');if(!b||b.disabled)return;
 action(b.dataset.act).catch(showError);
});
document.addEventListener('input',e=>{
 let v=e.target,k=v.dataset.key;if(!k)return;
 const val=v.type==='checkbox'?v.checked:((v.type==='number'&&v.value!=='')||k==='batch')?Number(v.value):v.value;
 if(k.startsWith('limits.'))c.limits[k.slice(7)]=val;else c[k]=val;
});
document.addEventListener('change',e=>{
 const el=e.target,k=el.dataset.key;
 if(['iq','text','dup','method'].includes(k)){if(c[k]===true)tab=k;drawConfig()}
 if(el.id==='plotSelect'){plot=Number(el.value);plotStart=0;drawPlot();if($('onlyfile')?.checked)action('search').catch(showError)}
 if(['bad','state','onlyfile'].includes(el.id))action('search').catch(showError);
 if(el.id==='configFile'&&el.files.length)el.files[0].text().then(s=>{
    let obj=JSON.parse(s);if(obj.format!=='IQStudio1')throw Error('格式无效');
    const o=obj.options,tmp=clone(c);
    for(let key in data.defaults){
        if(['name','mats','docs','paste','out','mode'].includes(key))continue;
        let v=o[key];if(typeof v!==typeof data.defaults[key]&&!(typeof v==='number'&&['fs','block'].includes(key)))throw Error('参数无效');
        if(Array.isArray(data.defaults[key])&&(!Array.isArray(v)||v.some(f=>!data.fields.includes(f))))throw Error('字段无效');
        tmp[key]=v
    }
    if(!tmp.limits||!Object.keys(data.limits).every(k=>Number.isFinite(tmp.limits[k])))throw Error('参数无效');
    if(!['exact','similar'].includes(tmp.method)||!['auto','base','enhanced'].includes(tmp.model)||!['file','all'].includes(tmp.scope)||!['auto','line','file'].includes(tmp.split))throw Error('参数无效');
    $('modal').close();setConfig(tmp);toast('已读取参数')
 }).catch(()=>modal('读取失败','请选择工作台导出的有效参数文件。'))
});
document.addEventListener('keydown',e=>{
 if(e.key==='Enter'&&e.target.id==='find')action('search').catch(showError);
 if(e.key==='Enter'&&e.target.matches('[tabindex="0"][data-act]'))e.target.click()
});
async function init(){
 document.querySelectorAll('[data-icon]').forEach(b=>b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon)));
 data=await api('init');c=work=clone(data.defaults);tests=clone(c);tests.export=false;
 $('sys').innerHTML='<b><i></i>'+ (Object.values(data.env).every(Boolean)?'核心文件就绪':'请检查依赖')+'</b>方案三 V2.0 · 文本 V4.2';
 run=data.jobs.find(v=>v.status==='running');current=data.jobs[0]?.id;
 if(run){loading(run);watch()}else setup();
 setInterval(()=>api('statusPing').catch(()=>{}),60000)
}
init().catch(e=>{$('main').textContent='无法连接本地服务，请重新启动。'+e.message});

async function compareList(id){
 const jobs=(await api('jobs')).filter(j=>j.status==='done'&&j.id!==id&&j.modules.some(k=>k in result.stats));
 if(!jobs.length){modal('暂时没有可对比的任务','请复用当前配置，调整参数后再运行一次。');return}
 const opts=jobs.map(j=>`<option value="${j.id}">${esc(j.name)}　·　${j.time}</option>`).join('');
 modal('选择对比基准',`<label class="field"><span>当前任务　${esc(result.name)}</span><select id="oldJob">${opts}</select></label><p>将并排显示共同模块的指标。百分比之差以百分点表示。</p>`,btn('compareto:'+id,'查看差异','chart','blue'))
}
async function compareTo(id,old){
 const [a,config,ref]=await Promise.all([api('summary',{id:old}),api('config',{id}),api('config',{id:old})]);
 let body=`<p>基准　${esc(a.name)}　${a.time}</p><p>当前　${esc(result.name)}　${result.time}</p>`;
 const same=a.signature&&a.signature===result.signature;
 body+=same?hint('输入文件名、内容摘要和顺序一致。请同时核对标签、块长、分段和字段设置。'):hint('两次输入不同或缺少摘要，不能把指标变化单独归因于调参。','warn');
 function table(head,rows){return `<div class="table"><table><thead><tr>${head.map(s=>'<th>'+s+'</th>').join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`}
 for(const k in result.stats){
   if(!a.stats[k])continue;
   let rows=[];
   for(let key in result.stats[k]){
      let x=a.stats[k][key],y=result.stats[k][key];if(x===undefined)continue;
      const pct=/率$|F1$|占比$/.test(key);
      let d=x==null||y==null?'—':(y>x?'+':'')+(pct?((y-x)*100).toFixed(2)+' 个百分点':(y-x).toLocaleString('zh-CN'));
      rows.push(`<tr><td>${esc(key)}</td><td>${fmt(key,x)}</td><td>${fmt(key,y)}</td><td>${d}</td></tr>`)
   }
   body+='<h3>'+names[k]+'</h3>'+table(['指标','基准','当前','变化'],rows);
 }
 const map={model:'IQ 模型',bias:'门限偏移',block:'块长',fs:'采样率',label:'核验标签',invert:'反转标签',method:'去重方式',scope:'范围',split:'文本分段',fields:'指定字段',required:'必填字段',ignore:'忽略词',cleanOnly:'只导出无提示项',batch:'批次',recursive:'子目录',skip:'跳过异常',iq:'IQ 清洗',text:'文本清洗',dup:'信号去重'};
 const describe=v=>Array.isArray(v)?v.join('、')||'未限定':v===true?'启用':v===false?'关闭':v===''?'未指定':({similar:'增强去重',exact:'精确去重',base:'V1.0',auto:'自动',enhanced:'仅 V2.0',all:'全部文件',file:'文件内',line:'逐行',off:'关闭'})[v]??v;
 const changes=[];
 for(const k of [...Object.keys(map),...Object.keys(config.limits)]){
   const x=ref[k]??ref.limits[k],y=config[k]??config.limits[k];
   if(JSON.stringify(x)!==JSON.stringify(y))changes.push(`<tr><td>${esc(map[k]||k)}</td><td>${esc(describe(x))}</td><td>${esc(describe(y))}</td></tr>`);
 }
 body+=changes.length?'<h3>参数差异</h3>'+table(['参数','基准','当前'],changes):hint('未发现清洗参数差异。');
 modal('任务对比',body);
}


let trial = null;
async function tryThreshold(){
 const config = await api('config',{id:result.job.id});
 const samples = result.plots.flatMap(f=>f.data);
 const gaps = samples.map(r=>Math.abs(r[3]-r[4])).sort((a,b)=>a-b);
 const span = Math.min(1000000, Math.max(1,Math.ceil(gaps[Math.floor(gaps.length*.35)]*1.2)));
 trial={config,samples,span,original:Number(config.bias),value:Number(config.bias)};
 modal('试调 IQ 门限',`<p>按当前任务的全部 ${samples.length.toLocaleString()} 块计算。只改变门限偏移量，模型和采样参数保持不变。提高偏移量会减少保留块。</p>
 <div class="trial-control"><label for="trialValue">门限偏移量</label><input type="number" min="-1000000" max="1000000" step="any" id="trialValue" value="${trial.original}">${btn('trialReset','恢复原值','refresh','quiet')}</div>
 <input type="range" id="trialRange" min="${Math.max(-1000000,trial.original-span)}" max="${Math.min(1000000,trial.original+span)}" step="any" value="${trial.original}" aria-label="拖动门限偏移量">
 <div class="between"><small>多保留</small><small>原偏移量 ${trial.original}</small><small>多剔除</small></div>
 <div id="trialBody"></div><p>试算不会改写已保存的判决。带入新任务后，需再运行一次才会导出文件。使用本组标签选参后，建议用新数据检验。</p>`,btn('trialUse','带入新任务','sliders','blue'));
 updateTrial(trial.original);
}
function updateTrial(value){
 if(!trial||!$('trialBody'))return;
 const valid=Number.isFinite(value)&&Math.abs(value)<=1000000;
 $('inside').querySelector('[data-act="trialUse"]').disabled=!valid;
 if(!valid){$('trialBody').innerHTML=hint('请输入 −1,000,000 至 1,000,000 之间的数。','warn');return}
 trial.value=value;
 let n=0,miss=0,noise=0,verified=0;
 const delta=value-trial.original;
 for(const v of trial.samples){
   const keep=v[3]>v[4]+delta;
   if(keep)n++;
   if(v[2]==='未核验')continue;
   verified++;const signal=['正确保留','误删'].includes(v[2]);
   if(!keep&&signal)miss++;if(keep&&!signal)noise++;
 }
 const s=result.stats.iq;
 const estimates={'保留':n,'剔除':trial.samples.length-n};
 if(verified)Object.assign(estimates,{'误删':miss,'误留':noise,'准确率':(verified-miss-noise)/verified});
 const cells=Object.entries(estimates).map(([k,v])=>`<tr><td>${k}</td><td>${fmt(k,s[k])}</td><td><b>${fmt(k,v)}</b></td></tr>`).join('');
 const z=result.plots[plot].data.slice(plotStart,plotStart+50);
 const strip=calc=>z.map(v=>`<span style="background:${calc(v)?'#0f997e':'#d7e1ea'}" title="第 ${v[0]} 块"></span>`).join('');
 $('trialBody').innerHTML=`<div class="table"><table><thead><tr><th>全部数据</th><th>原判决</th><th>试算</th></tr></thead><tbody>${cells}</tbody></table></div>
 <div style="margin:12px 0"><small>当前波形 · ${result.plots[plot].id} · 绿色保留，灰色剔除</small>
 <div class="strip">原判决<div>${strip(v=>v[1])}</div></div>
 <div class="strip">试　算<div>${strip(v=>v[3]>v[4]+delta)}</div></div></div>`;
}
document.addEventListener('input',e=>{
 if(e.target.id==='trialRange'){
   const v=Number(Number(e.target.value).toFixed(5));$('trialValue').value=v;updateTrial(v)
 }
 if(e.target.id==='trialValue'){
   const v=e.target.valueAsNumber;if(Number.isFinite(v))$('trialRange').value=v;updateTrial(v)
 }
});
