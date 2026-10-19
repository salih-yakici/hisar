/** Kademe 3 (OT O3): görev kurallara uyan yazmaları kendisi yapar. Kapının dört şartı liste olarak; hepsi tutarsa
 * sahibi onaya gönderir, başka bir yönetici Onay istekleri'nden onaylar. Kapı tetikte tutmazsa görev kendiliğinden
 * kademe 2'ye iner; neden burada görünür ve yeniden istenebilir. */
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
import type { Task } from "../api"
import { useRequestAutonomy, useTaskAutonomy, useWithdrawAutonomy } from "../hooks"

const LABELS: Record<string, string> = {
  rules: k("Kural"),
  eval: k("Ölçüm"),
  cases: k("Araç başına soru"),
  identity: k("Kullanıcı kimliği"),
}

export function TaskAutonomySection({ task }: { task: Task }) {
  const { t } = useTranslation()
  const active = task.level === 3
  const gate = useTaskAutonomy(task.id, !active)
  const request = useRequestAutonomy()
  const withdraw = useWithdrawAutonomy()
  const pending = gate.data?.pending_request_id ?? null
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
  const [note, setNote] = useState("")
  const send = async () => {
    try {
      await request.mutateAsync({ id: task.id, note })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("Onay isteği gönderildi. Başka bir yönetici onaylayınca görev kurallara uyanları kendisi yapar."))
  }
  return (
    <section aria-labelledby="gorev-kademe3" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="gorev-kademe3" className="flex flex-wrap items-center gap-2 text-base font-semibold">
        {t("Kendisi yapsın")}
        <StatusBadge tone={active ? "success" : "neutral"}>{active ? t("Açık") : t("Kapalı")}</StatusBadge>
      </h2>
      <p className="text-sm text-muted-foreground">
        {active
          ? t(
              "Görev, kurumun “Görevde kendisi yapsın” kuralına uyan yazmaları onay beklemeden yapıyor; uymayanlar onay kutuna düşüyor. Şartlardan biri tutmazsa görev kendiliğinden onaylı kademeye iner."
            )
          : t(
              "Görev, kurumun “Görevde kendisi yapsın” kuralına uyan yazmaları onay beklemeden yapabilir. Dört şartın hepsi tutmalı ve başka bir yönetici onaylamalı."
            )}
      </p>
      {!active && task.lowered_reason && (
        <p role="status" className="rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm">
          {t("Görev onaylı kademeye indi: {{reason}}", { reason: task.lowered_reason })}
        </p>
      )}
      {!active &&
        (gate.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : gate.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(gate.error)}
          </p>
        ) : (
          <>
            <ul className="flex flex-col gap-1.5 text-sm" aria-label={t("Şartlar")}>
              {gate.data.checks.map((c) => (
                <li key={c.key} className="flex items-start gap-2">
                  {c.ok ? (
                    <CheckIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
                  ) : (
                    <XIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />
                  )}
                  <span className="min-w-0 break-words">
                    <span className="font-medium">{t(LABELS[c.key] ?? c.key)}</span>
                    <span className="sr-only"> ({c.ok ? t("tutuyor") : t("tutmuyor")})</span>
                    {": "}
                    <span className="text-muted-foreground">{c.detail}</span>
                  </span>
                </li>
              ))}
            </ul>
            {!gate.data.passed && (
              <p className="text-[13px] text-muted-foreground">
                {t("Kuralı MCP › Kurallar'dan, ölçümü asistanın Değerlendirme adımından tamamla.")}{" "}
                <Link to="/asistanlar/$assistantId" params={{ assistantId: task.assistant_id }} className="underline">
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
            {task.mine && gate.data.passed && !pending && (
              <div className="flex flex-col gap-2">
                <label htmlFor="kademe3-not" className="text-sm font-medium">
                  {t("Onaylayana not (isteğe bağlı)")}
                </label>
                <Textarea
                  id="kademe3-not"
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
        ))}
    </section>
  )
}
