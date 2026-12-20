"""Mock 專用建議，索引對應五份示範需求。不得視為客戶已確認條件。"""

SCENARIOS = [
    {
        "normal": "Given 主管隸屬 A 部門 When 下載 A 部門報表 Then 僅包含 A 部門可見的資料",
        "exception": "Given 報表產生中斷 When 主管下載 Then 提示產生失敗且不傳回殘缺檔案",
        "permission": "Given 主管隸屬 A 部門 When 嘗試下載 B 部門報表 Then 拒絕下載且不顯示 B 部門資料",
        "boundary": "Given 所選月份無報表資料 When 主管下載 Then 顯示無資料且不帶入其他月份",
        "validation": "Given 部門代碼不存在 When 提交下載條件 Then 提示代碼無效且不產生檔案",
        "answer": "Given 主管選擇所屬部門的月報 When 下載完成 Then 取得 CSV 且只包含指定部門和月份",
    },
    {
        "normal": "Given 訂單已完成且商品符合退款政策 When 買家送出退款申請 Then 顯示申請狀態及識別碼",
        "exception": "Given 退款服務暫時無法回應 When 買家送出申請 Then 顯示待查詢狀態並阻止重複退款",
        "permission": "Given 買家不擁有此訂單 When 嘗試退款 Then 拒絕並隱藏訂單明細",
        "boundary": "Given 商品已超過可退期限 When 提交申請 Then 顯示逾期且不建立退款單",
        "validation": "Given 退款數量大於購買數量 When 送出 Then 標示數量錯誤",
        "answer": "Given 數位商品訂單完成後第 1 天 When 買家要求退款 Then 依商品類型拒絕申請",
    },
    {
        "normal": "Given 員工持有有效公司帳號 When 通過公司身分驗證 Then 進入獲授權的工作區",
        "exception": "Given 身分服務無回應 When 員工登入 Then 顯示暫時無法登入且不建立工作階段",
        "permission": "Given 員工權限已取消 When 嘗試查看受限內容 Then 拒絕存取",
        "boundary": "Given 同一離職事件已處理 When 再次收到事件 Then 維持停用且不影響其他員工",
        "validation": "Given 員工識別碼空白 When 收到停權要求 Then 中止並回報識別錯誤",
        "second": "Given 帳號仍可登入 When 確認員工已離職 Then 自動撤銷該員工權限",
        "answer": "Given 員工持有已登入工作階段 When 接獲人資離職通知 Then 既有工作階段立即失效",
    },
    {
        "normal": "Given 網站目前為英文 When 切換至繁中或日文 Then 畫面以選定語言呈現",
        "exception": "Given 譯文載入失敗 When 切換語言 Then 保留可讀文字並提示重試",
        "permission": "Given 使用者沒有管理權限 When 切換日文 Then 仍不可見管理內容",
        "boundary": "Given 標題使用最長的核定譯文 When 平板載入頁面 Then 文字可完整閱讀且不遮擋按鈕",
        "validation": "Given 語言代碼無效 When 開啟頁面 Then 使用既有預設語言且無空白畫面",
        "answer": "Given 已提供日文譯文 When 在登入頁選日文並登入 Then 登入頁與首頁皆套用日文",
    },
    {
        "normal": "Given 客戶資料已在 CRM 更新 When 同步成功 Then 目標系統對應客戶顯示最新核准欄位",
        "exception": "Given 目標系統中斷 When 同步失敗 Then 保留失敗紀錄及待處理項目",
        "permission": "Given 連線帳號無目標寫入權限 When 執行同步 Then 拒絕更新且不洩漏客戶內容",
        "boundary": "Given 同一版資料已同步 When 重複收到相同異動 Then 目標系統不產生重複客戶",
        "validation": "Given 缺少客戶識別碼 When 進行欄位對應 Then 標記錯誤且不覆寫其他客戶",
        "answer": "Given CRM 姓名與電話已更新 When 每小時同步完成 Then ERP 同一客戶的姓名與電話一致",
    },
]
