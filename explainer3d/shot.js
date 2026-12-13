const {chromium}=require('playwright');
(async()=>{const times=process.argv.slice(2).map(Number);const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:1080,height:1920}});p.on('console',m=>console.log('C:',m.text()));p.on('pageerror',e=>console.log('E:',e.message));
await p.goto('http://127.0.0.1:8765/explainer3d/explainer.html');await p.waitForFunction('window.READY',null,{timeout:30000});
for(const t of times){const s=Date.now();await p.evaluate(t=>window.renderAt(t),t);await p.screenshot({path:`/tmp/claude-0/t3/s_${t}.jpg`,type:'jpeg',quality:85});console.log(t,Date.now()-s,'ms')}
await b.close()})()
