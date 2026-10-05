import { useState } from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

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
import { applyServerError } from "@/lib/form-errors"
import { useUpdateUser } from "../hooks/use-users"
import { updateSchema, type UpdateInput, type UpdateValues } from "../schemas"
import type { Role, User } from "../types"
import { RoleGroupsFields } from "./role-groups-fields"

const FIELDS = ["role", "groups"] as const

export function EditUserButton({ user, actorRole }: { user: User; actorRole: Role | null }) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm">
          <span aria-hidden="true">{t("Düzenle")}</span>
          <span className="sr-only">{t("{{email}} kişisini düzenle", { email: user.email })}</span>
        </Button>
      </DialogTrigger>
      <DialogContent>
        <EditForm user={user} actorRole={actorRole} onDone={() => setOpen(false)} />
      </DialogContent>
    </Dialog>
  )
}

function EditForm({ user, actorRole, onDone }: { user: User; actorRole: Role | null; onDone: () => void }) {
  const update = useUpdateUser()
  const { t } = useTranslation()
  const form = useForm<UpdateInput, unknown, UpdateValues>({
    resolver: zodResolver(updateSchema),
    defaultValues: { role: user.role, groups: user.groups.join(", ") },
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const role = useWatch({ control: form.control, name: "role" })

  const onSubmit = form.handleSubmit((values) => {
    if (update.isPending) return
    update.mutate(
      { id: user.id, body: values },
      {
        onSuccess: () => {
          toast.success(t("{{email}} güncellendi.", { email: user.email }))
          onDone()
        },
        onError: (error) => applyServerError(form, error, { last_owner: "role" }, FIELDS),
      }
    )
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("Kişiyi düzenle")}</DialogTitle>
        <DialogDescription className="break-all">{user.email}</DialogDescription>
      </DialogHeader>
      <RoleGroupsFields
        idPrefix="edit"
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
        <Button type="submit" disabled={update.isPending}>
          {update.isPending ? t("Kaydediliyor…") : t("Kaydet")}
        </Button>
      </DialogFooter>
    </form>
  )
}
