"""判斷誤差與評選負擔的配對試算。從專案根目錄執行
py -3 verification/demo_judgment_error.py
另加 --check-seed 可改用預留種子，只驗證基準班級。Python 3.10+，NumPy 選用。
沿用 demo_quality_correlation、demo_quality_parameters、demo_quality_shape 與 check_rules。
"""
import sys
from collections import defaultdict
from itertools import chain
from math import erf, sqrt
from random import Random
from statistics import mean
from demo_quality_correlation import (
    M, K, OTHER, SEED, N, METHODS, NOISE, PAIR, SIZES, BIASES, SCENARIOS, RHOS,
    make_class, disturbances, rescale, profiles, validate, np, G, WEIGHTS,
    twice_points, ci, metrics
)
from check_rules import rank_points, rating

MAIN = ((1,70,5),0.5,4)
TRIALS = (0,1,1.5,2,2.5,3,3.5,4,5,6)
REPEAT_SEED = 915073
# 參數依序為分項誤差 SD、疲勞增幅、分項／整體／排序額外判斷 SD、最早作品記憶 SD。
# 額外判斷以最終連續總分為單位。記憶預設只加在延後排整張名單的方法。
COMMON = {f"E{x}":(x,0,0,0,0,0) for x in (0,2,4,6,8)}
EXTRAS = {
    "U4":(4,0,0,0,0,0), "Mix4":(4,0,0,0,0,0), "Halo":(4,0,0,0,0,0),
    "F25":(4,.25,0,0,0,0), "F50":(4,.5,0,0,0,0),
    "M2":(4,0,0,0,0,2), "M4":(4,0,0,0,0,4),
    "Match1":(4,.25,1,1,1,0), "Match2":(4,.25,2,2,2,0),
    "Late2":(4,.25,1,1,1,2), "Late4":(4,.25,1,1,1,4),
    "AllLate2":(4,.25,1,1,1,2), "A2":(4,.25,2,1,1,0),
    "H2":(4,.25,1,2,1,0), "R2":(4,.25,1,1,2,0)
}
SWEEP = {f"C{c}":(4,0,0,0,c,0) for c in TRIALS if c}
PARAMS = {**COMMON, **EXTRAS, **SWEEP}


def scalar(works, ref, panels, aux, bsd, spec):
    """獨立逐票計算，用來檢查批次計分或沒有 NumPy 的環境。"""
    s,f,a,h,c,m = PARAMS[spec]
    scores=[]
    for panel, contexts in zip(panels,aux,strict=True):
        methods = [[0]*M for _ in METHODS]
        for (g,b,err), (order, task, recall, shared, mixes) in zip(panel,contexts,strict=True):
            w = 12//SIZES[g]
            raw=[]
            for j,pos,z,d,u,flag,ee in zip(OTHER[g],order,task,recall,shared,mixes,err,strict=True):
                t = pos/14
                memory = m*sqrt(1-t)*d
                delay = memory if spec=="AllLate2" else 0
                seen=[]
                for q,e,high in zip(works[j],ee,flag,strict=True):
                    z0 = e/NOISE
                    if spec=="U4":
                        z0=sqrt(3)*erf(z0/sqrt(2))
                    if spec=="Mix4":
                        z0*=sqrt(7.75) if high else .5
                    if spec=="Halo":
                        z0=(z0+u)/sqrt(2)
                    seen.append(clip(q + bsd*b + s*(1+f*t)*z0))
                val = sum(seen)/4
                combo = sum(z)/2
                methods[0][j]+=w*sum(rating(clip(x+2*a*k+delay),5)
                                     for x,k in zip(seen,z,strict=True))
                methods[1][j]+=w*rating(clip(val+h*combo+delay),10)
                raw.append(val + c*combo + memory)
            points=rank_points(raw,15)
            assert sum(points)==105
            for j,p in zip(OTHER[g],points,strict=True):
                methods[2][j]+=w*int(2*p)
        scores.append(methods)
    return [metrics(ref,x,y)[:2] for x,y in zip(*scores,strict=True)]


def clip(x):
    return min(100.,max(20.,x))


def random_tasks(rng):
    # 每位評審獨立隨機排列 15 件外組作品，三法共用順序與對應的作品。
    order=list(range(15))
    rng.shuffle(order)
    task=[[rng.gauss(0,1) for _ in range(4)] for _ in order]
    recall=[rng.gauss(0,1) for _ in order]
    shared=[rng.gauss(0,1) for _ in order]
    flags=[[rng.random()<.1 for _ in range(4)] for _ in order]
    return order,task,recall,shared,flags


def prepare(panels,contexts):
    b = np.asarray([[[v[1] for v in p] for p in pair] for pair in panels])
    zz = np.asarray([[[v[2] for v in p] for p in pair] for pair in panels])/NOISE
    def field(n):
        return np.asarray([[[v[n] for v in p] for p in pair] for pair in contexts])
    t,z,d,u,flags = (field(j) for j in range(5))
    assert np.all(np.sort(t,axis=-1)==np.arange(15))
    t = t/14
    return b[...,None,None],zz,t,z,z.sum(-1)/2,np.sqrt(1-t)*d,u,flags


def vector_calc(works,ref,prepared,bsd,settings):
    """對同一批作品和評審反覆使用相同的誤差抽樣。"""
    b,zz,t,z,combo,recall,shared,flags=prepared
    ix = np.array([OTHER[g] for g in G])
    base=np.asarray(works)[:,None,ix,:]+bsd*b
    left,right=np.asarray(PAIR).T
    target=np.asarray(ref)
    expected=np.sign(target[:,left]-target[:,right])[:,None,:]
    assert np.all(expected!=0)
    slots=np.arange(len(G))[:,None]
    weights=np.asarray(WEIGHTS)[:,None]

    def calculate(ballots):
        weighted=np.zeros((len(works),2,len(G),M),dtype=np.int64)
        weighted[:,:,slots,ix]=ballots*weights
        final=weighted.sum(-2)
        sign=np.sign(final[...,left]-final[...,right])
        acc=50*(1+(expected*sign).mean((1,2)))
        pts=twice_points(final)
        move=np.abs(pts[:,0]-pts[:,1]).mean(-1)/2
        return np.stack((acc,move),axis=1).tolist()

    cache={}
    prev=None
    for key in settings:
        s,f,a,h,c,m=PARAMS[key]
        form=key if key in ("U4","Mix4","Halo") else "normal"
        common=(s,f,form)
        if common!=prev:
            e=zz
            if form=="U4":
                e=np.fromiter((erf(v/sqrt(2)) for v in zz.flat),float,zz.size).reshape(zz.shape)*sqrt(3)
            elif form=="Mix4":
                e=zz*np.where(flags,sqrt(7.75),.5)
            elif form=="Halo":
                e=(zz+shared[...,None])/sqrt(2)
            obs=np.clip(base+s*(1+f*t[...,None])*e,20,100)
            raw=obs.mean(-1)
            prev=common
        delay=m if key=="AllLate2" else 0
        keys=[(common,0,a,delay),(common,1,h,delay),(common,2,c,m)]
        for i,k in enumerate(keys):
            if k in cache:
                continue
            if i==0:
                v=np.clip(obs+2*a*z+delay*recall[...,None],20,100)
                ballots=(1+np.floor((v-20)*4/80+.5)).sum(-1)
            elif i==1:
                v=np.clip(raw+h*combo+delay*recall,20,100)
                ballots=1+np.floor((v-20)*9/80+.5)
            else:
                ballots=twice_points(raw+c*combo+m*recall)
                assert np.all(ballots.sum(-1)==210)
            cache[k]=calculate(ballots)
        yield key,[cache[k] for k in keys]


def run(seed, holdout):
    rng,extra=Random(seed),Random(seed+206057)
    originals={c:Random(seed+1000*c[0]+10*c[1]+c[2]) for c in SCENARIOS}
    # 基準種子時，沿用前一階段超界偏差重抽的亂數序列。
    prof_rng={c:Random(seed-SEED+450000+1000*c[0]+c[2]) for c in SCENARIOS}
    data=defaultdict(list)
    scenarios=[MAIN[0]] if holdout else SCENARIOS
    for start in range(0,N,40):
        originals_batch, panels, tasks=[],[],[]
        for _ in range(min(40,N-start)):
            originals_batch.append(make_class(rng)[0])
            panels.append([list(disturbances(rng)) for _ in range(2)])
            tasks.append([[random_tasks(extra) for _ in G] for _ in range(2)])
        prep=prepare(panels,tasks) if np is not None else None
        for case in scenarios:
            base,refs=[],[]
            for initial in originals_batch:
                values,_=rescale(case,initial,originals[case])
                base.append(values)
                refs.append([sum(row)/4 for row in values])
            for rho in ([.5] if holdout else RHOS):
                works=[profiles(w,t,case[2],rho,prof_rng[case])[0] for w,t in zip(base,refs,strict=True)]
                for b in ([4] if holdout else [2,4,8]):
                    key=(case,rho,b)
                    if key==MAIN:
                        specs=list(PARAMS)
                    elif rho==.5 and case[0]==1:
                        specs=["E2","E4","E8","Match1","Late2","Late4"]
                    else:
                        specs=["E4","Match1","Late2","Late4"]
                    if np is None:
                        answers=((j,list(zip(*(scalar(w,t,p,a,b,j)
                                 for w,t,p,a in zip(works,refs,panels,tasks,strict=True))))) for j in specs)
                    else:
                        answers=vector_calc(works,refs,prep,b,specs)
                    for spec,by_method in answers:
                        if np is not None and start==0 and (key==MAIN or spec=="E4"):
                            test=scalar(works[0],refs[0],panels[0],tasks[0],b,spec)
                            np.testing.assert_allclose([v[0] for v in by_method],test,atol=1e-9,rtol=0)
                        for method,out in enumerate(by_method):
                            data[key,spec,method].extend(out)
    return data


def checks():
    validate()
    assert M==16 and len(G)==40 and K==4 and NOISE==4 and len(PAIR)==120 and N==1000
    # 記憶與疲勞起訖，固定寬嚴抵消，接近分數的局部翻轉。
    assert rank_points([70,69,40],3)==rank_points([74,73,44],3)
    assert rank_points([70-1,69+1,40],3)==[1,2,0]
    assert abs(.9*(.5**2)+.1*7.75-1)<1e-12
    assert len(set(SWEEP))==len(TRIALS)-1

NAMES={
    "E0":"無逐項誤差", "E2":"常態 2","E4":"常態 4","E6":"常態 6","E8":"常態 8",
    "U4":"均勻 4","Mix4":"混合 4","Halo":"常態 4，誤差相關 0.5",
    "F25":"共同疲勞 25%","F50":"共同疲勞 50%",
    "M2":"僅排序延後，記憶 2","M4":"僅排序延後，記憶 4",
    "Match1":"可回看，三法各 1","Match2":"可回看，三法各 2",
    "Late2":"排序延後，記憶 2","Late4":"排序延後，記憶 4",
    "AllLate2":"三法都延後，記憶 2",
    "A2":"分項額外較多 2/1/1","H2":"整體額外較多 1/2/1","R2":"排序額外較多 1/1/2"
}


def averages(data,key,spec):
    arr=[data[key,spec,i] for i in range(3)]
    assert all(len(a)==N for a in arr)
    return [mean(row[j] for row in a) for j in (0,1) for a in arr]


def row(data,key,spec):
    vals=averages(data,key,spec)
    return " | ".join(f"{v:.{2 if i<3 else 3}f}" for i,v in enumerate(vals))


def delta(data,spec,a,b,index):
    return ci([x[index]-y[index] for x,y in zip(data[MAIN,spec,a],data[MAIN,spec,b],strict=True)],2+index)


def results(data,labels):
    print("| 條件 | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for key in labels:
        print(f"| {NAMES[key]} | {row(data,MAIN,key)} |")
    print()


def report(data,seed,holdout):
    if holdout:
        print("# 評審判斷誤差｜另一批 1,000 個班級的重複驗算\n")
    else:
        print("# 評審判斷誤差｜把共同觀察誤差與評選負擔分開\n")
    print(f"固定種子 {seed}。順序、記憶及作答等額外變數使用獨立亂數流，種子 {seed+206057}。"
          "本檔為合成資料的情境試算。額外負擔的數字沒有用真人資料校準。\n")
    print("## 比較方式\n")
    print("每班 16 組各交 1 件作品。1 至 4 人組各四組，共 40 人。每人評 15 件外組作品。"
          "先在每個評審組內平均，再對 15 個外組等權。作品有四面向，各占 25%。"
          "基準作品採常態，平均 70、標準差 5、面向兩兩相關 0.5。每人有固定常態寬嚴偏移，平均 0，基準標準差 4。"
          "每個班級保留同一批作品，換兩批獨立評審。每批的作品、評審、隨機順序和標準化誤差三法共用。\n")
    print("每班 120 對作品，排對計 1、並列計 0.5、排反計 0。百分比是配對準確率，取兩批平均，愈高愈好。"
          "名次變動是兩批最終名次差的絕對值平均，最終並列取平均名次，愈小愈穩。"
          "每一列都用 1,000 個配對班級，判讀時以班級為單位。\n")
    print("## 一、只改變逐項判斷誤差\n")
    print("觀察值 = 真實面向分 + 評審固定偏移 + 每人對每件每項的判斷誤差，結果限制在 20 至 100 分。"
          "分項法逐項轉五級再平均，整體法先平均再轉十級，按 20 至 100 等距分級，正中取高。"
          "排序用未分級的四項觀察平均，15 名分配 14 到 0 點，並列均分。第一組測試沒有額外記憶、疲勞與作答誤差。\n")
    print("各列誤差平均為 0，數字指每項誤差標準差。均勻 4 的範圍為 ±4√3。混合 4 是 90% 抽標準差 2、"
          "10% 抽標準差 √124 的零均值常態，總標準差仍為 4。最後一列把一半誤差變異設為同一人評同一件作品時四項共用，"
          "另一半獨立。此處的誤差相關與作品本身的面向相關分開設定。\n")
    results(data,["E0","E2","E4","E6","E8","U4","Mix4","Halo"])
    print("## 二、單獨檢查疲勞與記憶\n")
    print("每名評審隨機看 15 件作品，順序彼此獨立，同一人比較三種制度時順序固定。"
          "第 p 件的進度 u = (p − 1)/14。疲勞 f 使逐項誤差標準差從 4 線性增加至 4(1+f)，三法共同套用。"
          "記憶誤差在延後作答時加入，為每人每件獨立的零均值常態，標準差 m√(1−u)，第一件為 m，最後一件為 0。"
          "延後的時間越久，假設新增的誤差變異越大。這只是候選機制。\n")
    results(data,["E4","F25","F50","M2","M4"])
    print("## 三、三法都考慮額外負擔\n")
    print("本表固定 f = 25%。除了共同觀察誤差之外，令 a、h、c 為分項登錄、整體整合、排序比較的額外誤差標準差，"
          "以分級前的總分單位表示。對每個人及每件作品另抽四個獨立標準常態 Z。"
          "分項法每項加入 2aZ 再限分與分級，所以四項平均的額外標準差在限分及分級前為 a。"
          "整體法在四項平均加上 h × (ΣZ/2) 再限分與分級。排序則在四項平均加上 c × (ΣZ/2)，"
          "按這 15 個帶誤差的連續印象排序。ΣZ/2 的變異為 1，三法共用同一組抽樣以便配對，"
          "不另抽 105 次獨立的兩兩勝負。\n")
    print("可回看時 m = 0。延後時各法的適用條件另標明，記憶誤差與作答誤差獨立。"
          "分項若也延後，四項共用該作品的一次記憶誤差。延後各列固定 a = h = c = 1。"
          "最後三列只改變 a/h/c 中一個值，均可回看。等量額外誤差只代表匹配誤差尺度，未假定真實操作時間相等。\n")
    results(data,["F25","Match1","Match2","Late2","Late4","AllLate2","A2","H2","R2"])
    print("## 四、排序單獨增加比較誤差的壓力測試\n")
    print("固定逐項誤差 4，a = h = m = f = 0。只有完整排序的比較誤差 c 改變，這是檢查它能承受多少額外誤差的假設試算。"
          "配對差為排序減整體十分制，正的準確率差代表排序較準，負的名次變動差代表排序較穩。"
          "差異使用未四捨五入數值。方括號為近似 95% 蒙地卡羅區間，平均差 ± 1.96 × 班級差值標準差 / √班級數，"
          "只反映試算次數有限的誤差。\n")
    print("| c（分） | 排序 % | 排序 名 | 準確率差（百分點） | 名次變動差（名） |")
    print("|---:|---:|---:|---:|---:|")
    for c in TRIALS:
        spec=f"C{c}" if c else "E4"
        a=averages(data,MAIN,spec)
        print(f"| {c} | {a[2]:.2f} | {a[5]:.3f} | {delta(data,spec,2,1,0)} | {delta(data,spec,2,1,1)} |")
    print("\n## 五、基準及相同作答誤差下的配對比較\n")
    print("差異方向同上，以完整排序減去比較方法。\n")
    print("| 情境 | 比較方法 | 準確率差（百分點） | 名次變動差（名） |")
    print("|---|---|---:|---:|")
    for spec in ["E4","Match1","Match2","Late2","Late4","AllLate2"]:
        for m in (0,1):
            print(f"| {NAMES[spec]} | {METHODS[m]} | {delta(data,spec,2,m,0)} | {delta(data,spec,2,m,1)} |")
    if not holdout:
        print("\n## 六、跨作品與評審條件的檢查\n")
        print("沿用 [先前的 54 組條件](demo_rater_bias.md)。每組各做四個比較，依序是只比較計分方式、三法皆可回看、"
              "給分當下完成而排序延後（記憶標準差 2 或 4）。後三項均設定 f = 25%、a = h = c = 1，最後兩項另給排序 m = 2 或 4。"
              "基準作品分布種類、標準差、面向相關及評審寬嚴差異均依表改變。\n")
        print("| 作品分布 | 作品 SD | 面向相關 | 寬嚴 SD | 條件 | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
        print("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|")
        for case in SCENARIOS:
            for rho in RHOS:
                for b in (2,4,8):
                    for spec in ("E4","Match1","Late2","Late4"):
                        print(f"| {'常態' if case[0] else '均勻'} | {case[2]} | {rho} | {b} | {NAMES[spec]} | {row(data,(case,rho,b),spec)} |")
        print("\n### 常態作品、面向相關 0.5 的誤差強度檢查\n")
        print("| 作品 SD | 寬嚴 SD | 判斷誤差 SD | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
        print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for sd in (2,5,8):
            for b in (2,4,8):
                for s in (2,4,8):
                    print(f"| {sd} | {b} | {s} | {row(data,((1,70,sd),.5,b),f'E{s}')} |")
    print("\n## 方法依據與重跑\n")
    print("固定偏移及觀察誤差參考 [Piech 等人的 PG1](https://web.stanford.edu/~cpiech/bio/papers/tuningPeerGrading.pdf#page=3)。"
          "排序機制參考 [Thurstone 類認知排序模型](https://pmc.ncbi.nlm.nih.gov/articles/PMC4015936/)。"
          "評分順序和疲勞分別參考 [Bruine de Bruin 的順序研究](https://pubmed.ncbi.nlm.nih.gov/15698823/) 與"
          " [Ling 等人的口語評分研究](https://www.ets.org/research/policy_research_reports/publications/article/2014/jtrv.html)。"
          "這些文獻沒有提供本專案 15 件作品的通用誤差參數。觀察與作答參數需要實測校準。\n")
    opt=" --check-seed" if holdout else ""
    print(f"從專案目錄執行 `py -3 verification/demo_judgment_error.py{opt}`。保留同目錄其他試算程式與計分規則。"
          "有 NumPy 時自動加速並以原有逐票函式抽查，僅用標準函式庫也能執行。")


if __name__=="__main__":
    checks()
    holdout="--check-seed" in sys.argv[1:]
    seed=REPEAT_SEED if holdout else SEED
    report(run(seed,holdout),seed,holdout)
