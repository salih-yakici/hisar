import { describe, expect, it } from "vitest"

import { TOOL_SCOPES, isToolScope, skillSchema, skillSchemaFor, slugify } from "@/features/skills/schemas"
import { skillInTool_scopeValues } from "@/lib/api-types.gen"
import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"

const base = {
  slug: "kurum-jql",
  title: "Kurum JQL",
  kind: "task" as const,
  category: "Jira",
  description: "Jira araması kuralları.",
  body: "Proje anahtarı ACME.",
  tool_scope: [],
  files: [{ path: "references/ornek.md", text: "x" }],
}

describe("slugify", () => {
  it("Türkçe karakterleri sadeleştirir", () => {
    expect(slugify("Kurumumuzun Jira kuralları")).toBe("kurumumuzun-jira-kurallari")
    expect(slugify("  Şirket İçi Yazışma  ")).toBe("sirket-ici-yazisma")
  })
})

describe("skillSchema", () => {
  it("geçerli görev skill'ini kabul eder", () => {
    expect(skillSchema.safeParse(base).success).toBe(true)
  })

  it("biçim skill'inde ek dosyayı ve uzun yönergeyi reddeder", () => {
    const r = skillSchema.safeParse({
      ...base,
      kind: "format",
      body: "x".repeat(TENANT_LIMITS_DEFAULT.skill_format_body_max_chars + 1),
    })
    expect(r.success).toBe(false)
    const paths = r.error!.issues.map((i) => i.path.join("."))
    expect(paths).toEqual(expect.arrayContaining(["body", "files"]))
  })

  it("boş ya da yalnız boşluk içerikli dosyayı kendi satırında reddeder (TPD)", () => {
    for (const text of ["", " \n\t"]) {
      const files = [...base.files, { path: "scripts/bos.py", text }]
      const issues = skillSchema.safeParse({ ...base, files }).error?.issues ?? []
      expect(issues.map((i) => [i.path.join("."), i.message])).toEqual([
        ["files.1.text", "Dosya boş, içeriğini ekle ya da kaldır"],
      ])
    }
  })

  it("güvensiz yolu ve yinelenen yolu reddeder", () => {
    for (const files of [
      [{ path: "../a.md", text: "x" }],
      [{ path: "a.exe", text: "x" }],
      [
        { path: "a.md", text: "x" },
        { path: "a.md", text: "x" },
      ],
    ]) {
      expect(skillSchema.safeParse({ ...base, files }).success).toBe(false)
    }
  })
})

describe("skillSchemaFor (kurum kısıtları, DZ5 adım 1)", () => {
  it("biçim skill'inde türetilmiş skill_format_body_max_chars sınırı uygulanır", () => {
    const schema = skillSchemaFor({ ...TENANT_LIMITS_DEFAULT, skill_format_body_max_chars: 10 })
    expect(schema.safeParse({ ...base, kind: "format", files: [], body: "x".repeat(10) }).success).toBe(true)
    expect(schema.safeParse({ ...base, kind: "format", files: [], body: "x".repeat(11) }).success).toBe(false)
    expect(schema.safeParse({ ...base, kind: "task", body: "x".repeat(11) }).success).toBe(true)
  })
})

describe("araç kapsamı (EN2 3i)", () => {
  it("TOOL_SCOPES üretilen SkillIn kümesiyle aynı; form her değeri kabul eder", () => {
    expect(new Set(TOOL_SCOPES)).toEqual(new Set(skillInTool_scopeValues))
    expect(skillSchema.safeParse({ ...base, tool_scope: [...skillInTool_scopeValues] }).success).toBe(true)
  })

  it("isToolScope kümedeki değeri kabul eder, kümede olmayanı süzer", () => {
    const unknown = "kumede-olmayan-kapsam"
    expect(skillInTool_scopeValues.every(isToolScope)).toBe(true)
    expect(isToolScope(unknown)).toBe(false)
    expect([...skillInTool_scopeValues, unknown].filter(isToolScope)).toEqual([...skillInTool_scopeValues])
  })
})
