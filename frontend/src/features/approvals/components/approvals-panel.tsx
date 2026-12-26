import { useId, useState } from "react"
import { CheckIcon, Undo2Icon, XIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ActionApproval } from "@/components/shared/chat/action-approval"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import type { ChangeRequest } from "@/lib/change-request"
import { changeKindValues, changeStatusValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useApprovals, useApprove, useReject, useWithdraw } from "../hooks"
import { InlineError } from "@/components/shared/inline-error"
import type { StatusTone } from "@/components/shared/status-badge"

const KINDS = enumMap(changeKindValues)<string>({
  assistant_publish: k("Asistan yayını"),
  assistant_promote: k("Üretime alma"),
  mcp_write_tools: k("Onaylı yazma aracı"),
  skill_publish: k("Skill yayını"),
  tool_rules: k("Kurum kuralı"),
  publish_rules: k("Yayın kuralları"),
  task_autonomy: k("Görev kendisi yapsın (kademe 3–4)"),
  agent_action: k("Asistan işlemi (ikinci onay)"),
  resource_delete: k("Kalıcı silme (kaynak yetkisiyle)"),
})
const STATUSES = enumMap(changeStatusValues)<{ label: string; tone: StatusTone }>({
  pending: { label: k("Onay bekliyor"), tone: "warning" },
  approved: { label: k("Onaylandı"), tone: "success" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
  stale: { label: k("Geçersiz (hedef değişti)"), tone: "neutral" },
  withdrawn: { label: k("Geri çekildi"), tone: "neutral" },
  expired: { label: k("Süresi doldu"), tone: "neutral" },
})

/** Dört göz (ADR-052): bekleyen ve sonuçlanan değişiklik istekleri. Kendi isteğini onaylayamazsın; geri çekebilirsin. */
export function ApprovalsPanel() {
  const { t } = useTranslation()
  const [tab, setTab] = useState<"pending" | "history">("pending")
  const list = useApprovals(tab === "pending")
  return (
    <div className="flex flex-col gap-4">
      <div
        role="tablist"
        aria-label={t("Onay istekleri")}
        className="flex gap-1 self-start rounded-lg bg-secondary p-1"
      >
        {(
          [
            ["pending", t("Bekleyen")],
            ["history", t("Geçmiş")],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            role="tab"
            type="button"
            aria-selected={tab === value}
            onClick={() => setTab(value)}
            className={cn(
              "h-9 rounded-md px-4 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
              tab === value ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {list.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : list.isError ? (
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      ) : list.data.length === 0 ? (
        <EmptyState
          description={
            tab === "pending"
              ? t(
                  "Bekleyen istek yok. Dört göz açıkken yayın, yazma aracı, skill ve kural değişiklikleri buraya düşer."
                )
              : t("Henüz sonuçlanan istek yok.")
          }
        />
      ) : (
        <ol className="flex flex-col gap-3" aria-label={tab === "pending" ? t("Bekleyen istekler") : t("Geçmiş")}>
          {list.data.map((r) => (
            <RequestCard key={r.id} request={r} />
          ))}
        </ol>
      )}
    </div>
  )
}

function RequestCard({ request: r }: { request: ChangeRequest }) {
  const { t } = useTranslation()
  const uid = useId()
  const approve = useApprove()
  const reject = useReject()
  const withdraw = useWithdraw()
  const [rejecting, setRejecting] = useState(false)
  const [note, setNote] = useState("")
  const status = STATUSES[r.status]
  const busy = approve.isPending || reject.isPending || withdraw.isPending
  const error = approve.error ?? reject.error ?? withdraw.error

  // Hata kartta (mutasyon durumu); başarıda bildirim
  const notify = (done: string) => ({ onSuccess: () => toast.success(done) })
  return (
    <li className="flex flex-col gap-3 rounded-xl border bg-card p-4 shadow-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{t(KINDS[r.kind])}</span>
        <span className="text-muted-foreground">·</span>
        <span className="min-w-0 break-words">{r.target_label}</span>
        <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
        {r.mine && <StatusBadge tone="neutral">{t("Senin isteğin")}</StatusBadge>}
      </div>
      <p className="text-label text-muted-foreground">
        {t("İsteyen: {{who}} · {{date}}", {
          who: r.requester_email ?? r.requested_by,
          date: formatDateTime(r.created_at),
        })}
        {r.status === "pending"
          ? " · " + t("Son gün: {{date}}", { date: formatDateTime(r.expires_at) })
          : r.decided_at
            ? " · " + t("Karar: {{date}}", { date: formatDateTime(r.decided_at) })
            : ""}
      </p>
      {r.note && <p className="text-sm break-words">“{r.note}”</p>}
      {r.action ? (
        // KK-B: onaylanacak işlem kullanıcının kartındaki gibi (okunur alanlar, biçimli açıklama); onaylanan, çalışandır
        <ActionApproval
          action={{
            id: r.target,
            connection: r.action.connection_name,
            tool: r.action.tool,
            arguments: r.action.arguments,
            expires_at: r.expires_at,
            catalog: r.action.catalog,
            four_eyes: false, // ikinci onaylayıcının kartı: onay doğrudan işler
            // Karar verilmiş istekte uyarı yok; kart kararı bilmiyor
            outcome_unknown_before: r.status === "pending" && r.action.outcome_unknown_before,
          }}
        />
      ) : (
        r.summary.length > 0 && (
          <div className="overflow-x-auto rounded-lg border">
            <table className="w-full text-label">
              <caption className="sr-only">{t("Değişiklikler")}</caption>
              <thead className="bg-secondary/50 text-left text-xs text-muted-foreground">
                <tr>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("Alan")}
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("Önce")}
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("Sonra")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {r.summary.map((c, i) => (
                  <tr key={i} className="border-t align-top">
                    <td className="px-3 py-2 font-mono text-xs" translate="no">
                      {c.field}
                    </td>
                    <td className="px-3 py-2 break-all text-muted-foreground line-through decoration-muted-foreground/40">
                      {c.before}
                    </td>
                    <td className="px-3 py-2 break-all">{c.after}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
      {r.decision_note && (
        <p className="text-label text-muted-foreground">{t("Gerekçe: {{note}}", { note: r.decision_note })}</p>
      )}
      {error && <InlineError error={error} />}
      {r.status === "pending" &&
        (r.mine ? (
          <div className="flex flex-wrap items-center gap-2">
            <p className="flex-1 text-label text-muted-foreground">
              {t("Kendi isteğini onaylayamazsın; başka bir yönetici onaylamalı.")}
            </p>
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => withdraw.mutate(r.id, notify(t("İstek geri çekildi.")))}
            >
              <Undo2Icon aria-hidden /> {t("Geri çek")}
            </Button>
          </div>
        ) : rejecting ? (
          <div className="flex flex-col gap-2">
            <Label htmlFor={`${uid}-note`}>{t("Ret gerekçesi")}</Label>
            <Textarea
              id={`${uid}-note`}
              rows={2}
              maxLength={500}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            <div className="flex flex-wrap justify-end gap-2">
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => setRejecting(false)}>
                {t("Vazgeç")}
              </Button>
              <Button
                size="sm"
                variant="destructive"
                disabled={busy || !note.trim()}
                onClick={() => reject.mutate({ id: r.id, note: note.trim() }, notify(t("İstek reddedildi.")))}
              >
                <XIcon aria-hidden /> {t("Reddet")}
              </Button>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap justify-end gap-2">
            <Button size="sm" variant="outline" disabled={busy} onClick={() => setRejecting(true)}>
              <XIcon aria-hidden /> {t("Reddet")}
            </Button>
            <Button
              size="sm"
              disabled={busy}
              onClick={() => approve.mutate(r.id, notify(t("Onaylandı ve uygulandı.")))}
              aria-label={t("{{target}} isteğini onayla", { target: r.target_label })}
            >
              <CheckIcon aria-hidden /> {t("Onayla ve uygula")}
            </Button>
          </div>
        ))}
    </li>
  )
}
