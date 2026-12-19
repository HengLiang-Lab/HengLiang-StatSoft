"""四面向等權互評，配對比較作品參考分的分布。
以 Python 3.10+ 從專案目錄執行 py -3 verification/demo_quality_shape.py。
只需標準函式庫與同目錄的 check_rules.py，結果印為 Markdown。
"""
from itertools import combinations
from math import erf, sqrt, isclose
from random import Random
from statistics import mean, stdev, correlation
from check_rules import pair_accuracy, rating, rank_points, rank_change

SEED = 137041
N = 1000
MU, SD = 70., 5.
SHAPES = ("均勻", "常態")
METHODS = ("分項五級", "整體十分制", "完整排序")
BIASES = (2, 8)
NOISE = 4
SIZES = (1, 2, 3, 4) * 4
M = len(SIZES)
K = 4
OTHER = [tuple(j for j in range(M) if j != g) for g in range(M)]
PAIR = list(combinations(range(M), 2))


def make_class(rng):
    """分位數配對，兩個情境共用一組標準常態抽樣及相同的面向強弱。"""
    items = [[], []]
    truth = [[], []]
    for _ in range(M):
        z = rng.gauss(0, 1)
        # 2 Φ(z) − 1 在 (−1,1) 均勻，兩者母體平均與變異數相同。
        targets = [MU + SD*sqrt(3)*erf(z/sqrt(2)), MU + SD*z]
        # D 變異為 0.8 SD²。減去同件作品四項的平均，確保總分不受改變。
        width = SD * sqrt(2.4)
        d = [rng.uniform(-width, width) for _ in range(K)]
        center = sum(d)/K
        for s, t in enumerate(targets):
            row = [t + (x - center) for x in d]
            avg = sum(row)/K
            assert isclose(t, avg, abs_tol=1e-10, rel_tol=0)
            items[s].append(row)
            truth[s].append(avg)
    assert all((truth[0][i] < truth[0][j]) == (truth[1][i] < truth[1][j])
               for i, j in PAIR)
    return items, truth


def disturbances(rng):
    """一位評審一個標準化寬嚴值，15 件外組作品各有 4 個獨立誤差。"""
    for g, size in enumerate(SIZES):
        for _ in range(size):
            yield (g, rng.gauss(0, 1),
                   [[rng.gauss(0, NOISE) for _ in range(K)] for _ in OTHER[g]])


def score(items, judges, bias_sd):
    """三制共用分項觀察。各作品的有效外組人數與來源組別都按規則處理。"""
    marks, total, votes = [[0]*M for _ in METHODS]
    for g, b, errors in judges:
        # 各評分組先平均，再對組等權。加總乘 12 避免浮點數假並列或拆開並列。
        weight = 12 // SIZES[g]
        raw = []
        for j, err in zip(OTHER[g], errors, strict=True):
            obs = [max(20., min(100., q + b*bias_sd + e))
                   for q, e in zip(items[j], err, strict=True)]
            val = sum(obs)/K
            raw.append(val)
            marks[j] += weight * sum(rating(x, 5) for x in obs)
            total[j] += weight * rating(val, 10)
        points = rank_points(raw, M-1)
        assert sum(points) == 105
        for j, p in zip(OTHER[g], points, strict=True):
            votes[j] += weight * int(2*p)
    return marks, total, votes


def metrics(ref, x, y):
    """兩批配對準確率平均、兩批間平均名次變動、頭兩名及中間兩名的先後。"""
    order = sorted(range(M), key=ref.__getitem__, reverse=True)
    def accuracy_at(k, scores):
        i, j = order[k:k+2]
        return (scores[i] > scores[j]) + 0.5*(scores[i] == scores[j])
    return (50*(pair_accuracy(ref, x) + pair_accuracy(ref, y)),
            rank_change(x, y),
            50*(accuracy_at(0, x) + accuracy_at(0, y)),
            50*(accuracy_at(7, x) + accuracy_at(7, y)))


def experiment():
    rng = Random(SEED)
    res = {(b, m, s): [] for b in BIASES for m in METHODS for s in range(2)}
    rows = [[], []]
    targets = [[], []]
    gaps = [[], []]
    for _ in range(N):
        items, truth = make_class(rng)
        judges = [list(disturbances(rng)) for _ in range(2)]
        for s in range(2):
            rows[s].extend(items[s])
            targets[s].extend(truth[s])
            order = sorted(truth[s], reverse=True)
            gaps[s].append((order[0] - order[1], order[7] - order[8],
                            sum(abs(order[i]-order[j]) <= 2 for i, j in PAIR)))
            for b in BIASES:
                first, second = [score(items[s], panel, b) for panel in judges]
                for name, x, y in zip(METHODS, first, second, strict=True):
                    res[b, name, s].append(metrics(truth[s], x, y))
    return res, rows, targets, gaps


def paired(res, b, name, metric):
    u, n = (res[b, name, s] for s in range(2))
    diff = [y[metric]-x[metric] for x, y in zip(u, n, strict=True)]
    center = mean(diff)
    half = 1.96*stdev(diff)/sqrt(len(diff))
    f = ".3f" if metric == 1 else ".2f"
    change = f"{center:+{f}}" if round(center, 3 if metric == 1 else 2) else f"{0.:{f}}"
    return (f"{mean(t[metric] for t in u):{f}} | {mean(t[metric] for t in n):{f}}"
            f" | {change} [{center-half:+{f}}, {center+half:+{f}}]")


def report(res, rows, targets, gaps):
    print("# 四面向等權互評｜作品總分的分布會造成什麼差別？\n")
    print(f"教學試算，固定種子 {SEED}，共 {N:,} 個配對模擬班級。參數為探索用假設，尚無真實互評資料校準。"
          "每班 16 件作品，1 至 4 人組各 4 組，共 40 位評審。每人評 15 件外組作品，先組內平均，再對外組等權平均。\n")
    print("## 一次改變一個條件\n")
    print("1. 每件作品抽一個獨立標準常態值 Z。同一件作品在兩種分布中使用同一百分位。"
          "均勻組用 T = 70 + 5√3 × [2Φ(Z) − 1]，常態組用 T = 70 + 5Z。兩組母體平均 70、標準差 5。"
          "Φ 為標準常態累積分布函數。配對後，每班的參考名次相同，作品間距隨分布改變。\n"
          "2. 每件作品四項各抽 D，獨立均勻分布在 ±√60 間。真實面向分 Q = T + D − 該件四個 D 的平均。"
          "兩組的面向強弱相同，四項各占 25%，平均恰為 T。D 的變異為 20，面向變異為 25 + 15 = 40，"
          "兩面向共變異為 25 − 5 = 20，故任兩項母體相關皆為 0.5。這控制了總分的分布，沒有要求各項也服從相同分布。\n"
          "3. 同班有兩批獨立評審。兩個分布、三個方法與兩種寬嚴條件共用每批的隨機抽樣。"
          "每人有固定平均 0 的常態寬嚴偏移，標準差為 2 或 8。另加獨立常態分項誤差，平均 0、標準差 4。"
          "評審觀察值限制在 20 至 100。常態真實分沒有截尾，超出量尺的檢查見下表。\n"
          "4. 分項法逐項轉五級再平均。整體法先平均再轉十級。量尺均等距涵蓋 20 至 100，中點取高一級。"
          "完整排序依分級前的觀察平均，每票 14 至 0 點，並列均分。沒有另外模擬疲勞、記憶負擔或整體直覺。\n")
    print("## 生成資料檢查\n")
    print("| 分布 | 總分平均 | 總分標準差 | 六組面向相關平均 | 真實面向範圍 | 超出 20 至 100 的真實面向數 |")
    print("|---|---:|---:|---:|---:|---:|")
    for s, name in enumerate(SHAPES):
        dims = list(zip(*rows[s]))
        cor = mean(correlation(x, y) for x, y in combinations(dims, 2))
        flat = [x for row in rows[s] for x in row]
        print(f"| {name} | {mean(targets[s]):.3f} | {stdev(targets[s]):.3f} | {cor:.3f} | "
              f"{min(flat):.2f} 至 {max(flat):.2f} | {sum(x<20 or x>100 for x in flat)} |")
    print("\n## 作品間距\n")
    print("| 分布 | 第 1、2 名平均差（分） | 第 8、9 名平均差（分） | 每班相差不超過 2 分的作品對數 | 理論期望對數 |")
    print("|---|---:|---:|---:|---:|")
    r = 2 / (2*SD*sqrt(3))
    for s, name in enumerate(SHAPES):
        theory = len(PAIR) * (2*r-r*r if s == 0 else erf(2/(2*SD)))
        print(f"| {name} | " + " | ".join(f"{mean(a):.3f}" for a in zip(*gaps[s])) + f" | {theory:.3f} |")
    print("\n均勻分布寬度 L 時，兩件作品相差不超過 d 的機率為 2d/L − (d/L)²（0 ≤ d ≤ L）。"
          "常態分布下兩分數相減為平均 0、變異 2σ² 的常態，該機率為 2Φ(d/(√2σ)) − 1。\n")
    print("### 16 件作品相鄰名次的平均參考分差\n")
    print("| 相鄰名次 | 均勻（分） | 常態（分） |")
    print("|---|---:|---:|")
    ordered = [[sorted(samples[i:i+M], reverse=True) for i in range(0, N*M, M)]
               for samples in targets]
    for i in range(M-1):
        diffs = [mean(a[i]-a[i+1] for a in classes) for classes in ordered]
        print(f"| {i+1}、{i+2} | {diffs[0]:.4f} | {diffs[1]:.4f} |")
    print("\n## 互評結果\n")
    print("每班 120 對，排對得 1、並列 0.5、排反 0。準確率取兩批評審的平均。"
          "平均絕對名次變動以 16 件作品計算，並列取平均名次，愈小愈穩。前段與中段兩項僅供解釋機制，按真實排名選出指定的一對。"
          "所有差異都先在同一班中相減，再對班級取平均。方括號為差異的近似 95% 蒙地卡羅區間，"
          "用平均差 ± 1.96 × 班級差異標準差 / √班級數計算，只反映試算次數有限造成的誤差。差異依未四捨五入數值計算。\n")
    for index, outcome in enumerate(("所有作品配對準確率", "換評審後的平均絕對名次變動", "第 1、2 名先後判對率", "第 8、9 名先後判對率")):
        unit, diff = ("名", "名") if index == 1 else ("%", "百分點")
        print(f"### {outcome}\n")
        print(f"| 寬嚴標準差 | 方法 | 均勻（{unit}） | 常態（{unit}） | 常態減均勻（{diff}） |")
        print("|---:|---|---:|---:|---:|")
        for b in BIASES:
            for m in METHODS:
                print(f"| {b} | {m} | {paired(res, b, m, index)} |")
        print()
    print("方法參考 [NIST 均勻分布](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3662.htm)、"
          "[NIST 常態分布](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3661.htm)及"
          "[Morris 等人（2019）模擬研究設計](https://doi.org/10.1002/sim.8086)。\n")
    print("重跑時在專案目錄執行 `py -3 verification/demo_quality_shape.py`，保留同目錄的 `check_rules.py`。")


def validate():
    zero = [(g, 0, [[0]*4 for _ in OTHER[g]]) for g, n in enumerate(SIZES) for _ in range(n)]
    assert len(zero) == 40
    equal = [[70.]*4 for _ in SIZES]
    for scores in score(equal, zero, 8):
        assert len(set(scores)) == 1
    separated = [[60 + j]*4 for j in range(M)]
    marks, total, votes = score(separated, zero, 8)
    assert marks == [12*15*4*rating(60+j, 5) for j in range(M)]
    assert total == [12*15*rating(60+j, 10) for j in range(M)]
    assert votes == [24*14*j for j in range(M)]
    assert metrics(list(range(M)), votes, votes) == (100, 0, 100, 100)


if __name__ == "__main__":
    validate()
    report(*experiment())
