'use strict';
const {chromium}=require('playwright'),{pathToFileURL}=require('node:url'),path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME,headless:true});
 try{
 const p=await b.newPage({offline:true,viewport:{width:1180,height:895}});p.setDefaultTimeout(6500);
 let errors=[];p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^http/.test(r.url()))errors.push(r.url())});
 const hit=id=>p.click('#'+id),vis=id=>p.isVisible('#'+id),fill=(id,v)=>p.fill('#'+id,v),set=(id,v)=>p.selectOption('#'+id,v);
 const answer=async a=>{await hit('toTask');assert(await vis('reply'));await fill('reply',a);await hit('next')};
 await p.goto(pathToFileURL(path.resolve(process.argv[2])).href);
 assert(!await vis('setup'));await hit('exit');assert(!await vis('agree'));
 await p.reload();await hit('agree');await p.screenshot({path:'trial_view.png',fullPage:true});await set('a','7');await set('h','7');await set('k','8');await hit('run');await p.screenshot({path:'trial_result.png',fullPage:true});await answer('15');
 await p.locator('[data-term="acc"]').click();await hit('close');await hit('answerOpen');await fill('reply','test');await hit('hintBtn');await fill('reply','test2');await hit('next');
 await hit('changeNeed');await set('need','score');await hit('run');await hit('toTask');await hit('guided');await fill('reply','test3');await hit('next');
 assert(!/只保留|僅勾/.test(await p.innerText('#trial')));await hit('edit');await set('need','all');await hit('pickA');await hit('pickH');await hit('exampleTol');await hit('run');await answer('test4');
 const [f]=await Promise.all([p.waitForEvent('download'),hit('save')]);
 const j=JSON.parse(fs.readFileSync(await f.path(),'utf8'));assert.equal(j.protocol,'T5');assert.equal(j.version,'2.1.2-r4.1');assert.equal(j.tasks.length,4);assert(j.consent);assert(j.tasks[1].hint);assert.equal(j.tasks[1].initial,'test');assert.deepEqual(j.tasks[1].terms,['acc']);assert(j.tasks[2].guided);
 assert.deepEqual(j.tasks[0].observed.settings.ids,['A7','H7','R8']);assert.equal(j.tasks[1].observed.choice.pick,'A7');assert.deepEqual(j.tasks[2].observed.eligible,['A7','H7']);assert.equal(j.tasks[3].observed.first,8);
 await hit('exit');assert(!await vis('save'));assert(!await vis('setup'));
 await p.reload();await p.setViewportSize({width:360,height:800});await hit('agree');await hit('skip');await hit('answerOpen');await hit('next');assert(await p.innerText('#warn'));assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await hit('exit');
 assert.deepEqual(errors,[]);console.log('PASS T5 automated only, consent, decline, 4 operations, pre/post hint, help, self-reported assistance, download checked in memory, withdrawal, skip, blank, phone; zero external calls. No human record was collected.')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})