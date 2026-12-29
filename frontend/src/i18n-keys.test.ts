/**
 * Çeviri sözleşmesi (ADR-023): koddaki her çeviri anahtarının İngilizcesi var, kullanılmayan çeviri yok.
 * Anahtar yalnızca düz dize olabilir — t(`… ${x}`) yakalanamaz, yasak (değişken için {{x}} kullan).
 */
import { readFileSync, readdirSync, statSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

const SRC = import.meta.dirname

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name)
    if (statSync(p).isDirectory()) return name === "locales" ? [] : files(p)
    return /\.(ts|tsx)$/.test(name) && !/\.test\.tsx?$|\.gen\.ts$/.test(name) ? [p] : []
  })
}

const CALL = /(?:\b(?:t|k|translate)\(\s*|i18nKey=)("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')/g
const TEMPLATE = /\b(?:t|k|translate)\(\s*`/g
const PLURAL = /_(?:zero|one|two|few|many|other)$/

/** Aynı Türkçe sözcüğün bağlama göre başka İngilizcesi: `t("Sonra", { context: "button" })` → "Sonra_button" (i18next) */
const CONTEXT = /_(?:button|step)$/

const used = new Map<string, string>()
const templates: string[] = []
for (const p of files(SRC)) {
  const src = readFileSync(p, "utf8")
  for (const m of src.matchAll(CALL))
    used.set(JSON.parse(m[1].startsWith("'") ? `"${m[1].slice(1, -1).replace(/"/g, '\\"')}"` : m[1]), p)
  if (TEMPLATE.test(src)) templates.push(p)
}

const en: Record<string, string> = {}
const dir = join(SRC, "locales", "en")
const duplicates: string[] = []
for (const name of readdirSync(dir)) {
  const data = JSON.parse(readFileSync(join(dir, name), "utf8")) as Record<string, string>
  for (const [key, value] of Object.entries(data)) {
    if (key in en && en[key] !== value) duplicates.push(`${name}: ${key}`)
    en[key] = value
  }
}
const has = (key: string) => key in en || `${key}_other` in en

describe("çeviriler (ADR-023)", () => {
  it("koddaki her anahtarın İngilizcesi var", () => {
    const missing = [...used].filter(([key]) => !has(key)).map(([key, p]) => `${p.slice(SRC.length + 1)}: ${key}`)
    expect(missing).toEqual([])
  })

  it("kullanılmayan çeviri yok", () => {
    const unused = Object.keys(en).filter((key) => !used.has(key.replace(PLURAL, "").replace(CONTEXT, "")))
    expect(unused).toEqual([])
  })

  it("anahtar şablon dizesi değil, çeviriler çelişmiyor", () => {
    expect(templates.map((p) => p.slice(SRC.length + 1))).toEqual([])
    expect(duplicates).toEqual([])
  })

  it("değişkenler çeviride korunur", () => {
    const vars = (s: string) => [...s.matchAll(/\{\{(\w+)\}\}/g)].map((m) => m[1]).sort()
    const bad = Object.entries(en).filter(([key, value]) => {
      const expected = vars(key.replace(PLURAL, "")).filter((v) => v !== "count")
      return expected.some((v) => !vars(value).includes(v))
    })
    expect(bad).toEqual([])
  })
})
