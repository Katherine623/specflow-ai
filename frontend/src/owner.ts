// 登出或展示只通知其他分頁重新驗證，事件不含帳密和工作區資料。
const lockEvent = "specflow-owner-locked";
let expiry: number | undefined;
export function clearPrivateSession() {
  window.clearTimeout(expiry);
  sessionStorage.removeItem("token");
  sessionStorage.removeItem("signedOut");
  sessionStorage.removeItem("rcScenario");
  localStorage.setItem(lockEvent, String(Date.now()));
}
export async function lockOwner() {
  const result = await fetch("/api/owner/lock", { method: "POST" });
  if (!result.ok) throw Error("Sign out failed");
}
export function observeOwner(seconds: number) {
  function reset() {
    document.documentElement.hidden = true;
    sessionStorage.removeItem("token");
    location.replace("/");
  }
  expiry = window.setTimeout(reset, (seconds + 1) * 1000);
  window.addEventListener("storage", (event) => {
    if (event.key === lockEvent) reset();
  });
  window.addEventListener("pagehide", () => {
    document.documentElement.hidden = true;
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) reset();
  });
}
