"""Python → R 的配對模擬試跑。從專案目錄執行 python stage3/generate.py。"""
from pathlib import Path
from random import Random
from math import sqrt, lcm
from contextlib import ExitStack
import argparse
import csv
import gzip
import io
import sys
import platform
import time
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'verification'))
from demo_scoring_decisions import (IX, LEFT, RIGHT, DEN, grade, combine, rank_votes,
                                    check, make_class, rescale, disturbances, prepare,
                                    twice_points, validate_works, scalar_batch, expected_change)
from demo_quality_correlation import profiles

PILOT_SEED = 791263
CHECK_SEED = 314159265
COLS = ['case_id','rep','method','n_pair','right1','tied1','right2','tied2',
        'shift_x2','sum_score_error','draw_shift']
BASE = dict(shape='normal', sd=5, rho=.5, bias=4, noise=4, halo=0.)
CASES = {'base':{}, 'bias2':{'bias':2}, 'bias8':{'bias':8},
         'uniform':{'shape':'uniform'}, 'sd2':{'sd':2}, 'sd8':{'sd':8},
         'rho2':{'rho':.2}, 'rho8':{'rho':.8}, 'noise2':{'noise':2},
         'noise8':{'noise':8}, 'halo2':{'halo':.2}, 'halo5':{'halo':.5}, 'halo8':{'halo':.8}}
CORE = ('A5','H10','R15')


def cases(mode):
    return {name: dict(**(BASE | overrides), n=40 if mode=="quick" else
                       (5000 if mode=="replication" or name in ('base', 'bias2','bias8') else 1000))
            for name,overrides in CASES.items()}


def evaluate(truth, votes, per_person, scale):
    # 每組票以 12/n_g 加權，合計 180。個人等權時另用共同分母，避免假性同分。
    total = combine(votes, per_person)
    divisor = lcm(*map(int,DEN)) if per_person else 180
    if total.dtype.kind == 'f':
        total = np.round(total,10)
    if scale is None:
        score = total/(2*divisor)
        error = np.full(len(truth), np.nan)
    else:
        levels, count = scale
        score = 20 + 80*(total/(count * divisor) - 1)/(levels - 1)
        error = abs(score-truth[:,None,:]).sum((1,2))
    true_sign = np.sign(truth[:,LEFT] - truth[:,RIGHT])
    valid = true_sign != 0
    n = valid.sum(1)
    if not np.all(n == 120):
        raise ValueError('本批為連續真值，出現參考同分時先檢查配對分母')
    pred = np.sign(total[...,LEFT]-total[...,RIGHT])
    good = (pred*true_sign[:,None,:] > 0).sum(2)
    eq = ((pred == 0) & valid[:,None,:]).sum(2)
    a, b = total[..., :, None], total[..., None, :]
    first = 1 + (a < b).sum(-1)
    count = (a == b).sum(-1)
    ranks2 = 2*first + count - 1
    shift2 = abs(ranks2[:,0]-ranks2[:,1]).sum(1)
    random_shift = expected_change(first,count)
    return (n,good[:,0],eq[:,0],good[:,1],eq[:,1],shift2,error,random_shift),score


def methods(x, extra):
    raw = x.mean(-1)
    full = twice_points(raw)
    assert (full.sum(-1)==210).all()
    analytic, holistic = grade(x,5).sum(-1), grade(raw,10)
    yield 'A5', analytic, False, (5,4)
    yield 'H10', holistic, False, (10,1)
    yield 'R15', full, False, None
    # 同分跨截點時採用第二階段的逐票驗算函式。
    tied = (np.diff(np.sort(raw,axis=-1),axis=-1)==0).any()
    for k in range(1,15):
        partial = (rank_votes(raw,full,k) if tied else
                   np.where(full>=2*(15-k),full,14-k))
        np.testing.assert_allclose(partial.sum(-1),210,rtol=0,atol=1e-10)
        yield f'R{k}', partial, False, None
    if extra:
        for d in (3,4,7,10):
            yield f'A{d}',grade(x,d).sum(-1),False,(d,4)
        for d in (5,7,17,100):
            yield f'H{d}',grade(raw,d),False,(d,1)
        yield 'Hround',np.floor(raw/10+.5).astype(np.int64)-1,False,(9,1)
        for rule in ('low','high','bin'):
            yield 'A5'+rule,grade(x,5,rule).sum(-1),False,(5,4)
            yield 'H10'+rule,grade(raw,10,rule),False,(10,1)
        yield 'Rgrade',twice_points(holistic),False,None
        yield 'R5zero',rank_votes(raw,full,5,True),False,None
        yield 'A5p',analytic,True,(5,4)
        yield 'H10p',holistic,True,(10,1)
        yield 'R15p',full,True,None


def make_works(originals,config,streams):
    normal = int(config['shape']=='normal')
    sd, rho = config['sd'], config['rho']
    main_rng,extra_rng = streams
    works, redraw, redo_profile = [],0,0
    for original in originals:
        w, change = rescale((normal,70,sd),original,main_rng)
        redraw += change
        if rho != .5:
            w, change = profiles(w,[sum(z)/4 for z in w],sd,rho,extra_rng)
            redo_profile += change
        works.append(w)
    q = np.asarray(works)
    validate_works(q)
    return q,redraw,redo_profile


def simulate(out,mode):
    plan = cases(mode)
    seed = CHECK_SEED if mode=="replication" else PILOT_SEED
    start_time = time.perf_counter()
    main_rng = Random(seed)
    impressions = np.random.Generator(np.random.PCG64(seed+100))
    # 相同的總分與基準偏差重抽序列用於寬嚴、誤差和面向相關的配對比較。
    streams = {name:(Random(seed+1000*int(c['shape']=='normal')+700+c['sd']),
                      Random(seed+20000+round(c['rho']*100))) for name,c in plan.items()}
    diagnostics = {name:np.zeros(3,dtype=np.int64) for name in plan}
    rows = 0
    with ExitStack() as stack:
        gz = stack.enter_context((out/'classes.csv.gz').open('wb'))
        z = stack.enter_context(gzip.GzipFile(fileobj=gz,mode='wb',compresslevel=3,mtime=0))
        cw = csv.writer(stack.enter_context(io.TextIOWrapper(z,encoding='utf-8',newline='')))
        cw.writerow(COLS)
        aw = csv.writer(stack.enter_context((out/'audit.csv').open('w',encoding='utf-8',newline='')))
        aw.writerow(['case_id','rep','method','work','truth','panel1','panel2'])
        for start in range(0,max(v['n'] for v in plan.values()),40):
            originals,panels=[],[]
            for _ in range(40):
                originals.append(make_class(main_rng)[0])
                panels.append([list(disturbances(main_rng)) for _ in range(2)])
            u,e = prepare(panels)
            common = impressions.standard_normal(e.shape[:-1]+(1,))
            for name,cfg in plan.items():
                if start>=cfg['n']:
                    continue
                q,redraw,redo = make_works(originals,cfg,streams[name])
                t = q.mean(-1)
                if name=='base':
                    base_t = t.copy()
                elif name not in ('sd2','sd8','uniform'):
                    np.testing.assert_allclose(t,base_t,rtol=0,atol=1e-10)
                h = cfg['halo']
                err = cfg['noise']*(sqrt(1-h)*e/4+sqrt(h)*common)
                x = q[:,None,IX,:] + cfg['bias']*u + err
                diagnostics[name] += (redraw,redo,np.count_nonzero((x<20)|(x>100)))
                np.clip(x,20,100,out=x)
                if start==0 and name in ('base','bias2','bias8'):
                    ref = np.asarray(scalar_batch(q[:2],t[:2],panels[:2],cfg['bias']))
                for key,v,per,scale in methods(x,name=='base'):
                    fields,score = evaluate(t,v,per,scale)
                    if start==0 and name in ('base','bias2','bias8') and key in CORE:
                        n,c1,t1,c2,t2,m2=fields[:6]
                        test = np.column_stack((50*(c1+c2+(t1+t2)/2)/n, m2/32))
                        np.testing.assert_allclose(test[:2],ref[:,CORE.index(key),:],rtol=0,atol=1e-10)
                    if start==0:
                        for b in (0,1):
                            aw.writerows((name,b+1,key,j+1,t[b,j],score[b,0,j],score[b,1,j]) for j in range(16))
                    for b,(n,c1,t1,c2,t2,m2,errsum,draw) in enumerate(zip(*fields)):
                        cw.writerow((name,start+b+1,key,n,c1,t1,c2,t2,m2,
                                     'NA' if np.isnan(errsum) else f'{errsum:.12f}',f'{draw:.12f}'))
                        rows += 1
            if (start+40)%1000==0:
                print(f'{start+40} paired draws, {rows} rows', flush=True)
    with (out/'scenarios.csv').open('w',encoding='utf-8',newline='') as dest:
        w=csv.writer(dest)
        w.writerow(['case_id','seed','shape','sd','rho','bias','noise','halo','n','redraw','redraw_profile','clipped'])
        for name,c in plan.items():
            w.writerow([name,seed,*c.values(),*diagnostics[name]])
    (out/'python_version.txt').write_text(f'Python {platform.python_version()}\nNumPy {np.__version__}\nRandom MT19937, NumPy PCG64\nseed {seed}\nrows {rows}\n',encoding='utf-8')
    print(f'{rows} records in {time.perf_counter()-start_time:.1f}s',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    mode_args = parser.add_mutually_exclusive_group()
    mode_args.add_argument('--quick',action='store_true')
    mode_args.add_argument('--replicate',action='store_true')
    args=parser.parse_args()
    check()
    mode = 'quick' if args.quick else ('replication' if args.replicate else 'pilot')
    folder = HERE/mode
    folder.mkdir(exist_ok=True)
    simulate(folder,mode)
