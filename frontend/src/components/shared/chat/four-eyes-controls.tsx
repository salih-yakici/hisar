/**
 * Dört gözlü işlemin kart düğmeleri (KK-B): kurum kuralı bu işlemi başka bir yöneticinin de onaylamasını istiyor.
 * İsteyen "İkinci onaya gönder" der (Onay istekleri'ne düşer); onaylanınca "Çalıştır" ile yürür, reddedilirse gerekçe
 * görünür ve yeniden gönderilebilir. Görevde onaydan sonra iş kendiliğinden sürer; sürmezse sahibi yine karttan
 * çalıştırır. Vazgeç her zaman açık. İşlem düzenlenemez: onaylanan, çalışanla aynıdır.
 */
import { useId, useState } from "react"
import { CheckIcon, ClockIcon, PlayIcon, SendIcon, UsersIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { useRequestSecondApproval, useSecondApproval } from "@/lib/chat/hooks"
import { errorMessage } from "@/lib/errors"

export function FourEyesControls({
  actionId,
  disabled,
  onApprove,
  onReject,
  autoResume,
}: {
  actionId: string
  disabled?: boolean
  onApprove: () => void
  onReject: () => void
  autoResume?: boolean
}) {
  const { t } = useTranslation()
  const noteId = useId()
  const status = useSecondApproval(actionId, true)
  const send = useRequestSecondApproval()
  const [noting, setNoting] = useState(false)
  const [note, setNote] = useState("")
  const s = status.data
  const who = s?.approvers?.join(", ")
  const submit = () => send.mutate({ actionId, note: note.trim() || undefined }, { onSuccess: () => setNoting(false) })
  const reject = (
    <Button size="sm" variant="outline" disabled={disabled} onClick={onReject}>
      <XIcon aria-hidden /> {t("Vazgeç")}
    </Button>
  )
  return (
    <div className="flex w-full flex-col gap-2">
      <p className="flex items-start gap-1.5 text-label text-muted-foreground">
        <UsersIcon aria-hidden className="mt-0.5 size-3.5 shrink-0" />
        {t("Kurum kuralı: bu işlemi başka bir yönetici de onaylamalı.")}
        {who ? " " + t("Onaylayabilecekler: {{who}}", { who }) : ""}
      </p>
      {status.isError && (
        <p role="alert" className="text-label text-destructive">
          {errorMessage(status.error)}
        </p>
      )}
      {send.error && (
        <p role="alert" className="text-label text-destructive">
          {errorMessage(send.error)}
        </p>
      )}
      {s?.state === "pending" && (
        <p role="status" className="flex items-center gap-1.5 text-label">
          <ClockIcon aria-hidden className="size-3.5 text-warning" />
          {t("İkinci onay bekleniyor. Karar gelince burada görünür.")}
        </p>
      )}
      {s?.state === "approved" && (
        <p role="status" className="flex items-start gap-1.5 text-label text-success">
          <CheckIcon aria-hidden className="mt-0.5 size-3.5 shrink-0" />
          <span className="min-w-0 break-words">
            {autoResume
              ? t(
                  "{{who}} onayladı; görev kendiliğinden sürer. Birkaç dakika sonra bu kart hâlâ buradaysa Çalıştır'a bas.",
                  { who: s.decided_by ?? t("Yönetici") }
                )
              : t("{{who}} onayladı. Artık çalıştırabilirsin.", { who: s.decided_by ?? t("Yönetici") })}
          </span>
        </p>
      )}
      {s?.state === "rejected" && (
        <p role="status" className="text-label break-words text-destructive">
          {t("{{who}} reddetti: {{note}}", { who: s.decided_by ?? t("Yönetici"), note: s.note ?? "—" })}
        </p>
      )}
      {(s?.state === "withdrawn" || s?.state === "expired" || s?.state === "stale") && (
        <p role="status" className="text-label text-muted-foreground">
          {s.state === "withdrawn"
            ? t("İstek geri çekildi.")
            : s.state === "expired"
              ? t("İsteğin süresi doldu.")
              : t("İstek geçersiz oldu.")}
        </p>
      )}
      {noting && (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={noteId} className="text-xs text-muted-foreground">
            {t("Onaylayana not (isteğe bağlı)")}
          </label>
          <Textarea
            id={noteId}
            rows={2}
            maxLength={300}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("Neden gerekli, ne kadar acil…")}
          />
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {s?.state === "approved" ? (
          <Button size="sm" disabled={disabled} onClick={onApprove}>
            <PlayIcon aria-hidden /> {t("Çalıştır")}
          </Button>
        ) : s && s.state !== "pending" && s.state !== "closed" ? (
          <>
            <Button size="sm" disabled={disabled || send.isPending} onClick={noting ? submit : () => setNoting(true)}>
              <SendIcon aria-hidden /> {noting ? t("Gönder") : t("İkinci onaya gönder")}
            </Button>
            {!noting && (
              <Button size="sm" variant="ghost" disabled={disabled || send.isPending} onClick={submit}>
                {t("Notsuz gönder")}
              </Button>
            )}
          </>
        ) : null}
        {reject}
      </div>
    </div>
  )
}
