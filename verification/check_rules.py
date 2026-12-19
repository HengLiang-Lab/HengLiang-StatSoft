"""互評規則的固定小例子。從專案根目錄執行 python verification/check_rules.py。"""

from itertools import combinations, groupby
from math import floor, isclose, isfinite
from statistics import mean

WEIGHTS = (15, 25, 25, 15, 10, 10)


def rank_points(scores, depth):
    """依作品原順序回傳一張選票的點數。先處理未列名次，再均分並列點數。"""
    n = len(scores)
    if type(depth) is not int or not 1 <= depth <= n:
        raise ValueError("invalid depth")
    if not all(isfinite(x) for x in scores):
        raise ValueError("invalid score")

    points = list(range(n - 1, -1, -1))
    if depth < n:
        remaining = mean(points[depth:])
        points[depth:] = [remaining] * (n - depth)

    order = sorted(range(n), key=scores.__getitem__, reverse=True)
    result = [0.0] * n
    start = 0
    for _, indices in groupby(order, key=scores.__getitem__):
        tied = list(indices)
        end = start + len(tied)
        share = mean(points[start:end])
        for index in tied:
            result[index] = share
        start = end
    return result


def rating(value, levels):
    """把 20 至 100 分對應至等距的 1 至 levels 級，中點向上。"""
    if levels not in (5, 10, 100) or not 20 <= value <= 100:
        raise ValueError("invalid scale or value")
    return 1 + floor((value - 20) * (levels - 1) / 80 + 0.5)


def group_score(target, by_group):
    """範例中的每一組均已完整交票，輸入若混有自評則指出錯誤。"""
    if target in by_group:
        raise ValueError("self review")
    return mean(mean(scores) for scores in by_group.values())


def pair_accuracy(reference, scores):
    if len(reference) != len(scores):
        raise ValueError("unmatched works")
    credits = []
    for i, j in combinations(range(len(reference)), 2):
        if reference[i] == reference[j]:
            continue
        if scores[i] == scores[j]:
            credits.append(0.5)
        else:
            correct = (reference[i] > reference[j]) == (scores[i] > scores[j])
            credits.append(int(correct))
    return mean(credits) if credits else None


def rank_change(first, second):
    """兩次全排名次差的絕對值平均。全排名次等於件數減點數。"""
    a = rank_points(first, len(first))
    b = rank_points(second, len(second))
    return mean(abs(x - y) for x, y in zip(a, b, strict=True))


def check(case, actual, expected):
    if len(actual) != len(expected) or any(
        not isclose(a, b, rel_tol=0, abs_tol=1e-9) for a, b in zip(actual, expected)
    ):
        raise AssertionError(f"{case}: {actual} != {expected}")
    print(case, ",".join(f"{v:.9f}" for v in actual))


def check_rejection(case, operation, reason):
    try:
        operation()
    except ValueError as error:
        if str(error) != reason:
            raise
        print(case, "REJECTED")
    else:
        raise AssertionError(f"{case}: invalid input accepted")


def main():
    check("T01", rank_points([90, 80, 70, 60, 50], 2), [4, 3, 1, 1, 1])
    check("T02", rank_points([90, 80, 80, 60, 50], 2), [4, 2, 2, 1, 1])
    check("T03", rank_points([70] * 5, 2), [2] * 5)
    works = list(range(15, 0, -1))
    check("T04", rank_points(works, 2), [14, 13] + [6] * 13)
    check("T05", [sum(rank_points(works, k)) for k in (2, 3, 5, 10, 15)], [105] * 5)

    observed = [90, 70, 50, 80, 40, 60]
    weighted = sum(w * x for w, x in zip(WEIGHTS, observed, strict=True)) / 100
    rubric = sum(w * rating(x, 5) / 5 for w, x in zip(WEIGHTS, observed, strict=True))
    check("T06", [weighted, rubric], [65.5, 72])
    grade = rating(weighted, 10)
    check("T07", [grade, 20 + 80 * (grade - 1) / 9], [6, 580 / 9])
    check("T08", [group_score("C", {"A": [80], "B": [100] * 4})], [90])

    panel = [90, 70, 70, 80]
    reference = [90, 80, 70, 60]
    check("T09", [pair_accuracy(reference, panel)], [7 / 12])
    check("T10", [pair_accuracy([80, 80, 50], [40, 90, 60])], [0.5])
    if pair_accuracy([80, 80, 80], [90, 80, 70]) is not None:
        raise AssertionError("T11: no comparable pairs")
    print("T11", "NA")
    check("T12", [rank_change(panel, reference)], [1])

    ordinary = [88, 82, 76, 70, 64]
    check("T13", [rank_change(ordinary, [x + 8 for x in ordinary])], [0])
    high = [99, 95, 72, 60, 50]
    clipped = [min(100, x + 8) for x in high]
    check("T14", [rank_change(high, clipped)], [0.2])
    check_rejection("T15", lambda: group_score("A", {"A": [80], "B": [90]}), "self review")
    check_rejection("T16", lambda: rank_points([90, 80, 70, 60, 50], 6), "invalid depth")


if __name__ == "__main__":
    main()
