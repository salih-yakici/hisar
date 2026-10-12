import { useId, useMemo, useState, type FormEvent } from "react"
import { ArrowDownIcon, ArrowUpIcon, FlaskConicalIcon, PencilIcon, PlusIcon, ScaleIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import {
  useCreateRule,
  useDeleteRule,
  useMcpConnections,
  useMcpTools,
  useReorderRules,
  useRuleAssistants,
  useTestRules,
  useToolRules,
  useUpdateRule,
} from "../hooks/use-mcp"
import type {
  McpConnection,
  RuleChannel,
  ToolRule,
  ToolRuleCondition,
  ToolRuleInput,
  ToolRuleTestResult,
} from "../types"

type Effect = ToolRuleInput["effect"]
type Op = ToolRuleCondition["op"]

const EFFECTS: Record<Effect, { label: string; tone: "success" | "warning" | "danger" }> = {
  deny: { label: k("Engelle"), tone: "danger" },
  approve: { label: k("Onay iste"), tone: "warning" },
  allow: { label: k("İzin ver (istisna)"), tone: "success" },
}

const OPS: Record<Op, string> = {
  eq: k("eşittir"),
  neq: k("eşit değil"),
  contains: k("içerir"),
  not_contains: k("içermez"),
  starts_with: k("ile başlar"),
  in: k("şunlardan biri"),
  not_in: k("şunlardan biri değil"),
  lte: k("en çok (≤)"),
  gte: k("en az (≥)"),
  exists: k("dolu"),
  missing: k("boş ya da yok"),
  matches: k("düzenli ifadeye uyar"),
}
const NO_VALUE: Op[] = ["exists", "missing"]

const CHANNELS: Record<RuleChannel, string> = {
  portal: k("Portal sohbeti"),
  api: k("API"),
  embed: k("Gömülü pencere"),
  preview: k("Önizleme"),
  eval: k("Değerlendirme"),
}

const ALL = "*"
const valueText = (v: ToolRuleCondition["value"]) => (Array.isArray(v) ? v.join(", ") : (v ?? ""))

/** Kurum kuralları (ADR-049): bağlı sistem araçlarına alan + koşul + sonuç. Sırayla denenir, ilk eşleşen karar verir. */
export function ToolRulesPanel() {
  const rules = useToolRules()
  const connections = useMcpConnections()
  const reorder = useReorderRules()
  const [editing, setEditing] = useState<ToolRule | "new" | null>(null)
  const { t } = useTranslation()
  const approved = (connections.data ?? []).filter((c) => c.status === "approved")

  if (rules.isPending || connections.isPending) return <LoadingSkeleton rows={3} />
  if (rules.isError) return <ErrorState error={rules.error} onRetry={() => rules.refetch()} />
  if (connections.isError) return <ErrorState error={connections.error} onRetry={() => connections.refetch()} />

  const move = (index: number, by: -1 | 1) => {
    const ids = rules.data.map((r) => r.id)
    ;[ids[index], ids[index + by]] = [ids[index + by], ids[index]]
    reorder.mutate(ids, {
      onError: (e) => toast.error(errorMessage(e)),
      onSuccess: (out) => isPendingApproval(out) && toast.info(pendingApprovalMessage()),
    })
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3 rounded-xl border bg-card p-4 text-sm shadow-xs">
        <p className="flex max-w-prose items-start gap-3 text-muted-foreground">
          <ScaleIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
          {t(
            "Kurallar bir araç çağrısının girdisine bakar: “gün en çok 5”, “proje SCRUM”. Yukarıdan aşağı denenir, ilk eşleşen karar verir. Kurallar yalnızca daraltır: kapalı bir aracı açmaz, onayı kaldırmaz."
          )}
        </p>
        {approved.length > 0 && (
          <Button size="sm" onClick={() => setEditing("new")}>
            <PlusIcon aria-hidden /> {t("Kural ekle")}
          </Button>
        )}
      </div>

      {rules.data.length === 0 ? (
        <EmptyState
          description={
            approved.length
              ? t(
                  "Henüz kural yok. Örneğin izin talebinde 5 günden uzun izinleri engelleyebilir ya da onaya bağlayabilirsin."
                )
              : t("Kural yazmak için önce onaylı bir bağlantın olmalı.")
          }
          action={approved.length ? <Button onClick={() => setEditing("new")}>{t("İlk kuralı ekle")}</Button> : null}
        />
      ) : (
        <ol className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Kurallar")}>
          {rules.data.map((rule, index) => (
            <RuleRow
              key={rule.id}
              rule={rule}
              index={index}
              last={index === rules.data.length - 1}
              busy={reorder.isPending}
              onMove={(by) => move(index, by)}
              onEdit={() => setEditing(rule)}
            />
          ))}
        </ol>
      )}

      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-2xl">
          {editing && (
            <RuleEditor
              key={editing === "new" ? "new" : editing.id}
              rule={editing === "new" ? null : editing}
              connections={approved}
              onDone={() => setEditing(null)}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function RuleRow({
  rule,
  index,
  last,
  busy,
  onMove,
  onEdit,
}: {
  rule: ToolRule
  index: number
  last: boolean
  busy: boolean
  onMove: (by: -1 | 1) => void
  onEdit: () => void
}) {
  const { t } = useTranslation()
  const update = useUpdateRule()
  const effect = EFFECTS[rule.effect]
  const conditions = (rule.conditions ?? [])
    .map((c) => [c.field, t(OPS[c.op]), NO_VALUE.includes(c.op) ? "" : valueText(c.value)].filter(Boolean).join(" "))
    .join(t(" ve "))
  const scope = [
    rule.assistants?.length ? rule.assistants.join(", ") : t("Bütün asistanlar"),
    rule.channels?.length ? rule.channels.map((c) => t(CHANNELS[c])).join(", ") : t("bütün kanallar"),
  ].join(" · ")
  const toggle = (enabled: boolean) => {
    const body: ToolRuleInput = {
      name: rule.name,
      connection: rule.connection,
      tool: rule.tool,
      conditions: rule.conditions,
      effect: rule.effect,
      message: rule.message,
      assistants: rule.assistants,
      channels: rule.channels,
      enabled,
    }
    update.mutate(
      { id: rule.id, body },
      {
        onError: (e) => toast.error(errorMessage(e)),
        onSuccess: (out) => isPendingApproval(out) && toast.info(pendingApprovalMessage()),
      }
    )
  }
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
      <span className="w-6 text-sm text-muted-foreground tabular-nums" aria-hidden>
        {index + 1}.
      </span>
      <div className={`flex min-w-0 flex-1 basis-64 flex-col gap-1 ${rule.enabled ? "" : "opacity-60"}`}>
        <span className="flex flex-wrap items-center gap-2">
          <span className="font-medium break-words">{rule.name}</span>
          <StatusBadge tone={effect.tone}>{t(effect.label)}</StatusBadge>
          {!rule.enabled && <StatusBadge tone="neutral">{t("Kapalı")}</StatusBadge>}
        </span>
        <span className="font-mono text-xs break-all text-muted-foreground" translate="no">
          {rule.connection} / {rule.tool === ALL ? t("bütün araçlar") : rule.tool}
        </span>
        <span className="text-xs break-words text-muted-foreground">
          {conditions ? t("Koşul: {{conditions}}", { conditions }) : t("Koşulsuz")} · {scope}
        </span>
      </div>
      <div className="flex items-center gap-1">
        <Button
          size="icon"
          variant="ghost"
          disabled={index === 0 || busy}
          onClick={() => onMove(-1)}
          aria-label={t("{{name}} kuralını yukarı taşı", { name: rule.name })}
        >
          <ArrowUpIcon aria-hidden />
        </Button>
        <Button
          size="icon"
          variant="ghost"
          disabled={last || busy}
          onClick={() => onMove(1)}
          aria-label={t("{{name}} kuralını aşağı taşı", { name: rule.name })}
        >
          <ArrowDownIcon aria-hidden />
        </Button>
        <Switch
          checked={rule.enabled}
          disabled={update.isPending}
          onCheckedChange={toggle}
          aria-label={t("{{name}} kuralı etkin", { name: rule.name })}
          className="mx-2"
        />
        <Button
          size="sm"
          variant="outline"
          onClick={onEdit}
          aria-label={t("{{name}} kuralını düzenle", { name: rule.name })}
        >
          <PencilIcon aria-hidden /> {t("Düzenle")}
        </Button>
        <DeleteRule rule={rule} />
      </div>
    </li>
  )
}

function DeleteRule({ rule }: { rule: ToolRule }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteRule()
  const { t } = useTranslation()
  const confirm = async () => {
    let out: unknown
    try {
      out = await remove.mutateAsync(rule.id)
    } catch {
      return
    }
    if (isPendingApproval(out)) toast.info(pendingApprovalMessage())
    else toast.success(t("Kural silindi."))
    setOpen(false)
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !remove.isPending && setOpen(next)}>
      <AlertDialogTrigger asChild>
        <Button
          size="sm"
          variant="ghost"
          className="text-destructive hover:text-destructive"
          aria-label={t("{{name}} kuralını sil", { name: rule.name })}
        >
          {t("Sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: rule.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("Kural hemen devreden çıkar; çalışan sohbetlerdeki sonraki araç çağrıları buna bakmaz.")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={() => void confirm()} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Kuralı sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

/** Girdi şemasındaki alanlar (iç içe olanlar noktayla): koşul alanına öneri. */
function schemaFields(schema: unknown, prefix = "", depth = 0): string[] {
  const props = (schema as { properties?: Record<string, unknown> } | null)?.properties
  if (!props || typeof props !== "object" || depth > 3) return []
  return Object.entries(props).flatMap(([name, sub]) => [
    prefix + name,
    ...schemaFields(sub, `${prefix}${name}.`, depth + 1),
  ])
}

function RuleEditor({
  rule,
  connections,
  onDone,
}: {
  rule: ToolRule | null
  connections: McpConnection[]
  onDone: () => void
}) {
  const { t } = useTranslation()
  const uid = useId()
  const create = useCreateRule()
  const update = useUpdateRule()
  const assistants = useRuleAssistants()
  const [name, setName] = useState(rule?.name ?? "")
  const [connection, setConnection] = useState(rule?.connection ?? connections[0]?.slug ?? "")
  const [tool, setTool] = useState(rule?.tool ?? ALL)
  const [conditions, setConditions] = useState<ToolRuleCondition[]>(
    (rule?.conditions ?? []).map((c) => ({ ...c, value: valueText(c.value) }))
  )
  const [effect, setEffect] = useState<Effect>(rule?.effect ?? "deny")
  const [message, setMessage] = useState(rule?.message ?? "")
  const [scope, setScope] = useState<string[]>(rule?.assistants ?? [])
  const [channels, setChannels] = useState<RuleChannel[]>(rule?.channels ?? [])
  const [touched, setTouched] = useState(false)
  const conn = connections.find((c) => c.slug === connection) ?? null
  const tools = useMcpTools(conn?.id ?? "")
  const selected = tools.data?.tools.find((x) => x.name === tool) ?? null
  const fields = useMemo(() => schemaFields(selected?.input_schema), [selected])
  const writable = tool === ALL || !!selected?.write_enabled
  const save = rule ? update : create

  const body = (): ToolRuleInput => ({
    name: name.trim(),
    connection,
    tool,
    conditions: conditions.map((c) => ({ ...c, value: NO_VALUE.includes(c.op) ? null : c.value })),
    effect,
    message: message.trim(),
    assistants: scope,
    channels,
    enabled: rule?.enabled ?? true,
  })
  const invalid =
    !name.trim() ||
    !connection ||
    conditions.some(
      (c) =>
        !c.field.trim() ||
        (!NO_VALUE.includes(c.op) && !String(c.value ?? "").trim()) ||
        ((c.op === "lte" || c.op === "gte") && Number.isNaN(Number(String(c.value).replace(",", "."))))
    ) ||
    (effect === "approve" && !writable)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setTouched(true)
    if (invalid) return
    let saved: ToolRule
    try {
      saved = rule ? await update.mutateAsync({ id: rule.id, body: body() }) : await create.mutateAsync(body())
    } catch {
      return
    }
    if (isPendingApproval(saved)) {
      toast.info(pendingApprovalMessage())
      onDone()
      return
    }
    if (saved.warnings?.length) toast.warning(saved.warnings.join(" · "))
    toast.success(rule ? t("Kural güncellendi.") : t("Kural eklendi."))
    onDone()
  }

  const setCondition = (i: number, patch: Partial<ToolRuleCondition>) =>
    setConditions((cur) => cur.map((c, j) => (j === i ? { ...c, ...patch } : c)))
  const toggle = <T,>(set: (fn: (cur: T[]) => T[]) => void, value: T, on: boolean) =>
    set((cur) => (on ? [...cur, value] : cur.filter((x) => x !== value)))

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{rule ? t("Kuralı düzenle") : t("Yeni kural")}</DialogTitle>
        <DialogDescription>
          {t("Bütün koşullar sağlanınca sonuç uygulanır. Koşul yoksa aracın her çağrısına uygulanır.")}
        </DialogDescription>
      </DialogHeader>

      <FormField
        id={`${uid}-ad`}
        label={t("Kural adı")}
        error={touched && !name.trim() ? t("Kurala bir ad ver.") : undefined}
      >
        {(aria) => (
          <Input id={`${uid}-ad`} value={name} maxLength={80} onChange={(e) => setName(e.target.value)} {...aria} />
        )}
      </FormField>

      <div className="grid gap-4 sm:grid-cols-2">
        <FormField id={`${uid}-baglanti`} label={t("Bağlantı")}>
          {(aria) => (
            <NativeSelect
              id={`${uid}-baglanti`}
              value={connection}
              onChange={(e) => {
                setConnection(e.target.value)
                setTool(ALL)
              }}
              {...aria}
            >
              {connections.map((c) => (
                <NativeSelectOption key={c.id} value={c.slug}>
                  {c.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <FormField id={`${uid}-arac`} label={t("Araç")}>
          {(aria) => (
            <NativeSelect id={`${uid}-arac`} value={tool} onChange={(e) => setTool(e.target.value)} {...aria}>
              <NativeSelectOption value={ALL}>{t("Bütün araçlar")}</NativeSelectOption>
              {(tools.data?.tools ?? []).map((x) => (
                <NativeSelectOption key={x.name} value={x.name}>
                  {x.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
      </div>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm font-medium">{t("Koşullar")}</legend>
        <datalist id={`${uid}-alanlar`}>
          {fields.map((f) => (
            <option key={f} value={f} />
          ))}
        </datalist>
        {conditions.length === 0 && (
          <p className="text-[13px] text-muted-foreground">
            {t("Koşul yok: sonuç bu aracın her çağrısına uygulanır.")}
          </p>
        )}
        <ul className="flex flex-col gap-2">
          {conditions.map((c, i) => {
            const n = i + 1
            const badNumber =
              (c.op === "lte" || c.op === "gte") && Number.isNaN(Number(String(c.value ?? "").replace(",", ".")))
            return (
              <li key={i} className="flex flex-wrap items-center gap-2 rounded-lg border p-2">
                <Input
                  aria-label={t("{{n}}. koşulun alanı", { n })}
                  placeholder={t("alan (ör. gun)")}
                  list={`${uid}-alanlar`}
                  value={c.field}
                  maxLength={120}
                  onChange={(e) => setCondition(i, { field: e.target.value })}
                  aria-invalid={touched && !c.field.trim()}
                  className="min-w-32 flex-1 font-mono"
                  translate="no"
                />
                <NativeSelect
                  aria-label={t("{{n}}. koşulun işlemi", { n })}
                  value={c.op}
                  onChange={(e) => setCondition(i, { op: e.target.value as Op })}
                  className="w-48"
                >
                  {(Object.keys(OPS) as Op[]).map((op) => (
                    <NativeSelectOption key={op} value={op}>
                      {t(OPS[op])}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
                {!NO_VALUE.includes(c.op) && (
                  <Input
                    aria-label={t("{{n}}. koşulun değeri", { n })}
                    placeholder={c.op === "in" || c.op === "not_in" ? t("virgülle ayır") : t("değer")}
                    inputMode={c.op === "lte" || c.op === "gte" ? "decimal" : undefined}
                    value={String(c.value ?? "")}
                    maxLength={c.op === "in" || c.op === "not_in" ? 2000 : 200}
                    onChange={(e) => setCondition(i, { value: e.target.value })}
                    aria-invalid={touched && (!String(c.value ?? "").trim() || badNumber)}
                    className="min-w-32 flex-1"
                  />
                )}
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => setConditions((cur) => cur.filter((_, j) => j !== i))}
                  aria-label={t("{{n}}. koşulu kaldır", { n })}
                >
                  <XIcon aria-hidden />
                </Button>
              </li>
            )
          })}
        </ul>
        {conditions.length < 10 && (
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="self-start"
            onClick={() => setConditions((cur) => [...cur, { field: fields[0] ?? "", op: "eq", value: "" }])}
          >
            <PlusIcon aria-hidden /> {t("Koşul ekle")}
          </Button>
        )}
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm font-medium">{t("Sonuç")}</legend>
        <div className="flex flex-wrap gap-2" role="radiogroup">
          {(Object.keys(EFFECTS) as Effect[]).map((value) => {
            const disabled = value === "approve" && !writable
            return (
              <label
                key={value}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer"}`}
              >
                <input
                  type="radio"
                  name={`${uid}-sonuc`}
                  className="size-4 accent-[var(--primary)]"
                  checked={effect === value}
                  disabled={disabled}
                  onChange={() => setEffect(value)}
                />
                {t(EFFECTS[value].label)}
              </label>
            )
          })}
        </div>
        <p className="text-[13px] text-muted-foreground">
          {effect === "deny"
            ? t("Araç çalışmaz; asistan kullanıcıya kuralın mesajını söyler.")
            : effect === "approve"
              ? t("Yazma aracı onaysız çalışacak olsa bile (API'de otomatik yazma) önce kullanıcının onayı istenir.")
              : t("Eşleşen çağrı için aşağıdaki kurallara bakılmaz. Olağan izinler (onaylı yazma) değişmez.")}
          {!writable && " " + t("Onay iste yalnızca onaylı yazma için açılmış araçlarda kullanılabilir.")}
        </p>
      </fieldset>

      <FormField
        id={`${uid}-mesaj`}
        label={t("Mesaj (isteğe bağlı)")}
        help={t(
          "Engellenince ya da onay istenirken asistana ve kullanıcıya gösterilir: “5 günden uzun izin için İK'ya yaz.”"
        )}
      >
        {(aria) => (
          <Textarea
            id={`${uid}-mesaj`}
            value={message}
            maxLength={300}
            rows={2}
            onChange={(e) => setMessage(e.target.value)}
            {...aria}
          />
        )}
      </FormField>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm font-medium">{t("Kapsam")}</legend>
        <p className="text-[13px] text-muted-foreground">
          {t("Hiçbirini seçmezsen bütün asistanlara ve kanallara uygulanır.")}
        </p>
        <div className="flex flex-wrap gap-x-4 gap-y-2" aria-label={t("Asistanlar")} role="group">
          {(assistants.data ?? []).map((a) => (
            <label key={a.id} className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-[var(--primary)]"
                checked={scope.includes(a.slug)}
                onChange={(e) => toggle(setScope, a.slug, e.target.checked)}
              />
              {a.name}
            </label>
          ))}
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-2" aria-label={t("Kanallar")} role="group">
          {(Object.keys(CHANNELS) as RuleChannel[]).map((c) => (
            <label key={c} className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-[var(--primary)]"
                checked={channels.includes(c)}
                onChange={(e) => toggle(setChannels, c, e.target.checked)}
              />
              {t(CHANNELS[c])}
            </label>
          ))}
        </div>
      </fieldset>

      {!invalid && (
        <TryRule connection={connection} tool={tool} draft={body()} draftId={rule?.id ?? null} fields={fields} />
      )}

      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      {touched && invalid && (
        <p role="alert" className="text-sm text-destructive">
          {t("Ad, koşul alanları ve değerleri dolu olmalı; “en çok / en az” için sayı gir.")}
        </p>
      )}
      <Button type="submit" disabled={save.isPending}>
        {save.isPending ? t("Kaydediliyor…") : rule ? t("Kuralı kaydet") : t("Kuralı ekle")}
      </Button>
    </form>
  )
}

/** Kaydetmeden dene: örnek girdiyle kayıtlı kurallar + düzenlenen kural ne der. */
function TryRule({
  connection,
  tool,
  draft,
  draftId,
  fields,
}: {
  connection: string
  tool: string
  draft: ToolRuleInput
  draftId: string | null
  fields: string[]
}) {
  const { t } = useTranslation()
  const uid = useId()
  const run = useTestRules()
  const [open, setOpen] = useState(false)
  const [args, setArgs] = useState(() =>
    JSON.stringify(Object.fromEntries(fields.filter((f) => !f.includes(".")).map((f) => [f, ""])), null, 2)
  )
  const [channel, setChannel] = useState<RuleChannel>(draft.channels?.[0] ?? "portal")
  const [assistant, setAssistant] = useState(draft.assistants?.[0] ?? "")
  const [result, setResult] = useState<ToolRuleTestResult | null>(null)
  let parsed: Record<string, unknown> | null = null
  try {
    const value: unknown = JSON.parse(args || "{}")
    parsed = value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null
  } catch {
    parsed = null
  }
  const target = tool === ALL ? "" : tool

  if (!open) {
    return (
      <Button type="button" variant="outline" className="self-start" onClick={() => setOpen(true)}>
        <FlaskConicalIcon aria-hidden /> {t("Dene")}
      </Button>
    )
  }
  const submit = () => {
    if (!parsed || !target) return
    run.mutate(
      {
        connection,
        tool: target,
        arguments: parsed,
        assistant,
        channel,
        draft,
        draft_id: draftId,
      },
      { onSuccess: setResult }
    )
  }
  return (
    <section aria-label={t("Kuralı dene")} className="flex flex-col gap-3 rounded-xl border bg-secondary/40 p-3">
      <p className="text-[13px] text-muted-foreground">
        {t(
          "Örnek bir araç girdisi yaz; kayıtlı kurallar ve bu taslak sırayla denenir. Hiçbir şey kaydedilmez, araç çalışmaz."
        )}
      </p>
      {!target && <p className="text-[13px] text-warning">{t("Denemek için belirli bir araç seç.")}</p>}
      <FormField
        id={`${uid}-girdi`}
        label={t("Araç girdisi (JSON)")}
        error={parsed ? undefined : t('Geçerli bir JSON nesnesi yaz: {"gun": 3}')}
      >
        {(aria) => (
          <Textarea
            id={`${uid}-girdi`}
            value={args}
            rows={4}
            className="font-mono text-xs"
            onChange={(e) => {
              setArgs(e.target.value)
              setResult(null)
            }}
            {...aria}
          />
        )}
      </FormField>
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField id={`${uid}-kanal`} label={t("Kanal")}>
          {(aria) => (
            <NativeSelect
              id={`${uid}-kanal`}
              value={channel}
              onChange={(e) => setChannel(e.target.value as RuleChannel)}
              {...aria}
            >
              {(Object.keys(CHANNELS) as RuleChannel[]).map((c) => (
                <NativeSelectOption key={c} value={c}>
                  {t(CHANNELS[c])}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <FormField id={`${uid}-asistan`} label={t("Asistan kısa adı (isteğe bağlı)")}>
          {(aria) => (
            <Input
              id={`${uid}-asistan`}
              value={assistant}
              onChange={(e) => setAssistant(e.target.value)}
              className="font-mono"
              translate="no"
              {...aria}
            />
          )}
        </FormField>
      </div>
      <Button
        type="button"
        size="sm"
        className="self-start"
        disabled={!parsed || !target || run.isPending}
        onClick={submit}
      >
        {run.isPending ? t("Deneniyor…") : t("Sonucu gör")}
      </Button>
      <div aria-live="polite">
        {run.isError && <p className="text-sm text-destructive">{errorMessage(run.error)}</p>}
        {result && (
          <p className="text-sm">
            {result.effect === null ? (
              t("Hiçbir kural eşleşmedi; araç olağan izinleriyle çalışır.")
            ) : (
              <>
                <StatusBadge tone={EFFECTS[result.effect].tone}>{t(EFFECTS[result.effect].label)}</StatusBadge>{" "}
                {t("“{{name}}” kuralı eşleşti.", { name: result.rule_name })}
                {result.message ? " " + result.message : ""}
              </>
            )}
          </p>
        )}
      </div>
    </section>
  )
}
