'use strict';
const a=require('node:assert/strict'), L=require('../stage4/src/engine.js');
a.deepEqual(L.ballot([5,4,3,2,1],2),[4,3,1,1,1]);
a.deepEqual(L.metrics([3,2,1],[2,2,2],[2,2,2]).slice(0,3),[50,0,100]);
a.throws(()=>L.validate({...L.defaults,n:1}));
const data=[0,1,2,3,4].map(rankNoise=>L.run({...L.defaults,rankNoise}));
a.equal(data[0].methods[2].acc.toFixed(2),'95.05');a.equal(data[0].methods[2].move.toFixed(3),'0.692');
a.equal(data[2].methods[2].acc.toFixed(2),'93.13');
a.equal(data[3].methods[1].acc.toFixed(2),'92.54');
for(let i of [2,3]){
 const expected=i===2?2:1;
 for(const n of [1,5])a.deepEqual(L.decision(data[i],'acc',n),{leading:expected,clear:true,precise:true});
}
a.equal(L.decision(data[2],'move').clear,false);
a.equal(L.shortest([data[2]],2).first.k,6);
a.equal(L.run({...L.defaults,judges:10}).methods[2].acc.toFixed(2),'95.56');
console.log('PASS: five-item hand check, all ties, invalid size, 12/8 estimates, stability ambiguity, 2 to 3 reversal, depth and 12/10 rerun.');
