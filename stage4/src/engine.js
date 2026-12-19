// Source version 1.0. Same engine in Node and the local Web Worker. No network or storage.
'use strict';
const Lab=(()=>{
const defaults={kind:'external',n:12,judges:8,sizes:[],weight:'person',shape:'normal',mu:70,sd:5,rho:.5,bias:4,noise:4,halo:0,a:5,h:10,rankInput:'raw',rankNoise:0,reps:5000,seed:314159265};
const fields={sd:'作品標準差',mu:'平均品質',rho:'面向相關',noise:'單項誤差',bias:'寬嚴差異',halo:'誤差相關',rankNoise:'排序額外誤差',a:'分項級數',h:'整體級數',judges:'評審人數'};
const limits={n:[3,40,1,'作品數'],judges:[1,200,1],mu:[45,85],sd:[.5,12],rho:[0,.95],bias:[0,20],noise:[0,20],halo:[0,1],rankNoise:[0,20],a:[2,100,1],h:[2,100,1],reps:[100,20000,1,'模擬輪數'],seed:[0,4294967295,1,'種子']};
const keys=['acc','move','tie'], contrasts=[[2,1],[2,0],[0,1]];
function validate(x){
 if(!x||typeof x!=='object')throw Error('設定格式無效。');
 let c={};
 for(const k of Object.keys(defaults))c[k]=x[k];
 for(const [k,vals] of Object.entries({kind:['peer','external'],shape:['uniform','normal'],weight:['group','person'],rankInput:['raw','grade']})){
  if(!vals.includes(c[k]))throw Error('無效的模型選項 '+k);
 }
 if(c.kind==='peer'){
  if(!Array.isArray(c.sizes)||c.sizes.length!==c.n||!c.sizes.every(v=>Number.isInteger(v)&&v>=1&&v<=20))throw Error('每件作品須有一個團隊人數，請依作品順序輸入 1–20 的整數。');
  c.sizes=c.sizes.slice();
  c.judges=c.sizes.reduce((s,v)=>s+v,0);
 }else {c.sizes=[];c.weight='person'}
 for(const [k,[lo,hi,integer,lbl]] of Object.entries(limits)){
  if(!Number.isFinite(c[k])||c[k]<lo||c[k]>hi||(integer&&!Number.isInteger(c[k]))) throw Error((lbl||fields[k])+'須為 '+lo+'–'+hi+(integer?' 的整數。':' 之間的數字。'));
 }
 if(c.rankInput==='grade'&&c.rankNoise!==0)throw Error('以整體等級排序時，額外誤差須設為 0，才能使用同一張票。');
 return c
}
function plan(base,scan){
 const c=validate(base);
 if(!scan)return [c];
 if(!Object.hasOwn(fields,scan.key)||(scan.key==='judges'&&c.kind==='peer'))throw Error('此評選方式不支援這項掃描。');
 if(!Array.isArray(scan.values)||scan.values.length<2||scan.values.length>9||new Set(scan.values).size!==scan.values.length)throw Error('掃描請填 2–9 個不重複的值。');
 return [...scan.values].sort((a,b)=>a-b).map(v=>validate({...c,[scan.key]:v}))
}
const ballotSize=c=>c.n-(c.kind==='peer'?1:0);
function roster(c){
 const list=[];
 if(c.kind==='external')for(let t=0;t<c.judges;t++)list.push([-1,1]);
 else c.sizes.forEach((s,i)=>{for(let t=0;t<s;t++)list.push([i,c.weight==='group'?1/s:1])});
 return list.map(([own,w])=>({own,w,items:Array.from({length:c.n},(_,j)=>j).filter(j=>j!==own)}))
}
// xoshiro128** 1.1, Blackman & Vigna (public domain), JS port. Murmur-style 32-bit avalanche for per-round streams.
function mix(z){z=Math.imul(z^(z>>>16),0x7feb352d);z=Math.imul(z^(z>>>15),0x846ca68b);return (z^(z>>>16))>>>0}
function random(seed){
 let a=mix(seed),b=mix(seed+0x9e3779b9),c=mix(seed+0x3c6ef372),d=mix(seed+0xdaa66d2b);
 function uniform(){
  const r=Math.imul(b,5),y=Math.imul((r<<7)|(r>>>25),9),t=b<<9;
  c^=a;d^=b;b^=c;a^=d;c^=t;d=(d<<11)|(d>>>21);
  return ((y>>>0)+.5)/4294967296
 }
 let spare=null;
 function normal(){
  if(spare!==null){let v=spare;spare=null;return v}
  let x,y,s;do{x=2*uniform()-1;y=2*uniform()-1;s=x*x+y*y}while(s>=1||s===0);
  let f=Math.sqrt(-2*Math.log(s)/s);spare=y*f;return x*f
 }
 return {uniform,normal}
}
// Quantile by bisection on the normal survival function, evaluated by Simpson quadrature.
const zcache=new Map();
function qnorm(p){
 if(!(p>0&&p<1))throw Error('無效的機率。');
 if(zcache.has(p))return zcache.get(p);
 if(p<.5)return -qnorm(1-p);
 let low=0,high=9;
 for(let j=0;j<48;j++){
  const mid=(low+high)/2, step=mid/512;
  let a=1+Math.exp(-mid*mid/2);
  for(let i=1;i<512;i++)a+=(i%2?4:2)*Math.exp(-.5*(i*step)**2);
  if(.5+a*step/(3*Math.sqrt(2*Math.PI))<p)low=mid;else high=mid
 }
 zcache.set(p,low);return low
}
function generate(c,rng,diag){
 let T=new Float64Array(c.n),Q=new Float64Array(4*c.n);
 const scale=c.sd*Math.sqrt(12*(1-c.rho)/(1+3*c.rho));
 for(let i=0;i<c.n;i++){
  let ok=false;
  for(let attempt=0;!ok;attempt++){
   if(attempt===10000)throw Error('重抽次數過多，請檢查分布設定。');
   let v=c.mu+c.sd*(c.shape==='normal'?rng.normal():(2*rng.uniform()-1)*Math.sqrt(3)),avg=0;
   for(let j=4*i;j<4*i+4;j++){Q[j]=(rng.uniform()*2-1)*scale;avg+=Q[j]/4}
   ok=true;
   for(let j=4*i;j<4*i+4;j++){Q[j]=v+(Q[j]-avg);if(Q[j]<20||Q[j]>100)ok=false}
   if(!ok){diag.reject++;continue}
   T[i]=v;diag.sum+=v;diag.ss+=v*v
  }
 }
 return {T,Q}
}
const grade=(x,d)=>Math.min(d-1,Math.max(0,Math.floor((x-20)*(d-1)/80+.5)));
const round=x=>Math.round(x*1e10)/1e10;
// Each tied block receives the mean of the occupied position points, even at the cutoff.
function give(order,raw,m,w,scores){
 order.sort((a,b)=>raw[b]-raw[a]);
 let a=0;
 while(a<m){
  let b=a+1;
  while(b<m&&raw[order[a]]===raw[order[b]])b++;
  const size=b-a;
  for(let k=1;k<=m;k++){
   const u=Math.max(0,Math.min(k,b)-a);
   const point=(u*(m-1-a-(u-1)/2)+(size-u)*(m-1-k)/2)/size;
   const row=scores[k+1];
   for(let j=a;j<b;j++)row[order[j]]+=point*w
  }
  a=b
 }
}
function ballot(raw,k){
 const m=raw.length;
 if(!Number.isInteger(k)||k<1||k>m||!raw.every(Number.isFinite))throw Error('無效的排序深度或票值。');
 const s=Array.from({length:m+2},()=>new Float64Array(m));
 give(raw.map((_,i)=>i),raw,m,1,s);return Array.from(s[k+1])
}
function panel(c,Q,people,norm,diag){
 const m=ballotSize(c),n=c.n,raw=new Float64Array(n),den=new Float64Array(n);
 const scores=Array.from({length:m+2},()=>new Float64Array(n));
 const common=Math.sqrt(c.halo)*c.noise,ind=Math.sqrt(1-c.halo)*c.noise;
 for(const voter of people){
  const bias=norm()*c.bias,w=voter.w;
  for(let j=0;j<m;j++){
   const i=voter.items[j],halo=norm()*common;
   let total=0,qa=0;
   for(let f=0;f<4;f++){
    const y=Q[4*i+f]+bias+halo+ind*norm(),x=Math.max(20,Math.min(100,y));
    if(x!==y)diag.clip++;
    total+=x;qa+=grade(x,c.a)
   }
   const avg=total/4,h=grade(avg,c.h),additional=norm()*c.rankNoise;
   den[i]+=w;scores[0][i]+=w*qa;scores[1][i]+=w*h;
   raw[i]=c.rankInput==='grade'?h:avg+additional
  }
  give(voter.items.slice(),raw,m,w,scores)
 }
 for(let i=0;i<n;i++){
  scores[0][i]=round(20+80*scores[0][i]/(4*(c.a-1)*den[i]));
  scores[1][i]=round(20+80*scores[1][i]/((c.h-1)*den[i]));
  for(let k=2;k<m+2;k++)scores[k][i]=round(scores[k][i]/den[i])
 }
 return scores
}
// Order of fields: percent correct, mean absolute shift, tied percentage, absolute score error.
function metrics(T,a,b,numeric=false){
 let points=0,tied=0,pairs=0,shift=0,error=0,n=T.length;
 let delta=new Int32Array(n);
 for(let i=0;i<n;i++){
  for(let j=i+1;j<n;j++){
   const u=Math.sign(T[i]-T[j]),x=Math.sign(a[i]-a[j]),y=Math.sign(b[i]-b[j]);
   delta[i]+=x-y;delta[j]-=x-y;
   if(u===0)continue;
   pairs++;points+=2+u*(x+y);tied+=Number(x===0)+Number(y===0)
  }
  shift+=Math.abs(delta[i]);
  if(numeric)error+=Math.abs(a[i]-T[i])+Math.abs(b[i]-T[i])
 }
 return [pairs?25*points/pairs:null,shift/(2*n),pairs?50*tied/pairs:null,numeric?error/(2*n):null]
}
function stat(x){
 let mean=0,s=0,neg=0,eq=0,n=0;
 for(const v of x){const e=v-mean;mean+=e/++n;s+=e*(v-mean);if(v<0)neg++;if(v===0)eq++}
 return {avg:mean,se:Math.sqrt(Math.max(s,0)/(n*(n-1))),lt:neg/n,eq:eq/n}
}
function quantiles(x){
 const v=x.slice().sort(),at=p=>{let u=p*(v.length-1),i=Math.floor(u);return v[i]+(v[i+1]-v[i])*(u-i)};
 return [at(.1),at(.9)]
}
function run(input,opts={}){
 const cfg=validate(input),c=cfg,N=c.reps,n=c.n,m=ballotSize(c),P=n*(n-1)/2;
 const people=roster(c),diag={sum:0,ss:0,reject:0,clip:0};
 const x=Array.from({length:m+2},()=>Array.from({length:4},()=>new Float64Array(N)));
 for(let r=0;r<N;r++){
  const key=mix(c.seed+Math.imul(r,0x9e3779b9));
  const {Q,T}=generate(c,random(key),diag);
  const left=panel(c,Q,people,random(mix(key^0x5297a4e1)).normal,diag);
  const right=panel(c,Q,people,random(mix(key^0xb1c07fa2)).normal,diag);
  for(let j=0;j<m+2;j++){
   const v=metrics(T,left[j],right[j],j<2);
   if(v[0]===null)throw Error('所有作品的參考分相同，無可比較對。');
   for(let l=0;l<4;l++)x[j][l][r]=v[l];
   if(opts.audit)opts.audit(r,j,T,left[j],right[j],v,Q)
  }
  if(opts.progress&&((r+1)%50===0||r===N-1))opts.progress((r+1)/N)
 }
 const core=[x[0],x[1],x[m+1]];
 const methods=core.map((row,i)=>{
  const a=stat(row[0]),b=stat(row[1]),t=stat(row[2]),[alo,ahi]=quantiles(row[0]),[mlo,mhi]=quantiles(row[1]);
  return {acc:a.avg,ase:a.se,move:b.avg,mse:b.se,tie:t.avg,tse:t.se,mae:i<2?stat(row[3]).avg:null,alo,ahi,mlo,mhi}
 });
 const pairs=[];
 for(const [i,j] of contrasts)keys.forEach((metric,h)=>{
  const d=stat(core[i][h].map((v,r)=>v-core[j][h][r]));
  const half=qnorm(.975)*d.se,corr=qnorm(1-.025/3)*d.se;
  pairs.push({i,j,metric,...d,lo:d.avg-half,hi:d.avg+half,half,low:d.avg-corr,high:d.avg+corr})
 });
 const depths=[];
 for(let k=1;k<=m;k++){
  const t=x[k+1],loss=stat(core[2][0].map((v,r)=>P*(v-t[0][r])/100));
  depths.push({k,extra:loss.avg,se:loss.se,up:loss.avg+qnorm(1-.05/(m-1))*loss.se,acc:stat(t[0]).avg,move:stat(t[1]).avg,tie:stat(t[2]).avg})
 }
 const count=n*N;
 const mean=diag.sum/count;
 return {cfg,methods,pairs,depths,diagnostics:{clip:diag.clip,reject:diag.reject,actualMean:mean,actualSd:Math.sqrt(Math.max(0,diag.ss/count-mean*mean))},arch:false}
}
function precise(model){
 return model.pairs.every(z=>z.metric==='tie'||z.half<=(z.metric==='acc'?.1:.02))
}
// Compare the leading scheme to both alternatives. Never pool replications from a sweep.
function decision(model,metric,multiple=1){
 const sign=metric==='acc'?1:-1;
 const leading=model.methods.map((v,i)=>[i,sign*v[metric]]).sort((a,b)=>b[1]-a[1])[0][0];
 const checks=model.pairs.filter(p=>p.metric===metric&&(p.i===leading||p.j===leading));
 const clear=checks.length===2&&checks.every(p=>sign*(p.i===leading?1:-1)*p.avg>qnorm(1-.025/(3*multiple))*p.se);
 return {leading,clear,precise:precise(model)}
}
function shortest(models,limit){
 if(!models.length||!Number.isFinite(limit)||limit<0)throw Error('請檢查容許差距。');
 const m=models[0].depths.length;
 if(models.some(z=>z.depths.length!==m||z.cfg.n!==models[0].cfg.n))throw Error('共同長度需要相同的作品數與每票件數。');
 const q=qnorm(1-.05/((m-1)*models.length));
 const curve=models[0].depths.map((d,i)=>({k:d.k,up:Math.max(...models.map(t=>models.length===1?t.depths[i].up:t.depths[i].extra+q*t.depths[i].se))}));
 return {curve,first:curve.find(d=>d.up<=limit)||curve.at(-1)}
}
return {defaults,fields,limits,validate,plan,ballotSize,roster,random,qnorm,generate,grade,ballot,metrics,stat,run,precise,decision,shortest}
})();
if(typeof module!=='undefined'&&module.exports)module.exports=Lab;
if(typeof self!=='undefined'&&typeof document==='undefined')self.onmessage=e=>{
 try{
  const list=Lab.plan(e.data.base,e.data.scan),results=[];
  for(let i=0;i<list.length;i++) results.push(Lab.run(list[i],{progress:p=>self.postMessage({progress:(i+p)/list.length})}));
  self.postMessage({results})
 }catch(ex){self.postMessage({error:ex.message})}
};
