import { describe, expect, it } from "vitest"
import { translate } from "@/lib/i18n"
import { templateReadiness } from "./template-readiness"

const t = (key: string, options?: Record<string, unknown>) => translate(key, options)
const template = {
  slug: "zafiyet",
  name: "Zafiyet",
  document_types: ["Varlık envanteri"],
  definition: { skills: ["jira-issue-management"], browser: true, code_exec: true },
} as never
const cards = [
  { slug: "atlassian-cloud", name: "Atlassian Cloud", skills: ["jira-issue-management"] },
  { slug: "github", name: "GitHub", skills: ["code-review"] },
] as never
const env = { browser: true, networkClosed: false, code: true }

describe("şablon hazırlığı", () => {
  it("önerilen bağlantı yoksa bağlanacak iş; ilgisiz kart listede yok", () => {
    const { items, usable } = templateReadiness(template, cards, [], env, t)
    expect(items.map((i) => [i.id, i.status])).toEqual([
      ["documents", "info"],
      ["mcp", "todo"],
      ["browser", "ok"],
      ["code", "ok"],
    ])
    expect(items[1]).toMatchObject({ title: "Atlassian Cloud bağlı değil", link: { to: "/mcp" } })
    expect(usable).toEqual([])
  })

  it("onaylı bağlantı asistana eklenebilir; bekleyen başvuru ayrı; boş internet listesi iş", () => {
    const conn = (slug: string, status: string) => ({ slug, name: "Jira", catalog_slug: "atlassian-cloud", status })
    const ready = templateReadiness(template, cards, [conn("jira", "approved")] as never, env, t)
    expect(ready.items[1]).toMatchObject({ status: "ok", connection: "jira" })
    expect(ready.usable.map((c) => c.slug)).toEqual(["jira"])
    const waiting = templateReadiness(template, cards, [conn("jira", "pending")] as never, env, t)
    expect(waiting.items[1].status).toBe("todo")
    expect(waiting.usable).toEqual([])
    const closed = templateReadiness(template, cards, [], { ...env, networkClosed: true }, t)
    expect(closed.items.find((i) => i.id === "browser")).toMatchObject({
      status: "todo",
      link: { to: "/guardrails", hash: "internet-access" },
    })
    const off = templateReadiness(template, cards, [], { browser: false, networkClosed: false, code: false }, t)
    expect(off.items.filter((i) => i.status === "info").map((i) => i.id)).toEqual(["documents", "browser", "code"])
  })
})
