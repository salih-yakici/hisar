import { ExternalLinkIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { k } from "@/lib/i18n"
import { useOpsTools } from "../hooks"

/** Açıklamalar burada (çeviri anahtarı); sunucu yalnızca hangi aracın hangi adreste olduğunu söyler. */
const DESCRIPTIONS: Record<string, string> = {
  grafana: k("Panolar, loglar, alarmlar — sistem ve kurum ayrıntısı"),
  litellm: k("Model geçidi: takımlar, anahtarlar, harcama kayıtları"),
  langfuse: k("Model çağrısı izleri (içerik yok)"),
  keycloak: k("Kimlik yönetimi (her işlem alarm üretir)"),
  prometheus: k("Ham metrikler ve hedef durumu"),
  alertmanager: k("Etkin alarmlar ve susturmalar"),
  mailpit: k("Yerel e-posta kutusu (yalnızca geliştirme)"),
}

/** Platform bileşenlerine bağlantılar (yeni sekme). Adresler yapılandırmadan (OPS_LINK_*); sunucuda VPN / tünel. */
export function ToolsPanel() {
  const { t } = useTranslation()
  const tools = useOpsTools()
  if (tools.isPending) return <LoadingSkeleton rows={4} />
  if (tools.isError) return <ErrorState error={tools.error} onRetry={() => tools.refetch()} />
  if (tools.data.length === 0)
    return <EmptyState description={t("Bağlantı tanımlı değil. Sunucuda .env içinde OPS_LINK_* adreslerini ver.")} />
  return (
    <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-label={t("Araçlar")}>
      {tools.data.map((tool) => (
        <li key={tool.key}>
          <a
            href={tool.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex h-full flex-col gap-2 rounded-xl border bg-card p-5 shadow-xs transition-colors duration-150 outline-none hover:border-primary/50 focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <span className="flex items-center justify-between gap-2 font-semibold">
              {tool.name}
              <ExternalLinkIcon aria-hidden className="size-4 text-muted-foreground" />
            </span>
            <span className="text-sm text-muted-foreground">
              {DESCRIPTIONS[tool.key] ? t(DESCRIPTIONS[tool.key]) : tool.description}
            </span>
            <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
              {tool.url}
            </span>
            <span className="sr-only">{t("(yeni sekmede açılır)")}</span>
          </a>
        </li>
      ))}
    </ul>
  )
}
