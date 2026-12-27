/** REST bağlantısının uç formu (ARC, Kabul 3): ekle, düzenle, sil. Ayrıntı panelinin içinde, geniş panelde açılır. */
import { useId, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { ArrowLeftIcon } from "lucide-react"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { InlineError } from "@/components/shared/inline-error"
import { SidePanelDescription, SidePanelFooter, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { Button } from "@/components/ui/button"
import { HealthBadge } from "@/features/mcp/components/health-badge"
import { CurlFill } from "@/features/mcp/components/operation-form/curl-fill"
import { DeleteOperation } from "@/features/mcp/components/operation-form/delete-operation"
import { OperationFields } from "@/features/mcp/components/operation-form/operation-fields"
import { RenameNotice } from "@/features/mcp/components/operation-form/rename-notice"
import { SavedChanges } from "@/features/mcp/components/operation-form/saved-changes"
import { ToolPreview } from "@/features/mcp/components/operation-form/tool-preview"
import { reasonText } from "@/features/mcp/connection-health"
import { isOpenTool } from "@/features/mcp/connection-status"
import { type ReportDirty, useReportDirty } from "@/features/mcp/hooks/use-discard-guard"
import { useSaveOperation, useSetToolOpen } from "@/features/mcp/hooks/use-mcp"
import { changesMeaning, expectedName, formOfCurl, operationBody, operationForm } from "@/features/mcp/operation-draft"
import { type OperationFormValues, operationSchemaFor } from "@/features/mcp/schemas"
import type { ApiOperation, ApiOperationSaved, McpConnection } from "@/features/mcp/types"
import { useIdempotencyKey } from "@/hooks/use-idempotency-key"
import { ApiError } from "@/lib/api-error"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { applyServerError } from "@/lib/form-errors"

export function OperationEditor({
  connection,
  operation,
  onDone,
  onCancel = onDone,
  onDirty,
}: {
  connection: McpConnection
  /** Düzenlenen uç; yeni uçta `null` */
  operation: ApiOperation | null
  onDone: () => void
  /** Kaydetmeden dönüş; panel yarım formda sorar */
  onCancel?: () => void
  onDirty?: ReportDirty
}) {
  const { t } = useTranslation()
  const formId = useId()
  const save = useSaveOperation()
  const openTool = useSetToolOpen()
  const idempotency = useIdempotencyKey()
  const [schema] = useState(() => operationSchemaFor(operation))
  const [result, setResult] = useState<{ saved: ApiOperationSaved; openError: unknown } | null>(null)
  const form = useForm<OperationFormValues>({
    resolver: zodResolver(schema),
    defaultValues: operationForm(operation),
  })
  useReportDirty(form.formState.isDirty && !result, onDirty)
  const values = useWatch({ control: form.control, compute: (v) => v })
  const renames = operation !== null && changesMeaning(operation, operationBody(values, operation))
  const wasOpen = operation !== null && isOpenTool(connection, operation.name)
  // Yeni uçta okuma açık, yazma kapalı başlar; anlamı değişen uç kapanır, yeniden açmak ayrı karardır
  const opens = values.open ?? (operation ? wasOpen && !renames : values.kind === "read")
  const canOpen = connection.status === "approved" && values.kind !== "destructive"

  /** Kaydedilen uca istenen açıklığı verir. Hata uç kaydını geri almaz; döner ve sonuç ekranında görünür. */
  async function applyOpen(saved: ApiOperationSaved, asked: boolean | null): Promise<unknown> {
    const { name, kind } = saved.operation
    // Dokunulmadıysa: yeni okuma ucu açılır, düzenlenen uç olduğu gibi kalır
    const open = asked ?? (operation === null && kind === "read" ? true : null)
    if (!canOpen || open === null || kind === "destructive") return null
    try {
      const out = await openTool.mutateAsync({ id: connection.id, name, replaces: operation?.name, kind, open })
      if (out && isPendingApproval(out)) toast.info(pendingApprovalMessage())
      return null
    } catch (error) {
      return error
    }
  }

  const submit = form.handleSubmit(async (v) => {
    let saved: ApiOperationSaved
    try {
      const body = operationBody(v, operation)
      saved = await save.mutateAsync({
        id: connection.id,
        name: operation?.name,
        body,
        idempotencyKey: idempotency.key,
      })
      idempotency.renew()
    } catch (error) {
      idempotency.afterError(error)
      if (error instanceof ApiError && error.code === "api_spec_invalid")
        form.setError("root", {
          message: t("Uç kabul edilmedi. Yolu, parametre adlarını, örnek değerleri ve gövdenin boyutunu kontrol et."),
        })
      else applyServerError(form, error, {}, ["path", "description"])
      return
    }
    const openError = await applyOpen(saved, v.open)
    if (saved.renamed_from || saved.rules.length || saved.warnings.length || openError) {
      setResult({ saved, openError })
      return
    }
    toast.success(operation ? t("Uç kaydedildi.") : t("Uç eklendi."))
    onDone()
  })

  if (result) return <SavedChanges {...result} added={operation === null} onDone={onDone} />
  const busy = save.isPending || openTool.isPending
  return (
    <>
      <SidePanelHeader className="border-b pr-12">
        <button
          type="button"
          onClick={onCancel}
          className="inline-flex min-h-6 w-fit items-center gap-1 rounded-md text-label text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 max-md:min-h-11"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Uçlar")}
        </button>
        <SidePanelTitle>{operation ? t("Ucu düzenle") : t("Uç ekle")}</SidePanelTitle>
        <SidePanelDescription className="break-words">{connection.name}</SidePanelDescription>
      </SidePanelHeader>
      <form
        id={formId}
        noValidate
        onSubmit={(e) => void submit(e)}
        className="grid min-h-0 flex-1 auto-rows-min gap-6 overflow-y-auto overscroll-contain p-4 md:grid-cols-3"
      >
        <div className="flex min-w-0 flex-col gap-6 md:col-span-2">
          {operation ? (
            <OperationHealth operation={operation} />
          ) : (
            <CurlFill
              baseUrl={connection.url}
              onFill={(draft) => form.reset(formOfCurl(draft, form.getValues()), { keepDefaultValues: true })}
            />
          )}
          <OperationFields form={form} current={operation} canOpen={canOpen} opens={opens} />
          {renames && <RenameNotice name={operation.name} connection={wasOpen ? connection.slug : null} />}
          {form.formState.errors.root && <InlineError>{form.formState.errors.root.message}</InlineError>}
        </div>
        <ToolPreview
          name={operation?.name ?? expectedName(values.method, values.path)}
          values={values}
          current={operation}
        />
      </form>
      <SidePanelFooter className="flex-row flex-wrap items-center justify-end border-t">
        {operation && <DeleteOperation connection={connection} operation={operation} onDone={onDone} />}
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("Vazgeç")}
        </Button>
        <Button type="submit" form={formId} disabled={busy}>
          {busy ? t("Kaydediliyor…") : operation ? t("Kaydet") : t("Ucu ekle")}
        </Button>
      </SidePanelFooter>
    </>
  )
}

/** Ucun son görülen durumu ve nasıl ölçüldüğü. */
function OperationHealth({ operation: { health, method, kind } }: { operation: ApiOperation }) {
  const { t } = useTranslation()
  if (!health) return null
  const reason = reasonText(health.reason)
  return (
    <section aria-label={t("Durum")} className="flex flex-col gap-1.5 rounded-xl border p-3 text-label">
      <HealthBadge health={health} measured />
      {reason && <p className="break-words">{reason}</p>}
      <p className="text-muted-foreground">
        {method === "get" && kind === "read"
          ? t("Okuyan uç, bağlantıda “Şimdi denetle” deyince örnek değerlerle denenir.")
          : t("Bu uç denetim için çağrılmaz; durumu son gerçek kullanımdan gelir.")}
      </p>
    </section>
  )
}
