# 衡量｜三種評選制度的排名準確度與穩定性

主辦人要決定每位評審如何給分、排到第幾名。這份固定版本包含可離線重算的示範、Python 生成器、R 配對分析、實驗資料、查核紀錄。用瀏覽器直接開啟 HengLiang.html，完整設定及固定複驗在 stage5_v1_3_2/simulator.html。無須登入或付費 API。報告與影片由課程成果包管理。

## 作者與責任

G10　程毓庭 提出題目與寬嚴假設、決定四面向與情境、審查顯示方式、手算並列及整合成果。Codex 協助實作、重跑、圖表和整理。獨立使用者試用只作介面回饋。檔案組合與版本標記由本機整理，早期研究階段以原始版本檔和修正紀錄保存，Git 記錄起自本次本機封裝。未將過去的討論日期當成提交時間。

## 建立環境

實測 Windows x64，Python 3.12.14、NumPy 2.3.5、R 4.6.1、renv 1.3.1、Node.js 24.22.3。建議用這些版本，預留約 1 GB。先解壓整個版本，保留 .Rprofile 等隱藏檔。在有 run.py 的目錄開啟終端機。確定 Rscript、node 與 Python 能從終端機叫用。Windows PowerShell 範例如下。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Rscript -e "renv::restore(prompt = FALSE)"
Rscript -e "renv::status()"
.\.venv\Scripts\python.exe -B run.py check
.\.venv\Scripts\python.exe -B run.py quick
.\.venv\Scripts\python.exe -B run.py full
Rscript --vanilla plot.R
```

macOS 或 Linux 可改用 python3 和 .venv/bin/python。若未將 R 加入 PATH，可對 quick、full 加上 --rscript 並提供 Rscript 路徑。初次還原 renv 及安裝 NumPy 需要套件來源或本機快取，建置費用由環境決定。數值分析只使用 base R 與隨附標準套件，重建時使用 --vanilla 排除個人設定。若無網路，可先以原始表及瀏覽器核對；已備上述軟體與 NumPy 就能離線重跑。字型或不同 R 裝置會改變圖中中文寬度，必要時改用支援繁體中文的系統字型。無伺服器、憑證或雲端模型依賴。

## 如何驗收

1. check 依 files.sha256 檢查檔案。若失敗請從原始 ZIP 再解壓至新目錄，避免試算表自行改動 CSV。Git 請保留原換行。完整性比對不能取代計算檢驗。
2. quick 在全新工作目錄執行每情境 40 輪，約 7 秒。應見 unique rows 9640、audited class-methods 482、PASS quick。查看主控台 Output 指向的 stage3/quick/checks.txt。此項只驗流程。
3. full 約 5 分半，實際依機器而異。記下 Output 的新工作目錄，可用 --work 指定另一個空資料夾。它重建 stage3/replication 與 stage5/evidence，執行 Python、R、Node 核對及失敗測試，最後應見 PASS full。快照保留原位。13 情境各 5,000 輪，含對照共 1,205,000 列，核心 195,000 列。基準 R15 準確率 97.43142%，變動 0.50194 名，容許平均多錯 2 對時，基準前 8 名，全情境前 10 名。輸出 CSV 整體比較絕對差小於 1e-9，獨立重算主表門檻 1e-10。方法排序或門檻判斷須相同。請保留首次差異而非放寬容差。先看 Python 及 NumPy 版本，再查排序、截斷、亂數設定及鍵順序。
4. plot.R 讀取目前目錄內三份固定結果表，產生 figures/noise.png、depth.png。要畫新結果，將此檔複製到 full 列出的工作目錄後在那裡執行。寬嚴 4 分下，完整排序相對整體十級的準確率差由誤差 2 分的 +0.296 百分點，到 3 分的 −0.675 百分點。
5. 單獨測試技能可執行 python stage4/tests/skill_cases.py。第一次 7,712 列 PASS，第二次加重複列必須 STOP 並指出第 2、7714 行。技能說明在 stage4/skills/peer-assessment-check/SKILL.md。node checks/verify_ui_data.cjs 另驗五件手算、同分與網頁引擎。

## 檔案與方法

- stage3/generate.py 以種子 314159265 生成 16 組同一批作品與兩批評審，先排除自組，再等權平均各組。Python random MT19937、NumPy PCG64 依程式各自使用。每輪兩批評選保存在 classes.csv.gz 的同一列，依 case_id、rep、method 區分。stage3/analyze.R 按輪配對，輸出 method_summary.csv、paired.csv、depth.csv 等。sessionInfo.txt 和 python_version.txt 記錄環境。
- stage5/analysis/experiment.py 用新種子 20261215 生成探索表，crosscheck.R 按計數重算。每一格 10,000 輪。先讀 stage5/PLAN.md。兩個實驗不合併估計。rank-noise-guide 是獨立評審的固定範例。瀏覽器使用不同引擎，不能把相同種子視為逐筆相同。
- stage5_v1_3_1 為核對修正前後所需的比較基準。stage5_v1_3_2 保留完整原型。HengLiang.html 把三種方法、解讀及區間放在同一畫面。載入原型後先選評選方式，再選比較目標和設定。瀏覽器無法執行時請讀取 stage3/replication/method_summary.csv。指標與限制詳見交件成果中的資料字典。
- 檢驗證據收在 checks 與各階段 evidence。所有品質、評審、選票與班級皆為合成資料，2026 年 12 月建立。沒有真實評選紀錄或訓練集。等權、誤差及排序負擔是假設，時間和疲勞未測量。複驗只能支持指定模型內的結果。
- 原創程式、圖表與合成資料依作者核准的課程展示和查核範圍使用，暫無一般再散布授權。renv/activate.R 保留上游授權說明，執行環境套件由原提供者散布。個別試用、同意書及反思不納入版本，無須取得這些資料即可重建統計結果。
- 驗收人另在私人位置記錄自己的代碼、環境、日期、固定版本與 SHA、指令、預期與實際輸出、差異及修正。驗收紀錄只交教師限制存取位置。不要把個資加入 repo。
