import { useMemo, useState } from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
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
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { Project } from "../api"
import { useCreateProject, useUpdateProject } from "../hooks/use-projects"
import { projectSchemaFor, type ProjectFormInput, type ProjectFormValues } from "../schemas"

const FIELDS = ["name", "instructions"] as const
// Talimata özgü sunucu kodları alanın altına; koruma engeli talimatın metniyle (errors-projects)
const INSTRUCTION_CODES = new Set(["content_blocked", "guard_text_too_long"])

/**
 * Yeni proje ve düzenleme tek form (KPA maketi): ad ve isteğe bağlı talimat; sayaç kurumun
 * `project_instructions_chars` sınırından. İçerik diyalogla söküldüğü için her açılış temiz başlar (Idempotency-Key
 * dahil). Düzenlemede yalnızca değişen alanlar gider.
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
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <ProjectForm
          project={project}
          onCancel={() => onOpenChange(false)}
          onDone={(p) => (onOpenChange(false), onSaved?.(p))}
        />
      </DialogContent>
    </Dialog>
  )
}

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
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID())
  const limits = useTenantLimits()
  const max = limits.project_instructions_chars
  const resolver = useMemo(() => zodResolver(projectSchemaFor(limits)), [limits])
  const form = useForm<ProjectFormInput, unknown, ProjectFormValues>({
    resolver,
    defaultValues: { name: project?.name ?? "", instructions: project?.instructions ?? "" },
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const length = useWatch({ control: form.control, name: "instructions", compute: messageLength })

  const onError = (error: unknown) => {
    if (error instanceof ApiError && INSTRUCTION_CODES.has(error.code)) {
      form.setError("instructions", { message: errorMessage(error, "instructions") }, { shouldFocus: true })
      return
    }
    applyServerError(form, error, {}, FIELDS)
  }

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    if (!project) {
      create.mutate(
        { body: values, idempotencyKey },
        {
          onSuccess: (p) => (toast.success(t("“{{name}}” oluşturuldu.", { name: p.name })), onDone(p)),
          onError: (error) => (setIdempotencyKey(crypto.randomUUID()), onError(error)),
        }
      )
      return
    }
    const body = {
      ...(values.name !== project.name ? { name: values.name } : {}),
      ...(values.instructions !== project.instructions ? { instructions: values.instructions } : {}),
    }
    if (Object.keys(body).length === 0) return onDone(project)
    update.mutate(
      { id: project.id, body },
      { onSuccess: (p) => (toast.success(t("“{{name}}” kaydedildi.", { name: p.name })), onDone(p)), onError }
    )
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{project ? t("Projeyi düzenle") : t("Yeni proje")}</DialogTitle>
        <DialogDescription>
          {t("Projedeki her sohbet bu talimatla cevaplanır. Projelerini yalnızca sen görürsün.")}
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
        help={t("Bu projedeki her sohbette cevaplara eklenir. Kaydederken kurumunun güvenlik kurallarıyla denetlenir.")}
      >
        {(aria) => (
          <Textarea
            id="project-instructions"
            rows={8}
            className="max-h-[50dvh]"
            placeholder={t("Örn. Cevaplarını kısa ve madde madde yaz; emin olmadığın sayıyı uydurma.")}
            {...aria}
            {...form.register("instructions")}
          />
        )}
      </FormField>
      <p
        className={cn(
          "-mt-2 text-right text-xs tabular-nums",
          length > max ? "text-destructive" : "text-muted-foreground"
        )}
      >
        {t("{{n}} / {{max}} karakter", { n: formatNumber(length), max: formatNumber(max) })}
      </p>
      <InlineError>{errors.root?.message}</InlineError>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("Vazgeç")}
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? t("Kaydediliyor…") : project ? t("Kaydet") : t("Projeyi aç")}
        </Button>
      </DialogFooter>
    </form>
  )
}
