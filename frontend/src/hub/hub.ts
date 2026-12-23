import { appPath } from "../links";

export type HubStatus = "active" | "not_configured";
export type HubSystem = {
  key: string;
  name: string;
  status: HubStatus | string;
  last_sync: string | null;
  summary: string;
  summary_en: string;
};
export type HubAction =
  | { kind: "link"; href: string; label: string; label_en: string }
  | { kind: "post"; path: string; label: string; label_en: string };
export type HubEvent = {
  id: string;
  system: string;
  title: string;
  title_en: string;
  detail: string;
  detail_en: string;
  at: string;
  action?: HubAction | null;
};
export type Hub = { systems: HubSystem[]; events: HubEvent[] };

export const systemOrder = ["salesforce", "confluence", "jira", "github"];
const names: Record<string, string> = {
  salesforce: "Salesforce",
  confluence: "Confluence",
  jira: "Jira",
  github: "GitHub",
};

// 卡片固定依 Salesforce、Confluence、Jira、GitHub 排列，其他系統接在後面。
export function ordered(systems: HubSystem[]) {
  const rank = (key: string) => {
    const index = systemOrder.indexOf(key);
    return index < 0 ? systemOrder.length : index;
  };
  return [...systems].sort((a, b) => rank(a.key) - rank(b.key));
}

export function systemName(system: string | HubSystem, systems?: HubSystem[]) {
  const key = typeof system === "string" ? system : system.key;
  const found =
    typeof system === "string" ? systems?.find((x) => x.key === key) : system;
  return found?.name || names[key] || key;
}

// 依語言取雙語欄位，缺少時改用另一種語言。
export function pick(
  item: object | null | undefined,
  field: string,
  en: boolean,
) {
  const value = item as Record<string, unknown> | null | undefined;
  const zh = value?.[field],
    english = value?.[field + "_en"];
  const text = en ? english || zh : zh || english;
  return typeof text === "string" ? text : "";
}

// 動作的 API 路徑只接受同網站的相對路徑；前置的 /api 由 api() 補上。
export function actionPath(path?: string | null) {
  if (typeof path !== "string") return "";
  return appPath(path.startsWith("/api/") ? path.slice(4) : path);
}

export function eventHref(event: HubEvent) {
  return event.action?.kind === "link" ? appPath(event.action.href) : "";
}
