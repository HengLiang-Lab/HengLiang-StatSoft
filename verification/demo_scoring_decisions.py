"""第二階段，五項計分選擇的配對試算。Python 3.10+，NumPy，保留同目錄模組。
從專案根目錄執行 py -3 verification/demo_scoring_decisions.py
預設重現第一階段的 5,000 班及新種子的獨立複驗。輸出 UTF-8 Markdown 到同目錄。
"""
import argparse
from math import lcm, sqrt
from pathlib import Path
from random import Random
import numpy as np
from check_rules import rank_points, rating
from demo_class_validation import IX, GROUP, unit_tests, validate_works
from demo_quality_correlation import WEIGHTS, twice_points, prepare, scalar_batch
from demo_quality_parameters import rescale
from demo_quality_shape import SIZES, make_class, disturbances, PAIR

LEFT, RIGHT = np.asarray(PAIR).T
DEN = 40 - np.asarray(SIZES)
MULT = lcm(*map(int, DEN)) // DEN
JW = np.asarray(WEIGHTS, dtype=np.int64)[:, None]
LEVELS = (3, 4, 5, 6, 7, 10, 17, 100)
MAIN = ('A5', 'H10', 'R15')
TRIAL = (2, 3, 5, 10, 15)
BATCH = 40
SEEDS = (20261213, 584319)
BASE = (1, 70, 5)


def grade(x, d, cut='mid'):
    """評級為 1 到 d，中點取高一級。±1/4 格指把內部門檻平移，端點仍為 20、100。"""
    if d < 2 or not np.all((x >= 20) & (x <= 100)):
        raise ValueError('分數範圍或級數錯誤')
    if cut == 'bin':
        return np.minimum(d, 1 + np.floor((x-20)*d/80).astype(np.int64))
    shift = {'mid': 0., 'low': -.25, 'high': .25}[cut]
    return 1 + np.floor((x-20)*(d-1)/80 + .5 - shift).astype(np.int64)


def rank_votes(raw, full, k, zero=False):
    """傳回兩倍的名次點數。並列橫跨截點時，先算位置的點數再均分。"""
    if not 1 <= k <= 15:
        raise ValueError('排序深度錯誤')
    if k == 15:
        return full
    res = np.where(full >= 2*(15-k), full, 0 if zero else 14-k)
    tied = (np.diff(np.sort(raw, axis=-1), axis=-1) == 0).any(-1)
    if np.any(tied):
        # 連續抽樣幾乎無並列。特殊測試仍處理含三人以上的並列與分數點數。
        res = res.astype(float)
        for index in zip(*np.where(tied)):
            row = raw[index]
            if not zero:
                res[index] = 2*np.asarray(rank_points(row, k))
            else:
                order = np.argsort(-row)
                awards = [15-i if i <= k else 0 for i in range(1,16)]
                for j in range(15):
                    positions = np.flatnonzero(row[order] == row[j])
                    res[index][j] = 2*np.mean(np.asarray(awards)[positions])
    if not zero:
        np.testing.assert_allclose(res.sum(-1), 210, rtol=0, atol=1e-10)
    return res


def combine(v, per_person):
    """列依評審排列。組等權用 12/n_g，個人等權用各目標有效人數分母的最小公倍數。"""
    box = np.zeros((*v.shape[:2], 40, 16), dtype=v.dtype)
    box[:, :, np.arange(40)[:, None], IX] = v if per_person else v*JW
    total = box.sum(-2)
    return total*MULT if per_person else total


def personal_ties(v):
    # 每張票在 15 件的 105 對中，票值相同的比例。只對整數、半點或無並列的連續票最佳化。
    if v.dtype.kind == 'f':
        a, b = np.triu_indices(15, k=1)
        return (v[..., a] == v[..., b]).mean((1, 2, 3))*100
    width = int(v.max())+1
    bins = (v.reshape(-1, 15) + np.arange(v.size//15)[:, None]*width).ravel()
    counts = np.bincount(bins, minlength=v.size//15*width).reshape(len(v), -1)
    return (counts*(counts-1)).sum(-1)*(100/(2*2*40*105))


def expected_change(first, counts):
    # 同分各自均勻抽籤，兩批獨立。對兩個整數名次區間精確平均 |u−v|。
    def F(x):
        t = np.abs(x)
        return (t**3-t)//6
    gap = first[:, 0] - first[:, 1]
    a, b = counts[:, 0], counts[:, 1]
    return ((F(gap+a)+F(gap-b)-F(gap+a-b)-F(gap))/(a*b)).mean(1)


def outcomes(t, scores, pt):
    # 嚴格排對比率、並列率與排除並列的分母均排除參考同分。
    dif = t[:, LEFT] - t[:, RIGHT]
    comp = (dif != 0)[:, None]
    n = comp.sum((1, 2))*2
    if not np.all(n > 0):
        raise ValueError('參考全同分，準度沒有定義')
    if scores.dtype.kind == 'f':
        # 只供連續分數或截點並列使用，保留到遠小於任何實務級距的數值容差。
        scores = np.round(scores, 10)
    sign = np.sign(scores[..., LEFT]-scores[..., RIGHT])*np.sign(dif)[:, None]
    correct = (sign > 0).sum((1,2))
    ties = ((sign == 0) & comp).sum((1,2))
    acc = (correct + .5*ties)*100/n
    z, y = scores[..., None, :], scores[..., :, None]
    first = 1 + (z > y).sum(-1)
    cnt = (z == y).sum(-1)
    ranks = first + (cnt-1)/2
    change = abs(ranks[:, 0]-ranks[:, 1]).mean(1)
    random_change = expected_change(first, cnt)
    return np.column_stack((acc, change, 100*ties/n, pt, random_change))


def experiment(q, panels, verify):
    t = q.mean(-1)
    if not np.all(t[:, LEFT] != t[:, RIGHT]):
        raise ValueError('深度差換算固定使用 120 對，參考同分時應先依可比對數重算')
    bias, err = prepare(panels)
    x = np.clip(q[:, None, IX, :] + 4*bias + err, 20, 100)
    raw = x.mean(-1)
    full = twice_points(raw)
    assert (full.sum(-1) == 210).all()
    store = {}
    def add(key, ballot):
        pt = personal_ties(ballot)
        store[key] = outcomes(t, combine(ballot, False), pt)
        if key in MAIN or key in ('A7','A10','H5','R5'):
            store[key+'p'] = outcomes(t, combine(ballot, True), pt)
    for d in LEVELS:
        add('A'+str(d), grade(x, d).sum(-1))
        add('H'+str(d), grade(raw, d))
    for rule in ('low', 'high', 'bin'):
        add('A5'+rule, grade(x, 5, rule).sum(-1))
        add('H10'+rule, grade(raw, 10, rule))
    add('Hround', np.floor(raw/10 + .5).astype(np.int64))
    add('Hraw', raw)
    add('Rgrade', twice_points(grade(raw, 10)))
    for depth in range(1, 16):
        add('R'+str(depth), rank_votes(raw, full, depth))
    add('R5zero', rank_votes(raw, full, 5, True))
    np.testing.assert_array_equal(store['R14'], store['R15'])
    if verify:
        reference = scalar_batch(q[:2], t[:2], panels[:2], 4)
        np.testing.assert_allclose(np.stack([store[k][:2, :2] for k in MAIN],1),
                                   reference, atol=1e-10, rtol=0)
        assert np.allclose(combine(np.ones_like(full), True), lcm(*map(int, DEN)))
        assert np.allclose(combine(np.ones_like(full), False), 180)
    return store


def run(seed, n):
    rng, retry = Random(seed), Random(seed+1705)
    pieces = []
    for start in range(0, n, BATCH):
        works, panels = [], []
        for _ in range(min(BATCH, n-start)):
            q, _ = rescale(BASE, make_class(rng)[0], retry)
            works.append(q)
            panels.append([list(disturbances(rng)) for _ in range(2)])
        validate_works(np.asarray(works))
        pieces.append(experiment(np.asarray(works), panels, start == 0))
    return {k: np.concatenate([p[k] for p in pieces]) for k in pieces[0]}


def check():
    unit_tests()
    values = np.array([20, 29.99, 30, 50, 69.99, 70, 90, 100])
    assert grade(values, 5).tolist() == [1, 1, 2, 3, 3, 4, 5, 5]
    for d in (5, 10, 100):
        assert grade(values, d).tolist() == [rating(v, d) for v in values]
    for row in (list(range(15)), [9, 9, 8, 8, 8, 8, 7]+[1]*8, [5]*15):
        raw = np.asarray(row)[None, None, None, :]
        for k in range(1, 16):
            actual = rank_votes(raw, twice_points(raw), k)
            np.testing.assert_allclose(actual.ravel()/2, rank_points(row, k), atol=1e-10, rtol=0)
    t = np.arange(16)[None, :]
    tied = np.zeros((1,2,16), dtype=int)
    np.testing.assert_allclose(outcomes(t, tied, [100])[0], [50,0,100,100,255/48])
    try:
        outcomes(t*0, tied, [100])
    except ValueError:
        pass
    else:
        raise AssertionError('參考全同分要回報無法計算')
    # 單一組給高票時，逐件檢查其實際權重，亦測自組排除。
    for k in range(4):
        v = np.broadcast_to((GROUP == k)[None,None,:,None].astype(np.int64), (1,2,40,15))
        idx = np.arange(16) != k
        np.testing.assert_allclose(combine(v, True)[0,0]/lcm(*map(int,DEN)), SIZES[k]*idx/DEN)
        np.testing.assert_allclose(combine(v, False)[0,0]/180, idx/15)
    for a, b in ((1,1),(2,4),(5,6),(2,8),(12,1)):
        for gap in range(-3,4):
            first = np.array([[[5+gap],[5]]])
            cnt = np.array([[[a],[b]]])
            target = np.abs(np.arange(a)[:,None] + gap - np.arange(b)).mean()
            np.testing.assert_allclose(expected_change(first,cnt), target)

def ci(x, digits=3):
    mean = x.mean()
    half = 1.96*x.std(ddof=1)/sqrt(len(x))
    return f'{mean:+.{digits}f} [{mean-half:+.{digits}f}, {mean+half:+.{digits}f}]'


def upper(x):
    return x.mean()+1.6448536269514722*x.std(ddof=1)/sqrt(len(x))


def label(k):
    if k.endswith('p'):
        return label(k[:-1])+'，個人等權'
    special = {'Hraw':'整體不分級', 'Hround':'整體只給整十', 'Rgrade':'先打十分，再依等級排序',
               'R5zero':'前 5 名，未列給零', 'R15':'完整排序'}
    if k in special:
        return special[k]
    for s, name in [('low','門檻下降 ¼ 格'),('high','門檻上升 ¼ 格'),('bin','全距等寬切分')]:
        if k.endswith(s):
            return label(k[:-len(s)])+'，'+name
    return {'A':'分項 '+k[1:]+' 級', 'H':'整體 '+k[1:]+' 級', 'R':'前 '+k[1:]+' 名'}[k[0]]


def depth_loss(d, k):
    # 每班抽樣真值互異，準確率每少 1 個百分點，120 對就多 1.2 對等效錯誤。
    return (d['R15'][:, 0]-d['R'+str(k)][:, 0])*1.2


def first_depth(d, candidates, tolerance):
    return min(k for k in candidates if upper(depth_loss(d,k)) <= tolerance)


def report(d, check_d):
    lines = []
    p = lines.append
    n = len(d['A5'])
    def table(keys):
        p('| 規則 | 配對準確率 % ↑ | 名次變動 ↓ | 單票同分 % | 最終同分 % |')
        p('|---|---:|---:|---:|---:|')
        for k in keys:
            acc, change, tied, personal, _ = d[k].mean(0)
            p(f'| {label(k)} | {acc:.3f} | {change:.4f} | {personal:.3f} | {tied:.3f} |')
        p('')
    def diffs(pairs):
        p('| 前者減後者 | 準確率差，百分點 | 名次變動差，名 |')
        p('|---|---:|---:|')
        for a,b in pairs:
            diff = d[a]-d[b]
            p(f'| {label(a)} − {label(b)} | {ci(diff[:,0])} | {ci(diff[:,1],4)} |')
        p('')
    p('# 三類作品互評方式的準度與穩定性　第二階段計分規則')
    p('')
    p('**建議主比較**　四面向各評 1–5 級、整體評 1–10 分、完整排序 15 件。各評分組等權。保留同分，用平均名次。')
    p('')
    p('**一定要一起看的對照**　分項與整體同為五級、同為十級，再把十分制的票轉成容許並列的排序。這三個比較能檢查結果有多少隨刻度及輸入資訊改變。只比較原本三套規則，無法辨認分項與整體孰優的原因。')
    p('')
    p(f'沿用第一階段種子 {SEEDS[0]} 的 {n:,} 班，另以種子 {SEEDS[1]} 獨立複驗 {n:,} 班。表中呈現第一批，文末另列複驗。每班 16 件，1 至 4 人組各 4 組。相同作品由兩批各 40 人評閱，每人評 15 件外組作品。每批所有規則使用相同觀察。')
    p('')
    p('作品真實總分常態平均 70、標準差 5，六對真實面向相關目標皆 0.5。評審寬嚴與單項誤差均為零均值常態、標準差 4。每位評審的寬嚴固定，單項誤差相互獨立。觀察限於 20–100 分，未加記憶、疲勞或方法特有誤差。下列數字均來自模擬，尚未用真人作答行為校準。')
    p('')
    p('**如何讀表**　配對準確率看 16 件作品的 120 對先後，兩批取平均。名次變動看同一作品換評審後移動的絕對名次，再對作品平均。單票同分按每人 15 件中的 105 對計，最終同分按全班彙整後的 120 對計。分項的單票看四項合成值。')
    p('')
    p('方括號為逐項近似 95% 蒙地卡羅區間。每班先做兩規則的配對差，再取班平均 ± 1.96 × 班差樣本標準差 ÷ √班數。準確率差為正代表前者較準，名次變動差為負代表前者較穩。區間只涵蓋有限次模擬造成的波動。[模擬研究的精度與配對設計](https://doi.org/10.1002/sim.8086)')
    p('')
    table(MAIN)
    p('**最值得帶進展示的三個結果**')
    p('')
    for a,b,name in [('A5','H10','分項五級對整體十分'),('A5','H5','同為五級，分項對整體'),('A7','H10','分項七級對整體十分')]:
        delta = (d[a][:,0]-d[b][:,0]).mean()
        p(f'- {name}，分項的準確率差為 {delta:+.2f} 個百分點。')
    p('')
    p('只將分項從五級改成七級，不會改變整體與完整排序的任何一張票。兩種打分法的先後可因此對調。主模型保留原本選定的五級，並報告同級數對照，以免事後挑出讓特定方法獲勝的級數。')
    p('')
    p('## 一　四個面向各用幾級，整體打幾分')
    p('')
    p('《115-1 程式設計與統計軟體分組期末報告指引》v1.1 第 19 頁採六構面、同儕每題 1–5 級。專案借用五級，改為 A、B、C、D 各占 25%。第 18 頁教師評分的 0–5 級是另一套規則。完成度由低到高可標成「幾乎無證據、關鍵缺漏、基本達成、大致完整、證據充分」。需按實際面向補上可觀察的例子，無法評估另記。')
    p('')
    p('[McGill 評分規準設計](https://teachingkb.mcgill.ca/tlk/rubrics-the-basics)建議考量能否清楚辨別三到五個表現層級。[UIC 教學中心](https://teaching.uic.edu/cate-teaching-guides/assessment-grading-practices/rubrics/)也指出分析型評分規準常用三至五級。每人填 15 × 4＝60 個欄位，各面向用相同級數有助於共用規則。七級的填答欄位仍是 60 個，辨別相鄰級別的負擔須另測。')
    p('')
    p('整體十分制提供每件只填一次的實用對照。[Preston 與 Colman（2000）](https://compass.arizona.edu/sites/compass.arizona.edu/files/Optimal_number_of_response_categories_in_rating_scales_reliability_validity_discriminating_power_and_respondent_preferences%5B1%5D.pdf)在 149 人的消費服務評量中發現，若干指標隨級數增加到約七級時改善，受訪者最偏好十分制。這只提供候選級數的間接依據，大學生作品互評仍須獨立檢驗。')
    p('')
    p('四項各先評 d 級，等權平均後最多有 4(d−1)＋1 種票值。五級有 17 種，七級有 25 種。整體 d 級每票就只有 d 種。兩者共用一組連續判斷，差在何時分級。無分級時，先平均與先做相同線性換算再平均等價。')
    p('')
    table(['A'+str(k) for k in LEVELS]+['H'+str(k) for k in LEVELS]+['Hround','Hraw'])
    p('整體 17 級與分項五級的理論票值數相同，但分布及同分率仍可不同。100 級是 20–100 之間設 100 個代表值，整十則四捨五入到 20、30、…、100 共 9 個值。整體不分級是保留連續資訊的診斷對照。')
    p('')
    diffs([('A5','H10'),('A6','H10'),('A7','H10'),('A5','H5'),('A7','H7'),('A10','H10'),
           ('A5','H17'),('A7','A5'),('H100','H10'),('R15','H10'),('R15','H100'),('R15','Hraw')])
    p('## 二　觀察值怎樣變成等級')
    p('')
    p('對已限在 20–100 的 x，主模型使用等距代表值，取最近一級，恰在中點取高。令 ⌊·⌋ 為向下取整。')
    p('')
    p('**評級**　R_d(x) ＝ 1 ＋ ⌊(x−20)(d−1)/80 ＋ 0.5⌋。')
    p('')
    p('**換回分數**　S_d(r) ＝ 20 ＋ 80(r−1)/(d−1)。分項票為四個 S_d(R_d(x)) 的平均，整體票則先平均 x 再分級換分。正線性換算保留方法內的最終名次。五級時等於每項評級乘 20 再平均。')
    p('')
    p('五級代表值是 20、40、60、80、100，切點為 30、50、70、90。這些切點是從已選定的分數換算推導出的模擬假設，指引沒有規定評審心中的連續切點。若給定代表值，取最近值會使當次絕對換算誤差最小。這無法保證最終排序最準。')
    p('')
    p('例如兩件作品四項分別全為 69、全為 71。分項五級給 3、4，分項七級同給 5，整體十分同給 7。完整排序保留 71 在前。級數多仍可能讓這一對剛好同分。')
    p('')
    p('門檻平移對照只移動內部切點，保留相鄰間距。五級的 ¼ 格為 5 分，十分制約為 2.22 分。另一個對照把 20–100 切成 d 個等寬區間，五級切點為 36、52、68、84，位置與間距都改變。')
    p('')
    table(['A5','A5low','A5high','A5bin','H10','H10low','H10high','H10bin'])
    diffs([('A5low','A5'),('A5high','A5'),('A5bin','H10bin')])
    p('基準平均 70 恰好是五級制的一個切點。門檻改變會改寫分項和整體的差距，應事先固定規則。使用連續印象的排序不受分級切點影響。')
    p('')
    p('## 三　排序要排幾名，名次換多少點')
    p('')
    p('完整排序使用四項未分級觀察的平均，由高到低排 15 件。第 r 名得 15−r 點，合計 105 點。相鄰名次等差，適合要還原全班先後的問題。換成 15 到 1 點或直接比較平均名次，若投票完整且權重相同，三者排名一致。[Caragiannis 等人的同儕排序研究](https://arxiv.org/abs/1602.07985)提供採用 Borda 計點的先例，並未證明它對本專案所有情境最佳。')
    p('')
    p('只排前 k 名時，已排名次仍得 15−r 點。其餘視為並列，均分剩餘點數，每件得 (14−k)/2 點，適用 k＜15。排前五時，前五得 14、13、12、11、10 點，其餘各 4.5 點。若原始並列跨過截點，先設定各位置點數，再由並列者均分。[Narodytska 與 Walsh 的部分排序計點](https://www.cse.unsw.edu.au/~tw/nwecai2014.pdf#page=2)列出這種做法和其他選擇。')
    p('')
    p('**機制對照**　先打十分，再依等級轉成並列名次點，能和整體十分制共用完全相同的離散資訊。直接排序則使用連續印象。前五未列給零的對照保留前五原點數，因此每票共 60 點，放大第 5 與第 6 的差距。')
    p('')
    table(['R15','Rgrade','H10','H100','R5','R5zero'])
    diffs([('R15','Rgrade'),('Rgrade','H10'),('R5','R5zero')])
    p('先打十分再轉名次，便看不到同一級內的細微差距。這個對照把「保留多少資訊」和「拿相同資訊如何計點」分開。順序規則的效果仍取決於採用哪套分級與同分處理。')
    p('')
    p('**排到多深才接近完整排序**　依提案草稿，對每班計算 1.2 ×（全排準確率百分數 − 前 k 名準確率百分數）。這是每 120 對的等效多錯對數，並列算半錯。以平均差加約 1.645 個模擬標準誤，得到逐項單側 95% 上限。限本情境，並非每班都能達標。')
    p('')
    p('| 每票排幾名 | 準確率 % | 名次變動 | 最終同分 % | 多錯對數 | 單側上限 | 複驗上限 |')
    p('|---:|---:|---:|---:|---:|---:|---:|')
    for k in range(1,16):
        m = d['R'+str(k)].mean(0)
        loss = depth_loss(d, k)
        p(f'| {k} | {m[0]:.3f} | {m[1]:.3f} | {m[2]:.3f} | {loss.mean():.3f} | {upper(loss):.3f} | {upper(depth_loss(check_d,k)):.3f} |')
    p('')
    p('| 平均允許多錯 | 原提案 2、3、5、10、15 名 | 逐一試 1 至 15 名 | 逐一複驗 |')
    p('|---|---:|---:|---:|')
    for tol in (1,2,3):
        p(f'| {tol} 對 | {first_depth(d,TRIAL,tol)} | {first_depth(d,range(1,16),tol)} | {first_depth(check_d,range(1,16),tol)} |')
    p('')
    p('原提案五種深度之外的逐一試算屬探索。上述上限沒有同時涵蓋所有深度的保證。只排前 14 名時，第 15 件已能確定，所以與全排等價。縮短名單仍假定每人看過全部外組作品，實際節省時間要另外量。')
    p('')
    p('## 四　不同大小的評分組怎麼合併')
    p('')
    p('沿用指引第 19 頁。每件排除自組，先平均同一評分組成員的票值，再對 15 個外組等權。n 人組的個人權重為 1/(15n)。改為每人等權時，每位評審的權重為 1/(40−受評組人數)。各方法都用同一套彙整規則。')
    p('')
    p('例如只有一個單人組給 90 分，另一個四人組各給 70 分。組等權得到 80，個人等權得到 74。前者讓每組總影響力相同，後者讓每人總影響力相同。[Kahan 等人的加權說明](https://academic.oup.com/ije/article/52/1/107/6644521)來自叢集研究，這裡只借用其加權單位區分。')
    p('')
    table([key for k in MAIN for key in [k,k+'p']])
    diffs([(k+'p',k) for k in MAIN])
    p('本模型的評審相互獨立且誤差尺度相同。對同一作品，若每張個人票的條件變異相同且相互獨立，平均的變異正比於個人權重的平方和，個人等權使它最小。這項推導只針對單件平均，實際排序比較以上表為準。若同組評審意見相依，結果可能不同。')
    p('')
    p('## 五　並列怎麼處理')
    p('')
    p('單票排序的並列者均分所占位置點數。全班彙整後用未四捨五入的票值比較，同分占第 2、3 名者各列第 2.5 名。參考分同分的配對排除，全部參考分相同時準確率無法計算。參考分不同時，排對得 1、並列得 0.5、排反得 0。')
    p('')
    p('[R 的 rank 說明](https://stat.ethz.ch/R-manual/R-devel/library/base/html/rank.html)提供平均名次的定義。[Concordance 技術說明](https://stat.ethz.ch/R-manual/R-devel/library/survival/doc/concordance.pdf#page=1)說明半分及其他處理方式。隨機拆開同分時，兩個先後各有一半機會，故期望得分為 0.5。兩批獨立抽籤還會增加名次波動。')
    p('')
    p('| 規則 | 並列半分 % | 並列零分 % | 略去並列 % | 平均名次變動 | 獨立抽籤預期變動 |')
    p('|---|---:|---:|---:|---:|---:|')
    for key in (*MAIN,'R2','R5','R8','R10'):
        acc,shift,tie,_,rnd = d[key].mean(0)
        strict = acc - .5*tie
        drop = f'{strict/(1-tie/100):.3f}' if tie < 100 else '無可比對'
        p(f'| {label(key)} | {acc:.3f} | {strict:.3f} | {drop} | {shift:.4f} | {rnd:.4f} |')
    p('')
    p('略去並列欄用所有班級與批次實際可區分的配對合計為分母，容易使只區分少數作品的方法看起來很準。抽籤欄按每件作品兩批可占名次的所有組合精確取平均。若 16 件真實品質有別，但兩批都將 16 件全部評為同分，準確率為 50%、同分率為 100%、平均名次變動卻是 0。')
    p('')
    p('## 獨立複驗與重現')
    p('')
    p('| 配對準確率差，百分點 | 第一批 | 獨立複驗 |')
    p('|---|---:|---:|')
    for a,b in [('A5','H10'),('A5','H5'),('A6','H10'),('A7','H10'),('A10','H10'),('R15','H10'),('R15','H100'),('Rgrade','H10'),('A5bin','H10bin')]:
        p(f'| {label(a)} − {label(b)} | {ci(d[a][:,0]-d[b][:,0])} | {ci(check_d[a][:,0]-check_d[b][:,0])} |')
    p('')
    p('**重現方式**　保留 verification 內相依模組，在專案根目錄執行下列指令。需 Python 3.10 以上與 NumPy。第二個指令可選擇另存逐班 CSV，欄位包含種子、班號、規則、配對準確率、名次變動、最終與單票同分率，以及隨機拆分並列時的預期變動。')
    p('')
    p('    py -3 verification/demo_scoring_decisions.py')
    p('    py -3 verification/demo_scoring_decisions.py --csv')
    p('')
    p('CSV 的 A、H、R 依次為分項、整體及排序。數字是級數或名次深度。p 為個人等權，low、high、bin 為兩種平移與等寬，round 為整十，raw 為連續，grade 為十分制轉排序，zero 為未列給零。各百分率用 0–100 表示。')
    p('')
    p('**內建驗算**　每批前兩班的三種主規則和既有逐票算法交叉核對，容差 10⁻¹⁰。另驗算五級門檻、部分排名及跨界並列、每票總點數、兩種彙整權重、全同分與抽籤的期望名次變動。檢查通過後才產生本表。')
    return '\n'.join(lines)+'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', action='store_true', help='另存逐班結果')
    args = parser.parse_args()
    check()
    results = [run(seed, 5000) for seed in SEEDS]
    target = Path(__file__).with_suffix('.md')
    target.write_text(report(*results), encoding='utf-8')
    if args.csv:
        import csv
        with target.with_suffix('.csv').open('w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['seed','class','rule','accuracy_pct','mean_abs_rank_change',
                        'final_ties_pct','ballot_ties_pct','expected_random_change'])
            for seed, data in zip(SEEDS,results):
                for k, rows in data.items():
                    w.writerows([seed, i, k, *row] for i, row in enumerate(rows, start=1))
    print(target)


if __name__ == '__main__':
    main()


