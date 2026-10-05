import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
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
import { useInviteUser } from "../hooks/use-users"
import { inviteSchema, type InviteInput, type InviteValues } from "../schemas"
import type { Role } from "../types"
import { RoleGroupsFields } from "./role-groups-fields"

const FIELDS = ["email", "role", "groups"] as const

/** Üyelik yalnızca davetle (ADR-015). Form diyalog içeriğinde: her açılışta temiz başlar. */
export function InviteUserDialog({
  open,
  onOpenChange,
  actorRole,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  actorRole: Role | null
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <InviteForm actorRole={actorRole} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

function InviteForm({ actorRole, onDone }: { actorRole: Role | null; onDone: () => void }) {
  const invite = useInviteUser()
  const { t } = useTranslation()
  const form = useForm<InviteInput, unknown, InviteValues>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "member", groups: "" },
    // onTouched değil: Radix odak tuzağıyla çakışır (bkz. create-key-dialog)
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const role = useWatch({ control: form.control, name: "role" })

  const onSubmit = form.handleSubmit((values) => {
    if (invite.isPending) return
    invite.mutate(values, {
      onSuccess: (user) => {
        toast.success(t("{{email}} kuruma eklendi. Hesabı yoksa kurulum e-postası gönderildi.", { email: user.email }))
        onDone()
      },
      onError: (error) =>
        applyServerError(form, error, { user_exists: "email", user_in_other_tenant: "email" }, FIELDS),
    })
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("Kişi davet et")}</DialogTitle>
        <DialogDescription>
          {t("Hesabı yoksa parola belirleme e-postası gider; varsa kurumuna hemen eklenir.")}
        </DialogDescription>
      </DialogHeader>
      <FormField id="invite-email" label={t("E-posta")} error={errors.email?.message}>
        {(aria) => (
          <Input
            id="invite-email"
            type="email"
            autoComplete="off"
            spellCheck={false}
            inputMode="email"
            {...aria}
            {...form.register("email")}
          />
        )}
      </FormField>
      <RoleGroupsFields
        idPrefix="invite"
        actorRole={actorRole}
        role={role}
        roleField={form.register("role")}
        groupsField={form.register("groups")}
        errors={{ role: errors.role?.message, groups: errors.groups?.message }}
      />
      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={invite.isPending}>
          {invite.isPending ? t("Gönderiliyor…") : t("Davet et")}
        </Button>
      </DialogFooter>
    </form>
  )
}
