# 兩分鐘英文產品展示
準備 Demo Company A、PM、雙 Mock，按地球切至 EN。範例原文與分析保留中文。若要重演，請建立新的示範需求，不要對已有議題的版本重送。
## 0:00–0:18　Dashboard
畫面指向趨勢與狀態。
> This is SpecFlow AI. It helps a project manager turn a customer message into a requirement that engineering and QA can review. The dashboard shows the current workload for one organization. Today’s data and integrations are simulated.
## 0:18–0:37　New request
點 New request、Load example、第一案、Analyze with AI。
> A customer wants department heads to download reports for their own teams, preferably early next month. The message leaves out the file format and the access rules. I’ll load the original email and start an analysis.
## 0:37–1:02　Review
展開 Source reference，點黃色提醒、Use sample answer。
> The original stays on the left. On the right, I can check each suggestion against the source. Notice that approval is disabled. The manager still needs to clarify which records each department can see. Here’s a sample customer answer specifying monthly CSV reports and denying cross-department access.
## 1:02–1:28　Regenerate and edit
點 Regenerate with answers、Confirm，查看 Acceptance criteria。在 Requirement summary 按 Edit，修改摘要並 Save draft。
> I’ll regenerate the draft with that answer. Each acceptance criterion points to a functional requirement. QA can now test what happens when a manager asks for another department’s report. I can refine the summary, save it and still inspect the original model output.
## 1:28–1:51　Approve and create
點 Approve、Confirm、Create Jira issue，核對預覽，保留 success，再按 Confirm。
> Approval and delivery are separate decisions. I review the project, labels, description and acceptance criteria before confirming. This mock issue key is now linked to the approved version. A second submission is blocked.
## 1:51–2:00　History
點 Version history。
> The team can trace the issue back to the email, the customer’s clarification and the human decision. That’s the complete workflow.
時間為彩排規劃，未由真人計時驗收。

## v1.0 RC · Seven days of delegated access

Use a Demo PM account. All customers, repositories and outcomes in this walkthrough are synthetic. Start a separate copy if you have completed the scenario before.

1. **Request and clarification, 1 minute.** Open Demo center and load the flagship example. “A customer wants a delegated supervisor to download department reports for seven days. I’ll clarify who can download what, and when the grant expires.” Analyze, enter the department restriction and the seven-day expiry, then reanalyze.
2. **Impact, 1 minute.** “This older policy says three days. Here are the API contract and database definition that need review. The schedule is still unknown.” Open Change impact, follow a citation, and compare versions.
3. **Approval and evidence, 2 minutes.** Approve the request and confirm a Mock Jira issue. Load the demo PR in GitHub activity. “A matching issue number gives us a suggestion. I need to confirm the PR and commit.” Inspect changed files and the failed test job.
4. **Correction, 2 minutes.** Draft six cases and confirm them. Record the expiry test as failed. Sync the fixed commit and confirm the new SHA. Request a retest and execute all six cases with evidence. Open Traceability and compare versions.
5. **Acceptance, 1 minute.** Sync Jira to Done. “The work item is closed. Acceptance is still pending.” Complete the two manual decisions in SIT and UAT. Record the release locally.
6. **Decision, 1 minute.** Filter Executive reports by the demo project. “Which Jira issues still need UAT?” Ask Copilot, inspect its sources and show the remaining gaps. Export the report. Explain that live integrations and customer outcomes remain unverified.
