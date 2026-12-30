import { afterEach, beforeEach, describe, expect, it } from "vitest"
import { stepLabel } from "@/components/shared/chat/step-labels"
import { setLanguage } from "@/lib/i18n"
import { TOOL_LABELS } from "./tool-labels.fixture"
import { fieldLabel, setToolLabels, splitTool, toolText } from "./tool-labels"
import { chatStep } from "@/test/fixtures/chat"
import type { ChatStepRef } from "@/lib/chat/types"

const step = (tool: string, extra: Partial<ChatStepRef> = {}) => chatStep({ tool, ...extra })
const jira = { catalog: "atlassian-cloud" }

describe("araç adları (katalogdan)", () => {
  beforeEach(() => setToolLabels(TOOL_LABELS))
  afterEach(async () => {
    setToolLabels(null)
    await setLanguage("tr")
  })

  it("bağlantı ve aracı ayırır; adres alan adına iner; kart yoksa etiket yok", () => {
    expect(splitTool("mcp:Web tarayıcısı/browser_navigate")).toEqual({
      system: "Web tarayıcısı",
      tool: "browser_navigate",
    })
    expect(toolText("browser_navigate", { url: "https://nvd.nist.gov/vuln/detail/X" }, "done", "browser")).toBe(
      "Sayfayı açtı: nvd.nist.gov"
    )
    expect(toolText("createJiraIssue", {}, "done")).toBeNull() // katalog kartı bilinmiyor
    expect(toolText("createIssue", {}, "act", "linear", "Create issue")).toBe("Create issue") // sunucunun adı
  })

  it("adımda kart etiketi; onayda ad öbeği; sunucu adı; ham ad", () => {
    expect(stepLabel(step("mcp:Atlassian Cloud/searchJiraIssuesUsingJql", jira))).toBe("Jira'da kayıt aradı")
    expect(stepLabel(step("mcp:Atlassian Cloud/createJiraIssue", { ...jira, pending: true }))).toBe(
      "Onayını istedi: Jira'da kayıt açma"
    )
    expect(stepLabel(step("mcp:Linear/createIssue", { catalog: "linear", title: "Create issue" }))).toBe("Create issue")
    expect(stepLabel(step("mcp:İK/izin_bakiyesi"))).toBe("Bağlı sistemi sorguladı: İK · izin_bakiyesi")
  })

  it("İngilizcede katalogdaki çeviri; çevirisi yoksa Türkçesi; alan adı karttan sonra ortaktan", async () => {
    await setLanguage("en")
    expect(stepLabel(step("mcp:Atlassian Cloud/createJiraIssue", jira))).toBe("Created a Jira issue")
    expect(toolText("createJiraIssue", {}, "act", "atlassian-cloud")).toBe("Jira'da kayıt açma")
    expect(fieldLabel("projectKey", "atlassian-cloud")).toBe("Project")
    expect(fieldLabel("summary", "linear")).toBe("Title")
    expect(fieldLabel("projectKey")).toBeNull()
  })

  it("etiketler yüklenmeden ekran çalışır: ham ad", () => {
    setToolLabels(null)
    expect(stepLabel(step("mcp:Atlassian Cloud/createJiraIssue", jira))).toBe(
      "Bağlı sistemi sorguladı: Atlassian Cloud · createJiraIssue"
    )
  })
})
