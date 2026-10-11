import { useId, useState } from "react"
import { BellRingIcon, PlusIcon, RefreshCwIcon, SendIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { CopyButton } from "@/components/shared/copy-button"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { WEBHOOK_EVENTS, type Webhook, type WebhookEvent } from "../api"
import {
  useActivateWebhook,
  useCreateWebhook,
  useDeleteWebhook,
  useRotateWebhook,
  useTestWebhook,
  useWebhookDeliveries,
  useWebhooks,
} from "../hooks"

const EVENT_LABEL: Record<WebhookEvent, string> = {
  "run.requires_action": k("Onay bekliyor"),
  "run.completed": k("Tamamlandı"),
  "run.failed": k("Başarısız"),
}

const DELIVERY: Record<string, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  delivered: { label: k("Teslim edildi"), tone: "success" },
  pending: { label: k("Bekliyor"), tone: "warning" },
  failed: { label: k("Teslim edilemedi"), tone: "danger" },
}

/**
 * Webhook (ADR-048): çalıştırma API'sinde onay bekleyen, biten ya da düşen çalıştırma için uygulamana imzalı bildirim.
 * Gövde içeriksizdir (çalıştırma kimliği, durum, araç adı); ayrıntı `GET /v1/runs/{id}` ile. İmza sırrı bir kez görünür.
 */
export function WebhooksPanel() {
  const { t } = useTranslation()
  const hooks = useWebhooks()
  const [secret, setSecret] = useState<{ url: string; value: string } | null>(null)
  return (
    <section aria-labelledby="webhook-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <BellRingIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="webhook-baslik" className="text-base font-semibold">
            {t("Webhook bildirimleri")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Çalıştırma API'sinde (/v1/runs) bir çalıştırma onay beklediğinde, bittiğinde ya da düştüğünde uygulamana imzalı bir bildirim gönderilir; yoklamana gerek kalmaz. Bildirimde içerik yoktur, ayrıntıyı çalıştırmayı sorgulayarak alırsın."
            )}
          </p>
        </div>
      </div>
      {secret && (
        <div role="status" className="flex flex-col gap-2 rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm">
          <span className="font-medium">
            {t("İmza sırrı ({{url}}) — yalnızca şimdi görünür, sakla:", { url: secret.url })}
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <code className="min-w-0 flex-1 rounded bg-muted px-2 py-1 font-mono text-xs break-all" translate="no">
              {secret.value}
            </code>
            <CopyButton value={secret.value} />
            <Button type="button" variant="ghost" size="sm" onClick={() => setSecret(null)}>
              {t("Kaydettim")}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            {t(
              'Her istekte X-Hisar-Signature başlığı gelir: t=<zaman>,v1=<HMAC-SHA256(t + "." + gövde)>. İmzayı doğrulamadan bildirimi işleme.'
            )}
          </p>
        </div>
      )}
      {hooks.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : hooks.isError ? (
        <ErrorState error={hooks.error} onRetry={() => void hooks.refetch()} />
      ) : (
        <>
          {hooks.data.length > 0 && (
            <ul className="flex flex-col divide-y rounded-lg border" aria-label={t("Webhook adresleri")}>
              {hooks.data.map((w) => (
                <WebhookRow key={w.id} webhook={w} onSecret={(value) => setSecret({ url: w.url, value })} />
              ))}
            </ul>
          )}
          {hooks.data.length < 3 && <AddWebhook onCreated={(url, value) => setSecret({ url, value })} />}
        </>
      )}
    </section>
  )
}

function AddWebhook({ onCreated }: { onCreated: (url: string, secret: string) => void }) {
  const { t } = useTranslation()
  const create = useCreateWebhook()
  const [url, setUrl] = useState("")
  const [events, setEvents] = useState<WebhookEvent[]>(["run.requires_action", "run.completed", "run.failed"])
  const urlId = useId()

  async function onSubmit() {
    try {
      const created = await create.mutateAsync({ url: url.trim(), events })
      onCreated(created.url, created.secret)
      setUrl("")
      toast.success(t("Webhook eklendi."))
    } catch {
      // hata aşağıda
    }
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        void onSubmit()
      }}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={urlId}>{t("Adres")}</Label>
        <Input
          id={urlId}
          type="url"
          inputMode="url"
          placeholder="https://uygulama.firma.com/hisar-bildirim"
          value={url}
          maxLength={500}
          onChange={(e) => setUrl(e.target.value)}
        />
      </div>
      <fieldset className="flex flex-wrap gap-x-4 gap-y-2">
        <legend className="mb-1 text-xs text-muted-foreground">{t("Olaylar")}</legend>
        {WEBHOOK_EVENTS.map((e) => (
          <label key={e} className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4 accent-[var(--primary)]"
              checked={events.includes(e)}
              onChange={(ev) => setEvents((cur) => (ev.target.checked ? [...cur, e] : cur.filter((x) => x !== e)))}
            />
            {t(EVENT_LABEL[e])}
          </label>
        ))}
      </fieldset>
      {create.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(create.error)}
        </p>
      )}
      <Button type="submit" className="self-start" disabled={!url.trim() || !events.length || create.isPending}>
        <PlusIcon aria-hidden /> {create.isPending ? t("Ekleniyor…") : t("Webhook ekle")}
      </Button>
    </form>
  )
}

function WebhookRow({ webhook: w, onSecret }: { webhook: Webhook; onSecret: (secret: string) => void }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const deliveries = useWebhookDeliveries(w.id, open)
  const test = useTestWebhook()
  const rotate = useRotateWebhook()
  const activate = useActivateWebhook()
  const remove = useDeleteWebhook()
  const error = test.error ?? rotate.error ?? activate.error ?? remove.error
  return (
    <li className="flex flex-col gap-2 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 flex-1 truncate font-mono text-[13px]" translate="no" title={w.url}>
          {w.url}
        </span>
        <StatusBadge tone={w.status === "active" ? "success" : "danger"}>
          {w.status === "active" ? t("Etkin") : t("Askıda")}
        </StatusBadge>
      </div>
      <p className="text-xs text-muted-foreground">
        {w.events.map((e) => t(EVENT_LABEL[e as WebhookEvent] ?? e)).join(" · ")}
        {w.last_at &&
          ` · ${t("Son teslim: {{date}} ({{status}})", {
            date: formatDateTime(w.last_at),
            status: t(DELIVERY[w.last_status ?? ""]?.label ?? w.last_status ?? ""),
          })}`}
        {w.last_error && ` · ${w.last_error}`}
      </p>
      {w.status !== "active" && (
        <p className="text-xs text-destructive">
          {t("Art arda teslim edilemediği için askıya alındı. Adresi düzeltip etkinleştir.")}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {w.status === "active" ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={test.isPending}
            onClick={() =>
              test.mutate(w.id, {
                onSuccess: () => {
                  toast.success(t("Deneme bildirimi kuyruğa alındı."))
                  setOpen(true)
                },
              })
            }
          >
            <SendIcon aria-hidden /> {t("Deneme gönder")}
          </Button>
        ) : (
          <Button type="button" variant="outline" size="sm" onClick={() => activate.mutate(w.id)}>
            {t("Etkinleştir")}
          </Button>
        )}
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={rotate.isPending}
          onClick={() => rotate.mutate(w.id, { onSuccess: (r) => onSecret(r.secret) })}
        >
          <RefreshCwIcon aria-hidden /> {t("Sırrı yenile")}
        </Button>
        <Button type="button" variant="ghost" size="sm" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? t("Teslimleri gizle") : t("Son teslimler")}
        </Button>
        {confirming ? (
          <span className="flex items-center gap-2 text-sm">
            {t("Silinsin mi?")}
            <Button type="button" variant="destructive" size="sm" onClick={() => remove.mutate(w.id)}>
              {t("Sil")}
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={() => setConfirming(false)}>
              {t("Vazgeç")}
            </Button>
          </span>
        ) : (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={t("{{url}} adresini sil", { url: w.url })}
            onClick={() => setConfirming(true)}
          >
            <Trash2Icon aria-hidden />
          </Button>
        )}
      </div>
      {error != null && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
      {open &&
        (deliveries.isPending ? (
          <LoadingSkeleton rows={1} />
        ) : deliveries.isError ? (
          <ErrorState error={deliveries.error} onRetry={() => void deliveries.refetch()} />
        ) : deliveries.data.length === 0 ? (
          <p className="text-xs text-muted-foreground">{t("Henüz teslim yok.")}</p>
        ) : (
          <ul className="flex flex-col gap-1 text-xs" aria-label={t("Son teslimler")}>
            {deliveries.data.map((d) => {
              const s = DELIVERY[d.status] ?? DELIVERY.pending
              return (
                <li key={d.id} className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
                  <span>{t(EVENT_LABEL[d.event as WebhookEvent] ?? d.event)}</span>
                  <span className="text-muted-foreground tabular-nums">{formatDateTime(d.created_at)}</span>
                  <span className="text-muted-foreground">{t("{{n}} deneme", { n: d.attempts })}</span>
                  {d.last_error && <span className="text-destructive">{d.last_error}</span>}
                </li>
              )
            })}
          </ul>
        ))}
    </li>
  )
}
