# SpecFlow AI 工作區改版交付

2026 年 12 月 21 日 · 本機驗證版 · [開啟工作總覽](http://127.0.0.1:5188/) · [改版前後比較](screenshots/workday/index.html) · [三分鐘操作](Three_Minute_Demo.md)

早上打開總覽，先看逾期工作，再看今天需要客戶決定的事。點任一指標，下方清單會顯示對應項目。點「返回今日待辦」恢復優先順序。若只想看自己負責的工作，勾選「只看我的」。

![工作總覽使用虛構專案與角色](screenshots/workday/after-home-1440.png)

## 本機預覽

本機已安裝前後端相依套件時，在專案根目錄執行下列 PowerShell 指令。若預覽已在執行，直接開啟網址即可。

```powershell
npm --prefix frontend run build
.\backend\.venv\Scripts\python.exe backend/preview.py
```

- 服務只綁定本機 [127.0.0.1:5188](http://127.0.0.1:5188/)，使用建置版前端、FastAPI 和獨立 SQLite。網頁關閉後，背景程序仍須運作。重新啟動時以臺北日期選取 `.local/workday/preview-YYYY-MM-DD.sqlite3`，相同日期沿用進度。跨日啟動使用另一份範例，舊檔保留。運作中的服務不會在午夜清空或改寫工作。
- 這個預覽專供虛構資料使用。預設身分是 Meridian Works 的 PM Alex Chen。若先前已登出，選「使用獨立範例工作區」再選此帳號。右上角頭像可切換範例角色。請勿輸入真實密碼、客戶原文或機密。正式服務的登入與 PostgreSQL 設定維持原狀。
- 一般開發環境仍可用 Docker Compose。只有啟用範例登入且 AI、Jira 均採模擬模式的開發環境會在初始化時建立此組虛構專案。已存在的同名工作區不會重設，已存檔的日期不會自動平移。正式環境和 AWS 私用站不會自動載入五個本機案例。

## 選單與原功能位置

| 入口 | 第一次使用 | 其他操作 |
|---|---|---|
| 工作總覽 `/` | 看問候、日期、四個指標、摘要、優先事項與進行中專案 | 新增需求、產生週報、詢問 AI、打開任務看板 |
| 需求管理 `/requirements` | 搜尋、排序、篩選。點標題看客戶需要、待確認、風險與驗收。點「下一步」可直達對應的工作或驗收頁 | 「查看完整規格」展開使用者故事、技術規格、Given/When/Then、版本、活動、變更分析及交付。審核與 Jira 建單分開確認 |
| 專案追蹤 `/projects` | 比對負責人、截止日、進度、風險、狀態與下一步 | 進入「總覽、工作、時程、交付、驗收」。會議決議與變更在總覽，Jira、GitHub、CI/CD、RTM 在交付，測試、SIT、UAT、缺陷及逐條確認在驗收 |
| 新增需求按鈕 `/new` | 填客戶、專案、內容，交期可空。可貼客戶 Email | 系統以首行建議標題，可在「其他資訊」修改。組織符合 Salesforce 設定條件才出現案件入口，實際讀取仍需後端授權 |
| 全站 AI 助手 | 從頂端或總覽開啟抽屜，原頁留在背景 | 工作建議、需求與變更分析入口、中英週報和下載。總覽摘要依工作紀錄排序及整理，預覽不呼叫付費模型 |
| 右上角頭像 | 工作區設定 `/settings`、整合服務、成員與角色、使用指南、登出 | 「設定與進階功能」可搜尋管理報表、趨勢、風險、知識庫、會議、稽核、AI 評估等。依角色及工作區顯示。舊 `/demo` 保留給範例身分 |

保留 OpenAI、Jira、GitHub、Salesforce、Confluence、Teams 的既有整合範圍，以及 PostgreSQL、Alembic、Docker、AWS、組織隔離、角色權限、稽核、Webhook、同步與對帳、用量紀錄及 AI 評估。整合服務顯示設定或模擬狀態，未以本機結果宣稱外部連線成功。新增需求與核准仍限具權限的 PM、Admin，使用者與稽核管理仍按管理員權限限制。

## 本機企業情境

以下均為虛構資料。五個專案共 20 個工作，使用專案計畫、前置工作、里程碑、會議決議、變更決策、風險和驗收紀錄。私人會議只對原擁有者顯示。以下為第一次建立時的內容。

| 專案 | 客戶 | 負責人 | 工作進度 | 今天要追的事 |
|---|---|---|---:|---|
| Enterprise SSO Integration | 曜嶺製造 | Alex Chen | 50% | 跟 Eric Huang 確認離職帳號停權驗證的新交期 |
| Regional Reporting Platform | 澄光零售 | Alex Chen | 25% | 確認代理主管的報表下載範圍 |
| Multilingual System Rollout | 青岳旅業 | Alex Chen | 75% | 審核日文首頁排版 |
| Customer Portal Upgrade | 沐禾選品 | Irene Lin | 100% | 工作已完成，安排退款規則整體驗收 |
| Salesforce CRM Integration | 瀚川物流 | Irene Lin | 50% | 追蹤案件同步工作及重複資料風險 |

四個指標分別為已逾期 1、待確認 2、開發中 2、待驗收 1。同一筆工作可以同時開發中和逾期，不宜相加。專案進度使用已完成 Jira 工單或未建單需求的分派工作計算。開發完成、逐條確認與整體驗收分開保存。

## 本機驗證

| 驗證 | 結果 |
|---|---|
| pytest | 67 通過。Starlette 測試客戶端和 Mangum 事件迴圈各一項棄用警告 |
| Vitest | 6 個檔案、19 項通過，包含需求清單與總覽使用同一個下一步，以及審核狀態不一致時回到需求的處理 |
| Playwright | 23 項通過，包含舊網址、跨頁分析、四區與完整規格、角色權限、邀請、擁有者鎖定及專案驗收 |
| Ruff、ESLint、vue-tsc --noEmit | 通過 |
| Production Build | 通過，使用此版本截圖 |
| Docker Compose config --quiet | 預設設定及疊加 compose.production.yml 皆通過，未重新部署容器 |
| Chromium 實際頁面 | 桌機 1440×940、平板 768×1024、手機 390×844。繁中 111 組、英文 39 組，無整頁橫向溢位、空白主內容、未處理頁面例外或 HTTP 錯誤。另逐一點選四張指標、比對清單筆數、開啟週報、由逾期工作進入任務。另驗證需求清單的名稱與下一步分別連到需求、指定任務或該筆驗收 |
| 截圖 | 6 個頁面的前後對照，另附新版 7 個細節畫面。已用瀏覽器確認 57 張 PNG 均能在比較頁開啟且尺寸吻合 |

繁中涵蓋 13 個主要畫面和 24 個管理員入口，英文涵蓋 13 個主要畫面。使用 Chromium 視窗模擬不同尺寸，未以實體手機、Safari 或 Firefox 驗證。尚未進行初次使用者五秒辨識測試、企業 UAT、遠端整合、AWS 更新及線上回歸。驗證外部服務前須另行授權。

### 重新執行測試

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
Pop-Location
Push-Location frontend
npm run test
npm run e2e
npm run lint
npx vue-tsc --noEmit
npm run build
Pop-Location
docker compose config --quiet
docker compose -f docker-compose.yml -f compose.production.yml config --quiet
```

## 交付與更新

主要異動集中於 `frontend/src/App.vue`、`main.ts`、`store.ts`、`workday.css`、`rc/` 導覽與帳號入口、`focus/` 首頁和專案、`New.vue`、`Fields.vue`、`Review.vue`、`Settings.vue`，以及 `backend/preview.py`、`app/rc/workday.py`、`briefing.py`、範例來源、登入與擁有者展示流程。測試涵蓋 `backend/tests/test_workday.py`、`frontend/src/focus/Today.test.ts` 和 `frontend/e2e/`。這輪介面調整未新增資料表。

[AWS 私用站更新程序](27_AWS_Serverless.md#本機介面改版的更新程序)僅供日後部署。本輪未推送 GitHub、變更 AWS、上傳本機資料或清除既有資料庫及 Docker volumes。
