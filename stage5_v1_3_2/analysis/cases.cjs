'use strict';
// Invoke the exact decision code included in simulator.html, with no UI or new simulation draws.
const fs=require('node:fs'),path=require('node:path');
const lab=require('../../stage4/src/engine.js'),choice=require('../src/choice.js');
const page=fs.readFileSync(path.join(__dirname,'../simulator.html'),'utf8');
const input=JSON.parse(fs.readFileSync(0,'utf8'));
const read=id=>JSON.parse(page.split('id="'+id+'">')[1].split('</script>')[0]);
const archive=read('archive');
const result={slices:{},effects:{},states:{},tests:{},scan:{}};
for(const [k,obj] of Object.entries(input.slices)){
 const {rows,goal}=obj;
 result.slices[k]=choice.summary(rows,goal);
}
for(const sample of archive){
 result.effects[sample.id]={};
 for(const goal of ['acc','move'])result.effects[sample.id][goal]=choice.effect(sample,goal,1,lab);
}
for(const goal of ['acc','move']){
 const models=input.scan;
 const decisions=models.map(m=>lab.decision(m,goal,models.length));
 result.scan[goal]={across:choice.across(decisions),decisions,effects:models.map(m=>choice.effect(m,goal,models.length,lab))};
}
for(const [k,d] of Object.entries(input.states))result.states[k]=choice.across(d);
const base=result.effects.base.acc;
for(const t of [null,0,1,1.6,2,base.lo,base.hi]){
 result.tests[String(t)]=choice.assess(base,t);
}
result.tests.low=choice.assess({...base,precise:false},0);
result.tests.contact=choice.assess({lo:1,hi:2,precise:true},1);
result.tests.invalid=[];
for(const f of [
 ()=>choice.thresholds({n:12},{acc:67,move:0}),
 ()=>choice.thresholds({n:12},{acc:null,move:-1}),
 ()=>choice.thresholds({n:12},{acc:'1',move:null}),
 ()=>choice.summary([], 'acc'),
 ()=>choice.summary([[100,101,70]],'acc'),
 ()=>choice.summary([[1,null,3]],'move'),
 ()=>choice.across([]),
 ()=>lab.plan(lab.defaults,{key:'sd',values:[2,2]}),
 ()=>lab.validate({...lab.defaults,n:41}),
 ()=>lab.validate({...lab.defaults,judges:0}),
 ()=>lab.validate({...lab.defaults,mu:NaN}),
 ()=>lab.validate({...lab.defaults,rankNoise:3,rankInput:'grade'})
]){
 let fail=false;try{f()}catch(e){fail=true}result.tests.invalid.push(fail)
}
process.stdout.write(JSON.stringify(result));
