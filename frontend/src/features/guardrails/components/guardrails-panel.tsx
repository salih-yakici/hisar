import { useEffect, useId, useRef, useState } from "react"
import { EyeIcon, PlusIcon, ShieldCheckIcon, ShieldOffIcon, Trash2Icon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { cn } from "cn"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { ACTION_LABELS, checkRule, sameInput, templateExample, toInput } from "../form"
import { useGuardrails, usePreviewGuardrails, useSaveGuardrails } from "../hooks/use-guardrails"
import type { CustomRule, GuardrailAction, GuardrailPreview, Guardrails, GuardrailsInput } from "../types"

const SAMPLE = k(
  "Merhaba, ben Ayşe Yılmaz. TC kimlik numaram 10000000146, telefonum 0532 123 45 67. Maaşımın yattığı IBAN: TR33 0006 1005 1978 6457 8413 26. E-posta: ayse@ornek.com.tr"
)

/** Koruma kuralları (docs/10, ADR-019): KVKK paketi + kurumun kuralları + metni dene. */
export function GuardrailsPanel({ canManage }: { canManage: boolean }) {
  const q = useGuardrails()
  if (q.isPending) return <LoadingSkeleton rows={6} />
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  // Kayıt sonrası sunucu yanıtı yeni taban olur: form ona göre sıfırlanır
  return <GuardrailsForm key={q.data.applied_at ?? "ilk"} data={q.data} canManage={canManage} />
}

function GuardrailsForm({ data, canManage }: { data: Guardrails; canManage: boolean }) {
  const saved = toInput(data)
  const [input, setInput] = useState<GuardrailsInput>(saved)
  const save = useSaveGuardrails()
  const { t } = useTranslation()
  const dirty = !sameInput(input, saved)
  const entities = input.entities ?? {}
  const custom = input.custom ?? []
  const activeCount = Object.values(entities).filter((e) => e.enabled).length + custom.length
  const set = (patch: Partial<GuardrailsInput>) => setInput((cur) => ({ ...cur, ...patch }))

  async function onSave() {
    try {
      await save.mutateAsync(input)
      toast.success(input.enabled ? t("Koruma kuralları uygulandı.") : t("Koruma kuralları kapatıldı."))
    } catch {
      // hata aşağıda gösterilir
    }
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
      <div className="flex min-w-0 flex-col gap-6">
        <section
          aria-labelledby="koruma-durum"
          className={cn(
            "flex flex-col gap-4 rounded-xl border p-5 shadow-xs sm:flex-row sm:items-center",
            input.enabled ? "border-success/30 bg-success/5" : "bg-card"
          )}
        >
          <span
            className={cn(
              "flex size-11 shrink-0 items-center justify-center rounded-lg",
              input.enabled ? "bg-success/15 text-success" : "bg-secondary text-muted-foreground"
            )}
          >
            {input.enabled ? (
              <ShieldCheckIcon aria-hidden className="size-5" />
            ) : (
              <ShieldOffIcon aria-hidden className="size-5" />
            )}
          </span>
          <div className="flex min-w-0 flex-1 flex-col gap-0.5">
            <h2 id="koruma-durum" className="text-base font-semibold">
              {input.enabled ? t("Koruma açık") : t("Koruma kapalı")}
            </h2>
            <p className="text-sm text-muted-foreground">
              {input.enabled
                ? t("{{count}} kural; kişisel veriler modele ulaşmadan işlenir. Tüm asistanlarda ve API'de geçerli.", {
                    count: activeCount,
                  })
                : t("Kişisel veriler maskelenmez. Açınca kurallar tüm asistanlara ve API'ye uygulanır.")}
            </p>
            <p className="text-xs text-muted-foreground">
              {data.applied_at
                ? t("Son uygulama: {{date}}", { date: formatDateTime(data.applied_at) })
                : t("Henüz kaydedilmedi.")}
            </p>
          </div>
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch
              checked={input.enabled}
              onCheckedChange={(v) => set({ enabled: v })}
              disabled={!canManage}
              aria-label={t("Koruma kuralları")}
            />
            {input.enabled ? t("Açık") : t("Kapalı")}
          </label>
        </section>

        <fieldset disabled={!canManage} className="flex min-w-0 flex-col gap-6">
          <legend className="sr-only">{t("Koruma kuralları")}</legend>
          {!canManage && <p className="text-sm text-muted-foreground">{t("Kuralları kurum yöneticisi değiştirir.")}</p>}

          <section aria-labelledby="koruma-paket" className="flex flex-col gap-3">
            <div>
              <h2 id="koruma-paket" className="text-base font-semibold">
                {data.pack.name}
              </h2>
              <p className="text-sm text-muted-foreground">{data.pack.description}</p>
            </div>
            <ul className="grid gap-3 sm:grid-cols-2">
              {data.entities.map((e) => {
                const rule = entities[e.slug] ?? { enabled: e.enabled, action: e.action }
                const setRule = (patch: Partial<typeof rule>) =>
                  set({ entities: { ...entities, [e.slug]: { ...rule, ...patch } } })
                return (
                  <li
                    key={e.slug}
                    className={cn(
                      "flex flex-col gap-3 rounded-lg border p-4 transition-[border-color,background-color] duration-150",
                      rule.enabled ? "border-primary/40 bg-primary/5" : "bg-card"
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex min-w-0 flex-col gap-0.5">
                        <span className="text-sm font-medium">{e.name}</span>
                        <span className="text-xs text-muted-foreground">{e.description}</span>
                      </div>
                      <Switch
                        checked={rule.enabled}
                        onCheckedChange={(v) => setRule({ enabled: v })}
                        aria-label={e.name}
                      />
                    </div>
                    <div className="mt-auto flex items-center justify-between gap-3">
                      <code
                        className="rounded-sm bg-secondary px-1.5 py-0.5 font-mono text-xs text-muted-foreground"
                        translate="no"
                      >
                        [{e.label}_REDACTED]
                      </code>
                      <ActionSelect
                        value={rule.action}
                        onChange={(action) => setRule({ action })}
                        label={t("{{name}} eylemi", { name: e.name })}
                        disabled={!rule.enabled}
                      />
                    </div>
                  </li>
                )
              })}
            </ul>
          </section>

          <CustomRules
            rules={custom}
            max={data.max_rules}
            onChange={(next) => set({ custom: next })}
            canManage={canManage}
          />

          <section
            aria-labelledby="koruma-kapsam"
            className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs"
          >
            <h2 id="koruma-kapsam" className="text-base font-semibold">
              {t("Kapsam")}
            </h2>
            <ScopeToggle
              checked={input.scan_documents ?? true}
              onChange={(v) => set({ scan_documents: v })}
              title={t("Doküman parçalarında da uygula")}
              body={t(
                "Asistanın dokümanlardan bulduğu metinler de modele gitmeden işlenir. Kapalıysa yalnızca kullanıcının yazdığı."
              )}
            />
            <ScopeToggle
              checked={input.scan_output ?? false}
              onChange={(v) => set({ scan_output: v })}
              title={t("Model cevaplarını da tara")}
              body={t("Cevap kullanıcıya dönmeden de kurallar uygulanır. Biraz gecikme ekler.")}
            />
          </section>
        </fieldset>

        {canManage && (dirty || save.isError) && (
          <div
            role="region"
            aria-label={t("Kaydet")}
            className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 rounded-xl border bg-card/95 p-4 shadow-lg backdrop-blur-md"
          >
            <p className="min-w-0 flex-1 text-sm" aria-live="polite">
              {save.isError ? (
                <span className="text-destructive">{errorMessage(save.error)}</span>
              ) : (
                t("Kaydedilmemiş değişiklik var.")
              )}
            </p>
            <Button type="button" variant="ghost" disabled={save.isPending} onClick={() => setInput(saved)}>
              {t("Vazgeç")}
            </Button>
            <Button type="button" disabled={save.isPending || !dirty} onClick={() => void onSave()}>
              {save.isPending ? t("Uygulanıyor…") : t("Kaydet ve uygula")}
            </Button>
          </div>
        )}
      </div>

      {canManage && <PreviewPanel settings={input} />}
    </div>
  )
}

function ActionSelect({
  value,
  onChange,
  label,
  disabled,
}: {
  value: GuardrailAction
  onChange: (a: GuardrailAction) => void
  label: string
  disabled?: boolean
}) {
  const { t } = useTranslation()
  return (
    <NativeSelect
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value as GuardrailAction)}
      className="h-8 w-32 text-[13px]"
    >
      {(Object.keys(ACTION_LABELS) as GuardrailAction[]).map((a) => (
        <NativeSelectOption key={a} value={a}>
          {t(ACTION_LABELS[a])}
        </NativeSelectOption>
      ))}
    </NativeSelect>
  )
}

function ScopeToggle({
  checked,
  onChange,
  title,
  body,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  title: string
  body: string
}) {
  const id = useId()
  return (
    <div className="flex items-start justify-between gap-4">
      <label htmlFor={id} className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </label>
      <Switch id={id} checked={checked} onCheckedChange={onChange} aria-label={title} />
    </div>
  )
}

function CustomRules({
  rules,
  max,
  onChange,
  canManage,
}: {
  rules: CustomRule[]
  max: number
  onChange: (next: CustomRule[]) => void
  canManage: boolean
}) {
  const [draft, setDraft] = useState<CustomRule>({ kind: "kelime", label: "", value: "", action: "MASK" })
  const [error, setError] = useState<string | null>(null)
  const { t } = useTranslation()
  const full = rules.length >= max

  function add() {
    const checked = checkRule(draft, rules)
    if ("error" in checked) {
      setError(checked.error)
      return
    }
    onChange([...rules, checked.rule])
    setDraft({ ...draft, label: "", value: "" })
    setError(null)
  }

  return (
    <section aria-labelledby="koruma-ozel" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="koruma-ozel" className="text-base font-semibold">
            {t("Kurumunun kuralları")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("Gizli proje adları, müşteri kodları gibi kuruma özgü bilgiler.")}
          </p>
        </div>
        <span className="text-xs text-muted-foreground tabular-nums">
          {rules.length}/{max}
        </span>
      </div>

      {rules.length > 0 && (
        <ul className="flex flex-col divide-y rounded-lg border" aria-label={t("Kurallar")}>
          {rules.map((r, i) => (
            <li key={`${r.kind}-${r.value}`} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5">
              <StatusBadge tone="neutral">{r.kind === "kelime" ? t("Kelime") : t("Kalıp")}</StatusBadge>
              <span className="min-w-0 flex-1 basis-40 text-sm break-words">
                <span className="font-medium">{r.label}</span>
                <span className="text-muted-foreground"> · </span>
                <span className="font-mono text-[13px]" translate="no">
                  {r.value}
                </span>
              </span>
              <ActionSelect
                value={r.action}
                label={t("{{name}} eylemi", { name: r.label })}
                onChange={(action) => onChange(rules.map((x, j) => (j === i ? { ...x, action } : x)))}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={t("{{name}} kuralını sil", { name: r.label })}
                onClick={() => onChange(rules.filter((_, j) => j !== i))}
              >
                <Trash2Icon aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}

      {canManage && (
        <div className="flex flex-col gap-3 rounded-lg bg-secondary/50 p-4">
          <div role="group" aria-label={t("Kural türü")} className="flex gap-1 self-start rounded-lg bg-secondary p-1">
            {(["kelime", "kalip"] as const).map((kind) => (
              <button
                key={kind}
                type="button"
                aria-pressed={draft.kind === kind}
                onClick={() => setDraft({ ...draft, kind })}
                className={cn(
                  "h-8 rounded-md px-3 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  draft.kind === kind ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
                )}
              >
                {kind === "kelime" ? t("Kelime / ifade") : t("Kalıp")}
              </button>
            ))}
          </div>
          <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto] sm:items-start">
            <FormField id="kural-etiket" label={t("Etiket")}>
              {(aria) => (
                <Input
                  id="kural-etiket"
                  {...aria}
                  value={draft.label}
                  maxLength={24}
                  placeholder={draft.kind === "kelime" ? t("Gizli proje") : t("Müşteri kodu")}
                  onChange={(e) => setDraft({ ...draft, label: e.target.value })}
                />
              )}
            </FormField>
            <FormField
              id="kural-deger"
              label={draft.kind === "kelime" ? t("Kelime ya da ifade") : t("Kalıp")}
              error={error ?? undefined}
              help={
                draft.kind === "kelime"
                  ? t("Büyük/küçük harf fark etmez; geçtiği her yerde yakalanır.")
                  : t("# rakam, ? harf. Örnek: {{example}}", {
                      example: draft.value.trim()
                        ? `${draft.value.trim()} → ${templateExample(draft.value.trim())}`
                        : "MÜŞ-#### → MÜŞ-7777",
                    })
              }
            >
              {(aria) => (
                <Input
                  id="kural-deger"
                  {...aria}
                  value={draft.value}
                  maxLength={draft.kind === "kelime" ? 80 : 40}
                  className={cn(draft.kind === "kalip" && "font-mono")}
                  placeholder={draft.kind === "kelime" ? t("Proje Kartal") : "MÜŞ-####"}
                  onChange={(e) => setDraft({ ...draft, value: e.target.value })}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault()
                      add()
                    }
                  }}
                />
              )}
            </FormField>
            <div className="flex items-end gap-2 sm:pt-[22px]">
              <ActionSelect
                value={draft.action}
                label={t("Yeni kuralın eylemi")}
                onChange={(action) => setDraft({ ...draft, action })}
              />
              <Button type="button" variant="outline" onClick={add} disabled={full}>
                <PlusIcon aria-hidden /> {t("Ekle")}
              </Button>
            </div>
          </div>
          {full && <p className="text-xs text-muted-foreground">{t("Kural sınırı dolu.")}</p>}
        </div>
      )}
    </section>
  )
}

function PreviewPanel({ settings }: { settings: GuardrailsInput }) {
  const { t } = useTranslation()
  const [text, setText] = useState(() => t(SAMPLE))
  const [result, setResult] = useState<GuardrailPreview | null>(null)
  const [failed, setFailed] = useState<unknown>(null)
  const preview = usePreviewGuardrails()
  const latest = useRef(0)
  const { mutateAsync } = preview
  const key = JSON.stringify(settings)

  useEffect(() => {
    const id = ++latest.current
    const timer = setTimeout(() => {
      if (!text.trim()) return
      mutateAsync({ settings: JSON.parse(key) as GuardrailsInput, text })
        .then((r) => {
          if (id === latest.current) {
            setResult(r)
            setFailed(null)
          }
        })
        .catch((e: unknown) => {
          if (id === latest.current) setFailed(e)
        })
    }, 400)
    return () => clearTimeout(timer)
  }, [key, text, mutateAsync])

  return (
    <aside
      aria-labelledby="koruma-dene"
      className="flex min-w-0 flex-col gap-4 self-start rounded-xl border bg-card p-5 shadow-xs xl:sticky xl:top-20"
    >
      <h2 id="koruma-dene" className="flex items-center gap-2 text-base font-semibold">
        <EyeIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Metni dene")}
      </h2>
      <p className="text-xs text-muted-foreground">{t("Kaydetmeden, formdaki ayarlarla. Metin saklanmaz.")}</p>
      <FormField id="koruma-metin" label={t("Örnek metin")}>
        {(aria) => (
          <Textarea
            id="koruma-metin"
            {...aria}
            rows={6}
            maxLength={4000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        )}
      </FormField>
      <div className="flex flex-col gap-2" aria-live="polite">
        <span className="text-sm font-medium">{t("Modele giden")}</span>
        {failed != null ? (
          <p className="text-sm text-destructive">{errorMessage(failed)}</p>
        ) : !result ? (
          <p className="text-sm text-muted-foreground">{t("Hazırlanıyor…")}</p>
        ) : result.blocked_by ? (
          <p className="rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
            <Trans
              i18nKey="İstek engellenir: <b>{{rule}}</b> kuralı."
              values={{ rule: result.blocked_by }}
              components={{ b: <span className="font-medium" /> }}
            />
          </p>
        ) : (
          <p className="rounded-lg border bg-secondary/50 p-3 text-sm break-words whitespace-pre-line">
            <MaskedText text={result.text} />
          </p>
        )}
        {result && result.findings.length > 0 && failed == null && (
          <ul className="flex flex-wrap gap-1.5" aria-label={t("Bulunanlar")}>
            {result.findings.map((f) => (
              <li key={f.label}>
                <StatusBadge tone={f.action === "BLOCK" ? "danger" : "warning"}>
                  {f.label} × {f.count}
                </StatusBadge>
              </li>
            ))}
          </ul>
        )}
        {!settings.enabled && (
          <p className="text-xs text-muted-foreground">{t("Koruma kapalıyken metin değiştirilmeden gider.")}</p>
        )}
      </div>
    </aside>
  )
}

/** Maskeleme etiketlerini ([TCKN_REDACTED], [KEYWORD_REDACTED]) vurgular. */
function MaskedText({ text }: { text: string }) {
  const parts = text.split(/(\[[A-Z0-9_]{2,24}_REDACTED\])/)
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded-sm bg-warning/15 px-1 font-mono text-[12px] text-warning">
            {p}
          </mark>
        ) : (
          p
        )
      )}
    </>
  )
}
