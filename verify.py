"""Independent checks using ordered pairs, NumPy and first-round panel exports."""
from pathlib import Path
import numpy as np
import math, tempfile, csv, sys, json, gzip, itertools, subprocess, statistics
from generate import grade, ballot, borda
from assemble import rows, assemble
from statistics import NormalDist
root=Path(__file__).resolve().parent
def test(rootdata,res,quick):
    checks=0
    assert np.array_equal(grade(np.array([20.,30.,70.,100.]),5),[0,1,3,4])
    for x,k,expected in [([5,4,3,2,1],2,[4,3,1,1,1]),([1,1,1,1,1],2,[2]*5),([5,4,4,2,1],2,[4,2,2,1,1])]:
        a=np.array([x],float)
        assert np.allclose(ballot(a,borda(a),k)[0],expected)
    try:ballot(a,borda(a),0)
    except ValueError:pass
    else:raise AssertionError('bad k not rejected')
    print('PASS hand examples: half-up endpoints, total 10, all ties, tie at cutoff, invalid k')
    scenarios=rows(rootdata/'scenarios.csv')
    for s in scenarios:
        case=s['scenario'];n=int(s['n']);m=15 if n==16 else 12
        aud=rows(rootdata/case/'audit.csv')
        assert len(aud)==int(s['methods'])*n
        first={}
        for key,g in itertools.groupby(aud,lambda x:x['method']):
            a=list(g);y=[float(r['truth']) for r in a]
            def rank(x):return [sum(j>v for j in x)+(x.count(v)+1)/2 for v in x]
            vs=[[float(r[k]) for r in a] for k in ['panel1','panel2']]
            result=[]
            for v in vs:
                signs=[(y[i]-y[j])*(v[i]-v[j]) for i in range(n) for j in range(i)]
                result.extend([sum(a>0 for a in signs),signs.count(0)])
            result.append(round(2*sum(abs(x-z) for x,z in zip(*map(rank,vs)))))
            first[key]=result
        with gzip.open(rootdata/case/'rounds.csv.gz','rt') as f:
            seen=set()
            for v in csv.DictReader(f):
                if v['round']=='1':
                    assert first[v['method']]==[int(v[a]) for a in ['right1','tie1','right2','tie2','move2']]
                    seen.add(v['method']);checks+=1
                if len(seen)==len(first):break
            assert seen==set(first)
    print('PASS independent nested-pair and midrank check, first rounds:',checks)
    with tempfile.TemporaryDirectory() as f:
        p=Path(f)/'audit.csv'
        audit=rows(rootdata/'base/audit.csv')
        a=[['base',1,r['method'],r['work'],r['truth'],r['panel1'],r['panel2']] for r in audit if r['method'] in ['A5','H10','R15']]
        for name,sample,rc in [('normal',a,0),('duplicate',a+a[:1],2),('missing',a[1:],2),('empty',[],2)]:
            with p.open('w',encoding='utf8',newline='') as fp:
                w=csv.writer(fp);w.writerow('case_id rep method work truth panel1 panel2'.split());w.writerows(sample)
            proc=subprocess.run([sys.executable,'-B',str(root/'skills/peer-assessment-check/scripts/check.py'),str(p),'--works','16','--ballot','15'],capture_output=True,text=True)
            assert proc.returncode==rc,proc
            print('skill',name,proc.stdout.strip())
    # Reload saved counts as integer half-correct counts per method; avoid R matrix logic.
    reps=int(scenarios[0]['reps'])
    acc={};move={}
    with gzip.open(rootdata/'base/rounds.csv.gz','rt') as f:
        next(f)
        for l in f:
            _,_,k,r,p,a,b,c,d,x,_=l.split(',')
            if k not in acc:acc[k]=np.empty(reps);move[k]=np.empty(reps)
            acc[k][int(r)-1]=(int(a)*2+int(b)+int(c)*2+int(d))*25/int(p)
            move[k][int(r)-1]=int(x)/32
    errors=[]
    def check(a,b):errors.append(abs(float(a)-float(b)))
    for row in rows(res/'summary.csv'):
        if row['scenario']=='base':
            check(row['acc'],acc[row['method']].mean());check(row['move'],move[row['method']].mean())
    def ci(row,x,fam):
        sd=x.std(ddof=1)/math.sqrt(reps)
        check(row['mean'],x.mean());check(row['mcse'],sd)
        h=NormalDist().inv_cdf(1-.025/fam)*sd
        check(row['upper'],x.mean()+h);check(row['lower'],x.mean()-h)
    for row in rows(res/'contrasts.csv'):
        if row['scenario']=='base':
            s=acc if row['metric']=='acc' else move
            ci(row,s[row['left']]-s[row['right']],39)
    for row in rows(res/'factors.csv'):
        if row['scenario']=='base' and row['test']=='interaction':
            s=acc if row['metric']=='acc' else move
            ci(row,(s['A10']-s['H10'])-(s['A5']-s['H5']),3)
    for row in rows(res/'levels.csv'):
        if row['scenario']=='base':
            x=1.2*(acc[row['reference']]-acc[row['method']]);avg=x.mean();se=x.std(ddof=1)/math.sqrt(reps)
            check(row['loss'],avg);check(row['se'],se)
            for col,fam in [('upper',71),('across',923)]:check(row[col],avg+NormalDist().inv_cdf(1-.05/fam)*se)
    pairs=rows(res/'paired.csv')
    assert len(pairs)==1577
    for row in pairs:
        for w,k in [(acc,'se_acc'),(move,'se_move')]:
            check(row[k],(w[row['left']]-w[row['right']]).std(ddof=1)/math.sqrt(reps))
    print('PASS paired SE (both metrics):',len(pairs)*2)
    assert max(errors)<1e-9
    print('PASS Python against R:',len(errors),'checks, max error',max(errors))
    print('PASS row count',sum(int(r['rows']) for r in scenarios))
    if not quick:
        assert reps==10000
        info=assemble(res)
        t=info['levels']['within']
        for prefix,target in zip('HBAR',[9,7,6,8]):
            assert min(int(k[1:]) for k,z in t.items() if k[0]==prefix and z[5]<=2)==target
        assert info['grid']['4_2']['aw']==2 and info['grid']['4_3']['aw']==1
        print('PASS H9 B7 A6 R8, ranking crossover between SD 2 and 3')
if __name__=='__main__':test(Path(sys.argv[1]),Path(sys.argv[2]),'--quick' in sys.argv)

