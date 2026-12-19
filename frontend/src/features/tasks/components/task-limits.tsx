/** Görev ayarları (OT O4 §10, ADR-076 eki): kademe 3–4 eşikleri ve koruma sınırları. Kurum sahibi platform aralığında
 * değiştirir (pilotta gevşetebilir); diğerleri yalnızca görür. Kapasite, bütçe ve platform kararları operatörün; burada
 * yalnızca okunur. Her değişiklik denetime yazılır; sıkılaşan eşik bir sonraki tetikte görevi bir alt kademeye
 * indirebilir. */
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import type { TaskLimit } from "../api"
import { useResetTaskLimit, useUpdateTaskLimit, useTaskLimits } from "../hooks"
import { InlineError } from "@/components/shared/inline-error"
import { formatNumber } from "@/lib/format"
import { lookup } from "@/lib/lookup"

const GROUPS: { key: TaskLimit["group"]; title: string }[] = [
  { key: "level3", title: k("Kademe 3 şartları") },
  { key: "level4", title: k("Kademe 4 şartları") },
  { key: "guard", title: k("Koruma sınırları") },
  { key: "email", title: k("E-posta") },
  { key: "platform", title: k("Platform (operatör)") },
]

const LABELS = {
  task_autonomy_min_score: k("Değerlendirmede en az geçme (%)"),
  task_autonomy_max_unstable_pct: k("Kararsız soru en çok (%)"),
  task_autonomy_min_repeats: k("Değerlendirme en az tekrar"),
  task_autonomy_eval_max_age_days: k("Değerlendirme en eski (gün)"),
  task_autonomy_cases_per_tool: k("Araç başına en az soru"),
  task_full_min_days: k("Kademe 3'te en az (gün)"),
  task_full_min_auto_writes: k("En az onaysız yazma"),
  task_full_max_failure_pct: k("Başarısız yazma en çok (%)"),
  task_full_max_lowerings: k("Kademe inişi en çok"),
  task_full_min_score: k("Değerlendirmede en az geçme (%)"),
  task_failures_to_pause: k("Üst üste başarısız koşuda durdur"),
  task_auto_writes_per_run: k("Koşu başına onaysız yazma"),
  task_auto_writes_per_day: k("Günde onaysız yazma"),
  task_auto_dedupe_h: k("Aynı işlemi tekrar onaya düşür (saat)"),
  task_auto_failures_to_lower: k("24 saatte başarısız yazmada indir"),
  task_memory_items: k("Görev belleğinde en çok kayıt"),
  subtasks_per_run: k("Koşu başına alt görev (0 = sınırsız)"),
  run_token_budget: k("Koşu başına jeton bütçesi (0 = sınırsız)"),
  subtask_output_chars: k("Alt görev sonucunun uzunluğu (karakter)"),
  plan_steps_per_run: k("Koşu başına plan adımı (yeniden plan dahil)"),
  plan_timeout_s: k("Planın en uzun süresi (sn)"),
  plan_token_budget: k("Planın jeton bütçesi"),
  plan_escalate_after_calls: k("Plansız işte plana geçmeden önceki araç çağrısı (0 = kapalı)"),
  task_result_email: k("Görev sonucu maskeli e-postayla gönderilebilir (1/0)"),
  tasks_per_tenant: k("Kurumda en çok görev"),
  tasks_per_user: k("Kişi başına en çok görev"),
  task_runs_per_day: k("Günde görev koşusu"),
  task_triggers_per_hour: k("Görev başına saatte olay"),
  task_approval_ttl_s: k("Onay bekleme süresi (sn)"),
  task_full_autonomy_allowed: k("Tam otonomi platformca açık (1/0)"),
  task_tpm: k("Dakikada token (0 = sınırsız)"),
  task_run_max_spend_cents: k("Harcama sınırı (kuruş, 0 = yok)"),
} as const

export function TaskLimits() {
  const { t } = useTranslation()
  const limits = useTaskLimits()
  return (
    <details className="group rounded-xl border bg-card shadow-xs">
      <summary className="cursor-pointer rounded-xl p-4 text-sm font-medium focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
        {t("Görev ayarları")}{" "}
        <span className="ml-1 font-normal text-muted-foreground">{t("kademe eşikleri ve koruma sınırları")}</span>
      </summary>
      <div className="flex flex-col gap-4 border-t p-4">
        {limits.isPending ? (
          <LoadingSkeleton rows={3} />
        ) : limits.isError ? (
          <InlineError as="div" className="flex flex-wrap items-center gap-2 text-sm">
            {errorMessage(limits.error)}
            <Button size="sm" variant="ghost" onClick={() => void limits.refetch()}>
              {t("Tekrar dene")}
            </Button>
          </InlineError>
        ) : (
          <>
            <p className="text-label text-muted-foreground">
              {t(
                "Kurum sahibi değerleri platformun izin verdiği aralıkta değiştirir; her değişiklik denetime yazılır. Platform satırlarını operatör ayarlar."
              )}
            </p>
            {limits.data.autonomous_tasks > 0 && (
              <p role="status" className="rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm">
                {t(
                  "{{count}} görev kendisi yapıyor. Bir şartı sıkılaştırırsan tutmayan görev bir sonraki çalışmasında bir alt kademeye iner.",
                  { count: limits.data.autonomous_tasks }
                )}
              </p>
            )}
            {GROUPS.map((g) => {
              const rows = limits.data.limits.filter((r) => r.group === g.key)
              if (!rows.length) return null
              return (
                <section key={g.key} className="flex flex-col gap-2" aria-label={t(g.title)}>
                  <h3 className="text-sm font-semibold">{t(g.title)}</h3>
                  <ul className="flex flex-col divide-y">
                    {rows.map((r) => (
                      <LimitRow key={r.key} row={r} />
                    ))}
                  </ul>
                </section>
              )
            })}
          </>
        )}
      </div>
    </details>
  )
}

function LimitRow({ row }: { row: TaskLimit }) {
  const { t } = useTranslation()
  const id = useId()
  const save = useUpdateTaskLimit()
  const reset = useResetTaskLimit()
  const [draft, setDraft] = useState(String(row.value))
  const value = Number(draft)
  const valid =
    draft.trim() !== "" &&
    Number.isInteger(value) &&
    (row.min == null || value >= row.min) &&
    (row.max == null || value <= row.max)
  const busy = save.isPending || reset.isPending
  const label = t(lookup(LABELS, row.key) ?? row.key)
  const range =
    row.min != null && row.max != null
      ? t("aralık {{min}}–{{max}} · varsayılan {{default}}", {
          min: formatNumber(row.min),
          max: formatNumber(row.max),
          default: formatNumber(row.default),
        })
      : t("varsayılan {{default}}", { default: formatNumber(row.default) })
  const submit = async () => {
    try {
      await save.mutateAsync({ key: row.key, value })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("“{{label}}” {{value}} oldu.", { label, value }))
  }
  const back = async () => {
    try {
      await reset.mutateAsync(row.key)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    setDraft(String(row.default))
    toast.success(t("“{{label}}” varsayılana döndü.", { label }))
  }
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-2">
      <div className="flex min-w-0 flex-col gap-0.5">
        <label htmlFor={row.editable ? id : undefined} className="flex flex-wrap items-center gap-2 text-sm">
          {label}
          {row.set_by === "tenant" && <StatusBadge tone="warning">{t("Kurum değiştirdi")}</StatusBadge>}
          {row.set_by === "operator" && <StatusBadge tone="neutral">{t("Operatör ayarladı")}</StatusBadge>}
        </label>
        <span id={`${id}-range`} className="text-label text-muted-foreground tabular-nums">
          {range}
        </span>
      </div>
      {row.editable ? (
        <div className="flex flex-wrap items-center gap-2">
          <Input
            id={id}
            type="number"
            inputMode="numeric"
            min={row.min ?? 0}
            max={row.max ?? undefined}
            aria-describedby={`${id}-range`}
            aria-invalid={!valid}
            className="w-24 tabular-nums"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button size="sm" disabled={busy || !valid || value === row.value} onClick={() => void submit()}>
            {t("Kaydet")}
          </Button>
          {row.set_by === "tenant" && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void back()}>
              {t("Varsayılana dön")}
            </Button>
          )}
        </div>
      ) : (
        <span className="text-sm font-medium tabular-nums">{formatNumber(row.value)}</span>
      )}
    </li>
  )
}
