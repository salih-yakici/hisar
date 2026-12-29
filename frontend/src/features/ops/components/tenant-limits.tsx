import { useState } from "react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useTenantLimits } from "../hooks"
import type { OpsLimit } from "../types"
import { LimitDialog } from "./limit-dialog"
import { formatLimit, limitLabel } from "@/lib/limits/labels"

const GROUPS: Record<string, string> = {
  chat: k("Sohbet ve ajan"),
  rate: k("Hız"),
  content: k("Doküman, asistan, araç"),
  account: k("Hesap"),
  tasks: k("Otonom görevler"),
  voice: k("Ses"),
}

/** Kapasite (ADR-087): eşzamanlılık, sıra ve hız — darboğazda ilk bakılanlar en üstte. */
const CAPACITY = [
  "agent_concurrency",
  "agent_queue_wait_s",
  "agent_queue_wait_background_s",
  "team_tpm",
  "team_rpm",
  "task_tpm",
  "background_runs_per_tenant",
  "sandbox_concurrency",
  "sandbox_active_per_tenant",
  "sandbox_queue_wait_s",
]

/**
 * Kurum kısıtları (ADR-032 › 3b): `make limit-set`in konsol karşılığı, aynı kurallar — tek seferde en çok
 * iki katı, gerekçe zorunlu, denetim kaydı. Platform varsayılanı ve model bağlamı buradan değişmez. Aranabilir:
 * ad, anahtar, ipucu (limits.toml yorumu) ve grup; "yalnızca kuruma özel" süzgeci; kapasite kartı en üstte.
 */
export function TenantLimits({ slug }: { slug: string }) {
  const { t } = useTranslation()
  const limits = useTenantLimits(slug)
  const [editing, setEditing] = useState<OpsLimit | null>(null)
  const [resetting, setResetting] = useState<OpsLimit | null>(null)
  const [query, setQuery] = useState("")
  const [onlyCustom, setOnlyCustom] = useState(false)
  if (limits.isPending) return <LoadingSkeleton rows={6} />
  if (limits.isError) return <ErrorState error={limits.error} onRetry={() => void limits.refetch()} />
  const { rows, changes, model_context } = limits.data
  const term = query.trim().toLocaleLowerCase("tr")
  const matches = (r: OpsLimit) =>
    (!onlyCustom || r.override != null) &&
    (!term ||
      [limitLabel(r.key), r.key, r.hint, t(GROUPS[r.group] ?? r.group)]
        .join(" ")
        .toLocaleLowerCase("tr")
        .includes(term))
  const visible = rows.filter(matches)
  const custom = rows.filter((r) => r.override != null).length
  const sections: [string, string, OpsLimit[]][] = [
    [
      "capacity",
      t("Kapasite: eşzamanlılık, sıra ve hız"),
      CAPACITY.map((k) => visible.find((r) => r.key === k)).filter((r): r is OpsLimit => !!r),
    ],
    ...Object.entries(GROUPS).map(([group, label]): [string, string, OpsLimit[]] => [
      group,
      t(label),
      visible.filter((r) => r.group === group && !CAPACITY.includes(r.key)),
    ]),
  ]
  return (
    <section aria-labelledby="limits-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="limits-title" className="text-base font-semibold">
          {t("Kısıtlar")}
        </h2>
        <p className="text-label text-muted-foreground">
          {t(
            "Kuruma özel değer tek seferde en çok iki katına çıkar; gerekçe denetim kaydına geçer. Platform varsayılanı limits.toml'da, model bağlamı ({{context}}) models.toml'da değişir.",
            { context: formatLimit("chat_history_tokens", model_context) }
          )}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="limits-search" className="sr-only">
          {t("Ayarlarda ara")}
        </label>
        <Input
          id="limits-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t("Ara: ör. sıra, token, sandbox, görev, bellek")}
          className="max-w-md min-w-0 flex-1 basis-64"
        />
        <Button
          type="button"
          variant={onlyCustom ? "default" : "outline"}
          size="sm"
          aria-pressed={onlyCustom}
          onClick={() => setOnlyCustom(!onlyCustom)}
        >
          {t("Yalnızca kuruma özel ({{count}})", { count: custom })}
        </Button>
        <span className="text-label text-muted-foreground tabular-nums" aria-live="polite">
          {t("{{shown}} / {{total}} ayar", { shown: visible.length, total: rows.length })}
        </span>
      </div>
      {visible.length === 0 ? (
        <p className="rounded-xl border border-dashed p-6 text-sm text-muted-foreground">
          {onlyCustom && !term
            ? t("Bu kurumda kuruma özel ayar yok; hepsi önerilen varsayılanı izliyor.")
            : t("Aramayla eşleşen ayar yok. Başka bir kelime dene: ayarın adı, anahtarı ya da ne işe yaradığı.")}
        </p>
      ) : (
        sections
          .filter(([, , list]) => list.length > 0)
          .map(([id, label, list]) => (
            <div
              key={id}
              className={
                "flex flex-col gap-1 rounded-xl border bg-card p-4 shadow-xs" +
                (id === "capacity" ? " border-primary/40" : "")
              }
            >
              <h3 className="flex items-center gap-2 text-sm font-semibold">
                {label}
                <span className="text-xs font-normal text-muted-foreground tabular-nums">{list.length}</span>
              </h3>
              <ul className="flex flex-col divide-y">
                {list.map((r) => (
                  <LimitItem key={r.key} row={r} onEdit={() => setEditing(r)} onReset={() => setResetting(r)} />
                ))}
              </ul>
            </div>
          ))
      )}
      {changes.length > 0 && (
        <details className="text-label">
          <summary className="w-fit cursor-pointer text-muted-foreground hover:text-foreground">
            {t("Son değişiklikler ({{count}})", { count: changes.length })}
          </summary>
          <ol className="mt-2 flex flex-col divide-y">
            {changes.map((c, i) => (
              <li key={i} className="flex flex-col gap-0.5 py-2">
                <span>
                  <span className="font-mono" translate="no">
                    {c.key}
                  </span>
                  {": "}
                  {c.old == null ? "—" : formatLimit(c.key, c.old)} → {c.new == null ? "—" : formatLimit(c.key, c.new)}
                  {c.reset && ` (${t("varsayılana dönüldü")})`}
                </span>
                <span className="text-muted-foreground">
                  {formatDateTime(c.at)} · {c.by.replace(/^ops:/, "")} · {c.reason}
                </span>
              </li>
            ))}
          </ol>
        </details>
      )}
      {editing && <LimitDialog slug={slug} row={editing} onClose={() => setEditing(null)} />}
      {resetting && <LimitDialog slug={slug} row={resetting} reset onClose={() => setResetting(null)} />}
    </section>
  )
}

function LimitItem({ row: r, onEdit, onReset }: { row: OpsLimit; onEdit: () => void; onReset: () => void }) {
  const { t } = useTranslation()
  const label = limitLabel(r.key)
  return (
    <li className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 py-3">
      <div className="flex min-w-0 flex-1 basis-72 flex-col gap-0.5">
        <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
          {label}
          {r.override != null && <StatusBadge tone="warning">{t("Kuruma özel")}</StatusBadge>}
        </span>
        {r.hint && <span className="text-label text-muted-foreground">{r.hint}</span>}
        <span className="font-mono text-xs text-muted-foreground/80" translate="no">
          {r.key}
        </span>
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-1">
        <dl className="grid min-w-44 grid-cols-[auto_1fr] gap-x-3 text-label tabular-nums">
          <dt className="text-muted-foreground">{t("Bu kurum")}</dt>
          <dd className="text-right font-semibold">{formatLimit(r.key, r.effective)}</dd>
          <dt className="text-muted-foreground">{t("Önerilen")}</dt>
          <dd className="text-right">{formatLimit(r.key, r.default)}</dd>
        </dl>
        <div className="flex gap-1">
          <Button variant="outline" size="sm" onClick={onEdit} aria-label={t("{{label}}: değiştir", { label })}>
            {t("Değiştir")}
          </Button>
          {r.override != null && (
            <Button variant="ghost" size="sm" onClick={onReset} aria-label={t("{{label}}: varsayılana dön", { label })}>
              {t("Önerilene dön")}
            </Button>
          )}
        </div>
      </div>
    </li>
  )
}
