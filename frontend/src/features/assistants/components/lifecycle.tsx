import { useModelLabel } from "@/lib/models/hooks"
import { useId, useState } from "react"
import {
  ArrowUpRightIcon,
  CheckCircle2Icon,
  FlaskConicalIcon,
  HistoryIcon,
  RocketIcon,
  RotateCcwIcon,
  XCircleIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { cn } from "cn"

import { ErrorState } from "@/components/shared/error-state"
import { LineDiffView } from "@/components/shared/line-diff-view"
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
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import type { PublishCheck } from "../api"
import { DependencySection } from "./dependency-issues"
import {
  useCollectionChoices,
  useMcpConnections,
  usePromoteAssistant,
  usePromoteCheck,
  usePublishAssistant,
  usePublishCheck,
  useRestoreVersion,
  useSkills,
  useVersion,
  useVersions,
} from "../hooks/use-assistants"
import { diffDefinitions, type DefinitionDiff, type ListChange } from "../lifecycle"
import { TOOLS } from "../tools"
import type { Assistant } from "../types"

const NOTE_MAX = 500

/**
 * Yaşam döngüsü şeridi (ADR-043): kanallar (Sohbet, API, gömülü pencere) yayındaki sürümü çalıştırır; formda
 * kaydedilen taslaktır. Şerit hangisinin nerede olduğunu söyler, yayını başlatır.
 */
export function LifecycleStrip({
  assistant,
  canManage,
  formDirty,
}: {
  assistant: Assistant
  canManage: boolean
  formDirty: boolean
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState<"all" | "test" | null>(null)
  const [promoting, setPromoting] = useState(false)
  const published = assistant.published_version != null
  // Test ortamı (ADR-047): test etiketi üretimden farklı sürümdeyse şeritte görünür, üretime alınabilir
  const testAhead = assistant.test_version != null && assistant.test_version !== assistant.published_version
  // Tanım aynı olsa da seçili skill'in yeni sürümü yayına çıkabilir (ADR-045): karar yayın kontrolünden
  const check = usePublishCheck(assistant.id, canManage && published)
  const changed = assistant.has_unpublished_changes || !!check.data?.has_changes
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border bg-card px-4 py-3 shadow-xs">
      <RocketIcon aria-hidden className="size-4 text-muted-foreground" />
      {published ? (
        <span className="text-sm">
          <span className="font-medium">{t("Yayında: v{{version}}", { version: assistant.published_version })}</span>
          {assistant.published_at && (
            <span className="text-muted-foreground"> · {formatDateTime(assistant.published_at)}</span>
          )}
        </span>
      ) : (
        <span className="text-sm font-medium">{t("Yayınlanmadı")}</span>
      )}
      {testAhead && (
        <StatusBadge tone="neutral">
          <FlaskConicalIcon aria-hidden className="size-3.5" />
          {t("Testte: v{{version}}", { version: assistant.test_version })}
        </StatusBadge>
      )}
      {!published ? (
        <StatusBadge tone="warning">{t("Sohbet, API ve gömülü pencerede kapalı")}</StatusBadge>
      ) : (
        changed && (
          <StatusBadge tone="warning">
            {assistant.has_unpublished_changes ? t("Yayınlanmamış değişiklik var") : t("Skill'lerin yeni sürümü var")}
          </StatusBadge>
        )
      )}
      {canManage && (
        <div className="ml-auto flex items-center gap-3">
          {formDirty && (
            <span className="text-[13px] text-muted-foreground">{t("Yayınlamak için önce taslağı kaydet.")}</span>
          )}
          {testAhead && (
            <Button type="button" size="sm" variant="outline" onClick={() => setPromoting(true)}>
              <ArrowUpRightIcon aria-hidden /> {t("Üretime al")}
            </Button>
          )}
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={formDirty || !changed}
            onClick={() => setOpen("test")}
          >
            <FlaskConicalIcon aria-hidden /> {t("Teste yayınla")}
          </Button>
          <Button type="button" size="sm" disabled={formDirty || !changed} onClick={() => setOpen("all")}>
            <RocketIcon aria-hidden /> {t("Yayınla")}
          </Button>
        </div>
      )}
      {canManage && (
        <PublishDialog
          assistant={assistant}
          target={open ?? "all"}
          open={open != null}
          onOpenChange={(next) => !next && setOpen(null)}
        />
      )}
      {canManage && testAhead && <PromoteDialog assistant={assistant} open={promoting} onOpenChange={setPromoting} />}
    </div>
  )
}

function PublishDialog({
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
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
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

/** Test sürümünü üretime al (ADR-047): yeni sürüm açılmaz; kurumun kuralları test sürümüyle denetlenir. */
function PromoteDialog({
  assistant,
  open,
  onOpenChange,
}: {
  assistant: Assistant
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const promote = usePromoteAssistant()
  const check = usePromoteCheck(assistant.id, open)
  const production = useVersion(assistant.id, open ? (assistant.published_version ?? null) : null)
  const tested = useVersion(assistant.id, open ? (assistant.test_version ?? null) : null)

  async function onPromote() {
    try {
      const saved = await promote.mutateAsync({ id: assistant.id })
      if (isPendingApproval(saved)) {
        toast.info(pendingApprovalMessage())
        onOpenChange(false)
        return
      }
      toast.success(
        t("“{{name}}” v{{version}} üretimde; Sohbet, API ve gömülü pencere artık bu sürümü kullanır.", {
          name: saved.name,
          version: saved.published_version,
        })
      )
      onOpenChange(false)
    } catch {
      void check.refetch()
    }
  }

  const diff = production.data && tested.data && diffDefinitions(production.data, tested.data)
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (promote.isPending) return
        onOpenChange(next)
        if (!next) promote.reset()
      }}
    >
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t("v{{version}} üretime al", { version: assistant.test_version })}</DialogTitle>
          <DialogDescription>
            {assistant.published_version != null
              ? t("Testteki v{{test}} üretime geçer; v{{current}} geçmişte kalır, istediğin an ona dönebilirsin.", {
                  test: assistant.test_version,
                  current: assistant.published_version,
                })
              : t("Testteki sürüm Sohbet'te, API'de ve gömülü pencerede kullanılabilir olur.")}
          </DialogDescription>
        </DialogHeader>
        {check.isPending ? (
          <LoadingSkeleton rows={3} />
        ) : check.isError ? (
          <ErrorState error={check.error} onRetry={() => void check.refetch()} />
        ) : (
          <PublishChecks check={check.data} />
        )}
        <DependencySection assistantId={assistant.id} open={open} target="test" />
        {diff && (
          <section className="flex flex-col gap-2">
            <h3 className="text-sm font-medium">{t("Üretimdeki sürüme göre değişenler")}</h3>
            <DiffView diff={diff} />
          </section>
        )}
        {promote.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(promote.error)}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="ghost" disabled={promote.isPending} onClick={() => onOpenChange(false)}>
            {t("Vazgeç")}
          </Button>
          <Button
            type="button"
            disabled={promote.isPending || !check.data?.can_publish}
            onClick={() => void onPromote()}
          >
            <ArrowUpRightIcon aria-hidden />{" "}
            {promote.isPending ? t("Alınıyor…") : check.data?.needs_approval ? t("Onaya gönder") : t("Üretime al")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function PublishChecks({ check }: { check: PublishCheck }) {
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

/** Talimat satır farkı + araç / skill / bağlantı / koleksiyon / ayar değişiklikleri. */
export function DiffView({ diff }: { diff: DefinitionDiff }) {
  const modelLabel = useModelLabel()
  const { t } = useTranslation()
  const skills = useSkills()
  const mcp = useMcpConnections()
  const collections = useCollectionChoices()
  if (diff.empty) return <p className="text-sm text-muted-foreground">{t("Fark yok.")}</p>
  const toolName = (n: string) => {
    const tool = TOOLS.find((x) => x.name === n)
    return tool ? t(tool.label) : n
  }
  const skillName = (s: string) => skills.data?.find((x) => x.slug === s)?.name ?? s
  const mcpName = (s: string) => mcp.data?.find((x) => x.slug === s)?.name ?? s
  const collectionName = (id: string) => collections.data?.find((x) => x.id === id)?.name ?? t("Silinmiş koleksiyon")
  const settingLabel: Record<string, string> = {
    model: t("Model"),
    temperature: t("Yaratıcılık"),
    output_format: t("Çıktı biçimi"),
    stream: t("Akış"),
    mcp_write: t("Onaylı yazma"),
    code_exec: t("Kod çalıştırma"),
    code_network: t("İnternete çıkabilir"),
    api_write: t("API'de yazma"),
    max_tool_calls: t("Araç turu sınırı"),
  }
  const settingValue = (field: string, v: string) => {
    if (field === "model") return modelLabel(v)
    if (field === "output_format") return v === "text" ? t("Düz metin") : t("Biçimli (markdown)")
    if (v === "true") return t("Açık")
    if (v === "false") return t("Kapalı")
    return v
  }
  return (
    <div className="flex flex-col gap-3 text-sm">
      <ListDiff label={t("Araçlar")} change={diff.tools} name={toolName} />
      <ListDiff label={t("Skill'ler")} change={diff.skills} name={skillName} />
      <ListDiff label={t("Bağlı sistemler")} change={diff.mcp} name={mcpName} />
      <ListDiff label={t("API'de otomatik araçlar")} change={diff.auto} name={(x) => x} />
      <ListDiff label={t("Alt asistanlar")} change={diff.delegates} name={(x) => x} />
      <ListDiff label={t("Bilgi tabanı")} change={diff.collections} name={collectionName} />
      {diff.settings.map((s) => (
        <p key={s.field}>
          <span className="text-muted-foreground">{settingLabel[s.field]}: </span>
          <span className="line-through decoration-destructive/60">{settingValue(s.field, s.from)}</span> →{" "}
          <span className="font-medium">{settingValue(s.field, s.to)}</span>
        </p>
      ))}
      {diff.prompt && <LineDiffView label={t("Talimat")} lines={diff.prompt} />}
    </div>
  )
}

function ListDiff({ label, change, name }: { label: string; change: ListChange; name: (x: string) => string }) {
  const { t } = useTranslation()
  if (!change.added.length && !change.removed.length) return null
  return (
    <p className="flex flex-wrap items-center gap-1.5">
      <span className="text-muted-foreground">{label}:</span>
      {change.added.map((x) => (
        <StatusBadge key={`+${x}`} tone="success">
          {t("+ {{name}}", { name: name(x) })}
        </StatusBadge>
      ))}
      {change.removed.map((x) => (
        <StatusBadge key={`-${x}`} tone="danger">
          {t("− {{name}}", { name: name(x) })}
        </StatusBadge>
      ))}
    </p>
  )
}

/** Sürümler (Dene ve yayınla sekmesi): liste, seçilen sürümün taslakla farkı, "Bu sürüme dön". */
export function VersionsPanel({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const versions = useVersions(assistant.id)
  const [selected, setSelected] = useState<number | null>(null)
  if (versions.isPending) return <LoadingSkeleton rows={4} />
  if (versions.isError) return <ErrorState error={versions.error} onRetry={() => void versions.refetch()} />
  if (versions.data.length === 0) {
    return (
      <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">
        {t(
          "Henüz yayın yok. Taslağı yayınlayınca her yayın burada bir sürüm olarak kalır; istediğinde eskisine dönersin."
        )}
      </p>
    )
  }
  const current = selected ?? versions.data.find((v) => !v.active)?.version ?? versions.data[0].version
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,280px)_minmax(0,1fr)]">
      <ul className="flex flex-col gap-1" aria-label={t("Sürümler")}>
        {versions.data.map((v) => (
          <li key={v.version}>
            <button
              type="button"
              aria-pressed={v.version === current}
              onClick={() => setSelected(v.version)}
              className={cn(
                "flex w-full flex-col gap-0.5 rounded-lg border px-3 py-2 text-left text-sm transition-colors hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                v.version === current && "border-primary bg-primary/5"
              )}
            >
              <span className="flex items-center gap-2">
                <span className="font-medium">v{v.version}</span>
                {v.active && <StatusBadge tone="success">{t("Yayında")}</StatusBadge>}
                {v.test && !v.active && <StatusBadge tone="neutral">{t("Testte")}</StatusBadge>}
              </span>
              <span className="line-clamp-2 break-words">{v.note}</span>
              <span className="text-xs text-muted-foreground">{formatDateTime(v.published_at)}</span>
            </button>
          </li>
        ))}
      </ul>
      <VersionDetail key={current} assistant={assistant} version={current} />
    </div>
  )
}

function VersionDetail({ assistant, version }: { assistant: Assistant; version: number }) {
  const { t } = useTranslation()
  const detail = useVersion(assistant.id, version)
  const restore = useRestoreVersion()
  const [confirming, setConfirming] = useState(false)
  if (detail.isPending) return <LoadingSkeleton rows={4} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
  const diff = diffDefinitions(detail.data, {
    definition: assistant.definition,
    collection_ids: assistant.collection_ids,
  })

  async function onRestore() {
    try {
      const saved = await restore.mutateAsync({ id: assistant.id, version })
      toast.success(
        t("v{{from}} geri yüklendi; v{{version}} olarak yayında.", { from: version, version: saved.published_version })
      )
      setConfirming(false)
    } catch {
      // hata aşağıda
    }
  }

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-lg border p-4" aria-labelledby={`surum-${version}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id={`surum-${version}`} className="flex items-center gap-2 text-sm font-medium">
          <HistoryIcon aria-hidden className="size-4 text-muted-foreground" />
          {t("v{{version}} → şimdiki taslak", { version })}
        </h3>
        {!detail.data.active || assistant.has_unpublished_changes ? (
          confirming ? (
            <div className="flex items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                disabled={restore.isPending}
                onClick={() => setConfirming(false)}
              >
                {t("Vazgeç")}
              </Button>
              <Button type="button" size="sm" disabled={restore.isPending} onClick={() => void onRestore()}>
                {restore.isPending ? t("Geri yükleniyor…") : t("Evet, geri yükle")}
              </Button>
            </div>
          ) : (
            <Button type="button" size="sm" variant="outline" onClick={() => setConfirming(true)}>
              <RotateCcwIcon aria-hidden /> {t("Bu sürüme dön")}
            </Button>
          )
        ) : null}
      </div>
      {confirming && (
        <p className="text-[13px] text-muted-foreground">
          {t(
            "v{{version}}'in içeriği yeni bir sürüm olarak hemen yayınlanır ve taslak da ona eşitlenir; yayınlanmamış taslak değişiklikleri kaybolur.",
            { version }
          )}
        </p>
      )}
      {restore.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(restore.error)}
        </p>
      )}
      <DiffView diff={diff} />
    </section>
  )
}
