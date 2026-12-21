'use strict';
const Policy=(()=>{
const m=c=>c.n-(c.kind==='peer'?1:0);
const key=k=>k[0], num=k=>Number(k.slice(1)),group=k=>key(k)==='B'?'A':key(k);
const label=k=>({A:'四欄',B:'兩欄',H:'整體',R:'前 '}[key(k)]+num(k)+(key(k)==='R'?' 名':' 級'));
function columns(k){return {A:4,B:2,H:1,R:0}[key(k)]}
function limit(k,row,o){
 let r=[];
 if(o.need==='score'&&key(k)==='R')r.push('未提供原始評分');
 if(o.need==='detail'&&columns(k)<2)r.push('未提供分項回饋');
 if(o.need==='four'&&columns(k)!==4)r.push('缺四項原始評分');
 if(o.ties!=null&&row[2]>o.ties)r.push('同分率高於限制');
 return r
}
function validate(data,o){
 const all=data.levels.within;
 if(!Array.isArray(o.ids)||!o.ids.length||o.ids.length>3||o.ids.some(k=>!Object.hasOwn(all,k))||new Set(o.ids.map(group)).size!==o.ids.length)throw Error('請選一至三種方法，各類選一套有效設定。');
 if(!['within','all_R15'].includes(o.ref)||![0,1].includes(o.goal)||!['all','detail','four','score'].includes(o.need)||!['none','other','tie'].includes(o.fallback))throw Error('請確認決策選項。');
 const n=data.config.n;
 for(let [x,max] of [[o.tol,n*(n-1)/2],[o.ties,100],[o.effect,o.goal?n-1:100]])if(x!=null&&(!Number.isFinite(x)||x<0||x>max))throw Error('請確認門檻在有效範圍內。');
}
function assess(ids,rows,tests,i,delta=0){
 if(!ids.length)return {status:'empty'};
 if(ids.length===1)return {status:'only',pick:ids[0]};
 const dir=i===0?1:-1;
 const relevant=tests.filter(t=>t.metric===i);
 if(relevant.some(t=>!Number.isFinite(t.hw)||t.hw>[.10,.02][i]))return {status:'precision'};
 const active=relevant.filter(t=>ids.includes(t.a)&&ids.includes(t.b));
 if(active.length!==ids.length*(ids.length-1)/2)throw Error('缺少配對資料。');
 // A zero estimated variance alone does not establish a strict preference.
 if(active.some(t=>t.se===0 && t.diff!==0))return {status:'degenerate'};
 const wins=(id,d)=>active.filter(t=>[t.a,t.b].includes(id)).every(t=>{
   const bound=dir*(t.a===id?1:-1)>0?t.lo:-t.hi;
   return bound>0&&bound>=d
 });
 const leader=ids.find(k=>wins(k,0));
 if(!leader)return {status:'unclear'};
 if(delta>0&&!wins(leader,delta))return {status:'effect',leader};
 return {status:'winner',pick:leader}
}
function compare(data,o){
 const ids=o.ids, rows=data.levels.within, F=ids.length*(ids.length-1)/2;
 const tests=[],q=F===1?1.959963984540054:2.39397979981851;
 for(let j=0;j<ids.length;j++)for(let b of ids.slice(j+1)){
  const a=ids[j],s=data.paired[a+'/'+b]||data.paired[b+'/'+a];
  if(!s||s.some(x=>!Number.isFinite(x)||x<0))throw Error('缺少配對標準誤。');
  for(let i=0;i<2;i++){
   const diff=rows[a][i]-rows[b][i],se=s[i],radius=q*se;
   tests.push({a,b,metric:i,diff,se,hw:1.959963984540054*se,lo:diff-radius,hi:diff+radius})
  }
 }
 const exclusions=Object.fromEntries(ids.map(k=>[k,limit(k,rows[k],o)]));
 const eligible=ids.filter(k=>!exclusions[k].length);
 const choice=assess(eligible,rows,tests,o.goal,o.effect||0);
 let alternate=null;
 if(['effect','unclear'].includes(choice.status)){
  if(o.fallback==='tie'){
   const low=Math.min(...eligible.map(k=>rows[k][2])),w=eligible.filter(k=>rows[k][2]===low);
   if(w.length===1)alternate={id:w[0],basis:'tie'}
  }
  if(o.fallback==='other'){
   const a=assess(eligible,rows,tests,1-o.goal);
   if(a.status==='winner')alternate={id:a.pick,basis:'other'}
  }
 }
 return {mode:'compare',ids,eligible,exclusions,choice,alternate,F,tests}
}
function depth(data,o){
 const type=key(o.ids[0]),rank=type==='R',ref=rank||o.ref==='all_R15'?'R'+m(data.config):'raw';
 const deck=data.levels[rank?'within':o.ref];
 const ids=Object.keys(deck).filter(k=>key(k)===type).sort((a,b)=>num(a)-num(b));
 const rows=ids.map(k=>{let v=deck[k];return {id:k,level:num(k),avg:v[3],se:v[4],upper:v[5],lower:v[7],acc:v[0],move:v[1],tie:v[2],reasons:limit(k,v,o)}});
 function state(r,t){
  if(r.reasons.length)return 'excluded';
  if(t==null)return 'unset';
  if(!Number.isFinite(r.upper)||!Number.isFinite(r.lower))throw Error('缺少單側界限。');
  if(r.se===0&&!(rank&&r.level>=m(data.config)-1))return 'uncertain';
  return r.upper<=t?'pass':r.lower>t?'fail':'uncertain'
 }
 function at(t){
  let first=null,sustained=null,upper=null;
  for(let r of rows)if(state(r,t)==='pass'){
   if(first===null){first=r.level;upper=r.upper}
   if(!sustained)sustained=r.level
  }else sustained=null;
  return {tol:t,first,sustained,upper}
 }
 for(let r of rows)r.state=state(r,o.tol);
 const scenario=[...new Set([1,2,3,o.tol].filter(t=>t!=null))].sort((a,b)=>a-b);
 return {mode:'depth',rank,type,ref,F:56+m(data.config),rows,...at(o.tol),sensitivity:scenario.map(at)}
}
function decide(data,o){
 validate(data,o);
 const answer=o.ids.length>1?compare(data,o):depth(data,o);
 if(o.ties!=null){
  const delta=Math.max(.1,o.ties*.2);
  answer.tieCheck=[...new Set([Math.max(0,o.ties-delta),o.ties,Math.min(100,o.ties+delta)])].map(ties=>{
   const alt={...o,ties},x=o.ids.length>1?compare(data,alt):depth(data,alt);
   return {ties,eligible:x.eligible,choice:x.choice,first:x.first}
  })
 }
 return answer
}
return {decide,m,columns,label,num,assess}
})();
if(typeof module!=='undefined')module.exports=Policy;
