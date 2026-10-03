import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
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
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { useCreateCollection, useUpdateCollection } from "../hooks/use-collections"
import { collectionSchema, type CollectionFormInput, type CollectionFormValues } from "../schemas"
import type { Collection } from "../types"

const FIELDS = ["name", "description", "allowed_groups"] as const

/** Oluştur ve düzenle tek form. İçerik diyalogla birlikte söküldüğü için her açılış temiz başlar. */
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
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <CollectionForm collection={collection} onDone={(c) => (onOpenChange(false), onSaved?.(c))} />
      </DialogContent>
    </Dialog>
  )
}

function CollectionForm({ collection, onDone }: { collection?: Collection; onDone: (c: Collection) => void }) {
  const create = useCreateCollection()
  const update = useUpdateCollection()
  const pending = create.isPending || update.isPending
  const form = useForm<CollectionFormInput, unknown, CollectionFormValues>({
    resolver: zodResolver(collectionSchema),
    defaultValues: {
      name: collection?.name ?? "",
      description: collection?.description ?? "",
      allowed_groups: collection?.allowed_groups.join(", ") ?? "",
    },
    mode: "onSubmit", // onTouched değil: Radix odak tuzağıyla çakışır (create-key-dialog)
    reValidateMode: "onChange",
  })
  const { errors } = form.formState

  const onSubmit = form.handleSubmit((values) => {
    if (pending) return
    const onError = (error: unknown) =>
      applyServerError(form, error, { collection_name_taken: "name", collection_limit_reached: "name" }, FIELDS)
    if (collection) {
      update.mutate(
        { id: collection.id, body: values },
        { onSuccess: (c) => (toast.success(`“${c.name}” güncellendi.`), onDone(c)), onError }
      )
    } else {
      create.mutate(values, { onSuccess: (c) => (toast.success(`“${c.name}” oluşturuldu.`), onDone(c)), onError })
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{collection ? "Koleksiyonu düzenle" : "Yeni koleksiyon"}</DialogTitle>
        <DialogDescription>Asistanlar yanıtlarını koleksiyondaki dokümanlara dayandırır.</DialogDescription>
      </DialogHeader>
      <FormField id="col-name" label="Ad" error={errors.name?.message}>
        {(aria) => <Input id="col-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <FormField id="col-description" label="Açıklama (isteğe bağlı)" error={errors.description?.message}>
        {(aria) => <Textarea id="col-description" rows={2} {...aria} {...form.register("description")} />}
      </FormField>
      <FormField
        id="col-groups"
        label="Erişim grupları"
        error={errors.allowed_groups?.message}
        help="Boş bırakırsan kurumundaki herkes görür. Gruplar yazarsan (örnek: ik, hukuk) yalnızca o gruptakiler arar ve görür."
      >
        {(aria) => (
          <Input
            id="col-groups"
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            {...aria}
            {...form.register("allowed_groups")}
          />
        )}
      </FormField>
      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={pending}>
          {pending ? "Kaydediliyor…" : collection ? "Kaydet" : "Koleksiyon oluştur"}
        </Button>
      </DialogFooter>
    </form>
  )
}
