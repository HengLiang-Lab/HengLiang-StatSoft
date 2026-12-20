# 瀏覽器重測
兩個選用腳本需在另有 playwright 和 Chrome 的測試環境執行。CHROME_PATH 指到 chrome.exe，NODE_PATH 指到已安裝的 playwright 所在 node_modules。另開空白工作資料夾，使用 node 加上檢查腳本和 HengLiang.html 的完整路徑，依序執行 qc.cjs 及 extended.cjs。截圖寫入當時目錄。正式統計重跑與 Node 測試不需 Playwright。
qc 驗證 21 組門檻、42 種敏感度顯示和 7 種寬度，確認頁面內容與內嵌資料相符，再實跑外評、重複與匯出。extended 測試無級數達標及萬輪自訂。時間限制為測試機設定，慢速機須區分運算逾時與數值差異。網頁資料與 R 及手算值的獨立查核另見 verify.py、engine.test.cjs。
2026 年 12 月。首次測試找不到唯一的展開按鈕，改以結果區限定。另一次建立 Worker 後停在開始計算，確認啟動訊息遺漏，補上 wk.postMessage(c)，再測外部 1200 輪與團隊 10000 輪。R 的絕對路徑在中文資料夾無法開檔，改用相對引數並顯式關閉 gz 連線。
