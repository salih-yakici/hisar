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
import { applyServerError } from "@/lib/form-errors"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { ProjectPrompt } from "../api"
import { useCreatePrompt, useUpdatePrompt } from "../hooks/use-project-prompts"
import { exceeds, promptSchemaFor, type PromptFormInput, type PromptFormValues } from "../schemas"
import { CharCount } from "./char-count"

const FIELDS = ["name", "body"] as const
const COUNT_ID = "prompt-body-count"

/** Yeni hazır prompt ve düzenleme (PPY maketi): ad ve metin; metnin sınırı tek iletininki (`chat_message_max_chars`),
 * aşılınca metin kesilmez, Kaydet kapanır. İçerik diyalogla söküldüğü için her açılış temiz başlar. */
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
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <PromptForm {...form} onClose={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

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
  const resolver = useMemo(() => zodResolver(promptSchemaFor(limits, prompt?.body)), [limits, prompt])
  const form = useForm<PromptFormInput, unknown, PromptFormValues>({
    resolver,
    defaultValues: { name: prompt?.name ?? "", body: prompt?.body ?? "" },
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const body = useWatch({ control: form.control, name: "body" })
  const over = exceeds(body, max, prompt?.body)

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    const settled = {
      onSuccess: (p: ProjectPrompt) => (toast.success(t("“{{name}}” kaydedildi.", { name: p.name })), onClose()),
      onError: (error: unknown) => applyServerError(form, error, {}, FIELDS),
    }
    if (!prompt) return create.mutate(values, settled)
    const changes = {
      ...(values.name !== prompt.name ? { name: values.name } : {}),
      ...(values.body !== prompt.body ? { body: values.body } : {}),
    }
    if (Object.keys(changes).length === 0) return onClose()
    update.mutate({ id: prompt.id, body: changes }, settled)
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex min-w-0 flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{prompt ? t("Hazır prompt'u düzenle") : t("Yeni hazır prompt")}</DialogTitle>
        <DialogDescription>
          {t("Bu prompt'u proje sayfasındaki listeden ya da yazma kutusundaki + menüsünden seçip kullanırsın.")}
        </DialogDescription>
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
