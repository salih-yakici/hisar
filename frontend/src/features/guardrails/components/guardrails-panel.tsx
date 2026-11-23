import { useState } from "react"
import { ShieldCheckIcon, ShieldOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { toast } from "sonner"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { sameInput, toInput } from "@/features/guardrails/schemas"
import { useGuardrails, useUpdateGuardrails } from "../hooks/use-guardrails"
import type { Guardrails, GuardrailsInput } from "../types"
import { ActionSelect, ScopeToggle } from "@/features/guardrails/components/guardrails-panel/controls-parts"
import { CustomRules } from "./guardrails-panel/custom-rules"
import { PreviewPanel } from "@/features/guardrails/components/guardrails-panel/preview-panel"

export const SAMPLE = k(
  "Merhaba, ben Ayşe Yılmaz. TC kimlik numaram 10000000146, telefonum 0532 123 45 67. Maaşımın yattığı IBAN: TR33 0006 1005 1978 6457 8413 26. E-posta: ayse@ornek.com.tr"
)
/** Koruma kuralları (docs/10, ADR-019): KVKK paketi + kurumun kuralları + metni dene. `compact`: dar kapta (sihirbazın
 * yan paneli) önizleme alta iner; `onSaved`: kayıttan sonra (yan panel kapanır). */
export function GuardrailsPanel({
  canManage,
  compact = false,
  onSaved,
}: {
  canManage: boolean
  compact?: boolean
  onSaved?: () => void
}) {
  const q = useGuardrails()
  if (q.isPending) return <LoadingSkeleton rows={6} />
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  // Kayıt sonrası sunucu yanıtı yeni taban olur: form ona göre sıfırlanır
  return (
    <GuardrailsForm
      key={q.data.applied_at ?? "ilk"}
      data={q.data}
      canManage={canManage}
      compact={compact}
      onSaved={onSaved}
    />
  )
}
function GuardrailsForm({
  data,
  canManage,
  compact,
  onSaved,
}: {
  data: Guardrails
  canManage: boolean
  compact: boolean
  onSaved?: () => void
}) {
  const saved = toInput(data)
  const [input, setInput] = useState<GuardrailsInput>(saved)
  const save = useUpdateGuardrails()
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
      onSaved?.()
    } catch {
      // hata aşağıda gösterilir
    }
  }

  return (
    <div className={cn("grid grid-cols-[minmax(0,1fr)] gap-6", !compact && "xl:grid-cols-[minmax(0,1fr)_380px]")}>
      <div className="flex min-w-0 flex-col gap-6">
        <section
          aria-labelledby="guard-status"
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
            <h2 id="guard-status" className="text-base font-semibold">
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

          <section aria-labelledby="guard-package" className="flex flex-col gap-3">
            <div>
              <h2 id="guard-package" className="text-base font-semibold">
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
            aria-labelledby="guard-scope"
            className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs"
          >
            <h2 id="guard-scope" className="text-base font-semibold">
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
