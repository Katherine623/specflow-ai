import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

// 產品畫面不得出現開發、展示用語。中文詞在原始碼任何位置都不允許；
// 英文詞只檢查使用者看得到的文字，程式識別碼與 API 值不受影響。
const chinese = /模擬|虛構|練習|示範|範例/;
const english =
  /\b(?:mock|demo|sample|simulat(?:e|ed|es|ing|ion|ions)|fake|practice|fictional|dummy)\b/i;
const root = join(process.cwd(), "src");

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return sources(path);
    return /\.(vue|ts)$/.test(entry.name) && !entry.name.endsWith(".test.ts")
      ? [path]
      : [];
  });
}

const literal = /(["'`])((?:\\.|(?!\1)[^\\\n])*)\1/g;
const cjk = /[\u4e00-\u9fff]/;

// 取出 t()/s.t() 呼叫的字串參數（支援巢狀括號與跨行）。
function translationArguments(code: string) {
  const found: string[] = [];
  const call = /(?<![\w$])(?:s\.)?t\(/g;
  let match: RegExpExecArray | null;
  while ((match = call.exec(code))) {
    let depth = 1,
      i = match.index + match[0].length,
      quote = "";
    const start = i;
    for (; i < code.length && depth; i++) {
      const c = code[i];
      if (quote) {
        if (c === "\\") i++;
        else if (c === quote) quote = "";
      } else if (c === '"' || c === "'" || c === "`") quote = c;
      else if (c === "(") depth++;
      else if (c === ")") depth--;
    }
    for (const m of code.slice(start, i - 1).matchAll(literal))
      found.push(m[2]);
  }
  return found;
}

// 中英對照資料：["中文", "English"]、zh ? "中文" : "English" 等寫法。
function pairedEnglish(code: string) {
  const found: string[] = [];
  const pair =
    /(["'`])([^"'`\n]*[\u4e00-\u9fff][^"'`\n]*)\1\s*,\s*(["'`])([^"'`\n]*)\3/g;
  const ternary = /\?\s*(["'`])([^"'`\n]*)\1\s*:\s*(["'`])([^"'`\n]*)\3/g;
  for (const m of code.matchAll(pair)) if (!cjk.test(m[4])) found.push(m[4]);
  for (const m of code.matchAll(ternary))
    if (cjk.test(m[2]) !== cjk.test(m[4])) found.push(m[2], m[4]);
  return found;
}

// 範本中的文字節點與 placeholder、title、aria-label 等屬性。
function templateText(file: string, code: string) {
  if (!file.endsWith(".vue")) return [];
  const start = code.indexOf("<template"),
    end = code.lastIndexOf("</template>");
  if (start < 0 || end < 0) return [];
  const markup = code.slice(start, end);
  const found: string[] = [];
  // 先移除 {{ }} 運算式與屬性值，避免 "=>"、"a > b" 被誤判為文字。
  const text = markup
    .replace(/\{\{[\s\S]*?\}\}/g, " ")
    .replace(/="[^"]*"/g, '=""');
  for (const m of text.matchAll(/>([^<>]+)</g))
    if (m[1].trim()) found.push(m[1].trim());
  for (const m of markup.matchAll(
    /\s(?:placeholder|title|aria-label|alt|label|summary)="([^"]*)"/g,
  ))
    found.push(m[1]);
  for (const m of markup.matchAll(
    /\s:(?:placeholder|title|aria-label|alt|label)="([^"]*)"/g,
  ))
    for (const s of m[1].matchAll(/'([^']*)'/g)) found.push(s[1]);
  return found;
}

export function wordingProblems(file: string, code: string) {
  const problems: string[] = [];
  code.split("\n").forEach((line, n) => {
    if (chinese.test(line)) problems.push(`${file}:${n + 1} ${line.trim()}`);
  });
  const visible = new Set([
    ...translationArguments(code),
    ...pairedEnglish(code),
    ...templateText(file, code),
  ]);
  for (const text of visible)
    if (english.test(text)) problems.push(`${file}: "${text}"`);
  return problems;
}

describe("production wording", () => {
  it("detects banned words in labels, translations and templates", () => {
    expect(
      wordingProblems("a.ts", 'const x = t("模擬", "Simulated");'),
    ).toHaveLength(2);
    expect(wordingProblems("a.ts", 'k: ["內建", "Demo data"],')).toHaveLength(
      1,
    );
    expect(
      wordingProblems("a.ts", 'const x = en ? "Sample run" : "完成";'),
    ).toHaveLength(1);
    expect(
      wordingProblems(
        "a.vue",
        '<template><p title="Fake title">Mock mode</p></template>',
      ),
    ).toHaveLength(2);
    expect(
      wordingProblems(
        "a.vue",
        '<template><b v-if="mode === \'Mock\'">{{ t("內建", "Built-in") }}</b></template>',
      ),
    ).toEqual([]);
  });

  it("keeps every user-visible string in src free of banned words", () => {
    const files = sources(root);
    expect(files.length).toBeGreaterThan(50);
    let checked = 0;
    const problems = files.flatMap((path) => {
      const code = readFileSync(path, "utf8");
      checked += translationArguments(code).length;
      return wordingProblems(relative(root, path), code);
    });
    expect(checked).toBeGreaterThan(1000);
    expect(problems).toEqual([]);
  });
});
