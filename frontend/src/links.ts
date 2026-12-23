// Server-provided links: only http(s) URLs open externally and only
// same-origin paths become in-app links. Anything else is shown as text.
export const externalUrl = (url?: string | null) =>
  typeof url === "string" && /^https?:\/\/[^\s<>"]+$/i.test(url) ? url : "";
export const appPath = (url?: string | null) =>
  typeof url === "string" && /^\/(?![/\\])[^\s<>"]*$/.test(url) ? url : "";
