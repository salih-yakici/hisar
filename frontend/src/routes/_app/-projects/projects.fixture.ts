/** Proje sayfası testlerinin ortak verisi: kurum, iki proje, projede bir sohbet ve sahte uçlar. */
import { vi } from "vitest"

import { me, stubApi, type Routes } from "@/test/app-router"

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
  project_shares_max: 50,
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
  access: "owner",
  owner_email: "ayse@ornek.com",
  sharing: { users: 0, groups: 0, everyone: false },
  can_leave: false,
  version: 4,
  ...over,
})
const SECOND = project({ id: PID2, name: "Tedarikçi sözleşmeleri", instructions: "", conversation_count: 0 })
/** Başkasının projesi, listedeki hâliyle (`ProjectCardOut`) */
export const card = (over: Record<string, unknown> = {}) => ({
  id: "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f603",
  name: "Bayi görüşmeleri",
  summary: "Bayilere resmi yaz.",
  owner_email: "can.yildiz@ornek.com",
  access: "edit",
  can_leave: true,
  updated_at: "2026-12-19T09:00:00Z",
  ...over,
})
export const ORG_CARD = card({
  id: "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f604",
  name: "Marka dili",
  access: "view",
  can_leave: false,
})
/** `GET /projects/shared?scope=`: iki sekmenin yanıtı */
export const sharedLists = (shared: unknown, org: unknown) => (url: URL) =>
  url.searchParams.get("scope") === "org" ? org : shared
export const page = (...items: unknown[]) => ({ items, truncated: false })
export const CONVERSATION = {
  id: CID,
  title: "Bölge bazında düşüşün nedenleri",
  target_kind: "general",
  target_id: null,
  target_name: "Genel asistan",
  message_count: 2,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  project_id: PID,
  project_name: "Çeyrek satış raporu",
  project_lost: false,
}
/** Projesine erişimi kalkan sohbet: kimlik ve ad boş (docs/03 › Erişimin kalkması) */
export const LOST = { ...CONVERSATION, project_id: null, project_name: null, project_lost: true }
const prompt = (id: string, name: string, body: string) => ({
  id,
  name,
  body,
  created_at: "2026-12-21T09:00:00Z",
  updated_at: "2026-12-21T09:00:00Z",
  version: 1,
})
export const PROMPTS = [
  prompt("9d1c2b4a-5d6e-4f70-8a91-b2c3d4e5f601", "Bölge özeti", "[Dönem] satışlarını bölge bölge özetle."),
  prompt("9d1c2b4a-5d6e-4f70-8a91-b2c3d4e5f602", "Risk listesi", "Ekteki raporun üç riskini yaz."),
]
export const DETAIL = {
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
  "/projects/shared": sharedLists(page(card()), page(ORG_CARD)),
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

interface Call {
  method: string
  path: string
  body: unknown
}
/** Okumalar `stubApi`'den; yazmalar (POST / PATCH / DELETE) kaydedilir ve `reply` ile cevaplanır. */
export function stubWrites(reads: Routes, reply: (call: Call) => { status: number; body?: unknown }) {
  const calls: Call[] = []
  const fetch = stubApi(reads)
  const read = fetch.getMockImplementation()
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return read?.(url)
    const call: Call = {
      method: init.method,
      path: url.replace(/^.*\/api/, ""),
      body: init.body ? JSON.parse(String(init.body)) : undefined,
    }
    calls.push(call)
    const { status, body } = reply(call)
    return Promise.resolve(
      new Response(status === 204 ? null : JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      })
    )
  })
  return calls
}
