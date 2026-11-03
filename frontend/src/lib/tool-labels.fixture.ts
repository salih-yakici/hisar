/** Testler için katalog etiketlerinin küçük bir kopyası (catalog/mcp/catalog.yaml › labels). */
import type { ToolLabels } from "./tool-labels"

export const TOOL_LABELS: ToolLabels = {
  fields: {
    summary: { tr: "Başlık", en: "Title" },
    description: { tr: "Açıklama", en: "Description" },
    priority: { tr: "Öncelik", en: "Priority" },
    additional_fields: { tr: "Ek alanlar", en: "Additional fields" },
  },
  technical: ["cloudId", "target"],
  cards: {
    browser: {
      tools: {
        browser_navigate: {
          done: { tr: "Sayfayı açtı: {{value}}", en: "Opened page: {{value}}" },
          act: { tr: "Sayfayı açma: {{value}}", en: "Open page: {{value}}" },
          arg: "url",
        },
        browser_click: {
          done: { tr: "Tıkladı: {{value}}", en: "Clicked: {{value}}" },
          act: { tr: "Tıklama: {{value}}", en: "Click: {{value}}" },
          arg: "element",
        },
      },
      fields: {},
    },
    "atlassian-cloud": {
      tools: {
        searchJiraIssuesUsingJql: {
          done: { tr: "Jira'da kayıt aradı", en: "Searched Jira issues" },
          act: { tr: "Jira'da kayıt arama", en: "Search Jira issues" },
        },
        createJiraIssue: {
          done: { tr: "Jira'da kayıt açtı", en: "Created a Jira issue" },
          act: { tr: "Jira'da kayıt açma" },
        },
      },
      fields: { projectKey: { tr: "Proje", en: "Project" } },
    },
  },
}
