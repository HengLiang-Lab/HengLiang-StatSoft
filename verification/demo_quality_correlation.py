"""四面向相關係數的配對試算。從專案根目錄執行 py -3 verification/demo_quality_correlation.py。
使用 Python 3.10+。有 NumPy 時批次運算，否則沿用標準函式庫的評分函式。
請保留同目錄的 check_rules.py、demo_quality_shape.py、demo_quality_parameters.py。
"""
from collections import defaultdict
from itertools import combinations
from math import sqrt
from random import Random
from statistics import mean, stdev, correlation
from demo_quality_parameters import rescale
from demo_quality_shape import (
    M, K, SIZES, OTHER, SEED, N, METHODS, NOISE, BIASES, PAIR,
    make_class, disturbances, metrics, score, validate
)

try:
    import numpy as np
except ImportError:
    np = None

RHOS = (0.2, 0.5, 0.8)
SCENARIOS = [(shape, 70, sd) for shape in (1, 0) for sd in (2, 5, 8)]
G = [g for g, size in enumerate(SIZES) for _ in range(size)]
WEIGHTS = [12 // SIZES[g] for g in G]


def profiles(base, target, sd, rho, retry):
    """保持每件的參考分與名次。只調整面向相對於該件總分的偏離。"""
    # 令 V 為未中心化的面向偏差變異。Q_j = T + D_j - mean(D)
    # Cov(Q_j,Q_l) = sd^2 - V/4，Var(Q_j) = sd^2 + 3V/4。
    # 基準 rho=0.5 時 V=0.8 sd^2。乘數為兩種偏差標準差之比。
    v = 4*(1-rho)/(1+3*rho)
    multiplier = sqrt(v/0.8)
    changed = 0
    items = []
    for t, row in zip(target, base, strict=True):
        q = row if rho == 0.5 else [t + multiplier*(x-t) for x in row]
        if min(q) < 20 or max(q) > 100:
            # 只重抽面向偏差，避免更動該件的 T。與產生 T 及評審的亂數分流。
            changed += 1
            width = sd*sqrt(3*v)
            while min(q) < 20 or max(q) > 100:
                d = [retry.uniform(-width, width) for _ in range(K)]
                dbar = sum(d)/K
                q = [t + (x - dbar) for x in d]
        assert abs(sum(q)/K - t) < 1e-10
        assert all(20 <= x <= 100 for x in q)
        items.append(q)
    return items, changed


def scalar_batch(items, refs, judges, b):
    out = []
    for works, ref, panels in zip(items, refs, judges, strict=True):
        left, right = [score(works, panel, b) for panel in panels]
        out.append([metrics(ref, x, y)[:2] for x, y in zip(left, right, strict=True)])
    return out


def twice_points(x):
    # 每件作品的兩倍名次點數，並列按所占位置均分。
    y = x[..., :, None]
    z = x[..., None, :]
    return 2*(y > z).sum(-1) + (y == z).sum(-1) - 1


def prepare(panels):
    if np is None:
        return None
    assert all([g for g, _, _ in p] == G for batch in panels for p in batch)
    offsets = np.array([[[z for _, z, _ in p] for p in batch] for batch in panels])
    errors = np.array([[[e for _, _, e in p] for p in batch] for batch in panels])
    return offsets[..., None, None], errors


def fast_batch(items, refs, prepared, b):
    # 座標依次為班級、評審批次、評審、外組作品及面向。
    offsets, errors = prepared
    ix = np.array([OTHER[g] for g in G])
    values = np.array(items)[:, None, ix, :] + b*offsets + errors
    np.clip(values, 20, 100, out=values)
    raw = values.mean(-1)
    marks = (1 + np.floor((values-20)*4/80 + 0.5)).sum(-1)
    whole = 1 + np.floor((raw-20)*9/80 + 0.5)
    votes = twice_points(raw)
    assert np.all(votes.sum(-1) == 210)
    weights = np.array(WEIGHTS)[:, None]
    left, right = np.array(PAIR).T
    true = np.array(refs)
    sign = np.sign(true[:, left]-true[:, right])[:, None, :]
    assert np.all(sign != 0)
    res = []
    for ballots in (marks, whole, votes):
        by_judge = np.zeros((len(items), 2, len(G), M), dtype=np.int64)
        by_judge[:, :, np.arange(len(G))[:, None], ix] = ballots*weights
        final = by_judge.sum(-2)
        correct = np.sign(final[..., left]-final[..., right])*sign
        acc = 50*(1 + correct.mean((1,2)))
        points = twice_points(final)
        shift = np.abs(points[:,0]-points[:,1]).mean(1)/2
        res.append(np.stack([acc, shift], axis=-1))
    return np.stack(res,axis=1)


def run():
    rng = Random(SEED)
    original_rng = {c: Random(SEED + 1000*c[0] + 10*c[1] + c[2]) for c in SCENARIOS}
    profile_rng = {c: Random(450000 + 1000*c[0] + c[2]) for c in SCENARIOS}
    data, rows = defaultdict(list), defaultdict(list)
    changes, base_changes = defaultdict(int), defaultdict(int)
    for start in range(0, N, 40):
        initial, panels = [], []
        for _ in range(min(40, N-start)):
            initial.append(make_class(rng)[0])
            panels.append([list(disturbances(rng)) for _ in range(2)])
        prepared = prepare(panels)
        for case in SCENARIOS:
            base, refs = [], []
            for original in initial:
                values, changed = rescale(case, original, original_rng[case])
                base_changes[case] += changed
                base.append(values)
                refs.append([sum(row)/K for row in values])
            for rho in RHOS:
                batch = []
                for works, t in zip(base, refs, strict=True):
                    items, count = profiles(works, t, case[2], rho, profile_rng[case])
                    changes[case, rho] += count
                    batch.append(items)
                    rows[case, rho].extend(items)
                for b in BIASES:
                    if np is None:
                        result = scalar_batch(batch, refs, panels, b)
                    else:
                        result = fast_batch(batch, refs, prepared, b)
                        if start == 0:
                            check = scalar_batch(batch[:2], refs[:2], panels[:2], b)
                            np.testing.assert_allclose(result[:2], check, atol=1e-10, rtol=0)
                        result = result.tolist()
                    for i, method in enumerate(METHODS):
                        data[case, rho, b, method].extend(row[i] for row in result)
    return data, rows, changes, base_changes


def ci(x, d):
    mu = mean(x)
    radius = 1.96*stdev(x)/sqrt(len(x))
    def fmt(v):
        return f"{v:+.{d}f}" if round(v,d) else f"{0.:.{d}f}"
    return f"{fmt(mu)} [{fmt(mu-radius)}, {fmt(mu+radius)}]"


def differences(a, b, j):
    return [x[j]-y[j] for x,y in zip(a,b,strict=True)]


def table(case, b, data):
    print("| 目標 ρ | 分項（%） | 十分（%） | 排序（%） | 分項（名） | 十分（名） | 排序（名） |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    for rho in RHOS:
        numbers = [f"{mean(x[j] for x in data[case,rho,b,m]):.{2+j}f}"
                   for j in (0,1) for m in METHODS]
        print(f"| {rho} | " + " | ".join(numbers) + " |")
    print()


def name(case):
    return "常態" if case[0] else "均勻"


def report(data, rows, changes, base_changes):
    print("# 四面向互評｜相關係數如何影響準確率與名次穩定性？\n")
    print(f"本次為教學試算，沿用種子 {SEED}，共 {N:,} 個配對模擬班級。每班 16 件作品，"
          "1 至 4 人組各 4 組，共 40 位評審。四個面向各占 25%。研究對象為作品的真實面向分，"
          "評審實際給分的相關會另受寬嚴、觀察誤差與分級影響。\n")
    print("## 模擬設計\n")
    print("- 每件作品的四個真實面向分數記為 Q，四項的平均為參考分 T。對每一組分布與標準差，"
          "三種相關設定逐件固定 T 與參考名次，並共用兩批獨立評審的所有觀察誤差。\n"
          "- T 以平均 70、標準差 2、5、8 的常態分布為主，等平均與標準差的均勻分布為對照。"
          "相關的設定值是母體參數，同一班只有 16 件作品，樣本相關會浮動。\n"
          "- 沿用原先評審設定，每人只評 15 件外組作品，評審固定寬嚴偏移的標準差為 2 或 8 分，"
          f"各次分項的獨立觀察誤差標準差為 {NOISE} 分，兩者均為平均 0 的常態。各項觀察值限於 20–100。\n"
          "- 分項法逐項轉 1–5 級再平均。整體法先平均再轉 1–10 級。級距均等，20 與 100 對應兩端，正中間取高一級。"
          "完整排序採分級前觀察平均，第一名 14 點、最後一名 0 點，並列均分。先組內平均，再對外組等權。\n")
    print("## 為什麼設定 0.5\n")
    print("每件作品各抽四個獨立偏差 D，來自以 0 為中心的均勻分布，變異設為 V。"
          "將 D 減去同件的四項平均後再加上 T，得到 Q。四個偏差加總為 0，故調整面向強弱不改變作品的總分。\n")
    print("設 T 的變異為 σ²。限制分數範圍前，單一面向的變異為 σ² + 3V/4，兩個不同面向的共變異為 σ² − V/4。"
          "所以 ρ = (σ² − V/4) / (σ² + 3V/4)。解得 V = 4σ²(1 − ρ)/(1 + 3ρ)。"
          "沿用上次的 V = 0.8σ²，代回即得 ρ = 0.5。\n")
    print("四項變異相同、六對相關均設為 ρ，因此固定總分變異後，改變 ρ 也會改變各項分數的分散程度。"
          "本試算比較的是同一整體品質下不同的面向強弱配置。\n")
    print("## 生成檢查\n")
    print("沿用前次 ρ = 0.5 的作品。若基準真實面向超出 20–100，先依前次規則重抽整件，三種 ρ 共同採用同一參考分。"
          "調整 ρ 後若超界，只重抽該件的面向偏差並固定 T。"
          "限制範圍後的實際相關可能偏離目標。各列彙整 16,000 件作品，六對相關依序為 AB、AC、AD、BC、BD、CD。\n")
    print("| 分布 | σ | 目標 ρ | 參考分平均 | 參考分 SD | 六對相關平均 | 六對樣本相關 | 基準重抽作品數 | 另抽偏差作品數 |")
    print("|---|---:|---:|---:|---:|---:|---|---:|---:|")
    for c in SCENARIOS:
        for r in RHOS:
            records = rows[c,r]
            ref = [sum(x)/K for x in records]
            corrs = [correlation(a,b) for a,b in combinations(zip(*records),2)]
            assert len(corrs) == 6 and len(ref) == 16*N
            print(f"| {name(c)} | {c[2]} | {r} | {mean(ref):.3f} | {stdev(ref):.3f} | {mean(corrs):.4f} | "
                  + "、".join(f"{v:.3f}" for v in corrs) + f" | {base_changes[c]} | {changes[c,r]} |")
    print("\n## 各情境表現\n")
    print("每班 120 對作品，排對計 1、並列 0.5、排反 0。準確率（%）取兩批平均，愈高愈好。"
          "名次變動（名）為兩批最終名次差的絕對值平均，並列取平均名次，愈小愈穩。下表先列主分布。\n")
    for c in SCENARIOS:
        for b in BIASES:
            print(f"### {name(c)}分布，作品標準差 {c[2]}，評審寬嚴標準差 {b}\n")
            table(c,b,data)
    print("## 高相關減低相關的同班配對差\n")
    print("下表以 0.8 減 0.2。每班先相減，方括號為平均差 ± 1.96 × 班級差值標準差 / √班級數，"
          "僅表示試算次數有限所造成的不確定性。準確率差為百分點，正值較準。名次變動差為名，負值較穩。\n")
    print("| 分布 | 作品 SD | 寬嚴 SD | 方法 | 準確率差（百分點） | 名次變動差（名） |")
    print("|---|---:|---:|---|---:|---:|")
    for c in SCENARIOS:
        for b in BIASES:
            for m in METHODS:
                a, z = data[c,0.8,b,m], data[c,0.2,b,m]
                print(f"| {name(c)} | {c[2]} | {b} | {m} | {ci(differences(a,z,0),2)} | {ci(differences(a,z,1),3)} |")
    print("\n## 分項五級減整體十分制的同班準確率差\n")
    print("| 分布 | 作品 SD | 寬嚴 SD | ρ = 0.2 | ρ = 0.5 | ρ = 0.8 |")
    print("|---|---:|---:|---:|---:|---:|")
    for c in SCENARIOS:
        for b in BIASES:
            vals = [ci(differences(data[c,r,b,METHODS[0]], data[c,r,b,METHODS[1]],0),2) for r in RHOS]
            print(f"| {name(c)} | {c[2]} | {b} | " + " | ".join(vals) + " |")
    print("\n## 解讀與重跑\n")
    print("三種方法共用同一批觀察值，尚未模擬真人排序的疲勞或記憶負擔。若分項觀察沒有碰到分數上下界，"
          "改變四項的偏差會在平均時抵消，整體十分制和完整排序的輸入因此保持相同。"
          "分項法先分級，差異可能保留。這項結論限於本模型。\n")
    print("研究背景可參考 [Lai 等人（2015）表 6](https://pmc.ncbi.nlm.nih.gov/articles/PMC5965510/) "
          "及 [ASEE 土木工程專題評量研究](https://peer.asee.org/scaffolding-and-assessing-sustainable-design-skills-in-a-civil-engineering-capstone-design-course)。"
          "這些研究不能直接估計本模型的真實面向相關。\n")
    print("在專案根目錄執行 `py -3 verification/demo_quality_correlation.py`，保留同目錄的 "
          "`demo_quality_parameters.py`、`demo_quality_shape.py` 與 `check_rules.py`。"
          "NumPy 為選用的加速工具，有安裝時自動抽查每種情境前兩班與逐票算法的一致性。")


if __name__ == "__main__":
    validate()
    assert K == 4 and M == 16 and len(G) == 40
    report(*run())
