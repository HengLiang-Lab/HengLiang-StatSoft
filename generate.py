"""HengLiang 2.0. Paired two-panel experiment. Python 3.12 + NumPy 2.3.5."""
from pathlib import Path
import sys, json, math, csv, gzip, io, argparse, time, hashlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np

SEED=17012027
CASES={'base':{},'bias2':{'bias':2},'bias8':{'bias':8},'sd2':{'sd':2},'sd8':{'sd':8},
       'uniform':{'shape':'uniform'},'rho2':{'rho':.2},'rho8':{'rho':.8},'noise2':{'noise':2},'noise8':{'noise':8},
       'halo2':{'halo':.2},'halo5':{'halo':.5},'halo8':{'halo':.8},**{'ext'+str(i):{'judges':i} for i in [4,8,16]}}
DEFAULT=dict(sd=5,rho=.5,bias=4,noise=4,halo=0,shape='normal',judges=0)
def save(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def rules(m,cross):
    rows=[]
    for s,g,detail in [('H',1,'ABCD'),('B',2,'AB/CD'),('A',4,'A/B/C/D')]:
        for d in range(2,21):rows.append((s+str(d),g,d,detail,0,'mean',0))
    for k in range(1,m+1):rows.append(('R'+str(k),0,0,'ABCD',k,'Borda',0))
    rows.extend([('raw',1,0,'ABCD',0,'mean',0),('graded',1,10,'ABCD',m,'Borda',0)])
    for s,detail in [('C','AC/BD'),('D','AD/BC')]:
        for d in range(2,21):rows.append((s+str(d),2,d,detail,0,'mean',0))
    if cross:rows.extend([('S'+str(i),0,0,'ABCD',m,'Borda',i) for i in range(1,7)])
    return [dict(zip(['method','columns','levels','grouping','depth','aggregation','extra_sd'],r)) for r in rows]

def grade(x,d):return np.floor((x-20)*(d-1)/80+.5)
def borda(x):
    """Return rank indices and tied positions in ascending order. Higher score gets more points."""
    order=np.argsort(x,axis=-1)
    y=np.take_along_axis(x,order,axis=-1)
    tied=np.any(y[...,1:]==y[...,:-1],axis=-1)
    j=np.empty_like(x,dtype='i4')
    np.put_along_axis(j,order,np.arange(x.shape[-1]),axis=-1)
    return j,tied
def ballot(x,order,k):
    m=x.shape[-1]
    if not 1<=k<=m:raise ValueError('invalid k')
    idx,dup=order
    points=np.arange(m,dtype='f8')
    points[:m-k]=(m-k-1)/2
    v=points[idx]
    if np.any(dup):
        xx=x[dup]; a=xx[:,:,None]
        lo=(a>xx[:,None,:]).sum(-1);width=(a==xx[:,None,:]).sum(-1)
        cum=np.cumsum(np.r_[0.,points])
        v[dup]=(cum[lo+width]-cum[lo])/width
    if not np.allclose(v.sum(-1),m*(m-1)/2,atol=1e-8,rtol=0):raise ValueError('point total')
    return v
def run(job):
    case,folder,N=job
    cfg=DEFAULT|CASES[case];ext=cfg['judges'];p=Path(folder)/case;p.mkdir(exist_ok=True)
    n=12 if ext else 16;m=n if ext else n-1
    sizes=[1,2,3,4]*4
    groups=np.repeat(np.arange(n),sizes) if not ext else np.repeat(-1,ext)
    panel=len(groups)
    w=np.ones(panel) if ext else 12/np.repeat(sizes,sizes)
    den=panel if ext else 12*(n-1)
    items=np.array([[i for i in range(n) if i!=g] for g in groups])
    a,b=np.triu_indices(n,1);pairs=len(a)
    stress=case in ['base','bias2','bias8']
    ruleset=rules(m,stress);save(p/'rules.csv',ruleset)
    # Same PCG64 stream per scenario. Split quality draws, judges and rank perturbations.
    streams=[np.random.default_rng(z) for z in np.random.SeedSequence([SEED,n]).spawn(3)]
    qgen,jud,extra=streams
    sd=cfg['sd'];rho=cfg['rho'];amp=sd*math.sqrt(12*(1-rho)/(1+3*rho))
    def sample(size):
        t=70+sd*(qgen.standard_normal(size) if cfg['shape']=='normal' else qgen.uniform(-math.sqrt(3),math.sqrt(3),size))
        u=qgen.uniform(-amp,amp,(size,4))
        return t[:,None]+(u-u.mean(-1,keepdims=True))
    works=[];redraw=clipped=nobs=0;start=time.time()
    audit=[];counts=['right1','tie1','right2','tie2','move2','mae']
    with open(p/'rounds.csv.gz','wb') as rawfile,gzip.GzipFile(fileobj=rawfile,mode='wb',filename='',mtime=0,compresslevel=2) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as fp:
        cw=csv.writer(fp,lineterminator='\n')
        cw.writerow(['scenario','seed','method','round','pairs']+counts)
        for starti in range(0,N,100):
            size=min(100,N-starti)
            q=sample(size*n)
            for t in range(1000):
                bad=((q<20)|(q>100)).any(-1)
                if not bad.any():break
                redraw+=int(bad.sum());q[bad]=sample(bad.sum())
            else:raise ValueError('quality redraw failed')
            works.append(q);q=q.reshape(size,n,4);truth=q.mean(-1)
            ts=np.sign(truth[:,a]-truth[:,b])[:,None,:]
            if not ts.all():raise ValueError('ground truth tie')
            sh=(size,2,panel,m,4)
            rel=cfg['halo']
            x=q[:,None,items,:]+cfg['bias']*jud.normal(size=(*sh[:3],1,1))
            x+=cfg['noise']*(math.sqrt(rel)*jud.normal(size=(*sh[:4],1))+math.sqrt(1-rel)*jud.normal(size=sh))
            clipped+=int(((x<20)|(x>100)).sum());nobs+=x.size
            np.clip(x,20,100,out=x)
            raw=x.mean(-1);rank=borda(raw);d2=extra.normal(size=raw.shape)
            ids=((np.arange(size*2)*n)[:,None,None]+items).ravel()
            def emit(key,v,scale=None):
                y=np.bincount(ids,weights=(v*w[:,None]).ravel(),minlength=size*2*n).reshape(size,2,n)/den
                if scale:y=20+80*y/scale
                y=np.round(y,10)
                delta=np.sign(y[:,:,a]-y[:,:,b])*ts
                right=(delta>0).sum(2).tolist();tie=(delta==0).sum(2).tolist()
                ranks=np.sign(y[...,None,:]-y[...,:,None]).sum(-1)
                mv=np.abs(ranks[:,0]-ranks[:,1]).sum(-1).astype(int).tolist()
                mae=abs(y-truth[:,None,:]).mean((1,2)).round(9).tolist() if scale is not None else ['NA']*size
                cw.writerows((case,SEED,key,starti+i+1,pairs,right[i][0],tie[i][0],right[i][1],tie[i][1],mv[i],mae[i]) for i in range(size))
                if starti==0:
                    audit.extend(dict(method=key,work=i+1,truth=truth[0,i],panel1=y[0,0,i],panel2=y[0,1,i]) for i in range(n))
                    if key in ('A5','R8','raw'):
                        manual=np.array([[np.mean([np.mean(v[0,h][(items==i)&(groups[:,None]==g)]) for g in np.unique(groups) if g!=i]) for i in range(n)] for h in range(2)])
                        if scale:manual=20+80*manual/scale
                        np.testing.assert_allclose(manual,y[0],atol=1e-8,rtol=0)
            emit('raw',raw,0)
            hg=grade(raw,10);emit('graded',ballot(hg,borda(hg),m))
            for k in range(1,m+1):emit('R'+str(k),ballot(raw,rank,k))
            if stress:
                for k in range(1,7):
                    v=raw+k*d2;emit('S'+str(k),ballot(v,borda(v),m))
            pairs2=[((x[...,0]+x[...,j])/2,(x[...,r]+x[...,s])/2) for j,r,s in [(1,2,3),(2,1,3),(3,1,2)]]
            for d in range(2,21):
                emit('H'+str(d),grade(raw,d),d-1)
                emit('A'+str(d),grade(x,d).sum(-1),4*(d-1))
                for name,(u,v) in zip('BCD',pairs2):emit(name+str(d),grade(u,d)+grade(v,d),2*(d-1))
    save(p/'audit.csv',audit)
    allq=np.concatenate(works);t=allq.mean(1)
    cor=np.corrcoef(allq.T)[np.triu_indices(4,1)]
    row=dict(scenario=case,seed=SEED,reps=N,**(cfg|dict(judges=panel)),n=n,pairs=pairs,methods=len(ruleset),rows=N*len(ruleset),
             mean=t.mean(),actual_sd=t.std(ddof=1),actual_rho=cor.mean(),rho_min=cor.min(),rho_max=cor.max(),redrawn=redraw,clipped=clipped,observations=nobs)
    print(case,'rows',row['rows'],round(time.time()-start,1),'s',flush=True)
    return row
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('output',type=Path);ap.add_argument('--quick',action='store_true')
    ap.add_argument('--workers',type=int,default=3)
    args=ap.parse_args();args.output.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        parts=list(pool.map(run,[(case,str(args.output),100 if args.quick else 10000) for case in CASES]))
    save(args.output/'scenarios.csv',parts)
