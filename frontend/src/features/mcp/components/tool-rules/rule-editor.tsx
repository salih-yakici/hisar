/** Kural düzenleyici: araç, koşullar (şema alanlarından öneri), etki, asistan ve kanal kapsamı. */
import { useId, useMemo } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { PlusIcon, XIcon } from "lucide-react"
import { useFieldArray, useForm, useWatch } from "react-hook-form"
import type { Path, PathValue } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { applyServerError } from "@/lib/form-errors"
import { useCreateRule, useMcpTools, useRuleApprovers, useRuleAssistants, useUpdateRule } from "../../hooks/use-mcp"
import { toolRuleSchemaFor, type ToolRuleFormValues } from "../../schemas"
import type { McpConnection, RuleChannel, ToolRule, ToolRuleInput } from "../../types"
import { EFFECTS, OPS, NO_VALUE, CHANNELS, ALL, schemaFields, valueText } from "@/features/mcp/tool-rule-labels"
import type { Effect, Op } from "@/features/mcp/tool-rule-labels"
import { ApproverPicker } from "./approver-picker"
import { TryRule } from "./try-rule"
import { InlineError } from "@/components/shared/inline-error"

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
  const form = useForm<ToolRuleFormValues>({
    defaultValues: {
      name: rule?.name ?? "",
      connection: rule?.connection ?? connections[0]?.slug ?? "",
      tool: rule?.tool ?? ALL,
      conditions: (rule?.conditions ?? []).map((c) => ({ field: c.field, op: c.op, value: valueText(c.value) })),
      effect: rule?.effect ?? "deny",
      message: rule?.message ?? "",
      assistants: rule?.assistants ?? [],
      channels: rule?.channels ?? [],
      approvers: rule?.approvers ?? [],
    },
    // Şema araç verisine bağlı (onaylı yazma): her doğrulamada o anki çizimin şeması
    resolver: (values, context, options) => zodResolver(schema)(values, context, options),
  })
  const conditionRows = useFieldArray({ control: form.control, name: "conditions" })
  const values = useWatch({ control: form.control }) as ToolRuleFormValues
  const { errors, submitCount } = form.formState
  const conn = connections.find((c) => c.slug === values.connection) ?? null
  const tools = useMcpTools(conn?.id ?? "")
  const selected = tools.data?.tools.find((x) => x.name === values.tool) ?? null
  const fields = useMemo(() => schemaFields(selected?.input_schema), [selected])
  const writable = values.tool === ALL || !!selected?.write_enabled
  // "Görevde kendisi yapsın" (ADR-049 eki): tek onaylı yazma aracı, yalnızca görev kanalı
  const autoable = values.tool !== ALL && !!selected?.write_enabled
  const schema = toolRuleSchemaFor({ writable, autoable })
  const ready = schema.safeParse(values).success
  const save = rule ? update : create
  // Onaylayıcı listesi yüklenemediyse kaydetme engellenir: seçim görünmeden "herkes onaylar"a düşülmez
  const approverList = useRuleApprovers(values.effect === "second")
  const approversMissing = values.effect === "second" && approverList.isError

  const set = <N extends Path<ToolRuleFormValues>>(name: N, value: PathValue<ToolRuleFormValues, N>) =>
    form.setValue(name, value, { shouldDirty: true, shouldValidate: submitCount > 0 })
  const toggle = <N extends "assistants" | "channels" | "approvers">(
    name: N,
    value: ToolRuleFormValues[N][number],
    on: boolean
  ) => {
    const cur = values[name] as ToolRuleFormValues[N][number][]
    set(name, (on ? [...cur, value] : cur.filter((x) => x !== value)) as PathValue<ToolRuleFormValues, N>)
  }

  const body = (v: ToolRuleFormValues): ToolRuleInput => ({
    name: v.name.trim(),
    connection: v.connection,
    tool: v.tool,
    conditions: v.conditions.map((c) => ({ ...c, value: NO_VALUE.includes(c.op) ? null : c.value })),
    effect: v.effect,
    message: v.message.trim(),
    assistants: v.assistants,
    channels: v.effect === "auto" ? ["task"] : (v.channels as RuleChannel[]),
    enabled: rule?.enabled ?? true,
    approvers: v.effect === "second" ? v.approvers : [],
  })

  const submit = form.handleSubmit(async (v) => {
    if (approversMissing) return
    let saved: ToolRule
    try {
      saved = rule ? await update.mutateAsync({ id: rule.id, body: body(v) }) : await create.mutateAsync(body(v))
    } catch (error) {
      applyServerError(form, error, {}, ["name", "message"])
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
  })

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{rule ? t("Kuralı düzenle") : t("Yeni kural")}</DialogTitle>
        <DialogDescription>
          {t("Bütün koşullar sağlanınca sonuç uygulanır. Koşul yoksa aracın her çağrısına uygulanır.")}
        </DialogDescription>
      </DialogHeader>

      <FormField id={`${uid}-name`} label={t("Kural adı")} error={errors.name?.message}>
        {(aria) => <Input id={`${uid}-name`} maxLength={80} {...aria} {...form.register("name")} />}
      </FormField>

      <div className="grid gap-4 sm:grid-cols-2">
        <FormField id={`${uid}-baglanti`} label={t("Bağlantı")}>
          {(aria) => (
            <NativeSelect
              id={`${uid}-baglanti`}
              {...aria}
              {...form.register("connection", { onChange: () => set("tool", ALL) })}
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
            <NativeSelect
              id={`${uid}-tool`}
              value={values.tool}
              onChange={(e) => set("tool", e.target.value)}
              {...aria}
            >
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
        {conditionRows.fields.length === 0 && (
          <p className="text-label text-muted-foreground">{t("Koşul yok: sonuç bu aracın her çağrısına uygulanır.")}</p>
        )}
        <ul className="flex flex-col gap-2">
          {conditionRows.fields.map((row, i) => {
            const n = i + 1
            const rowOp = values.conditions[i]?.op ?? row.op
            const rowErrors = errors.conditions?.[i]
            return (
              <li key={row.id} className="flex flex-wrap items-center gap-2 rounded-lg border p-2">
                <Input
                  aria-label={t("{{n}}. koşulun alanı", { n })}
                  placeholder={t("alan (ör. gun)")}
                  list={`${uid}-alanlar`}
                  maxLength={120}
                  aria-invalid={!!rowErrors?.field}
                  className="min-w-32 flex-1 font-mono"
                  translate="no"
                  {...form.register(`conditions.${i}.field`)}
                />
                <NativeSelect
                  aria-label={t("{{n}}. koşulun işlemi", { n })}
                  className="w-48"
                  {...form.register(`conditions.${i}.op`)}
                >
                  {(Object.keys(OPS) as Op[]).map((op) => (
                    <NativeSelectOption key={op} value={op}>
                      {t(OPS[op])}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
                {!NO_VALUE.includes(rowOp) && (
                  <Input
                    aria-label={t("{{n}}. koşulun değeri", { n })}
                    placeholder={rowOp === "in" || rowOp === "not_in" ? t("virgülle ayır") : t("değer")}
                    inputMode={rowOp === "lte" || rowOp === "gte" ? "decimal" : undefined}
                    maxLength={rowOp === "in" || rowOp === "not_in" ? 2000 : 200}
                    aria-invalid={!!rowErrors?.value}
                    className="min-w-32 flex-1"
                    {...form.register(`conditions.${i}.value`)}
                  />
                )}
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => conditionRows.remove(i)}
                  aria-label={t("{{n}}. koşulu kaldır", { n })}
                >
                  <XIcon aria-hidden />
                </Button>
              </li>
            )
          })}
        </ul>
        {conditionRows.fields.length < 10 && (
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="self-start"
            onClick={() =>
              conditionRows.append({ field: fields[0] ?? "", op: "eq", value: "" }, { shouldFocus: false })
            }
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
                  checked={values.effect === value}
                  disabled={disabled}
                  onChange={() => set("effect", value)}
                />
                {t(EFFECTS[value].label)}
              </label>
            )
          })}
        </div>
        <p className="text-label text-muted-foreground">
          {values.effect === "deny"
            ? t("Araç çalışmaz; asistan kullanıcıya kuralın mesajını söyler.")
            : values.effect === "approve"
              ? t("Yazma aracı onaysız çalışacak olsa bile (API'de otomatik yazma) önce kullanıcının onayı istenir.")
              : values.effect === "second"
                ? t(
                    "Dört göz: kullanıcı onaylayınca işlem bir de başka bir yöneticinin onayına gider; ikisi onaylamadan çalışmaz ve düzenlenemez. Portal sohbetinde ve görevde geçerli; API ve gömülü pencerede bu işlem yapılmaz."
                  )
                : values.effect === "auto"
                  ? t(
                      "Yalnızca otonom görevlerde ve kademe 3'e onaylanmış görevde: koşula uyan yazma onay beklemeden yapılır. Engelle ve Onay iste kuralları her zaman önce gelir."
                    )
                  : t("Eşleşen çağrı için aşağıdaki kurallara bakılmaz. Olağan izinler (onaylı yazma) değişmez.")}
          {!writable && " " + t("Onay iste yalnızca onaylı yazma için açılmış araçlarda kullanılabilir.")}
        </p>
        {values.effect === "second" && (
          <ApproverPicker value={values.approvers} onChange={(next) => set("approvers", next)} />
        )}
      </fieldset>

      <FormField
        id={`${uid}-mesaj`}
        label={t("Mesaj (isteğe bağlı)")}
        error={errors.message?.message}
        help={t(
          "Engellenince ya da onay istenirken asistana ve kullanıcıya gösterilir: “5 günden uzun izin için İK'ya yaz.”"
        )}
      >
        {(aria) => <Textarea id={`${uid}-mesaj`} maxLength={300} rows={2} {...aria} {...form.register("message")} />}
      </FormField>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm font-medium">{t("Kapsam")}</legend>
        <p className="text-label text-muted-foreground">
          {t("Hiçbirini seçmezsen bütün asistanlara ve kanallara uygulanır.")}
        </p>
        <div className="flex flex-wrap gap-x-4 gap-y-2" aria-label={t("Asistanlar")} role="group">
          {(assistants.data ?? []).map((a) => (
            <label key={a.id} className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-[var(--primary)]"
                checked={values.assistants.includes(a.slug)}
                onChange={(e) => toggle("assistants", a.slug, e.target.checked)}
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
                checked={values.effect === "auto" ? c === "task" : values.channels.includes(c)}
                disabled={values.effect === "auto"}
                onChange={(e) => toggle("channels", c, e.target.checked)}
              />
              {t(CHANNELS[c])}
            </label>
          ))}
        </div>
      </fieldset>

      {ready && (
        <TryRule
          connection={values.connection}
          tool={values.tool}
          draft={body(values)}
          draftId={rule?.id ?? null}
          fields={fields}
        />
      )}

      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      {submitCount > 0 && !ready && (
        <InlineError>{t("Ad, koşul alanları ve değerleri dolu olmalı; “en çok / en az” için sayı gir.")}</InlineError>
      )}
      <Button type="submit" disabled={save.isPending || approversMissing}>
        {save.isPending ? t("Kaydediliyor…") : rule ? t("Kuralı kaydet") : t("Kuralı ekle")}
      </Button>
    </form>
  )
}
