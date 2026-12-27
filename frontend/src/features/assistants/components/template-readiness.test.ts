import { describe, expect, it } from "vitest"
import { translate } from "@/lib/i18n"
import { templateReadiness } from "@/features/assistants/components/template-readiness-parts"

const t = (key: string, options?: Record<string, unknown>) => translate(key, options)
const template = {
  slug: "zafiyet",
  name: "Zafiyet",
  document_types: ["Varlık envanteri"],
  definition: { skills: ["jira-issue-management"], browser: true, code_exec: true },
} as never
const cards = [
  { slug: "atlassian-cloud", name: "Atlassian Cloud", vendor: "Atlassian", skills: ["jira-issue-management"] },
  { slug: "jira-dc", name: "Jira Data Center", vendor: "Atlassian", skills: ["jira-issue-management"] },
  { slug: "sentry", name: "Sentry", vendor: "Sentry", skills: ["jira-issue-management"] },
  { slug: "github", name: "GitHub", vendor: "GitHub", skills: ["code-review"] },
] as never
const env = { browser: true, networkClosed: false, code: true }

describe("şablon hazırlığı", () => {
  it("önerilen bağlantı yoksa bağlanacak iş; ilgisiz kart listede yok", () => {
    const { items, usable } = templateReadiness(template, cards, [], env, t)
    expect(items.map((i) => [i.id, i.status])).toEqual([
      ["documents", "info"],
      ["mcp-Atlassian", "todo"],
      ["mcp-Sentry", "todo"],
      ["browser", "ok"],
      ["code", "ok"],
    ])
    // Aynı satıcının kartları seçenek, farklı satıcı ayrı satır
    expect(items[1]).toMatchObject({
      title: "Atlassian Cloud ya da Jira Data Center bağlı değil",
      link: { to: "/tools" },
    })
    expect(items[2].title).toBe("Sentry bağlı değil")
    expect(usable).toEqual([])
  })

  it("onaylı bağlantı asistana eklenebilir; bekleyen başvuru ayrı; boş internet listesi iş", () => {
    const conn = (slug: string, status: string) => ({ slug, name: "Jira", catalog_slug: "atlassian-cloud", status })
    const ready = templateReadiness(template, cards, [conn("jira", "approved")] as never, env, t)
    expect(ready.items[1]).toMatchObject({ status: "ok", connection: "jira" })
    expect(ready.items[2].title).toBe("Sentry bağlı değil") // Atlassian bağlı; Sentry ayrı iş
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

  it("yazması açılacak bağlantı işaretli: yazma aracı var ya da şablon yazıyor (security C4)", () => {
    const conn = (write_tools: string[]) =>
      [{ slug: "jira", name: "Jira", catalog_slug: "atlassian-cloud", status: "approved", write_tools }] as never
    const opens = (x: never, tools: string[]) => templateReadiness(x, cards, conn(tools), env, t).items[1].opensWrites
    expect(opens(template, ["create_issue"])).toBe(true)
    expect(opens(template, [])).toBe(false)
    const writing = { ...(template as object), definition: { skills: ["jira-issue-management"], mcp_write: true } }
    expect(opens(writing as never, [])).toBe(true)
  })
})
