/** Kural düzenleyici: araç, koşullar (şema alanlarından öneri), etki, asistan ve kanal kapsamı. */
import { useId, useMemo, useState } from "react"
import type { FormEvent } from "react"
import { PlusIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { useCreateRule, useMcpTools, useRuleApprovers, useRuleAssistants, useUpdateRule } from "../../hooks/use-mcp"
import type { McpConnection, RuleChannel, ToolRule, ToolRuleCondition, ToolRuleInput } from "../../types"
import { EFFECTS, OPS, NO_VALUE, CHANNELS, ALL, valueText } from "./labels"
import type { Effect, Op } from "./labels"
import { ApproverPicker } from "./approver-picker"
import { TryRule } from "./try-rule"

/** Girdi şemasındaki alanlar (iç içe olanlar noktayla): koşul alanına öneri. */
function schemaFields(schema: unknown, prefix = "", depth = 0): string[] {
  const props = (schema as { properties?: Record<string, unknown> } | null)?.properties
  if (!props || typeof props !== "object" || depth > 3) return []
  return Object.entries(props).flatMap(([name, sub]) => [
    prefix + name,
    ...schemaFields(sub, `${prefix}${name}.`, depth + 1),
  ])
}
export function RuleEditor({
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
  const [approvers, setApprovers] = useState<string[]>(rule?.approvers ?? [])
  const [touched, setTouched] = useState(false)
  const conn = connections.find((c) => c.slug === connection) ?? null
  const tools = useMcpTools(conn?.id ?? "")
  const selected = tools.data?.tools.find((x) => x.name === tool) ?? null
  const fields = useMemo(() => schemaFields(selected?.input_schema), [selected])
  const writable = tool === ALL || !!selected?.write_enabled
  // "Görevde kendisi yapsın" (ADR-049 eki): tek onaylı yazma aracı, yalnızca görev kanalı
  const autoable = tool !== ALL && !!selected?.write_enabled
  const save = rule ? update : create
  // Onaylayıcı listesi yüklenemediyse kaydetme engellenir: seçim görünmeden "herkes onaylar"a düşülmez
  const approverList = useRuleApprovers(effect === "second")
  const approversMissing = effect === "second" && approverList.isError

  const body = (): ToolRuleInput => ({
    name: name.trim(),
    connection,
    tool,
    conditions: conditions.map((c) => ({ ...c, value: NO_VALUE.includes(c.op) ? null : c.value })),
    effect,
    message: message.trim(),
    assistants: scope,
    channels: effect === "auto" ? ["task"] : channels,
    enabled: rule?.enabled ?? true,
    approvers: effect === "second" ? approvers : [],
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
    ((effect === "approve" || effect === "second") && !writable) ||
    (effect === "auto" && !autoable)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setTouched(true)
    if (invalid || approversMissing) return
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
        id={`${uid}-name`}
        label={t("Kural adı")}
        error={touched && !name.trim() ? t("Kurala bir ad ver.") : undefined}
      >
        {(aria) => (
          <Input id={`${uid}-name`} value={name} maxLength={80} onChange={(e) => setName(e.target.value)} {...aria} />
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
        <FormField id={`${uid}-tool`} label={t("Araç")}>
          {(aria) => (
            <NativeSelect id={`${uid}-tool`} value={tool} onChange={(e) => setTool(e.target.value)} {...aria}>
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
            const disabled =
              ((value === "approve" || value === "second") && !writable) || (value === "auto" && !autoable)
            return (
              <label
                key={value}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer"}`}
              >
                <input
                  type="radio"
                  name={`${uid}-result`}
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
              : effect === "second"
                ? t(
                    "Dört göz: kullanıcı onaylayınca işlem bir de başka bir yöneticinin onayına gider; ikisi onaylamadan çalışmaz ve düzenlenemez. Portal sohbetinde ve görevde geçerli; API ve gömülü pencerede bu işlem yapılmaz."
                  )
                : effect === "auto"
                  ? t(
                      "Yalnızca otonom görevlerde ve kademe 3'e onaylanmış görevde: koşula uyan yazma onay beklemeden yapılır. Engelle ve Onay iste kuralları her zaman önce gelir."
                    )
                  : t("Eşleşen çağrı için aşağıdaki kurallara bakılmaz. Olağan izinler (onaylı yazma) değişmez.")}
          {!writable && " " + t("Onay iste yalnızca onaylı yazma için açılmış araçlarda kullanılabilir.")}
        </p>
        {effect === "second" && <ApproverPicker value={approvers} onChange={setApprovers} />}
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
                checked={effect === "auto" ? c === "task" : channels.includes(c)}
                disabled={effect === "auto"}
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
      <Button type="submit" disabled={save.isPending || approversMissing}>
        {save.isPending ? t("Kaydediliyor…") : rule ? t("Kuralı kaydet") : t("Kuralı ekle")}
      </Button>
    </form>
  )
}
