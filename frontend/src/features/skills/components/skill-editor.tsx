import { useId, useState } from "react"
import { useFieldArray, useForm, useWatch, type UseFormReturn } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { Link, useNavigate } from "@tanstack/react-router"
import {
  AlertTriangleIcon,
  ArrowLeftIcon,
  CheckIcon,
  FileTextIcon,
  HistoryIcon,
  PlusIcon,
  RocketIcon,
  RotateCcwIcon,
  Trash2Icon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { cn } from "cn"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LineDiffView } from "@/components/shared/line-diff-view"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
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
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { formatDateTime } from "@/lib/format"
import { lineDiff } from "@/lib/line-diff"
import type { ScanWarning, TenantSkill } from "../api"
import {
  useCreateSkill,
  useDeleteSkill,
  usePublishSkill,
  useRestoreSkill,
  useSkillScan,
  useSkillUsage,
  useSkillVersion,
  useSkillVersions,
  useUpdateSkill,
} from "../hooks/use-skills"
import { FORMAT_BODY_MAX, TASK_BODY_MAX, skillSchema, slugify, type SkillValues } from "../schema"

const NOTE_MAX = 500
const FIELDS = ["slug", "title", "kind", "category", "description", "body", "files"] as const

function valuesOf(s: TenantSkill): SkillValues {
  return {
    slug: s.slug,
    title: s.title,
    kind: s.kind,
    category: s.category,
    description: s.description,
    body: s.body,
    files: Object.entries(s.files).map(([path, text]) => ({ path, text })),
  }
}

const EMPTY: SkillValues = { slug: "", title: "", kind: "gorev", category: "", description: "", body: "", files: [] }

/** Kurum skill'i (ADR-045): yaz (taslak) → yayınla (owner/admin) → sürümler; asistanlar yalnızca yayındakini görür. */
export function SkillEditor({ skill }: { skill?: TenantSkill }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const editing = !!skill
  const create = useCreateSkill()
  const update = useUpdateSkill()
  const form = useForm<SkillValues>({
    resolver: zodResolver(skillSchema),
    defaultValues: skill ? valuesOf(skill) : EMPTY,
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { isDirty } = form.formState
  const pending = create.isPending || update.isPending
  const [slugTouched, setSlugTouched] = useState(false)

  const save = form.handleSubmit(async (v) => {
    const body = {
      title: v.title,
      description: v.description,
      kind: v.kind,
      category: v.category,
      body: v.body,
      files: Object.fromEntries(v.files.map((f) => [f.path.trim(), f.text])),
    }
    try {
      if (skill) {
        const saved = await update.mutateAsync({ slug: skill.slug, body })
        form.reset(valuesOf(saved))
        toast.success(t("“{{name}}” taslağı kaydedildi; yayınlayınca asistanlar kullanır.", { name: saved.title }))
      } else {
        const created = await create.mutateAsync({ ...body, slug: v.slug })
        toast.success(
          t("“{{name}}” taslak olarak oluşturuldu; yayınlayınca asistanlara seçilebilir.", { name: created.title })
        )
        await navigate({ to: "/skiller/$slug", params: { slug: created.slug } })
      }
    } catch (error) {
      applyServerError(form, error, { skill_slug_taken: "slug", skill_too_large: "files" }, FIELDS)
    }
  })

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Link
          to="/skiller"
          className="inline-flex w-fit items-center gap-1 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Skill'ler")}
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl leading-tight font-semibold tracking-tight break-words sm:text-[28px]">
              {skill ? skill.title : t("Yeni skill")}
            </h1>
            <p className="mt-1 text-muted-foreground">
              {t("Asistanların bir işi kurumunun kurallarına göre yapması için yönerge yaz.")}
            </p>
          </div>
          {skill && <DeleteSkillButton skill={skill} onDeleted={() => navigate({ to: "/skiller" })} />}
        </div>
        {skill && <SkillLifecycleStrip skill={skill} formDirty={isDirty} />}
      </div>

      <form
        noValidate
        onSubmit={(e) => {
          e.preventDefault()
          void save()
        }}
        className="flex flex-col gap-6 rounded-xl border bg-card p-5 shadow-xs sm:p-6"
      >
        <fieldset disabled={pending} className="flex min-w-0 flex-col gap-5">
          <legend className="sr-only">{t("Skill")}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField id="sk-title" label={t("Ad")} error={form.formState.errors.title?.message}>
              {(aria) => (
                <Input
                  id="sk-title"
                  {...aria}
                  {...form.register("title", {
                    onChange: (e) => {
                      if (!editing && !slugTouched) form.setValue("slug", slugify(e.target.value))
                    },
                  })}
                  placeholder={t("ör. Kurumumuzun Jira kuralları")}
                />
              )}
            </FormField>
            <FormField
              id="sk-slug"
              label={t("Kısa ad")}
              error={form.formState.errors.slug?.message}
              help={editing ? t("Oluşturulunca değişmez.") : t("Asistan tanımında bu adla seçilir.")}
            >
              {(aria) => (
                <Input
                  id="sk-slug"
                  {...aria}
                  readOnly={editing}
                  className="font-mono"
                  {...form.register("slug", { onChange: () => setSlugTouched(true) })}
                />
              )}
            </FormField>
          </div>
          <KindPicker form={form} locked={skill?.published_version != null} />
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_200px]">
            <FormField
              id="sk-desc"
              label={t("Açıklama")}
              error={form.formState.errors.description?.message}
              help={t(
                "Model bu metne bakıp skill'i ne zaman kullanacağına karar verir: ne işe yaradığını ve hangi isteklerde gerektiğini yaz."
              )}
            >
              {(aria) => (
                <Textarea id="sk-desc" rows={2} maxLength={1024} {...aria} {...form.register("description")} />
              )}
            </FormField>
            <FormField id="sk-cat" label={t("Kategori (isteğe bağlı)")} error={form.formState.errors.category?.message}>
              {(aria) => (
                <Input id="sk-cat" maxLength={40} {...aria} {...form.register("category")} placeholder="Jira" />
              )}
            </FormField>
          </div>
          <BodyField form={form} />
          <FilesField form={form} />
        </fieldset>
        {form.formState.errors.root && (
          <p role="alert" className="text-sm text-destructive">
            {form.formState.errors.root.message}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3 border-t pt-5">
          <Button type="submit" disabled={pending || (editing && !isDirty)}>
            <CheckIcon aria-hidden />
            {pending ? t("Kaydediliyor…") : editing ? t("Taslağı kaydet") : t("Taslak olarak oluştur")}
          </Button>
          <span className="text-[13px] text-muted-foreground" aria-live="polite">
            {editing ? (isDirty ? t("Kaydedilmemiş değişiklik var.") : t("Taslak kayıtlı.")) : ""}
          </span>
        </div>
      </form>

      {skill && (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
          <SkillVersions skill={skill} />
          <SkillUsageCard skill={skill} />
        </div>
      )}
    </div>
  )
}

type Form = UseFormReturn<SkillValues>

function KindPicker({ form, locked }: { form: Form; locked: boolean }) {
  const { t } = useTranslation()
  const kind = useWatch({ control: form.control, name: "kind" })
  const options = [
    {
      value: "gorev" as const,
      label: t("Görev"),
      help: t("Bir işin nasıl yapılacağı (kurallar, adımlar, örnekler). Asistan gerektiğinde yükler; uzun olabilir."),
    },
    {
      value: "bicim" as const,
      label: t("Biçim"),
      help: t("Kısa üslup yönergesi. Talimata her zaman eklenir; en çok 1500 karakter, ek dosya yok."),
    },
  ]
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm leading-none font-medium" id="sk-kind">
        {t("Tür")}
      </span>
      <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-labelledby="sk-kind">
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={kind === o.value}
            disabled={locked && kind !== o.value}
            onClick={() => form.setValue("kind", o.value, { shouldDirty: true, shouldValidate: true })}
            className={cn(
              "flex flex-col gap-1 rounded-lg border p-3 text-left transition-[border-color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50",
              kind === o.value ? "border-primary ring-1 ring-primary" : "hover:border-border-strong"
            )}
          >
            <span className="flex items-center gap-1.5 text-sm font-medium">
              {kind === o.value && <CheckIcon aria-hidden className="size-4 text-primary" />}
              {o.label}
            </span>
            <span className="text-xs text-muted-foreground">{o.help}</span>
          </button>
        ))}
      </div>
      {locked && <p className="text-xs text-muted-foreground">{t("Yayınlanmış skill'in türü değişmez.")}</p>}
    </div>
  )
}

function BodyField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const kind = useWatch({ control: form.control, name: "kind" })
  const body = useWatch({ control: form.control, name: "body" }) ?? ""
  const max = kind === "bicim" ? FORMAT_BODY_MAX : TASK_BODY_MAX
  return (
    <FormField
      id="sk-body"
      label={t("Yönerge")}
      error={form.formState.errors.body?.message}
      help={
        <span className={cn(body.length > max && "text-destructive")}>
          {t("{{count}} / {{max}} karakter · Markdown kullanabilirsin (başlık, madde, tablo).", {
            count: body.length,
            max,
          })}
        </span>
      }
    >
      {(aria) => (
        <Textarea
          id="sk-body"
          rows={kind === "bicim" ? 4 : 14}
          className="font-mono text-[13px]"
          {...aria}
          {...form.register("body")}
          placeholder={
            kind === "bicim"
              ? t("ör. Cevaplarını resmi bir dille ve “siz” hitabıyla yaz.")
              : t("Ne zaman kullanılır, adımlar, kurallar, örnekler… (Markdown başlıklarıyla)")
          }
        />
      )}
    </FormField>
  )
}

function FilesField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const kind = useWatch({ control: form.control, name: "kind" })
  const files = useFieldArray({ control: form.control, name: "files" })
  const errors = form.formState.errors.files
  if (kind === "bicim" && files.fields.length === 0) return null
  return (
    <section className="flex flex-col gap-3" aria-labelledby="sk-files">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="sk-files" className="text-sm font-medium">
            {t("Ek dosyalar (isteğe bağlı)")}
          </h2>
          <p className="text-xs text-muted-foreground">
            {t(
              "Uzun örnekler, kontrol listeleri, şablonlar. Yönergede adını geçir; asistan gerektiğinde okur. Betikler sandbox gelene kadar çalıştırılmaz."
            )}
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={kind === "bicim" || files.fields.length >= 10}
          onClick={() => files.append({ path: `references/dosya-${files.fields.length + 1}.md`, text: "" })}
        >
          <PlusIcon aria-hidden /> {t("Dosya ekle")}
        </Button>
      </div>
      {errors?.message && (
        <p role="alert" className="text-xs text-destructive">
          {t(errors.message)}
        </p>
      )}
      {files.fields.map((field, i) => (
        <div key={field.id} className="flex flex-col gap-2 rounded-lg border p-3">
          <div className="flex items-end gap-2">
            <div className="min-w-0 flex-1">
              <FormField id={`sk-file-${i}`} label={t("Yol")} error={errors?.[i]?.path?.message}>
                {(aria) => (
                  <Input
                    id={`sk-file-${i}`}
                    className="font-mono text-[13px]"
                    {...aria}
                    {...form.register(`files.${i}.path`)}
                  />
                )}
              </FormField>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={t("Dosyayı kaldır")}
              onClick={() => files.remove(i)}
            >
              <Trash2Icon aria-hidden />
            </Button>
          </div>
          <Label htmlFor={`sk-file-text-${i}`} className="sr-only">
            {t("İçerik")}
          </Label>
          <Textarea
            id={`sk-file-text-${i}`}
            rows={6}
            className="font-mono text-[13px]"
            {...form.register(`files.${i}.text`)}
          />
        </div>
      ))}
    </section>
  )
}

// --- yaşam döngüsü --------------------------------------------------------------------------------------------
function SkillLifecycleStrip({ skill, formDirty }: { skill: TenantSkill; formDirty: boolean }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const published = skill.published_version != null
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border bg-card px-4 py-3 shadow-xs">
      <RocketIcon aria-hidden className="size-4 text-muted-foreground" />
      <span className="text-sm font-medium">
        {published ? t("Yayında: v{{version}}", { version: skill.published_version }) : t("Yayınlanmadı")}
      </span>
      {!published ? (
        <StatusBadge tone="warning">{t("Asistanlara seçilemez")}</StatusBadge>
      ) : (
        skill.has_unpublished_changes && <StatusBadge tone="warning">{t("Yayınlanmamış değişiklik var")}</StatusBadge>
      )}
      <div className="ml-auto flex items-center gap-3">
        {formDirty && (
          <span className="text-[13px] text-muted-foreground">{t("Yayınlamak için önce taslağı kaydet.")}</span>
        )}
        <Button
          type="button"
          size="sm"
          disabled={formDirty || !skill.has_unpublished_changes}
          onClick={() => setOpen(true)}
        >
          <RocketIcon aria-hidden /> {t("Yayınla")}
        </Button>
      </div>
      <PublishSkillDialog skill={skill} open={open} onOpenChange={setOpen} />
    </div>
  )
}

function PublishSkillDialog({
  skill,
  open,
  onOpenChange,
}: {
  skill: TenantSkill
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const publish = usePublishSkill()
  const scan = useSkillScan(skill.slug, open)
  const previous = useSkillVersion(skill.slug, open ? (skill.published_version ?? null) : null)
  const [note, setNote] = useState("")
  const noteId = useId()

  async function onPublish() {
    try {
      const saved = await publish.mutateAsync({ slug: skill.slug, note: note.trim() })
      if (isPendingApproval(saved)) {
        toast.info(pendingApprovalMessage())
        setNote("")
        onOpenChange(false)
        return
      }
      toast.success(
        t("“{{name}}” v{{version}} yayında. Bu skill'i kullanan asistanlar yeniden yayınlanınca bu sürüme geçer.", {
          name: saved.title,
          version: saved.published_version,
        })
      )
      setNote("")
      onOpenChange(false)
    } catch {
      // hata aşağıda
    }
  }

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
          <DialogTitle>{t("Skill'i yayınla")}</DialogTitle>
          <DialogDescription>
            {t(
              "Yayınlanan sürüm asistan formunda seçilebilir. Bu skill'i kullanan, yayındaki asistanlar kendi kopyalarıyla çalışmayı sürdürür; yeniden yayınlanınca yeni sürüme geçer."
            )}
          </DialogDescription>
        </DialogHeader>

        {scan.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : scan.isError ? (
          <ErrorState error={scan.error} onRetry={() => void scan.refetch()} />
        ) : (
          <ScanWarnings warnings={scan.data} />
        )}

        {skill.published_version != null && (
          <section className="flex flex-col gap-2 text-sm">
            <h3 className="font-medium">{t("Yayındaki sürüme göre değişenler")}</h3>
            {previous.isPending ? (
              <LoadingSkeleton rows={2} />
            ) : previous.isError ? (
              <ErrorState error={previous.error} onRetry={() => void previous.refetch()} />
            ) : (
              <SkillDiff
                before={{ ...previous.data, files: previous.data.files }}
                after={{ ...skill, files: skill.files }}
              />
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
            placeholder={t("ör. Durum adları için statusCategory kuralı eklendi.")}
          />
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
          <Button type="button" disabled={publish.isPending || !note.trim()} onClick={() => void onPublish()}>
            <RocketIcon aria-hidden /> {publish.isPending ? t("Yayınlanıyor…") : t("Yayınla")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ScanWarnings({ warnings }: { warnings: ScanWarning[] }) {
  const { t } = useTranslation()
  const labels: Record<ScanWarning["rule"], string> = {
    override: t("Önceki talimatları geçersiz kılmaya çalışan ifade"),
    role: t("Asistanın rolünü değiştirmeye ya da talimatını açığa çıkarmaya yönelik ifade"),
    tools: t("Onay ya da kullanıcı bilgisi olmadan işlem yaptırmaya yönelik ifade"),
    secret: t("Parola, anahtar ya da belirteç gibi görünen değer"),
    url: t("Dış adres"),
    hidden: t("Görünmeyen karakter"),
  }
  if (warnings.length === 0) {
    return (
      <p className="rounded-lg border bg-muted/30 p-3 text-sm text-muted-foreground">
        {t("İstem enjeksiyonu taramasında uyarı yok.")}
      </p>
    )
  }
  return (
    <section className="flex flex-col gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm">
      <p className="flex items-center gap-2 font-medium">
        <AlertTriangleIcon aria-hidden className="size-4 text-warning" />
        {t("{{count}} uyarı: içeriği gözden geçir. Yayın engellenmez; karar senin.", { count: warnings.length })}
      </p>
      <ul className="flex flex-col gap-1.5">
        {warnings.map((w, i) => (
          <li key={i} className="flex flex-col">
            <span>
              {labels[w.rule]} · <code className="text-xs">{w.where}</code>
            </span>
            <span className="text-xs break-words text-muted-foreground">“{w.excerpt}”</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

type Comparable = { title: string; description: string; body: string; files: Record<string, string> }

function SkillDiff({ before, after }: { before: Comparable; after: Comparable }) {
  const { t } = useTranslation()
  const added = Object.keys(after.files).filter((p) => !(p in before.files))
  const removed = Object.keys(before.files).filter((p) => !(p in after.files))
  const changed = Object.keys(after.files).filter((p) => p in before.files && before.files[p] !== after.files[p])
  const same =
    before.title === after.title &&
    before.description === after.description &&
    before.body === after.body &&
    !added.length &&
    !removed.length &&
    !changed.length
  if (same) return <p className="text-sm text-muted-foreground">{t("Fark yok.")}</p>
  return (
    <div className="flex flex-col gap-3 text-sm">
      {before.title !== after.title && (
        <p>
          <span className="text-muted-foreground">{t("Ad")}: </span>
          <span className="line-through decoration-destructive/60">{before.title}</span> →{" "}
          <span className="font-medium">{after.title}</span>
        </p>
      )}
      {before.description !== after.description && (
        <LineDiffView label={t("Açıklama")} lines={lineDiff(before.description, after.description)} />
      )}
      {before.body !== after.body && <LineDiffView label={t("Yönerge")} lines={lineDiff(before.body, after.body)} />}
      {(added.length > 0 || removed.length > 0 || changed.length > 0) && (
        <p className="flex flex-wrap items-center gap-1.5">
          <span className="text-muted-foreground">{t("Ek dosyalar")}:</span>
          {added.map((p) => (
            <StatusBadge key={`+${p}`} tone="success">
              + {p}
            </StatusBadge>
          ))}
          {removed.map((p) => (
            <StatusBadge key={`-${p}`} tone="danger">
              − {p}
            </StatusBadge>
          ))}
          {changed.map((p) => (
            <StatusBadge key={`~${p}`} tone="warning">
              ~ {p}
            </StatusBadge>
          ))}
        </p>
      )}
    </div>
  )
}

function SkillVersions({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  const versions = useSkillVersions(skill.slug)
  const [selected, setSelected] = useState<number | null>(null)
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs" aria-labelledby="sk-versions">
      <h2 id="sk-versions" className="flex items-center gap-2 text-base font-semibold">
        <HistoryIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Sürümler")}
      </h2>
      {versions.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : versions.isError ? (
        <ErrorState error={versions.error} onRetry={() => void versions.refetch()} />
      ) : versions.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t("Henüz yayın yok. Her yayın burada bir sürüm olarak kalır; istediğinde eskisine dönersin.")}
        </p>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,240px)_minmax(0,1fr)]">
          <ul className="flex flex-col gap-1" aria-label={t("Sürümler")}>
            {versions.data.map((v) => {
              const current =
                (selected ?? versions.data.find((x) => !x.active)?.version ?? versions.data[0].version) === v.version
              return (
                <li key={v.version}>
                  <button
                    type="button"
                    aria-pressed={current}
                    onClick={() => setSelected(v.version)}
                    className={cn(
                      "flex w-full flex-col gap-0.5 rounded-lg border px-3 py-2 text-left text-sm transition-colors hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                      current && "border-primary bg-primary/5"
                    )}
                  >
                    <span className="flex items-center gap-2">
                      <span className="font-medium">v{v.version}</span>
                      {v.active && <StatusBadge tone="success">{t("Yayında")}</StatusBadge>}
                      {v.warnings > 0 && (
                        <StatusBadge tone="warning">{t("{{count}} uyarı", { count: v.warnings })}</StatusBadge>
                      )}
                    </span>
                    <span className="line-clamp-2 break-words">{v.note}</span>
                    <span className="text-xs text-muted-foreground">{formatDateTime(v.published_at)}</span>
                  </button>
                </li>
              )
            })}
          </ul>
          <SkillVersionDetail
            key={selected ?? "varsayilan"}
            skill={skill}
            version={selected ?? versions.data.find((x) => !x.active)?.version ?? versions.data[0].version}
          />
        </div>
      )}
    </section>
  )
}

function SkillVersionDetail({ skill, version }: { skill: TenantSkill; version: number }) {
  const { t } = useTranslation()
  const detail = useSkillVersion(skill.slug, version)
  const restore = useRestoreSkill()
  const [confirming, setConfirming] = useState(false)
  if (detail.isPending) return <LoadingSkeleton rows={3} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />

  async function onRestore() {
    try {
      const saved = await restore.mutateAsync({ slug: skill.slug, version })
      toast.success(
        t("v{{from}} geri yüklendi; v{{version}} olarak yayında.", { from: version, version: saved.published_version })
      )
      setConfirming(false)
    } catch {
      // hata aşağıda
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-medium">{t("v{{version}} → şimdiki taslak", { version })}</h3>
        {(!detail.data.active || skill.has_unpublished_changes) &&
          (confirming ? (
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
          ))}
      </div>
      {confirming && (
        <p className="text-[13px] text-muted-foreground">
          {t(
            "v{{version}} yeni sürüm olarak hemen yayınlanır ve taslak ona eşitlenir; yayınlanmamış değişiklikler kaybolur.",
            {
              version,
            }
          )}
        </p>
      )}
      {restore.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(restore.error)}
        </p>
      )}
      <SkillDiff before={detail.data} after={skill} />
    </div>
  )
}

function SkillUsageCard({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  const usage = useSkillUsage(skill.slug)
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs" aria-labelledby="sk-usage">
      <h2 id="sk-usage" className="flex items-center gap-2 text-base font-semibold">
        <FileTextIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Kullanan asistanlar")}
      </h2>
      {usage.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : usage.isError ? (
        <ErrorState error={usage.error} onRetry={() => void usage.refetch()} />
      ) : usage.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {skill.published_version == null
            ? t("Yayınlayınca asistan formundaki Yetenekler adımında seçilebilir.")
            : t("Henüz bir asistan bu skill'i seçmedi. Asistanın Yetenekler adımından ekle.")}
        </p>
      ) : (
        <ul className="flex flex-col gap-2 text-sm">
          {usage.data.map((u) => (
            <li key={u.assistant_id} className="flex flex-col gap-0.5">
              <Link
                to="/asistanlar/$assistantId"
                params={{ assistantId: u.assistant_id }}
                className="font-medium underline-offset-4 hover:underline"
              >
                {u.name}
              </Link>
              <span className="text-xs text-muted-foreground">
                {u.published_skill_version != null
                  ? t("Yayındaki asistan sürümünde v{{version}} kopyası", { version: u.published_skill_version })
                  : t("Yalnızca taslakta seçili")}
                {u.published_skill_version != null &&
                  skill.published_version != null &&
                  u.published_skill_version !== skill.published_version &&
                  " · " + t("asistanı yeniden yayınlayınca v{{version}}'e geçer", { version: skill.published_version })}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function DeleteSkillButton({ skill, onDeleted }: { skill: TenantSkill; onDeleted: () => void }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const remove = useDeleteSkill()
  const usage = useSkillUsage(skill.slug)
  const users = usage.data?.length ?? 0
  const confirm = async () => {
    try {
      await remove.mutateAsync(skill.slug)
    } catch {
      return
    }
    toast.success(t("“{{name}}” silindi.", { name: skill.title }))
    onDeleted()
  }
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (remove.isPending) return
        setOpen(next)
        if (!next) remove.reset()
      }}
    >
      <AlertDialogTrigger asChild>
        <Button variant="outline" className="text-destructive hover:text-destructive">
          {t("Sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: skill.title })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {users > 0
              ? t(
                  "{{count}} asistan bu skill'i kullanıyor. Yayındaki asistanlar kendi kopyalarıyla çalışmayı sürdürür; taslaklarda seçim düşer ve bir sonraki kayıtta kaldırman gerekir.",
                  { count: users }
                )
              : t("Skill ve bütün sürümleri silinir. Geri alınamaz.")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {users > 0 && (
          <p role="status" className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-[13px] break-words">
            {t("Etkilenecek asistanlar: {{names}}", { names: (usage.data ?? []).map((u) => u.name).join(", ") })}
          </p>
        )}
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Skill'i sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
