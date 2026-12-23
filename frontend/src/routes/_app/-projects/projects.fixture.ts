/** Proje sayfası testlerinin ortak verisi: kurum, iki proje, projede bir sohbet ve sahte uçlar. */
import { me, type Routes } from "@/test/app-router"

export const MEMBER = me(["conversations.chat.use"])
export const PID = "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f601"
const PID2 = "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f602"
export const CID = "7b0e6c1a-2f4d-4a8e-9c3b-5d6e7f809a1b"
export const limits = (over: Record<string, number> = {}) => ({
  chat_attachments_per_message: 3,
  voice_call_retention_days: 30,
  projects_per_user: 20,
  project_instructions_chars: 20000,
  project_prompts_max: 20,
  ...over,
})
export const TENANT = {
  id: "t1",
  name: "Örnek A.Ş.",
  slug: "ornek",
  general_assistant: true,
  question_insights: false,
  limits: limits(),
  timezone: "UTC",
}
export const GENERAL = { enabled: true, instructions: "", code_exec: false, file_upload: false, documents: false }
export const project = (over: Record<string, unknown> = {}) => ({
  id: PID,
  name: "Çeyrek satış raporu",
  instructions: "Cevaplarını yönetim kurulu diliyle yaz.\nTabloları bölge sırasıyla ver.",
  conversation_count: 1,
  created_at: "2026-12-18T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  ...over,
})
const SECOND = project({ id: PID2, name: "Tedarikçi sözleşmeleri", instructions: "", conversation_count: 0 })
const CONVERSATION = {
  id: CID,
  title: "Bölge bazında düşüşün nedenleri",
  target_kind: "general",
  target_id: null,
  target_name: "Genel asistan",
  message_count: 2,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  project_id: PID,
}
const prompt = (id: string, name: string, body: string) => ({
  id,
  name,
  body,
  created_at: "2026-12-21T09:00:00Z",
  updated_at: "2026-12-21T09:00:00Z",
})
export const PROMPTS = [
  prompt("9d1c2b4a-5d6e-4f70-8a91-b2c3d4e5f601", "Bölge özeti", "[Dönem] satışlarını bölge bölge özetle."),
  prompt("9d1c2b4a-5d6e-4f70-8a91-b2c3d4e5f602", "Risk listesi", "Ekteki raporun üç riskini yaz."),
]
const DETAIL = {
  conversation: CONVERSATION,
  messages: [
    { role: "user", content: "Düşüş neden?", seq: 1, sources: [], created_at: null },
    { role: "assistant", content: "İki bölgede satış geriledi.", seq: 2, sources: [], created_at: null },
  ],
}

export const routes = (over: Routes = {}): Routes => ({
  "/tenants/me": TENANT,
  "/assistants": [],
  "/conversations": [CONVERSATION],
  "/tenants/me/general-assistant": GENERAL,
  "/projects": [project(), SECOND],
  [`/projects/${PID}`]: project(),
  [`/projects/${PID}/prompts`]: PROMPTS,
  [`/conversations/${CID}`]: DETAIL,
  ...over,
})
/** Proje ucuna istek atıldı mı (kapalı kurumda atılmaz) */
export const asksProjects = (fetch: { mock: { calls: unknown[][] } }) =>
  fetch.mock.calls.some(([url]) => /\/projects(\/|$|\?)/.test(String(url)))
/** Yayımlı asistan (genel sohbet kapalı kurumda dönüş hedefi) */
const ASSISTANT = {
  id: "a1",
  slug: "hukuk",
  name: "Hukuk asistanı",
  description: null,
  avatar: null,
  published_version: 1,
  code_exec: false,
  voice: false,
  example_questions: [],
}
export const generalOff = (over: Routes = {}): Routes =>
  routes({ "/tenants/me": { ...TENANT, general_assistant: false }, "/assistants": [ASSISTANT], ...over })
