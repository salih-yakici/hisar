/** Yetenekler › Araçlar › Bağlı sistemler (ADR-021, ARC): sistem seçimi ve sistem başına yazma izni (ADR-040). Onay
 * bekleyen ya da açık işlemi olmayan sistem pasif görünür; seçili kalmışsa kapatılabilir. */
import { type ReactNode, useState } from "react"
import { useWatch } from "react-hook-form"
import { PlugIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { Switch } from "@/components/ui/switch"
import { ToolRow } from "@/features/assistants/components/wizard/tool-row"
import { type Form, matchesQuery } from "@/features/assistants/components/wizard/wizard-parts"
import { withSystem, withWrite, writableSystems, type WriteValues } from "@/features/assistants/write-connections"
import { compareText } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { McpConnection } from "@/lib/mcp-connections/types"

const FIELDS = ["mcp", "mcp_write", "mcp_write_connections", "api_write", "api_auto_tools"] as const

const hasOpenTools = (c: McpConnection) => c.enabled_tools.length > 0 || (c.write_tools?.length ?? 0) > 0
const usable = (c: McpConnection) => c.status === "approved" && hasOpenTools(c)

/** Aramaya uyan sistemler; reddedilen ya da kurulamayan yalnızca seçili kalmışsa. */
export const shownSystems = (connections: readonly McpConnection[], chosen: readonly string[], query: string) =>
  connections.filter(
    (c) =>
      (chosen.includes(c.slug) || (c.status !== "rejected" && c.provision_status !== "failed")) &&
      matchesQuery(query, c.name, ...c.enabled_tools, ...(c.write_tools ?? []))
  )

export function SystemRows({
  form,
  connections,
  shown,
  health,
}: {
  form: Form
  /** Kurumun bütün bağlantıları: yazması kapanan sistemin araçları buradan bulunur */
  connections: readonly McpConnection[]
  shown: readonly McpConnection[]
  /** Çalışmayan sistemin rozeti (rota verir: sağlık bağlantı özelliğinin) */
  health?: (connection: McpConnection) => ReactNode
}) {
  const { t } = useTranslation()
  const v = useWatch({ control: form.control, compute: (x): WriteValues => x })
  const writable = writableSystems(v)
  // Açılışta seçili olan üstte; işaretleyince sıra kaymaz
  const [initial] = useState(v.mcp)
  const rows = [...shown].sort(
    (a, b) => Number(initial.includes(b.slug)) - Number(initial.includes(a.slug)) || compareText(a.name, b.name)
  )
  const apply = (next: WriteValues) => {
    for (const field of FIELDS)
      form.setValue(field, next[field], { shouldDirty: true, shouldValidate: form.formState.isSubmitted })
  }
  return rows.map((c) => {
    const chosen = v.mcp.includes(c.slug)
    const writeTools = c.write_tools ?? []
    const id = `wz-mcp-${c.slug}`
    const help = [
      c.enabled_tools.length > 0 &&
        t("{{count}} okuma aracı: {{tools}}", { count: c.enabled_tools.length, tools: c.enabled_tools.join(", ") }),
      writeTools.length > 0 &&
        t("{{count}} onaylı yazma aracı: {{tools}}", { count: writeTools.length, tools: writeTools.join(", ") }),
    ].filter(Boolean)
    return (
      <ToolRow
        key={c.slug}
        id={id}
        icon={PlugIcon}
        title={c.name}
        help={help.length ? help.join(" · ") : c.url}
        checked={chosen}
        onChange={(on) => apply(withSystem(v, c.slug, on, connections))}
        disabled={!usable(c) && !chosen}
        badges={usable(c) ? health?.(c) : <StatusBadge tone="warning">{t(blockedLabel(c))}</StatusBadge>}
      >
        {chosen && writeTools.length > 0 && (
          <div className="flex items-start gap-3 rounded-lg bg-secondary p-3">
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <span id={`${id}-write-title`} className="text-sm font-medium">
                {t("Yazma işlemlerine izin ver")}
              </span>
              <span id={`${id}-write-help`} className="text-label break-words text-muted-foreground">
                {t("{{tools}}. Her işlemden önce sohbette kullanıcı onaylar.", { tools: writeTools.join(", ") })}
              </span>
            </div>
            <Switch
              className="relative after:absolute after:-inset-3.5"
              aria-label={t("{{name}}: yazma işlemlerine izin ver", { name: c.name })}
              aria-describedby={`${id}-write-help`}
              checked={writable.includes(c.slug)}
              onCheckedChange={(on) => apply(withWrite(v, c.slug, on, connections))}
            />
          </div>
        )}
      </ToolRow>
    )
  })
}

function blockedLabel(c: McpConnection): string {
  if (c.status === "rejected") return k("Reddedildi")
  if (c.provision_status === "failed") return k("Kurulamadı")
  if (c.provision_status === "provisioning") return k("Kuruluyor")
  return c.status === "pending" ? k("Onay bekliyor") : k("Açık işlem yok")
}
