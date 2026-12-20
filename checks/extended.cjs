const {chromium}=require('playwright'),{pathToFileURL}=require('url'),assert=require('node:assert/strict'),fs=require('fs');
(async()=>{let b=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true});try{
const p=await b.newPage({viewport:{width:390,height:820}});let bad=[];p.on('pageerror',x=>bad.push(x.message));p.setDefaultTimeout(120000);
await p.goto(pathToFileURL(process.argv[2]).href);
const send=async()=>{await p.click('#run');await p.locator('#custom').waitFor({state:'hidden'})}
const choose=(name)=>p.locator('[data-tab="'+name+'"]').click();
await p.click('#edit');await p.click('#more summary');assert(await p.evaluate(()=>document.getElementById('custom').scrollWidth<=document.getElementById('custom').clientWidth+1));await p.screenshot({path:'formwidth.png'})
await p.fill('#par_n','40');await p.fill('#par_reps','200');await p.fill('#par_sd','0.5');await p.fill('#par_bias','0');await p.fill('#par_noise','0');await p.fill('#par_rho','0.95')
await send();await choose('enough');await p.selectOption('#method','H');await p.locator('[data-set="tol"][data-val="1"]').click();
console.log('unattainable:',await p.innerText('#res h2'));assert((await p.innerText('#res h2')).includes('未找到'));await p.screenshot({path:'emptycase.png',fullPage:true});
await p.click('#back');await p.setViewportSize({width:1320,height:900});await p.click('#edit');await send();
let [d]=await Promise.all([p.waitForEvent('download'),p.click('#export')]);let data=JSON.parse(fs.readFileSync(await d.path(),'utf-8'));assert.equal(data.config.reps,10000);assert.equal(data.config.kind,'peer');assert.equal(data.grid[0].aw,2);assert(Math.abs(data.grid[0].acc[2]-97.39472916666678)<1e-7)
console.log('Full browser rerun',data.grid[0].acc,data.grid[0].move,data.diagnostic);await p.screenshot({path:'fullbrowser.png'});assert.deepEqual(bad,[]);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})