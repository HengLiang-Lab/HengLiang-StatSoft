"""教學試算。從專案目錄執行 py -3 verification/demo_reference_targets.py。
僅需 Python 3.10 以上及同目錄 check_rules.py，直接輸出 Markdown 格式的結果。
"""
from math import sqrt
from random import Random
from statistics import mean, stdev
from check_rules import rating, rank_points, pair_accuracy, rank_change

SEED = 20261213
N = 1000
K_VALUES = (3, 4, 6)
METHODS = ("分項五級", "整體十分制", "完整排序")
SIZES = (1, 2, 3, 4) * 4
J = len(SIZES)
OTHERS = [tuple(j for j in range(J) if j != g) for g in range(J)]
BIAS_SD = 8
NOISE_SD = 4
D = 10
# 以整數累加，避免不同加總順序使同分變成不同分。
# 12 是組別人數 1、2、3、4 的公倍數。排序積分乘 2 後亦為整數。
WEIGHTS = [12 // n for n in SIZES]


def panel(rng, items):
    """同一批評審的三種互評結果。只保留算名次所需的等比例加總。"""
    acc = {k: [[0 for _ in range(J)] for _ in METHODS] for k in K_VALUES}
    for g, size in enumerate(SIZES):
        other = OTHERS[g]
        weight = WEIGHTS[g]
        for _ in range(size):
            b = rng.gauss(0, BIAS_SD)
            # 一人只評 15 件外組作品。三種面向數都使用前 k 個相同的觀察值。
            values = [
                [min(100., max(20., q + b + rng.gauss(0, NOISE_SD)))
                 for q in items[j]] for j in other
            ]
            for k in K_VALUES:
                marks, total, votes = acc[k]
                raw = [sum(row[:k]) / k for row in values]
                points = rank_points(raw, J - 1)
                assert sum(points) == (J - 1) * (J - 2) / 2
                for j, row, score, point in zip(other, values, raw, points, strict=True):
                    marks[j] += weight * sum(rating(x, 5) for x in row[:k])
                    total[j] += weight * rating(score, 10)
                    votes[j] += weight * int(2 * point)
    return acc


def experiment():
    rng = Random(SEED)
    data = {(k, m): [] for k in K_VALUES for m in METHODS}
    agreement = {k: [] for k in K_VALUES}
    for _ in range(N):
        latent = [rng.uniform(70-D, 70+D) for _ in SIZES]
        items = [[t + rng.uniform(-D, D) for _ in range(max(K_VALUES))]
                 for t in latent]
        first, second = panel(rng, items), panel(rng, items)
        for k in K_VALUES:
            composite = [sum(row[:k]) / k for row in items]
            agreement[k].append(pair_accuracy(composite, latent))
            for m, x, y in zip(METHODS, first[k], second[k], strict=True):
                def accuracy(target):
                    return (pair_accuracy(target, x) + pair_accuracy(target, y)) / 2
                # 此處不會重抽作品、觀測誤差或評審，A、B 只切換參考排名。
                a, b = accuracy(composite), accuracy(latent)
                data[k, m].append((100*a, 100*b, 100*(a-b), rank_change(x, y)))
    return data, agreement


def ci(values):
    """每個班級提供一個數字。以班級為單位計算 95% 蒙地卡羅區間。"""
    center, radius = mean(values), 1.96 * stdev(values) / sqrt(len(values))
    return f"{center:.2f} [{center-radius:.2f}, {center+radius:.2f}]"


def report(data, agreement):
    print("# 互評試算｜同一批評分，兩種參考排名\n")
    print("這是協助選擇研究問題的教學試算。參數是示範假設，未用真實學生資料估計。\n")
    print(f"固定種子 {SEED}，共 {N:,} 個模擬班級。每班 16 組各交一件作品，1 至 4 人組各四組，共 40 人。"
          "兩批獨立評審共用相同作品和組別人數。每人評 15 件外組作品，先在評審所屬組別內平均，再對 15 組等權平均。\n")
    print("每件作品的潛在品質 θ 獨立均勻抽自 60 至 80 分。每個面向的真實表現為 θ 加上獨立均勻的 −10 至 10 分偏差。"
          "面向表現介於 50 至 90，邊際分布呈三角形，任兩面向的母體相關為 0.5。每件作品取前 3、4、6 項，分別等權計算。"
          "這種設計固定了面向間的母體相關。改變面向數時，A 的參考分也會隨之改變。\n")
    print("**A** 以所選面向的無誤差平均為參考分。**B** 以潛在品質 θ 為參考分。"
          "同一件作品的面向偏差在更換評審後仍保留。每個面向的觀察值另含同一評審共用的寬嚴偏移"
          f"（常態，平均 0，標準差 {BIAS_SD}）及獨立觀察誤差（常態，平均 0，標準差 {NOISE_SD}），限在 20 到 100 分。\n")
    print("分項法各面向轉五級後平均。整體法先平均再轉十級。分級採 20 到 100 等距量尺，取最近級，正中間取高一級。"
          "完整排序依未分級的觀察平均排出 15 名，每票 14 到 0 點，並列均分。三種方法共用同一組觀察值。\n")
    print("## 兩把尺本身有多一致\n")
    for k in K_VALUES:
        print(f"- {k} 面向下，即使完全知道各面向真實表現，依平均分得到的順序與 θ 的配對一致率為 {100*mean(agreement[k]):.2f}%。")
    print("\n## 結果\n")
    print("每班 120 對作品，排對得 1、並列得 0.5、排反得 0，參考同分排除。每班準確率取兩批評審結果的平均。"
          "名次變動為兩批名次差絕對值的平均，並列取平均名次。方括號為以班級為單位的近似 95% 蒙地卡羅區間"
          "（平均值 ± 1.96 × 班級間樣本標準差 ÷ 班級數平方根），只反映有限次試算的不確定性。\n")
    print("| 面向數 | 方法 | A 準確率（%） | B 準確率（%） | A 減 B（百分點） | 平均名次變動（名） |")
    print("|---:|---|---:|---:|---:|---:|")
    for (k, name), values in data.items():
        print(f"| {k} | {name} | " + " | ".join(ci(s) for s in zip(*values)) + " |")
    print("\n## 同班配對的準確率差距\n")
    print("下表為同一班、同一批作品和評審下，兩種制度的準確率相減，再跨班平均。"
          "單位為百分點，正數表示左側方法的準確率較高。方括號同樣為 95% 蒙地卡羅區間。\n")
    print("| 面向數 | 相減順序 | 以 A 為準 | 以 B 為準 |")
    print("|---:|---|---:|---:|")
    for k in K_VALUES:
        for left, right in [(2, 0), (2, 1), (1, 0)]:
            m1, m2 = METHODS[left], METHODS[right]
            pairs = list(zip(data[k, m1], data[k, m2], strict=True))
            results = [ci([x[h] - y[h] for x, y in pairs]) for h in (0, 1)]
            print(f"| {k} | {m1} 減 {m2} | " + " | ".join(results) + " |")
    print("\n只有參考分切換時，兩批評審的排名和平均名次變動完全相同。"
          "各面向數下共同使用相同的潛在品質與評審，但採計的面向有別。比較面向數並未固定 A 的參考排名。"
          "本例只展示一組參數，也假設整體評分與排序都能使用同一批分項觀察，沒有估計真人的填答時間、疲勞或整體直覺誤差。\n")
    print("重跑請在專案目錄執行 `py -3 verification/demo_reference_targets.py`，並保留同目錄的 `check_rules.py`。")


def validate():
    """沒有評審誤差時，逐一核對三種方法的預期分數及並列。"""
    class ZeroError:
        @staticmethod
        def gauss(mu, sd):
            return 0

    # 半數作品 74 分、半數 79 分。五級分項皆 4，整體評級分別為 7 和 8。
    # 低分組作品收到同類評審組 7 組、異類 8 組，對應平均積分 3 和 3.5。
    # 高分組作品收到同類評審組 7 組、異類 8 組，對應平均積分 11 和 10.5。
    items = [[74] * 6 if i < 8 else [79] * 6 for i in range(J)]
    for k, (marks, total, votes) in panel(ZeroError(), items).items():
        assert marks == [15 * 12 * k * 4] * J
        assert total == [15 * 12 * 7] * 8 + [15 * 12 * 8] * 8
        assert votes == [24 * (7*3 + 8*3.5)] * 8 + [24 * (7*11 + 8*10.5)] * 8
    assert pair_accuracy([74, 79], [78, 74]) == 0
    assert rank_change([4, 4], [4, 4]) == 0
    assert all(sum(WEIGHTS[g] * n for g, n in enumerate(SIZES) if g != j)
               == 12 * (J - 1) for j in range(J))


if __name__ == "__main__":
    validate()
    report(*experiment())
