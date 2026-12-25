/** Araçlar penceresi: okuma / onaylı yazma araçlarını aç-kapat (ADR-040, dört göz ADR-052). */
import { useState } from "react"
import type { ReactNode } from "react"
import { PencilLineIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { toast } from "sonner"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { ApiError } from "@/lib/api-error"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { numberFormat } from "@/lib/format"
import {
  useConnectionImpact,
  useFreshConnection,
  useMcpCatalog,
  useMcpTools,
  useUpdateContext,
  useUpdateTools,
} from "../../hooks/use-mcp"
import type { McpConnection } from "../../types"
import { AffectedAssistants } from "../affected-assistants"
import { ContextField } from "./connect-form"
import { InlineError } from "@/components/shared/inline-error"

type Props = { connection: McpConnection; onDone: () => void }

/** Pencere sunucunun güncel listesiyle başlar: kaydetmek listenin tamamını yazar, eski kopya arada kapatılanı açardı. */
export function ToolsForm({ connection, onDone }: Props) {
  const { t } = useTranslation()
  const now = useFreshConnection(connection.id)
  return (
    <div className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("{{name}} araçları", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t(
            "Açtığın araçları bu bağlantıyı seçen asistanlar kullanır. Okuma araçları doğrudan çalışır; yazma araçları yalnızca kullanıcı sohbette onayladıktan sonra."
          )}
        </DialogDescription>
      </DialogHeader>
      {!now.fresh ? (
        <LoadingSkeleton rows={3} />
      ) : now.error || !now.connection ? (
        <ErrorState error={now.error ?? new ApiError(404, "not_found", null)} onRetry={() => void now.refetch()} />
      ) : (
        <ToolChoices connection={now.connection} onDone={onDone} />
      )}
    </div>
  )
}

function ToolChoices({ connection, onDone }: Props) {
  const tools = useMcpTools(connection.id)
  const save = useUpdateTools()
  const { t } = useTranslation()
  const [selected, setSelected] = useState<string[]>(connection.enabled_tools)
  const [writes, setWrites] = useState<string[]>(connection.write_tools ?? [])
  const [context, setContext] = useState(connection.context ?? "")
  const saveContext = useUpdateContext()
  const catalog = useMcpCatalog()
  const card = catalog.data?.find((c) => c.slug === connection.catalog_slug) ?? null
  const closing = [...connection.enabled_tools, ...(connection.write_tools ?? [])].some(
    (x) => !selected.includes(x) && !writes.includes(x)
  )
  const impact = useConnectionImpact(connection.slug, closing)

  async function onSave() {
    try {
      if ((context.trim() || null) !== (connection.context ?? null)) {
        await saveContext.mutateAsync({ id: connection.id, context: context.trim() || null })
      }
      const out = await save.mutateAsync({ id: connection.id, tools: selected, write_tools: writes })
      if (isPendingApproval(out)) {
        toast.info(pendingApprovalMessage())
        onDone()
        return
      }
    } catch {
      return
    }
    toast.success(t("Araçlar güncellendi."))
    onDone()
  }

  const toggle = (set: typeof setSelected, name: string, on: boolean) =>
    set((cur) => (on ? [...cur, name] : cur.filter((x) => x !== name)))
  const readTools = tools.data?.tools.filter((x) => x.read_only) ?? []
  const writeTools = tools.data?.tools.filter((x) => !x.read_only) ?? []

  return (
    <>
      <ContextField card={card} value={context} onChange={setContext} />
      {tools.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : tools.isError ? (
        <ErrorState error={tools.error} onRetry={() => tools.refetch()} />
      ) : tools.data.tools.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Sunucu araç bildirmedi.")}</p>
      ) : (
        <>
          <ToolGroup
            title={t("Okuma araçları")}
            empty={t("Sunucu salt okunur araç bildirmedi.")}
            items={readTools.map((tool) => ({
              name: tool.name,
              description: tool.description,
              tokens: tool.schema_tokens,
              checked: selected.includes(tool.name),
              onChange: (on: boolean) => toggle(setSelected, tool.name, on),
            }))}
            badge={<StatusBadge tone="success">{t("Okuma")}</StatusBadge>}
          />
          {writeTools.length > 0 && (
            <ToolGroup
              title={t("Onaylı yazma araçları")}
              note={
                <p className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3 text-label">
                  <PencilLineIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
                  {t(
                    "Asistan bu araçları kendiliğinden çalıştırmaz: önce sohbette ne yapacağını gösterir, kullanıcı onaylarsa çalıştırır. Yalnızca portal sohbetinde ve asistanda “Yazma işlemlerine izin ver” açıksa; API ve gömülü pencerede kapalı."
                  )}
                </p>
              }
              items={writeTools.map((tool) => ({
                name: tool.name,
                tokens: tool.schema_tokens,
                description: tool.destructive
                  ? t("{{description}} — silme gibi geri alınamaz işlem; açılamaz.", { description: tool.description })
                  : tool.description,
                disabled: tool.destructive,
                checked: writes.includes(tool.name),
                onChange: (on: boolean) => toggle(setWrites, tool.name, on),
              }))}
              badge={<StatusBadge tone="warning">{t("Yazma · onaylı")}</StatusBadge>}
            />
          )}
        </>
      )}
      {tools.data && tools.data.tools.length > 0 && (
        <p className="text-label text-muted-foreground" aria-live="polite">
          {t(
            "Seçili araçların tanımı her soruda modele gider: yaklaşık {{tokens}} token. Çok araç açmak modelin bağlamını doldurur; sığmayan araçlar o soruda kullanılmaz. Yalnızca gerekenleri aç.",
            {
              tokens: numberFormat().format(
                tools.data.tools
                  .filter((x) => selected.includes(x.name) || writes.includes(x.name))
                  .reduce((n, x) => n + (x.schema_tokens ?? 0), 0)
              ),
            }
          )}
        </p>
      )}
      {closing && <AffectedAssistants query={impact} />}
      {(save.isError || saveContext.isError) && <InlineError error={saveContext.error ?? save.error} />}
      <Button
        onClick={() => void onSave()}
        disabled={
          save.isPending || saveContext.isPending || tools.isPending || (!!card?.context_required && !context.trim())
        }
      >
        {save.isPending ? t("Kaydediliyor…") : t("Araçları kaydet")}
      </Button>
    </>
  )
}
function ToolGroup({
  title,
  note,
  empty,
  items,
  badge,
}: {
  title: string
  note?: ReactNode
  empty?: string
  items: {
    name: string
    description: string
    tokens?: number
    checked: boolean
    disabled?: boolean
    onChange: (on: boolean) => void
  }[]
  badge: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium">{title}</legend>
      {note}
      {items.length === 0 && empty ? (
        <p className="text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((tool) => (
            <li key={tool.name}>
              <label
                className={cn(
                  "flex items-start gap-3 rounded-lg border p-3",
                  tool.disabled ? "cursor-not-allowed bg-secondary/40 opacity-80" : "cursor-pointer"
                )}
              >
                <input
                  type="checkbox"
                  className="mt-0.5 size-4 accent-[var(--primary)]"
                  disabled={tool.disabled}
                  checked={tool.checked}
                  onChange={(e) => tool.onChange(e.target.checked)}
                />
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
                    <span className="font-mono break-all" translate="no">
                      {tool.name}
                    </span>
                    {badge}
                    {tool.tokens ? (
                      <span className="text-xs font-normal text-muted-foreground tabular-nums">
                        {t("~{{tokens}} token", { tokens: numberFormat().format(tool.tokens) })}
                      </span>
                    ) : null}
                  </span>
                  <span className="text-xs break-words text-muted-foreground">{tool.description}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
    </fieldset>
  )
}
