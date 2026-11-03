/**
 * Bağlı sistem araçlarının okunur adları (adım, onay kartı). Anahtar Türkçe metin, çeviri locales'ta (ADR-023);
 * bilinmeyen araç ve alan ham adıyla görünür. Atlassian Cloud (Rovo MCP) ve Data Center (mcp-atlassian) adları,
 * tarayıcı araçları (Playwright MCP).
 */
import { k, translate } from "@/lib/i18n"

/** done: adım (geçmiş zaman); act: onay kartı başlığı (ad öbeği). */
type ToolText = { done: string; act: string }

const TOOLS: Record<string, ToolText> = {
  searchJiraIssuesUsingJql: { done: k("Jira'da kayıt aradı"), act: k("Jira'da kayıt arama") },
  jira_search: { done: k("Jira'da kayıt aradı"), act: k("Jira'da kayıt arama") },
  getJiraIssue: { done: k("Jira kaydını okudu"), act: k("Jira kaydını okuma") },
  jira_get_issue: { done: k("Jira kaydını okudu"), act: k("Jira kaydını okuma") },
  createJiraIssue: { done: k("Jira'da kayıt açtı"), act: k("Jira'da kayıt açma") },
  jira_create_issue: { done: k("Jira'da kayıt açtı"), act: k("Jira'da kayıt açma") },
  editJiraIssue: { done: k("Jira kaydını güncelledi"), act: k("Jira kaydını güncelleme") },
  jira_update_issue: { done: k("Jira kaydını güncelledi"), act: k("Jira kaydını güncelleme") },
  addCommentToJiraIssue: { done: k("Jira kaydına yorum ekledi"), act: k("Jira kaydına yorum ekleme") },
  jira_add_comment: { done: k("Jira kaydına yorum ekledi"), act: k("Jira kaydına yorum ekleme") },
  transitionJiraIssue: { done: k("Jira kaydının durumunu değiştirdi"), act: k("Jira kaydının durumunu değiştirme") },
  jira_transition_issue: {
    done: k("Jira kaydının durumunu değiştirdi"),
    act: k("Jira kaydının durumunu değiştirme"),
  },
  getVisibleJiraProjects: { done: k("Jira projelerine baktı"), act: k("Jira projelerine bakma") },
  searchConfluenceUsingCql: { done: k("Confluence'ta aradı"), act: k("Confluence'ta arama") },
  confluence_search: { done: k("Confluence'ta aradı"), act: k("Confluence'ta arama") },
  getConfluencePage: { done: k("Confluence sayfasını okudu"), act: k("Confluence sayfasını okuma") },
  confluence_get_page: { done: k("Confluence sayfasını okudu"), act: k("Confluence sayfasını okuma") },
  createConfluencePage: { done: k("Confluence sayfası oluşturdu"), act: k("Confluence sayfası oluşturma") },
  confluence_create_page: { done: k("Confluence sayfası oluşturdu"), act: k("Confluence sayfası oluşturma") },
  updateConfluencePage: { done: k("Confluence sayfasını güncelledi"), act: k("Confluence sayfasını güncelleme") },
  confluence_update_page: { done: k("Confluence sayfasını güncelledi"), act: k("Confluence sayfasını güncelleme") },
  browser_navigate_back: { done: k("Önceki sayfaya döndü"), act: k("Önceki sayfaya dönme") },
  browser_snapshot: { done: k("Sayfayı okudu"), act: k("Sayfayı okuma") },
  browser_wait_for: { done: k("Sayfanın yüklenmesini bekledi"), act: k("Sayfayı bekleme") },
  browser_tabs: { done: k("Sekmelere baktı"), act: k("Sekme işlemi") },
  browser_fill_form: { done: k("Formu doldurdu"), act: k("Formu doldurma") },
  browser_handle_dialog: { done: k("Açılan pencereyi yanıtladı"), act: k("Açılan pencereyi yanıtlama") },
}

/** Bağımsız değişkeni adın içinde olan tarayıcı araçları: "Sayfayı açtı: nvd.nist.gov". */
const BROWSER_WITH_ARG: Record<string, { done: string; act: string; arg: string }> = {
  browser_navigate: { done: k("Sayfayı açtı: {{value}}"), act: k("Sayfayı açma: {{value}}"), arg: "url" },
  browser_click: { done: k("Tıkladı: {{value}}"), act: k("Tıklama: {{value}}"), arg: "element" },
  browser_type: { done: k("Yazdı: {{value}}"), act: k("Yazma: {{value}}"), arg: "element" },
  browser_select_option: { done: k("Seçti: {{value}}"), act: k("Seçme: {{value}}"), arg: "element" },
  browser_press_key: { done: k("Tuşa bastı: {{value}}"), act: k("Tuşa basma: {{value}}"), arg: "key" },
}

/** `mcp:<bağlantı>/<araç>` → (bağlantı, araç). */
export function splitTool(step: string): { system: string; tool: string } {
  const rest = step.startsWith("mcp:") ? step.slice(4) : step
  const cut = rest.lastIndexOf("/")
  return cut < 0 ? { system: "", tool: rest } : { system: rest.slice(0, cut), tool: rest.slice(cut + 1) }
}

function host(value: string): string {
  try {
    return new URL(value).host || value
  } catch {
    return value
  }
}

/** Okunur ad; bilinmeyen araçta null (çağıran ham adı gösterir). */
export function toolText(tool: string, args: Record<string, unknown>, form: "done" | "act"): string | null {
  const known = TOOLS[tool]
  if (known) return translate(known[form])
  const withArg = BROWSER_WITH_ARG[tool]
  if (!withArg) return null
  const raw = args[withArg.arg]
  if (typeof raw !== "string" || !raw.trim()) return null
  const value = withArg.arg === "url" ? host(raw) : raw.trim().slice(0, 80)
  return translate(withArg[form], { value })
}

/** Onay kartı alanları: başlık, biçimli metin, okunur etiket; teknik alanlar katlanır. */
export const HEADLINE_FIELDS = ["summary", "title"]
export const RICH_FIELDS = ["description", "body", "commentBody", "comment", "content"]
export const TECHNICAL_FIELDS = ["cloudId", "cloud_id", "target", "contentFormat", "content_format", "slowly"]

const FIELDS: Record<string, string> = {
  summary: k("Başlık"),
  title: k("Başlık"),
  description: k("Açıklama"),
  body: k("İçerik"),
  content: k("İçerik"),
  comment: k("Yorum"),
  commentBody: k("Yorum"),
  projectKey: k("Proje"),
  project_key: k("Proje"),
  issueTypeName: k("Kayıt türü"),
  issue_type: k("Kayıt türü"),
  issueIdOrKey: k("Kayıt"),
  issue_key: k("Kayıt"),
  priority: k("Öncelik"),
  assignee: k("Atanan"),
  assignee_account_id: k("Atanan"),
  labels: k("Etiketler"),
  transition: k("Yeni durum"),
  spaceId: k("Confluence alanı"),
  space_key: k("Confluence alanı"),
  parentId: k("Üst sayfa"),
  url: k("Adres"),
  element: k("Öğe"),
  text: k("Metin"),
  fields: k("Alanlar"),
  values: k("Seçenekler"),
  key: k("Tuş"),
  additional_fields: k("Ek alanlar"),
}

export function fieldLabel(name: string): string | null {
  return FIELDS[name] ? translate(FIELDS[name]) : null
}
