/** Ajan senaryosu yardımcıları (ADR-047, saf, testli): argüman örüntüleri metin ↔ sözlük, ajan sorusu mu. */
import type { EvalCase } from "./types"

/** `{jql: "SCRUM", limit: "=10"}` → `jql: SCRUM; limit: =10` (düzenleyicide tek satır). */
export function argsText(args: Record<string, string> | undefined | null): string {
  return Object.entries(args ?? {})
    .map(([k, v]) => `${k}: ${v}`)
    .join("; ")
}

/** `jql: SCRUM; limit: =10` → sözlük. Düzenli ifade `;` içerebilir: yalnızca `; <ad>:` ayırır. */
export function parseArgs(text: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const part of text.split(/;\s*(?=[\p{L}\p{N}_.-]+\s*:)/u)) {
    const i = part.indexOf(":")
    if (i <= 0) continue
    const key = part.slice(0, i).trim()
    const value = part.slice(i + 1).trim()
    if (key && value) out[key] = value
  }
  return out
}

/** Listeyi virgülle böl (yasak araçlar). */
export const splitList = (text: string) =>
  text
    .split(/[,\n]/)
    .map((s) => s.trim())
    .filter(Boolean)

/** Soru yalnızca ajan beklentisiyle de geçerli (yargıç çalışmaz). */
export function isAgentic(
  c: Pick<EvalCase, "expect_tools" | "forbid_tools" | "behavior" | "max_steps" | "max_tokens">
): boolean {
  return Boolean(
    (c.expect_tools ?? []).length || (c.forbid_tools ?? []).length || c.behavior || c.max_steps || c.max_tokens
  )
}
