import { useState, useMemo } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { Link, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon, CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import type { TenantSkill } from "../api"
import { useCreateSkill, useUpdateSkill } from "../hooks/use-skills"
import { isToolScope, skillSchemaFor, slugify } from "@/features/skills/schemas"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { SkillValues } from "@/features/skills/schemas"
import { KindPicker, BodyField, ToolScopeField } from "@/features/skills/components/skill-editor/fields-parts"
import { FilesField } from "@/features/skills/components/skill-editor/files-field"
import { SkillLifecycleStrip } from "@/features/skills/components/skill-editor/skill-lifecycle-strip"
import { SkillUsageCard, DeleteSkillButton } from "@/features/skills/components/skill-editor/usage-parts"
import { SkillVersions } from "@/features/skills/components/skill-editor/versions-parts"
import { InlineError } from "@/components/shared/inline-error"
import { PageHeader } from "@/components/shared/page-header"

const FIELDS = ["slug", "title", "kind", "category", "description", "body", "files"] as const
function valuesOf(s: TenantSkill): SkillValues {
  return {
    slug: s.slug,
    title: s.title,
    kind: s.kind,
    category: s.category,
    description: s.description,
    body: s.body,
    tool_scope: (s.tool_scope ?? []).filter(isToolScope),
    files: Object.entries(s.files).map(([path, text]) => ({ path, text })),
  }
}
const EMPTY: SkillValues = {
  slug: "",
  title: "",
  kind: "task",
  category: "",
  description: "",
  body: "",
  tool_scope: [],
  files: [],
}
/** Kurum skill'i (ADR-045): yaz (taslak) → yayınla (owner/admin) → sürümler; asistanlar yalnızca yayındakini görür. */
export function SkillEditor({ skill }: { skill?: TenantSkill }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const editing = !!skill
  const create = useCreateSkill()
  const update = useUpdateSkill()
  // Gövde ve ek dosya sınırları kurumdan; yüklenince şema yeniden kurulur
  const limits = useTenantLimits()
  const resolver = useMemo(() => zodResolver(skillSchemaFor(limits)), [limits])
  const form = useForm<SkillValues>({
    resolver,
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
      tool_scope: v.tool_scope,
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
        await navigate({ to: "/skills/$slug", params: { slug: created.slug } })
      }
    } catch (error) {
      applyServerError(form, error, { skill_slug_taken: "slug", skill_too_large: "files" }, FIELDS)
    }
  })

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Link
          to="/skills"
          className="inline-flex w-fit items-center gap-1 text-label text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Skill'ler")}
        </Link>
        <PageHeader
          title={skill ? skill.title : t("Yeni skill")}
          description={t("Asistanların bir işi kurumunun kurallarına göre yapması için yönerge yaz.")}
          actions={skill && <DeleteSkillButton skill={skill} onDeleted={() => navigate({ to: "/skills" })} />}
        />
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
          <ToolScopeField form={form} />
          <FilesField form={form} />
        </fieldset>
        {form.formState.errors.root && <InlineError>{form.formState.errors.root.message}</InlineError>}
        <div className="flex flex-wrap items-center gap-3 border-t pt-5">
          <Button type="submit" disabled={pending || (editing && !isDirty)}>
            <CheckIcon aria-hidden />
            {pending ? t("Kaydediliyor…") : editing ? t("Taslağı kaydet") : t("Taslak olarak oluştur")}
          </Button>
          <span className="text-label text-muted-foreground" aria-live="polite">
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
