"""Paired 2x2 controls and crossed stress cases. Run from repository root with Python 3.12 + NumPy."""
from pathlib import Path
import csv, math, platform, sys
from statistics import NormalDist
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence'
N,SEED,CHUNK=10000,20261215,100
SIZES=[1,2,3,4]*4
TEAM=np.repeat(np.arange(16),SIZES)
ORDER=np.array([[i for i in range(16) if i!=t] for t in TEAM])
W=(12//np.repeat(SIZES,SIZES))[:,None]
L,R=np.triu_indices(16,1)
Z=NormalDist().inv_cdf
METRIC=['accuracy_pp','move_ranks']

def save(name,rows,folder=OUT):
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

def interval(v,family):
    n=len(v)
    a=float(v.mean())
    se=float(v.std(ddof=1))/math.sqrt(n)
    hw=se*Z(1-.025/family)
    return dict(n=n,estimate=a,mcse=se,half95=Z(.975)*se,family=family,sim_lo=a-hw,sim_hi=a+hw)

def rating(x,d):
    return np.floor((x-20)*((d-1)/80)+.5)

def borda(x):
    # Rank by ordering once. Where values tie, recover average points by explicit comparison.
    ix=x.argsort(axis=-1)
    ordered=np.take_along_axis(x,ix,axis=-1)
    dup=np.any(ordered[...,1:]==ordered[...,:-1],axis=-1)
    ranks=np.empty_like(x,dtype=float)
    np.put_along_axis(ranks,ix,np.arange(15,dtype=float),axis=-1)
    v=x[dup]
    if len(v):
        a=v[:,:,None]
        ranks[dup]=(a>v[:,None,:]).sum(2)+.5*((a==v[:,None,:]).sum(2)-1)
    assert np.all(ranks.sum(-1)==105)
    return ranks

def aggregate(ballots):
    # Every other team has total integer weight 12, unrelated to its size.
    n=len(ballots)
    ids=(np.arange(n*2)*16)[:,None,None]+ORDER
    return (np.bincount(ids.ravel(),weights=(ballots*W).ravel(),minlength=32*n).reshape(n,2,16)/180).round(10)

def evaluate(truth,y):
    sign=np.sign(truth[:,L]-truth[:,R])
    assert (sign!=0).all()
    correct=np.sign(y[:,:,L]-y[:,:,R])*sign[:,None,:]
    acc=50+50*correct.mean((1,2))
    ranks=np.sign(y[...,None,:]-y[...,:,None]).sum(-1)/2+8.5
    shift=np.abs(ranks[:,0]-ranks[:,1]).mean(-1)
    return np.column_stack((acc,shift))

def manual(q,raw,ballots,scores,output,ranking):
    # Independent straight loops, averaging each other team's vote before averaging teams.
    truth=[sum(a)/4 for a in q]
    def rank(v,i):
        return 1+sum(x>v[i] for x in v)+(v.count(v[i])-1)/2
    def eq(x,y):
        return (x>y)-(x<y)
    full=[]
    for p in (0,1):
        boxes=[[[] for _ in range(16)] for k in range(16)]
        for v,g in enumerate(TEAM):
            x=raw[p,v].tolist()
            for j,i in enumerate([k for k in range(16) if k!=g]):
                z=15-rank(x,j) if ranking else x[j]
                assert abs(z-ballots[p,v,j])<1e-9
                boxes[i][g].append(z)
        full.append([round(sum(sum(z)/len(z) for z in box if z)/15,10) for box in boxes])
    np.testing.assert_allclose(full,scores,rtol=0,atol=2e-9)
    pts=0
    for x in full:
        for i in range(16):
            for j in range(i):
                pts+=.5+.5*eq(float(truth[i]),float(truth[j]))*eq(x[i],x[j])
    ab=sum(abs(rank(full[0],i)-rank(full[1],i)) for i in range(16))/16
    np.testing.assert_allclose([100*pts/240,ab],output,rtol=0,atol=1e-10)

def winners(methods,family,**info):
    rows=[]
    for i,j in [('R15','H10'),('R15','A5'),('A5','H10')]:
        for k,metric in enumerate(METRIC):
            rows.append(dict(**info,left=i,right=j,metric=metric,**interval(methods[i][:,k]-methods[j][:,k],family)))
    precise=all(r['half95']<=(.10 if r['metric']==METRIC[0] else .02) for r in rows)
    result=dict(**info,**{name+'_'+METRIC[k]:float(v[:,k].mean()) for name,v in methods.items() for k in range(2)},precision=precise)
    for k,metric in enumerate(METRIC):
        best=(max if k==0 else min)(methods,key=lambda name:methods[name][:,k].mean())
        ch=[r for r in rows if r['metric']==metric and best in (r['left'],r['right'])]
        assert len(ch)==2
        ok=all((r['sim_lo']>0 if (best==r['left'])==(k==0) else r['sim_hi']<0) for r in ch)
        result['winner_'+metric]='insufficient_precision' if not precise else best if ok else 'unclear'
    return rows,result

def main():
    rng=np.random.Generator(np.random.PCG64(SEED))
    results={}
    clips={b:0 for b in (2,4,8)}
    redraw=checks=0
    def works(n):
        t=70+5*rng.normal(size=n)
        d=rng.uniform(-5*math.sqrt(2.4),5*math.sqrt(2.4),size=(n,4))
        return t[:,None]+(d-d.mean(-1,keepdims=True))
    for pos in range(0,N,CHUNK):
        q=works(CHUNK*16)
        while True:
            mask=((q<20)|(q>100)).any(-1)
            if not mask.any(): break
            redraw+=int(mask.sum())
            q[mask]=works(mask.sum())
        q=q.reshape(CHUNK,16,4)
        t=q.mean(-1)
        b0=rng.normal(size=(CHUNK,2,40,1,1))
        x0=q[:,None,ORDER,:]+4*rng.normal(size=(CHUNK,2,40,15,4))
        added=rng.normal(size=(CHUNK,2,40,15))
        for b in (2,4,8):
            def add(name,raw,ranking=False):
                nonlocal checks
                ballots=borda(raw) if ranking else raw
                y=aggregate(ballots)
                out=evaluate(t,y)
                if pos==0:
                    manual(q[0],raw[0],ballots[0],y[0],out[0],ranking)
                    checks+=1
                results.setdefault((b,name),[]).append(out)
            x=x0+b*b0
            clips[b]+=int(((x<20)|(x>100)).sum())
            np.clip(x,20,100,out=x)
            raw=x.mean(-1)
            h=rating(raw,10)
            add('A5',rating(x,5).mean(-1))
            add('H10',h)
            if b==4:
                add('Hraw',raw)
                add('Rgrade',h,True)
                add('A10',rating(x,10).mean(-1))
                add('H5',rating(raw,5))
            for s in range(7): add('S'+str(s),raw+added*s,True)
        if (pos+CHUNK)%2000==0:print(pos+CHUNK,'paired rounds',flush=True)
    data={k:np.concatenate(v) for k,v in results.items()}
    assert len(data)==checks==31 and all(a.shape==(N,2) for a in data.values())
    # Compact lossless scores per round. 2 panels x 120 pairs, tie = half.
    import gzip, io
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'reps.csv.gz').open('wb') as file:
        with gzip.GzipFile(filename='',mode='wb',fileobj=file,mtime=0) as gz:
            with io.TextIOWrapper(gz,encoding='utf-8',newline='') as txt:
                features={'rep':np.arange(1,N+1)}
                for (b,code),values in data.items():
                    for i,factor in enumerate([4.8,32]):
                        integer=np.rint(values[:,i]*factor)
                        np.testing.assert_allclose(integer,values[:,i]*factor,atol=1e-9,rtol=0)
                        features[f'b{b}_{code}_'+('hits2' if i==0 else 'shift2')]=integer
                np.savetxt(txt,np.stack(list(features.values()),axis=1),fmt='%d',delimiter=',',comments='',header=','.join(features.keys()))
    base={name:arr for (b,name),arr in data.items() if b==4}
    base['R15']=base.pop('S0')
    for s in range(1,7):base.pop('S'+str(s))
    save('factor_means',[dict(method=key,metric=metric,**interval(v[:,j],1)) for key,v in base.items() for j,metric in enumerate(METRIC)])
    control=[]
    for name,tests in [('input_and_rule',[('R15','Hraw'),('Rgrade','H10'),('R15','Rgrade'),('Hraw','H10'),('R15','H10'),('interaction',None)]),('levels',[('A5','H5'),('A10','H10'),('A5','H10')])]:
        for l,r in tests:
            x=base[l]-base[r] if r else (base['R15']-base['Hraw'])-(base['Rgrade']-base['H10'])
            for j,metric in enumerate(METRIC):
                control.append(dict(block=name,contrast=(l+'-'+r if r else '(R15-Hraw)-(Rgrade-H10)'),metric=metric,**interval(x[:,j],len(tests))))
    save('factor_contrasts',control)
    cross=[]; summary=[]
    for b in (2,4,8):
        for s in range(7):
            methods={'A5':data[b,'A5'],'H10':data[b,'H10'],'R15':data[b,'S'+str(s)]}
            r,u=winners(methods,63,bias_sd=b,rank_sd=s)
            cross.extend(r);summary.append(u)
    save('grid_contrasts',cross);save('grid_summary',summary)
    interactions=[]
    for comp in ['A5','H10']:
        def gain(b,s):return data[b,'S'+str(s)]-data[b,comp]
        d=(gain(8,3)-gain(8,0))-(gain(2,3)-gain(2,0))
        for j,m in enumerate(METRIC):
            interactions.append(dict(comparator=comp,metric=m,**interval(d[:,j],2)))
    save('grid_interaction',interactions)
    # The same two control methods are used at every s within b. Their difference-in-differences cancels.
    np.testing.assert_allclose([a['estimate'] for a in interactions[:2]],[a['estimate'] for a in interactions[2:]],atol=1e-10)
    print('PASS',N,'rounds for each condition. Seed',SEED,'PCG64; Python',platform.python_version(),'NumPy',np.__version__)
    print('PASS independent loop audits',checks,'; redraw',redraw,'; clipped items by bias SD',clips)
    print('PASS each ballot sums to 105 Borda points. Precision:',sum(s['precision'] for s in summary),'of',len(summary))
    print('max nominal half-widths:',[max(r['half95'] for r in cross if r['metric']==m) for m in METRIC])
if __name__=='__main__':main()
