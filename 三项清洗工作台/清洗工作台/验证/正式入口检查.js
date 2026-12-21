const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),{pathToFileURL}=require('url'),assert=require('node:assert/strict');
(async()=>{
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
try{
 const p=await b.newPage({viewport:{width:1360,height:920},deviceScaleFactor:0.72});
 const state=JSON.parse(fs.readFileSync('连接.json','utf8'));
 const refs=JSON.parse(fs.readFileSync('验证/复测记录.json','utf8'));
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 p.setDefaultTimeout(8000);
 await p.goto('http://127.0.0.1:'+state.port);
 await p.waitForSelector('[data-act=demo]');
 await p.screenshot({path:'验证/软件首页.png'});
 const click=async k=>p.locator('[data-act="'+k+'"]').first().click();
 for(const [key,entry] of Object.entries(refs)){
   await click('history');await click('view:'+entry.id);
   await p.waitForSelector('#records tbody tr');
   const values=await p.locator('.metrics').innerText();
   const expect={iq:'99.60%',text:'97.50%',dup:'98.18%',demo:'96.00%'}[key];
   assert(values.includes(expect));
   if(key!=='demo'){
     await p.check('#bad');const count={iq:12,text:1248,dup:1090}[key];
     await p.waitForFunction(n=>document.querySelector('#records .pager small')?.innerText.includes('共 '+n+' 条'),count.toLocaleString('en-US'));
   }
   if(key==='demo'){
     await p.waitForSelector('#plotSelect');
     await p.selectOption('#plotSelect','1');
     await p.screenshot({path:'验证/联动示例.png',fullPage:true});
   }
   console.log(key,expect,'PASS')
 }
 for(const [key,entry] of Object.entries(refs)){
   const file=path.resolve('运行结果',entry.id,'清洗报告.html');
   await p.goto(pathToFileURL(file).href);
   assert.equal(await p.locator('svg').count(),Object.keys(entry.stats).length);
   if(key==='demo')await p.screenshot({path:'验证/报告预览.png',fullPage:true});
   const broken=await p.locator('a').evaluateAll(as=>as.map(a=>decodeURI(new URL(a.href).pathname.slice(1))));
   assert(broken.every(x=>fs.existsSync(x)));
 }
 assert.deepEqual(errors,[]);console.log('报告全部通过')
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})