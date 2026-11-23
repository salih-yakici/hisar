/** Yayın penceresi (ADR-043): sürüm notu, son değerlendirme, kurumun kuralları, dört göz (ADR-052). */
import { useId, useState } from "react"
import { CheckCircle2Icon, FlaskConicalIcon, RocketIcon, XCircleIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import type { PublishCheck } from "../../api"
import { DependencySection } from "../dependency-issues"
import { usePublishAssistant, usePublishCheck, useVersion } from "../../hooks/use-assistants"
import { diffDefinitions } from "../../lifecycle"
import type { Assistant } from "../../types"
import { DiffView } from "./diff-view"

const NOTE_MAX = 500
export function PublishDialog({
  assistant,
  target,
  open,
  onOpenChange,
}: {
  assistant: Assistant
  target: "all" | "test"
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const publish = usePublishAssistant()
  const check = usePublishCheck(assistant.id, open)
  const published = useVersion(assistant.id, open ? (assistant.published_version ?? null) : null)
  const [note, setNote] = useState("")
  const noteId = useId()
  const trimmed = note.trim()

  async function onPublish() {
    try {
      const saved = await publish.mutateAsync({ id: assistant.id, note: trimmed, target })
      if (isPendingApproval(saved)) {
        toast.info(pendingApprovalMessage())
        setNote("")
        onOpenChange(false)
        return
      }
      toast.success(
        target === "test"
          ? t("“{{name}}” v{{version}} test ortamında: assistant:{{slug}}@test ve testteki gömme bu sürümü kullanır.", {
              name: saved.name,
              version: saved.test_version,
              slug: saved.slug,
            })
          : t("“{{name}}” v{{version}} yayında; Sohbet, API ve gömülü pencere artık bu sürümü kullanır.", {
              name: saved.name,
              version: saved.published_version,
            })
      )
      setNote("")
      onOpenChange(false)
    } catch {
      void check.refetch() // kural durumu değişmiş olabilir
    }
  }

  const diff =
    published.data &&
    diffDefinitions(published.data, { definition: assistant.definition, collection_ids: assistant.collection_ids })

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (publish.isPending) return
        onOpenChange(next)
        if (!next) publish.reset()
      }}
    >
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{target === "test" ? t("Taslağı teste yayınla") : t("Taslağı yayınla")}</DialogTitle>
          <DialogDescription>
            {target === "test"
              ? t(
                  "Yeni sürüm yalnızca test ortamına çıkar (API'de assistant:{{slug}}@test, testteki gömülü pencere). Sohbet ve üretim değişmez; denedikten sonra “Üretime al”. Kurumun yayın kuralları üretime alırken denetlenir.",
                  { slug: assistant.slug }
                )
              : assistant.published_version != null
                ? t("Yeni sürüm v{{version}} olur; v{{current}} geçmişte kalır, istediğin an ona dönebilirsin.", {
                    version: assistant.published_version + 1,
                    current: assistant.published_version,
                  })
                : t("İlk yayın: asistan Sohbet'te, API'de ve (açıksa) gömülü pencerede kullanılabilir olur.")}
          </DialogDescription>
        </DialogHeader>

        {target === "test" ? null : check.isPending ? (
          <LoadingSkeleton rows={3} />
        ) : check.isError ? (
          <ErrorState error={check.error} onRetry={() => void check.refetch()} />
        ) : (
          <PublishChecks check={check.data} />
        )}

        <DependencySection assistantId={assistant.id} open={open} target="draft" />

        {assistant.published_version != null && (
          <section className="flex flex-col gap-2">
            <h3 className="text-sm font-medium">{t("Yayındaki sürüme göre değişenler")}</h3>
            {published.isPending ? (
              <LoadingSkeleton rows={2} />
            ) : published.isError ? (
              <ErrorState error={published.error} onRetry={() => void published.refetch()} />
            ) : (
              diff && !(diff.empty && check.data?.skill_updates.length) && <DiffView diff={diff} />
            )}
          </section>
        )}

        <div className="flex flex-col gap-1.5">
          <Label htmlFor={noteId}>{t("Sürüm notu")}</Label>
          <Textarea
            id={noteId}
            rows={2}
            maxLength={NOTE_MAX}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("ör. Talimat kısaldı, Jira bağlantısı eklendi.")}
          />
          <p className="text-xs text-muted-foreground">
            {t("Sürümler listesinde görünür; ne değiştiğini bir cümleyle yaz.")}
          </p>
        </div>

        {publish.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(publish.error)}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="ghost" disabled={publish.isPending} onClick={() => onOpenChange(false)}>
            {t("Vazgeç")}
          </Button>
          <Button
            type="button"
            disabled={publish.isPending || !trimmed || (target === "all" && !check.data?.can_publish)}
            onClick={() => void onPublish()}
          >
            {target === "test" ? <FlaskConicalIcon aria-hidden /> : <RocketIcon aria-hidden />}
            {publish.isPending
              ? t("Yayınlanıyor…")
              : check.data?.needs_approval
                ? t("Onaya gönder")
                : target === "test"
                  ? t("Teste yayınla")
                  : t("Yayınla")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
export function PublishChecks({ check }: { check: PublishCheck }) {
  const { t } = useTranslation()
  const last = check.last_eval
  return (
    <section className="flex flex-col gap-2 rounded-lg border bg-muted/30 p-3 text-sm">
      <p>
        {last
          ? last.matches_draft
            ? t("Son değerlendirme bu taslakla: %{{score}} ({{date}}).", {
                score: last.score,
                date: formatDateTime(last.finished_at),
              })
            : t("Son değerlendirme (%{{score}}) daha eski bir taslakla koştu; bu taslak ölçülmedi.", {
                score: last.score,
              })
          : t("Bu asistan için tamamlanmış değerlendirme yok.")}
      </p>
      {check.skill_updates.length > 0 && (
        <ul className="flex flex-col gap-1" aria-label={t("Skill güncellemeleri")}>
          {check.skill_updates.map((u) => (
            <li key={u.slug}>
              {u.published_version == null
                ? t("Skill eklendi: {{name}} v{{version}}", { name: u.name, version: u.current_version })
                : t("Skill güncellendi: {{name}} v{{from}} → v{{to}}", {
                    name: u.name,
                    from: u.published_version,
                    to: u.current_version,
                  })}
            </li>
          ))}
        </ul>
      )}
      {check.rules.length === 0 ? (
        <p className="text-muted-foreground">{t("Kurumun yayın kuralı yok; taslak doğrudan yayınlanabilir.")}</p>
      ) : (
        <ul className="flex flex-col gap-1.5" aria-label={t("Yayın kuralları")}>
          {check.rules.map((r) => (
            <li key={r.rule} className="flex items-start gap-2">
              {r.ok ? (
                <CheckCircle2Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
              ) : (
                <XCircleIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />
              )}
              <span>
                <span className="font-medium">
                  {r.rule === "require_eval" ? t("Değerlendirme zorunlu") : t("Asgari değerlendirme skoru")}
                </span>
                <span className="sr-only">: {r.ok ? t("geçti") : t("geçmedi")}</span>
                <span className="text-muted-foreground"> — {ruleDetail(t, r.rule, r.ok, check)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
function ruleDetail(
  t: ReturnType<typeof useTranslation>["t"],
  rule: PublishCheck["rules"][number]["rule"],
  ok: boolean,
  check: PublishCheck
) {
  const last = check.last_eval
  if (rule === "require_eval")
    return ok
      ? t("Son değişiklikten sonra değerlendirme koştu.")
      : t("Son değişiklikten sonra değerlendirme koşulmadı.")
  if (!last?.matches_draft) return t("Bu taslakla değerlendirme yok; Değerlendir sekmesinden koş.")
  return ok
    ? t("Skor %{{score}}, eşiği geçiyor.", { score: last.score })
    : t("Skor %{{score}}, eşiğin altında.", { score: last.score })
}
