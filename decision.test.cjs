'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),P=require('./decision.cjs'),L=require('./engine.cjs');
const html=fs.readFileSync('HengLiang.html','utf8'),d=JSON.parse(html.split('id="src">')[1].split('</script>')[0]);
const opt={ids:['A7','H7','R8'],need:'all',goal:0,ref:'within',tol:null,ties:null,effect:null,fallback:'none'};
const pick=(ids,x={},a=d)=>P.decide(a,{...opt,ids,...x});
const near=(a,b,tol=1e-9)=>assert(Math.abs(a-b)<tol,[a,b]);
assert.equal(Object.keys(d.paired).length,1577);
let checked=0;
for(let [pair,se]of Object.entries(d.paired)){
 let [a,b]=pair.split('/'),out=pick([a,b]),rev=pick([b,a]);
 assert.equal(out.F,1);
 for(let i=0;i<2;i++){
  near(out.tests[i].diff,-rev.tests[i].diff);near(out.tests[i].hi,-rev.tests[i].lo);
  near(out.tests[i].se,se[i]);near(out.tests[i].hi-out.tests[i].diff,L.qnorm(.975)*se[i]);
 }
 checked++
}
console.log('PASS',checked,'two-family comparisons, both orders, both outcomes');
const demo=pick(opt.ids);
assert.equal(demo.F,3);assert.equal(demo.choice.pick,'A7');
near(demo.tests[2].diff,.6425625);near(demo.tests[2].lo,.604474,1e-6);
near(demo.tests[2].hi,.680651,1e-6);near(demo.tests[2].hi-demo.tests[2].diff,L.qnorm(1-.025/3)*demo.tests[2].se);
assert.equal(pick(opt.ids,{goal:1}).choice.pick,'R8');
assert.equal(pick(opt.ids,{effect:1}).choice.status,'effect');
assert.equal(pick(opt.ids,{effect:1,fallback:'other'}).alternate.id,'R8');
assert.equal(pick(opt.ids,{effect:1,fallback:'tie'}).alternate.id,'A7');
assert.equal(pick(opt.ids,{need:'score'}).eligible.length,2);assert.equal(pick(opt.ids,{need:'four'}).choice.status,'only');
assert.equal(pick(opt.ids,{need:'score'}).F,3);
assert.equal(pick(['H6','R15'],{need:'four'}).choice.status,'empty');
assert.deepEqual(pick(opt.ids,{ties:.2}).eligible,['A7']);assert.equal(pick(opt.ids,{ties:.2}).tieCheck.length,3);
for(let [prefix,j] of [['A',6],['B',7],['H',9],['R',8]]){
 let o=pick([prefix+'5'],{tol:2});assert.equal(o.first,j);assert.equal(o.sustained,j);assert.equal(o.F,71);
 assert.equal(pick([prefix+'5']).first,null)
}
const y=pick(['B5'],{tol:1,ref:'all_R15'}),a=pick(['B5'],{tol:1});
assert.equal(a.first,10);assert.equal(y.first,11);assert.equal(a.rows[8].acc,y.rows[8].acc);
assert.deepEqual(y.rows.slice(7,10).map(r=>r.state),['fail','uncertain','pass']);
assert.equal(pick(['B5'],{tol:y.rows[8].upper,ref:'all_R15'}).rows[8].state,'pass');
assert.equal(pick(['R1'],{tol:0}).first,14);
assert.equal(pick(['R1'],{need:'score',tol:3}).first,null);
assert.equal(pick(['H2'],{tol:0}).first,null);
const fake=structuredClone(d),hh=fs.readFileSync('results/levels.csv','utf8').replaceAll('"','').split(/\r?\n/);
const head=hh.shift().split(',');
for(let row of hh){
 const r=Object.fromEntries(row.split(',').map((v,i)=>[head[i],v]));
 if(r.scenario==='halo5'&&r.design==='all_R15'&&r.method[0]==='H'){
  let u=fake.levels.all_R15[r.method];u[3]=+r.loss;u[4]=+r.se;u[5]=+r.upper;u[7]=+r.one_lower
 }
}
const non=pick(['H5'],{tol:3,ref:'all_R15'},fake);
assert.equal(non.first,5);assert.equal(non.sustained,7);
for(let ids of [[],['A4','B6'],['H2','H5'],['R0'],['R16'],['A21']])assert.throws(()=>pick(ids));
for(let opts of [{tol:-1},{ties:110},{tol:121},{effect:Infinity}])assert.throws(()=>pick(opt.ids,opts));
for(let T of [[1,2,3,4,5],[2,2,3,3,4],Array.from({length:15},(_,i)=>i)]){
 let m=T.length;assert.deepEqual(L.ballot(T,m),L.ballot(T,m-1));
 for(let k=1;k<=m;k++)near(L.ballot(T,k).reduce((x,y)=>x+y),m*(m-1)/2)
}
near(L.metrics([1,2,3],[1,1,2],[1,1,2])[0],100*2.5/3);
for(let [se,diff,status] of [[.08,.6,'precision'],[.01,.001,'unclear'],[.01,.6,'winner'],[0,.6,'degenerate']]){
 let u=structuredClone(d);u.paired['H7/A7']=[se,se];u.levels.within.A7[0]=u.levels.within.H7[0]+diff;
 assert.equal(pick(['H7','A7'],{},u).choice.status,status)
}
console.log('PASS precision, ties, constraints, secondary preferences, three states, both references, nonmonotone halo5, exclusions and invalid requests');
const ext=L.run({...d.config,n:3,kind:'external',judges:1,reps:100,cols:2,pair:'AD',rankNoise:6,shape:'uniform',halo:1,rho:.95});
assert.equal(pick(['R1'],{tol:1},{...ext}).F,59);
assert.equal(pick(['B20','R3'],{},ext).tests.length,2);assert.equal(ext.levels.within.R3[3],0);
console.log('PASS smallest external case, largest granularity, halo=1, uniform and complete ballot')
