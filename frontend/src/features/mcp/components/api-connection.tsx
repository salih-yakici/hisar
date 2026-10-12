import { useId, useState, type FormEvent } from "react"
import { FileUpIcon, PlusIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { useApiDetail, useConnectApi, usePreviewApi, useSaveApiCredentials, useTryApi } from "../hooks/use-mcp"
import type {
  ApiAuth,
  ApiKind,
  ApiManualOperation,
  ApiOperation,
  ApiPreview,
  ApiSourceInput,
  McpConnection,
} from "../types"

const AUTHS: Record<ApiAuth, string> = {
  none: k("Kimlik yok"),
  bearer: k("Bearer belirteci"),
  api_key_header: k("API anahtarı (başlıkta)"),
  api_key_query: k("API anahtarı (sorguda)"),
  basic: k("Kullanıcı adı ve parola (basic)"),
}
const KINDS: Record<ApiKind, { label: string; tone: "success" | "warning" | "danger" }> = {
  read: { label: k("Okuma"), tone: "success" },
  write: { label: k("Yazma · onaylı"), tone: "warning" },
  destructive: { label: k("Yıkıcı · açılamaz"), tone: "danger" },
}
const ORDER: ApiKind[] = ["read", "write", "destructive"]
const METHODS = ["get", "post", "put", "patch", "delete"] as const
type Source = "url" | "file" | "text" | "manual"

const emptyOp = (): ApiManualOperation => ({
  method: "get",
  path: "/",
  description: "",
  params: [],
  body: null,
  body_required: false,
})

/** Kimlik alanları: bağlarken ve kimliği yenilerken ortak. */
function AuthFields({
  auth,
  name,
  secret,
  onChange,
}: {
  auth: ApiAuth
  name: string
  secret: string
  onChange: (next: { auth?: ApiAuth; name?: string; secret?: string }) => void
}) {
  const { t } = useTranslation()
  const uid = useId()
  return (
    <>
      <FormField id={`${uid}-auth`} label={t("Kimlik doğrulama")}>
        {(aria) => (
          <NativeSelect
            id={`${uid}-auth`}
            value={auth}
            onChange={(e) => onChange({ auth: e.target.value as ApiAuth })}
            {...aria}
          >
            {(Object.keys(AUTHS) as ApiAuth[]).map((a) => (
              <NativeSelectOption key={a} value={a}>
                {t(AUTHS[a])}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        )}
      </FormField>
      {(auth === "api_key_header" || auth === "api_key_query") && (
        <FormField
          id={`${uid}-name`}
          label={auth === "api_key_header" ? t("Başlık adı") : t("Sorgu parametresinin adı")}
        >
          {(aria) => (
            <Input
              id={`${uid}-name`}
              value={name}
              placeholder={auth === "api_key_header" ? "X-API-Key" : "api_key"}
              maxLength={64}
              className="font-mono"
              translate="no"
              onChange={(e) => onChange({ name: e.target.value })}
              {...aria}
            />
          )}
        </FormField>
      )}
      {auth !== "none" && (
        <FormField
          id={`${uid}-secret`}
          label={auth === "basic" ? t("kullanici:parola") : t("Anahtar ya da belirteç")}
          help={t("Şifreli saklanır; yalnızca köprü çözer, ekranda ve kayıtlarda görünmez.")}
        >
          {(aria) => (
            <Input
              id={`${uid}-secret`}
              type="password"
              autoComplete="off"
              value={secret}
              maxLength={4000}
              onChange={(e) => onChange({ secret: e.target.value })}
              {...aria}
            />
          )}
        </FormField>
      )}
    </>
  )
}

/** REST API bağla (ADR-051): OpenAPI (adres, dosya, metin) ya da elle uç → önizleme → seçim → bağla. */
export function ApiConnectForm({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const uid = useId()
  const preview = usePreviewApi()
  const connect = useConnectApi()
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
    try {
      await connect.mutateAsync({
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
    toast.success(t("REST API bağlandı; operatör onayından sonra araçlarını açabilirsin."))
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

      <FormField id={`${uid}-ad`} label={t("Bağlantı adı")}>
        {(aria) => (
          <Input id={`${uid}-ad`} value={name} maxLength={60} onChange={(e) => setName(e.target.value)} {...aria} />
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

function ManualOperations({
  ops,
  onChange,
}: {
  ops: ApiManualOperation[]
  onChange: (ops: ApiManualOperation[]) => void
}) {
  const { t } = useTranslation()
  const set = (i: number, patch: Partial<ApiManualOperation>) =>
    onChange(ops.map((o, j) => (j === i ? { ...o, ...patch } : o)))
  return (
    <ol className="flex flex-col gap-3" aria-label={t("Uçlar")}>
      {ops.map((op, i) => {
        const n = i + 1
        return (
          <li key={i} className="flex flex-col gap-2 rounded-lg border p-3">
            <div className="flex flex-wrap items-center gap-2">
              <NativeSelect
                aria-label={t("{{n}}. ucun yöntemi", { n })}
                value={op.method}
                onChange={(e) => set(i, { method: e.target.value as ApiManualOperation["method"] })}
                className="w-28"
              >
                {METHODS.map((m) => (
                  <NativeSelectOption key={m} value={m}>
                    {m.toUpperCase()}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
              <Input
                aria-label={t("{{n}}. ucun yolu", { n })}
                value={op.path}
                placeholder="/stok/{kod}"
                maxLength={300}
                className="min-w-40 flex-1 font-mono"
                translate="no"
                onChange={(e) => {
                  const path = e.target.value
                  const names = [...path.matchAll(/\{([^{}/]+)\}/g)].map((m) => m[1])
                  const kept = (op.params ?? []).filter((p) => p.in !== "path" || names.includes(p.name))
                  const added = names
                    .filter((nm) => !kept.some((p) => p.in === "path" && p.name === nm))
                    .map((nm) => ({
                      name: nm,
                      in: "path" as const,
                      type: "string" as const,
                      required: true,
                      description: "",
                    }))
                  set(i, { path, params: [...kept, ...added] })
                }}
              />
              {ops.length > 1 && (
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => onChange(ops.filter((_, j) => j !== i))}
                  aria-label={t("{{n}}. ucu kaldır", { n })}
                >
                  <XIcon aria-hidden />
                </Button>
              )}
            </div>
            <Textarea
              aria-label={t("{{n}}. ucun açıklaması", { n })}
              value={op.description}
              rows={2}
              maxLength={1000}
              placeholder={t("Ne yapar, hangi girdiyle? En az 40 karakter: model aracı buna bakarak seçer.")}
              onChange={(e) => set(i, { description: e.target.value })}
            />
            <Input
              aria-label={t("{{n}}. ucun sorgu parametreleri", { n })}
              value={(op.params ?? [])
                .filter((p) => p.in === "query")
                .map((p) => p.name)
                .join(", ")}
              placeholder={t("Sorgu parametreleri, virgülle (ör. depo, tarih)")}
              className="font-mono"
              translate="no"
              onChange={(e) => {
                const names = e.target.value
                  .split(",")
                  .map((x) => x.trim())
                  .filter(Boolean)
                set(i, {
                  params: [
                    ...(op.params ?? []).filter((p) => p.in !== "query"),
                    ...names.map((nm) => ({
                      name: nm,
                      in: "query" as const,
                      type: "string" as const,
                      required: false,
                      description: "",
                    })),
                  ],
                })
              }}
            />
            {op.method !== "get" && op.method !== "delete" && (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="size-4 accent-[var(--primary)]"
                  checked={op.body != null}
                  onChange={(e) => set(i, { body: e.target.checked ? { type: "object" } : null })}
                />
                {t("JSON gövde alır")}
              </label>
            )}
          </li>
        )
      })}
      <Button
        type="button"
        size="sm"
        variant="outline"
        className="self-start"
        onClick={() => onChange([...ops, emptyOp()])}
      >
        <PlusIcon aria-hidden /> {t("Uç ekle")}
      </Button>
    </ol>
  )
}

function OperationPicker({
  preview,
  selected,
  kinds,
  onSelected,
  onKind,
}: {
  preview: ApiPreview
  selected: string[]
  kinds: Record<string, ApiKind>
  onSelected: (names: string[]) => void
  onKind: (name: string, kind: ApiKind) => void
}) {
  const { t } = useTranslation()
  const toggle = (name: string, on: boolean) =>
    onSelected(on ? [...selected, name] : selected.filter((x) => x !== name))
  return (
    <section aria-label={t("İşlemler")} className="flex flex-col gap-2">
      <h3 className="text-sm font-medium">
        {preview.title
          ? t("{{title}}: {{count}} işlem", { title: preview.title, count: preview.operations.length })
          : t("{{count}} işlem", { count: preview.operations.length })}
      </h3>
      {preview.warnings.length > 0 && (
        <ul className="flex flex-col gap-1 rounded-lg border border-warning/30 bg-warning/10 p-3 text-[13px]">
          {preview.warnings.map((w) => (
            <li key={w} className="break-words">
              {w}
            </li>
          ))}
        </ul>
      )}
      <ul className="flex max-h-80 flex-col gap-2 overflow-y-auto">
        {preview.operations.map((op: ApiOperation) => {
          const kind = kinds[op.name] ?? op.kind
          return (
            <li key={op.name} className="flex flex-wrap items-start gap-3 rounded-lg border p-3">
              <input
                type="checkbox"
                className="mt-1 size-4 accent-[var(--primary)]"
                checked={selected.includes(op.name)}
                onChange={(e) => toggle(op.name, e.target.checked)}
                aria-label={t("{{name}} işlemini al", { name: op.name })}
              />
              <span className="flex min-w-0 flex-1 basis-48 flex-col gap-1">
                <span className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-mono font-medium break-all" translate="no">
                    {op.name}
                  </span>
                  <StatusBadge tone={KINDS[kind].tone}>{t(KINDS[kind].label)}</StatusBadge>
                </span>
                <span className="font-mono text-xs break-all text-muted-foreground" translate="no">
                  {op.method.toUpperCase()} {op.path}
                </span>
                <span className="text-xs break-words text-muted-foreground">{op.description}</span>
              </span>
              {op.kind !== "destructive" && (
                <NativeSelect
                  aria-label={t("{{name}} sınıfı", { name: op.name })}
                  value={kind}
                  onChange={(e) => onKind(op.name, e.target.value as ApiKind)}
                  className="w-full sm:w-36"
                >
                  {ORDER.slice(ORDER.indexOf(op.kind)).map((kk) => (
                    <NativeSelectOption key={kk} value={kk}>
                      {t(KINDS[kk].label)}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              )}
            </li>
          )
        })}
      </ul>
      <p className="text-[13px] text-muted-foreground">
        {t(
          "Sınıf yalnızca daraltılabilir (okuma → yazma). Yazma işlemleri asistanda yalnızca kullanıcı onayıyla çalışır; araçları bağlantı onaylandıktan sonra ayrıca açarsın."
        )}
      </p>
    </section>
  )
}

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
