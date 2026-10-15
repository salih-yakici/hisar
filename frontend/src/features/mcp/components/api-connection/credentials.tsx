/** REST bağlantısının kimlik bilgisini yenile ve okuma işlemini dene. */
import { useId, useState } from "react"
import type { FormEvent } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { useApiDetail, useSaveApiCredentials, useTryApi } from "../../hooks/use-mcp"
import type { ApiAuth, McpConnection } from "../../types"
import { AuthFields } from "./auth-fields"

export function ApiCredentialsForm({ connection, onDone }: { connection: McpConnection; onDone: () => void }) {
  const { t } = useTranslation()
  const detail = useApiDetail(connection.id)
  const save = useSaveApiCredentials()
  const [state, setState] = useState<{ auth: ApiAuth; name: string; secret: string } | null>(null)
  const current = state ?? {
    auth: detail.data?.auth ?? "api_key_header",
    name: detail.data?.auth_name ?? "",
    secret: "",
  }
  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await save.mutateAsync({
        id: connection.id,
        auth: current.auth,
        auth_name: current.name.trim() || null,
        secret: current.secret || null,
      })
    } catch {
      return
    }
    toast.success(t("Kimlik bilgisi güncellendi."))
    onDone()
  }
  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{t("{{name}} kimlik bilgisi", { name: connection.name })}</DialogTitle>
        <DialogDescription>{t("Yeni anahtar hemen geçerli olur; eski anahtar silinir.")}</DialogDescription>
      </DialogHeader>
      <AuthFields
        auth={current.auth}
        name={current.name}
        secret={current.secret}
        onChange={(next) => setState({ ...current, ...next })}
      />
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      <Button type="submit" disabled={save.isPending || detail.isPending}>
        {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
      </Button>
    </form>
  )
}
/** Okuma işlemini örnek girdiyle dene: gerçek sisteme köprü ve çıkış vekiliyle gider; yanıt loglanmaz. */
export function ApiTryForm({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const uid = useId()
  const detail = useApiDetail(connection.id)
  const run = useTryApi()
  const reads = (detail.data?.operations ?? []).filter((o) => o.kind === "read")
  const [name, setName] = useState("")
  const [args, setArgs] = useState("{}")
  const op = reads.find((o) => o.name === (name || reads[0]?.name))
  let parsed: Record<string, unknown> | null = null
  try {
    const v: unknown = JSON.parse(args || "{}")
    parsed = v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null
  } catch {
    parsed = null
  }
  return (
    <div className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("{{name}}: dene", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t("Bir okuma işlemini örnek girdiyle çalıştır; yanıtın başı burada görünür, hiçbir yere kaydedilmez.")}
        </DialogDescription>
      </DialogHeader>
      {reads.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Bu bağlantıda okuma işlemi yok.")}</p>
      ) : (
        <>
          <FormField id={`${uid}-op`} label={t("İşlem")}>
            {(aria) => (
              <NativeSelect
                id={`${uid}-op`}
                value={op?.name ?? ""}
                onChange={(e) => {
                  setName(e.target.value)
                  run.reset()
                }}
                {...aria}
              >
                {reads.map((o) => (
                  <NativeSelectOption key={o.name} value={o.name}>
                    {o.name} — {o.method.toUpperCase()} {o.path}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            )}
          </FormField>
          <FormField
            id={`${uid}-args`}
            label={t("Girdi (JSON)")}
            help={op?.params.length ? t("Parametreler: {{names}}", { names: op.params.join(", ") }) : undefined}
            error={parsed ? undefined : t("Geçerli bir JSON nesnesi yaz.")}
          >
            {(aria) => (
              <Textarea
                id={`${uid}-args`}
                value={args}
                rows={3}
                className="font-mono text-xs"
                onChange={(e) => setArgs(e.target.value)}
                {...aria}
              />
            )}
          </FormField>
          <Button
            type="button"
            className="self-start"
            disabled={!parsed || !op || run.isPending}
            onClick={() => op && parsed && run.mutate({ id: connection.id, name: op.name, args: parsed })}
          >
            {run.isPending ? t("Çalışıyor…") : t("Çalıştır")}
          </Button>
          <div aria-live="polite">
            {run.isError && <p className="text-sm text-destructive">{errorMessage(run.error)}</p>}
            {run.data && (
              <pre
                className={`max-h-64 overflow-auto rounded-lg border p-3 font-mono text-xs whitespace-pre-wrap ${run.data.is_error ? "border-destructive/40 text-destructive" : "bg-secondary/40"}`}
                translate="no"
              >
                {run.data.text}
              </pre>
            )}
          </div>
        </>
      )}
    </div>
  )
}
