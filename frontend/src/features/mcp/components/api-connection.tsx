import { useId, useState } from "react"
import type { FormEvent } from "react"
import { FileUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { useConnectApi, usePreviewApi } from "../hooks/use-mcp"
import type { ApiAuth, ApiKind, ApiManualOperation, ApiPreview, ApiSourceInput } from "../types"
import { AuthFields } from "./api-connection/auth-fields"
import { emptyOp, ManualOperations } from "./api-connection/manual-operations"
import { OperationPicker } from "./api-connection/operation-picker"

type Source = "url" | "file" | "text" | "manual"
/** REST API bağla (ADR-051): OpenAPI (adres, dosya, metin) ya da elle uç → önizleme → seçim → bağla. */
export function ApiConnectForm({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const uid = useId()
  const preview = usePreviewApi()
  const connect = useConnectApi()
  const [requestKey] = useState(() => crypto.randomUUID()) // aynı formun tekrarı tek bağlantı (Idempotency-Key)
  const [name, setName] = useState("")
  const [baseUrl, setBaseUrl] = useState("")
  const [auth, setAuth] = useState<{ auth: ApiAuth; name: string; secret: string }>({
    auth: "api_key_header",
    name: "",
    secret: "",
  })
  const [source, setSource] = useState<Source>("url")
  const [specUrl, setSpecUrl] = useState("")
  const [specText, setSpecText] = useState("")
  const [manual, setManual] = useState<ApiManualOperation[]>([emptyOp()])
  const [context, setContext] = useState("")
  const [result, setResult] = useState<ApiPreview | null>(null)
  const [selected, setSelected] = useState<string[]>([])
  const [kinds, setKinds] = useState<Record<string, ApiKind>>({})

  const sourceBody = (): ApiSourceInput =>
    source === "manual"
      ? { kind: "manual", operations: manual }
      : source === "url"
        ? { kind: "openapi", spec_url: specUrl.trim() }
        : { kind: "openapi", spec_text: specText }

  async function runPreview() {
    try {
      const r = await preview.mutateAsync(sourceBody())
      setResult(r)
      setSelected(r.operations.filter((o) => o.kind !== "destructive").map((o) => o.name))
      setKinds({})
      if (!baseUrl && r.servers.length) setBaseUrl(r.servers[0])
    } catch {
      setResult(null)
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!result) return
    let created
    try {
      created = await connect.mutateAsync({
        idempotencyKey: requestKey,
        name: name.trim(),
        base_url: baseUrl.trim(),
        auth: auth.auth,
        auth_name: auth.name.trim() || null,
        secret: auth.secret || null,
        source: sourceBody(),
        selected,
        kinds,
        context: context.trim() || null,
      })
    } catch {
      return
    }
    toast.success(
      created.provision_status === "provisioning"
        ? t("Bağlantı kuruluyor; hazır olunca listede durumu güncellenir.")
        : t("REST API bağlandı; operatör onayından sonra araçlarını açabilirsin.")
    )
    onDone()
  }

  const readFile = (file: File | undefined) => {
    if (!file) return
    if (file.size > 2_000_000) {
      toast.error(t("Spec en çok 2 MB olabilir."))
      return
    }
    void file.text().then((text) => {
      setSpecText(text)
      setResult(null)
    })
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{t("REST API bağla")}</DialogTitle>
        <DialogDescription>
          {t(
            "Sisteminin OpenAPI (Swagger) belgesini ver ya da uçları elle tanımla. Her uç asistanlar için bir araç olur; GET okuma, POST/PUT/PATCH onaylı yazma, DELETE açılamaz. İstekler yalnızca senin girdiğin temel adrese, çıkış vekilinden gider."
          )}
        </DialogDescription>
      </DialogHeader>

      <FormField id={`${uid}-name`} label={t("Bağlantı adı")}>
        {(aria) => (
          <Input id={`${uid}-name`} value={name} maxLength={60} onChange={(e) => setName(e.target.value)} {...aria} />
        )}
      </FormField>

      <fieldset className="flex flex-col gap-3">
        <legend className="mb-1 text-sm font-medium">{t("İşlemlerin kaynağı")}</legend>
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("İşlemlerin kaynağı")}>
          {(
            [
              ["url", t("OpenAPI adresi")],
              ["file", t("OpenAPI dosyası")],
              ["text", t("OpenAPI metni")],
              ["manual", t("Uçları elle tanımla")],
            ] as const
          ).map(([value, label]) => (
            <label key={value} className="flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm">
              <input
                type="radio"
                name={`${uid}-kaynak`}
                className="size-4 accent-[var(--primary)]"
                checked={source === value}
                onChange={() => {
                  setSource(value)
                  setResult(null)
                }}
              />
              {label}
            </label>
          ))}
        </div>
        {source === "url" && (
          <FormField id={`${uid}-spec-url`} label={t("OpenAPI adresi")}>
            {(aria) => (
              <Input
                id={`${uid}-spec-url`}
                value={specUrl}
                placeholder="https://api.firma.com.tr/openapi.json"
                maxLength={500}
                className="font-mono"
                translate="no"
                onChange={(e) => {
                  setSpecUrl(e.target.value)
                  setResult(null)
                }}
                {...aria}
              />
            )}
          </FormField>
        )}
        {source === "file" && (
          <label className="flex cursor-pointer items-center gap-2 self-start rounded-lg border border-dashed px-3 py-2 text-sm">
            <FileUpIcon aria-hidden className="size-4" />
            {specText ? t("Dosya yüklendi; değiştirmek için seç") : t("JSON ya da YAML dosyası seç")}
            <input
              type="file"
              accept=".json,.yaml,.yml,application/json,application/yaml"
              className="sr-only"
              onChange={(e) => readFile(e.target.files?.[0])}
            />
          </label>
        )}
        {source === "text" && (
          <FormField id={`${uid}-spec`} label={t("OpenAPI metni (JSON ya da YAML)")}>
            {(aria) => (
              <Textarea
                id={`${uid}-spec`}
                value={specText}
                rows={6}
                className="font-mono text-xs"
                onChange={(e) => {
                  setSpecText(e.target.value)
                  setResult(null)
                }}
                {...aria}
              />
            )}
          </FormField>
        )}
        {source === "manual" && (
          <ManualOperations
            ops={manual}
            onChange={(ops) => {
              setManual(ops)
              setResult(null)
            }}
          />
        )}
        <Button
          type="button"
          variant="outline"
          className="self-start"
          disabled={preview.isPending}
          onClick={() => void runPreview()}
        >
          {preview.isPending ? t("Okunuyor…") : t("İşlemleri göster")}
        </Button>
        {preview.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(preview.error)}
          </p>
        )}
      </fieldset>

      {result && (
        <OperationPicker
          preview={result}
          selected={selected}
          kinds={kinds}
          onSelected={setSelected}
          onKind={(op, kind) => setKinds((cur) => ({ ...cur, [op]: kind }))}
        />
      )}

      {result && (
        <>
          <FormField
            id={`${uid}-base`}
            label={t("Temel adres")}
            help={t(
              "İstekler yalnızca bu adrese gider (spec'teki sunucu adresi kullanılmaz). Örnek: https://api.firma.com.tr/v1"
            )}
          >
            {(aria) => (
              <Input
                id={`${uid}-base`}
                value={baseUrl}
                placeholder="https://"
                maxLength={300}
                className="font-mono"
                translate="no"
                onChange={(e) => setBaseUrl(e.target.value)}
                {...aria}
              />
            )}
          </FormField>
          <AuthFields
            auth={auth.auth}
            name={auth.name}
            secret={auth.secret}
            onChange={(next) => setAuth((cur) => ({ ...cur, ...next }))}
          />
          <FormField
            id={`${uid}-ctx`}
            label={t("Bağlantı bilgisi (isteğe bağlı)")}
            help={t("Asistanlara verilir: hangi sistem, hangi kurallar. Ör. “Personel numarası 4 hanelidir.”")}
          >
            {(aria) => (
              <Textarea
                id={`${uid}-ctx`}
                value={context}
                rows={2}
                maxLength={1000}
                onChange={(e) => setContext(e.target.value)}
                {...aria}
              />
            )}
          </FormField>
          {connect.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(connect.error)}
            </p>
          )}
          <Button
            type="submit"
            disabled={connect.isPending || !name.trim() || !baseUrl.trim() || selected.length === 0}
          >
            {connect.isPending ? t("Bağlanıyor…") : t("Bağla")}
          </Button>
        </>
      )}
    </form>
  )
}
