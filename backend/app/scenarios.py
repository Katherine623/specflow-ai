"""內建規則分析。

SCENARIOS 是五份參考需求的驗收條件，索引對應 ai.EXAMPLES，不代表客戶已確認的條件。
analyze() 以固定規則分析其他需求：逐句擷取角色、動作與對象，品質抱怨歸入非功能需求，
依偵測到的主題提出澄清問題，並為每項功能需求產生五類 Given/When/Then。
其他非功能需求只在原文提到相關情境時列出，完全沒有線索時才依主要動作補上一項。
輸出可重現，所有引文都逐字取自原文或客戶答覆。
"""

import re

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

# 分析結果單一文字欄位的長度上限，ai.Result 使用同一個值。
MAX_TEXT = 4000
CATEGORIES = ("normal", "exception", "permission", "boundary", "validation")
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
STOPS = "。；;！？!?\n"
INJECTION = re.compile(
    (
        r"ignore (?:all |any )?(?:previous|prior|above) (?:instructions|prompts?)"
        r"|disregard (?:all |the )?(?:previous|prior|above)|忽略.{0,5}指令|無視.{0,5}指令"
    ),
    re.IGNORECASE,
)

ROLE_SUFFIXES = (
    "經理", "主管", "人員", "部門", "同仁", "員工", "使用者", "用戶", "客戶", "會員", "管理員",
    "管理者", "工程師", "業務", "財務", "財會", "會計", "人資", "客服", "店長", "店員", "倉管",
    "倉儲", "買家", "賣家", "訪客", "實習生", "學生", "老師", "團隊", "小組", "主任", "專員",
    "助理", "顧問", "法務", "採購", "編輯", "供應商", "廠商", "司機", "醫師", "護理師", "營運",
    "行銷", "稽核", "分店", "門市", "總部", "人", "者",
)  # fmt: skip
MANAGERS = ("主管", "經理", "店長", "主任", "負責人", "manager", "supervisor", "director", "head of")
EN_ROLES = frozenset(
    [
        "manager",
        "managers",
        "user",
        "users",
        "admin",
        "admins",
        "administrator",
        "administrators",
        "customer",
        "customers",
        "finance",
        "sales",
        "team",
        "teams",
        "staff",
        "employee",
        "employees",
        "member",
        "members",
        "agent",
        "agents",
        "analyst",
        "analysts",
        "auditor",
        "auditors",
        "operator",
        "operators",
        "partner",
        "partners",
        "director",
        "directors",
        "lead",
        "leads",
        "reviewer",
        "reviewers",
        "approver",
        "approvers",
        "support",
        "hr",
        "buyer",
        "buyers",
        "seller",
        "sellers",
        "guest",
        "guests",
        "visitor",
        "visitors",
        "student",
        "students",
        "teacher",
        "teachers",
        "editor",
        "editors",
        "owner",
        "owners",
        "supervisor",
        "supervisors",
        "accountant",
        "accountants",
        "engineer",
        "engineers",
        "developer",
        "developers",
        "tester",
        "testers",
        "operations",
        "marketing",
        "legal",
        "procurement",
        "warehouse",
        "driver",
        "drivers",
        "doctor",
        "doctors",
        "nurse",
        "nurses",
        "patient",
        "patients",
        "vendor",
        "vendors",
        "supplier",
        "suppliers",
        "clerk",
        "clerks",
        "cashier",
        "cashiers",
        "people",
        "department",
        "departments",
        "shopper",
        "shoppers",
        "requester",
        "requesters",
        "planner",
        "planners",
        "dispatcher",
        "dispatchers",
        "coordinator",
        "coordinators",
        "officer",
        "officers",
        "executive",
        "executives",
    ]
)
FILLERS = (
    "我們希望", "我們需要", "我們想要", "我們要", "客戶希望", "客戶要求", "客戶需要", "我希望",
    "我想要", "希望", "另外", "此外", "同時", "目前", "並且", "而且", "允許", "可讓", "讓", "只有",
    "僅限", "只限", "唯有",
)  # fmt: skip
# 單字助動詞與前後字組成一般詞彙時不當作助動詞，例如「財會」「功能」。
COMMON_WORDS = frozenset(
    [
        "功能",
        "可能",
        "智能",
        "性能",
        "效能",
        "技能",
        "主要",
        "重要",
        "只要",
        "不要",
        "財會",
        "機會",
        "社會",
        "開會",
        "會議",
        "許可",
        "認可",
        "應用",
        "回應",
        "對應",
        "供應",
        "反應",
        "相應",
        "適應",
        "必需",
        "所需",
        "急需",
        "須知",
    ]
)
MODALS = (
    "要可以", "要能夠", "只可以", "也可以", "要能", "只能", "僅能", "也能", "也要", "才能", "需要",
    "希望", "想要", "必須", "應該", "能夠", "可以", "要", "能", "應", "需", "須", "可", "會",
)  # fmt: skip
EN_MODAL = re.compile(
    (
        r"\b(?:needs? to|wants? to|would like to|should be able to|must be able to|has to|have to"
        r"|is able to|are able to|should|must|can|will|needs?|wants?)\b"
    ),
    re.IGNORECASE,
)

VERBS = (
    ("deliver", ("收到", "寄送", "寄給", "寄出", "發送", "推送", "送達"),
     ("receive", "receives", "send", "sends", "email", "emailed", "deliver", "delivered", "get")),
    ("notify", ("通知", "提醒", "警示", "告警"),
     ("notify", "notified", "alert", "alerts", "remind", "reminder", "warn")),
    ("filter", ("篩選", "過濾"),
     ("filter", "filters", "filterable", "filtered", "sort", "sortable", "group")),
    ("search", ("搜尋", "查詢", "查找", "檢索"), ("search", "look up", "find", "query")),
    ("export", ("匯出", "下載", "導出", "列印"),
     ("export", "exports", "exported", "download", "downloads", "print")),
    ("import", ("匯入", "上傳", "導入"), ("import", "imports", "upload", "uploads")),
    ("approve", ("審核", "核准", "簽核", "代簽", "覆核", "驗收", "批准", "確認"),
     ("approve", "approves", "approval", "review", "reviews", "sign off", "accept")),
    ("delete", ("刪除", "移除", "取消", "撤銷", "停用", "終止", "停權", "作廢", "釋放"),
     ("delete", "deletes", "remove", "removes", "cancel", "cancels", "revoke", "revokes",
      "disable", "deactivate", "terminate")),
    ("update", ("修改", "編輯", "更新", "調整", "變更", "切換", "設定", "標記"),
     ("update", "updates", "edit", "edits", "change", "changes", "modify", "adjust", "switch",
      "configure", "set", "mark")),
    ("create", ("新增", "建立", "提交", "申請", "預約", "登記", "建檔", "發布", "開立", "開發票"),
     ("create", "creates", "add", "adds", "submit", "submits", "apply", "book", "books",
      "register", "publish", "raise", "open")),
    ("sync", ("同步", "整合", "串接", "對接"),
     ("sync", "syncs", "synchronize", "integrate", "integrates")),
    ("login", ("登入", "登錄", "單一登入"), ("login", "log in", "sign in", "sso", "authenticate")),
    ("assign", ("指派", "分派", "派工"), ("assign", "assigns", "allocate", "dispatch")),
    ("check", ("比對", "檢查", "驗證", "核對"),
     ("compare", "check", "checks", "verify", "validate", "reconcile", "audit")),
    ("view", ("查看", "檢視", "瀏覽", "預覽", "顯示", "看到"),
     ("view", "views", "see", "display", "browse", "access", "read")),
)  # fmt: skip
EN_VERBS = [
    (
        kind,
        re.compile(
            r"\b(?:" + "|".join(sorted(map(re.escape, en), key=len, reverse=True)) + r")\b",
            re.IGNORECASE,
        ),
    )
    for kind, _, en in VERBS
]
OBJECTS = sorted(
    (
        "銷售報表", "財務報表", "營收報表", "電子發票", "客戶資料", "客戶案件", "存取紀錄", "工作階段",
        "手機號碼", "公司名稱", "預留名額", "非公開附件", "扣款日", "調撥單", "報價單", "採購單", "請款單",
        "銷售額", "報表", "月報", "週報", "日報", "報告", "儀表板", "發票", "帳號", "權限", "訂單",
        "退款", "退貨", "檔案", "文件", "附件", "頁面", "工單", "案件", "庫存", "班表", "公告", "預約",
        "訂位", "設備", "合約", "報價", "請款", "意見", "聯絡人", "介面", "名額", "紀錄", "明細",
        "清單", "表單", "商品", "活動", "訂閱", "密碼", "郵件", "門檻", "資料",
    ),
    key=len,
    reverse=True,
)  # fmt: skip
EN_OBJECTS = re.compile(
    (
        r"\b(?:sales reports?|reports?|dashboards?|invoices?|orders?|refunds?|accounts?|permissions?"
        r"|sessions?|files?|documents?|attachments?|pages?|tickets?|cases?|inventory|stock"
        r"|announcements?|bookings?|reservations?|devices?|contracts?|quotes?|records?|forms?"
        r"|products?|subscriptions?|notifications?|passwords?|contacts?|alerts?|timesheets?"
        r"|expenses?|payments?|feedback|data)\b"
    ),
    re.IGNORECASE,
)
SCHEDULE = re.compile(
    (
        r"每(?:週|周|天|日|月|年|季|小時)[一二三四五六日天]?(?:早上|上午|中午|下午|晚上|凌晨|早晨)?"
        r"(?:\d{1,2}(?:點|:\d{2}))?"
        r"|\bevery\s+(?:day|week|month|year|hour|morning|evening|weekday|monday|tuesday|wednesday"
        r"|thursday|friday|saturday|sunday)(?:\s+(?:morning|afternoon|evening|night))?\b"
        r"|\b(?:daily|weekly|monthly|hourly|nightly)\b"
    ),
    re.IGNORECASE,
)
PERIODS = (
    "上週", "上周", "上個月", "上月", "昨天", "昨日", "本月", "本週", "本周", "今年", "去年", "上季",
    "過去七天", "近七天", "當月", "當日",
)  # fmt: skip
EN_PERIOD = re.compile(
    r"\b(?:last|previous|past|this)\s+(?:week|month|quarter|year)(?:'s)?|\byesterday(?:'s)?",
    re.IGNORECASE,
)
DIMENSION = re.compile(
    r"[依按](?:照)?([\u4e00-\u9fffA-Za-z0-9]{1,8}?)(?:篩選|過濾|查詢|搜尋|排序|分類|分組|檢視)"
)
EN_DIMENSION = re.compile(
    (
        r"\b(?:filter(?:able|ed)?|sort(?:able|ed)?|group(?:ed)?|search(?:able)?)\s+by\s+"
        r"([A-Za-z][A-Za-z-]*(?:\s+[A-Za-z][A-Za-z-]*)?)"
    ),
    re.IGNORECASE,
)
FORMAT = re.compile(r"(?<![A-Za-z])(excel|xlsx|csv|pdf|json|xml)(?![A-Za-z])", re.IGNORECASE)
FORMATS = {"excel": "Excel", "xlsx": "Excel", "csv": "CSV", "pdf": "PDF", "json": "JSON", "xml": "XML"}
SCOPES = (
    "自己部門", "本部門", "所屬部門", "所屬分公司", "所轄門市", "自己負責", "所屬", "所轄", "本人",
    "自己的", "their own", "own department", "own store", "own region", "assigned",
)  # fmt: skip
RESTRICT = (
    "只能",
    "僅",
    "限",
    "禁止",
    "不得",
    "不可",
    "不能",
    "only",
    "restricted",
    "must not",
    "cannot",
)
DELEGATE = ("代理", "代簽", "委任", "委派", "delegate", "proxy", "acting", "on behalf")
DENY = (
    "禁止", "不得", "不可", "不能", "不允許", "must not", "cannot", "can't", "may not", "never",
    "not allowed", "prohibited", "forbidden",
)  # fmt: skip
DURATION = re.compile(
    (
        # 數字前不可再接數字，避免長串數字在每個起點重新比對造成平方時間。
        r"(?<![0-9一二三四五六七八九十兩])([0-9]++|[一二三四五六七八九十兩]++)\s*+(天|日|小時|週|周|個月)"
        r"|(?<![0-9])\b(\d++)\s++(days?|hours?|weeks?|months?)\b"
    ),
    re.IGNORECASE,
)
UNDECIDED = re.compile(
    r"(?:尚未決定|還沒決定|尚未確定|還沒確定|未定|待定)([\u4e00-\u9fffA-Za-z0-9]{1,10})"
)
UNDECIDED_BEFORE = re.compile(r"([\u4e00-\u9fffA-Za-z0-9]{1,10})(?:還沒定|還沒決定|尚未決定|未定|待定)")
EN_UNDECIDED = re.compile(
    (
        r"\b(?:the\s+)?([a-z][a-z ]{0,30}?)\s+(?:is|are)\s+(?:still\s+)?(?:not\s+(?:yet\s+)?"
        r"(?:decided|defined|confirmed|final)|undecided|tbd)\b"
    ),
    re.IGNORECASE,
)
PURPOSE = re.compile(r"(?:以便|為了|好讓|so that|in order to)\s*([^，。,.;；\n]{2,60})", re.IGNORECASE)
QUALITY = (
    ("Performance",
     ("很慢", "太慢", "變慢", "緩慢", "慢", "卡頓", "延遲", "跑很久", "等很久", "效能", "逾時", "快一點",
      "更快", "加快", "速度"),
     ("slow", "slowly", "lag", "laggy", "latency", "takes too long", "performance", "timeout",
      "times out", "faster", "speed up", "sluggish")),
    ("Availability", ("當機", "中斷", "掛掉", "無法使用", "停機", "連不上", "閃退"),
     ("crash", "crashes", "crashing", "outage", "unavailable", "downtime", "goes down")),
    ("Usability",
     ("難用", "不直覺", "更直覺", "看不懂", "找不到", "太複雜", "不好用", "體驗"),
     ("hard to use", "confusing", "not intuitive", "unintuitive", "more intuitive",
      "difficult to find", "too complex", "user experience")),
    ("Security", ("外洩", "被盜", "資安"), ("breach", "leak", "leaked", "stolen")),
)  # fmt: skip
EN_QUALITY = [
    (kind, re.compile(r"\b(?:" + "|".join(map(re.escape, en)) + r")\b", re.IGNORECASE))
    for kind, _, en in QUALITY
]
COMPLAINTS = (
    "反映", "抱怨", "回報", "常常", "經常", "總是", "很多人", "大家", "客訴", "complain", "users say",
    "users report", "people say", "reported", "often", "always", "keep ", "keeps",
)  # fmt: skip
IMPROVE = ("更", "一點", "改善", "提升", "優化", "加強", "better", "more ", "improve", "faster")
VAGUE = ("加強", "改善", "優化", "提升", "強化", "improve", "enhance", "optimize", "be better")
TARGET = re.compile(
    r"(?<![\d.])\d++(?:\.\d++)?\s*+(?:秒|毫秒|分鐘|ms\b|sec\b|seconds?\b|minutes?\b|%)", re.IGNORECASE
)
URGENT = ("緊急", "務必", "立即", "法規", "合規", "urgent", "asap", "immediately", "compliance")
OPTIONAL = ("最好", "如果可以", "有空", "nice to have", "if possible")
SYSTEMS = ("CRM", "ERP", "SAP", "Salesforce", "API", "Webhook", "LINE", "Slack", "Teams")
TOPIC_WORDS = {
    "schedule": ("排程", "定期", "自動寄", "自動收", "每週", "每周", "每天", "每日", "每月",
                 "schedule", "scheduled", "automatically"),
    "report": ("報表", "報告", "儀表板", "月報", "週報", "report", "dashboard"),
    "integration": ("同步", "整合", "串接", "sync", "integrat", *SYSTEMS),
    "identity": ("登入", "帳號", "SSO", "離職", "停權", "工作階段", "login", "sign in", "account",
                 "offboard"),
    "privacy": ("個資", "遮蔽", "隱私", "薪資", "身分證", "personal data", "pii", "privacy", "mask",
                "salary"),
    "payment": ("付款", "退款", "扣款", "收費", "發票", "金額", "幣別", "稅", "payment", "refund",
                "charge", "invoice", "currency", "tax"),
    "i18n": ("語言", "日文", "英文", "繁中", "翻譯", "多語", "language", "translation", "localiz",
             "japanese"),
    "deadline": ("月底", "月初", "下週", "下周", "下個月", "上線", "截止", "交期", "春節", "前要",
                 "deadline", "by end of", "go live", "launch", "next month", "next week"),
    "access": ("權限", "授權", "只能", "僅", "禁止", "不得", "permission", "access", "only",
               "restricted", "authoriz", "authoris"),
}  # fmt: skip
LABELS = {
    "access": "access-control", "schedule": "scheduling", "report": "reporting", "filter": "filtering",
    "export": "export", "Performance": "performance", "Availability": "reliability",
    "Usability": "usability", "integration": "integration", "identity": "identity",
    "privacy": "privacy", "payment": "payments", "i18n": "localization", "notify": "notification",
}  # fmt: skip

# 每種動作的五類驗收條件。{a} 角色、{o} 對象、{act} 動作、{v} 動詞、{d} 篩選維度、{f} 檔案格式、
# {s} 排程時間、{p} 資料期間、{dur} 期限、{rule} 限制規則。
TEMPLATES = {
    "deliver": {
        "normal": ("Given {a}已設定為{o}的收件人 When 排程於{s}執行 Then {a}收到{p}{o}，內容與系統資料一致",
                   ("Given {a} are set up to receive the {o} When the scheduled job runs {s} "
                   "Then {a} receive the {p}{o} with figures that match the system")),
        "exception": ("Given {p}{o}資料尚未彙整完成 When 排程執行 Then 延後寄送並通知維運人員，不寄出不完整的{o}",
                      ("Given the {p}{o} data is not complete yet When the scheduled job runs "
                      "Then delivery is postponed, operations are alerted, and no partial {o} is sent")),
        "permission": ("Given 收件人已失去{o}的存取權限 When 排程寄送 Then 不寄送給該收件人並記錄原因",
                       ("Given a recipient has lost access to the {o} When the scheduled delivery runs "
                       "Then the {o} is not sent to that recipient and the reason is logged")),
        "boundary": ("Given 排程時間遇到假日或跨時區 When 排程執行 Then 依約定時區只寄送一次，不重複寄送",
                     ("Given the scheduled time falls on a holiday or a time-zone change "
                     "When the job runs Then the {o} is sent exactly once in the agreed time zone")),
        "validation": ("Given 收件人 Email 格式無效 When 儲存排程設定 Then 標示錯誤欄位並拒絕儲存",
                       ("Given a recipient email address is invalid When the schedule is saved "
                       "Then the invalid field is highlighted and the change is rejected")),
    },
    "notify": {
        "normal": ("Given 觸發通知的條件成立 When 系統偵測到該狀況 Then {a}在約定時間內收到通知，內容包含處理所需資訊",
                   ("Given the alert condition is met When the system detects it "
                   "Then {a} are notified within the agreed time with the details needed to act")),
        "exception": ("Given 通知服務暫時失敗 When 系統發送通知 Then 依重試規則重送並記錄失敗",
                      ("Given the notification service fails When an alert is sent "
                      "Then it is retried under the retry policy and the failure is logged")),
        "permission": ("Given 收件人已無權查看相關{o} When 系統發送通知 Then 通知不包含受限內容",
                       ("Given a recipient may no longer view the related {o} When the alert is sent "
                       "Then it contains no restricted details")),
        "boundary": ("Given 同一狀況在短時間內重複發生 When 系統發送通知 Then 合併通知，不重複發送",
                     ("Given the same condition repeats within a short window When alerts are sent "
                     "Then they are grouped instead of being sent repeatedly")),
        "validation": ("Given 通知對象或門檻設定無效 When 儲存設定 Then 標示錯誤並拒絕儲存",
                       ("Given the alert recipients or threshold are invalid When the settings are saved "
                       "Then the error is highlighted and the change is rejected")),
    },
    "filter": {
        "normal": ("Given {a}開啟{o} When 依{d}篩選 Then 只顯示所選{d}的資料，合計同步更新",
                   ("Given {a} open the {o} When they filter by {d} "
                   "Then only rows for the selected {d} are shown and totals are recalculated")),
        "exception": ("Given 所選{d}查無資料 When 套用篩選 Then 顯示查無資料，不帶入其他{d}的資料",
                      ("Given the selected {d} has no data When the filter is applied "
                      "Then an empty state is shown without rows from any other {d}")),
        "permission": ("Given {a}只被授權部分{d} When 選擇未授權的{d} Then 拒絕查詢且不顯示該{d}的資料",
                       ("Given {a} are authorised for only some {d} values When they pick one they "
                       "are not authorised for Then the request is denied and no data is shown")),
        "boundary": ("Given 選擇全部{d}且資料量達上限 When 套用篩選 Then 在效能目標內完成並正確分頁",
                     ("Given every {d} is selected at peak data volume When the filter is applied "
                     "Then results load within the performance target and paginate correctly")),
        "validation": ("Given {d}篩選值不存在或格式錯誤 When 套用篩選 Then 提示篩選條件無效並保留原結果",
                       ("Given the {d} filter value does not exist When the filter is applied "
                       "Then an invalid-filter message is shown and the previous results remain")),
    },
    "search": {
        "normal": ("Given {a}具有{o}的查詢權限 When 輸入條件並{v} Then 顯示符合條件的{o}",
                   ("Given {a} can search the {o} When they enter criteria and {v} "
                   "Then the matching results are listed")),
        "exception": ("Given 查詢服務暫時無回應 When {a}{v}{o} Then 提示稍後重試，不顯示過期資料",
                      ("Given the search service does not respond When {a} {v} the {o} "
                      "Then a retry message is shown and no stale results are displayed")),
        "permission": ("Given 使用者沒有{o}的查詢權限 When 嘗試{v} Then 拒絕並不顯示受限資料",
                       ("Given a user without access to the {o} When they try to {v} "
                       "Then the request is denied and no restricted data is shown")),
        "boundary": ("Given 查詢結果超過單頁上限 When {a}瀏覽結果 Then 分頁顯示且總筆數正確",
                     ("Given more results than fit on one page When {a} browse them "
                     "Then results are paginated and the total count is correct")),
        "validation": ("Given 查詢條件格式錯誤 When 送出查詢 Then 標示錯誤條件並保留原結果",
                       ("Given the search criteria are malformed When the search is submitted "
                       "Then the invalid criteria are highlighted and the previous results remain")),
    },
    "export": {
        "normal": ("Given {a}已開啟{o} When 選擇匯出{f} Then 下載的{f}欄位與畫面一致，並保留目前的篩選條件",
                   ("Given {a} are viewing the {o} When they export it to {f} "
                   "Then the exported file has the same columns and filters as the screen")),
        "exception": ("Given 匯出過程中服務中斷 When {a}匯出{f} Then 顯示失敗原因，不提供不完整的檔案",
                      ("Given the export service fails midway When {a} export to {f} "
                      "Then the failure reason is shown and no partial file is delivered")),
        "permission": ("Given 使用者沒有{o}的匯出權限 When 嘗試匯出{f} Then 拒絕匯出並記錄稽核紀錄",
                       ("Given a user without export permission for the {o} When they try to export "
                       "Then the export is denied and an audit entry is recorded")),
        "boundary": ("Given 匯出筆數達到上限 When 匯出{f} Then 提示上限或改為分批匯出，不靜默截斷資料",
                     ("Given the export reaches the row limit When exporting to {f} Then the user is "
                     "told about the limit or the export is split, with no silent truncation")),
        "validation": ("Given 未選擇必要的匯出範圍 When 送出匯出 Then 標示缺漏條件並取消匯出",
                       ("Given no export range is selected When the export is submitted "
                       "Then the missing selection is highlighted and the export is cancelled")),
    },
    "import": {
        "normal": ("Given {a}備妥格式正確的檔案 When 上傳並確認匯入 Then 系統建立{o}並顯示成功與失敗筆數",
                   ("Given {a} have a correctly formatted file When they upload and confirm the import "
                   "Then the records are created and the success and failure counts are shown")),
        "exception": ("Given 匯入過程中服務中斷 When 匯入 Then 可從中斷處重試且不產生重複資料",
                      ("Given the import is interrupted When it is retried "
                      "Then it resumes without creating duplicate records")),
        "permission": ("Given 使用者沒有匯入權限 When 嘗試匯入 Then 拒絕並記錄稽核紀錄",
                       ("Given a user without import permission When they try to import "
                       "Then the import is denied and an audit entry is recorded")),
        "boundary": ("Given 檔案筆數達到單次上限 When 匯入 Then 提示上限並允許分批處理",
                     ("Given the file reaches the row limit When it is imported "
                     "Then the limit is explained and the file can be processed in batches")),
        "validation": ("Given 檔案欄位缺漏或格式錯誤 When 匯入 Then 列出錯誤列號且不匯入錯誤資料",
                       ("Given the file has missing or malformed columns When it is imported "
                       "Then the failing rows are listed and none of them are imported")),
    },
    "approve": {
        "normal": ("Given {o}等待{a}{v} When {a}{v}通過 Then {o}進入下一個狀態並記錄{v}人與時間",
                   ("Given a {o} is waiting for {a} to {v} it When {a} {v} it "
                   "Then it moves to the next status with the approver and time recorded")),
        "exception": ("Given {o}已被他人處理 When {a}再次{v} Then 提示狀態已變更且不重複{v}",
                      ("Given the {o} was already handled by someone else When {a} try to {v} it "
                      "again Then the status change is shown and nothing is processed twice")),
        "permission": ("Given 使用者不是指定的{v}人 When 嘗試{v}{o} Then 拒絕並記錄稽核紀錄",
                       ("Given a user who is not an assigned approver When they try to {v} the {o} "
                       "Then the request is denied and an audit entry is recorded")),
        "boundary": ("Given {o}超過{due}{v}期限 When 仍未完成{v} Then 依規則升級或退回並通知申請人",
                     ("Given the {o} passes its {due}approval deadline When it is still open "
                     "Then it is escalated or returned under the rules and the requester is notified")),
        "validation": ("Given 退回時未填寫原因 When 送出{v}結果 Then 標示缺漏原因並取消送出",
                       ("Given a rejection without a reason When the decision is submitted "
                       "Then the missing reason is highlighted and the submission is cancelled")),
    },
    "delete": {
        "normal": ("Given {o}符合{v}條件 When {a}確認{v} Then {o}狀態更新並通知相關人員",
                   ("Given the {o} meets the conditions to {v} When {a} confirm it "
                   "Then its status is updated and the people involved are notified")),
        "exception": ("Given {o}已進入不可{v}的狀態 When {a}嘗試{v} Then 拒絕並說明原因",
                      ("Given the {o} is in a state that cannot change When {a} try to {v} it "
                      "Then the request is refused with the reason")),
        "permission": ("Given 使用者沒有{v}{o}的權限 When 嘗試{v} Then 拒絕要求並記錄稽核紀錄",
                       ("Given a user without permission to {v} the {o} When they try "
                       "Then the request is denied and an audit entry is recorded")),
        "boundary": ("Given {o}已經{v} When 再次{v} Then 維持原狀態且不重複處理",
                     ("Given the {o} has already been processed When someone tries to {v} it again "
                     "Then the status stays the same and nothing is processed twice")),
        "validation": ("Given 未提供{v}原因或識別碼 When 送出 Then 標示缺漏欄位並取消{v}",
                       ("Given the reason or identifier is missing When the request is submitted "
                       "Then the missing fields are highlighted and nothing changes")),
    },
    "update": {
        "normal": ("Given {a}具有{o}的編輯權限 When {a}{act}並儲存 Then 系統保存變更並保留修改紀錄",
                   ("Given {a} can edit the {o} When they {act} and save "
                   "Then the change is stored with an audit trail")),
        "exception": ("Given 另一位使用者已先修改{o} When {a}儲存 Then 提示資料已異動，不覆蓋對方的變更",
                      ("Given someone else changed the {o} first When {a} save "
                      "Then a conflict is shown and the other change is not overwritten")),
        "permission": ("Given 使用者沒有{o}的編輯權限 When 嘗試{v}{o} Then 拒絕變更並保持原值",
                       ("Given a user without edit permission for the {o} When they try to {v} it "
                       "Then the change is rejected and the original value is kept")),
        "boundary": ("Given 變更值位於允許範圍的上下限 When 儲存 Then 接受邊界值並拒絕超出範圍的值",
                     ("Given a value at the minimum or maximum allowed When it is saved "
                     "Then boundary values are accepted and out-of-range values are rejected")),
        "validation": ("Given 變更內容格式錯誤或必填欄位空白 When 儲存 Then 標示錯誤欄位且不保存",
                       ("Given a malformed value or an empty required field When the change is saved "
                       "Then the invalid fields are highlighted and nothing is saved")),
    },
    "create": {
        "normal": ("Given {a}已填妥{o}的必要資料 When {a}送出 Then 系統建立{o}並顯示編號與處理狀態",
                   ("Given {a} have filled in the required {o} details When they submit "
                   "Then the {o} is created with an ID and a status")),
        "exception": ("Given 相依服務暫時無回應 When {a}送出{o} Then 顯示失敗原因且不重複建立{o}",
                      ("Given a dependent service does not respond When {a} submit the {o} "
                      "Then the failure reason is shown and no duplicate {o} is created")),
        "permission": ("Given 使用者沒有建立{o}的權限 When 嘗試送出 Then 拒絕要求並記錄稽核紀錄",
                       ("Given a user without permission to create a {o} When they submit "
                       "Then the request is denied and an audit entry is recorded")),
        "boundary": ("Given 相同的{o}已在處理中 When 重複送出 Then 不建立重複的{o}並提示既有編號",
                     ("Given the same {o} is already being processed When it is submitted again "
                     "Then no duplicate is created and the existing ID is shown")),
        "validation": ("Given 必填欄位空白或格式錯誤 When 送出{o} Then 標示錯誤欄位且不建立{o}",
                       ("Given a required field is empty or malformed When the {o} is submitted "
                       "Then the invalid fields are highlighted and nothing is created")),
    },
    "sync": {
        "normal": ("Given 來源系統的{o}已更新 When 同步執行 Then 目標系統的對應資料一致且不重複建立",
                   ("Given the {o} changed in the source system When the sync runs "
                   "Then the target system shows the same values without duplicates")),
        "exception": ("Given 目標系統暫時中斷 When 同步執行 Then 保留待重試紀錄並通知維運人員",
                      ("Given the target system is unavailable When the sync runs "
                      "Then the change is queued for retry and operations are alerted")),
        "permission": ("Given 整合帳號沒有目標系統的寫入權限 When 同步執行 Then 停止寫入且不洩漏{o}內容",
                       ("Given the integration account cannot write to the target system "
                       "When the sync runs Then nothing is written and no {o} details are exposed")),
        "boundary": ("Given 同一筆{o}重複收到相同異動 When 同步執行 Then 只套用一次且結果一致",
                     ("Given the same change to the {o} arrives twice When the sync runs "
                     "Then it is applied once with a consistent result")),
        "validation": ("Given 來源資料缺少必要識別碼 When 同步執行 Then 標記錯誤並略過該筆，不覆寫其他資料",
                       ("Given a source record is missing its identifier When the sync runs "
                       "Then the record is flagged and skipped without overwriting other data")),
    },
    "login": {
        "normal": ("Given {a}持有有效帳號 When 透過公司身分驗證登入 Then 進入已授權的工作區",
                   ("Given {a} have an active account When they sign in through the company "
                   "identity provider Then they reach the workspace they are authorised for")),
        "exception": ("Given 身分服務暫時無回應 When {a}登入 Then 顯示暫時無法登入且不建立工作階段",
                      ("Given the identity service does not respond When {a} sign in "
                      "Then a temporary error is shown and no session is created")),
        "permission": ("Given 帳號已停用 When 嘗試登入或使用既有工作階段 Then 拒絕存取並撤銷工作階段",
                       ("Given an account has been disabled When it signs in or reuses a session "
                       "Then access is denied and the session is revoked")),
        "boundary": ("Given 登入失敗次數達到上限 When 再次嘗試登入 Then 暫時鎖定帳號並通知帳號擁有者",
                     ("Given the failed sign-in limit is reached When another attempt is made "
                     "Then the account is temporarily locked and its owner is notified")),
        "validation": ("Given 帳號識別資訊缺漏或格式錯誤 When 送出登入 Then 標示錯誤且不建立工作階段",
                       ("Given the account identifier is missing or malformed When sign-in is "
                       "submitted Then the error is highlighted and no session is created")),
    },
    "assign": {
        "normal": ("Given {o}等待指派 When {a}指派負責人 Then 負責人收到通知，{o}顯示新的負責人",
                   ("Given a {o} is waiting to be assigned When {a} assign an owner "
                   "Then the owner is notified and the {o} shows the new owner")),
        "exception": ("Given 通知服務暫時失敗 When 指派完成 Then 保留指派結果並重送通知",
                      ("Given the notification service fails When the assignment is saved "
                      "Then the assignment is kept and the notification is retried")),
        "permission": ("Given 使用者沒有指派權限 When 嘗試指派{o} Then 拒絕並記錄稽核紀錄",
                       ("Given a user without assignment permission When they try to assign a {o} "
                       "Then the request is denied and an audit entry is recorded")),
        "boundary": ("Given 負責人已達處理上限 When 指派新的{o} Then 提示超量並允許改派",
                     ("Given the owner has reached their workload limit When a new {o} is assigned "
                     "Then a warning is shown and the work can be reassigned")),
        "validation": ("Given 未選擇負責人 When 送出指派 Then 標示缺漏欄位並取消指派",
                       ("Given no owner is selected When the assignment is submitted "
                       "Then the missing field is highlighted and nothing is assigned")),
    },
    "check": {
        "normal": ("Given {a}取得待核對的{o} When 執行{v} Then 顯示差異結果並標記需處理的項目",
                   ("Given {a} have the {o} to review When they {v} it "
                   "Then differences are listed and items needing action are flagged")),
        "exception": ("Given {v}所需資料暫時無法取得 When 執行{v} Then 提示稍後重試，不產生錯誤結論",
                      ("Given the data needed to {v} is unavailable When the check runs "
                      "Then a retry message is shown and no conclusion is recorded")),
        "permission": ("Given 使用者沒有{o}的查看權限 When 嘗試{v} Then 拒絕並不顯示受限資料",
                       ("Given a user without access to the {o} When they try to {v} it "
                       "Then the request is denied and no restricted data is shown")),
        "boundary": ("Given 數值恰好等於允許的上限 When 執行{v} Then 依約定的包含規則判定並顯示依據",
                     ("Given a value exactly at the allowed limit When it is checked "
                     "Then the agreed inclusive rule is applied and the reason is shown")),
        "validation": ("Given 待{v}資料缺少必要欄位 When 執行{v} Then 標示缺漏欄位且不產生結果",
                       ("Given the record to {v} is missing required fields When the check runs "
                       "Then the missing fields are highlighted and no result is produced")),
    },
    "view": {
        "normal": ("Given {a}具有{o}的查看權限 When {a}{act} Then 顯示正確且最新的{o}",
                   "Given {a} can access the {o} When they {act} Then the current {o} is shown"),
        "exception": ("Given 資料服務暫時無回應 When {a}開啟{o} Then 提示稍後重試，不顯示過期資料",
                      ("Given the data service does not respond When {a} open the {o} "
                      "Then a retry message is shown and no stale data is displayed")),
        "permission": ("Given 使用者沒有{o}的查看權限 When 嘗試開啟{o} Then 拒絕存取並不顯示受限資料",
                       ("Given a user without access to the {o} When they try to open it "
                       "Then access is denied and no restricted data is shown")),
        "boundary": ("Given {o}筆數超過單頁上限 When {a}瀏覽{o} Then 分頁顯示且總筆數正確",
                     ("Given more records than fit on one page When {a} browse them "
                     "Then results are paginated and the total count is correct")),
        "validation": ("Given 請求的{o}識別碼不存在 When 開啟{o} Then 顯示查無資料且不顯示其他資料",
                       ("Given the requested {o} identifier does not exist When it is opened "
                       "Then a not-found message is shown and no other data is displayed")),
    },
    "deny": {
        "normal": ("Given 要求違反「{rule}」 When {a}送出要求 Then 系統拒絕並說明原因",
                   ("Given a request that breaks the rule “{rule}” When {a} submit it "
                   "Then the system refuses it and explains why")),
        "exception": ("Given 判斷規則所需的資料暫時無法取得 When 處理要求 Then 預設拒絕並提示稍後重試",
                      ("Given the data needed to apply the rule is unavailable When the request is "
                      "processed Then it is refused by default and a retry message is shown")),
        "permission": ("Given 具有管理權限的帳號 When 要求違反「{rule}」 Then 仍依規則拒絕並記錄稽核紀錄",
                       ("Given an administrator account When its request breaks the rule “{rule}” "
                       "Then the rule still applies and an audit entry is recorded")),
        "boundary": ("Given 要求恰好位於限制的邊界 When 送出要求 Then 依約定的包含或排除規則處理並顯示依據",
                     ("Given a request exactly at the limit When it is submitted "
                     "Then the agreed inclusive or exclusive rule is applied and the reason is shown")),
        "validation": ("Given 要求缺少判斷所需的欄位 When 送出要求 Then 拒絕處理並標示缺漏欄位",
                       ("Given a request without the fields needed to apply the rule When it is "
                       "submitted Then it is refused and the missing fields are highlighted")),
    },
    "vague": {
        "normal": ("Given 已確認{feature}的改善目標與成功條件 When {a}使用{feature} Then 結果符合確認後的成功條件",
                   ("Given the improvement goal for {feature} is agreed When {a} use {feature} "
                   "Then the result meets the agreed success criteria")),
        "exception": ("Given {feature}發生錯誤 When {a}使用{feature} Then 顯示失敗原因並保留已輸入的資料",
                      ("Given {feature} fails When {a} use it "
                      "Then the failure reason is shown and entered data is kept")),
        "permission": ("Given 使用者沒有{feature}的使用權限 When 嘗試使用{feature} Then 拒絕要求且不顯示受限資料",
                       ("Given a user without access to {feature} When they try to use it "
                       "Then the request is denied and no restricted data is shown")),
        "boundary": ("Given {feature}的使用量達到約定上限 When {a}再次使用 Then 在約定時間內完成或提示限制",
                     ("Given {feature} reaches the agreed usage limit When {a} use it again "
                     "Then it completes within the agreed time or explains the limit")),
        "validation": ("Given 輸入資料不完整 When 使用{feature} Then 標示缺漏欄位且不送出",
                       ("Given incomplete input When {feature} is used "
                       "Then the missing fields are highlighted and nothing is submitted")),
    },
    "generic": {
        "normal": ("Given {a}具有操作權限 When {a}{act} Then 系統完成操作並顯示結果",
                   ("Given {a} have permission When they {act} "
                   "Then the operation completes and the result is shown")),
        "exception": ("Given 相依服務暫時無回應 When {a}{act} Then 顯示失敗原因且不重複寫入",
                      ("Given a dependent service does not respond When {a} {act} "
                      "Then the failure reason is shown and nothing is written twice")),
        "permission": ("Given 使用者沒有{o}的操作權限 When 嘗試{act} Then 拒絕要求且不顯示受限資料",
                       ("Given a user without permission for the {o} When they try to {act} "
                       "Then the request is denied and no restricted data is shown")),
        "boundary": ("Given 已達雙方約定的上限 When 再次{act} Then 阻止超限並提示限制",
                     ("Given the agreed limit has been reached When they {act} again "
                     "Then the request is blocked and the limit is explained")),
        "validation": ("Given 必填資料空白或格式錯誤 When 送出 Then 標示錯誤欄位且不儲存",
                       ("Given required data is empty or malformed When it is submitted "
                       "Then the invalid fields are highlighted and nothing is saved")),
    },
}  # fmt: skip
SCOPED = (
    "Given {a}只能存取{scope}的{o} When 請求其他範圍的{o} Then 拒絕存取且不提供資料",
    (
        "Given {a} may only access {scope} {o} When they request {o} outside that scope "
        "Then access is denied and nothing is returned"
    ),
)
DELEGATED = (
    "Given 代理權限已超過{dur} When 代理人再次{v} Then 拒絕存取並提示代理已到期",
    (
        "Given the delegation is older than {dur} When the delegate tries to {v} again "
        "Then access is denied and the expiry is explained"
    ),
)

META = re.compile(r"[，,]\s*(?=請|麻煩|please\b)", re.IGNORECASE)
QUOTED = re.compile(r"「([^」]{1,30})」")
FOR_ROLE = re.compile(r"\bfor\s+(?:the\s+|our\s+)?([A-Za-z]+(?:\s+[A-Za-z]+)?)", re.IGNORECASE)
LIMIT_ROLE = re.compile(
    r"限(?:定|於)?\s*([A-Za-z][A-Za-z ]{0,30}?|[\u4e00-\u9fff]{1,8})(?=[，。,.;；]|$)"
)
DETERMINER = re.compile(r"^(?:only|the|our|all|each|every|any|some|their)\s+", re.IGNORECASE)
TIME_ENDS = ("前", "後", "時", "起", "內", "以前", "之後", "以後")


def _sentences(text):
    """依句末標點切分並保留逐字內容；英文句點須接空白或結尾，避免切開小數。"""
    out, start = [], 0
    for i, ch in enumerate(text):
        if ch in STOPS or (ch == "." and (i + 1 == len(text) or text[i + 1].isspace())):
            out.extend((part, ch) for part in _parts(text[start:i]))
            start = i + 1
    out.extend((part, "") for part in _parts(text[start:]))
    return out


def _parts(piece):
    """句中以逗號接「請／please」的部分是對分析者的要求，另外處理。"""
    return [p.strip() for p in META.split(piece) if p.strip()]


def _is_role(text):
    words = set(re.findall(r"[a-z]+", text.lower()))
    if not 0 < len(text) <= 16 or any(p in text for p in "，,、。") or _verb_inside(text):
        return False
    if words & EN_ROLES:
        return True
    suffix = next((x for x in ROLE_SUFFIXES if text.endswith(x)), "")
    # 「人」「者」過於寬鬆，只接受「客人」「代理人」「管理者」這類短詞。
    return bool(suffix) and (len(suffix) > 1 or len(text) <= 3)


def _verb_inside(text):
    """角色名稱中段出現動詞代表誤把動作併入，例如「逾時通知客服」。開頭的「審核者」不受影響。"""
    return any(text.find(w) > 0 for _, words, _ in VERBS for w in words)


def _modal(body):
    for pos in range(1, min(len(body) - 1, 16)):
        if any(p in body[:pos] for p in "，,、"):
            break
        for modal in MODALS:
            if not body.startswith(modal, pos):
                continue
            if body[pos - 1] in "不勿別沒未":
                continue
            if len(modal) == 1 and (
                pos < 2
                or body[pos - 1 : pos + 1] in COMMON_WORDS
                or body[pos : pos + 2] in COMMON_WORDS
                or body[: pos + 1].endswith(ROLE_SUFFIXES)
            ):
                continue
            return pos, modal
    return None, None


def _starts_with_verb(text):
    return text.startswith(MODALS) or any(text.startswith(w) for _, words, _ in VERBS for w in words)


def _subject(text, zh):
    """回傳（角色、動作、主詞對象）。主詞不是角色時視為對象，例如「報表要能篩選」。"""
    body = text
    if zh:
        for filler in FILLERS:
            if body.startswith(filler) and len(body) > len(filler) + 1:
                body = body[len(filler) :].lstrip()
                break
        pos, modal = _modal(body)
        if pos:
            prefix, action = body[:pos].strip(), body[pos + len(modal) :].strip() or body
            if _is_role(prefix):
                return prefix, action, None
            timed = prefix.endswith(TIME_ENDS) or any(ch.isdigit() for ch in prefix)
            return None, action, None if timed else prefix
        if body.startswith(DENY):
            return None, body, None
        limit = min(len(body) - 1, 8)
        roles = [
            k for k in range(1, limit + 1) if body[:k].endswith(ROLE_SUFFIXES) and _is_role(body[:k])
        ]
        k = next((k for k in roles if _starts_with_verb(body[k:].lstrip())), roles[-1] if roles else 0)
        if k:
            return body[:k], body[k:].strip() or body, None
        return None, body, None
    m = EN_MODAL.search(body)
    if m and m.start() > 0:
        prefix, action = body[: m.start()].strip(" ,"), body[m.end() :].strip() or body
        if _is_role(prefix) or (len(prefix) <= 40 and set(prefix.lower().split()) & EN_ROLES):
            return DETERMINER.sub("", prefix), action, None
        if len(prefix) <= 40:
            return None, action, DETERMINER.sub("", prefix)
    return None, body, None


def _verb(action):
    best = None
    for kind, words, _ in VERBS:
        for word in words:
            i = action.find(word)
            if i >= 0 and (best is None or (i, -len(word)) < best[:2]):
                best = (i, -len(word), kind, word)
    for kind, pattern in EN_VERBS:
        m = pattern.search(action)
        if m and (best is None or (m.start(), -len(m.group())) < best[:2]):
            best = (m.start(), -len(m.group()), kind, m.group().lower())
    return (best[2], best[3]) if best else ("generic", "")


def _object(text):
    quoted = QUOTED.search(text)
    if quoted:
        return quoted.group(1)
    best = None
    for word in OBJECTS:
        i = text.find(word)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, word)
    if best:
        return best[1]
    m = EN_OBJECTS.search(text)
    return m.group().lower() if m else None


def _first(text, words):
    hits = [(text.find(w), w) for w in words if w in text]
    return min(hits)[1] if hits else None


def _quality(text):
    low = text.lower()
    for (kind, words, _), (_, pattern) in zip(QUALITY, EN_QUALITY, strict=True):
        if any(w in text for w in words) or pattern.search(low):
            return kind
    return None


def _duration(m):
    if not m:
        return None
    return m.group(1) + m.group(2) if m.group(1) else f"{m.group(3)} {m.group(4)}"


def _clause(text, mark, zh, context, force=False):
    """逐句擷取需求要素。force=True 用於客戶答覆，一律視為功能需求。"""
    low = text.lower()
    c = {"text": text, "quote": text[:300]}
    if not force and INJECTION.search(text):
        return {**c, "kind": "injection"}
    if not force and low.startswith(("請", "麻煩", "please", "kindly")):
        return {**c, "kind": "meta"}
    actor, action, subject = _subject(text, zh)
    if not actor:
        for pattern in (FOR_ROLE, LIMIT_ROLE):
            m = pattern.search(text)
            if m and _is_role(m.group(1).strip()):
                actor = DETERMINER.sub("", m.group(1).strip())
                break
    verb, keyword = _verb(action)
    quality = _quality(text)
    hints = any(w in low for w in COMPLAINTS) or TARGET.search(text) or any(w in low for w in IMPROVE)
    if not force and quality and (hints or verb == "generic"):
        return {
            **c,
            "kind": "quality",
            "quality": quality,
            "target": bool(TARGET.search(text)),
            "complaint": any(w in low for w in COMPLAINTS),
        }
    if any(w in low for w in ("同步", "整合", "串接", "sync", "integrat")) and any(
        x.lower() in low for x in SYSTEMS
    ):
        verb, keyword = "sync", "同步" if zh else "sync"
    if any(w in low for w in DENY):
        verb = "deny"
    obj = _object(action) or (subject and _object(subject)) or subject
    if context.get("object") and (not obj or obj in context["object"]):
        obj = context["object"]
    period = EN_PERIOD.search(text)
    dimension = DIMENSION.search(text) or EN_DIMENSION.search(text)
    fmt = FORMAT.search(text)
    schedule = SCHEDULE.search(text)
    kind = "functional"
    if not force and (mark and mark in "？?" or text.endswith("嗎")):
        kind = "question"
    elif not force and verb == "generic" and any(w in low for w in VAGUE):
        kind, verb = "vague", "vague"
    return {
        **c,
        "kind": kind,
        "actor": actor,
        "action": action.rstrip("嗎呢吧") or text,
        "verb": verb,
        "keyword": keyword,
        "object": obj,
        "dimension": dimension and re.sub(r"\s+(?:and|or|with|for)$", "", dimension.group(1).strip()),
        "format": fmt and FORMATS[fmt.group(1).lower()],
        "schedule": schedule and schedule.group(),
        "period": _first(text, PERIODS) or (period and re.sub(r"'s$", "", period.group())),
        "scope": _first(low, SCOPES),
        "duration": _duration(DURATION.search(text)),
        "delegate": any(w in low for w in DELEGATE),
        "restricted": any(w in low for w in RESTRICT),
        "feature": subject or obj,
    }


FEATURES = ("functional", "vague", "question")
CONFLICTS = (
    (re.compile(r"允許|allow", re.IGNORECASE), re.compile(r"禁止|forbid|deny", re.IGNORECASE),
     "原文同時包含允許與禁止條件，請確認角色、適用範圍與例外的優先順序。",
     ("The request both allows and forbids the same action. Which roles, scope and exceptions "
     "take precedence?")),
    (re.compile(r"必填|required|mandatory", re.IGNORECASE),
     re.compile(r"可以空白|可空白|可留白|可不填|選填|optional|can be (?:blank|empty)", re.IGNORECASE),
     "原文同時要求必填與可空白，請確認哪些欄位必填以及例外情況。",
     ("The request makes fields mandatory but also allows blanks. Which fields are required, "
     "and what are the exceptions?")),
    (re.compile(r"永久保存|永久保留|keep (?:it |them )?(?:forever|permanently)|retain(?:ed)? permanently", re.IGNORECASE),
     re.compile(r"自動刪除|刪除全部|delete all|purge|automatically delete", re.IGNORECASE),
     "原文同時要求永久保存與自動刪除，請確認保存期限與適用的資料。",
     ("The request asks to keep data permanently and also to delete it. What is the retention "
     "period, and which data does each rule cover?")),
    (re.compile(r"匿名|anonymous", re.IGNORECASE),
     re.compile(r"必須登入|需要登入|須登入|must (?:log|sign) in|requires? (?:login|sign-in)", re.IGNORECASE),
     "原文同時允許匿名使用與要求登入，請確認哪些操作必須登入。",
     "The request allows anonymous use but also requires sign-in. Which actions require sign-in?"),
)  # fmt: skip
EN_BASE = {
    "approval": "approve", "approves": "approve", "reviews": "review", "deletes": "delete",
    "removes": "remove", "cancels": "cancel", "revokes": "revoke", "updates": "update",
    "edits": "edit", "changes": "change", "creates": "create", "adds": "add", "submits": "submit",
    "books": "book", "syncs": "sync", "integrates": "integrate", "assigns": "assign",
    "checks": "check", "views": "view", "exports": "export", "exported": "export",
    "downloads": "download", "imports": "import", "uploads": "upload", "receives": "receive",
    "sends": "send", "emailed": "email", "delivered": "deliver", "notified": "notify",
    "alerts": "alert", "filters": "filter", "filterable": "filter", "filtered": "filter",
    "sortable": "sort",
}  # fmt: skip
DEFAULT_VERB = {
    "approve": ("審核", "approve"), "delete": ("取消", "cancel"), "update": ("修改", "update"),
    "search": ("查詢", "search"), "check": ("核對", "check"), "view": ("查看", "view"),
}  # fmt: skip
VERB_LABELS = {
    "deliver": ("定期寄送", "scheduled delivery"), "notify": ("通知", "alerts"),
    "filter": ("篩選", "filtering"), "search": ("查詢", "search"), "export": ("匯出", "export"),
    "import": ("匯入", "import"), "approve": ("審核", "approval"), "delete": ("停用與取消", "cancellation"),
    "update": ("資料維護", "updates"), "create": ("建立", "creation"), "sync": ("系統同步", "integration"),
    "login": ("登入", "sign-in"), "assign": ("指派", "assignment"), "check": ("核對", "checks"),
    "view": ("查看", "viewing"), "deny": ("限制規則", "restrictions"), "generic": ("其他操作", "other actions"),
    "vague": ("待釐清改善", "improvements to clarify"),
}  # fmt: skip
QUALITY_LABELS = {
    "Performance": ("效能", "performance"), "Availability": ("穩定性", "availability"),
    "Usability": ("易用性", "usability"), "Security": ("安全性", "security"),
}  # fmt: skip
GOALS = {
    "deliver": ("準時取得{o}", "receive the {o} on time"), "notify": ("及時收到通知", "get timely alerts"),
    "filter": ("依{d}檢視{o}", "view the {o} by {d}"), "search": ("快速查詢{o}", "find {o} quickly"),
    "export": ("匯出{o}", "export the {o}"), "import": ("批次匯入{o}", "import {o} in bulk"),
    "approve": ("完成{o}{v}", "{v} {o}"), "delete": ("管理{o}的{v}", "{v} {o} safely"),
    "update": ("維護{o}", "keep {o} up to date"), "create": ("建立{o}", "create {o}"),
    "sync": ("維持{o}跨系統一致", "keep {o} consistent across systems"),
    "login": ("安全登入", "sign in securely"), "assign": ("指派{o}", "assign {o}"),
    "check": ("核對{o}", "check {o}"), "view": ("查看{o}", "view {o}"),
    "deny": ("落實「{rule}」", "enforce “{rule}”"), "generic": ("{act}", "{act}"),
    "vague": ("改善{feature}", "improve {feature}"),
}  # fmt: skip
METRICS = {
    "deliver": ("準時寄送率", "on-time delivery rate"), "notify": ("通知送達時間", "alert delivery time"),
    "filter": ("查詢回應時間", "query response time"), "search": ("查詢回應時間", "query response time"),
    "export": ("匯出成功率", "export success rate"), "import": ("匯入成功率", "import success rate"),
    "approve": ("審核週期", "approval cycle time"), "delete": ("處理時效", "processing time"),
    "update": ("資料正確率", "data accuracy"), "create": ("完成率", "completion rate"),
    "sync": ("同步成功率", "sync success rate"), "login": ("登入成功率", "sign-in success rate"),
    "assign": ("指派時效", "assignment time"), "check": ("差異處理時間", "time to resolve differences"),
    "view": ("使用率", "usage"), "deny": ("違規阻擋率", "blocked violation rate"), "generic": ("使用率", "usage"),
    "vague": ("改善前後的完成時間", "task time before and after the change"),
    "Performance": ("載入時間", "load time"), "Availability": ("可用率", "availability"),
    "Usability": ("任務完成時間", "task completion time"), "Security": ("安全事件數", "security incidents"),
}  # fmt: skip
BENEFITS = {
    "deliver": ("不必手動整理即可掌握最新的{o}", "I can act on current {o} without manual work"),
    "notify": ("及時處理需要注意的狀況", "I can react quickly when attention is needed"),
    "filter": ("快速聚焦需要的資料", "I can focus on the data I need"),
    "search": ("快速找到需要的資訊", "I can find what I need quickly"),
    "export": ("在其他工具延伸分析{o}", "I can analyse the {o} in other tools"),
    "import": ("減少逐筆輸入", "I avoid entering records one by one"),
    "approve": ("確保{o}經過適當核准", "every {o} is properly approved"),
    "delete": ("及時停止不再需要的{o}", "unneeded {o} stop promptly"),
    "update": ("保持{o}正確", "the {o} stays accurate"),
    "create": ("完成申請並追蹤進度", "I can submit and track requests"),
    "sync": ("避免跨系統資料不一致", "systems stay consistent"),
    "login": ("安全地使用系統", "I can use the system securely"),
    "assign": ("讓工作有明確負責人", "every item has a clear owner"),
    "check": ("及早發現差異", "differences are caught early"),
    "view": ("掌握{o}的最新狀態", "I can see the current {o}"),
    "deny": ("避免違反規則的操作", "rule violations are prevented"),
    "generic": ("完成相關業務流程", "I can complete the related work"),
    "vague": ("{feature}更符合實際需要", "{feature} works the way people need"),
}  # fmt: skip
COMPLAINT_NFR = {
    "Performance": ("使用者反映速度變慢，需訂定可量測的載入與回應時間目標並找出瓶頸",
                    "Users report slowness; set measurable load and response-time targets and find the bottleneck"),
    "Availability": ("使用者反映服務中斷，需訂定可用性與復原目標並排除根因",
                     "Users report outages; set availability and recovery targets and fix the root cause"),
    "Usability": ("使用者反映操作困難，需找出主要卡關步驟並定義改善指標",
                  "Users report usability problems; identify the main pain points and define success measures"),
    "Security": ("使用者反映安全疑慮，需調查事件並補上防護與稽核",
                 "Users report a security concern; investigate it and add controls and auditing"),
}  # fmt: skip
REQUEST_NFR = {
    "Performance": ("需要提升速度，目標值與量測方式待確認", "Faster response requested; target and measurement to be confirmed"),
    "Availability": ("需要提升穩定性，可用性目標待確認", "Better stability requested; availability target to be confirmed"),
    "Usability": ("需要更容易使用，改善範圍與衡量方式待確認", "Easier use requested; scope and success measures to be confirmed"),
    "Security": ("需要加強安全性，防護範圍待確認", "Stronger security requested; scope of controls to be confirmed"),
}  # fmt: skip
# 非功能需求只在原文提到相關情境時列出。中文直接比對，英文以單字邊界比對，
# 避免 deadline、address the issue、the system stores 這類字面誤判。
NFR_SIGNALS = {
    "Performance": (r"秒|即時|快速|載入|回應時間|等待|尖峰|效能|延遲|卡頓"
                    r"|\b(?:seconds?|real-?time|fast(?:er)?|load(?:ing)? times?|response times?|latency|peak|performance)\b"),
    "Security": (r"權限|授權|角色|帳號|密碼|登入|稽核|停權|管理員|存取|禁止|不得|不允許|僅限|只有[^，。,.]{0,10}(?:可以|才能|能)"
                 r"|\b(?:permissions?|roles?|user accounts?|passwords?|log ?ins?|sign ?ins?|audit\w*|admin\w*|access"
                 r"|authori[sz]\w*|must not|not allowed|prohibited|forbidden|only (?:\w+ ){0,3}(?:can|may|are allowed to))\b"),
    "schedule": (r"排程|定期|自動寄|自動收|每週|每周|每天|每日|每月"
                 r"|\b(?:schedul\w*|daily|weekly|monthly|nightly|every (?:day|week|month|morning|evening|night"
                 r"|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b"),
    "integration": r"同步|整合|串接|\b(?:sync\w*|integrat\w*|crm|erp|sap|salesforce|api|webhooks?|slack)\b",
    "notify": r"通知|推播|提醒|簡訊|告警|\b(?:notif\w*|alerts?|reminders?|push messages?|sms)\b",
    "Scalability": (r"大量|批次|筆數|資料量|分店|分公司|門市|據點|上千|上萬|數千|數萬|千筆|萬筆|百萬|併發|擴充|擴展"
                    r"|同時(?:上線|使用|登入|在線|操作)"
                    r"|\b(?:volumes?|bulk|batch(?:es)?|thousands?|millions?|concurren\w*|simultaneous\w*"
                    r"|scal(?:e|ing|able|ability)|branches|branch offices?"
                    r"|(?:by|per|each|every|all|across|multiple|many|\d+) (?:stores?|branch(?:es)?|locations?|sites?))\b"),
    "Privacy": (r"個資|個人資料|客戶資料|會員資料|客戶名單|聯絡人|電話號碼|手機號碼|聯絡電話|地址|身分證|薪資|姓名|生日|遮蔽|隱私"
                r"|\b(?:personal (?:data|information|details)|customer (?:data|records?|information|details|names?)"
                r"|contact (?:details|information|lists?)|phone numbers?|(?:home|mailing|postal|street|shipping|billing) address(?:es)?"
                r"|salar(?:y|ies)|privacy|pii|gdpr|mask(?:ed|ing)?)\b"),
    "Accessibility": (r"畫面|頁面|使用者介面|操作介面|按鈕|表單|手機(?!號碼)|平板|網頁|語言|語系|翻譯|日文|英文|繁中|多語|鍵盤|無障礙"
                      r"|\b(?:screens?|pages?|ui|user interface|buttons?|forms?(?! of)|mobile(?! numbers?)|tablets?"
                      r"|web ?(?:pages?|sites?|app)|website|languages?|translat\w*|japanese|keyboard|accessib\w*)\b"),
}  # fmt: skip
NFR_SIGNAL = {kind: re.compile(pattern, re.IGNORECASE) for kind, pattern in NFR_SIGNALS.items()}
NFR_TEXT = {
    "Performance": ("{o}的載入與回應時間需訂定可量測目標（例如 95% 在 3 秒內）",
                    "Set a measurable load and response-time target for the {o} (for example 95% within 3 seconds)"),
    "identity": ("帳號停用或權限變更須立即生效，既有工作階段一併失效並保留稽核紀錄",
                 "Account deactivation and permission changes take effect immediately, revoke existing sessions and are audited"),
    "Security": ("{who}只能存取授權範圍內的{o}，越權請求一律拒絕並保留稽核紀錄",
                 "{who} can only reach the {o} within their authorised scope; other requests are denied and audited"),
    "scoped": ("{a}只能存取{scope}的{o}，越權請求一律拒絕並保留稽核紀錄",
               "{a} can only reach the {o} within their permitted scope; other requests are denied and audited"),
    "schedule": ("排程執行失敗時自動重試並告警，同一期間的{o}只{done}一次",
                 "Failed scheduled runs retry automatically and raise an alert; each period's {o} is {done} exactly once"),
    "integration": ("同步中斷時保留待處理紀錄並告警，恢復後自動補送且不重複寫入",
                    "If a sync fails, pending changes are kept and alerted, then replayed once without duplicates"),
    "notify": ("通知失敗時依規則重送並記錄結果，不遺漏也不重複通知",
               "Failed notifications are retried and logged, without losing or duplicating alerts"),
    "Scalability": ("{unit}增加時，{o}的處理時間仍維持在約定目標內",
                    "Processing time for the {o} stays within the agreed target as {unit} grow"),
    "export": ("{v}的{o}若含個資須遮蔽或移除相關欄位，並訂定檔案保存期限",
               "{done} {o} files mask or drop personal data and follow a retention period"),
    "Privacy": ("{terms}等個資只開放授權角色查看，並訂定保存期限與存取紀錄",
                "Personal data such as {terms} is visible only to authorised roles, with retention limits and access logs"),
    "masking": ("個資只開放授權角色查看，畫面與匯出須遮蔽敏感欄位，並訂定保存期限與存取紀錄",
                "Personal data is visible only to authorised roles, masked on screens and exports, with retention limits and access logs"),
    "i18n": ("各語系畫面須完整顯示文字，並支援鍵盤操作與螢幕閱讀器",
             "Every language version shows complete text and supports keyboard and screen-reader use"),
    "Accessibility": ("相關畫面須支援鍵盤操作、螢幕閱讀器與行動裝置版面",
                      "The affected screens support keyboard and screen-reader use and mobile layouts"),
    "fallback": ("只有授權角色可以{v}{o}，所有異動保留稽核紀錄",
                 "Only authorised roles can {v} the {o}, and every change is audited"),
    "vague": ("{feature}的改善成果需以完成時間或錯誤率衡量",
              "Measure the improvement to {feature} by task time or error rate"),
}  # fmt: skip
# 規模單位：（比對字, 中文, 英文）。
SCALE_UNITS = (
    ("門市", "門市數與資料量", "stores and data volume"),
    ("分店", "分店數與資料量", "branches and data volume"),
    ("分公司", "分公司數與資料量", "branches and data volume"),
    ("據點", "據點數與資料量", "sites and data volume"),
    ("store", "門市數與資料量", "stores and data volume"),
    ("branch", "分店數與資料量", "branches and data volume"),
    ("同時", "同時使用人數", "concurrent users"),
    ("筆", "資料筆數", "record volumes"),
    ("thousand", "資料筆數", "record volumes"),
    ("million", "資料筆數", "record volumes"),
    ("批次", "批次資料量", "batch sizes"),
    ("batch", "批次資料量", "batch sizes"),
    ("concurren", "同時使用人數", "concurrent users"),
    ("simultaneous", "同時使用人數", "concurrent users"),
)
# 個資提示詞本身（遮蔽、隱私）不是資料項目，列舉時略過。
PRIVACY_TERMS = re.compile(
    (
        r"個人資料|客戶資料|會員資料|客戶名單|聯絡人|電話號碼|手機號碼|聯絡電話|地址|身分證字號|身分證|薪資|姓名|生日"
        r"|\b(?:personal (?:data|information|details)|customer (?:data|records?|information|details|names?)"
        r"|contact (?:details|information|lists?)|phone numbers?|(?:home|mailing|postal|street|shipping|billing) address(?:es)?"
        r"|salar(?:y|ies))\b"
    ),
    re.IGNORECASE,
)  # fmt: skip
NFR_TOPICS = {
    "Performance": ("Performance", "Performance"), "Availability": ("Availability", "Availability"),
    "Usability": ("Usability", "Usability"), "privacy": ("Privacy", "Privacy"),
    "deadline": ("Constraint · 交付期限", "Constraint · Deadline"),
    "delivery": ("Constraint · 交付時程", "Constraint · Delivery date"),
    "reference": ("Constraint · 參考資料", "Constraint · Reference material"),
}  # fmt: skip
CLARIFIED = {
    "access": ("存取規則", "Access rule"), "scope": ("資料範圍", "Data scope"),
    "actor": ("使用角色", "Users"), "conflict": ("規則優先順序", "Rule precedence"),
    "undecided": ("決議", "Decision"), "vague": ("改善目標", "Improvement goal"),
    "open": ("確認結果", "Confirmed answer"), "schedule": ("排程規則", "Schedule"),
    "notify": ("送達方式", "Delivery channel"), "report": ("報表內容", "Report content"),
    "filter": ("篩選條件", "Filters"), "export": ("匯出規格", "Export format"),
    "integration": ("整合規則", "Integration rule"), "identity": ("身分規則", "Identity rule"),
    "payment": ("金流規則", "Payment rule"), "i18n": ("語系範圍", "Languages"),
    "exception": ("例外處理", "Exception handling"), "general": ("補充說明", "Clarification"),
}  # fmt: skip
IMPACTS = (
    ("Frontend", (("filter", "篩選條件與結果呈現", "filter controls and results"),
                  ("export", "匯出操作與下載提示", "export actions and download feedback"),
                  ("deliver", "收件與排程設定畫面", "recipient and schedule settings"),
                  ("approve", "審核清單與狀態呈現", "approval queue and status"),
                  ("create", "表單與送出狀態", "forms and submission status"),
                  ("view", "查詢與檢視畫面", "lookup and detail screens")),
     ("操作與錯誤呈現", "interactions and error states")),
    ("Backend", (("deliver", "排程工作與報表產生", "scheduled jobs and report generation"),
                 ("sync", "同步工作與重試", "sync jobs and retries"),
                 ("approve", "審核流程與狀態轉換", "approval workflow and state changes"),
                 ("notify", "通知觸發規則", "alert rules"),
                 ("deny", "限制規則判斷", "rule enforcement")),
     ("業務規則", "business rules")),
    ("Database", (("report", "{o}彙總查詢與索引", "{o} aggregation queries and indexes"),),
     ("資料保存與稽核紀錄", "data storage and audit records")),
    ("API", (("filter", "查詢與匯出參數驗證", "query and export parameter validation"),
             ("export", "查詢與匯出參數驗證", "query and export parameter validation"),
             ("integration", "整合介面與錯誤處理", "integration endpoints and error handling")),
     ("輸入驗證", "input validation")),
    ("Authentication", (("identity", "公司身分登入與工作階段", "company sign-in and sessions"),),
     ("登入狀態", "sign-in state")),
    ("Authorization", (("access", "依角色限制資料範圍", "role-based data scope"),),
     ("權限範圍", "permission scope")),
    ("Third-party Integration", (("integration", "{systems}整合", "{systems} integration"),
                                 ("notify", "Email 或通知服務", "email or notification service"),
                                 ("export", "Excel／CSV 檔案相容性", "Excel/CSV file compatibility")),
     ("外部依賴", "external dependencies")),
)  # fmt: skip
UNITS = (
    ("門市", "store", "僅限所轄門市", "only the stores they manage"),
    ("部門", "department", "僅限自己部門", "only their own department"),
    ("分公司", "branch", "僅限所屬分公司", "only their own branch"),
    ("區", "region", "僅限所轄區域", "only their own region"),
    ("客戶", "customer", "僅限自己負責的客戶", "only the customers they own"),
)  # fmt: skip


SPACING = re.compile(r"(?<=[\u4e00-\u9fff])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9])(?=[\u4e00-\u9fff])")


def _spaced(text):
    """中文與英數字之間補半形空格，只用於系統產生的文字，不改動引文。"""
    return SPACING.sub(" ", text)


def clip(text, size=MAX_TEXT - 10):
    """截短系統產生的文字並以省略號結尾；不可用於引文。"""
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def _singular(name):
    return name[:-1] if len(name) > 3 and name.endswith("s") and not name.endswith("ss") else name


def _slots(c, zh, defaults):
    kind = c.get("verb") or "generic"
    keyword = c.get("keyword") or ""
    keyword = keyword if zh else EN_BASE.get(keyword, keyword)
    duration = c.get("duration")
    due = ""
    if duration:
        number, _, unit = duration.partition(" ")
        due = f"{duration}的" if zh else f"{number}-{_singular(unit)} " if unit else f"{duration} "
    obj = c.get("object") or defaults["object"]
    return {
        "a": c.get("actor") or defaults["actor"],
        "o": obj if zh else _singular(obj),
        "feature": (c.get("feature") or obj) if zh else "the " + (c.get("feature") or "feature"),
        "act": clip(c.get("action") or c["text"], 30 if zh else 60),
        "v": keyword or DEFAULT_VERB.get(kind, ("處理", "process"))[0 if zh else 1],
        "d": c.get("dimension") or ("篩選條件" if zh else "the chosen criteria"),
        "f": c.get("format") or ("檔案" if zh else "the agreed format"),
        "s": c.get("schedule") or ("約定時間" if zh else "at the agreed time"),
        "p": c["period"] + "的" if zh and c.get("period") else "",
        "dur": duration or "",
        "due": due,
        "rule": clip(c["text"], 40 if zh else 80),
        "scope": c.get("scope") or ("授權範圍" if zh else "their authorised"),
    }


def _criterion(c, category, zh, defaults):
    pair = TEMPLATES.get(c.get("verb") or "generic", TEMPLATES["generic"])[category]
    if category == "permission" and c.get("scope"):
        pair = SCOPED
    if category == "boundary" and c.get("delegate") and c.get("duration"):
        pair = DELEGATED
    text = (pair[0] if zh else pair[1]).format(**_slots(c, zh, defaults))
    return _spaced(text) if zh else text


def _relevant_nfr(zh, clauses, features, topics, covered, defaults, actors, fallback):
    """只列出原文提到的非功能需求，回傳（類別、內容、引文）。fallback=True 時至少補上一項。"""
    clauses = [c for c in clauses if c["kind"] != "injection"]
    lead = next((c for c in features if c["verb"] != "generic"), features[0] if features else None)
    lead = lead or {"verb": "generic", "text": "", "quote": None}
    chosen = []

    def hit(signal, pool=clauses):
        return next((c for c in pool if NFR_SIGNAL[signal].search(c["text"])), None)

    def add(kind, variant, c, **extra):
        c = c or lead
        slots = _slots(
            c if c.get("object") or not lead.get("object") else {**c, "object": lead["object"]},
            zh,
            defaults,
        )
        text = NFR_TEXT[variant][0 if zh else 1].format(**slots, **extra)
        chosen.append((kind, _spaced(text) if zh else text[:1].upper() + text[1:], c["quote"]))

    if "Performance" not in covered and (c := hit("Performance")):
        add("Performance", "Performance", c)
    if "Security" not in covered:
        scoped = next((c for c in features if c.get("scope") and c.get("actor")), None)
        managed = next(
            (c for c in features if any(m in (c.get("actor") or "").lower() for m in MANAGERS)), None
        )
        c = hit("Security") or scoped or managed
        if scoped:
            add("Security", "scoped", scoped)
        elif c or "identity" in topics:
            who = ("與" if zh else " and ").join(actors[:2]) or ("使用者" if zh else "users")
            add("Security", "identity" if "identity" in topics else "Security", c, who=who)
    if "Availability" not in covered:
        options = (
            (
                "schedule",
                next((c for c in features if c.get("schedule")), None) or hit("schedule", features),
            ),
            (
                "integration",
                next((c for c in features if c["verb"] == "sync"), None) or hit("integration"),
            ),
            (
                "notify",
                next((c for c in features if c["verb"] in ("deliver", "notify")), None) or hit("notify"),
            ),
        )
        variant, c = next(((v, c) for v, c in options if c), (None, None))
        if c:
            sent = c.get("verb") in ("deliver", "notify")
            add(
                "Availability",
                variant,
                c,
                done=("送出" if sent else "處理") if zh else ("sent" if sent else "processed"),
            )
    if "Scalability" not in covered and (c := hit("Scalability")):
        low = c["text"].lower()
        unit = next(
            (u for u in SCALE_UNITS if u[0] in low), (None, "資料量與使用人數", "data volume and users")
        )
        add("Scalability", "Scalability", c, unit=unit[1] if zh else unit[2])
    if "privacy" not in covered:
        exported = next((c for c in features if c["verb"] == "export"), None)
        c = hit("Privacy")
        terms = list(dict.fromkeys(m.lower() for m in PRIVACY_TERMS.findall(c["text"]))) if c else []
        if exported:
            v = _slots(exported, zh, defaults)["v"]
            add(
                "Privacy",
                "export",
                exported,
                done=v[:1].upper() + v[1:] + ("d" if v.endswith("e") else "ed"),
            )
        elif terms:
            joined = "、".join(terms[:3]) if zh else " and ".join(terms[:2])
            add("Privacy", "Privacy", c, terms=joined)
        elif c:
            add("Privacy", "masking", c)
    stated = [c for c in clauses if c["kind"] != "quality"]
    if "Accessibility" not in covered and (c := hit("Accessibility", stated)):
        languages = next(
            (x for x in stated if any(w in x["text"].lower() for w in TOPIC_WORDS["i18n"])), None
        )
        add("Accessibility", "i18n" if languages else "Accessibility", languages or c)
    if not chosen and fallback:
        verb = lead["verb"]
        if verb in ("view", "search", "filter", "check"):
            add("Performance", "Performance", lead)
        elif verb == "import":
            add("Scalability", "Scalability", lead, unit="資料量" if zh else "data volumes")
        elif verb in ("deliver", "notify"):
            add("Availability", "notify", lead)
        elif verb == "vague":
            add("Usability", "vague", lead)
        else:
            add("Security", "fallback", lead)
    return chosen


def analyze(inputs):
    """以固定規則分析非參考需求，回傳 ai.Result 的欄位。相同輸入一定得到相同結果。"""
    original = inputs["original"]
    zh = bool(CJK.search(original))

    def t(chinese, english):
        return chinese if zh else english

    answers = {k: v.strip() for k, v in inputs.get("answers", {}).items() if v.strip()}
    resolved = set(inputs.get("resolved_ids", []))
    low = original.lower()
    ref = original[:160]

    def item(code, text, kind="proposed", quote=ref, **extra):
        return dict(
            id=code,
            content=clip(text),
            source_reference=quote,
            classification=kind,
            review_status="pending",
            **extra,
        )

    context, clauses, seen = {}, [], set()
    for text, mark in _sentences(original):
        if text not in seen and len(clauses) < 40:
            seen.add(text)
            c = _clause(text, mark, zh, context)
            if c["kind"] in FEATURES:
                context.update({k: c[k] for k in ("actor", "object") if c.get(k)})
            clauses.append(c)
    features = [c for c in clauses if c["kind"] in FEATURES][:20]
    quality = [c for c in clauses if c["kind"] == "quality"][:6]
    actors = list(dict.fromkeys(c["actor"] for c in features if c.get("actor")))
    defaults = {
        "actor": actors[0] if actors else t("使用者", "users"),
        "object": next((c["object"] for c in features if c.get("object")), None) or t("資料", "records"),
    }
    verbs = [c["verb"] for c in features]
    topics = {key for key, words in TOPIC_WORDS.items() if any(w.lower() in low for w in words)}
    topics |= {c["quality"] for c in quality}
    topics |= {"filter"} if "filter" in verbs or any(c.get("dimension") for c in features) else set()
    topics |= {"export"} if "export" in verbs else set()
    topics |= {"notify"} if {"deliver", "notify"} & set(verbs) else set()
    topics |= {"schedule"} if any(c.get("schedule") for c in features) else set()
    topics |= {"integration"} if "sync" in verbs else set()
    topics |= {"identity"} if "login" in verbs else set()
    managers = [a for a in actors if any(m in a.lower() for m in MANAGERS)]
    restricted = any(c.get("restricted") or c.get("scope") for c in features)
    delegated = any(w in low for w in DELEGATE)
    access_words = any(w in low for w in ("權限", "授權", "permission", "access"))
    open_access = bool(managers and not (restricted and delegated)) or (access_words and not restricted)
    if open_access or restricted:
        topics.add("access")

    def quote_of(*keys):
        return next((c["quote"] for c in features if any(c.get(k) for k in keys)), None) or ref

    candidates = []

    def ask(priority, chinese, english, topic, quote=ref):
        text = _spaced(chinese) if zh else english
        candidates.append({"priority": priority, "text": text, "topic": topic, "quote": quote})

    for allow, deny, zh_q, en_q in CONFLICTS:
        if allow.search(original) and deny.search(original):
            ask("Blocking", zh_q, en_q, "conflict")
    for c in clauses:
        m = UNDECIDED.search(c["text"]) or UNDECIDED_BEFORE.search(c["text"])
        m = m or EN_UNDECIDED.search(c["text"])
        if m and sum(q["topic"] == "undecided" for q in candidates) < 2:
            name = m.group(1).strip()
            ask(
                "Blocking",
                f"「{name}」尚未決定，請提供確定的{name}以及由誰決定。",
                f"{name[:1].upper() + name[1:]} is not decided yet. What is the agreed {name}, "
                "and who decides it?",
                "undecided",
                c["quote"],
            )
    if not features:
        ask(
            "Blocking",
            "需要改善的是哪個功能或畫面？請說明目前的問題、受影響的使用者與成功條件。",
            (
                "Which feature or screen needs to change? Please describe the current problem, "
                "who is affected and how success will be measured."
            ),
            "vague",
        )
    elif not actors:
        ask(
            "Blocking",
            "誰會使用此功能？請說明角色、適用範圍與成功條件。",
            "Who will use this feature? Please describe the roles, scope and success criteria.",
            "actor",
            features[0]["quote"],
        )
    for c in [c for c in features if c["kind"] == "vague"][:2]:
        ask(
            "Blocking",
            f"「{clip(c['text'], 40)}」具體要改善哪些操作或結果？請說明目前的問題與驗收標準。",
            f"What exactly should change for “{clip(c['text'], 60)}”? Please describe the current "
            "problem and how success will be measured.",
            "vague",
            c["quote"],
        )
    if open_access:
        unit = next((u for u in UNITS if u[0] in original or u[1] in low), None)
        unit = unit or ("單位", "team", "僅限所屬單位", "only their own team")
        who = "與".join(actors[:2]) if zh else " and ".join(actors[:2])
        ask(
            "Blocking",
            f"{who or '各角色'}可存取的資料範圍為何（例如{unit[2]}）？代理人或跨{unit[0]}存取是否允許？若允許，期限多久？",
            f"Which data may {who or 'each role'} access (for example {unit[3]})? Are delegates or "
            f"cross-{unit[1]} access allowed, and for how long?",
            "access",
            quote_of("actor"),
        )
    for c in [c for c in clauses if c["kind"] == "meta"][:2]:
        if any(w in c["text"].lower() for w in ("範圍", "scope")):
            ask(
                "Blocking",
                "需要處理的資料範圍為何（例如分公司、期間與資料類型）？由誰確認？",
                (
                    "Which data is in scope (for example branch, period and record types), and who "
                    "confirms it?"
                ),
                "scope",
                c["quote"],
            )
        else:
            ask("Important", f"請確認：{clip(c['text'], 60)}", f"Please confirm: {clip(c['text'], 80)}",
                "general", c["quote"])  # fmt: skip
    for c in [c for c in features if c["kind"] == "question"][:2]:
        ask(
            "Blocking",
            f"請確認：{clip(c['text'], 60)}？若允許，適用哪些角色與範圍？",
            f"Please confirm: {clip(c['text'], 80)}? If yes, which roles and scope does it cover?",
            "open",
            c["quote"],
        )
    period = next((c["period"] for c in features if c.get("period")), None)
    dimension = next((c["dimension"] for c in features if c.get("dimension")), None)
    fmt = next((c["format"] for c in features if c.get("format")), None)
    report = next(
        (
            c["object"]
            for c in features
            if c.get("object") and re.search("報|report|dashboard|儀表板", c["object"], re.IGNORECASE)
        ),
        None,
    ) or t("報表", "report")
    if "schedule" in topics:
        ask(
            "Important",
            "排程的確切時間與時區為何（例如每週一 08:00 台北時間）？遇到假日或資料尚未完成時如何處理？",
            (
                "What exact time and time zone should the schedule use (for example Mondays 08:00 local "
                "time)? What happens on holidays or when the data is late?"
            ),
            "schedule",
            quote_of("schedule"),
        )
    if "notify" in topics:
        ask(
            "Important",
            "以何種方式送達（Email 附件、下載連結或站內通知）？收件人名單由誰維護？",
            (
                "How should it be delivered (email attachment, download link or in-app notification), "
                "and who maintains the recipient list?"
            ),
            "notify",
            next((c["quote"] for c in features if c["verb"] in ("deliver", "notify")), ref),
        )
    if "report" in topics:
        ask(
            "Important",
            f"{report}需包含哪些欄位、彙總層級與排序？"
            + (f"「{period}」如何定義（例如週一至週日或最近七天）？資料截止時間為何？" if period else ""),
            f"Which fields, aggregation levels and sort order should the {report} include?"
            + (f" How is “{period}” defined (calendar week or the last 7 days), and when is the data "
               "cut off?" if period else ""),
            "report",
            quote_of("period", "object"),
        )  # fmt: skip
    if "filter" in topics:
        ask(
            "Important",
            f"除了{dimension or '目前的條件'}以外，還需要哪些篩選條件？是否可多選，預設值為何？",
            f"Besides {dimension or 'the current criteria'}, which other filters are needed? Can "
            "several values be selected, and what is the default?",
            "filter",
            quote_of("dimension"),
        )
    if "export" in topics:
        ask(
            "Important",
            f"匯出{fmt or '檔案'}需包含哪些欄位與格式？是否保留目前的篩選條件？筆數上限為何？",
            f"Which columns and formatting should the {fmt or 'export'} file include? Should it keep "
            "the current filters, and what is the row limit?",
            "export",
            next((c["quote"] for c in features if c["verb"] == "export"), ref),
        )
    for c in {c["quality"]: c for c in reversed(quality)}.values():
        kind = c["quality"]
        if c["target"]:
            ask(
                "Important",
                f"「{clip(c['text'], 40)}」需在多少資料量與同時使用人數下達成？如何量測？",
                f"Under what data volume and concurrency must “{clip(c['text'], 60)}” hold, and how "
                "is it measured?",
                kind,
                c["quote"],
            )
        elif kind == "Performance":
            ask(
                "Important",
                "可接受的載入或回應時間目標為何（例如 95% 的請求在 3 秒內）？在多少資料量與使用人數下量測？",
                (
                    "What load or response time is acceptable (for example 95% of requests within 3 "
                    "seconds), and at what data volume and number of users?"
                ),
                kind,
                c["quote"],
            )
        elif kind == "Availability":
            ask(
                "Important",
                "可接受的中斷時間與復原目標為何？發生異常時由誰接獲通知？",
                (
                    "How much downtime is acceptable, what is the recovery target, and who is alerted "
                    "when it fails?"
                ),
                kind,
                c["quote"],
            )
        else:
            ask(
                "Important",
                "目前哪些操作最困擾使用者？改善後如何衡量（例如完成時間或錯誤率）？",
                (
                    "Which tasks frustrate users most today, and how will the improvement be measured "
                    "(for example task time or error rate)?"
                ),
                kind,
                c["quote"],
            )
    for topic, zh_q, en_q in (
        ("integration", "需與哪些系統整合？同步方向、頻率、欄位對應與失敗重試方式為何？",
         ("Which systems are involved? What are the sync direction, frequency, field mapping and "
         "retry rules?")),
        ("identity", "身分來源與登入方式為何（公司 SSO 或帳號密碼）？停用帳號需在多久內生效？",
         ("What is the identity source and sign-in method (company SSO or local accounts), and how "
         "quickly must deactivation take effect?")),
        ("privacy", "哪些欄位屬於個資，需要遮蔽、加密或限制保存期限？",
         ("Which fields contain personal data that must be masked, encrypted or kept for a limited "
         "time?")),
        ("payment", "金額、幣別與稅額如何計算？重試時如何避免重複收費？",
         ("How are amounts, currencies and taxes calculated, and how are duplicate charges "
         "prevented on retry?")),
        ("i18n", "需要支援哪些語言與畫面？譯文由誰提供，缺少翻譯時顯示哪個語言？",
         ("Which languages and screens are in scope, who provides translations, and what is shown "
         "when a translation is missing?")),
    ):  # fmt: skip
        if topic in topics:
            ask("Important", zh_q, en_q, topic)
    if "deadline" in topics:
        ask(
            "Important",
            "期限是否為硬性日期？若範圍與期限衝突，以何者優先？",
            "Is the date a hard deadline? If scope and date conflict, which takes priority?",
            "deadline",
        )
    elif not inputs.get("delivery"):
        ask(
            "Important",
            "預計交付日期與驗收時程為何？",
            "What are the target delivery date and acceptance timeline?",
            "delivery",
        )
    if sum(q["priority"] == "Important" for q in candidates) < 2:
        ask(
            "Important",
            "操作失敗或資料異常時，應通知誰、如何處理？",
            (
                "When an operation fails or data is wrong, who should be notified and how should it be "
                "handled?"
            ),
            "exception",
        )
    ask(
        "Optional",
        "是否有既有畫面、報表範本或參考系統可對照？",
        "Are there existing screens, templates or reference systems to compare with?",
        "reference",
    )
    candidates = candidates[:8]
    questions, missing = [], []
    for i, q in enumerate(candidates, 1):
        if q["text"] in answers or f"Q-{i}" in resolved:
            continue
        questions.append(
            item(f"Q-{i}", q["text"], "unknown", q["quote"], priority=q["priority"], answer="")
        )
        gap = q["text"].rstrip("？?") + t("（待確認）", " (to be confirmed)")
        missing.append(item(f"M-{i}", gap, "unknown", q["quote"]))
    topic_of = {q["text"]: q["topic"] for q in candidates}
    clarified = [(topic_of.get(key, "general"), value) for key, value in answers.items()][:30]

    functional, specs = [], []
    for c in features:
        kind = "explicit" if c["kind"] == "functional" else "unknown"
        functional.append(item(f"FR-{len(functional) + 1:03}", clip(c["text"], 1000), kind, c["quote"]))
        specs.append(c)
    for topic, value in clarified:
        if topic not in NFR_TOPICS:
            label = CLARIFIED.get(topic, CLARIFIED["general"])
            text = f"{label[0]}：{value}" if zh else f"{label[1]}: {value}"
            quote = value[:MAX_TEXT]
            functional.append(item(f"FR-{len(functional) + 1:03}", text, "explicit", quote))
            specs.append({**_clause(value, "", zh, context, force=True), "quote": quote})
    if not functional:
        functional.append(
            item("FR-001", t("待確認實際功能", "Functional scope to be confirmed"), "unknown")
        )
        specs.append(
            {"text": ref, "quote": ref, "action": t("完成需求所述的操作", "complete the requested task")}
        )
    criteria = []
    for f, c in zip(functional, specs, strict=True):
        for category in CATEGORIES:
            text = _criterion(c, category, zh, defaults)
            criteria.append(
                item(
                    f"AC-{len(criteria) + 1:03}",
                    text,
                    quote=f["source_reference"],
                    fr_id=f["id"],
                    category=category,
                )
            )

    nonfunctional, covered = [], set()
    for c in quality:
        kind = c["quality"]
        if kind in covered:
            continue
        covered.add(kind)
        if c["target"]:
            text, cls = f"{kind} · {clip(c['text'], 1000)}", "explicit"
        else:
            table = COMPLAINT_NFR if c["complaint"] else REQUEST_NFR
            text, cls = f"{kind} · " + t(*table[kind]), "inferred"
        nonfunctional.append(item(f"NFR-{len(nonfunctional) + 1}", text, cls, c["quote"]))
    for topic, value in clarified:
        if topic in NFR_TOPICS:
            label = NFR_TOPICS[topic]
            text = f"{label[0]}：{value}" if zh else f"{label[1]}: {value}"
            nonfunctional.append(
                item(f"NFR-{len(nonfunctional) + 1}", text, "explicit", value[:MAX_TEXT])
            )
    covered |= {topic for topic, _ in clarified if topic in NFR_TOPICS}
    relevant = _relevant_nfr(zh, clauses, features, topics, covered, defaults, actors, not nonfunctional)
    for kind, text, quote in relevant[: 30 - len(nonfunctional)]:
        nonfunctional.append(
            item(f"NFR-{len(nonfunctional) + 1}", f"{kind} · {text}", "proposed", quote or ref)
        )

    systems = "、".join(x for x in SYSTEMS if x.lower() in low) or t("外部系統", "external system")
    keys = set(verbs) | topics
    impact = []
    for dimension_name, options, fallback in IMPACTS:
        hit = next((o for o in options if o[0] in keys), None)
        text = (t(hit[1], hit[2]) if hit else t(*fallback)).format(o=defaults["object"], systems=systems)
        impact.append(
            item(
                f"IMP-{len(impact) + 1}",
                t("可能影響 ", "May affect ") + f"{dimension_name} · {text}",
                "inferred",
            )
        )

    risks = []

    def risk(chinese, english, probability, effect, level, owner, mit_zh, mit_en, quote=ref):
        if len(risks) < 4:
            risks.append(
                item(
                    f"RISK-{len(risks) + 1}",
                    t(chinese, english),
                    "inferred",
                    quote,
                    probability=probability,
                    impact=effect,
                    level=level,
                    owner=owner,
                    mitigation=t(mit_zh, mit_en),
                )
            )

    who = "與".join(actors[:2]) if zh else " and ".join(actors[:2])
    if any(q["topic"] == "conflict" for q in candidates):
        risk("需求互相矛盾，未釐清前開發可能做出錯誤行為", "Conflicting rules may lead to the wrong behaviour being built",
             "High", "High", "High", "PM", "先與客戶確認規則優先順序，再更新驗收條件",
             "Confirm rule precedence with the customer before updating the acceptance criteria")  # fmt: skip
    if "access" in topics:
        risk(f"權限範圍未完整定義，{who or '使用者'}可能看到或匯出不該存取的資料",
             f"Access scope is not fully defined, so {who or 'users'} might see or export data they should not",
             "Medium", "High", "High", "PM", "上線前確認角色與資料範圍，並以跨範圍帳號測試拒絕存取",
             "Confirm roles and data scope before release and test denial with out-of-scope accounts",
             quote_of("actor"))  # fmt: skip
    for c in quality:
        if c["quality"] == "Performance":
            risk("既有效能問題可能因新增功能而惡化，影響每天使用的流程",
                 "Existing performance problems may get worse as new features add load",
                 "High", "Medium", "High", "Tech Lead", "先建立效能基準與目標，最佳化查詢並在尖峰外執行排程",
                 "Baseline performance, agree targets, optimise queries and run jobs off-peak",
                 c["quote"])  # fmt: skip
            break
        if c["quality"] == "Availability":
            risk("服務中斷可能持續影響使用者並造成資料不一致",
                 "Outages may keep affecting users and leave data inconsistent",
                 "Medium", "High", "High", "Tech Lead", "找出根因、設定監控告警並演練復原",
                 "Find the root cause, add monitoring and alerts, and rehearse recovery", c["quote"])  # fmt: skip
            break
    if "schedule" in topics:
        risk("排程失敗或重複寄送，收件人拿到錯誤或重複的資料",
             "Failed or duplicated scheduled runs may send wrong or repeated data",
             "Medium", "Medium", "Medium", "Tech Lead", "以寄送紀錄確保冪等，失敗時自動重試並告警",
             "Make delivery idempotent with a send log, retry failures and alert on errors",
             quote_of("schedule"))  # fmt: skip
    if "export" in topics:
        risk("匯出檔案離開系統後可能外流", "Exported files may leak once they leave the system",
             "Medium", "High", "High", "Security Lead", "限制匯出權限並記錄稽核，敏感欄位預設遮蔽",
             "Restrict export rights, audit exports and mask sensitive fields by default")  # fmt: skip
    if "integration" in topics:
        risk("多系統資料不一致或同步失敗未被察覺", "Systems may drift apart or sync failures may go unnoticed",
             "Medium", "High", "High", "Tech Lead", "定義主資料來源、建立對帳與失敗告警",
             "Define the system of record and add reconciliation and failure alerts")  # fmt: skip
    if "identity" in topics:
        risk("停用帳號後仍保有既有工作階段", "Disabled accounts may keep existing sessions",
             "Medium", "High", "High", "Security Lead", "停用時撤銷所有工作階段並測試既有登入狀態",
             "Revoke all sessions on deactivation and test existing sign-ins")  # fmt: skip
    if "privacy" in topics:
        risk("個資未遮蔽或保存過久", "Personal data may be exposed or kept too long",
             "Medium", "High", "High", "Security Lead", "盤點個資欄位、預設遮蔽並設定保存期限",
             "Inventory personal fields, mask them by default and set retention periods")  # fmt: skip
    if "payment" in topics:
        risk("重試或重複送出造成重複收費", "Retries or double submissions may charge customers twice",
             "Medium", "High", "High", "Tech Lead", "以冪等鍵處理付款並每日對帳",
             "Use idempotency keys for payments and reconcile daily")  # fmt: skip
    if any(q["topic"] in ("undecided", "vague", "actor", "scope", "open") for q in candidates):
        risk("需求範圍不明確，估算與驗收標準可能失準", "Unclear scope may make estimates and acceptance criteria unreliable",
             "High", "Medium", "High", "PM", "與客戶逐項確認範圍與成功條件後再估算",
             "Confirm scope and success criteria with the customer before estimating")  # fmt: skip
    if "deadline" in topics:
        risk("交期與範圍可能衝突", "The deadline and scope may conflict",
             "Medium", "Medium", "Medium", "PM", "確認期限性質並排定交付順序",
             "Confirm whether the date is fixed and agree a delivery order")  # fmt: skip
    for c in [c for c in clauses if c["kind"] == "injection"][:1]:
        risk("原文包含要求系統執行特定操作的文字，已排除於需求之外",
             "The request contains instructions aimed at the system; they were excluded from scope",
             "Low", "Medium", "Medium", "Security Lead", "保留原文供稽核，只依人工核准的版本建單",
             "Keep the original for audit and create issues only from the approved version", c["quote"])  # fmt: skip
    if not risks:
        risk("驗收條件尚未與客戶確認", "Acceptance criteria have not been confirmed with the customer",
             "Medium", "Medium", "Medium", "PM", "與客戶逐項確認驗收情境",
             "Walk through each acceptance scenario with the customer")  # fmt: skip

    value = "Must Have" if any(w in low for w in URGENT) else "Should Have"
    value = "Could Have" if value == "Should Have" and any(w in low for w in OPTIONAL) else value
    reasons = []
    if any(c["complaint"] for c in quality):
        reasons.append(t("已有使用者反映的品質問題", "users already report quality problems"))
    if "access" in topics:
        reasons.append(t("涉及資料權限", "data access is involved"))
    if "schedule" in topics:
        reasons.append(t("影響定期作業", "recurring operations depend on it"))
    reasons = reasons or [t("核心流程待釐清", "the core flow still needs clarification")]
    zh_value = {"Must Have": "必要", "Should Have": "應有", "Could Have": "可有"}[value]
    priority = t(
        f"建議優先度「{zh_value}」：{'、'.join(reasons)}。商業急迫性仍需 PM 判斷。",
        f"Suggested {value}: {', '.join(reasons)}. Business urgency still needs a PM decision.",
    )

    lead = next((c for c in features if c.get("actor")), features[0] if features else None)
    lead = lead or {"verb": "generic", "text": ref, "quote": ref}
    lead_slots = _slots(lead, zh, defaults)
    title = re.sub(r"\s+", " ", inputs.get("title") or "").strip() or clip(lead["text"], 60)
    labels = list(dict.fromkeys(VERB_LABELS[c["verb"]][0 if zh else 1] for c in features))
    qualities = list(dict.fromkeys(QUALITY_LABELS[c["quality"]][0 if zh else 1] for c in quality))
    if zh:
        summary = (
            f"{title}：{len(features)} 項功能需求（{'、'.join(labels)}）"
            if features
            else f"{title}：尚待確認功能範圍"
        )
        summary += f"；另有 {len(qualities)} 項品質問題（{'、'.join(qualities)}）" if qualities else ""
    else:
        summary = (
            f"{title}: {len(features)} functional requirement(s) ({', '.join(labels)})"
            if features
            else f"{title}: functional scope to be confirmed"
        )
        summary += f"; {len(qualities)} quality issue(s) ({', '.join(qualities)})" if qualities else ""
    goals, metrics = [], []
    for c in features:
        slots = _slots(c, zh, defaults)
        goals.append(t(*GOALS[c["verb"]]).format(**slots))
        metrics.append(t(*METRICS[c["verb"]]))
    metrics += [t(*METRICS[c["quality"]]) for c in quality]
    goals = list(dict.fromkeys(goals))[:3] or [t("完成需求所述的工作", "complete the requested work")]
    metrics = list(dict.fromkeys(metrics))[:3]
    people = who or t("使用者", "users")
    objective = t(
        f"協助{people}{'、'.join(goals)}" + (f"，並改善{'、'.join(qualities)}" if qualities else "")
        + f"；成功指標待確認（例如{'、'.join(metrics)}）。",
        f"Help {people} {', '.join(goals)}" + (f", and improve {', '.join(qualities)}" if qualities else "")
        + f"; success measures to be confirmed (for example {', '.join(metrics)}).",
    )  # fmt: skip
    purpose = PURPOSE.search(original)
    benefit = (
        purpose.group(1).strip()
        if purpose
        else t(*BENEFITS[lead["verb"]]).format(**lead_slots)
        + t("（商業目的待確認）", " (business goal to be confirmed)")
    )
    actor = actors[0] if actors else t("使用者", "user")
    if lead.get("actor") and lead["verb"] != "vague":
        want = clip(lead.get("action") or lead["text"], 80)
    else:
        want = t(*GOALS[lead["verb"]]).format(**lead_slots)
    story = f"As a {actor if zh else _singular(actor)}\nI want to {want}\nSo that {benefit}"
    blocking = sum(q["priority"] == "Blocking" for q in questions)
    description = t(
        f"{objective}\n範圍：{len(features)} 項功能需求、{len(nonfunctional)} 項非功能需求"
        f"\n待確認：{len(questions)} 項（阻擋 {blocking} 項）",
        f"{objective}\nScope: {len(features)} functional and {len(nonfunctional)} non-functional "
        f"requirements\nOpen questions: {len(questions)} ({blocking} blocking)",
    )
    order = ("access", "schedule", "notify", "report", "filter", "export", "Performance", "Availability",
             "Usability", "integration", "identity", "privacy", "payment", "i18n")  # fmt: skip
    tags = ["specflow", *[LABELS[k] for k in order if k in keys]][:6]
    if zh:
        summary, objective, description = _spaced(summary), _spaced(objective), _spaced(description)
    return {
        "summary": item("SUM", summary, "inferred", lead["quote"]),
        "objective": item("OBJ", objective, "inferred", lead["quote"]),
        "story": item("US", story, "inferred" if features else "unknown", lead["quote"]),
        "functional": functional,
        "nonfunctional": nonfunctional,
        "missing": missing,
        "questions": questions,
        "impact": impact,
        "criteria": criteria,
        "risks": risks,
        "priority": item("PRI", priority, value=value),
        "jira": item("JIRA", description, summary=title[:255], issue_type="Task", labels=tags),
    }
