/** Hisar ile gelen araçlar (ARC): liste satırı ve paneli buradan okur. İşlem adları asistan formundakiyle aynı. */
import {
  CalculatorIcon,
  CodeXmlIcon,
  FileTextIcon,
  GlobeIcon,
  type LucideIcon,
  PanelTopIcon,
  PresentationIcon,
} from "lucide-react"

import type { Me } from "@/features/auth/types"
import { useNetworkClosed } from "@/features/sandbox/hooks"
import type { Assistant } from "@/lib/assistants/types"
import { CALCULATE_TOOLS, DOCUMENT_TOOLS, PRESENTATION_TOOL } from "@/lib/builtin-tools"
import { k } from "@/lib/i18n"
import { can } from "@/lib/permissions"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"
import { useWebSearchSettings } from "@/lib/web-search/hooks"

type BuiltinId = "documents" | "calculate" | "code" | "web_search" | "browser" | "presentation"
type Definition = Assistant["definition"]

export interface BuiltinTool {
  id: BuiltinId
  icon: LucideIcon
  /** Çeviri anahtarları */
  name: string
  description: string
  operations: readonly { label: string; write?: boolean }[]
  usedIn: (d: Definition) => boolean
}

const hasAny = (d: Definition, tools: readonly { name: string }[]) => tools.some((x) => d.tools.includes(x.name))

export const BUILTIN_TOOLS: readonly BuiltinTool[] = [
  {
    id: "documents",
    icon: FileTextIcon,
    name: k("Belge araçları"),
    description: k("Bağlı koleksiyonlarda arar, listeler ve okur"),
    operations: DOCUMENT_TOOLS,
    usedIn: (d) => hasAny(d, DOCUMENT_TOOLS),
  },
  {
    id: "calculate",
    icon: CalculatorIcon,
    name: k("Hesapla"),
    description: k("Dört işlem, yüzde ve tarih farkını kesin hesaplar"),
    operations: CALCULATE_TOOLS,
    usedIn: (d) => hasAny(d, CALCULATE_TOOLS),
  },
  {
    id: "code",
    icon: CodeXmlIcon,
    name: k("Kod çalıştırma"),
    description: k("Yalıtılmış alanda Python çalıştırır, dosya üretir"),
    operations: [{ label: k("Kod çalıştır") }],
    usedIn: (d) => d.code_exec ?? false,
  },
  {
    id: "web_search",
    icon: GlobeIcon,
    name: k("İnternette ara"),
    description: k("Web araması yapar, kaynağıyla verir"),
    operations: [{ label: k("İnternette ara") }],
    usedIn: (d) => d.tools.includes(WEB_SEARCH_TOOL),
  },
  {
    id: "browser",
    icon: PanelTopIcon,
    name: k("Web tarayıcısı"),
    description: k("İzin verilen sitelerde sayfa açar ve okur"),
    operations: [
      { label: k("Sayfa aç") },
      { label: k("Sayfayı oku") },
      { label: k("Tıkla, yaz ve form gönder"), write: true },
    ],
    usedIn: (d) => d.browser ?? false,
  },
  {
    id: "presentation",
    icon: PresentationIcon,
    name: k("Sunum hazırla"),
    description: k("Kurum şablonuyla sunum dosyası üretir"),
    operations: [{ label: k("Sunum hazırla") }],
    usedIn: (d) => d.tools.includes(PRESENTATION_TOOL),
  },
]

export type BuiltinAvailability = "on" | "tenant_off" | "not_installed"

/** Aracın bu kurumdaki durumu; `null` = okunamadı ya da yükleniyor (rozet çizilmez, "açık" sanılmaz). */
export function useBuiltinStates(me: Me): Record<BuiltinId, BuiltinAvailability | null> {
  const { features } = me
  const search = useWebSearchSettings(!!features.web_search && can(me, "studio.assistants.view"))
  const networkClosed = useNetworkClosed(features.browser && can(me, "sandbox.domains.view"))
  const limits = useTenantLimits()
  const state = (installed: boolean | null | undefined, allowed: boolean): BuiltinAvailability =>
    !installed ? "not_installed" : allowed ? "on" : "tenant_off"
  return {
    documents: "on",
    calculate: "on",
    code: state(features.code_exec, true),
    web_search: features.web_search && !search.isSuccess ? null : state(features.web_search, !!search.data?.allowed),
    browser: state(features.browser, !networkClosed),
    presentation: state(features.presentations, !!limits.presentations_allowed),
  }
}
