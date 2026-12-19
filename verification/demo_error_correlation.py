"""四項判斷誤差相關的配對試算。Python 3.10+，NumPy 可加速。
自專案根目錄執行 py -3 verification/demo_error_correlation.py 產生 Markdown。
沿用同目錄 demo_judgment_error、demo_quality_correlation 及其計分規則。
"""
from collections import defaultdict
from math import sqrt
from random import Random
from statistics import mean
from demo_judgment_error import (
    SEED, REPEAT_SEED, N, K, M, METHODS, NOISE, G, make_class,
    disturbances, random_tasks, validate, rescale, ci, np
)
from demo_quality_correlation import fast_batch, scalar_batch, prepare

CORRS = (0, .2, .5, .8)
SDS = (2, 4, 8)
BASE = (4, 0, False)


def errors(z, h, sd, r, match=False):
    """z 是四個獨立的標準常態，h 是同一人對同一件作品的共同標準常態。
    向量版 z 最後一維為面向。match 時改用正交分解保持每件平均完全相同。
    """
    if match:
        mid = z.mean(axis=-1, keepdims=True)
        return sd * (mid + sqrt((1-r)/(1+3*r)) * (z-mid))
    return sd * (sqrt(1-r)*z + sqrt(r)*h)


def convert(panels, shared, sd, r, match):
    """逐票實作供核對及無 NumPy 的環境使用。"""
    def single(e, h):
        if match:
            avg = sum(e)/K
            k = sqrt((1-r)/(1+3*r))
            return [sd*(avg + (v-avg)*k)/NOISE for v in e]
        return [sd*(sqrt(1-r)*v/NOISE+sqrt(r)*h) for v in e]
    return [[[(g,b,[single(e,h) for e,h in zip(err,hs,strict=True)])
              for (g,b,err),hs in zip(panel,u,strict=True)]
             for panel,u in zip(pair,d,strict=True)]
            for pair,d in zip(panels,shared,strict=True)]


def trial(seed):
    rng, extra = Random(seed), Random(seed+206057)
    retry = Random(seed+1000+700+5)
    specs = [(s,r,False) for s in SDS for r in CORRS]
    specs += [(4,r,True) for r in CORRS[1:]]
    out = defaultdict(list)
    for start in range(0,N,40):
        work, refs, panels, shared = [], [], [], []
        for _ in range(min(40,N-start)):
            items,_ = rescale((1,70,5),make_class(rng)[0],retry)
            work.append(items)
            refs.append([sum(q)/K for q in items])
            panels.append([list(disturbances(rng)) for _ in range(2)])
            # 與前一步同一批評審、相同的固定寬嚴、逐項觀察及共同印象抽樣。
            shared.append([[random_tasks(extra)[3] for _ in G] for _ in range(2)])
        if np is not None:
            shifts,raw = prepare(panels)
            z = raw/NOISE
            h = np.asarray(shared)[...,None]
        for spec in specs:
            s,r,match = spec
            if np is None:
                batch = scalar_batch(work,refs,convert(panels,shared,*spec),4)
            else:
                e = errors(z,h,*spec)
                if match:
                    np.testing.assert_allclose(e.mean(-1),s*z.mean(-1),rtol=0,atol=1e-12)
                if start == 0:
                    # 抽查輸入相關及邊際 SD，並用獨立的逐票演算檢驗三種計分結果。
                    samples = e.reshape(-1,K)
                    target = s/sqrt(1+3*r) if match else s
                    assert abs(samples.std()/target-1)<.02
                    np.testing.assert_allclose(np.corrcoef(samples.T),r+(1-r)*np.eye(K),atol=.025,rtol=0)
                batch = fast_batch(work, refs, (shifts, e), 4)
                if start == 0:
                    checked = scalar_batch(work[:2],refs[:2],convert(panels[:2],shared[:2],*spec),4)
                    np.testing.assert_allclose(batch[:2],checked,atol=1e-10,rtol=0)
                batch = batch.tolist()
            out[spec].extend(batch)
    assert all(len(rows)==N for rows in out.values())
    return out


def entries(rows):
    return [mean(c[m][k] for c in rows) for k in (0,1) for m in range(3)]


def row(rows):
    return " | ".join(f"{x:.{2+i//3}f}" for i,x in enumerate(entries(rows)))


def contrast(x, y, m, j, k):
    return ci([a[m][k]-b[j][k] for a,b in zip(x,y,strict=True)],2+k)


def table(data, s, match=False):
    print("| 誤差相關 | 每項 SD | 平均誤差 SD | 分項 % | 十分 % | 排序 % | 分項 名 | 十分 名 | 排序 名 |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in CORRS:
        single = s/sqrt(1+3*r) if match else s
        average = single*sqrt(1+3*r)/2
        vals = data[s,r,match and r>0]
        print(f"| {r} | {single:.3f} | {average:.3f} | {row(vals)} |")
    print()


def uncertainty(data):
    print("| 誤差相關 | 方法 | 準確率差（百分點） | 名次變動差（名） |")
    print("|---:|---|---:|---:|")
    for r in CORRS[1:]:
        a,b = data[4,r,False],data[BASE]
        for m,name in enumerate(METHODS):
            print(f"| {r} | {name} | {contrast(a,b,m,m,0)} | {contrast(a,b,m,m,1)} |")
    print()


def margins(data, s=4):
    print("| 誤差相關 | 比較 | 準確率差（百分點） | 名次變動差（名） |")
    print("|---:|---|---:|---:|")
    for r in CORRS:
        a = data[s,r,False]
        for i,j in ((2,1),(1,0)):
            print(f"| {r} | {METHODS[i]}減{METHODS[j]} | {contrast(a,a,i,j,0)} | {contrast(a,a,i,j,1)} |")
    print()

def report(a,b):
    print("""# 四面向互評的判斷誤差相關與共同印象

## 設計與讀法

本試算只改變同一位評審評同一件作品時，四個面向判斷誤差之間的關係。以共同印象造成的偏移，模擬一種可能的月暈機制。無法僅憑相關判定心理成因。參數屬情境假設，未用真實學生資料估計。

每個情境 1,000 個班級。每班 16 組，1 到 4 人組各四組，共 40 人。每人各評 15 件外組作品。先在各評審組內平均，再對 15 個外組等權平均。作品總分常態分布平均 70、SD 5，四項各占 25%，真實面向兩兩相關 0.5。評審固定寬嚴為平均 0、SD 4 的常態。三法共用相同的原始印象，額外作答、記憶和疲勞皆關閉。

各面向的真實品質加上寬嚴與判斷誤差後限制在 20 至 100 分。分項法把各項轉五級再平均，整體法先平均再轉十級，等距分級且正中取高。完整排序依分級前的平均排序，15 件由 14 到 0 點，平手均分。

每列前三個百分比為最終配對準確率。每班 120 對，排對得 1、並列 0.5、反向 0，兩批取平均。最後三欄是同班換一批獨立評審後的平均絕對名次變動，平手使用平均名次。準確率愈高愈準，名次變動愈小愈穩。

## 一、每項誤差 SD 固定為 4

令 r 為六對相同的誤差相關，s 為單項誤差 SD。每名評審對每件作品獨立抽出一個共用的標準常態 H，再為四項各抽一個獨立標準常態 Zₖ，兩者獨立。各項誤差為 s × (√r H + √(1−r) Zₖ)。固定寬嚴另計。r 是共同成分占各項誤差變異的比例。未限分、未分級的四項平均誤差 SD 為 s√(1+3r)/2。

主批次沿用種子 137041，共同印象取自另一亂數流 343098。下列各列共用作品、評審與標準常態抽樣。
""")
    table(a,4)
    print("""### 各方法相較於自身誤差獨立時的改變

差值取該列減去 r = 0。方括號為近似 95% 蒙地卡羅區間，使用各班配對差的平均 ± 1.96 × 配對差樣本標準差 / √1000，僅反映模擬次數有限的波動。
""")
    uncertainty(a)
    print("### 相同誤差相關下，不同方法之間的配對差\n")
    margins(a)
    print("""## 二、另外固定平均誤差，檢查計分方式

這是獨立的診斷對照。將每項 SD 設為 4/√(1+3r)，使平均誤差 SD 一律為 2。保持各評審對各作品在限分前的四項平均完全相同。具體做法是用獨立誤差 eₖ 的平均 ē，加上 √[(1−r)/(1+3r)] × (eₖ−ē)。在聯合常態下滿足目標相關。逐項限分後平均可能略有變動。此對照的每項 SD 會隨 r 改變，不用來取代第一部分的主比較。
""")
    table(a,4,True)
    print("## 三、其餘已選的單項誤差尺度\n")
    for s in (2,8):
        print(f"### 固定每項誤差 SD 為 {s}\n")
        table(a,s)
        margins(a,s)
    print("## 四、第二批 1,000 班的重複驗算\n")
    print("改用種子 915073 及 1121130。新班級與前述主批次獨立。\n")
    for s in (4,2,8):
        print(f"### 固定每項誤差 SD 為 {s}\n")
        table(b,s)
        margins(b,s)
    print("### 第二批固定平均誤差 SD 為 2 的診斷對照\n")
    table(b,4,True)
    print("""## 方法依據與重跑

[Eckes 與 Jin 的研究](https://www.gast.de/fileadmin/gast.de/GAST/4_PDF/2-Forschung-Entwicklung/Publikationen/Eckes_u_Jin_PTAM_1-2022_87-111.pdf)指出需區分真實面向重疊與評審判斷引起的月暈。[四項寫作評分規準的實驗](https://link.springer.com/article/10.1186/s40468-020-00115-0)發現呈現規準的順序會影響群體層次的月暈估計。兩篇研究皆未提供本專案的通用誤差相關值。

從專案目錄執行 `py -3 verification/demo_error_correlation.py`。保留同資料夾的其他計分及模擬程式。Python 3.10 以上。安裝 NumPy 可加速，並在每批前兩個班級逐票驗證、檢查抽樣參數與限分前的平均是否吻合。""")


if __name__=="__main__":
    validate()
    assert K==4 and NOISE==4 and M==16 and N==1000 and (SEED,REPEAT_SEED)==(137041,915073)
    first = trial(SEED)
    second = trial(REPEAT_SEED)
    report(first,second)
