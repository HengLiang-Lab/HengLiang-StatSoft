"""第六步教學試算。保留同資料夾的模擬及計分模組，需 Python 3.10+ 與 NumPy。
從專案根目錄執行 py -3 verification/demo_class_validation.py 產生 Markdown。
"""
from itertools import combinations
from math import sqrt
from random import Random
import numpy as np
from demo_quality_correlation import prepare, fast_batch, scalar_batch, G, WEIGHTS
from demo_quality_parameters import rescale
from demo_quality_shape import (
    M, K, METHODS, NOISE, OTHER, PAIR, SEED, SIZES, make_class,
    disturbances, validate
)

FRESH = 20261213
BATCH = 32
GROUP = np.asarray(G)
IX = np.array([OTHER[g] for g in G])
PAIRS = list(combinations(range(4), 2))
MU, SD, BIAS = 70, 5, 4
NAMES = ("自然抽樣", "僅移至平均 70", "逐班調為平均 70、樣本 SD 5")
COMPARE = [(2,1),(2,0),(1,0)]


def ensure(test, message):
    if not test:
        raise ValueError(message)


def schedule(idx):
    ensure(idx.shape == (40,15), "缺少評審或作品")
    ensure((idx != GROUP[:,None]).all(), "含自評")
    ensure((np.sort(idx,axis=-1)==IX).all(), "外組作品重複、漏列或越界")
    counts = np.bincount(idx.ravel(), minlength=M)
    ensure((counts == 40-np.asarray(SIZES)).all(), "外組人數錯誤")
    total = np.bincount(idx.ravel(), weights=np.repeat(WEIGHTS,15), minlength=M)
    ensure((total==12*15).all(), "外組權重未等權")


def validate_works(w):
    ensure(w.ndim==3 and w.shape[1:]==(16,4), "作品欄數錯誤")
    ensure(np.isfinite(w).all(), "資料缺失")
    ensure(w.min()>=20 and w.max()<=100, "真實面向越界")


def unit_tests():
    validate()
    ensure((M,K,len(G),NOISE,len(PAIR))==(16,4,40,4,120), "設計常數變動")
    ensure(tuple(SIZES)==(1,2,3,4)*4, "組員數不符")
    schedule(IX)
    invalid = []
    for source,change,why in [(IX,(0,0,G[0]),"含自評"),
                              (IX,(0,0,IX[0,1]),"外組作品重複、漏列或越界"),
                              (np.zeros((1,16,4)),(0,0,np.nan),"資料缺失"),
                              (np.full((1,16,4),70.),(0,0,101.),"真實面向越界")]:
        x = source.copy()
        x[change[0],change[1]] = change[2]
        try:
            (schedule if x.ndim==2 else validate_works)(x)
        except ValueError as exc:
            ensure(str(exc)==why, "無效輸入未取得預期回應")
            invalid.append(why)
        else:
            raise AssertionError(why)
    # 16 件品質都在兩種打分法各自同一格，排序應能區別。兩批評審沒有任何誤差。
    t = 66+np.arange(16)*.1
    w = np.repeat(t[None,:,None],4,axis=2)
    zero = (np.zeros((1,2,40,1,1)),np.zeros((1,2,40,15,4)))
    known = fast_batch(w,t[None,:],zero,0)[0]
    np.testing.assert_allclose(known,[[50,0],[50,0],[100,0]],rtol=0,atol=1e-10)
    return invalid


def stats(x):
    # 每班各存一列。檢核分布的單位為原始抽樣，沒有把一個寬嚴值重複計 60 次。
    return np.stack([x.mean(1),(x*x).mean(1)],axis=1)


def cor_inputs(x):
    return np.column_stack([x.mean(1),(x*x).mean(1)] +
                           [(x[:,:,i]*x[:,:,j]).mean(1) for i,j in PAIRS])


def run(seed,n):
    rng = Random(seed)
    retry = Random(seed+1000+700+5)
    checks, bymethod, checks_all = [], [], []
    redraw, clipped = 0,0
    for start in range(0,n,BATCH):
        b = min(BATCH,n-start)
        batch, panels = [], []
        for _ in range(b):
            initial = make_class(rng)[0]
            q,changed = rescale((1,MU,SD),initial,retry)
            redraw += changed
            batch.append(q)
            panels.append([list(disturbances(rng)) for _ in range(2)])
        w = np.asarray(batch)
        validate_works(w)
        t = w.mean(-1)
        center = t.mean(1)
        dev = t.std(1,ddof=1)
        ensure((dev>0).all(), "無法按班級標準化")
        offset,errors = prepare(panels)
        ensure(offset.shape==(b,2,40,1,1) and errors.shape==(b,2,40,15,4), "抽樣維度錯誤")
        ensure(np.isfinite(errors).all() and np.isfinite(offset).all(), "抽樣缺失")
        obs = w[:,None,IX,:]+BIAS*offset+errors
        clipped += np.count_nonzero((obs>100)|(obs<20))
        bias = BIAS*offset.reshape(b,-1)
        e = errors.reshape(b,-1,4)
        flat = e.reshape(b,-1)
        checks.append(np.column_stack([center,dev,stats(t),stats(bias),
                           stats(flat),stats(e.mean(2)),cor_inputs(w),cor_inputs(e)]))
        within = [((abs(v-c)<=sd)*1.).mean(1) for v,c,sd in
                  [(t,MU,SD),(bias,0,BIAS),(flat,0,NOISE)]]
        checks_all.append(np.column_stack(within+[
            (bias[:,:40]*bias[:,40:]).mean(axis=1)/(BIAS**2),
            (errors[:,0]*errors[:,1]).mean(axis=(1,2,3))/(NOISE**2),
            ((bias.reshape(b,2,40,1,1))*errors).mean(axis=(1,2,3,4))/(BIAS*NOISE)]))
        # 不改變同件作品四面向相對於其平均數的偏離。兩個對照保留所有班級與同一批評審。
        t1 = t-center[:,None]+MU
        t2 = MU+(t-center[:,None])*SD/dev[:,None]
        variants = []
        for j,goal in enumerate([t,t1,t2]):
            v = w if j==0 else w+(goal-t)[...,None]
            validate_works(v)
            np.testing.assert_allclose(v.mean(2),goal,atol=1e-10,rtol=0)
            ensure(np.array_equal(t.argsort(1),goal.argsort(1)), "參考排名被改變")
            if j:
                np.testing.assert_allclose(goal.mean(1),MU,atol=1e-10,rtol=0)
            if j==2:
                np.testing.assert_allclose(goal.std(1,ddof=1),SD,atol=1e-10,rtol=0)
            values = fast_batch(v,goal,(offset,errors),BIAS)
            ensure(np.isfinite(values).all() and (values>=0).all() and
                   (values[:,:,0]<=100).all() and (values[:,:,1]<=15).all(),"輸出範圍錯誤")
            if start==0:
                manual = scalar_batch(v[:2],goal[:2],panels[:2],BIAS)
                np.testing.assert_allclose(values[:2],manual,atol=1e-10,rtol=0)
            variants.append(values)
        bymethod.append(np.stack(variants,axis=1))
    return np.concatenate(checks),np.concatenate(checks_all),np.concatenate(bymethod),redraw,clipped

def se(samples):
    return samples.std(axis=0,ddof=1)/sqrt(len(samples))


def jack(x,fn):
    # 以一整班為單位的刪一法，適用於標準差、相關及條件平均。
    n = len(x)
    total = x.sum(0)
    estimate = fn(total/n)
    loo = fn((total-x)/(n-1))
    return estimate,loo.std(axis=0,ddof=0)*sqrt(n-1)


def corr(v):
    left,right = np.array(PAIRS).T
    m = v[...,:4]
    sd = np.sqrt(v[...,4:8]-m*m)
    return (v[...,8:] - m[...,left]*m[...,right])/(sd[...,left]*sd[...,right])


def checktable(x,u):
    print("| 項目 | 理論 | 實測 | MCSE | 3 MCSE 內 |")
    print("|---|---:|---:|---:|---|")
    def line(name,target,val,err):
        flag = "是" if abs(val-target) <= 3*err else "複查"
        print(f"| {name} | {target:.5f} | {val:.5f} | {err:.5f} | {flag} |")
    for i,(label,mu,sd) in enumerate([("作品總分",70,5),("固定寬嚴",0,4),
                               ("各項判斷誤差合併",0,4),("四項平均判斷誤差",0,2)]):
        moments = x[:,2+2*i:4+2*i]
        line(label+"平均",mu,moments[:,0].mean(),se(moments[:,0]))
        line(label+" SD",sd,*jack(moments,lambda z:np.sqrt(z[...,1]-z[...,0]**2)))
    for name,target,sub in [("真實面向",.5,x[:,10:24]),("判斷誤差",0,x[:,24:38])]:
        est,err = jack(sub,corr)
        for i,(a,b) in enumerate(PAIRS):
            line(name+"相關 "+"ABCD"[a]+"ABCD"[b],target,est[i],err[i])
    for j,label in enumerate(["作品落在 65–75 的比例","寬嚴落在 ±4 的比例","誤差落在 ±4 的比例",
                             "兩批寬嚴乘積平均 / 16","兩批誤差乘積平均 / 16","寬嚴與誤差乘積平均 / 16"]):
        line(label,.682689492 if j<3 else 0,u[:,j].mean(),se(u[:,j]))
    print()


def fmt(avg):
    return " | ".join(f"{num:.{2+j}f}" for j in (0,1) for num in avg[:,j])


def interval(est,err,j):
    z = 1.96*err
    p = 3+j
    return f"{est:+.{p}f} [{est-z:+.{p}f}, {est+z:+.{p}f}]"


def rows(data):
    return " | ".join(interval(col.mean(),se(col),j) for j,col in enumerate(data.T))


def describe(output,seed):
    x,u,y,redraw,clipped = output
    n = len(x)
    good_mean = abs(x[:,0]-70)<=1
    good_sd = abs(x[:,1]-5)<=1
    good = good_mean & good_sd
    print(f"## 種子 {seed}，共 {n:,} 個班級\n")
    print(f"作品 {16*n:,} 件，固定寬嚴 {80*n:,} 次，各項誤差 {4800*n:,} 次。"
          f"基準作品超界而重抽 {redraw} 件。觀察值限分 {clipped:,} 筆（{clipped/(48*n):.4f}%）。"
          "作品、寬嚴及判斷誤差依原始抽樣單位計算，分布檢查使用分級前資料。\n")
    print("### 母體與結構核對\n")
    checktable(x,u)
    print("### 逐班分布與人為篩選\n")
    ranges = np.quantile(x[:,0:2],[.025,.975],axis=0)
    print(f"班平均中間 95% 為 {ranges[0,0]:.2f}–{ranges[1,0]:.2f}，班內樣本 SD 中間 95% 為 "
          f"{ranges[0,1]:.2f}–{ranges[1,1]:.2f}。班平均在 69–71 有 {good_mean.sum()} 班，"
          f"班內樣本 SD 在 4–6 有 {good_sd.sum()} 班。兩項都滿足的有 {good.sum()} 班"
          f"（{good.mean():.1%}）。這些區間僅用於示範篩選如何改變研究對象。\n")
    print("| 設計或班級子集 | 班數 | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for i,name in enumerate(NAMES):
        print(f"| {name} | {n} | {fmt(y[:,i].mean(0))} |")
    for name,mask in [("僅保留同時滿足兩條件的班",good),("自然班級 SD < 4",x[:,1]<4),
                      ("自然班級 SD > 6",x[:,1]>6)]:
        print(f"| {name} | {mask.sum()} | {fmt(y[mask,0].mean(0))} |")
    print("\n### 同一方法改變抽樣設計的差值與近似 95% 蒙地卡羅區間\n")
    print("參考為全部自然班級。前兩種調整逐班配對。篩選組和全部班級有重疊，差值的不確定性用整班刪一法估計。\n")
    print("| 設計 | 方法 | 準確率差（百分點） | 名次變動差（名） |")
    print("|---|---|---:|---:|")
    for j in (1,2):
        for m,name in enumerate(METHODS):
            print(f"| {NAMES[j]} | {name} | {rows(y[:,j,m]-y[:,0,m])} |")
    for m,name in enumerate(METHODS):
        vals = y[:,0,m]
        factors = np.column_stack([good,good[:,None]*vals,vals])
        d,s = jack(factors,lambda v:v[...,1:3]/v[...,:1]-v[...,3:])
        print(f"| 僅保留班平均 69–71 且班內 SD 4–6 | {name} | {interval(d[0],s[0],0)} | {interval(d[1],s[1],1)} |")
    print("\n### 自然抽樣的三法配對比較\n")
    print("同批次使用前 100、前 1,000 及全數班級，子集彼此重疊。只有不同種子的批次互相獨立。正的準確率差代表前者較準，負的名次變動差代表前者較穩。\n")
    print("| 班數 | 比較 | 準確率差（百分點） | 名次變動差（名） | 兩項區間半寬符合示範目標 |")
    print("|---:|---|---:|---:|---|")
    for sample in sorted({100,1000,n}):
        for i,j in COMPARE:
            delta = y[:sample,0,i]-y[:sample,0,j]
            hit = (1.96*se(delta)<=[.10,.02]).all()
            print(f"| {sample} | {METHODS[i]}減{METHODS[j]} | {rows(delta)} | {'是' if hit else '否'} |")
    print()


def main():
    failures = unit_tests()
    print("""# 第六步　驗證生成的模擬班級

教學試算，只檢查主模型基準條件。作品總分母體為常態，平均 70、標準差 5。面向相關目標為 0.5，四項等權。固定寬嚴及單項判斷誤差均為平均 0、標準差 4 的常態。四項判斷誤差獨立。每班兩批評審，三法共用同一批作品、寬嚴與判斷誤差。三項額外負擔均關閉。四項真實品質以每件總分加上四個均勻偏差減其平均的方式生成，總分為四項平均。若真實面向超出 20–100，依原規則重抽整件，觀察分數只做限分。理論分布值以限分前、未發生超界重抽為前提。

以 16 件作品的 120 對先後順序計算準確率，正確 1、相反 0、同分 0.5，兩批取平均。穩定性用兩批最終名次差絕對值的作品平均，並列取平均名次。分項法各項先轉五級再平均，整體法先平均再轉十級，完整排序依連續平均排出 15 名。先評審組內平均，再讓 15 個外組等權。

## 驗算與判讀

- 結構必須正確。每班 1 至 4 人組各 4 組，每批 40 人各評 15 件外組作品，600 筆評價、2,400 筆面向誤差。每件依本組大小收到 36–39 份個人評價，各組權重相同。每張完整排序票共 105 點。每批次前兩班的三種變體分別以逐票算法及批次算法交叉驗算，容差 1e−10。
- 已知答案測試使用 66.0 至 67.5、每隔 0.1 分的 16 件作品，每件四項相同，無寬嚴、無誤差。兩種給分法各自全部同級，配對準確率皆為 50%，完整排序為 100%，換評審皆移動 0 名。這是穩定性與準確性需要一起看的例子。
- 分布以整批原始抽樣彙整。以整班為獨立單位計算模擬標準誤（MCSE），標準差和相關用整班刪一法。母體 SD 的估計採合併二階動差減平均平方再開根號。超過 3 個 MCSE 提醒複查，並非刪班依據。這些診斷只能檢查指定特性，無法證明完整分布、獨立性或與現實相符。
- 自然抽樣保留所有有效班。僅平移時，每件四項加相同的班級修正量。逐班調整平均與 SD 時，以目標總分 70 + 5 × (原總分 − 班平均) / 班內樣本 SD，替換每件平均且保留面向相對偏差。這兩組是另設的對照，會改變抽樣分布。另呈現依班平均及 SD 篩選的條件結果，不當作驗證通過的班級。
- 三法差異以班為單位配對。近似 95% 蒙地卡羅區間為平均差 ± 1.96 × MCSE，僅反映模擬次數有限的誤差。本次建議的示範精度目標為區間半寬不超過 0.10 個百分點及 0.02 名，未經使用者定案，非課程指定門檻。
""")
    print("本次已知答案測試通過。刻意加入的四類失敗輸入均被攔下，包括"+"、".join(failures)+"。\n")
    for seed,n in [(SEED,1000),(FRESH,5000)]:
        describe(run(seed,n),seed)
    print("""## 重現與來源

使用 Python 3.10 以上及 NumPy，保留 verification 同資料夾計分與生成模組。從專案目錄執行 `py -3 verification/demo_class_validation.py`。第一批重用先前種子，第二批使用另一種子。這些合成班級只用於檢查設計與計分，無真人資料。

[常態樣本平均及變異數的抽樣分布](https://online.stat.psu.edu/stat414/Lesson26)可用於檢查逐班波動。[如何核對模擬研究](https://pubmed.ncbi.nlm.nih.gov/37833853/)說明已知答案及分階段檢核。[Morris 等人的模擬研究指引](https://doi.org/10.1002/sim.8086)說明配對與蒙地卡羅不確定性。""")


if __name__=="__main__":
    main()
