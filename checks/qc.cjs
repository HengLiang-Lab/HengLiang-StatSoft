const fs=require('fs'),path=require('path'),assert=require('assert'),{pathToFileURL}=require('url'),{chromium}=require('playwright')
;(async()=>{
 const dir=process.cwd(),b=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH,args:['--disable-background-networking']})
 try{
 const p=await b.newPage({viewport:{width:1220,height:856},deviceScaleFactor:1})
 const errs=[];p.on('pageerror',e=>{console.log('page',e.message);errs.push(e.message)});p.setDefaultTimeout(4500)
 await p.goto(pathToFileURL(process.argv[2]).href)
 const sheet=JSON.parse(await p.locator('#src').textContent())
 const show=async(file)=>p.screenshot({path:path.join(dir,file+'.png'),fullPage:true})
 const switchTab=async name=>p.locator('[data-tab="'+name+'"]').click()
 const btn=async(name,val)=>p.locator('[data-set="'+name+'"][data-val="'+val+'"]').click()
 const read=async()=>p.locator('#res').innerText()
 const getHead=async()=>p.locator('#res h2').innerText()
 assert((await getHead()).includes('完整排序'));await show('compare')
 await p.locator('#res button[data-info="acc"]').first().click();await show('term');assert((await p.locator('#help-title').innerText())==='配對準確率');await p.keyboard.press('Escape');
 await btn('goal','move');await show('move');assert((await read()).includes('0.511'));await btn('goal','acc')
 await switchTab('enough')
 await show('enough')
 let n=0,s=0;
 for (let method of ['H','B','A','R']){
  await p.selectOption('#method',method)
  for(let ref of (method==='R'?['within']:['within','all_R15'])){
    if(method!=='R')await p.selectOption('#ref',ref)
    for(let tol of [1,2,3]){
      await btn('tol',tol)
      const xx=sheet.levels[ref],best=Math.min(...Object.keys(xx).filter(k=>k[0]===method&&xx[k][5]<=tol).map(k=>+k.slice(1)))
      assert((await getHead()).includes(best+(method==='R'?' 名':' 級')))
      assert((await read()).includes(xx[method+best][5].toFixed(3)))
      n++
    }
  }
 }
 await btn('tol',2); await show('rank'); await p.locator('button[data-info="depth"]').first().click();await p.keyboard.press('Escape')
 await switchTab('stress');await show('stress')
 for(const mode of ['acc','move']){
   await btn('goal',mode)
   for(let a of [2,4,8]){
    await btn('bias',a)
    for(let m=0;m<=6;m++){
      await p.selectOption('#noise',String(m))
      const z=sheet.grid[a+'_'+m],who=mode==='acc'?z.aw:z.mw
      const caption={unclear:'尚無法區分',0:'四欄五級',1:'整體十級',2:'完整排序'}[who]
      assert((await getHead()).includes(caption))
      if(who==='unclear'){assert((await read()).includes('包含 0'));if(m===3)await show('unclear')}
      s++
    }
   }
 }
 await btn('goal','acc');await btn('bias',4);await p.selectOption('#noise','3')
 let glossary=new Set(['depth']),over=[]
 for(const w of [320,375,390,760,770,985,1220]){
   await p.setViewportSize({width:w,height:870})
   for(const name of ['compare','enough','stress']){
     await switchTab(name)
     if(name==='enough'){await p.selectOption('#method','H');await p.selectOption('#ref','within')}
     if(w===390)await show('mobile-'+name)
     await p.locator('#res details:not(#options) summary').click(); const active=await p.locator('button[data-info]:visible').evaluateAll(els=>els.map(e=>e.dataset.info))
     for(let k of active){if(!glossary.has(k)){
      await p.locator('button[data-info="'+k+'"]').first().click()
      assert(await p.locator('#help').isVisible());await p.keyboard.press('Escape');glossary.add(k)
     }}
     const width=await p.evaluate(()=>{
        const a=document.querySelector('#plot svg'),text=[...a.querySelectorAll('text')].filter(e=>e.getBBox().x<-.5||e.getBBox().x+e.getBBox().width>a.getBoundingClientRect().width+1.5);
        return [document.documentElement.scrollWidth,...[...document.querySelectorAll('table,article,aside')].filter(n=>n.scrollWidth>n.clientWidth+2).map(n=>n.tagName),...text.map(e=>e.innerHTML)]})
     if(width[0]!==w||width.length!==1)over.push([w,name,width])
   }
 }
 console.log('OK',n,s,'expanded panels 21','glossary',Array.from(glossary),'overflow',JSON.stringify(over),'errors',errs)

 await switchTab('compare');
 const click=async id=>p.locator('#'+id).click()
 const fill=async(k,x)=>p.fill('#par_'+k,''+x);
 const sel=async(k,x)=>p.selectOption('#par_'+k,''+x);
 await click('edit');await show('custom')
 await fill('sizes','1,2');await click('run');assert((await p.innerText('#notice')).includes('16'))
 await sel('kind','external');await fill('judges',8);await fill('n',12);await fill('reps',1200);await fill('rankNoise',2);
 await p.locator('#more summary').click();await fill('a',1);await click('run');assert((await p.innerText('#notice')).includes('20'))
 await fill('a',7);await sel('cols',2);await sel('pair','AD');await fill('h',9);await fill('seed',920);await click('run')
 await p.locator('#custom').waitFor({state:'hidden',timeout:100000})
 assert((await read()).includes('兩欄7級'));await show('rerun')
 const download=async()=>{let [down]=await Promise.all([p.waitForEvent('download'),click('export')]);return JSON.parse(fs.readFileSync(await down.path(),'utf8'))}
 let t=await download();assert.equal(t.version,'2.0.1-r2');assert.equal(t.mode,'custom');assert.equal(t.ballotLength,12);assert.equal(t.config.seed,920);assert.equal(t.config.n,12);assert.equal(t.config.pair,'AD');assert(t.grid[2].acc[0]===t.levels.within.B7[0]);assert(t.grid[2].acc[2]===t.levels.within.R12[0]);
 await switchTab('enough');await p.selectOption('#method','R');assert((await read()).includes('12 件作品'));await switchTab('stress');await p.selectOption('#noise','6');await show('customstress')
 await click('edit');await click('run');await p.locator('#custom').waitFor({state:'hidden',timeout:100000});const t2=await download();assert.deepStrictEqual(t.grid,t2.grid)
 await click('back');await switchTab('compare');await click('edit');await fill('reps',100);await click('run');await p.locator('#custom').waitFor({state:'hidden',timeout:75000})
 assert((await getHead()).includes('精度不足'));await show('precision')
 await click('back');await click('edit');await click('run');await p.waitForTimeout(100);await click('cancel');assert((await p.innerText('#summary')).includes('正式基準'));
 await click('edit');await sel('kind','external');await fill('judges',5);await fill('n',3);await fill('reps',100);await fill('bias',0);await fill('noise',0);await click('run');await p.locator('#custom').waitFor({state:'hidden',timeout:6000});await switchTab('enough');await p.selectOption('#method','R');await show('tiny')
 await click('back');await switchTab('compare')
 console.log('PASS custom/ad/2 columns, signed ties, invalid, readonly, exported fields, repeat, 100 rounds, cancel, 3 works. Errors:',errs)
 assert.equal(errs.length,0);assert.equal(over.length,0)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})