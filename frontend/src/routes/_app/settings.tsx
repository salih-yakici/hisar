import { createFileRoute, redirect } from "@tanstack/react-router"
import { z } from "zod"
import { SettingsPage } from "./-settings/settings-page"
import { SETTINGS_SECTIONS, type SettingsSection } from "@/app/settings-index"

const SECTION_IDS = SETTINGS_SECTIONS.map((s) => s.id) as [SettingsSection, ...SettingsSection[]]
const searchSchema = z.object({
  // "security": eski Ayarlar › Güvenlik bağlantısı, Koruma sayfasına yönlenir
  section: z
    .enum([...SECTION_IDS, "security"])
    .optional()
    .catch(undefined),
  q: z.string().max(100).optional().catch(undefined),
  // Erişim geçmişi süzgeçleri (EG): bağlantıyla paylaşılır
  historyUser: z.string().uuid().optional().catch(undefined),
  historyRole: z.string().max(40).optional().catch(undefined),
  historyGroup: z.string().max(200).optional().catch(undefined),
  historySince: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/)
    .optional()
    .catch(undefined),
})

export const Route = createFileRoute("/_app/settings")({
  validateSearch: searchSchema,
  beforeLoad: ({ search, location }) => {
    if (search.section === "security")
      throw redirect({ to: "/guardrails", hash: location.hash || undefined, replace: true })
  },
  component: SettingsPage,
})
