"""Read-only reconstruction of the original 13 scenarios and the independent-judge example."""
from pathlib import Path
import csv,gzip,hashlib,itertools,math
from statistics import NormalDist
import numpy as np
from experiment import save,interval,winners,METRIC,ROOT
Z=NormalDist().inv_cdf
D=ROOT.parent/'stage3'/'replication'
def read(f):
    with f.open(encoding='utf-8-sig',newline='') as src:return list(csv.DictReader(src))
def table(n):return read(D/(n+'.csv'))
def check(x,y):
    assert abs(float(x)-float(y))<1e-9,(x,y)
def main():
    # The bundle checks its own immutable manifest before reruns. Regenerated tables are compared by value.
    ids=[r['case_id'] for r in table('scenarios')]
    assert len(ids)==13
    scores={(r['case_id'],r['method']):np.full((5000,2),np.nan) for r in table('method_summary')}
    # Raw hit counts for 2 x 120 pairs; ties contribute 1/2. Sum of twice absolute shifts / (2*16).
    with gzip.open(D/'classes.csv.gz','rt') as fh:
        rows=csv.reader(fh); next(rows)
        for n,(i,r,m,k,c1,t1,c2,t2,shift,*_) in enumerate(rows,1):
            j=int(r)-1
            assert k=='120' and 0<=j<5000 and math.isnan(scores[i,m][j,0])
            scores[i,m][j]=[(int(c1)+int(c2)+(int(t1)+int(t2))/2)*100/240,int(shift)/32]
    assert n==1205000
    for a in table('method_summary'):
        v=scores[a['case_id'],a['method']]
        for j,f in enumerate(['accuracy_pct','move']):check(v[:,j].mean(),a[f])
    print('PASS',n,'distinct records and',2*len(scores),'R estimates from counts')
    for tab in ['paired','controls']:
        items=[r for r in table(tab) if r['metric']!='tie']
        for r in items:
            i=r['case_id']
            d=scores[i,r['left']]-scores[i,r['right']]
            compare=interval(d[:,int(r['metric']=='move')],int(r['family']))
            for stat in ['estimate','mcse','sim_lo','sim_hi']:check(compare[stat],r[stat.replace('sim_', 'simultaneous_')])
        print('PASS',tab,len(items),'paired contrasts: effect, MCSE, simultaneous bounds')
    for r in table('hypothesis'):
        def advantage(b):return scores[b,r['comparator']][:,1]-scores[b,'R15'][:,1]
        a=advantage('bias8')
        if r['question']=='increase_8_minus_2':a=a-advantage('bias2')
        v=interval(a,4)
        for stat in ['estimate','mcse','sim_lo','sim_hi']:check(v[stat],r[stat.replace('sim_', 'simultaneous_')])
    print('PASS original stability hypothesis (4 contrasts)')
    comp=[]; result=[]
    for i in ids:
        p,w=winners({m:scores[i,m] for m in ['A5','H10','R15']},39,case_id=i)
        result.append(w);comp+=p
    save('main_simultaneous',comp)
    save('main_recheck',result)
    print('13 scenarios, 39 comparisons per metric:',{(r['winner_accuracy_pp'],r['winner_move_ranks']) for r in result})
    depth=[]
    for r in table('depth'):
        i,k=r['case_id'],int(r['k'])
        x=scores[i,'R15'][:,0];y=scores[i,'R'+str(k)][:,0]
        d=interval(1.2*(x-y),1)
        check(d['estimate'],r['extra_errors']);check(d['mcse'],r['mcse'])
        for m in [14,182]:
            check(d['estimate']+Z(1-.05/m)*d['mcse'],r['upper_'+str(m)])
        depth.append(dict(case_id=i,k=k,acc_pct=y.mean(),move=scores[i,'R'+str(k)][:,1].mean(),loss=d['estimate'],upper14=float(r['upper_14']),upper182=float(r['upper_182'])))
    assert len(depth)==13*15
    summary=[]
    for t in [1,2,3]:
        def pick(cases,f):
            return min(k for k in range(1,16) if max(a[f] for a in depth if a['case_id'] in cases and a['k']==k)<=t)
        for r in table('min_depth'):
            if int(r['tolerance_pairs'])!=t:continue
            i=r['case_id']
            k=pick([i],'upper14')
            assert k==int(r['within_case'])
            entry=next(a for a in depth if a['case_id']==i and a['k']==k)
            summary.append(dict(limit=t,**entry))
        common=pick(ids,'upper182')
        print('limit',t,'base',pick(['base'],'upper14'),'common',common)
        for r in table('common_depth'):
            active=[a['upper182'] for a in depth if a['k']==int(r['k'])]
            check(max(active),r['worst_upper_182'])
            assert (max(active)<=t)==(r['pass_'+str(t)]=='TRUE')
    save('depth_recheck',summary);save('depth_all',depth)

    scans=read(ROOT.parent/'rank-noise-guide'/'selection-730413.csv')
    expected=read(ROOT.parent/'stage4'/'evidence'/'scans.csv')[:7]
    assert len(scans)==224
    for i in range(7):
        for metric,key,sgn in [('acc','accuracy_choice',1),('move','movement_choice',-1)]:
            rows=[r for r in scans if int(r['rankNoise'])==i and r['metric']==metric and r['record']=='paired']
            assert len(rows)==3
            for r in rows:
                for col,s in [('sim_lo',-1),('sim_hi',1)]:
                    check(float(r['estimate'])+s*Z(1-.025/21)*float(r['mcse']),r[col])
            wins={m:0 for m in ['R12','H10','A5']}
            for r in rows:
                if float(r['sim_lo'])>0:wins[r['method' if sgn==1 else 'reference']]+=1
                if float(r['sim_hi'])<0:wins[r['method' if sgn==-1 else 'reference']]+=1
            assert next((k[0] for k,v in wins.items() if v==2),'unclear')==expected[i][key]
    print('PASS 7-point external example, 42 contrasts, 14 recommendations')
if __name__=='__main__':main()
