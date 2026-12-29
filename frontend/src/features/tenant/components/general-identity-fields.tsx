import { useState } from "react"
import { Controller, useWatch, type UseFormReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { AssistantAvatar, defaultAvatar } from "@/components/shared/assistant-avatar"
import { AvatarGrid } from "@/components/shared/avatar-grid"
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
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { GENERAL_ASSISTANT } from "@/lib/builtin-assistants"
import { GENERAL_NAME_MAX, type GeneralAssistantFormValues } from "../schemas"

/** Genel asistanın kurumun verdiği adı ve simgesi (IKK): boş ad "Genel asistan", seçilmemiş simge yerleşik simge. */
export function GeneralIdentityFields({
  form,
  disabled,
}: {
  form: UseFormReturn<GeneralAssistantFormValues>
  disabled: boolean
}) {
  const { t } = useTranslation()
  const { errors } = form.formState
  const avatar = useWatch({ control: form.control, name: "avatar" })
  return (
    <div className="grid gap-4 border-t pt-4 sm:grid-cols-[auto_minmax(0,1fr)] sm:gap-5">
      <div className="flex items-center gap-3 sm:flex-col sm:gap-2">
        <span aria-hidden>
          <AssistantAvatar avatar={avatar} seed={GENERAL_ASSISTANT} name="" className="size-18" />
        </span>
        <AvatarDialog
          value={avatar}
          disabled={disabled}
          onPick={(preset) => form.setValue("avatar", preset, { shouldDirty: true })}
        />
        <InlineError className="text-xs">{errors.avatar?.message && t(errors.avatar.message)}</InlineError>
      </div>
      <FormField
        id="general-assistant-name"
        label={t("Adı")}
        error={errors.name?.message}
        help={t('Sohbette ve analitikte bu adla görünür. Boş bırakırsan "Genel asistan" yazar.')}
      >
        {(aria) => (
          <Controller
            control={form.control}
            name="name"
            render={({ field }) => (
              <Input
                id="general-assistant-name"
                autoComplete="off"
                maxLength={GENERAL_NAME_MAX}
                placeholder={t("Genel asistan")}
                className="sm:max-w-90"
                {...aria}
                {...field}
                disabled={disabled}
              />
            )}
          />
        )}
      </FormField>
    </div>
  )
}

function AvatarDialog({
  value,
  disabled,
  onPick,
}: {
  value: string | null
  disabled: boolean
  onPick: (avatar: string) => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const current = value?.replace(/^preset:/, "") ?? defaultAvatar(GENERAL_ASSISTANT)
  const [selected, setSelected] = useState(current)
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (next) setSelected(current)
        setOpen(next)
      }}
    >
      <DialogTrigger asChild>
        <Button type="button" variant="outline" size="sm" disabled={disabled}>
          {t("Simgeyi değiştir")}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t("Simge seç")}</DialogTitle>
          <DialogDescription>{t("Sohbette asistanın yanında görünür.")}</DialogDescription>
        </DialogHeader>
        <AvatarGrid
          value={selected}
          name={t("Asistan")}
          label={t("Hazır simgeler")}
          itemLabel={(n) => t("Simge {{n}}", { n })}
          onChange={setSelected}
        />
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
            {t("Vazgeç")}
          </Button>
          <Button
            type="button"
            onClick={() => {
              if (selected !== current) onPick(`preset:${selected}`)
              setOpen(false)
            }}
          >
            {t("Seç")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
