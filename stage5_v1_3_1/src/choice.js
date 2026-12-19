'use strict';
// Post-processing only. Inputs are full precision values, never formatted table cells.
const Choice=(()=>{
 const ids=[0,1,2];
 function across(decisions){
   if(!decisions.length)throw Error('沒有測點');
   const counts=[0,0,0];let low=0,unclear=0;
   for(const d of decisions){
     if(!d.precise)low++;
     else if(!d.clear)unclear++;
     else if(ids.includes(d.leading))counts[d.leading]++;
     else throw Error('評法代碼錯誤');
   }
   const dominant=counts.indexOf(decisions.length);
   const kind=dominant>=0?'consistent':counts.filter(Boolean).length>1?'changes':low?'precision':'unresolved';
   return {kind,dominant,counts,low,unclear};
 }
 // Exact decimal sums of round-trip JS numbers avoid accidental ties from averaging
 // a rounded presentation string or a last-bit loss in summing one column.
 function decimal(v){
    const [mantissa,power='0']=String(v).split('e');
    const [a,b='']=mantissa.split('.');
    return [BigInt(a+b),Number(power)-b.length];
 }
 function summary(rows,goal){
   if(!['acc','move'].includes(goal)||!rows.length||rows.some(r=>r.length!==3||r.some(v=>!Number.isFinite(v)||v<0||(goal==='acc'&&v>100))))throw Error('跨情境資料有誤');
   const higher=goal==='acc',extreme=higher?Math.min:Math.max;
   const parts=rows.map(row=>row.map(decimal));
   const exponent=Math.min(...parts.flat().map(p=>p[1]));
   const sums=ids.map(i=>parts.reduce((s,row)=>s+row[i][0]*10n**BigInt(row[i][1]-exponent),0n));
   const mean=sums.map(x=>Number(String(x)+'e'+exponent)/rows.length);
   const worst=ids.map(i=>extreme(...rows.map(r=>r[i])));
   function best(a){return ids.filter(i=>a.every(x=>higher?a[i]>=x:a[i]<=x))}
   return {mean,worst,meanBest:best(sums),worstBest:best(worst)};
 }
 function effect(m,goal,multiple,lab){
   const {leading,precise,clear}=lab.decision(m,goal,multiple);
   const acc=goal==='acc', sign=acc?1:-1;
   const other=ids.filter(i=>i!==leading).sort((a,b)=>sign*(m.methods[b][goal]-m.methods[a][goal]))[0];
   const r=m.pairs.find(p=>p.metric===goal&&((p.i===leading&&p.j===other)||(p.j===leading&&p.i===other)));
   if(!r||!Number.isFinite(r.avg)||!Number.isFinite(r.se)||r.se<0)throw Error('配對資料有誤');
   const factor=acc?m.cfg.n*(m.cfg.n-1)/200:1;
   const diff=r.avg*(r.i===leading?sign:-sign),half=lab.qnorm(1-.025/(3*multiple))*r.se;
   return {leading,other,precise,clear,avg:diff*factor,lo:(diff-half)*factor,hi:(diff+half)*factor};
 }
 function assess(x,t){
   if(t===null)return 'off';
   if(!Number.isFinite(t)||t<0)throw Error('門檻無效');
   if(!x.precise)return 'precision';
   if(x.lo>t)return 'met';
   if(x.hi<t)return 'short';
   return 'uncertain'; // touching either boundary stays inconclusive
 }
 function cap(c,key){return key==='acc'?c.n*(c.n-1)/2:c.n-1}
 function thresholds(c,v){
   if(!v||!['acc','move'].every(k=>v[k]===null||(Number.isFinite(v[k])&&v[k]>=0&&v[k]<=cap(c,k))))throw Error('實務門檻超出範圍');
   return {acc:v.acc,move:v.move};
 }
 return {across,summary,effect,assess,cap,thresholds};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=Choice;
