"""評審固定寬嚴偏移的教學試算，Python 3.10+。NumPy 可加快運算。
從專案根目錄執行 py -3 verification/demo_rater_bias.py。保留同目錄早期試算與計分規則。
"""
from collections import defaultdict
from math import erf, erfc, sqrt
from random import Random
from statistics import mean, stdev
from demo_quality_correlation import (
    N, K, M, SEED, G, WEIGHTS, OTHER, NOISE, METHODS, SCENARIOS, RHOS,
    make_class, disturbances, rescale, profiles, validate, prepare, np,
    score, metrics, twice_points, PAIR, ci, differences
)

MAIN = ((1,70,5), 0.5)
# 類型、群體平均偏移、評審間標準差
CORE = (("常態",0,2), ("常態",0,4), ("常態",0,8))
BASE = CORE[1]
SPECIAL = (("無偏移",0,0), *CORE, ("常態",0,16), ("常態",-4,4), ("常態",4,4),
           ("均勻",0,4), ("混合",0,4), ("均勻",0,8), ("混合",0,8))
W = 12 * (M-1)


def shift(setting, z, extreme):
    """z 是標準常態抽樣，extreme 是獨立的 10% 指標。一人只抽一次。"""
    form, mu, sd = setting
    if form == "均勻":
        z = sqrt(3)*erf(z/sqrt(2))
    elif form == "混合":
        z *= sqrt(7.75) if extreme else 0.5
    return mu + sd*z


def scalar_summary(works, target, pair_of_panels, offsets):
    """沿用舊版逐票計分。回傳準確率、平均絕對名次變動、分數偏差與分數 MAE。"""
    scores = []
    for panel, bias in zip(pair_of_panels, offsets, strict=True):
        judges = [(g, b, e) for (g, _, e), b in zip(panel, bias, strict=True)]
        scores.append(score(works, judges, 1))
    result = []
    for m, (x, y) in enumerate(zip(*scores, strict=True)):
        acc, change = metrics(target, x, y)[:2]
        if m == 2:
            result.append((acc,change))
        else:
            diffs = []
            for ballots in (x,y):
                for j, point in enumerate(ballots):
                    grade = 20*point/(K*W) if m == 0 else 20 + 80*(point/W-1)/9
                    diffs.append(grade-target[j])
            result.append((acc,change,mean(diffs),mean(map(abs,diffs))))
    return result


def vector_summary(works, target, errors, offsets):
    ix = np.array([OTHER[g] for g in G])
    refs = np.asarray(target)
    observed = np.asarray(works)[:, None, ix, :] + np.asarray(offsets)[...,None,None] + errors
    np.clip(observed,20,100,out=observed)
    raw = observed.mean(axis=-1)
    marks = (1+np.floor((observed-20)*4/80+0.5)).sum(-1)
    total = 1+np.floor((raw-20)*9/80+0.5)
    votes = twice_points(raw)
    assert np.all(votes.sum(-1)==210)
    left,right = np.array(PAIR).T
    expected = np.sign(refs[:,left]-refs[:,right])[:,None,:]
    assert np.all(expected!=0)
    outputs = []
    for m,ballots in enumerate((marks,total,votes)):
        weighted = np.zeros((len(works),2,len(G),M), dtype=np.int64)
        weighted[:,:,np.arange(len(G))[:,None],ix] = ballots * np.array(WEIGHTS)[:,None]
        final = weighted.sum(-2)
        signs = np.sign(final[...,left]-final[...,right])
        accuracy = 50*(1+(expected*signs).mean((1,2)))
        pts = twice_points(final)
        change = np.abs(pts[:,0]-pts[:,1]).mean(-1)/2
        fields = [accuracy,change]
        if m<2:
            grade = 20*final/(K*W) if m==0 else 20+80*(final/W-1)/9
            diff = grade-refs[:,None,:]
            fields += [diff.mean((1,2)), np.abs(diff).mean((1,2))]
        outputs.append(np.stack(fields,axis=1).tolist())
    return outputs


def run():
    rng = Random(SEED)
    rare = Random(608175)
    original_rng = {c: Random(SEED + 1000*c[0]+10*c[1]+c[2]) for c in SCENARIOS}
    profile_rng = {c: Random(450000 + 1000*c[0]+c[2]) for c in SCENARIOS}
    results = defaultdict(list)
    bias_diagnostics = defaultdict(list)
    for start in range(0,N,40):
        originals,panels,offsets = [],[],defaultdict(list)
        for _ in range(min(40,N-start)):
            originals.append(make_class(rng)[0])
            panels.append([list(disturbances(rng)) for _ in range(2)])
            flags = [[rare.random()<0.1 for _ in p] for p in panels[-1]]
            for setting in SPECIAL:
                bp = [[shift(setting,z,flag) for (_,z,_),flag in zip(p,f,strict=True)]
                      for p,f in zip(panels[-1],flags,strict=True)]
                offsets[setting].append(bp)
                for bv in bp:
                    bias_diagnostics[setting].extend(bv)
        errors = prepare(panels)[1] if np is not None else None
        for case in SCENARIOS:
            base,refs = [],[]
            for original in originals:
                row,_ = rescale(case,original,original_rng[case])
                base.append(row)
                refs.append([sum(q)/K for q in row])
            for rho in RHOS:
                works = [profiles(w,t,case[2],rho,profile_rng[case])[0]
                         for w,t in zip(base,refs,strict=True)]
                for setting in (SPECIAL if (case,rho)==MAIN else CORE):
                    bs = offsets[setting]
                    if np is None:
                        values = list(zip(*(scalar_summary(w,t,p,o)
                                    for w,t,p,o in zip(works,refs,panels,bs,strict=True))))
                    else:
                        values = vector_summary(works,refs,errors,bs)
                        if start==0:
                            for j in range(2):
                                expected = scalar_summary(works[j],refs[j],panels[j],bs[j])
                                for i,out in enumerate(values):
                                    np.testing.assert_allclose(out[j],expected[i],rtol=0,atol=1e-9)
                    for name,vals in zip(METHODS,values,strict=True):
                        results[case,rho,setting,name].extend(vals)
    return results,bias_diagnostics


def label(setting):
    f,m,s = setting
    return f"{f} | {m} | {s}"


def summary(data,c,r,setting):
    rows = [data[c,r,setting,m] for m in METHODS]
    assert all(len(v)==N for v in rows)
    return " | ".join(f"{mean(x[j] for x in v):.{2+j}f}" for j in (0,1) for v in rows)


def compare(data,c,r,high,low,m,j):
    diff = differences(data[c,r,high,m],data[c,r,low,m],j)
    return ci(diff,2 if j==0 else 3)


def checks():
    validate()
    assert (M,K,len(G),N,NOISE,SEED)==(16,4,40,1000,4,137041)
    assert abs(0.9*0.5**2 + 0.1*7.75-1)<1e-12
    # 經原本計分程式檢查加法偏移不改變排序，以及限分造成的並列。
    from check_rules import rank_points
    x = [95.,89.,73.,64.]
    assert rank_points(x,4)==rank_points([v+12 for v in x],4)
    assert rank_points(x,4)!=rank_points([min(100,v+12) for v in x],4)
    assert len(set(WEIGHTS))==4 and sum(WEIGHTS)==12*M

def report(data,diagnostics):
    c,r = MAIN
    print("# 同一位評審固定偏寬或偏嚴，三種互評方式會怎樣？\n")
    print(f"教學試算以 {N:,} 個配對班級為單位，固定種子 {SEED}，混合分布額外使用種子 608175。"
          "每班 16 件作品、40 位評審，1 至 4 人組各 4 組。每人只評 15 件外組作品。"
          "先組內平均再對 15 個外組等權。每班保留作品，換一批評審再評一次。\n")
    print("## 模型與參數\n")
    print("- 評審 j 在某一批只抽一次寬嚴偏移 b，對 15 件作品、每件 4 項共用，與作品品質、評審組別及判斷誤差獨立。"
          "更換評審後重新抽取。每次觀察另加平均 0、標準差暫定 4 的獨立常態誤差，並將結果限制在 20–100。\n"
          "- 群體平均 μᵦ 控制整體偏寬或偏嚴。評審間標準差 σᵦ 控制人與人之間的差異。0 為偏移量的母體平均假設，"
          "每批 40 人沒有強制平均歸零。所有偏移均用分級前的分數單位。\n"
          "- 核心情境採平均 0 的常態，σᵦ = 2、4、8。作品平均 70，標準差 2、5、8，分布取常態或等變異均勻，"
          "四個面向各占 25%，六對面向的目標相關均取 0.2、0.5、0.8 之一。生成細節與範圍處理沿用"
          "[面向相關試算](demo_quality_correlation.md)。合計 54 種核心組合。\n"
          "- 在常態作品、品質標準差 5、相關 0.5 的基準條件，另測無偏移、常態標準差 16、"
          "常態平均 ±4、均勻及混合分布，共增加 8 組。均勻的範圍為 ±√3σᵦ。混合分布讓 90% 的抽樣來自標準差 0.5σᵦ 的常態，"
          "其餘 10% 來自標準差 √7.75σᵦ 的常態。兩者均以 0 為中心，故總變異為 σᵦ²。每人是否來自高變異群只抽一次，"
          "抽到高變異群也可能接近 0。各情境使用相同的常態亂數，均勻分布採相同百分位。\n"
          "- 分項五級先各自分級再平均，整體十分制先平均再分級，兩者按 20 至 100 等距量尺並採中點向上。"
          "完整排序用未分級的觀察平均排 15 名，按 14 至 0 點計分，並列均分。沒有模擬額外排序負擔。\n")
    print("## 寬嚴設定的尺度檢查\n")
    print("十分制相鄰級距約 8.89 分。獨立常態偏移相減的變異為 2σᵦ²。下列機率只看兩位評審的固定偏移差，"
          "不等同於最終選擇不同評級的機率。\n")
    print("| σᵦ | 約 95% 的個人偏移範圍（分） | 兩人偏移相差至少 8.89 分的機率 |")
    print("|---:|---:|---:|")
    for s in (2,4,8,16):
        print(f"| {s} | ±{1.96*s:.2f} | {100*erfc(80/(9*2*s)):.2f}% |")
    print("\n## 基準作品的準確率與排名穩定性\n")
    print("每班 120 對作品，排對 1、並列 0.5、排反 0。兩批配對準確率取平均，愈大愈好。"
          "穩定性以兩批名次差絕對值的跨作品平均衡量，單位為名，愈小愈穩。最終並列取平均名次。\n")
    print("| 分布 | μᵦ | σᵦ | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for setting in SPECIAL:
        print(f"| {label(setting)} | {summary(data,c,r,setting)} |")
    print("\n## 同一批作品的給分誤差\n")
    print("前兩欄實測偏移彙整 1,000 班 × 2 批 × 40 人。其餘欄比較彙整後的作品得分與真實參考分，單位均為分。"
          "平均偏差為有正負號的差，平均絕對誤差（MAE）先取絕對值。排序點數沒有同單位的分數意義。\n")
    print("| 分布 | μᵦ | σᵦ | 實測偏移平均 | 實測偏移 SD | 分項平均偏差 | 十分平均偏差 | 分項 MAE | 十分 MAE |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for setting in SPECIAL:
        z = diagnostics[setting]
        assert len(z)==N*2*40
        nums = [mean(z),stdev(z)]+[mean(x[j] for x in data[c,r,setting,m])
                               for j in (2,3) for m in METHODS[:2]]
        print(f"| {label(setting)} | "+" | ".join(f"{u:.3f}" for u in nums)+" |")
    print("\n## 配對比較與不確定性\n")
    print("每班先相減再取平均。方括號是平均差 ± 1.96 × 班級差值的標準差 / √班級數，"
          "表示近似 95% 蒙地卡羅區間，僅衡量有限次試算造成的誤差。正的準確率差表示較準，負的名次變動差表示較穩。\n")
    print("| 比較（前減後） | 方法 | 準確率差（百分點） | 平均名次變動差（名） |")
    print("|---|---|---:|---:|")
    contrasts = [("常態 SD 8 減 2", CORE[2], CORE[0]), ("常態 SD 4 減 2",BASE,CORE[0]),
                 ("常態 SD 8 減 4",CORE[2],BASE), ("常態平均 −4 減 0，SD 4",SPECIAL[5],BASE),
                 ("常態平均 +4 減 0，SD 4",SPECIAL[6],BASE)]
    for f,mu,s in SPECIAL[7:]:
        contrasts.append((f"{f}減常態，SD {s}",(f,mu,s),("常態",0,s)))
    for title, a,b in contrasts:
        for m in METHODS:
            print(f"| {title} | {m} | {compare(data,c,r,a,b,m,0)} | {compare(data,c,r,a,b,m,1)} |")
    print("\n## 54 組核心情境\n")
    for shape in (1,0):
        print("### " + ("常態" if shape else "均勻") + "作品分布\n")
        print("| 作品 SD | 面向 ρ | 寬嚴 SD | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
        print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for case in SCENARIOS:
            if case[0]!=shape:
                continue
            for rho in RHOS:
                for s in CORE:
                    print(f"| {case[2]} | {rho} | {s[2]} | {summary(data,case,rho,s)} |")
        print()
    print("## 方法限制與依據\n")
    print("在固定相加偏移且沒有上下限的情況下，同一評審比較兩件作品時，偏移會完全相消。"
          "完整排序因此在模型設定上有優勢。若評審對某面向有特別偏好，或在長名單中出現記憶與排序錯誤，結論可能改變。"
          "數值法又受分級、上限與每件作品排除的自組不同所影響。\n")
    print("固定偏移的依據見 [Piech 等人 PG1 模型](https://web.stanford.edu/~cpiech/bio/papers/tuningPeerGrading.pdf#page=3)。"
          "[Zarkoob 等人的研究長版第 4 節](https://arxiv.org/pdf/2209.01242#page=6)展示四個班級的寬嚴先驗設定差異。"
          "本試算採用的 2、4、8 分是依研究量尺選擇的情境，尚未以目標使用者資料校準。\n")
    print("重跑可在專案根目錄執行 `py -3 verification/demo_rater_bias.py`，請保留同目錄其他試算程式與計分規則。"
          "若已安裝 NumPy，會批次運算並核對各情境前兩班的逐票結果。")


if __name__ == "__main__":
    checks()
    report(*run())
