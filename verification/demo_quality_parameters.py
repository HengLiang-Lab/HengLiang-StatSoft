"""四面向互評的參數試算。從專案根目錄執行 py -3 verification/demo_quality_parameters.py。
保留同目錄的 demo_quality_shape.py 及 check_rules.py。只使用 Python 3.10+ 標準函式庫。
"""
from itertools import combinations
from math import erf, sqrt, isclose
from random import Random
from statistics import mean, stdev, correlation
from demo_quality_shape import (BIASES, K, M, METHODS, N, NOISE, PAIR, SEED,
    disturbances, make_class, metrics, score, validate, SD, MU)

# 1 表常態，0 表均勻。先固定一個參數，再變動另一個。
BASE = (1, 70, 5)
CASES = (BASE, (1, 60, 5), (1, 65, 5), (1, 75, 5), (1, 80, 5),
         (1, 70, 2), (1, 70, 8), (0, 70, 2), (0, 70, 5), (0, 70, 8))


def try_work(rng, mu, sd, normal):
    z = rng.gauss(0, 1)
    t = mu + sd * (z if normal else sqrt(3)*erf(z/sqrt(2)))
    d = [rng.uniform(-1, 1)*sqrt(2.4)*sd for _ in range(K)]
    return [t + (x - sum(d)/K) for x in d]


def rescale(case, initial, retry):
    """以同一批作品的標準化分數比較。超出 20–100 的真實面向會觸發整件重抽。"""
    normal, mu, sd = case
    values = []
    n_changed = 0
    for row in initial[normal]:
        q = list(row) if (mu, sd) == (MU, SD) else [mu + sd/SD*(x-MU) for x in row]
        if min(q) < 20 or max(q) > 100:
            n_changed += 1
            while min(q) < 20 or max(q) > 100:
                q = try_work(retry, mu, sd, normal)
        values.append(q)
    return values, n_changed


def run(cases=CASES):
    rng = Random(SEED)
    # 與原試算相同的主亂數流，另用獨立種子處理極端作品，以免改變其他班級。
    extras = {c: Random(SEED + 1000*c[0] + 10*c[1] + c[2]) for c in cases}
    per_class = {(c,b,m): [] for c in cases for b in BIASES for m in METHODS}
    records = {c: [] for c in cases}
    nearby = {c: [] for c in cases}
    changed = dict.fromkeys(cases, 0)
    for _ in range(N):
        initial, _ = make_class(rng)
        panels = [list(disturbances(rng)) for _ in range(2)]
        for c in cases:
            items, redrawn = rescale(c, initial, extras[c])
            changed[c] += redrawn
            records[c].extend(items)
            ref = [sum(q)/K for q in items]
            assert all(20 <= x <= 100 for q in items for x in q)
            assert len(set(ref)) == M
            nearby[c].append(sum(abs(ref[i]-ref[j]) <= 2 for i,j in PAIR))
            for b in BIASES:
                a, d = [score(items, panel, b) for panel in panels]
                for method, x, y in zip(METHODS, a, d, strict=True):
                    acc, movement = metrics(ref, x, y)[:2]
                    per_class[c,b,method].append((acc, movement))
    return per_class, records, nearby, changed


def label(c):
    return ("常態" if c[0] else "均勻") + f" | {c[1]} | {c[2]}"


def ci(values, digits):
    point = mean(values)
    half = 1.96*stdev(values)/sqrt(len(values))
    def fmt(x):
        return f"{x:+.{digits}f}" if round(x, digits) else f"{0.:.{digits}f}"
    return f"{fmt(point)} [{fmt(point-half)}, {fmt(point+half)}]"


def report(data, records, nearby, changed):
    print("# 四面向等權互評｜平均數及標準差的敏感度試算\n")
    print(f"固定種子 {SEED}。同一批 {N:,} 個模擬班級，各套用 {len(CASES)} 組品質設定及 2 種寬嚴條件。"
          "參數是教學用假設，沒有使用真實學生成績。三種方法比較的是同一組觀察值的編碼與彙整，未模擬真人排序時的疲勞或額外判斷誤差。\n")
    print("## 生成與彙整\n")
    print("1. 每班 16 件作品，1 至 4 人組各 4 組，共 40 位評審。每人評外組 15 件，組內平均後對 15 組等權。每班同一批作品交給兩批獨立評審。\n"
          "2. 常態情境的目標參考分 T = μ + σZ，其中 Z 為標準常態。均勻情境用 T = μ + √3σ × [2Φ(Z) − 1]。"
          "每件作品的四項真實品質為 Qⱼ = T + Dⱼ − D 的平均，Dⱼ 各自獨立抽自 ±√2.4σ 的均勻分布。"
          "四項各 25%，參考分由四項平均重算。此設定在限制範圍前的項間相關為 0.5。改變 σ 時面向強弱也等比例改變，維持相關結構。\n"
          "3. 各情境共用作品的百分位、面向強弱方向、兩批評審及其標準化誤差。若任一真實面向超出 20–100，僅在該設定另抽整件作品。"
          "這些情境為條件分布，重抽作品無法完全配對。μ 及 σ 是限制範圍前的設定，實際分布見下表。\n"
          f"4. 評審固定寬嚴偏移為平均 0、標準差 2 或 8 的常態，另加標準差 {NOISE} 的獨立常態分項誤差，觀察值限制在 20–100。"
          "分項五級先逐項分級再平均，整體十分制先平均再分級。兩者皆等距對應 20 至 100，取最近級，中點取高一級。"
          "完整排序依未分級的觀察平均評出 15 名，14 至 0 點，並列均分。\n")
    print("## 分布與距離檢查\n")
    print("每情境 16,000 件作品。平均相關是四個面向共六組兩兩相關的平均。近距離對數是每班 120 對中，真實總分相差不超過 2 分的平均對數。\n")
    print("| 分布 | μ | σ | 實際平均 | 實際標準差 | 平均相關 | 重抽件數 | 近距離對數 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in CASES:
        ts = [sum(row)/K for row in records[c]]
        co = mean(correlation(x,y) for x,y in combinations(zip(*records[c]), 2))
        print(f"| {label(c)} | {mean(ts):.3f} | {stdev(ts):.3f} | {co:.3f} | {changed[c]} | {mean(nearby[c]):.2f} |")
    print("\n## 三種方法的結果\n")
    print("每班取兩批配對準確率的平均，排對計 1、並列計 0.5、排反計 0。名次變動是更換評審後的平均絕對名次差，並列取平均名次。\n")
    for b in BIASES:
        print(f"### 寬嚴標準差 {b} 分\n")
        print("| 分布 | μ | σ | 分項（%）| 十分（%）| 排序（%）| 分項（名）| 十分（名）| 排序（名）|")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for c in CASES:
            vals = [f"{mean(v[j] for v in data[c,b,m]):.{2+j}f}" for j in (0,1) for m in METHODS]
            print(f"| {label(c)} | " + " | ".join(vals) + " |")
        print()
    print("## 與常態基準 μ = 70、σ = 5 的配對差\n")
    print("同一班、同一方法、同一寬嚴條件下，先以該設定減去基準，再跨班取平均。"
          "方括號為近似 95% 蒙地卡羅區間，使用平均差 ± 1.96 × 班級差值標準差 / √班級數。"
          "僅反映有限試算次數的不確定性。準確率為百分點，正值較好。變動為名次差，負值較穩。\n")
    for b in BIASES:
        print(f"### 寬嚴標準差 {b} 分\n")
        print("| 分布 | μ | σ | 方法 | 準確率差（百分點）| 變動差（名）|")
        print("|---|---:|---:|---|---:|---:|")
        for c in CASES[1:]:
            for m in METHODS:
                rows = list(zip(data[c,b,m], data[BASE,b,m], strict=True))
                vals = [ci([u[j]-v[j] for u,v in rows], 2+j) for j in (0,1)]
                print(f"| {label(c)} | {m} | " + " | ".join(vals) + " |")
        print()
    print("理論檢核可參考 [NIST 常態分布](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3661.htm)與"
          "[Morris 等人 2019 年的模擬研究方法](https://doi.org/10.1002/sim.8086)。"
          "本次只在常態、σ = 5 下改動平均，另在 μ = 70 下分別改動兩種分布的標準差，未測所有交叉組合。\n")
    print("在專案根目錄執行 `py -3 verification/demo_quality_parameters.py` 可重跑。需要同目錄的 `demo_quality_shape.py` 與 `check_rules.py`。")


def cross_check():
    """追加分析。檢查平均位置改變兩種分級方式的相對準確率是否隨作品間距而變。"""
    cases = tuple((1, mu, sd) for sd in (2, 5) for mu in (60, 65, 70))
    data, _, _, changed = run(cases)
    assert sum(changed.values()) == 0
    print("# 追加試算｜作品集中時，評級門檻有多重要？\n")
    print("沿用 [主要試算](demo_quality_parameters.md) 的四面向規則與種子，常態分布，"
          "同一批 1,000 個班級交叉比較三個平均、兩個作品標準差與兩個評審寬嚴標準差。"
          "本表是看到初步結果後的探索性檢查，沒有任何作品因超出範圍而重抽。\n")
    print("每組數字包含配對準確率（%）及換評審的平均絕對名次變動（名）。"
          "最右欄先於同一班中以分項五級減去整體十分制的配對準確率，再取平均，單位為百分點。"
          "正值代表分項較準。方括號為 95% 蒙地卡羅區間，僅反映試算次數有限的誤差。\n")
    for b in BIASES:
        print(f"## 寬嚴標準差 {b} 分\n")
        print("| 作品平均 | 作品標準差 | 分項 % ／名 | 十分 % ／名 | 排序 % ／名 | 分項減十分（百分點） |")
        print("|---:|---:|---:|---:|---:|---:|")
        for c in cases:
            vals = [data[c,b,m] for m in METHODS]
            parts = [f"{mean(x[0] for x in v):.2f} ／ {mean(x[1] for x in v):.3f}" for v in vals]
            diffs = [a[0]-d[0] for a,d in zip(vals[0], vals[1], strict=True)]
            print(f"| {c[1]} | {c[2]} | " + " | ".join(parts) + " | " + ci(diffs,2) + " |")
        print()
    print("從專案目錄執行 `py -3 verification/demo_quality_parameters.py --cross` 可以重跑這項檢查。")


if __name__ == "__main__":
    import sys
    validate()
    assert (MU, SD, K, SEED) == (70., 5., 4, 137041)
    assert isclose(sqrt((1-0.5)/(0.5+0.5/4)), sqrt(0.8))
    if sys.argv[1:] == ["--cross"]:
        cross_check()
    else:
        report(*run())
