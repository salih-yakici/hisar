import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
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
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { useCreateGroup, useDeleteGroup } from "../hooks/use-access"
import { groupSchema, type GroupFormValues } from "../schemas"
import type { TenantGroup } from "../types"

/** Grup aç: yalnızca ad (SSO eşlemesi adım 7'de). Form diyalog içeriğinde: her açılışta temiz başlar. */
export function CreateGroupDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <CreateGroupForm onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

function CreateGroupForm({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const create = useCreateGroup()
  const form = useForm<GroupFormValues>({
    resolver: zodResolver(groupSchema),
    defaultValues: { name: "" },
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const onSubmit = form.handleSubmit(({ name }) => {
    if (create.isPending) return
    create.mutate(name, {
      onSuccess: (g) => (toast.success(t("“{{name}}” grubu açıldı.", { name: g.name })), onDone()),
      onError: (error) =>
        applyServerError(form, error, { group_exists: "name", group_limit_reached: "name" }, ["name"]),
    })
  })
  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("Grup aç")}</DialogTitle>
        <DialogDescription>
          {t("Gruba kişi ekleyip rol verirsin; koleksiyon ve asistan erişimi de grup adıyla kısıtlanır.")}
        </DialogDescription>
      </DialogHeader>
      <FormField
        id="group-name"
        label={t("Ad")}
        error={errors.name?.message}
        help={t("Küçük harf, rakam, - ve _ (örnek: finans, insan-kaynaklari).")}
      >
        {(aria) => (
          <Input
            id="group-name"
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            maxLength={41}
            {...aria}
            {...form.register("name")}
          />
        )}
      </FormField>
      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? t("Açılıyor…") : t("Grubu aç")}
        </Button>
      </DialogFooter>
    </form>
  )
}

const detail = (error: unknown, field: string) =>
  error instanceof ApiError ? Number(error.details.find((d) => d.field === field)?.issue ?? 0) : 0

/**
 * K8: önce onaysız silinir; üyesi ya da rolü varsa sunucu sayıları döner (`group_in_use`) ve ekran onay ister
 * (`force`). Bazı kaynakların tek erişim grubu hiç silinmez (`group_sole_access`, YT3: silinse kaynak herkese
 * açılırdı): ne yapılacağı sayılarla söylenir.
 */
export function DeleteGroupDialog({
  group,
  onOpenChange,
}: {
  group: TenantGroup | null
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const remove = useDeleteGroup()
  const code = remove.error instanceof ApiError ? remove.error.code : null
  const inUse = code === "group_in_use"
  const inAcl = code === "group_sole_access"

  const confirm = () => {
    if (!group) return
    remove.mutate(
      { name: group.name, force: inUse },
      {
        onSuccess: () => {
          toast.success(t("“{{name}}” grubu silindi.", { name: group.name }))
          onOpenChange(false)
        },
      }
    )
  }

  return (
    <AlertDialog
      open={!!group}
      onOpenChange={(next) => {
        if (remove.isPending) return
        onOpenChange(next)
        if (!next) remove.reset()
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-all">
            {t("“{{name}}” grubu silinsin mi?", { name: group?.name ?? "" })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("Grup Keycloak'tan silinir; üyeler bu gruptan gelen izinleri en geç 5 dakikada kaybeder.")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {inUse && (
          <p role="alert" className="text-sm text-warning">
            {t("Grupta {{members}} üye ve {{roles}} rol var. Yine de silmek için onayla.", {
              members: detail(remove.error, "members"),
              roles: detail(remove.error, "roles"),
            })}
          </p>
        )}
        {inAcl && (
          <p role="alert" className="text-sm text-destructive">
            {t(
              "Bu grup {{assistants}} asistanın ve {{collections}} koleksiyonun tek erişim grubu; silinirse onlar herkese açılır. Önce erişimlerini değiştir.",
              { assistants: detail(remove.error, "assistants"), collections: detail(remove.error, "collections") }
            )}
          </p>
        )}
        {remove.isError && !inUse && !inAcl && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{inAcl ? t("Kapat") : t("Vazgeç")}</AlertDialogCancel>
          {!inAcl && (
            <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
              {remove.isPending ? t("Siliniyor…") : inUse ? t("Yine de sil") : t("Grubu sil")}
            </Button>
          )}
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
