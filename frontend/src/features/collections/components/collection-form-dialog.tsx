import { useId, useMemo } from "react"
import { Controller, useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { AccessLevelsFields } from "@/components/shared/access-levels"
import { SidePanel } from "@/components/shared/side-panel"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { useGroupLimits } from "@/lib/tenant-limits/hooks"
import { useCreateCollection, useUpdateCollection } from "../hooks/use-collections"
import { collectionSchemaFor, type CollectionFormInput, type CollectionFormValues } from "../schemas"
import type { Collection } from "../types"

const FIELDS = ["name", "description", "allowed_groups", "view_groups", "edit_groups", "delete_groups"] as const

/**
 * Oluştur ve düzenle tek form. İçerik diyalogla birlikte söküldüğü için her açılış temiz başlar. Erişim (dört kademe)
 * ve API erişimi yalnızca erişimi değiştirebilene (yanıtta `view_groups` dolu gelir; YT3): düzenleyen ad ve açıklamayı
 * değiştirir.
 */
export function CollectionFormDialog({
  open,
  onOpenChange,
  collection,
  onSaved,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  collection?: Collection
  onSaved?: (c: Collection) => void
}) {
  return (
    <SidePanel open={open} onOpenChange={onOpenChange}>
      <CollectionForm collection={collection} onDone={(c) => (onOpenChange(false), onSaved?.(c))} />
    </SidePanel>
  )
}

function CollectionForm({ collection, onDone }: { collection?: Collection; onDone: (c: Collection) => void }) {
  const { t } = useTranslation()
  const create = useCreateCollection()
  const update = useUpdateCollection()
  const pending = create.isPending || update.isPending
  // Oluşturan modül izniyle gelir; düzenlemede erişim alanları yalnızca erişimi değiştirebilene döner
  const canChangeAccess = !collection || collection.view_groups != null
  const { resourceGroupsMax } = useGroupLimits()
  const resolver = useMemo(() => zodResolver(collectionSchemaFor(resourceGroupsMax)), [resourceGroupsMax])
  const form = useForm<CollectionFormInput, unknown, CollectionFormValues>({
    resolver,
    defaultValues: {
      name: collection?.name ?? "",
      description: collection?.description ?? "",
      allowed_groups: collection?.allowed_groups ?? [],
      view_groups: collection?.view_groups ?? [],
      edit_groups: collection?.edit_groups ?? [],
      delete_groups: collection?.delete_groups ?? [],
      api_access: collection?.api_access ?? false,
    },
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const apiId = useId()
  const apiOn = useWatch({ control: form.control, name: "api_access" })
  const [allowed, view, edit, remove] = useWatch({
    control: form.control,
    name: ["allowed_groups", "view_groups", "edit_groups", "delete_groups"],
  })
  const grouped = allowed.length > 0

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    const onError = (error: unknown) =>
      applyServerError(form, error, { collection_name_taken: "name", collection_limit_reached: "name" }, FIELDS)
    if (collection) {
      const body = canChangeAccess ? values : { name: values.name, description: values.description }
      update.mutate(
        { id: collection.id, body },
        { onSuccess: (c) => (toast.success(t("“{{name}}” güncellendi.", { name: c.name })), onDone(c)), onError }
      )
    } else {
      create.mutate(values, {
        onSuccess: (c) => (toast.success(t("“{{name}}” oluşturuldu.", { name: c.name })), onDone(c)),
        onError,
      })
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{collection ? t("Koleksiyonu düzenle") : t("Yeni koleksiyon")}</DialogTitle>
        <DialogDescription>{t("Asistanlar yanıtlarını koleksiyondaki dokümanlara dayandırır.")}</DialogDescription>
      </DialogHeader>
      <FormField id="col-name" label={t("Ad")} error={errors.name?.message}>
        {(aria) => <Input id="col-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <FormField id="col-description" label={t("Açıklama (isteğe bağlı)")} error={errors.description?.message}>
        {(aria) => <Textarea id="col-description" rows={2} {...aria} {...form.register("description")} />}
      </FormField>
      {canChangeAccess ? (
        <AccessLevelsFields
          kind="collection"
          value={{ allowed, view, edit, delete: remove }}
          onChange={(v) => {
            const opts = { shouldDirty: true, shouldValidate: form.formState.isSubmitted }
            form.setValue("allowed_groups", v.allowed, opts)
            form.setValue("view_groups", v.view, opts)
            form.setValue("edit_groups", v.edit, opts)
            form.setValue("delete_groups", v.delete, opts)
          }}
        />
      ) : (
        <p className="text-xs text-muted-foreground">
          {t("Erişimi ve API ayarını yalnızca koleksiyon yöneticisi değiştirir.")}
        </p>
      )}
      {(["allowed_groups", "view_groups", "edit_groups", "delete_groups"] as const).map(
        (f) =>
          errors[f]?.message && (
            <p key={f} role="alert" className="text-xs text-destructive">
              {t(errors[f].message)}
            </p>
          )
      )}
      {canChangeAccess && (
        <div className="flex items-start justify-between gap-4">
          <div className="flex min-w-0 flex-col gap-0.5">
            <Label htmlFor={apiId}>{t("API erişimi")}</Label>
            <p id={`${apiId}-help`} className="text-xs text-muted-foreground">
              {apiOn && grouped
                ? t("Erişim grubu olan koleksiyon API'de görünmez; API için grupları boşalt.")
                : t("Açıksa kurumunun API anahtarları bu koleksiyonu listeler, doküman yükler ve arar.")}
            </p>
          </div>
          <Controller
            control={form.control}
            name="api_access"
            render={({ field }) => (
              <Switch
                id={apiId}
                aria-describedby={`${apiId}-help`}
                checked={field.value}
                onCheckedChange={field.onChange}
              />
            )}
          />
        </div>
      )}
      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={pending}>
          {pending ? t("Kaydediliyor…") : collection ? t("Kaydet") : t("Koleksiyon oluştur")}
        </Button>
      </DialogFooter>
    </form>
  )
}
