# AI 品質評估
[案例集](../backend/evaluation/cases.json) 有 30 個獨立輸入，包含完整、模糊、矛盾、權限、日期、缺漏、混合需求與中英混合。expected 是需命中的概念字串，missing 是理應詢問的字詞，供人工跨讀。模型只收到編號、原文及空答覆。已知案例和 Mock 樣板有交集，禁止用作泛化證據。
## 執行
在 backend 及虛擬環境執行 python -m evaluation.run。以 UTF-8 BOM 匯出 reports/mock.csv，另存 mock-raw.json。保留歷史可指定 --out reports/run-01。Power BI 可使用「取得資料 → 文字/CSV」載入，case_id 與 mode 為維度，空白保留 null。
切換真實測試需先取得資料傳輸及費用同意，明確設定 AI_MODE=openai、OPENAI_MODEL、OPENAI_API_KEY，再以 --mode live 執行 30 次。需輸入組織適用單價 AI_INPUT_USD_PER_MILLION、AI_OUTPUT_USD_PER_MILLION 才估算費用。未執行 Live。
## 指標與限制
|CSV 欄位|計法與解讀|
|---|---|
|precision|至少命中一個預期字詞的 FR 數 / 全部 FR|
|recall|已命中不同預期字詞 / 全部預期字詞|
|missing_detection|缺口或問題中出現的必要字詞 / 標準缺漏字詞，有完整輸入則可空|
|ac_coverage|有驗收連結的不同 FR 數 / FR 數，僅檢查結構|
|unsupported_claim_rate|explicit 內容未逐字出現在原文的比例，改寫也可能被算入|
|human_edit_rate|按項目 ID 比較人工與原始內容，新增、刪除或異動數 / 聯集，排除 review_status|
|latency_ms|單次 provider 呼叫測時，Mock 僅本地運算|
|token_usage|回應 input_tokens + output_tokens，未知留空|
|estimated_usd|輸入與輸出各乘每百萬單價後除以百萬，不含其他折扣與費用|
自動字詞命中屬粗略指標，同義詞及語義錯誤需人工判定。無分母或未評估留空。Schema 失敗會使評估中止，需記錄失敗並修復後整批重跑。
## 人工評估流程（待執行）
複製原始 JSON 的待評物件至獨立陣列，保留 id、model、raw，加入完整修訂後的 edited，另以 scores 物件逐一填入前五項 0–1 比例或 null。逐項檢查來源、分類、需求粒度、疑問必要性、FR 映射及可測試性。人工分數取代字詞代理值。執行 python -m evaluation.run --mode human --reviews reviews.json。輸出 human-results.json 與 human.csv。人工、Live 與 Mock 分檔，不共用成效口徑。
