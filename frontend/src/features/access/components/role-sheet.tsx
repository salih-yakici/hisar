import { Controller, useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { LockIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SidePanel } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { useCreateRole, usePermissionCatalog, useUpdateRole } from "../hooks/use-access"
import { roleEditBlock } from "../rules"
import { roleSchema, suggestRoleKey, type RoleFormValues } from "../schemas"
import type { PermissionInfo, TenantRole } from "../types"
import { AccessChangeNote, RoleName } from "./role-name"
import { PermissionPicker } from "./permission-picker"

const FIELDS = ["key", "display_name", "description", "permissions"] as const

/** Rol oluştur / düzenle / gör çekmecesi. `role` yoksa oluşturma; sistem rolü ya da `manage` yoksa salt okunur. */
export function RoleSheet({
  open,
  onOpenChange,
  role,
  actorPerms,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  role?: TenantRole
  actorPerms: readonly string[]
}) {
  return (
    <SidePanel open={open} onOpenChange={onOpenChange} wide>
      <RoleSheetBody role={role} actorPerms={actorPerms} onDone={() => onOpenChange(false)} />
    </SidePanel>
  )
}

function RoleSheetBody({
  role,
  actorPerms,
  onDone,
}: {
  role?: TenantRole
  actorPerms: readonly string[]
  onDone: () => void
}) {
  const { t } = useTranslation()
  const catalog = usePermissionCatalog()
  const block = role ? roleEditBlock(actorPerms, role) : null
  const header = (
    <DialogHeader>
      <DialogTitle className="flex flex-wrap items-center gap-2">
        {role ? <RoleName role={role} /> : t("Rol oluştur")}
        {role?.system && (
          <StatusBadge tone="neutral">
            <LockIcon aria-hidden className="mr-1 size-3" />
            {t("Sistem rolü")}
          </StatusBadge>
        )}
      </DialogTitle>
      <DialogDescription>
        {block ? t(block) : t("Rolün adını ve izinlerini seç. Rolü sonra kişilere ya da gruplara verirsin.")}
      </DialogDescription>
    </DialogHeader>
  )
  if (catalog.isPending)
    return (
      <>
        {header}
        <LoadingSkeleton rows={6} />
      </>
    )
  if (catalog.isError)
    return (
      <>
        {header}
        <ErrorState error={catalog.error} onRetry={() => catalog.refetch()} />
      </>
    )
  return role && block ? (
    <>
      {header}
      <ReadOnlyRole role={role} catalog={catalog.data} actorPerms={actorPerms} />
    </>
  ) : (
    <RoleForm header={header} role={role} catalog={catalog.data} actorPerms={actorPerms} onDone={onDone} />
  )
}

function ReadOnlyRole({
  role,
  catalog,
  actorPerms,
}: {
  role: TenantRole
  catalog: PermissionInfo[]
  actorPerms: readonly string[]
}) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-4">
      {role.description && <p className="text-sm">{role.description}</p>}
      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-medium">{t("İzinler")}</span>
        <PermissionPicker
          catalog={catalog}
          value={role.permissions}
          onChange={() => undefined}
          actorPerms={actorPerms}
          readOnly
        />
      </div>
    </div>
  )
}

function RoleForm({
  header,
  role,
  catalog,
  actorPerms,
  onDone,
}: {
  header: React.ReactNode
  role?: TenantRole
  catalog: PermissionInfo[]
  actorPerms: readonly string[]
  onDone: () => void
}) {
  const { t } = useTranslation()
  const create = useCreateRole()
  const update = useUpdateRole()
  const pending = create.isPending || update.isPending
  const form = useForm<RoleFormValues>({
    resolver: zodResolver(roleSchema),
    defaultValues: {
      key: role?.key ?? "",
      display_name: role?.display_name ?? "",
      description: role?.description ?? "",
      permissions: role?.permissions ?? [],
    },
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState

  const nameField = form.register("display_name", {
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => {
      if (!role && !form.getFieldState("key").isDirty) form.setValue("key", suggestRoleKey(e.target.value))
    },
  })

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    const onError = (error: unknown) =>
      applyServerError(
        form,
        error,
        { role_exists: "key", role_limit_reached: "key", role_permission_limit: "permissions" },
        FIELDS
      )
    const done = (message: string) => {
      toast.success(message, {
        description: t("Değişiklik kişilerin oturumunda en geç 5 dakikada etkinleşir; yeni girişte hemen."),
      })
      onDone()
    }
    const { key, ...body } = values
    if (role)
      update.mutate(
        { key: role.key, body },
        { onSuccess: (r) => done(t("“{{name}}” güncellendi.", { name: r.display_name })), onError }
      )
    else
      create.mutate(
        { key, ...body },
        { onSuccess: (r) => done(t("“{{name}}” oluşturuldu.", { name: r.display_name })), onError }
      )
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-1 flex-col gap-4">
      {header}
      <FormField id="role-name" label={t("Ad")} error={errors.display_name?.message}>
        {(aria) => <Input id="role-name" autoComplete="off" maxLength={80} {...aria} {...nameField} />}
      </FormField>
      <FormField
        id="role-key"
        label={t("Anahtar")}
        error={errors.key?.message}
        help={role ? t("Anahtar değişmez.") : t("Addan önerilir; sonra değiştirilemez.")}
      >
        {(aria) => (
          <Input
            id="role-key"
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            maxLength={40}
            readOnly={!!role}
            {...aria}
            {...form.register("key")}
          />
        )}
      </FormField>
      <FormField id="role-description" label={t("Açıklama")} error={errors.description?.message}>
        {(aria) => (
          <Textarea id="role-description" rows={2} maxLength={300} {...aria} {...form.register("description")} />
        )}
      </FormField>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm leading-none font-medium">{t("İzinler")}</span>
        <Controller
          control={form.control}
          name="permissions"
          render={({ field }) => (
            <PermissionPicker
              catalog={catalog}
              value={field.value}
              onChange={field.onChange}
              actorPerms={actorPerms}
              invalid={!!errors.permissions}
              describedBy={errors.permissions ? "role-permissions-error" : undefined}
            />
          )}
        />
        {errors.permissions && (
          <p id="role-permissions-error" className="text-xs text-destructive">
            {t(errors.permissions.message ?? "")}
          </p>
        )}
      </div>
      <AccessChangeNote />
      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={pending}>
          {pending ? t("Kaydediliyor…") : role ? t("Kaydet") : t("Rolü oluştur")}
        </Button>
      </DialogFooter>
    </form>
  )
}
