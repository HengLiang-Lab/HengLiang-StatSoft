const {chromium}=require('playwright'),{pathToFileURL}=require('url'),assert=require('node:assert/strict'),fs=require('fs');
(async()=>{const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH});try{
const p=await browser.newPage({viewport:{width:1240,height:870}});p.setDefaultTimeout(18000);const err=[];p.on('pageerror',e=>err.push(e.message));
const go=()=>p.goto(pathToFileURL(process.argv[2]).href),title=()=>p.innerText('#res h2'),choice=()=>p.evaluate(()=>decision()),shot=path=>p.screenshot({path:path+'.png',fullPage:true});
const click=selector=>p.locator(selector).first().click(),tab=k=>click('[data-tab="'+k+'"]'),btn=(n,v)=>click('[data-set="'+n+'"][data-val="'+v+'"]');
const down=async()=>{const dl=p.waitForEvent('download');await click('#export');return JSON.parse(fs.readFileSync(await (await dl).path(),'utf8'))};
await go();assert.equal((await choice()).result,'R15');
await p.selectOption('#need','score');assert.equal((await choice()).result,'H10');assert.match(await title(),/整體十級/);
assert.equal((await down()).selection.result,'H10');await shot('score');
await btn('goal','move'); console.log('score stability',await title());await btn('goal','acc');
await p.selectOption('#need','detail');assert.equal((await choice()).result,'descriptive');assert.match(await title(),/兩欄與四欄/);await shot('detail');
await click('[data-open-rule="B"]');assert.equal(await p.inputValue('#method'),'B');await click('#options summary');assert.equal(await p.locator('#options tbody tr').count(),2);
await p.selectOption('#method','R');assert.match(await title(),/不符合/);await p.selectOption('#method','H');
for(const need of ['score','detail','rank']){
 await p.selectOption('#need',need);
 for(const ref of ['within','all_R15']){
  await p.selectOption('#ref',ref);
  for(const tol of [1,2,3]){
   await btn('tol',tol);const d=await choice();
   assert.equal(d.candidates.map(c=>c.type).join(''),({rank:'HBAR',score:'HBA',detail:'BA'})[need]);
   const ok=await p.evaluate(d=>d.candidates.every(c=>{
    const a=src.levels[c.type==='R'?'within':st.ref], ns=Object.keys(a).filter(k=>k[0]===c.type).map(k=>+k.slice(1)).sort((x,y)=>x-y);
    const pass=ns.filter(n=>a[c.type+n][5]<=c.limit),fail=ns.filter(n=>!pass.includes(n));
    return (pass[0]??null)===c.first&&(pass.find(n=>n>Math.max(...fail))??null)===c.sustained;
   }),d);assert(ok);
  }
 }
}
await p.selectOption('#ref','within');await btn('tol',2);
assert.deepEqual((await choice()).candidates.map(c=>c.first),[9,7,6,8]);await click('#options summary');await shot('options');
await p.selectOption('#method','B');await btn('tol',1);console.log('T4',await title());await p.selectOption('#ref','all_R15');console.log('T4 alt',await title());
await tab('stress');assert.equal((await down()).selection,null);
await go();await tab('enough');
const ns=await p.evaluate(()=>{const a=structuredClone(src);src=structuredClone(a);for(let k in src.levels.within)if(k[0]==='R')src.levels.within[k][5]=+k.slice(1)<5||k==='R6'?3.15:2.5;
 const d=menuDecision('R','within',3);src=a;return [d.first,d.sustained]});
assert.deepEqual(ns,[5,7]);
await go();await click('#edit');await p.fill('#par_reps','100');await click('#run');await p.locator('#custom').waitFor({state:'hidden'});await tab('compare');await btn('goal','move');console.log('T5',await title());await shot('task5');assert.match(await title(),/精度不足/);
await p.selectOption('#need','score');assert.equal((await choice()).result,'precision');
await go();
for(const width of [360,390,768,1366]){await p.setViewportSize({width,height:820});for(const nd of ['detail','score','rank']){await tab('compare');await p.selectOption('#need',nd);for(const k of ['compare','enough']){await tab(k);if(k==='enough'&&!(await p.locator('#options').evaluate(e=>e.open)))await click('#options summary');assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),nd+' '+width+' '+k)}}}
assert.deepEqual(err,[]);console.log('PASS eligibility 18 menus, 24 layouts, three branches, exports, incompatible selection, 100 reps and first vs sustained fixture')
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})
