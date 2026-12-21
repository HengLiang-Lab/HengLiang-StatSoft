# 重跑與裝置測試

標準重跑按頂層 README，在終端執行 Python 的 run.py --check、--quick 或 --full。完整重跑包含程式根目錄的 engine.test.cjs、decision.test.cjs。可另外執行 python -B checks/crossverify.py，查核單一情境與跨情境的配對標準誤、上下界及最低設定。終端輸出內的 STOP 是檢驗異常輸入時預期的防護，最後仍須看結束碼。

額外的操作測試使用本機 Chrome 與 Playwright 1.62.1。需讓 Node.js 可載入 playwright，將環境變數 CHROME 設為 Chrome 執行檔的路徑，從根目錄執行下列指令。

- node checks/browser.cjs --full　用合成資料驗證七種選法、七種寬度、下載、取消、錯誤及瀏覽器重算。
- node checks/trial-test.cjs ../trial.html　參數改成同版試用檔路徑。只使用自動測試字串，畫面會另存 trial_view.png，建議在新解壓目錄執行。此程序無法取代真人測試。
- 選用的研究圖冊可在有微軟正黑體的 Windows 環境重建。另用已安裝 requirements-figures.txt 所列套件的 Python 執行 python -B figures.py chart-output。圖冊由固定結果重繪。原型及統計驗證不依賴製圖套件。

基準頁的研究三法和任選比較使用不同的校正範圍。固定研究圖以圖註為準，自選比較每個指標在同一次比較的 1 組或 3 組配對差內校正。臨界點使用未四捨五入的數字。
