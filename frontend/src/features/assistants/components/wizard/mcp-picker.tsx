/** Bağlı sistemler (MCP) seçimi ve API'de yazma kipi (ADR-021, ADR-046). */
import { useState } from "react"
import { Controller, useWatch } from "react-hook-form"
import { Link } from "@tanstack/react-router"
import { PlugIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { cn } from "cn"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Switch } from "@/components/ui/switch"
import { useMcpConnections } from "@/features/assistants/hooks/use-assistants"
import {
  CapabilitySection,
  SearchField,
  ToggleCard,
  matchesQuery,
} from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"

/**
 * Bağlı sistemler (ADR-021): onaylı ve en az bir aracı açık bağlantılar. Seçilenlerde onaylı yazma aracı varsa
 * "Onaylı yazma" anahtarı (ADR-040): açıksa asistan yazma araçlarını sohbette kullanıcı onayıyla çalıştırır.
 */
export function McpPicker({ form }: { form: Form }) {
  const connections = useMcpConnections()
  const { t } = useTranslation()
  const usable = (connections.data ?? []).filter(
    (c) => c.status === "approved" && (c.enabled_tools.length > 0 || (c.write_tools?.length ?? 0) > 0)
  )
  const chosen = useWatch({ control: form.control, name: "mcp" })
  const writeTools = usable.filter((c) => chosen.includes(c.slug)).flatMap((c) => c.write_tools ?? [])
  // Çok bağlantılı kurum (ADR-048): arama + seçilenler üstte
  const [query, setQuery] = useState("")
  const shown = [...usable]
    .filter((c) => chosen.includes(c.slug) || matchesQuery(query, c.name, ...c.enabled_tools, ...(c.write_tools ?? [])))
    .sort((a, b) => Number(chosen.includes(b.slug)) - Number(chosen.includes(a.slug)))
  // Başlık özeti (ATA): seçilen bağlantıların adı; listede olmayan (onayı kalkmış) bağlantı kimliğiyle
  const names = chosen.map((slug) => (connections.data ?? []).find((c) => c.slug === slug)?.name ?? slug)
  return (
    <CapabilitySection
      id="capability-mcp"
      icon={PlugIcon}
      title={t("Bağlı sistemler (MCP)")}
      summary={names.length ? names.join(", ") : t("Seçilmedi")}
      count={String(chosen.length)}
      error={form.formState.errors.mcp?.message}
    >
      {connections.isPending ? (
        <LoadingSkeleton rows={1} />
      ) : connections.isError ? (
        <InlineError error={connections.error} />
      ) : usable.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          <Trans
            i18nKey="Onaylı bir bağlantın yok. <link>Araçlar sayfasından</link> (yeni sekmede açılır) İK, ERP gibi sistemlerini bağla; buraya dönünce listede görünür."
            components={{
              link: (
                <Link
                  to="/tools"
                  target="_blank"
                  rel="noopener"
                  className="text-primary underline-offset-2 hover:underline"
                />
              ),
            }}
          />
        </p>
      ) : (
        <Controller
          control={form.control}
          name="mcp"
          render={({ field }) => (
            <div className="flex flex-col gap-3">
              {usable.length > 6 && (
                <SearchField
                  label={t("Bağlı sistemlerde ara")}
                  placeholder={t("Sistem ya da araç adıyla ara")}
                  value={query}
                  onChange={setQuery}
                />
              )}
              <p className="text-xs text-muted-foreground">
                {t(
                  "Birden çok sistem seçebilirsin: asistan her soruda yalnızca soruyla ilgili araçları görür, gerekirse diğerlerini kendisi arar."
                )}
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                {shown.map((c) => (
                  <ToggleCard
                    key={c.slug}
                    checked={field.value.includes(c.slug)}
                    onChange={(on) =>
                      field.onChange(on ? [...field.value, c.slug] : field.value.filter((v) => v !== c.slug))
                    }
                    title={c.name}
                    body={[
                      c.enabled_tools.length &&
                        t("{{count}} okuma aracı: {{tools}}", {
                          count: c.enabled_tools.length,
                          tools: c.enabled_tools.join(", "),
                        }),
                      c.write_tools?.length &&
                        t("{{count}} onaylı yazma aracı: {{tools}}", {
                          count: c.write_tools.length,
                          tools: c.write_tools.join(", "),
                        }),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  />
                ))}
              </div>
            </div>
          )}
        />
      )}
      {writeTools.length > 0 && (
        <Controller
          control={form.control}
          name="mcp_write"
          render={({ field }) => (
            <div className="mt-4 flex items-start justify-between gap-4 rounded-lg border border-warning/30 bg-warning/5 p-3">
              <div className="flex min-w-0 flex-col gap-1">
                <label htmlFor="wz-mcp-write" className="text-sm font-medium">
                  {t("Onaylı yazma")}
                </label>
                <p id="wz-mcp-write-description" className="text-label break-words text-muted-foreground">
                  {t(
                    "Asistan şu araçlarla değişiklik yapabilir: {{tools}}. Her işlemden önce sohbette ne yapacağını gösterir; kullanıcı onaylamazsa hiçbir şey yazılmaz. API'de aşağıdaki seçimle, gömülü pencerede Sitene göm ayarıyla açılır.",
                    { tools: writeTools.join(", ") }
                  )}
                </p>
              </div>
              <Switch
                id="wz-mcp-write"
                aria-describedby="wz-mcp-write-description"
                checked={field.value}
                onCheckedChange={field.onChange}
              />
            </div>
          )}
        />
      )}
      {writeTools.length > 0 && <ApiWritePicker form={form} writeTools={writeTools} />}
    </CapabilitySection>
  )
}
/** API'de yazma (ADR-046): onaylı yazma açıkken, uygulamanın API'den çağırdığı asistan için ayrı karar. */
function ApiWritePicker({ form, writeTools }: { form: Form; writeTools: string[] }) {
  const { t } = useTranslation()
  const enabled = useWatch({ control: form.control, name: "mcp_write" })
  const mode = useWatch({ control: form.control, name: "api_write" })
  if (!enabled) return null
  const options = [
    { value: "off" as const, label: t("Kapalı"), help: t("API'den çağrıldığında yazma araçları verilmez.") },
    {
      value: "approve" as const,
      label: t("Onaylı"),
      help: t("Çalıştırma durur, uygulaman işlemi onaylar ya da reddeder (requires_action)."),
    },
    {
      value: "auto" as const,
      label: t("Listede otomatik"),
      help: t("Seçtiğin araçlar onaysız çalışır; diğerleri onay ister. Her işlem denetim kaydına yazılır."),
    },
  ]
  return (
    <fieldset className="mt-3 flex flex-col gap-2 rounded-lg border p-3">
      <legend className="px-1 text-sm font-medium">{t("API'de yazma")}</legend>
      <Controller
        control={form.control}
        name="api_write"
        render={({ field }) => (
          <div className="grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label={t("API'de yazma")}>
            {options.map((o) => (
              <label
                key={o.value}
                className={cn(
                  "flex cursor-pointer flex-col gap-0.5 rounded-md border p-2 text-sm has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
                  field.value === o.value ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
                )}
              >
                <span className="flex items-center gap-2 font-medium">
                  <input
                    type="radio"
                    name="api_write"
                    className="accent-[var(--primary)]"
                    checked={field.value === o.value}
                    onChange={() => field.onChange(o.value)}
                  />
                  {o.label}
                </span>
                <span className="text-xs text-muted-foreground">{o.help}</span>
              </label>
            ))}
          </div>
        )}
      />
      {mode === "auto" && (
        <Controller
          control={form.control}
          name="api_auto_tools"
          render={({ field }) => (
            <div className="flex flex-col gap-1.5">
              <span className="text-label text-warning">
                {t(
                  "Otomatik araçlar insan onayı olmadan dış sistemde değişiklik yapar; yalnızca düşük riskli olanları seç."
                )}
              </span>
              <div className="flex flex-wrap gap-3">
                {writeTools.map((tool) => (
                  <label key={tool} className="flex items-center gap-2 font-mono text-label">
                    <input
                      type="checkbox"
                      className="accent-[var(--primary)]"
                      checked={field.value.includes(tool)}
                      onChange={(e) =>
                        field.onChange(
                          e.target.checked ? [...field.value, tool] : field.value.filter((x) => x !== tool)
                        )
                      }
                    />
                    {tool}
                  </label>
                ))}
              </div>
              {form.formState.errors.api_auto_tools?.message && (
                <InlineError className="text-xs">{t(form.formState.errors.api_auto_tools.message)}</InlineError>
              )}
            </div>
          )}
        />
      )}
    </fieldset>
  )
}
