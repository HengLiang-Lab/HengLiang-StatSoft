// Source version 2.1. Same engine in Node and the local Web Worker. No network or storage.
'use strict';
const Lab=(()=>{
const defaults={kind:'external',n:12,judges:8,sizes:[],weight:'person',shape:'normal',mu:70,sd:5,rho:.5,bias:4,noise:4,halo:0,a:5,h:10,rankInput:'raw',rankNoise:0,reps:5000,seed:314159265};
const fields={sd:'作品標準差',mu:'平均品質',rho:'面向相關',noise:'單項誤差',bias:'寬嚴差異',halo:'誤差相關',rankNoise:'排序額外誤差',a:'分項級數',h:'整體級數',judges:'評審人數'};
const limits={n:[3,40,1,'作品數'],judges:[1,200,1],mu:[45,85],sd:[.5,12],rho:[0,.95],bias:[0,20],noise:[0,20],halo:[0,1],rankNoise:[0,6,1],a:[2,20,1],h:[2,20,1],reps:[100,10000,1,'模擬輪數'],seed:[0,4294967295,1,'種子']};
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

function run(input,progress=()=>{}){
 const c=validate(input),N=c.reps,n=c.n,m=ballotSize(c),P=n*(n-1)/2,J=roster(c),D={sum:0,ss:0,reject:0,clip:0},full="R"+m;
 if(![2,4].includes(input.cols)||!['AB','AC','AD'].includes(input.pair)||c.rankInput!=='raw')throw Error('請確認選票格式');
 c.cols=input.cols;c.pair=input.pair;
 const ids=['raw',...["H","B","A"].flatMap(k=>Array.from({length:19},(_,j)=>k+(j+2))),...Array.from({length:m},(_,i)=>'R'+(i+1)),...Array.from({length:7},(_,i)=>'S'+i)];
 const pos=Object.fromEntries(ids.map((k,i)=>[k,i])),L=ids.length,all=ids.map(()=>Array.from({length:4},()=>new Float64Array(N)));
 const panel=()=>Array.from({length:L},()=>new Float64Array(n)),p1=panel(),p2=panel();
 const common=Math.sqrt(c.halo)*c.noise,ind=Math.sqrt(1-c.halo)*c.noise,raw=new Float64Array(n),pert=new Float64Array(n),temp=new Float64Array(n),q=new Float64Array(4);
 const den=new Float64Array(n);
 for(const v of J)for(let i of v.items)den[i]+=v.w;
 const u='BCD'.indexOf(c.pair[1])+1,u2=u===1?2:1,u3=u===3?2:3;
 function scores(S,Q,norm){
  for(let row of S)row.fill(0);
  for(let voter of J){
   let w=voter.w,b=norm()*c.bias,o=voter.items.slice();
   for(let i of voter.items){
    let e=norm()*common;
    for(let l=0;l<4;l++){
     let obs=Q[i*4+l]+b+e+ind*norm();
     if(obs<20||obs>100)D.clip++;
     q[l]=Math.max(20,Math.min(100,obs))
    }
    let x=(q[0]+q[1]+q[2]+q[3])/4,x1=(q[0]+q[u])/2,x2=(q[u2]+q[u3])/2;
    raw[i]=x;pert[i]=norm();S[0][i]+=w*x;
    for(let d=2;d<=20;d++){
     S[d-1][i]+=w*grade(x,d);
     S[d+18][i]+=w*(grade(x1,d)+grade(x2,d));
     S[d+37][i]+=w*(grade(q[0],d)+grade(q[1],d)+grade(q[2],d)+grade(q[3],d))
    }
   }
   for(let t=0;t<=6;t++){
    for(let i of o)temp[i]=raw[i]+t*pert[i];
    o.sort((a,b)=>temp[b]-temp[a]);
    for(let a=0;a<m;){
     let b=a+1;
     while(b<m && temp[o[a]]===temp[o[b]])b++;
     let size=b-a;
     for(let j=a;j<b;j++)S[58+m+t][o[j]]+=w*(m-1-(a+b-1)/2);
     if(t===c.rankNoise){
      for(let k=1;k<=m;k++){
       let z=Math.max(0,Math.min(k,b)-a);
       let points=w*(z*(m-1-a-(z-1)/2)+(size-z)*(m-1-k)/2)/size;
       for(let j=a;j<b;j++)S[57+k][o[j]]+=points
      }
     }
     a=b
    }
   }
  }
  for(let j=0;j<L;j++){
   let scale=j<1||j>=58?0:((((j-1)%19)+1)*(j<20?1:j<39?2:4));
   for(let i=0;i<n;i++){
    let y=S[j][i]/den[i];S[j][i]=round(scale?20+80*y/scale:y)
   }
  }
 }
 for(let r=0;r<N;r++){
  const rng=random(mix(c.seed+Math.imul(r,0x9e3779b9)));
  let {T,Q}=generate(c,rng,D);
  if(new Set(T).size!==n)throw Error("模擬真值並列，請檢查資料。");
  scores(p1,Q,rng.normal);scores(p2,Q,rng.normal);
  for(let k=0;k<L;k++){
   const v=metrics(T,p1[k],p2[k],k<58);
   for(let j=0;j<4;j++)all[k][j][r]=v[j]
  }
  if(r%Math.max(1,Math.floor(N/100))===0)progress((r+1)/N)
 }
 const series=(k,i)=>all[pos[k]][i],avg=Object.fromEntries(ids.map((k,j)=>[k,all[j].map(x=>stat(x).avg)]));
 const diff=(a,b,i,coef=1)=>stat(series(a,i).map((x,j)=>coef*(x-series(b,i)[j])));
 const levels={within:{},all_R15:{}};
 for(let k of ids)if(k!=='raw'&&k[0]!=='S'){
  for(let ref of Object.keys(levels)){
   let comp=ref==='within'&&k[0]!=='R'?'raw':full;
   let {avg:z,se}=diff(comp,k,0,P/100);
   levels[ref][k]=[...avg[k].slice(0,3),z,se,z+qnorm(1-.05/(56+m))*se,k[0]==='R'?null:avg[k][3],z-qnorm(1-.05/(56+m))*se]
  }
 }
 // Save paired variability before releasing the per-round arrays.
 const paired={};
 const methods=Object.keys(levels.within);
 for(let j=0;j<methods.length;j++){
   const x=methods[j];
   for(let y of methods.slice(j+1)){
    if(x[0].replace('B','A')===y[0].replace('B','A'))continue;
    paired[x+'/'+y]=[0,1].map(i=>{
     const X=series(x,i),Y=series(y,i);let avg=0,ss=0;
     for(let t=0;t<N;t++){const v=X[t]-Y[t],u=v-avg;avg+=u/(t+1);ss+=u*(v-avg)}
     return Math.sqrt(Math.max(0,ss)/N/(N-1))
    })
   }
 }
 let grid={};
 for(let t=0;t<=6;t++){
  let k=[(c.cols===4?'A':'B')+c.a,'H'+c.h,'S'+t];
  let tests=[],aw='unclear',mw='unclear',precise=[];
  for(let [a,b] of contrasts)for(let i=0;i<2;i++){
   let {avg:z,se}=diff(k[a],k[b],i),hw=se*qnorm(1-.025/21);
   tests.push([a,b,i,z,z-hw,z+hw,se])
  }
  for(let i=0;i<2;i++){
   let list=tests.filter(x=>x[2]===i);
   let ok=list.every(x=>1.95996398454*x[6]<=(i?.02:.1));
   let win=[0,1,2].find(j=>list.filter(x=>x[0]===j||x[1]===j).every(x=>((x[0]===j)===(i===0))?x[4]>0:x[5]<0));
   let result=ok?(win===undefined?'unclear':win):'precision';
   if(i)mw=result;else aw=result
  }
  grid[t]={aw,mw,acc:k.map(z=>avg[z][0]),move:k.map(z=>avg[z][1]),tie:k.map(z=>avg[z][2]),tests}
 }
 if(all[pos[full]][0].some((v,i)=>v!==series('S'+c.rankNoise,0)[i]))throw Error('完整排序的一致性檢查失敗');
 return {config:c,levels,paired,grid,diagnostic:{sd:Math.sqrt(Math.max(0,D.ss-D.sum*D.sum/(N*n))/(N*n-1)),mean:D.sum/(N*n),redraw:D.reject,clipped:D.clip,observations:N*2*m*J.length*4},engine:'Web Worker / xoshiro128**',refs:{raw:avg.raw}}
}
return {run,validate,grade,metrics,ballot,qnorm}
})();
if(typeof module!=='undefined')module.exports=Lab;
if(typeof self!=='undefined'&&typeof document==='undefined')self.onmessage=e=>{
 try{self.postMessage({result:Lab.run(e.data,p=>self.postMessage({progress:p}))})}
 catch(err){self.postMessage({error:err.message})}
};

