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

## RC 合成評估報告

保留原有 30 筆。新增 [獨立標註檔](../backend/evaluation/rc_labels.json)，共 20 組情境、每組五種任務，合計 100 筆。標註與 [評分程式](../backend/evaluation/rc.py) 分離，評分時直接讀取固定答案。從 backend 執行 `python -m evaluation.rc` 可重建 [逐筆輸出](../backend/evaluation/rc_results.json)。重新執行會改變延遲。

|離線任務|規則引擎|不用規則的對照基準|主要評分對象|
|---|---|---|---|
|需求分析|20/20|20/20（照原文拆句）|功能文字|
|需求衝突|20/20|20/20（文字不同即判衝突）|衝突／一致|
|資訊缺漏|20/20|10/20（一律判定阻斷）|阻斷問題或已充分|
|變更影響|20/20|—|靜態擷取維度及元件|
|測試草稿|20/20|20/20（照抄輸入）|案例分類與預期結果|

規則引擎共 100/100 筆集合全對，但**這組分數不能當成 AI 品質指標**。不用任何規則的對照基準，在需求分析、需求衝突、測試草稿三項同樣拿到 20/20，代表這些標註與規則引擎的做法同源，一致率必然偏高。只有資訊缺漏從 10/20 提升到 20/20 有參考價值，而且仍是合成標註。它只適合在改版時檢查前後輸出是否一致。Coverage 100% 代表每筆有回應。引用符合率只檢查標籤和原文子字串，無法反映語意正確性。此批平均本機函式耗時 0.208 ms，排除網路與 UI。

Live 模型與真人評估未執行。Token、每次成本、人工修改率均為空。20 組合成樣本未經第三方盲審，不能推論企業成效。下一階段應平衡資料充分及缺漏的對照組，分開資料開發與保留測試，請兩位審查者獨立評分並記錄分歧。
