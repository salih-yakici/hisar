import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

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
import { applyServerError } from "@/lib/form-errors"
import type { PresentationTemplate } from "../api"
import { useUpdateTemplate } from "../hooks"
import { renameSchema, type RenameValues } from "../schemas"

export function RenameTemplateDialog({
  template,
  open,
  onOpenChange,
}: {
  template: PresentationTemplate
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>{open && <RenameForm template={template} onDone={() => onOpenChange(false)} />}</DialogContent>
    </Dialog>
  )
}

function RenameForm({ template, onDone }: { template: PresentationTemplate; onDone: () => void }) {
  const { t } = useTranslation()
  const update = useUpdateTemplate()
  const form = useForm<RenameValues>({ resolver: zodResolver(renameSchema), defaultValues: { name: template.name } })
  const { errors } = form.formState
  const onSubmit = form.handleSubmit((values) =>
    update.mutate(
      { id: template.id, body: { name: values.name } },
      {
        onSuccess: (tpl) => {
          toast.success(t("Şablonun adı “{{name}}” oldu.", { name: tpl.name }))
          onDone()
        },
        onError: (error) => applyServerError(form, error, {}, ["name"]),
      }
    )
  )
  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("Şablonu yeniden adlandır")}</DialogTitle>
        <DialogDescription>{t("Ad, sihirbazda ve sunum kartında görünür.")}</DialogDescription>
      </DialogHeader>
      <FormField id="template-name" label={t("Şablonun adı")} error={errors.name?.message}>
        {(aria) => <Input id="template-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <InlineError>{errors.root?.message}</InlineError>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          {t("Vazgeç")}
        </Button>
        <Button type="submit" disabled={update.isPending}>
          {update.isPending ? t("Kaydediliyor…") : t("Kaydet")}
        </Button>
      </DialogFooter>
    </form>
  )
}
