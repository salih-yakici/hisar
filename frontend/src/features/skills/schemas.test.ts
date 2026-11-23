import { describe, expect, it } from "vitest"

import { FORMAT_BODY_MAX, skillSchema, slugify } from "@/features/skills/schemas"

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
    const r = skillSchema.safeParse({ ...base, kind: "format", body: "x".repeat(FORMAT_BODY_MAX + 1) })
    expect(r.success).toBe(false)
    const paths = r.error!.issues.map((i) => i.path.join("."))
    expect(paths).toEqual(expect.arrayContaining(["body", "files"]))
  })

  it("güvensiz yolu ve yinelenen yolu reddeder", () => {
    for (const files of [
      [{ path: "../a.md", text: "" }],
      [{ path: "a.exe", text: "" }],
      [
        { path: "a.md", text: "" },
        { path: "a.md", text: "" },
      ],
    ]) {
      expect(skillSchema.safeParse({ ...base, files }).success).toBe(false)
    }
  })
})
