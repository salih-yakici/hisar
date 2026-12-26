import { useMemo } from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { messageLength } from "@/components/shared/chat/chat-composer"
import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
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
import { Textarea } from "@/components/ui/textarea"
import { useFocusReturn } from "@/hooks/use-focus-return"
import { useIdempotencyKey } from "@/hooks/use-idempotency-key"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { Project } from "../api"
import { keepMine, useEditConflict } from "../hooks/use-edit-conflict"
import { useCreateProject, useLoadProject, useUpdateProject } from "../hooks/use-projects"
import { exceeds, projectSchemaFor, type ProjectFormInput, type ProjectFormValues } from "../schemas"
import { CharCount } from "./char-count"
import { ConflictNote } from "./conflict-note"

const FIELDS = ["name", "instructions"] as const
const COUNT_ID = "project-instructions-count"
// Talimata özgü sunucu kodları alanın altına; koruma engeli talimatın metniyle (errors-projects)
const INSTRUCTION_CODES = new Set(["content_blocked", "guard_text_too_long"])

/**
 * Yeni proje ve düzenleme tek form (KPA maketi): ad ve isteğe bağlı talimat; sayaç kurumun
 * `project_instructions_chars` sınırından; sınır aşılınca metin kesilmez, Kaydet kapanır (PPY). İçerik diyalogla
 * söküldüğü için her açılış temiz başlar (Idempotency-Key dahil). Düzenlemede yalnızca değişen alanlar, açılan sürümle
 * gider; araya başka değişiklik girdiyse yazılan durur ve güncel hâl yüklenebilir (`ConflictNote`).
 */
export function ProjectFormDialog({
  open,
  onOpenChange,
  project,
  onSaved,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  project?: Project
  onSaved?: (p: Project) => void
}) {
  const focus = useFocusReturn()
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-3xl" {...focus}>
        <ProjectForm
          project={project}
          onCancel={() => onOpenChange(false)}
          onDone={(p) => (onOpenChange(false), onSaved?.(p))}
        />
      </DialogContent>
    </Dialog>
  )
}

const draftOf = (p?: Project): ProjectFormInput => ({ name: p?.name ?? "", instructions: p?.instructions ?? "" })

function ProjectForm({
  project,
  onCancel,
  onDone,
}: {
  project?: Project
  onCancel: () => void
  onDone: (p: Project) => void
}) {
  const { t } = useTranslation()
  const create = useCreateProject()
  const update = useUpdateProject()
  const pending = create.isPending || update.isPending
  const idempotency = useIdempotencyKey()
  const limits = useTenantLimits()
  const max = limits.project_instructions_chars
  const loadProject = useLoadProject()
  const { base, conflict, resolve, toggle } = useEditConflict({
    row: project,
    load: async () => project && (await loadProject(project.id)),
    toDraft: draftOf,
    merge: (mine, old, latest) => ({
      name: keepMine(mine.name, old.name, latest.name),
      instructions: keepMine(mine.instructions, old.instructions, latest.instructions),
    }),
    onDraft: (draft) => form.reset(draft),
  })
  const resolver = useMemo(() => zodResolver(projectSchemaFor(limits, base?.instructions)), [limits, base])
  const form = useForm<ProjectFormInput, unknown, ProjectFormValues>({
    resolver,
    defaultValues: draftOf(project),
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const instructions = useWatch({ control: form.control, name: "instructions" })
  const over = exceeds(instructions, max, base?.instructions)

  const onError = (error: unknown) => {
    if (error instanceof ApiError && INSTRUCTION_CODES.has(error.code)) {
      form.setError("instructions", { message: errorMessage(error, "instructions") }, { shouldFocus: true })
      return
    }
    applyServerError(form, error, {}, FIELDS)
  }

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    if (!base) {
      create.mutate(
        { body: values, idempotencyKey: idempotency.key },
        {
          onSuccess: (p) => (toast.success(t("“{{name}}” oluşturuldu.", { name: p.name })), onDone(p)),
          onError: (error) => (idempotency.afterError(error), onError(error)),
        }
      )
      return
    }
    const body = {
      ...(values.name !== base.name ? { name: values.name } : {}),
      ...(values.instructions !== base.instructions ? { instructions: values.instructions } : {}),
    }
    if (Object.keys(body).length === 0) return onDone(base)
    update.mutate(
      { id: base.id, body: { ...body, version: base.version } },
      {
        onSuccess: (p) => (toast.success(t("“{{name}}” kaydedildi.", { name: p.name })), onDone(p)),
        onError: (error) =>
          void resolve(error, form.getValues()).then((handled) => (handled ? undefined : onError(error)), onError),
      }
    )
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex min-w-0 flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{project ? t("Projeyi düzenle") : t("Yeni proje")}</DialogTitle>
        <DialogDescription>
          {project
            ? t("Değişiklik, projeyi gören herkesin yeni cevaplarında geçerli olur.")
            : t("Projedeki her sohbet bu talimatla cevaplanır. Paylaşmadıkça projeni yalnızca sen görürsün.")}
        </DialogDescription>
      </DialogHeader>
      <FormField id="project-name" label={t("Proje adı")} error={errors.name?.message}>
        {(aria) => (
          <Input
            id="project-name"
            autoComplete="off"
            placeholder={t("Örn. Çeyrek satış raporu")}
            {...aria}
            {...form.register("name")}
          />
        )}
      </FormField>
      <FormField
        id="project-instructions"
        label={t("Talimat (isteğe bağlı)")}
        error={errors.instructions?.message}
        help={t("Her cevaba eklenir. Kaydederken kurumunun güvenlik kurallarıyla denetlenir.")}
      >
        {(aria) => (
          <Textarea
            id="project-instructions"
            // Uzun talimat kutunun içinde kayar, boşluksuz uzun metin pencereyi genişletmez (field-sizing-fixed)
            className="field-sizing-fixed h-80 max-h-[45dvh] overflow-y-auto"
            placeholder={t("Örn. Cevaplarını kısa ve madde madde yaz; emin olmadığın sayıyı uydurma.")}
            aria-invalid={aria["aria-invalid"] || over}
            aria-describedby={[aria["aria-describedby"], COUNT_ID].filter(Boolean).join(" ")}
            {...form.register("instructions")}
          />
        )}
      </FormField>
      <CharCount id={COUNT_ID} length={messageLength(instructions)} max={max} over={over} />
      {conflict && <ConflictNote latest={conflict.latest} onToggle={() => toggle(form.getValues())} />}
      <InlineError>{errors.root?.message}</InlineError>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("Vazgeç")}
        </Button>
        <Button type="submit" disabled={pending || over}>
          {pending ? t("Kaydediliyor…") : project ? t("Kaydet") : t("Projeyi aç")}
        </Button>
      </DialogFooter>
    </form>
  )
}
