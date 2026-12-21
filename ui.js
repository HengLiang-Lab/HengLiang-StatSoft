'use strict';
(()=>{
const $=id=>document.getElementById(id),all=(s,r=document)=>Array.from(r.querySelectorAll(s)),show=(id,b)=>$(id).hidden=!b,val=id=>$(id).value,check=id=>$(id).checked;
const base=JSON.parse($('src').textContent),b=base.config,version='2.1.2-r4.1',cols=Policy.columns;
const fm=(x,n=3)=>x==null?'—':(Math.abs(x)<.5*10**(-n)?0:x).toFixed(n),sg=(x,n=3)=>(x>0?'+':'')+fm(x,n);
const pct=x=>fm(x,2)+'%',diffU=i=>i?'名':'個百分點',metric=i=>['配對準確率','平均名次變動'][i],short=i=>i?'穩定性':'準確度';
const help=(k,name)=>`<button type="button" class="help" aria-label="${name}說明" data-term="${k}">?</button>`;
const count=c=>c.n*(c.n-1)/2,rng=(l,u)=>Array.from({length:u-l+1},(_,j)=>l+j),options=(l,u,text)=>rng(l,u).map(x=>`<option value="${x}">${text(x)}</option>`).join('');
const CN=['零','一','二','三','四','五','六','七','八','九','十'],cn=n=>CN[n]||String(n);
function name(k,c){let j=Policy.num(k);if(k[0]==='R')return j===Policy.m(c)?'完整排序':'前'+(j>10?' '+j+' ':cn(j))+'名';return ({H:'整體',B:'兩欄',A:'四欄'})[k[0]]+(j>10?' '+j+' ':cn(j))+'級'}
function amount(k,c){return cols(k)?cols(k)*Policy.m(c)+' 格':'列出 '+Policy.num(k)+' 名'}
const terms={
 reps:['模擬輪數','一輪會生成一批作品，讓兩批獨立評審各評一次。重複更多輪能降低模擬抽樣誤差，無法消除模型假設的偏差。','16 組、每批 40 人、10,000 輪，指 10,000 次情境重複，每次比較都使用當輪相同的作品。'],
 mu:['平均品質','生成作品前設定的中心。每件作品有四個面向，等權平均即為模擬真值。','預設平均 70 分。若面向超出 20 至 100 會重抽，實際平均可能略有差異。'],
 sd:['品質標準差','作品本身的差距。數字越小，作品水準越接近，先後越難分辨。','基準為 5 分，可以改成 2 或 8 分進行對照。'],
 rho:['面向相關','四項真實品質彼此有多相似。六對面向的目標相關相同。','0.5 代表正相關。這和打分誤差的相關不同。'],
 bias:['評審寬嚴','每位評審有自己的固定加減分，這裡調的是評審間偏移的標準差。','若某人習慣多給 4 分，對每件作品都多給 4 分。接近量尺端點時可能被截斷。'],
 noise:['單項判斷誤差','同一項品質在不同人眼中可能不同。標準差越大，觀察越不精確。','設定 4 分表示誤差分布的標準差為 4，並非每次固定差 4 分。'],
 halo:['誤差相關','同一位評審對某件作品的四項誤差有多少共同成分。','0 表示獨立，1 代表四項誤差完全同步。可以試 0.5 來模擬共同印象。'],
 rankNoise:['排序額外誤差','模擬只在排先後時額外出現的比較、記憶或疲勞干擾。對每位評審看到的每件作品加一個平均為零的常態誤差，再排序。','0 代表無額外干擾，2 代表誤差標準差 2 分。這是可調假設，未量測真人疲勞。'],
 seed:['亂數種子','同樣程式、設定及種子可重現一次模擬。','研究基準使用 Python PCG64。自訂模擬採 xoshiro128**，即使種子相同，兩者也會抽出不同樣本。'],
 acc:['配對準確率','把作品兩兩相比，最終先後與合成真值相符得 1，同分得半分，排反為 0，再取平均。','三對中兩對正確、一對並列，準確率為 2.5 ÷ 3 = 83.33%。這個數字不能解讀成整張排名完全正確的機率。'],
 move:['平均名次變動','同一批作品換一批評審後，每件名次移動多少，取絕對值再平均。數值越小越穩定。','三件分別移動 1、0、1 名，平均 0.667 名。若全部並列也會是零，所以要同時看同分率。'],
 tie:['同分率','最終分數或點數相同的作品對，佔全部作品對的比例。','若 120 對中有 3 對並列，就是 2.5%。同分多會讓名次變動看似較小。'],
 ci:['配對差與 95% 同時區間','先在每輪算左方減右方，再估計平均差。橫線顯示模擬不確定性，已校正同一指標當次比較的組數。區間若包含零，暫時無法確認誰領先。','準確率差 +0.6 個百分點，代表每 120 對平均多排對 0.72 對。換批名次變動則是較小者更穩。'],
 loss:['平均額外錯序','相較參考規則，平均每批多排錯的作品對數。準確率差乘上作品對數，平手算半對。','若準確率從 97% 降到 96%，每 120 對平均多錯 1.2 對。這是平均淨差，每次實際錯序可能更多。'],
 upper:['95% 單側同時上限','同時檢查很多種細度時，為平均額外錯序保留估計誤差。反覆重做整組分析，目標是在至少約 95% 的情況下，所有候選的平均損失都不高於各自上限。','若容許 1 對，估計 0.966 對、上限 1.010 對，仍無法確認達標。只有下限也高於 1 時才判為確認超標。上、下限各自校正。'],
 depth:['首次與持續達標','首次達標是最小可確認合格的級數或排序深度。持續達標指從該設定一直到最細都合格。','若五級達標、六級未確認、七級之後全部達標，首次是五級，持續是七級。分級切點改變，結果不一定單調。']
};
let goal=0,job=null,active=null,cache=null,editing=false;
const params=[['mu','平均品質',45,85],['sd','品質標準差',.5,12],['rho','面向相關',0,.95],['bias','評審寬嚴',0,20],['noise','單項誤差',0,20],['halo','誤差相關',0,1],['rankNoise','排序額外誤差',0,6],['seed','亂數種子',0,4294967295]];
$('numbers').innerHTML=params.map(([k,n,l,h])=>`<div><label for="${k}">${n} ${help(k,n)}</label><input id="${k}" type="number" min="${l}" max="${h}" step="${['rankNoise','seed'].includes(k)?1:'any'}" value="${b[k]}"></div>`).join('');
function modal(title,html){$('modalTitle').textContent=title;$('modalBody').innerHTML=html;$('modal').showModal();$('modal').scrollTop=0}
$('close').onclick=()=>$('modal').close();
document.addEventListener('click',e=>{const k=e.target.closest('[data-term]')?.dataset.term;if(k&&terms[k]){let [t,p,ex]=terms[k];modal(t,`<p>${p}</p><p class="explain">${ex}</p>`);window.dispatchEvent(new CustomEvent('hlhelp',{detail:k}))}});
const many=()=>['A','H','R'].filter(k=>check('pick'+k));
const sizeList=()=>val('sizes').trim().split(/\s*[,，、]\s*|\s+/).map(Number);
const geo=()=>({n:Number(val('n')),kind:val('kind')});
function combo(){return many().map(k=>k==='R'?'R'+val('k'):k==='H'?'H'+val('h'):(val('cols')==='2'?'B':'A')+val('a'))}
function sizeOpen(on){show('sizeBox',on);$('sizeBtn').setAttribute('aria-expanded',on);$('sizeBtn').textContent=on?'收起人數設定':'調整各組人數'}
$('sizeBtn').onclick=()=>sizeOpen($('sizeBox').hidden);
$('equal').onclick=()=>{if($('n').validity.valid&&+val('n')>=3){$('sizes').value=Array(+val('n')).fill(1).join(',');sync()}};
function setGoal(i){goal=i;for(let [j,id] of ['acc','move'].entries())$(id).setAttribute('aria-pressed',i===j);$('effect').value='';sync()}
$('acc').onclick=()=>setGoal(0);$('move').onclick=()=>setGoal(1);
function changeM(refill=false){
 let {n,kind}=geo(),m=Policy.m(geo());if(!Number.isInteger(n)||n<3||n>40)return;
 const sizes=sizeList(),prev=+val('k'),old=Number($('k').dataset.length);
 if(kind==='peer'&&n!==sizes.length){
  $('sizes').value=rng(0,n-1).map(j=>sizes[j]??1).join(',');
  sizeOpen(true)
 }
 $('k').innerHTML=options(1,m,j=>j===m?'全排 '+j+' 名':'前 '+j+' 名');
 const keep=!refill&&prev&&prev!==old;
 if(keep&&prev>m)$('k').add(new Option('前 '+prev+' 名 · 超出範圍',prev));
 $('k').value=keep?prev:m;$('k').dataset.length=m
}
function clean(){
 $('problem').hidden=true;all('.fieldError').forEach(el=>el.remove());all('[aria-invalid]').forEach(el=>el.removeAttribute('aria-invalid'))
}
const needLabel=k=>({all:'名次即可',score:'須有原始分數',detail:'至少兩欄回饋',four:'四項回饋'})[k];
function sync(){
 clean();const items=many(),one=items.length===1,peer=val('kind')==='peer',p=count(geo()),m=Policy.m(geo());
 const a=check('pickA'),h=check('pickH'),r=check('pickR'),s=sizeList();
 show('peers',peer);show('external',!peer);$('sum').textContent=s.length===+val('n')&&s.every(x=>Number.isInteger(x)&&x>0&&x<=20)?s.reduce((a,x)=>a+x,0)+' 人':'請核對人數';
 show('cols',a);show('a',a&&!one);show('h',h&&!one);show('k',r&&!one);
 show('pairBox',a&&val('cols')==='2');show('syncbox',a&&h);if(check('sync')&&a&&h)$('h').value=val('a');$('h').disabled=check('sync')&&a&&h;
 show('single',one);show('refBox',one&&!r);show('multi',!one);show('extra',!one);
 $('viewed').textContent=m>=2&&m<=40?'每人評閱 '+m+' 件':'請核對作品數';
 $('rangeNote').textContent=r?'逐一檢查前 1 至 '+m+' 名，對照完整排序。':'逐一檢查 2 至 20 級，尋找足夠的評分細度。';
 $('tolLabel').textContent='每 '+p+' 對作品平均可多排錯幾對？';
 $('tol').max=p;$('tolHint').textContent=val('tol')&&p>0?'相當於 '+fm(+val('tol')*100/p,2)+' 個百分點。':'不確定時可留白，先比較不同容許值。';
 $('effectLabel').textContent=goal?'最少希望減少的變動（名）':'最少希望提高的準確率（百分點）';
 $('effect').max=goal?Math.max(1,+val('n')-1):100;
 $('needSummary').textContent=needLabel(val('need'))+(val('ties')||!one&&(val('effect')||val('fallback')!=='none')?' · 另有限制':'');
 $('run').disabled=!items.length;$('run').textContent=one?'找最低細度':items.length?'比較 '+items.length+' 套方案':'請選擇評選方式';
 let auto=matchBase(readConfig())&&!check('force');
 $('hint').textContent=(editing?'設定待更新。':'')+(items.length?(auto?'使用研究基準的 10,000 輪合成資料。':'將以這組設定在本機重新模擬。'):'至少勾選一種評選方式。')+(a&&h&&val('a')!==val('h')?' 兩種給分法的欄數與級數同時改變。':'');
}
$('setup').oninput=e=>{if(['n','kind'].includes(e.target.id))changeM();sync()};
$('exampleTol').onclick=()=>{$('tol').value=2;sync()};
function loadBase(){
 HTMLFormElement.prototype.reset.call($('setup'));$('a').value=5;$('h').value=10;changeM(true);sizeOpen(false);$('params').open=$('needs').open=false;setGoal(0)
}
$('reset').onclick=loadBase;
$('a').innerHTML=options(2,20,j=>'每欄 '+j+' 級');$('h').innerHTML=options(2,20,j=>j+' 級');
function readConfig(){
 const peer=val('kind')==='peer',a=check('pickA');
 return {...b,kind:val('kind'),sizes:peer?sizeList():[],judges:peer?sizeList().reduce((x,y)=>x+y,0):+val('judges'),n:+val('n'),weight:peer?val('weight'):'person',reps:+val('reps'),shape:val('shape'),cols:a?+val('cols'):4,pair:a&&val('cols')==='2'?val('pair'):'AB',a:+val('a'),h:+val('h'),...Object.fromEntries(params.map(([k])=>[k,+val(k)]))}
}
function matchBase(c){return Object.keys(b).every(k=>['cols','h','a'].includes(k)||JSON.stringify(b[k])===JSON.stringify(c[k]))}
function issue(msg,id){
 const el=$(id);if(el){const d=el.closest('details');if(d)d.open=true;if(id==='sizes')sizeOpen(true);el.setAttribute('aria-invalid','true');let span=document.createElement('span');span.className='fieldError';span.textContent=msg;el.parentElement.append(span);el.focus()}
 $('problem').textContent=msg;$('problem').hidden=false
}
function readOptions(){
 const opt=k=>val(k)===''?null:+val(k),one=many().length===1;
 return {goal:one?0:goal,need:val('need'),ties:opt('ties'),fallback:one?'none':val('fallback'),effect:one?null:opt('effect'),tol:one?opt('tol'):null,ref:one&&!check('pickR')?val('ref'):'within',ids:combo()}
}
function panel(id){for(let x of ['running','result','setup'])show(x,x===id);window.scrollTo({top:0,behavior:'instant'})}
function finish(data,c,o,mode){
 try{const a=Policy.decide(data,o);active={data,c,o,a,mode};paint();panel('result');$('conclusion').focus({preventScroll:true});editing=false}
 catch(e){panel('setup');issue(e.message)}
}
function kill(){if(job){job.terminate();job=null}}
$('stop').onclick=()=>{kill();panel('setup');$('hint').textContent='已取消，保留原設定。沒有產生新結果。'};
$('setup').onsubmit=e=>{
 e.preventDefault();clean();
 for(let x of all('input[type=number]',$('setup'))){
  if(x.closest('[hidden]'))continue;
  if(!x.validity.valid||(!x.value&&!['effect','ties','tol'].includes(x.id)))return issue('請輸入 '+x.min+' 至 '+x.max+' 之間的'+(x.step==='any'?'數值。':'整數。'),x.id)
 }
 const c=readConfig(),o=readOptions();
 if(!o.ids.length)return issue('請勾選至少一種方法。','pickA');
 if(c.kind==='peer'&&(c.sizes.length!==c.n||c.sizes.some(v=>!Number.isInteger(v)||v<1||v>20)||c.judges>200))return issue('請填 '+c.n+' 組人數，各組 1 至 20 人，合計最多 200 人。','sizes');
 if(o.ids.length>1&&check('pickR')&&+val('k')>Policy.m(c))return issue('本情境只能列前 1 至 '+Policy.m(c)+' 名。','k');
 if(o.ids.length===1)o.ids=[o.ids[0][0]+(check('pickR')?1:2)];
 if(matchBase(c)&&!check('force'))return finish(base,c,o,'fixed');
 const key=JSON.stringify(c);
 if(!check('force')&&cache?.key===key)return finish(cache.data,c,o,'custom');
 kill();panel('running');$('progress').value=0;$('phase').textContent='準備建立 '+c.reps.toLocaleString()+' 輪合成資料…';
 try{
  const uri=URL.createObjectURL(new Blob([$('worker').textContent],{type:'text/javascript'}));
  job=new Worker(uri);URL.revokeObjectURL(uri);
  const task=job;const fail=msg=>{if(job!==task)return;kill();panel('setup');issue(msg)};
  task.onerror=ev=>fail('瀏覽器未能執行本機運算，請下載後以 Chrome 或 Edge 開啟，或載入研究基準。');
  task.onmessage=ev=>{
   if(job!==task)return;
   let {result,error,progress}=ev.data;if(error)return fail(error);
   if(result){cache={key,data:result};kill();finish(result,c,o,'custom');return}
   $('progress').value=100*progress;$('phase').textContent='已計算 '+Math.floor(progress*100)+'% · 共 '+c.reps.toLocaleString()+' 輪'
  };task.postMessage(c)
 }catch(e){kill();panel('setup');issue('無法啟動本機運算，請改用研究基準。')}
};
const tab=(headers,body,cls='')=>`<div class="scroll ${cls}"><table class="${cls}"><thead><tr>${headers.map(t=>'<th scope="col">'+t+'</th>').join('')}</tr></thead><tbody>${body.map(([cells,cl])=>'<tr class="'+(cl||'')+'">'+cells.map((x,i)=>'<td data-label="'+headers[i].split('<')[0].trim()+'">'+x+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
function bars(tests,c){
 const boundNice=Math.max(.001,...tests.map(t=>Math.max(Math.abs(t.lo),Math.abs(t.hi))));
 const step=10**Math.floor(Math.log10(boundNice)),hi=Math.ceil(boundNice/step*2)/2*step;
 const lo=tests.some(t=>t.lo<0)?-hi:0;
 const xx=v=>3+94*(v-lo)/(hi-lo);
 const maxDigits=Math.max(1,Math.min(5,Math.ceil(-Math.log10(hi))+2));
 return '<div class="bars">'+tests.map(t=>{
 let tit=name(t.a,c)+' − '+name(t.b,c);
 let label=tit+' 差 '+sg(t.diff)+'，校正區間 '+fm(t.lo,4)+' 到 '+fm(t.hi,4);
 const vert=(v,a=4,b=33)=>`<line x1="${v}%" x2="${v}%" y1="${a}" y2="${b}"/>`;
 return `<span class="pairname">${tit}</span><svg role="img" aria-label="${label}"><title>${label}</title><g stroke="#dde6df">${[3,26.5,50,73.5,97].map(v=>vert(v,0,37)).join('')}</g><g stroke="#5c8075">${vert(xx(0),0,37)}</g><g stroke="#155647" stroke-width="2.5">${vert(xx(t.lo),12,25)+vert(xx(t.hi),12,25)}<line x1="${xx(t.lo)}%" x2="${xx(t.hi)}%" y1="18.5" y2="18.5"/></g><circle cx="${xx(t.diff)}%" cy="18.5" r="5" fill="#b38335" stroke="#fff"/></svg><b>${sg(t.diff)}</b>`
 }).join('')+'<div class="scale">'+rng(0,4).map(i=>'<span>'+Number(fm(lo+(hi-lo)*i/4,maxDigits))+'</span>').join('')+'</div></div>'
}
function trade(ids,d,c){
 const range=v=>{let l=Math.min(...v),h=Math.max(...v),pad=Math.max(.005,(h-l)*.16);return [l-pad,h+pad]};
 const [x0,x1]=range(ids.map(k=>d[k][0])),[y0,y1]=range(ids.map(k=>d[k][1]));
 const marks=[];
 ids.forEach((k,i)=>{
  let x=(d[k][0]-x0)/(x1-x0)*100,y=(d[k][1]-y0)/(y1-y0)*100;
  const prev=marks.find(v=>Math.abs(v.x-x)<13&&Math.abs(v.y-y)<17);
  if(prev)prev.s.push(i+1);else marks.push({x,y,s:[i+1]})
 });
 return `<div class="chartTop"><h2>準確度與穩定性</h2><small>越靠右上，越準且越穩 · 同分率請見下表</small></div>
 <div class="xy" role="img" aria-label="配對準確率向右增加，名次變動向下增加。依表格順序標號，精確值見下表。"><div>名次變動（名）↓</div><div class="plane">
 ${rng(0,2).map(i=>`<span class="yt" style="top:${i*50}%">${fm(y0+i*(y1-y0)/2)}</span><span class="xt" style="left:${i*50}%">${fm(x0+i*(x1-x0)/2,2)}%</span>`).join('')}
 ${marks.map(t=>`<b style="left:${t.x}%;top:${t.y}%" title="${t.s.map(i=>name(ids[i-1],c)).join('、')}">${t.s.join('·')}</b>`).join('')}</div><center>配對準確率 →</center></div>
 <div class="xykey">${ids.map((k,i)=>`<span><b>${i+1}</b> ${name(k,c)} · 同分 ${pct(d[k][2])}</span>`).join('')}</div>
 <div class="explain">座標依本次數值縮放，僅比較平均表現。${marks.length<ids.length?'相近點合併標號，位置以第一點為準。':''}判斷差距請看「配對差與區間」。</div>`
}
function stress(){
 const a=rng(0,6).map(i=>base.grid['4_'+i].tests[0].slice(3,6));
 const lo=Math.floor(Math.min(0,...a.map(t=>t[1]))),hi=Math.ceil(Math.max(0,...a.map(t=>t[2])));
 const y=t=>(hi-t)/(hi-lo)*100;
 return `<p><strong>完整排序 − 整體十級</strong>　配對準確率差（百分點）</p>
 <div id="stress" class="plane" role="img" aria-label="排序額外誤差標準差從二增至三分，完整排序由領先變成落後。精確差值與區間見下表。">
 ${[hi,0,lo].map(v=>`<span class="yt" style="top:${y(v)}%">${v}</span>`).join('')}
 <div class="zero4" style="top:${y(0)}%"></div>
 ${a.map(([d,l,h],i)=>`<span class="xt" style="left:${(i+.5)/7*100}%">${i}</span><i title="${sg(d)} [${sg(l)}, ${sg(h)}]" style="left:${(i+.5)/7*100}%;top:${y(h)}%;height:${y(l)-y(h)}%"></i>`).join('')}</div>
 <center>排序額外誤差標準差（分）</center><p>點為平均差，細線為 95% 同時區間，區間較窄時會被點遮住，可展開下表查值。高於零有利完整排序。從 2 分到 3 分，差值由 ${sg(a[2][0])} 轉為 ${sg(a[3][0])} 個百分點。這只表示兩個測試點的方向不同。</p>
 <details><summary>檢視固定研究數值</summary>${tab(['誤差','差值','下限','上限'],a.map(([d,l,h],i)=>[[i+' 分',sg(d,4),sg(l,4),sg(h,4)],'']),'compact')}`
}
function comparison({o,a,data,c}){
 const metricID=o.goal,{status,pick,leader}=a.choice,rows=data.levels.within,tag=k=>name(k,c),unit=diffU(metricID),P=count(c);
 const tests=a.tests.filter(t=>t.metric===metricID),v=k=>rows[k][metricID],seq=a.eligible.slice().sort((x,y)=>metricID?v(x)-v(y):v(y)-v(x));
 const explain={
  empty:['所選方案都不符合限制','檢查表中的排除原因。可以修改需求或換一套選票。'],
  only:[(pick?tag(pick):'')+'是唯一符合需求的方案','僅有一套合用，無法據此宣稱它在統計上領先。'],
  precision:['模擬精度不足，先保留判斷','個別差值區間的最大半寬為 '+fm(Math.max(...tests.map(t=>t.hw)),4)+' '+unit+'，超過 '+(metricID?'0.02 名':'0.10 個百分點')+'。'+(c.reps<10000?'可增加模擬輪數再檢視。':'已達輪數上限，建議保留不確定性。')],
  unclear:['目前無法區分哪一套更'+(metricID?'穩定':'準確'),'各項差距達到精度要求，但無法確認同一套方案勝過所有其他候選。區間含零不代表兩者相同。'],
  effect:['優勢尚未確認達到實務要求',(leader?tag(leader):'候選')+'的方向有利，但區間未能支持至少 '+o.effect+' '+unit+'的改善。'],
  degenerate:['差值缺乏變異，需檢查','各輪的差值相同。請檢查誤差設定與輪數，避免把零標準誤當成充分證據。']
 };
 let title,sub,big='';
 if(status==='winner'){
  const second=seq[1],gain=Math.abs(v(pick)-v(second));
  title=tag(pick)+(metricID?'的平均名次變動最小':'的配對準確率最高');
  sub='相較'+tag(second)+'，'+(metricID?'換批平均少移動 '+fm(gain)+' 名。':'提高 '+fm(gain)+' 個百分點，每 '+P+' 對平均約多排對 '+fm(gain*P/100,2)+' 對。');
  if(!metricID&&rows[second][1]<rows[pick][1])sub+=tag(second)+'平均少移動 '+fm(rows[pick][1]-rows[second][1])+' 名，同分率為 '+pct(rows[second][2])+'。';
  if(metricID)sub+='同分率為 '+pct(rows[pick][2])+'，請一併衡量能否分出先後。';
  big=metricID?fm(v(pick))+' 名':pct(v(pick))
 }else [title,sub]=explain[status];
 if(a.alternate)sub+=' 依事先選定的'+(a.alternate.basis==='tie'?'低同分率偏好':short(1-o.goal)+'偏好')+'可考慮'+tag(a.alternate.id)+'，主指標仍保留判斷。';
 const selected=a.ids;const caveat=selected.includes('H'+c.h)&&selected.some(k=>cols(k)>1)?(c.a===c.h?'兩種給分的每欄級數相同。':'欄數和級數同時改變，只能比較這兩套設計。'):'';
 const table=tab(['方案','準確率 '+help('acc','配對準確率'),'名次變動 '+help('move','名次變動'),'同分率 '+help('tie','同分率'),'每人需填'],selected.map(k=>[[tag(k)+(a.exclusions[k].length?'<small>僅供對照，'+a.exclusions[k].join('、').replace('未提供原始評分','沒有原始分數')+'</small>':''),pct(rows[k][0]),fm(rows[k][1])+' 名',pct(rows[k][2]),amount(k,c)],pick===k?'selected':a.exclusions[k].length?'dim':'']),'responsive');
 const body=`<div class="switch4"><button id="ciBtn" aria-pressed="true" aria-controls="ciView">配對差與區間</button><button id="xyBtn" aria-pressed="false" aria-controls="xyView">準確度與穩定性</button></div><div id="ciView"><div class="chartTop"><h2>${metric(metricID)}差（${unit}） ${help('ci','差值區間')}</h2><small>左減右 · ${metricID?'負值':'正值'}有利於左方 · 95% 同時區間</small></div>${bars(tests,c)}</div><div id="xyView" hidden>${trade(selected,rows,c)}</div><div class="load4">每人均看 ${Policy.m(c)} 件<span>填答量見「每人需填」</span></div>${table}<div class="explain">${caveat}填答格數與名次數不能直接換算時間。${selected.some(k=>k.startsWith('R'))?' 排序僅提供相對名次。':''}</div>`;
 const detail=`<h3>逐輪相減後取平均</h3><p>每個指標各校正 ${a.F} 組差，包含僅供對照的方案。個別 95% 半寬須不超過準確率 0.10 個百分點、變動 0.02 名。區間來自配對差，未對反覆嘗試設定作整體校正。</p>`+
 tab(['比較（左減右）','單位','平均差','模擬標準誤','95% 同時區間','個別半寬'],a.tests.map(t=>[[tag(t.a)+' − '+tag(t.b),diffU(t.metric),sg(t.diff,4),fm(t.se,5),interval(t.lo,t.hi),fm(t.hw,5)]]))+
 '<p>例　每輪算左減右。以第一組準確率差為例，平均差 '+sg(tests[0].diff,4)+' ± '+(a.F===3?'2.394':'1.960')+' × '+fm(tests[0].se,5)+' 個百分點。以未四捨五入值判定。每輪均分兩批評審的結果。</p>'+
 tab(['平均絕對分數誤差','單位為原始分數'],selected.map(k=>[[tag(k),cols(k)?fm(rows[k][6])+' 分':'排序不適用']]));
 return {title,sub,big,body,detail}
}
function interval(lo,hi){return '['+fm(lo,5)+', '+fm(hi,5)+']'}
function plot(a,lab){
 const W=760,H=193,rows=a.rows,center=a.first==null?(a.tol==null?0:Math.max(0,rows.findIndex(x=>x.upper<=a.tol))):rows.findIndex(r=>r.level===a.first);
 const start=a.tol==null?0:Math.min(Math.max(0,(a.first===null&&center===0?rows.length-1:center)-2),Math.max(0,rows.length-5));
 const z=a.tol==null?rows:rows.slice(start,start+5);
 const low=Math.min(0,...z.map(r=>r.upper)),hi=Math.max(.01,a.tol||0,...z.map(r=>r.upper));
 const y=v=>143-107*(v-low)/(hi-low),x=j=>87+j*617/Math.max(z.length-1,1);
 const sz=z.length>7?18:18;
 let g=[low,(hi+low)/2,hi].map(v=>`<line x1="72" x2="708" y1="${y(v)}" y2="${y(v)}" stroke="#dee7e1"/><text x="62" text-anchor="end" y="${y(v)+6}" fill="#546861" font-size="16">${Number(fm(v,hi<1?3:1))}</text>`).join('');
 if(a.tol!=null)g+=`<path d="M72 ${y(a.tol)}H708" stroke="#b5822e" stroke-width="2.2" stroke-dasharray="7 5"/>`;
 g+=`<polyline points="${z.map((r,i)=>x(i)+','+y(r.upper)).join(' ')}" fill="none" stroke="#145849" stroke-width="3"/>`;
 for(let [i,r] of z.entries()){
  const first=r.level===a.first,xx=x(i),yy=y(r.upper),txt=lab(r.level);
  g+=`<g><title>${txt} · ${fm(r.upper,5)} 對</title><circle cx="${xx}" cy="${yy}" r="${first?8:5}" fill="${first?'#bc872a':'#14483d'}" stroke="white" stroke-width="1.8"/>`;
  if(z.length<=6)g+=`<text x="${xx}" y="${yy-13}" text-anchor="middle" font-weight="600" stroke="white" stroke-width="6" paint-order="stroke">${fm(r.upper)}</text>`;
  if(z.length<=6||i===z.length-1||i%(Math.ceil(z.length/5))===0&&i<z.length-2)g+=`<text x="${xx}" y="177" text-anchor="middle" font-weight="${first?700:400}">${txt}</text>`;
  g+='</g>'
 }
 return `<svg class="spark" role="img" aria-label="按細度列出額外錯序上限，數值見明細表" fill="#173c31" font-size="${sz}" viewBox="0 0 ${W} ${H}">${g}</svg>`
}
function minimum({o,a,c,data}){
 const P=count(c),m=Policy.m(c),ref=a.ref==='raw'?'未分級平均分':'全排 '+m+' 名',lab=j=>j==null?'未確認':a.rank?j===m?'全排':('前 '+j+' 名'):(j+' 級');
 const description=a.rank?'直接排序':({H:'整體給分',A:'四欄給分',B:'兩欄給分'})[a.type];
 const state={pass:'確認達標',fail:'確認超標',uncertain:'尚無法確認',excluded:'不符合需求',unset:'未設定'};
 const hit=a.rows.find(r=>r.level===a.first),idx=a.rows.indexOf(hit);
 let title,sub;
 if(a.rows.every(r=>r.reasons.length)){
  const incompatible=a.rank&&o.need!=='all'||o.need==='four'&&a.type!=='A'||o.need==='detail'&&a.type==='H';
  if(incompatible){
   const req={score:'原始分數',detail:'至少兩欄分項回饋',four:'四項分數'}[o.need];
   const alt={score:'整體或分項給分',detail:'分項給分',four:'四欄分項給分'}[o.need];
   title=description+'無法提供'+req;
   sub=(a.rank?'直接排序只提供名次。':'目前的評分欄數不足。')+'若只需排名，請按「更改交付要求」，選「名次即可」後重算。若需保留這項要求，請改用'+alt+'。';
   if(a.rows.some(r=>r.reasons.includes('同分率高於限制')))sub+=' 部分設定也超過同分率上限。';
  }else{title='所有設定都超過同分率上限';sub='請核對同分率限制，或改用其他評選方案。'}
 }
 else if(a.tol==null){title='你願意平均多排錯幾對？';sub='先比較下表。選擇容許值後才會指出最低可確認達標的設定。'}
 else if(hit){
  title=(a.rank?(a.first===m?'需完整排序':'至少列出前 '+a.first+' 名'):'每欄至少 '+a.first+' 級')+(a.rank?'，仍須看完 '+m+' 件':'');
  sub=lab(a.first)+'平均多錯 '+fm(hit.avg)+' 對，校正後上限 '+fm(hit.upper)+' 對。';
  if(idx>0){const r=a.rows[idx-1];sub+=lab(r.level)+'的上限為 '+fm(r.upper)+' 對，'+state[r.state]+'。'}
  sub+=a.first===a.sustained?' 此後各設定均符合門檻。':a.sustained?' 中間有例外，從'+lab(a.sustained)+'起才持續達標。':' 更細的設定仍有未達標或未確定者。'
 }else{title='範圍內沒有可確認達標的設定';sub=a.rows.some(r=>r.state==='uncertain')?'部分候選仍有不確定性。請檢視單側上下限與容許值。':'合用設定的單側下限都高於容許值。可檢視不同容許值的代價。'}
 const line=a.tol==null?'完整候選範圍':'金色虛線為 '+a.tol+' 對 · 顯示門檻附近設定';
 const body=`<div class="chartTop"><h2>平均額外錯序的 95% 單側同時上限（對） ${help('upper','單側同時上限')}</h2><small>${line}</small></div>${plot(a,lab)}
 <div class="chartTop"><h2>調整可容許的平均損失 ${help('loss','平均額外錯序')}</h2><small>沿用同一批資料</small></div>`+
 tab(['每 '+P+' 對容許多錯','首次達標 '+help('depth','首次、持續達標'),'持續達標','首次的上限'],a.sensitivity.map(t=>[[`<button type="button" aria-pressed="${t.tol===a.tol}" data-tol="${t.tol}">${t.tol} 對</button> <small>約 ${fm(t.tol/P*100,2)} 個百分點</small>`,lab(t.first),lab(t.sustained),t.upper==null?'—':fm(t.upper)+' 對'],t.tol===a.tol?'selected':'']),'compact')+
 `<div class="pickLine"><label for="newTol">自訂容許值</label><input id="newTol" type="number" min="0" step="any" max="${P}" placeholder="對" value="${a.tol??''}"><button id="applyTol">套用</button>${a.rank?'':'<button id="refSwap">改對照'+(a.ref==='raw'?'全排':'未分級均分')+'</button>'}</div>`;
 const detail=`<p>損失 = 每批 ${P} 對 ×（參考準確率 − 候選準確率），兩個準確率以比例計。參考為${ref}。每一參考設計各校正 ${a.F} 項。平均加減常態分位數 z(1−0.05/${a.F}) 乘模擬標準誤，分別得到單側上、下限。兩界限各自校正。</p>
 <p>上限不高於容許值才確認達標。下限超過容許值才能確認超標。若抽樣標準誤為零但沒有恆等關係，保留不確定性。平均損失可為負，代表這組條件下估計更準。</p>`+
 tab(['設定','判定','平均多錯','標準誤','下限','上限','準確率','變動','同分率','每人需填'],a.rows.map(r=>[[lab(r.level),r.reasons.length?r.reasons.join('、'):state[r.state],fm(r.avg,4),fm(r.se,5),fm(r.lower,5),fm(r.upper,5),pct(r.acc),fm(r.move)+' 名',pct(r.tie),amount(r.id,c)],r.level===a.first?'selected':'']))+
 '<p>損失、標準誤與兩個界限皆以對計。判定採原精度。單一方法搜尋以準確率損失為準，同時列出穩定性與負擔供權衡。</p>';
 return {title,sub,big:'',body,detail,blocked:a.rows.every(r=>r.reasons.some(t=>t!=='同分率高於限制')),eyebrow:description+'　·　對照'+ref+'　·　每 '+P+' 對'+(a.tol==null?'尚未選容許值':'容許平均多錯 '+a.tol+' 對')}
}
function snapshot(){
 const {a,c,data,o,mode}=active,ballotLength=Policy.m(c),P=count(c);
 return {version,analysisVersion:'2.1',source:'synthetic',mode,engine:data.engine,configuration:c,ballotLength,pairsPerPanel:P,settings:o,policy:{paired:true,goal:o.goal===0?'accuracy':'stability',units:['percentage point','rank','percent tied','score MAE'],adjustment:'Bonferroni z per metric / reference',precision:[0.1,0.02]},selection:a,comparisonReference:a.ref??null,searchDomain:a.mode==='depth'?{method:a.type,min:a.rows[0].level,max:a.rows.at(-1).level,family:a.F}:null,selected:a.mode==='depth'?null:a.ids?.map(id=>{const t=data.levels.within[id];return {id,method:name(id,c),accuracy:t[0],movement:t[1],tiePercent:t[2],mae:t[6],entries:amount(id,c),reasons:a.exclusions[id]}}),diagnostics:data.diagnostic,interpretation:$('conclusion').textContent+' '+$('reason').textContent}
}
function saveFile(filename,type,txt){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type}));a.download=filename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
function paint(){
 const {data,c,o,a,mode}=active,one=a.mode==='depth',dg=data.diagnostic;
 const v=one?minimum(active):comparison(active);
 const type=mode==='fixed'?'合成基準資料':'自訂模擬',m=Policy.m(c);
 const st=[one?'最低細度':'方案比較',c.kind==='peer'?'團隊互評':'外部評審',c.n+' 件','每批 '+c.judges+' 人',c.reps.toLocaleString()+' 輪'].join('　·　');
 const md=`<h3>本次設定與診斷</h3><p>${type} · ${data.engine} · 種子 ${c.seed}。每人評閱 ${m} 件，${c.weight==='group'?'組內平均後各組等權':'個人等權'}。每批 ${count(c)} 對，兩批共用作品、各自抽評審。寬嚴標準差 ${c.bias}、單項誤差標準差 ${c.noise}、誤差相關 ${c.halo}、排序額外誤差標準差 ${c.rankNoise}。${o.ids.some(k=>k[0]==='B')?' 兩欄配對為 '+({AB:'AB／CD',AC:'AC／BD',AD:'AD／BC'})[c.pair]+'。':''}</p>
 <p>${c.shape==='normal'?'常態':'均勻'}品質，設定平均 ${c.mu}、標準差 ${c.sd}、面向相關 ${c.rho}。生成後平均 ${fm(dg.mean)}、標準差 ${fm(dg.sd)}。重抽 ${dg.redraw.toLocaleString()} 件，${dg.observations.toLocaleString()} 筆觀察中有 ${dg.clipped.toLocaleString()} 筆超界截斷。${dg.clipped/dg.observations>.05?'超界較多，請留意量尺邊界的影響。':''}</p><p>每一輪是分析單位。區間反映模擬誤差，無法保證真實評審表現、冠軍命中率或實際耗時。自選比較屬探索，固定研究另見上方「研究與方法」。</p>`;
 const tie=a.tieCheck?'<h3>同分上限敏感度</h3><p>依同分率的估計值篩選，並未檢驗其上限。</p>'+tab(['上限',one?'首次達標':'仍符合限制的方案'],a.tieCheck.map(x=>[[fm(x.ties,3)+'%',one?x.first?(a.rank?'前 '+x.first+' 名':x.first+' 級'):'未確認':x.eligible.map(k=>name(k,c)).join('、')||'無'],x.ties===o.ties?'selected':''])):'';
 const details=`<details id="stats"><summary>統計明細與計算範例</summary><div class="more">${v.detail}${tie}${md}</div></details>`;
 $('result').innerHTML=`<div class="footline"><span>${st}</span><button id="edit" class="link">修改設定</button></div><div class="deliver4"><span>交付要求　<strong>${needLabel(o.need)}</strong></span><button id="changeNeed" class="link">更改交付要求</button></div><section class="hero"><div><div class="eyebrow">${v.eyebrow||short(o.goal)+'優先'}　·　${type}</div><h1 tabindex="-1" id="conclusion">${v.title}</h1><p id="reason">${v.sub}</p></div>${v.big?'<strong class="big">'+v.big+'</strong>':''}</section>
 <section class="chartbox" ${v.blocked?"hidden":""}>${v.body}${o.ties!=null?'<p class="note">同分率限制依點估計套用。展開明細可比較較嚴與較寬的限制。</p>':''}</section>
 <div class="below">${details}<button class="link" id="export">匯出設定與結果 ↓</button></div>`;
 $('edit').onclick=()=>{editing=true;active=null;$('result').replaceChildren();panel('setup');sync();$('title').focus({preventScroll:true});window.dispatchEvent(new Event('hledit'))};
 $('changeNeed').onclick=()=>{$('edit').click();$('needs').open=true;$('need').focus({preventScroll:true});$('need').scrollIntoView({block:'center'})};
 if(!one)for(let k of ['ci','xy'])$(k+'Btn').onclick=()=>{for(let t of ['ci','xy']){show(t+'View',k===t);$(t+'Btn').setAttribute('aria-pressed',k===t)}};
 $('export').onclick=()=>saveFile('HengLiang_'+c.seed+'_'+a.mode+'.json','application/json',JSON.stringify(snapshot(),null,2));
 if(one){
  const revise=(t,r)=>{o.tol=t;o.ref=r;$('tol').value=t??'';$('ref').value=r;active.a=Policy.decide(data,o);paint();$('conclusion').focus()};
  all('[data-tol]').forEach(el=>el.onclick=()=>revise(+el.dataset.tol,o.ref));
  $('applyTol').onclick=()=>{if(!$('newTol').reportValidity())return;revise(val('newTol')===''?null:+val('newTol'),o.ref)};
  if($('refSwap'))$('refSwap').onclick=()=>revise(a.tol,o.ref==='within'?'all_R15':'within');
 }
 window.dispatchEvent(new CustomEvent('hlresult',{detail:snapshot()}))
}
$('research').onclick=()=>{
 modal('研究與方法',`<p>主辦人可以比較不同選票，或只選一種，估計最少要給幾級、列幾名。結果採合成作品，適合評選前規劃。</p>
 <h3>如何公平比較</h3><p>每輪讓兩批評審各評一次。同一批評審對同一批作品的四項判斷，分別轉成四欄、兩欄、整體或名次。欄位等權，給分在 20 到 100 之間等距切級，最接近者入選，中點往上。</p>
 <p>例如四項為 64、68、72、80。分別轉為五級後，60、60、80、80 的平均是 70。若先取平均 71 再分級，整體五級就給 80。</p>
 <p>每人看 m 件，列出前 k 名時第 j 名得 m−j 點，未列者均得 (m−k−1)/2 點。並列時均分所占名次的點數。只列前幾名仍要看完所有作品。</p>
 <h3>固定研究 · 控制給分級數</h3><p>固定 16 組、兩批各 40 人、10,000 輪。四欄五級比整體十級低 0.499 個百分點。兩者都用五級時，四欄反而高 0.711 個百分點。不能從前一組推論所有整體法都較準。</p>
 <h3>排序干擾會改變結論嗎？</h3><p>固定研究，獨立於目前設定，固定比較四欄五級、整體十級、全排。寬嚴標準差 4 分，額外誤差以分為單位。每一指標校正 63 組比較。</p>${stress()}${tab(['額外誤差','四欄五級','整體十級','全排'],rng(0,6).map(i=>[[i+' 分',...base.grid['4_'+i].acc.map(pct)],i===2||i===3?'selected':'']),'compact')}
 </details><p>這是模型假設的壓力測試，沒有實測人類疲勞。可回設定頁展開「進階參數」自行改變假設。</p>
 <p class="source">第 10 組 · 程毓庭 · 2.1.2-r4.1 · 2026 年 12 月合成資料。Python 生成、R 配對分析，瀏覽器另可自訂重算。Codex 協助程式及測試。</p>`)
};
loadBase();
})();
