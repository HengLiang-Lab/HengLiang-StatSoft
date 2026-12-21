'use strict';
const {chromium}=require('playwright'),{pathToFileURL}=require('node:url'),path=require('node:path'),fs=require('node:fs'),check=require('node:assert/strict');
const filename=path.resolve(__dirname,'..','HengLiang.html');
(async()=>{
let browser=await chromium.launch({executablePath:process.env.CHROME,headless:true});
try{
let p=await browser.newPage({viewport:{width:1260,height:885},offline:true});p.setDefaultTimeout(8000);
let errors=[];p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^http/.test(r.url()))errors.push(r.url())});
const hit=id=>p.click('#'+id),set=(id,v)=>p.selectOption('#'+id,''+v),fill=(id,v)=>p.fill('#'+id,''+v),tx=id=>p.innerText('#'+id),vis=id=>p.isVisible('#'+id),run=async()=>{await hit('run');await p.waitForSelector('#conclusion',{timeout:90000})},edit=()=>hit('edit');
const down=async()=>{let [f]=await Promise.all([p.waitForEvent('download'),hit('export')]);return JSON.parse(fs.readFileSync(await f.path(),'utf8'))};
const width=async tag=>check(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'viewport '+tag);
await p.goto(pathToFileURL(filename).href);
await hit('reset');check.equal(await p.inputValue('#k'),'15');
await run();check.match(await tx('conclusion'),/完整排序/);check.match(await tx('result'),/97.36%/);
let r=await down();check.equal(r.mode,'fixed');check.equal(r.selection.choice.pick,'R15');check.equal(r.pairsPerPanel,120);
await edit();await set('a',7);await hit('sync');check.equal(await p.inputValue('#h'),'7');await set('k',8);await run();
r=await down();check.equal(r.selection.choice.pick,'A7');check.equal(r.selection.F,3);check.match(await tx('result'),/96.48%/);check.match(await tx('result'),/每人均看 15 件/);check.match(await tx('result'),/列出 8 名/);
check(!await vis('xyView'));await hit('xyBtn');check(!await vis('ciView'));check.match(await tx('xyView'),/2.30%/);check.deepEqual(await down(),r);await hit('ciBtn');check(await vis('ciView'));
await p.locator('[data-term="acc"]').click();check.match(await tx('modalBody'),/83.33/);await p.keyboard.press('Escape');
await p.locator('#stats summary').click();check.match(await tx('stats'),/0.60447/);
await edit();check.equal(await vis('conclusion'),false);await hit('move');await run();check.equal((await down()).selection.choice.pick,'R8');
await hit('changeNeed');check(await p.evaluate(()=>document.getElementById('needs').open&&document.activeElement.id==='need'));await set('need','score');check.match(await tx('needSummary'),/原始分數/);await run();r=await down();check.deepEqual(r.selection.eligible,['A7','H7']);check.match(await tx('result'),/僅供對照，沒有原始分數/);check.equal(r.selection.F,3);
await edit();await set('need','four');await run();check.equal((await down()).selection.choice.status,'only');
await edit();await hit('pickA');await run();check.equal((await down()).selection.choice.status,'empty');
await edit();await set('need','all');await run();r=await down();check.equal(r.selection.F,1);check.equal(r.selection.tests.length,2);
await edit();await hit('pickH');await run();check.equal((await down()).selection.first,null);
await hit('changeNeed');await fill('tol',2);
for(const [need,txt] of [['score','原始分數'],['detail','至少兩欄分項回饋'],['four','四項分數']]){
 await set('need',need);await run();check.equal(await tx('conclusion'),'直接排序無法提供'+txt);
 const z=await down();check.equal(z.settings.need,need);check.equal(z.selection.first,null);check.match(await tx('reason'),/名次即可/);
 check(!await vis('applyTol'));if(need==='four')await p.screenshot({path:'../conflict.png',fullPage:true});
 await hit('changeNeed')
}
await set('need','all');await run();check.equal((await down()).selection.first,8);
check(await vis('applyTol'));await p.screenshot({path:'../fixed.png',fullPage:true});
await hit('changeNeed');await set('need','four');await hit('pickA');await hit('pickR');await run();check.equal((await down()).selection.first,6);
await hit('changeNeed');await set('need','all');await hit('pickR');await hit('pickA');await fill('tol','');await run();
console.log('PASS rank constraints score/detail/four, no silent reset, recovery R8, four-column A6');

for(let [t,v]of [[1,10],[2,8],[3,7]]){await p.click('[data-tol="'+t+'"]');r=await down();check.equal(r.selection.first,v);check.equal(r.selection.sustained,v)}
await fill('newTol',0);await hit('applyTol');check.equal((await down()).selection.first,14);
await edit();await hit('pickR');check(await p.isDisabled('#run'));await hit('pickA');await set('cols',2);await fill('tol',1);
await run();check.equal((await down()).selection.first,10);await hit('refSwap');r=await down();check.equal(r.selection.first,11);check.equal(r.comparisonReference,'R15');check.equal(r.selection.rows[8].state,'uncertain');
await edit();await hit('reset');await set('k',8);await set('kind','external');await fill('n',6);await hit('run');check.match(await tx('problem'),/6 名/);await set('kind','peer');await hit('run');check.match(await tx('problem'),/5 名/);
await hit('reset');await fill('n','');await hit('run');check(await vis('problem'));await hit('reset');await hit('sizeBtn');await fill('sizes','1,2,3');await hit('run');check(await vis('problem'));
await hit('reset');await hit('pickR');await set('a',7);await set('h',7);await p.locator('#needs summary').click();await fill('effect',2);await set('fallback','tie');await fill('ties',5);await run();r=await down();check.equal(r.selection.choice.status,'effect');check.equal(r.selection.alternate.id,'A7');check.equal(r.selection.tieCheck.length,3);
await edit();await hit('reset');await set('kind','external');await fill('n',12);await fill('reps',1200);await set('cols',2);await set('pair','AD');await set('a',7);await set('h',9);await set('k',6);await p.locator('#params summary').click();await fill('seed',920);await fill('rankNoise',2);
await run();r=await down();check.equal(r.mode,'custom');check.equal(r.ballotLength,12);check.equal(r.pairsPerPanel,66);check.deepEqual(r.selection.ids,['B7','H9','R6']);
console.log('PASS offline custom',JSON.stringify(r.selected.map(x=>[x.id,x.accuracy])),r.selection.choice.status);
await edit();await hit('pickH');await hit('pickA');await fill('tol',2);await run();r=await down();check.equal(r.comparisonReference,'R12');check(!await vis('xyBtn'));check.equal(r.selection.F,68);
await edit();await hit('reset');await p.locator('#params summary').click();await hit('force');await hit('run');await hit('stop');check(await vis('setup'));check(!await vis('conclusion'));await hit('reset');
for(let mask=1;mask<=7;mask++){
 await hit('reset');let ids=['A','H','R'].filter((k,j)=>mask&(1<<j));
 for(let k of ['A','H','R'])if(!ids.includes(k))await hit('pick'+k);
 await run();let a=(await down()).selection;
 if(ids.length===1){check.equal(a.mode,'depth');check.equal(a.type,ids[0])}
 else check.deepEqual(a.ids.map(x=>x[0]),ids);
 await edit()
}
console.log('PASS all 7 selection subsets, 3+1 thresholds, two references, no/only eligible, sync, keyboard help, empty, invalid k, invalid sizes, stale result, fallback, cancellation');
for(let w of [320,360,390,600,768,1024,1440]){
 await p.setViewportSize({width:w,height:870});await hit('reset');await width('setup '+w);
 await run();await width('comparison '+w);await hit('xyBtn');await width('chart '+w);await hit('ciBtn');await p.locator('#stats summary').click();await width('details '+w);
 await edit();await hit('pickA');await hit('pickH');await hit('exampleTol');await run();await width('depth '+w);await edit()
}
await hit('reset');await hit('research');check.equal(await p.locator('#stress i').count(),7);check.match(await tx('modalBody'),/0.309.*-0.640/);check.match(await tx('modalBody'),/0.711/);await hit('close');check.deepEqual(errors,[]);
console.log('PASS paired / tradeoff switch (same exported result), stress, focus, exclusion. 7 widths x setup, comparison, details and depth. No JS or external network requests.');
if(process.argv.includes('--full')){
 await p.locator('#params summary').click();await hit('force');await run();let q=await down();check.equal(q.mode,'custom');check.equal(q.configuration.reps,10000);check.equal(q.selection.choice.pick,'R15');
 console.log('PASS browser Web Worker 10,000 rounds',q.selected.map(s=>s.accuracy))
}
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})