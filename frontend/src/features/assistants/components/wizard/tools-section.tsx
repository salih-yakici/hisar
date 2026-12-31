/** Yetenekler › Araçlar (ARC): asistanın kullanabildiği her şey tek kartta: bağlı sistemler ve yerleşik araçlar, tek
 * arama. Belge araçları ve arama kipi Bilgi tabanı adımında (K1, `document-tools.tsx`); `tools` alanının hatası (araç
 * sınırı, belge araçları dahil) burada görünür. */
import { type ReactNode, useState } from "react"
import { useWatch } from "react-hook-form"
import { CalculatorIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { ApiWritePicker } from "@/features/assistants/components/wizard/api-write-picker"
import { BrowserCard } from "@/features/assistants/components/wizard/browser-card"
import { CodeExecCard } from "@/features/assistants/components/wizard/code-exec-card"
import { PresentationCard } from "@/features/assistants/components/wizard/presentation-card"
import { shownSystems, SystemRows } from "@/features/assistants/components/wizard/system-rows"
import { ToolRow } from "@/features/assistants/components/wizard/tool-row"
import { WebSearchCard } from "@/features/assistants/components/wizard/web-search-card"
import { type Form, matchesQuery, SearchField } from "@/features/assistants/components/wizard/wizard-parts"
import { useMcpConnections } from "@/features/assistants/hooks/use-assistants"
import { writableSystems } from "@/features/assistants/write-connections"
import { CALCULATE_TOOLS } from "@/lib/builtin-tools"
import type { McpConnection } from "@/lib/mcp-connections/types"

/** Araç bağlama rota katmanından gelir (bağlantı formları ve sağlık başka özelliğin). */
export type ToolSource = {
  /** Yeni araç bağlama panelini açar; izni olmayana verilmez */
  onAdd?: () => void
  /** Çalışmayan sistemin rozeti */
  health?: (connection: McpConnection) => ReactNode
}

export type ToolsSectionProps = {
  form: Form
  toolSource?: ToolSource
  codeExecAvailable?: boolean
  browserAvailable?: boolean
  browserNoDomains?: boolean
  webSearchAvailable?: boolean
  presentationsAvailable?: boolean
  canManagePresentations?: boolean
}

export function ToolsSection({ toolSource, ...props }: ToolsSectionProps) {
  const { form } = props
  const { t } = useTranslation()
  const [query, setQuery] = useState("")
  const connections = useMcpConnections()
  const v = useWatch({ control: form.control, compute: (x) => x })
  const { errors } = form.formState
  const systems = shownSystems(connections.data ?? [], v.mcp, query)
  const builtins = useBuiltinRows(props).filter((r) => matchesQuery(query, r.name))
  const writable = writableSystems(v)
  const writeTools = (connections.data ?? [])
    .filter((c) => writable.includes(c.slug))
    .flatMap((c) => c.write_tools ?? [])
  // Açık yazma aracı kalmasa da otomatik kip görünür: listede kalan eski ad kaydı engeller
  const showApiWrite = !!connections.data && writable.length > 0 && (writeTools.length > 0 || v.api_write === "auto")
  const showSystems = !connections.data || systems.length > 0 || !query.trim()
  // Otomatik araç hatası kendi kutusunda yazar; arama kutuyu gizlediyse burada
  const hiddenAutoError = showSystems && showApiWrite ? undefined : errors.api_auto_tools
  return (
    <section aria-labelledby="capability-tool" className="rounded-xl border bg-card">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 pt-4 sm:px-5">
        <div className="flex flex-col gap-0.5">
          <h3 id="capability-tool" className="text-base font-semibold">
            {t("Araçlar")}
          </h3>
          <p className="text-label text-muted-foreground">{t("Bu asistan neleri kullanabilsin?")}</p>
        </div>
        {toolSource?.onAdd && (
          <Button type="button" variant="outline" size="sm" onClick={toolSource.onAdd}>
            <PlusIcon aria-hidden /> {t("Yeni araç bağla")}
          </Button>
        )}
      </div>
      <div className="flex flex-col gap-2 px-4 py-3 sm:px-5">
        <SearchField
          label={t("Araçlarda ara")}
          placeholder={t("Araç ya da işlem ara")}
          value={query}
          onChange={setQuery}
        />
        {[errors.tools, errors.mcp, errors.mcp_write_connections, hiddenAutoError]
          .map((e) => e?.message)
          .map(
            (message) =>
              message && (
                <InlineError data-invalid tabIndex={-1} key={message}>
                  {t(message)}
                </InlineError>
              )
          )}
      </div>
      {showSystems && (
        <div role="group" aria-labelledby="wz-systems">
          <GroupTitle id="wz-systems" title={t("Bağlı sistemler")} />
          {connections.isPending ? (
            <div className="px-4 pb-4 sm:px-5">
              <LoadingSkeleton rows={2} />
            </div>
          ) : connections.isError ? (
            <div className="px-4 pb-4 sm:px-5">
              <ErrorState error={connections.error} onRetry={() => void connections.refetch()} />
            </div>
          ) : systems.length > 0 ? (
            <SystemRows form={form} connections={connections.data} shown={systems} health={toolSource?.health} />
          ) : (
            <p className="px-4 pb-4 text-sm text-muted-foreground sm:px-5">
              {toolSource?.onAdd
                ? t("Bağlı sistemin yok. “Yeni araç bağla” ile İK, ERP ya da destek sistemini bağla.")
                : t("Bağlı sistem yok. Kurum yöneticisi Araçlar sayfasından bağlayınca burada görünür.")}
            </p>
          )}
          {showApiWrite && (
            <div className="border-t px-4 pt-1 pb-4 sm:px-5">
              <ApiWritePicker form={form} writeTools={writeTools} />
            </div>
          )}
        </div>
      )}
      {builtins.length > 0 && (
        <div role="group" aria-labelledby="wz-builtins">
          <GroupTitle id="wz-builtins" title={t("Yerleşik")} />
          {builtins.map((r) => r.row)}
          <p className="border-t px-4 py-3 text-xs text-muted-foreground sm:px-5">
            {t("Belge araçları (Dokümanlarda ara, listele, oku) ve arama kipi Bilgi tabanı adımında.")}
          </p>
        </div>
      )}
      {!showSystems && builtins.length === 0 && (
        <p className="border-t px-4 py-4 text-sm text-muted-foreground sm:px-5">{t("Eşleşen araç yok.")}</p>
      )}
    </section>
  )
}

function GroupTitle({ id, title }: { id: string; title: string }) {
  return (
    <h4 id={id} className="px-4 pt-3 pb-2 text-sm font-semibold sm:px-5">
      {title}
    </h4>
  )
}

/** Yerleşik satırlar; `name` arama içindir. */
function useBuiltinRows({
  form,
  codeExecAvailable = true,
  browserAvailable = false,
  browserNoDomains = false,
  webSearchAvailable = false,
  presentationsAvailable = false,
  canManagePresentations = false,
}: Omit<ToolsSectionProps, "toolSource">): { name: string; row: ReactNode }[] {
  const { t } = useTranslation()
  const tools = useWatch({ control: form.control, name: "tools" })
  const toggle = (name: string, on: boolean) =>
    form.setValue("tools", on ? [...tools, name] : tools.filter((x) => x !== name), {
      shouldDirty: true,
      shouldValidate: form.formState.isSubmitted,
    })
  return [
    ...CALCULATE_TOOLS.map((tool) => ({
      name: t(tool.label),
      row: (
        <ToolRow
          key={tool.name}
          id={`wz-tool-${tool.name}`}
          icon={CalculatorIcon}
          title={t(tool.label)}
          help={t(tool.help)}
          checked={tools.includes(tool.name)}
          onChange={(on) => toggle(tool.name, on)}
        />
      ),
    })),
    {
      name: t("Kod çalıştırma (sandbox)"),
      row: <CodeExecCard key="code" form={form} available={codeExecAvailable} />,
    },
    { name: t("İnternette ara"), row: <WebSearchCard key="web" form={form} installed={webSearchAvailable} /> },
    {
      name: t("Web tarayıcısı"),
      row: <BrowserCard key="browser" form={form} available={browserAvailable} noDomains={browserNoDomains} />,
    },
    {
      name: t("Sunum hazırla"),
      row: (
        <PresentationCard
          key="presentation"
          form={form}
          installed={presentationsAvailable}
          canManage={canManagePresentations}
        />
      ),
    },
  ]
}
