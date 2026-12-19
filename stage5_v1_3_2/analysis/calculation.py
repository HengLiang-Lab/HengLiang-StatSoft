"""Independent calculations for decision rules and input-quality checks. Standard library only."""
from pathlib import Path
from statistics import NormalDist
from decimal import Decimal
import json, subprocess, math, csv, hashlib
F=Path(__file__).resolve().parents[1]
P=F.parent
S=P/'stage3/replication'
trace=['衡量 v1.3.2 | 2026-12-17 | 合成資料 | Python 獨立核算對照網頁程式','容差為絕對誤差 1e-9，判斷、索引與鍵值須相同。']
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def check(t):
    trace.append('PASS '+t)
def numeric(a,b):
    assert math.isfinite(a) and abs(a-b)<1e-9,(a,b)
def indexed(rs,key):
    d={}
    for r in rs:
        v=tuple(r[k] for k in key)
        if None in v or '' in v or v in d:raise ValueError('missing/duplicate '+repr(v))
        d[v]=r
    return d
def required(x):
    y=float(x)
    if not math.isfinite(y):raise ValueError('not finite')
    return y
def must_fail(f):
    try:f()
    except (KeyError,ValueError,TypeError):return
    raise AssertionError('invalid input accepted')
def independently(rows,goal):
    cols=list(zip(*[[Decimal(str(v)) for v in r] for r in rows]))
    means=[sum(v)/len(v) for v in cols]
    worst=[(min if goal=='acc' else max)(v) for v in cols]
    best=max if goal=='acc' else min
    win=lambda v:[i for i,n in enumerate(v) if n==best(v)]
    return {'mean':list(map(float,means)),'worst':list(map(float,worst)),'meanBest':win(means),'worstBest':win(worst)}
def run():
    fixed=rows(S/'scenarios.csv')
    ids={s['case_id'] for s in fixed}
    assert len(fixed)==len(ids)==13
    mt=indexed(rows(S/'method_summary.csv'),['case_id','method'])
    pt=indexed(rows(S/'paired.csv'),['case_id','left','right','metric'])
    name=['A5','H10','R15']
    for k in ids:
        for j in name:
            r=mt[k,j]
            assert int(r['n'])==5000 and 0<=required(r['accuracy_pct'])<=100 and 0<=required(r['move'])<=15
    check('D01 13 個固定情境 × 三法，39 組各 5,000 輪。按情境、方法連接 R 摘要，無漏接或重複鍵。')
    raw=rows(P/'rank-noise-guide/selection-730413.csv')
    sk=['case','record','method','reference','metric']
    def validated(raw):
        # Reference is empty by design for means, use an explicit sentinel in the key.
        return indexed([{**r,'reference':r['reference'] or '_'} for r in raw],sk)
    x=validated(raw)
    assert len(raw)==len(x)==224 and {int(r['case']) for r in raw}==set(range(1,8))
    for r in raw:
        assert None not in r and None not in r.values()
        assert r['seed']=='730413' and r['reps']=='12000' and int(r['rankNoise'])==int(r['case'])-1
        assert r['n']=='12' and r['judges']=='8' and r['record'] in ('mean','paired','depth')
        required(r['estimate'] if r['record']!='depth' else r['accuracy'])
    must_fail(lambda:validated(raw+[raw[0]]))
    must_fail(lambda:validated([{**raw[0],'method':''}]))
    must_fail(lambda:required(''))
    must_fail(lambda:required('NaN'))
    check('D02 排序額外誤差 0–6 分，種子 730413。每點 12,000 輪、32 筆共 224 筆。加入重複鍵、空鍵、空數字及非有限值均被拒絕。')
    methods=['A5','H10','R12']
    models=[]
    for j in range(1,8):
        sub=[r for r in raw if r['case']==str(j)]
        means=[{k:float(x[str(j),'mean',method,'_',k]['estimate']) for k in ['acc','move']} for method in methods]
        pairs=[dict(i=methods.index(r['method']),j=methods.index(r['reference']),metric=r['metric'],
                   avg=float(r['estimate']),se=float(r['mcse']),half=float(r['hi95'])-float(r['estimate']))
                 for r in sub if r['record']=='paired' and r['metric']!='tie']
        assert len(pairs)==6 and len(sub)==32
        for r in pairs:
            numeric(r['avg'],means[r['i']][r['metric']]-means[r['j']][r['metric']])
            numeric(r['half'],NormalDist().inv_cdf(.975)*r['se'])
        models.append(dict(cfg={'n':12},methods=means,pairs=pairs))
    clear=lambda i:dict(leading=i,clear=True,precise=True)
    states={'consistent':[clear(2)]*3,'changes':[clear(1),clear(0),clear(2)],
            'precision':[clear(2),dict(clear(2),precise=False)],'unresolved':[clear(2),dict(clear(2),clear=False)]}
    cases={'Q11':{'rows':[[92,94,t] for t in (97,95,90)],'goal':'acc'},
           'same_display':{'rows':[[92,94,94.00001],[92,94,94.00001]],'goal':'acc'},
           'all_tie':{'rows':[[1,1,1],[2,2,2]],'goal':'move'},
           'opposite':{'rows':[[.6,.2,.3],[.6,.8,.75]],'goal':'move'}}
    for goal in ['acc','move']:
        for n in [4,7]:
            cases[goal+str(n)]=dict(goal=goal,rows=[[z[goal] for z in m['methods']] for m in models[:n]])
    out=json.loads(subprocess.check_output(['node',str(F/'analysis/cases.cjs')],input=json.dumps(dict(scan=models,states=states,slices=cases)).encode(),cwd=P))
    for k,c in cases.items():
        exp=independently(**c);actual=out['slices'][k]
        for item in ('mean','worst'):
            for v,w in zip(actual[item],exp[item],strict=True):numeric(v,w)
            assert actual[item+'Best']==exp[item+'Best'],k
    assert out['slices']['Q11']['meanBest']==[1,2] and out['slices']['same_display']['meanBest']==[2]
    check('C01 作者驗算案例。預期與實際均為 92%、94%、94%，整體十級和完整排序並列。94% 與 94.00001% 顯示相同，仍只取後者。')
    check('C02 等權與最壞情況共 8 組輸入，核對兩項指標的方向、全並列、測點範圍及最佳方法。0–3 分的全排平均 93.56%，0–6 分為 91.04%，後者整體十級平均 92.62%。')
    for k in states:assert out['states'][k]['kind']==k
    assert set(out['effects'])==ids
    for goal,col in [('acc','accuracy_pct'),('move','move')]:
        for k in ids:
            z=out['effects'][k][goal]
            order=sorted(range(3),key=lambda i:float(mt[k,name[i]][col]),reverse=goal=='acc')
            a,b=order[:2]
            assert [z['leading'],z['other']]==[a,b]
            row=pt.get((k,name[a],name[b],goal)) or pt[k,name[b],name[a],goal]
            factor=(1 if row['left']==name[a] else -1)*(1.2 if goal=='acc' else -1)
            numeric(z['avg'],factor*float(row['estimate']))
            v=sorted(factor*float(row[t]) for t in ['simultaneous_lo','simultaneous_hi'])
            numeric(z['lo'],v[0]);numeric(z['hi'],v[1])
        possible=[]
        for j,m in enumerate(models):
            d=out['scan'][goal]['decisions'][j]
            z=out['scan'][goal]['effects'][j]
            order=sorted(range(3),key=lambda i:m['methods'][i][goal],reverse=goal=='acc')
            a,b=order[:2]
            assert [z['leading'],z['other']]==[a,b]
            sure=True
            for i in order[1:]:
                r=next(p for p in m['pairs'] if p['metric']==goal and {p['i'],p['j']}=={a,i})
                half=NormalDist().inv_cdf(1-.025/21)*r['se']
                avg=abs(m['methods'][a][goal]-m['methods'][i][goal])
                sure=sure and avg>half
                if i==b:
                    for value,num in [('avg',avg),('lo',avg-half),('hi',avg+half)]:
                        numeric(z[value],num*(.66 if goal=='acc' else 1))
            precise=all(r['half']<=(.1 if r['metric']=='acc' else .02) for r in m['pairs'])
            assert d==dict(precise=precise,leading=a,clear=sure)
            possible.append(a if precise and sure else None)
        assert out['scan'][goal]['across']['kind']=='changes'
        if goal=='acc':assert possible[2:4]==[2,1]
        else:assert possible[2] is None
    check('S01 用 R 表格的原始上下界，另用 Python 常態分位數重算。固定情境 26 組改善幅度與區間，掃描 14 組比較、精度、換算與推薦均一致。')
    check('S02 一致領先、推薦改變、精度不足及未能區分均按預期分類。2 分時穩定性未能區分。2 至 3 分準確度領先者從完整排序變為整體十級。')
    z=out['effects']['base']['acc']
    for key,value in [('avg',1.608),('lo',1.554817217269308),('hi',1.661182782730692)]:
        numeric(z[key],value)
    t=out['tests']
    for k,v in {'null':'off','0':'met','1':'met','1.6':'uncertain','2':'short','low':'precision','contact':'uncertain'}.items():assert t[k]==v,(k,t[k])
    assert t[str(z['lo'])]==t[str(z['hi'])]=='uncertain'
    assert len(t['invalid'])==12 and all(t['invalid'])
    check('S03 16 件基準。平均多對 1.608 對，同時 95% 區間 [1.555, 1.661]。門檻 1、1.6、2 對依序為達標、不確定、未達。邊界接觸保留不確定。')
    check('E01 12 個錯誤案例均明確拒絕，包括負值、字串、空結果、非數字、超界、重複測點以及等級排序加額外誤差。')
    # Portable transfer table. R independently checks the Web calculations against raw ballots' counts.
    with (F/'evidence/decision_values.csv').open('w',newline='',encoding='utf8') as fp:
        w=csv.writer(fp,lineterminator='\n')
        w.writerow(['case_id','metric','first','next_id','gain','lower','upper'])
        for k in sorted(ids):
            for g,z in out['effects'][k].items():
                w.writerow([k,g,name[z['leading']],name[z['other']],z['avg'],z['lo'],z['hi']])
    (F/'evidence/numeric.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    (F/'evidence/calculation.txt').write_text('\n'.join(trace)+'\n',encoding='utf8')
    print('\n'.join(trace))
if __name__=='__main__':run()
