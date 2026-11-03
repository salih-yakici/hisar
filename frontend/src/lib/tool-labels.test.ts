import { afterEach, describe, expect, it } from "vitest"
import { stepLabel } from "@/components/shared/chat/steps"
import { setLanguage } from "@/lib/i18n"
import { splitTool, toolText } from "./tool-labels"

const step = (tool: string, args: Record<string, unknown> = {}, extra = {}) => ({
  tool,
  arguments: args,
  ok: true,
  ...extra,
})

describe("araç adları", () => {
  afterEach(async () => {
    await setLanguage("tr")
  })

  it("bağlantı ve aracı ayırır; adres alan adına iner", () => {
    expect(splitTool("mcp:Web tarayıcısı/browser_navigate")).toEqual({
      system: "Web tarayıcısı",
      tool: "browser_navigate",
    })
    expect(toolText("browser_navigate", { url: "https://nvd.nist.gov/vuln/detail/CVE-2024-21762" }, "done")).toBe(
      "Sayfayı açtı: nvd.nist.gov"
    )
    expect(toolText("browser_navigate", {}, "done")).toBeNull()
    expect(toolText("bilinmeyenArac", {}, "done")).toBeNull()
  })

  it("adımda okunur ad; onayda ad öbeği; bilinmeyende sistem · araç", () => {
    expect(stepLabel(step("mcp:Atlassian Cloud/searchJiraIssuesUsingJql"))).toBe("Jira'da kayıt aradı")
    expect(stepLabel(step("mcp:Atlassian Cloud/createJiraIssue", {}, { pending: true }))).toBe(
      "Onayını istedi: Jira'da kayıt açma"
    )
    expect(stepLabel(step("mcp:Web tarayıcısı/browser_click", { element: "Ara düğmesi" }))).toBe("Tıkladı: Ara düğmesi")
    expect(stepLabel(step("mcp:İK/izin_bakiyesi"))).toBe("Bağlı sistemi sorguladı: İK · izin_bakiyesi")
  })

  it("İngilizcede çevrilir", async () => {
    await setLanguage("en")
    expect(stepLabel(step("mcp:Atlassian Cloud/jira_create_issue"))).toBe("Created a Jira issue")
    expect(stepLabel(step("mcp:Web tarayıcısı/browser_navigate", { url: "https://www.cisa.gov/kev" }))).toBe(
      "Opened page: www.cisa.gov"
    )
  })
})
