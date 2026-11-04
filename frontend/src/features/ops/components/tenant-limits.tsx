import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { formatDateTime, numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import { useResetTenantLimit, useSetTenantLimit, useTenantLimits } from "../hooks"
import type { OpsLimit } from "../types"

const GROUPS: Record<string, string> = {
  chat: k("Sohbet ve ajan"),
  rate: k("Hız"),
  content: k("Doküman, asistan, araç"),
  account: k("Hesap"),
  tasks: k("Otonom görevler"),
}

/** Kısıtın okunur adı ve birimi (anahtar backend'den; açıklama çeviri anahtarı). */
const LABELS: Record<string, [string, "tokens" | "bytes" | "days" | "seconds" | "count"]> = {
  chat_history_tokens: [k("Sohbet geçmişi penceresi"), "tokens"],
  request_input_tokens: [k("İstek başına girdi"), "tokens"],
  request_output_tokens: [k("İstek başına çıktı"), "tokens"],
  agent_max_turns: [k("Ajan tur sınırı"), "count"],
  agent_tool_calls_per_run: [k("Koşu başına araç çağrısı (0 = sınırsız)"), "count"],
  agent_calls_per_tool: [k("Koşuda aynı aracın çağrısı (0 = sınırsız)"), "count"],
  memory_enabled: [k("Bellek açık (1/0)"), "count"],
  memory_items_per_scope: [k("Kullanıcı ya da asistan başına not"), "count"],
  memory_note_chars: [k("Notun uzunluğu (karakter)"), "count"],
  memory_recall_top_k: [k("Koşu başında bağlama giren not"), "count"],
  memory_min_score_pct: [k("Bellek benzerlik eşiği (%)"), "count"],
  memory_retention_days: [k("Notun saklama süresi"), "days"],
  context_summary_trigger_pct: [k("Özet eşiği: bağlam bütçesinin yüzdesi (0 = kapalı)"), "count"],
  context_summary_keep: [k("Özetten sonra kalan son ileti"), "count"],
  context_summary_tokens: [k("Özetin en çok uzunluğu"), "tokens"],
  agent_concurrency: [k("Eşzamanlı asistan"), "count"],
  agent_queue_wait_s: [k("Sırada bekleme (sohbet)"), "seconds"],
  agent_queue_wait_background_s: [k("Sırada bekleme (arka plan)"), "seconds"],
  tool_call_timeout_s: [k("Araç zaman aşımı"), "seconds"],
  context_chunks: [k("Aramada en çok parça"), "count"],
  conversation_messages_max: [k("Konuşma başına ileti"), "count"],
  conversation_retention_days: [k("Konuşma saklama"), "days"],
  team_tpm: [k("Dakikada token (kurum)"), "tokens"],
  team_rpm: [k("Dakikada istek (kurum)"), "count"],
  agent_calls_per_minute: [k("Dakikada asistan çağrısı (portal)"), "count"],
  search_per_minute: [k("Dakikada arama"), "count"],
  upload_per_hour: [k("Saatte yükleme"), "count"],
  eval_runs_per_day: [k("Günde değerlendirme"), "count"],
  collections_per_tenant: [k("Koleksiyon"), "count"],
  documents_per_collection: [k("Koleksiyon başına doküman"), "count"],
  document_max_bytes: [k("Doküman boyutu"), "bytes"],
  chunks_per_tenant: [k("Toplam parça"), "count"],
  assistants_per_tenant: [k("Asistan"), "count"],
  tools_per_assistant: [k("Asistan başına araç"), "count"],
  skills_per_assistant: [k("Asistan başına skill"), "count"],
  assistant_prompt_max_chars: [k("Asistan talimatı (karakter)"), "count"],
  mcp_connections_per_tenant: [k("MCP bağlantısı"), "count"],
  mcp_per_assistant: [k("Asistan başına bağlı sistem"), "count"],
  tools_selected_per_run: [k("Çalıştırmada modele verilen araç"), "count"],
  guardrail_rules_per_tenant: [k("Koruma kuralı"), "count"],
  eval_cases_per_assistant: [k("Asistan başına değerlendirme sorusu"), "count"],
  users_per_tenant: [k("Kullanıcı"), "count"],
  invites_per_day: [k("Günde davet"), "count"],
  keys_per_tenant: [k("API anahtarı"), "count"],
  key_create_per_day: [k("Günde anahtar oluşturma"), "count"],
  user_monthly_tokens: [k("Kişi başına aylık token (0 = sınırsız)"), "tokens"],
  user_budget_warn_pct: [k("Kişiye uyarı eşiği (%)"), "count"],
  value_minutes_per_run: [k("Değer raporu: bir işin önerilen kazancı (dk)"), "count"],
  tasks_per_tenant: [k("Görev (0 = kurumda kapalı)"), "count"],
  tasks_per_user: [k("Kullanıcı başına görev"), "count"],
  task_runs_per_day: [k("Günde görev koşusu"), "count"],
  task_triggers_per_hour: [k("Görev başına saatte olay"), "count"],
  task_approval_ttl_s: [k("Görev onayının ömrü"), "seconds"],
  task_failures_to_pause: [k("Kaç hatada görev dursun (1–5)"), "count"],
  task_auto_writes_per_run: [k("Kademe 3: koşu başına onaysız yazma"), "count"],
  task_auto_writes_per_day: [k("Kademe 3: günde onaysız yazma"), "count"],
  task_auto_dedupe_h: [k("Kademe 3: aynı işlem tekrar koruması (saat)"), "count"],
  subtasks_per_run: [k("Koşu başına alt görev (0 = sınırsız)"), "count"],
  run_token_budget: [k("Koşu başına jeton bütçesi (0 = sınırsız)"), "tokens"],
  subtask_output_chars: [k("Alt görev sonucunun uzunluğu (karakter)"), "count"],
  task_auto_failures_to_lower: [k("Kademe 3: kaç hatada iner"), "count"],
  task_autonomy_min_score: [k("Kademe 3: ölçüm en az (%)"), "count"],
  task_autonomy_max_unstable_pct: [k("Kademe 3: kararsız en çok (%)"), "count"],
  task_autonomy_min_repeats: [k("Kademe 3: ölçüm tekrarı en az"), "count"],
  task_autonomy_eval_max_age_days: [k("Kademe 3: ölçüm yaşı en çok"), "days"],
  task_autonomy_cases_per_tool: [k("Kademe 3: araç başına soru"), "count"],
  task_full_min_days: [k("Kademe 4: kademe 3'te en az"), "days"],
  task_full_min_auto_writes: [k("Kademe 4: en az onaysız yazma"), "count"],
  task_full_max_failure_pct: [k("Kademe 4: hata en çok (%)"), "count"],
  task_full_max_lowerings: [k("Kademe 4: iniş en çok"), "count"],
  task_full_min_score: [k("Kademe 4: ölçüm en az (%)"), "count"],
  task_full_autonomy_allowed: [k("Kademe 4 izinli (1/0)"), "count"],
  task_tpm: [k("Görev: dakikada token"), "tokens"],
  task_run_max_spend_cents: [k("Görev: harcama sınırı (kuruş)"), "count"],
  task_memory_items: [k("Görev belleği: en çok kayıt"), "count"],
}

function show(key: string, value: number): string {
  const unit = LABELS[key]?.[1] ?? "count"
  const nf = numberFormat()
  if (value === 0 && (unit === "count" || unit === "tokens")) return translate("sınırsız")
  if (unit === "bytes") return `${nf.format(Math.round(value / 1024 / 1024))} MB`
  if (unit === "tokens") return translate("{{n}} token", { n: nf.format(value) })
  if (unit === "days") return translate("{{n}} gün", { n: nf.format(value) })
  if (unit === "seconds") return translate("{{n}} sn", { n: nf.format(value) })
  return nf.format(value)
}

/**
 * Kurum kısıtları (ADR-032 › 3b): `make limit-set`in konsol karşılığı, aynı kurallar — tek seferde en çok
 * iki katı, gerekçe zorunlu, denetim kaydı. Platform varsayılanı ve model bağlamı buradan değişmez.
 */
export function TenantLimits({ slug }: { slug: string }) {
  const { t } = useTranslation()
  const limits = useTenantLimits(slug)
  const [editing, setEditing] = useState<OpsLimit | null>(null)
  const [resetting, setResetting] = useState<OpsLimit | null>(null)
  if (limits.isPending) return <LoadingSkeleton rows={6} />
  if (limits.isError) return <ErrorState error={limits.error} onRetry={() => void limits.refetch()} />
  const { rows, changes, model_context } = limits.data
  return (
    <section aria-labelledby="limits-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h2 id="limits-title" className="text-base font-semibold">
          {t("Kısıtlar")}
        </h2>
        <p className="text-[13px] text-muted-foreground">
          {t(
            "Kuruma özel değer tek seferde en çok iki katına çıkar; gerekçe denetim kaydına geçer. Platform varsayılanı limits.toml'da, model bağlamı ({{context}}) models.toml'da değişir.",
            { context: show("chat_history_tokens", model_context) }
          )}
        </p>
      </div>
      {Object.entries(GROUPS).map(([group, label]) => (
        <div key={group} className="flex flex-col gap-2">
          <h3 className="text-sm font-medium">{t(label)}</h3>
          <div className="overflow-x-auto rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("Kısıt")}</TableHead>
                  <TableHead className="text-right">{t("Önerilen varsayılan")}</TableHead>
                  <TableHead className="text-right">{t("Bu kurum")}</TableHead>
                  <TableHead className="sr-only">{t("İşlemler")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows
                  .filter((r) => r.group === group)
                  .map((r) => (
                    <TableRow key={r.key}>
                      <TableCell>
                        <span className="flex flex-col">
                          <span>{t(LABELS[r.key]?.[0] ?? r.key)}</span>
                          <span className="font-mono text-xs text-muted-foreground" translate="no">
                            {r.key}
                          </span>
                        </span>
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{show(r.key, r.default)}</TableCell>
                      <TableCell className="text-right tabular-nums">
                        {r.override == null ? (
                          <span className="text-muted-foreground">{t("varsayılan")}</span>
                        ) : (
                          <StatusBadge tone="warning">{show(r.key, r.override)}</StatusBadge>
                        )}
                      </TableCell>
                      <TableCell className="text-right whitespace-nowrap">
                        <Button variant="ghost" size="sm" onClick={() => setEditing(r)}>
                          {t("Değiştir")}
                        </Button>
                        {r.override != null && (
                          <Button variant="ghost" size="sm" onClick={() => setResetting(r)}>
                            {t("Varsayılana dön")}
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
              </TableBody>
            </Table>
          </div>
        </div>
      ))}
      {changes.length > 0 && (
        <details className="text-[13px]">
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
                  {c.old == null ? "—" : show(c.key, c.old)} → {c.new == null ? "—" : show(c.key, c.new)}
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

function LimitDialog({
  slug,
  row,
  reset = false,
  onClose,
}: {
  slug: string
  row: OpsLimit
  reset?: boolean
  onClose: () => void
}) {
  const { t } = useTranslation()
  const set = useSetTenantLimit()
  const back = useResetTenantLimit()
  const [value, setValue] = useState(String(row.effective))
  const [reason, setReason] = useState("")
  const mutation = reset ? back : set
  const parsed = Number(value)
  const invalid = !reset && (!Number.isInteger(parsed) || parsed < 0 || parsed > row.max_allowed)
  const short = reason.trim().length < 3
  const label = t(LABELS[row.key]?.[0] ?? row.key)
  const submit = () => {
    const done = () => {
      toast.success(t("{{label}} güncellendi.", { label }))
      onClose()
    }
    if (reset) back.mutate({ slug, key: row.key, reason }, { onSuccess: done })
    else set.mutate({ slug, key: row.key, value: parsed, reason }, { onSuccess: done })
  }
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (!invalid && !short) submit()
          }}
        >
          <DialogHeader>
            <DialogTitle>{reset ? t("{{label}}: varsayılana dön", { label }) : label}</DialogTitle>
            <DialogDescription>
              {reset
                ? t("Kurum platform varsayılanını ({{value}}) izler.", { value: show(row.key, row.default) })
                : t("Şu an {{current}}. Tek seferde en çok {{max}}.", {
                    current: show(row.key, row.effective),
                    max: show(row.key, row.max_allowed),
                  })}
            </DialogDescription>
          </DialogHeader>
          {!reset && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="limit-value">{t("Yeni değer")}</Label>
              <Input
                id="limit-value"
                inputMode="numeric"
                value={value}
                onChange={(e) => setValue(e.target.value.replace(/\D/g, ""))}
                aria-invalid={invalid}
              />
              {invalid && (
                <p className="text-[13px] text-destructive">
                  {t("0 ile {{max}} arasında tam sayı gir.", { max: numberFormat().format(row.max_allowed) })}
                </p>
              )}
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="limit-reason">{t("Gerekçe")}</Label>
            <Textarea
              id="limit-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={t("ör. kurum uzun sözleşmelerle çalışıyor, geçmiş kırpılıyor")}
            />
          </div>
          {mutation.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(mutation.error)}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={invalid || short || mutation.isPending}>
              {mutation.isPending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
