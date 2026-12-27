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
import { applyServerError } from "@/lib/form-errors"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { ProjectPrompt } from "../api"
import { keepMine, useEditConflict } from "../hooks/use-edit-conflict"
import { useCreatePrompt, useLoadPrompt, useUpdatePrompt } from "../hooks/use-project-prompts"
import { exceeds, promptSchemaFor, type PromptFormInput, type PromptFormValues } from "../schemas"
import { CharCount } from "./char-count"
import { ConflictNote } from "./conflict-note"

const FIELDS = ["name", "body"] as const
const COUNT_ID = "prompt-body-count"

/** Yeni hazır prompt ve düzenleme (PPY maketi): ad ve metin; metnin sınırı tek iletininki (`chat_message_max_chars`),
 * aşılınca metin kesilmez, Kaydet kapanır. Düzenlemede çakışma proje formundaki gibi (`ConflictNote`). İçerik diyalogla söküldüğü için her açılış temiz başlar. */
export function PromptFormDialog({
  open,
  onOpenChange,
  ...form
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  projectId: string
  /** Düzenlenen prompt; yoksa yeni */
  prompt?: ProjectPrompt
}) {
  const focus = useFocusReturn()
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-xl" {...focus}>
        <PromptForm {...form} onClose={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

const draftOf = (p?: ProjectPrompt): PromptFormInput => ({ name: p?.name ?? "", body: p?.body ?? "" })

function PromptForm({
  projectId,
  prompt,
  onClose,
}: {
  projectId: string
  prompt?: ProjectPrompt
  onClose: () => void
}) {
  const { t } = useTranslation()
  const create = useCreatePrompt(projectId)
  const update = useUpdatePrompt(projectId)
  const pending = create.isPending || update.isPending
  const limits = useTenantLimits()
  const max = limits.chat_message_max_chars
  const loadPrompt = useLoadPrompt(projectId)
  const { base, conflict, resolve, toggle } = useEditConflict({
    row: prompt,
    load: async () => prompt && (await loadPrompt(prompt.id)),
    toDraft: draftOf,
    merge: (mine, old, latest) => ({
      name: keepMine(mine.name, old.name, latest.name),
      body: keepMine(mine.body, old.body, latest.body),
    }),
    onDraft: (draft) => form.reset(draft),
  })
  const resolver = useMemo(() => zodResolver(promptSchemaFor(limits, base?.body)), [limits, base])
  const form = useForm<PromptFormInput, unknown, PromptFormValues>({
    resolver,
    defaultValues: draftOf(prompt),
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const body = useWatch({ control: form.control, name: "body" })
  const over = exceeds(body, max, base?.body)

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    const onError = (error: unknown) => applyServerError(form, error, {}, FIELDS)
    const settled = {
      onSuccess: (p: ProjectPrompt) => (toast.success(t("“{{name}}” kaydedildi.", { name: p.name })), onClose()),
      onError: (error: unknown) =>
        void resolve(error, form.getValues()).then((handled) => (handled ? undefined : onError(error)), onError),
    }
    if (!base) return create.mutate(values, settled)
    const changes = {
      ...(values.name !== base.name ? { name: values.name } : {}),
      ...(values.body !== base.body ? { body: values.body } : {}),
    }
    if (Object.keys(changes).length === 0) return onClose()
    update.mutate({ id: base.id, body: { ...changes, version: base.version } }, settled)
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex min-w-0 flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{prompt ? t("Hazır prompt'u düzenle") : t("Yeni hazır prompt")}</DialogTitle>
        <DialogDescription>{t("Projeyi gören herkes bu prompt'u listeden seçip kullanabilir.")}</DialogDescription>
      </DialogHeader>
      <FormField id="prompt-name" label={t("Ad")} error={errors.name?.message}>
        {(aria) => (
          <Input
            id="prompt-name"
            autoComplete="off"
            placeholder={t("Örn. Sözleşme özeti")}
            {...aria}
            {...form.register("name")}
          />
        )}
      </FormField>
      <FormField
        id="prompt-body"
        label={t("Prompt metni")}
        error={errors.body?.message}
        help={t("Değişecek yerleri köşeli ayraçla yaz: [tarih]. Göndermeden önce doldurursun.")}
      >
        {(aria) => (
          <Textarea
            id="prompt-body"
            className="field-sizing-fixed h-44 max-h-[40dvh] overflow-y-auto"
            placeholder={t("Örn. Ekteki sözleşmeyi üç cümleyle özetle.")}
            {...aria}
            aria-invalid={aria["aria-invalid"] || over}
            aria-describedby={[aria["aria-describedby"], COUNT_ID].filter(Boolean).join(" ")}
            {...form.register("body")}
          />
        )}
      </FormField>
      <CharCount id={COUNT_ID} length={messageLength(body)} max={max} over={over} />
      {conflict && <ConflictNote latest={conflict.latest} onToggle={() => toggle(form.getValues())} />}
      <InlineError>{errors.root?.message}</InlineError>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose}>
          {t("Vazgeç")}
        </Button>
        <Button type="submit" disabled={pending || over}>
          {pending ? t("Kaydediliyor…") : t("Kaydet")}
        </Button>
      </DialogFooter>
    </form>
  )
}
