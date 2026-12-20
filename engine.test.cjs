'use strict'
const fs=require('fs'),assert=require('node:assert/strict'),lab=require('./engine.cjs');
const doc=fs.readFileSync('HengLiang.html','utf8'),inf=JSON.parse(doc.split('id="src">')[1].split('</script>')[0]);
assert.equal(doc.split('id="worker">')[1].split('</script>')[0].trim(),fs.readFileSync('engine.cjs','utf8').trim());
assert.deepEqual(lab.ballot([5,4,4,2,1],2),[4,2,2,1,1]);
assert.deepEqual(lab.ballot([5,5,5,5],2),[1.5,1.5,1.5,1.5]);
assert.deepEqual(lab.metrics([1,2,3],[1,2,3],[3,2,1]),[50,4/3,0,null]);
assert.deepEqual(lab.metrics([1,2,3],[1,1,1],[3,3,3]),[50,0,100,null]);
assert.throws(()=>lab.validate({...inf.config,a:1}));
assert.throws(()=>lab.validate({...inf.config,sizes:[2]}));
assert(Math.abs(lab.qnorm(.975)-1.95996398454)<1e-8);
const small=process.argv.includes('--quick');
const t=lab.run({...inf.config,reps:small?100:10000});
const z=lab.run({...inf.config,reps:100,kind:'external',judges:8,n:12,cols:2,pair:'AC',rankNoise:3});
assert.equal(z.grid[3].acc[2],z.levels.within.R12[0]);assert.equal(z.grid[3].acc[0],z.levels.within.B5[0]);
console.log('PASS JS hand calculations, validation, external scenario, and embedded source.');
if(!small){
let maxZ=0,n=0;
for(const [k,v] of Object.entries(t.grid)){
 const orig=inf.grid['4_'+k];
 v.tests.forEach((row,i)=>{
  const a=orig.tests[i],scale=Math.hypot(a[6],row[6]);
  maxZ=Math.max(maxZ,Math.abs(row[3]-a[3])/scale);n++;
 });
}
for(const [key,arr] of Object.entries(t.levels.within)){
 let y=inf.levels.within[key],den=Math.hypot(arr[4],y[4]);
 if(den===0)assert.equal(arr[3],y[3]);else maxZ=Math.max(maxZ,Math.abs(arr[3]-y[3])/den);
 n++
}
console.log('Cross-engine independent RNG checks',n,'max standardised discrepancy',maxZ,'limit 5',t.grid[0].acc);
assert(maxZ<5)
}
