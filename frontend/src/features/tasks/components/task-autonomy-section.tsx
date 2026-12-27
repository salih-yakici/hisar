/** Kademe 3–4 (OT O3–O4): görev yazmaları kendisi yapar — kademe 3'te kurala uyanları, kademe 4'te onaylı yazma
 * listesinin hepsini. Bir üst kademenin şartları liste olarak; hepsi tutarsa sahibi onaya gönderir, başka bir yönetici
 * (kademe 4'te başka bir kurum sahibi) Onay istekleri'nden onaylar. Şart tetikte tutmazsa görev kendiliğinden iner;
 * neden burada görünür ve yeniden istenebilir. */
import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { CheckIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import type { Task } from "@/features/tasks/api"
import { useRequestAutonomy, useTaskAutonomy, useWithdrawAutonomy } from "@/features/tasks/hooks"
import { InlineError } from "@/components/shared/inline-error"
import { lookup } from "@/lib/lookup"

const LABELS = {
  rules: k("Kural"),
  eval: k("Ölçüm"),
  cases: k("Araç başına soru"),
  identity: k("Kullanıcı kimliği"),
  history: k("Kademe 3 geçmişi"),
  org: k("Kurum izni"),
} as const

export function TaskAutonomySection({ task }: { task: Task }) {
  const { t } = useTranslation()
  const level = task.level ?? 0
  const gate = useTaskAutonomy(task.id, true)
  const request = useRequestAutonomy()
  const withdraw = useWithdrawAutonomy()
  const [note, setNote] = useState("")
  const target = gate.data?.target_level ?? 3
  const pending = gate.data?.pending_request_id ?? null
  const canRequest = task.mine && !!gate.data?.passed && !pending && level < target
  const cancel = async () => {
    if (!pending) return
    try {
      await withdraw.mutateAsync(pending)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("İstek geri çekildi."))
  }
  const send = async () => {
    try {
      await request.mutateAsync({ id: task.id, note, level: target })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(
      target === 4
        ? t("Onay isteği gönderildi. Başka bir kurum sahibi onaylayınca görev bütün yazmaları kendisi yapar.")
        : t("Onay isteği gönderildi. Başka bir yönetici onaylayınca görev kurallara uyanları kendisi yapar.")
    )
  }
  const badge = level >= 4 ? t("Bütün yazmalar") : level === 3 ? t("Kurallara uyanlar") : t("Kapalı")
  return (
    <section aria-labelledby="task-level3" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="task-level3" className="flex flex-wrap items-center gap-2 text-base font-semibold">
        {t("Kendisi yapsın")}
        <StatusBadge tone={level >= 3 ? "success" : "neutral"}>{badge}</StatusBadge>
      </h2>
      <p className="text-sm text-muted-foreground">
        {level >= 4
          ? t(
              "Görev, onaylı yazma listesindeki bütün işlemleri onay beklemeden yapıyor; kurumun Engelle ve Onay iste kuralları geçerli. Şartlardan biri tutmazsa görev kendiliğinden bir alt kademeye iner."
            )
          : level === 3
            ? t(
                "Görev, kurumun “Görevde kendisi yapsın” kuralına uyan yazmaları onay beklemeden yapıyor; uymayanlar onay kutuna düşüyor. Şartlardan biri tutmazsa görev kendiliğinden onaylı kademeye iner."
              )
            : t(
                "Görev, kurumun “Görevde kendisi yapsın” kuralına uyan yazmaları onay beklemeden yapabilir. Dört şartın hepsi tutmalı ve başka bir yönetici onaylamalı."
              )}
      </p>
      {task.lowered_reason && level < 4 && (
        <p role="status" className="rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm">
          {t("Görev kendiliğinden indi: {{reason}}", { reason: task.lowered_reason })}
        </p>
      )}
      {gate.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : gate.isError ? (
        <InlineError error={gate.error} />
      ) : (
        <>
          <h3 className="text-sm font-medium">
            {target === 4 && level < 4
              ? t("Bütün yazmaları kendisi yapması için (kademe 4)")
              : target === 4
                ? t("Kademe 4'te kalma şartları")
                : t("Kurallara uyanları kendisi yapması için (kademe 3)")}
          </h3>
          <ul className="flex flex-col gap-1.5 text-sm" aria-label={t("Şartlar")}>
            {gate.data.checks.map((c) => (
              <li key={c.key} className="flex items-start gap-2">
                {c.ok ? (
                  <CheckIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
                ) : (
                  <XIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />
                )}
                <span className="min-w-0 break-words">
                  <span className="font-medium">{t(lookup(LABELS, c.key) ?? c.key)}</span>
                  <span className="sr-only"> ({c.ok ? t("tutuyor") : t("tutmuyor")})</span>
                  {": "}
                  <span className="text-muted-foreground">{c.detail}</span>
                </span>
              </li>
            ))}
          </ul>
          {!gate.data.passed && level < target && (
            <p className="text-label text-muted-foreground">
              {t("Kuralı Araçlar › Kurallar'dan, ölçümü asistanın Değerlendirme adımından tamamla.")}{" "}
              <Link to="/assistants/$assistantId" params={{ assistantId: task.assistant_id }} className="underline">
                {t("Asistana git")}
              </Link>
            </p>
          )}
          {pending && (
            <div role="status" className="flex flex-wrap items-center gap-2 text-sm">
              <StatusBadge tone="warning">{t("Onay bekliyor")}</StatusBadge>
              <span className="text-muted-foreground">
                {t("Başka bir yönetici Onay istekleri'nden karar verecek.")}
              </span>
              {task.mine && (
                <Button size="sm" variant="ghost" disabled={withdraw.isPending} onClick={() => void cancel()}>
                  {t("İsteği geri çek")}
                </Button>
              )}
            </div>
          )}
          {canRequest && (
            <div className="flex flex-col gap-2">
              <label htmlFor="level3-note" className="text-sm font-medium">
                {t("Onaylayana not (isteğe bağlı)")}
              </label>
              <Textarea
                id="level3-note"
                rows={2}
                maxLength={300}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <Button size="sm" className="self-start" disabled={request.isPending} onClick={() => void send()}>
                {task.lowered_reason ? t("Yeniden iste") : t("Onaya gönder")}
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  )
}
