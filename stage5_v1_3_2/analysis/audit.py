"""Independent ranks and pair counts from per-panel outputs for the stress case."""
from pathlib import Path
import csv,json,subprocess,statistics,math
D=Path(__file__).resolve().parents[1]
P=D.parent
log=['v1.3.2 | 新增核算 | 合成資料 | 2026-12-17']
def note(s):print(s);log.append('PASS '+s)
def close(a,b):
    assert abs(a-b)<1e-9,(a,b)
def counts(t,x,y):
    # Manual midranks relative to higher scores, distinct latent qualities only.
    def rank(a,v):return 1+sum(u>v for u in a)+(a.count(v)-1)/2
    shift=sum(abs(rank(x,u)-rank(y,v)) for u,v in zip(x,y))/len(t)
    total=correct=tied=0
    for i,a in enumerate(t):
        for j in range(i):
            if t[j]==a: continue
            for z in [x,y]:
                total+=1
                tied+=z[i]==z[j]
                correct+=(z[i]-z[j])*(a-t[j])>0
    return [(correct+tied/2)*100/total,shift,tied*100/total]
assert counts([1,2,3],[5,5,5],[7,7,7])==[50,0,100]
assert counts([1,2,3],[1,2,3],[1,2,3])==[100,0,0]
note('B01 三件品質不同，兩批皆全同分。配對準確率 50%、名次變動 0、同分率 100%。兩批皆排對則為 100%、0、0%。')
program="""
const L=require('./stage4/src/engine.js');
const cfg=require('./stage5_v1_3_2/demo_tie.json').config;
const d=L.run(cfg,{audit:(r,j,t,x,y)=>{if(j===0)console.log(JSON.stringify([[...t],[...x],[...y]]))}});
console.log(JSON.stringify(d.methods[0]));
"""
text=subprocess.check_output(['node','-e',program],cwd=P,text=True).splitlines()
web=json.loads(text.pop())
assert len(text)==12000
res=[counts(*json.loads(s)) for s in text]
vals=[statistics.fmean(row) for row in zip(*res)]
for v,k in zip(vals,['acc','move','tie']):close(v,web[k])
assert [round(v,k) for v,k in zip(vals,[2,3,2])]==[53.51,.494,92.29]
note('B02 重算引擎輸出的每輪兩批分數，12,000 輪分項五級。準確率 %.9f%%，變動 %.9f 名，同分率 %.9f%%，差均小於 1e-9。'%tuple(vals))
with (P/'stage3/replication/paired.csv').open(encoding='utf-8-sig') as f:
    cases={v['right']:v for v in csv.DictReader(f) if v['case_id']=='base' and v['metric']=='acc' and v['left']=='R15'}
limits={}
for m in ['H10','A5']:
    rr=cases[m]
    a,lo,hi=[float(rr[key])*1.2 for key in ('estimate','simultaneous_lo','simultaneous_hi')]
    half=statistics.NormalDist().inv_cdf(1-.025/3)*float(rr['mcse'])*1.2
    close(lo,a-half);close(hi,a+half)
    limits[m]=(lo,hi)
    note('B03 完整排序相較 %s 改善 %.5f 對，同時區間 [%.5f, %.5f]。'%(m,a,lo,hi))
assert limits['H10'][1]<2<limits['A5'][0]
for file in ['numeric.json','decision_values.csv']:
    assert (D/'evidence'/file).read_bytes()==(P/'stage5_v1_3_1/evidence'/file).read_bytes()
assert (D/'src/choice.js').read_bytes()==(P/'stage5_v1_3_1/src/choice.js').read_bytes()
note('B04 兩種對照的 2 對判定方向相反。決策函數、兩份數值輸出與 v1.3.1 逐位元相同。')
(D/'evidence/audit.txt').write_text('\n'.join(log)+'\n',encoding='utf8',newline='\n')
