import { useState } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"

import { CodeBlock } from "@/components/shared/code-block"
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
import { Label } from "@/components/ui/label"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { useCreateApiKey } from "../hooks/use-api-keys"
import { createKeySchema, toCreateBody, type CreateKeyInput, type CreateKeyValues } from "../schemas"
import type { ApiKeyCreated } from "../types"

const FIELDS = ["name", "max_budget", "rpm_limit"] as const
const EMPTY: CreateKeyInput = { name: "", max_budget: "", rpm_limit: "" }

/**
 * Anahtar oluşturma (docs/03 › api-keys).
 * - Diyalog başına bir Idempotency-Key: çift tıklama / ağ tekrarı ikinci anahtar üretmez.
 *   Hatadan sonra gövde değişebileceği için yeni anahtar alınır (aksi halde idempotency_key_reused).
 * - Gizli anahtar YALNIZCA bu yanıtta gelir; ekran kapatılınca bir daha gösterilemez. Bu yüzden
 *   gösterilirken dışarı tıklama / Esc ile kapanmaz, kullanıcı açıkça kapatır.
 * - Kontrollü ve listeden BAĞIMSIZ bir yerde durur: ilk anahtar oluşunca liste boş durumdan
 *   tabloya geçer; diyalog boş durumun içinde olsaydı söküler ve anahtar kaybolurdu.
 *   Her açılışta `key` değişir → form, sonuç ve idempotency anahtarı sıfırdan başlar.
 */
export function CreateKeyDialog({
  open,
  onOpenChange,
  returnFocusRef,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Kapanınca odak buraya; açan buton (boş durum) sökülmüş olabilir. */
  returnFocusRef?: React.RefObject<HTMLButtonElement | null>
}) {
  const [created, setCreated] = useState<ApiKeyCreated | null>(null)
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID())
  const create = useCreateApiKey()
  const form = useForm<CreateKeyInput, unknown, CreateKeyValues>({
    resolver: zodResolver(createKeySchema),
    defaultValues: EMPTY,
    // onTouched DEĞİL: blur'da hata satırı DOM'a girerken odak bir an body'de olur; Radix
    // FocusScope bunu "odaklı öğe silindi" sanıp odağı diyalog kabına çeker, Tab bozulur.
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors } = form.formState

  const onSubmit = form.handleSubmit((values) => {
    if (create.isPending) return
    create.mutate(
      { body: toCreateBody(values), idempotencyKey },
      {
        onSuccess: setCreated,
        onError: (error) => {
          setIdempotencyKey(crypto.randomUUID())
          if (error instanceof ApiError && error.code === "key_name_taken") {
            form.setError("name", { message: errorMessage(error) }, { shouldFocus: true })
            return
          }
          if (error instanceof ApiError && error.code === "validation_error") {
            const fields = error.details.map((d) => d.field).filter((f) => FIELDS.includes(f as never))
            if (fields.length) {
              for (const f of fields) form.setError(f as (typeof FIELDS)[number], { message: "Geçersiz değer." })
              return
            }
          }
          form.setError("root", { message: errorMessage(error) })
        },
      },
    )
  })

  const secretShown = !!created?.key
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={!secretShown}
        onInteractOutside={(e) => secretShown && e.preventDefault()}
        onEscapeKeyDown={(e) => secretShown && e.preventDefault()}
        onCloseAutoFocus={(e) => {
          if (!returnFocusRef?.current) return
          e.preventDefault()
          returnFocusRef.current.focus()
        }}
      >
        {created ? (
          <CreatedView created={created} onDone={() => onOpenChange(false)} />
        ) : (
          <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>Yeni API anahtarı</DialogTitle>
              <DialogDescription>Anahtar oluşturulduğunda yalnızca bir kez gösterilir.</DialogDescription>
            </DialogHeader>

            <Field id="key-name" label="Ad" error={errors.name?.message} help="Örnek: crm-uretim. Kurum içinde benzersiz olmalı.">
              {(aria) => <Input id="key-name" autoComplete="off" spellCheck={false} {...aria} {...form.register("name")} />}
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field id="key-budget" label="Bütçe (USD)" error={errors.max_budget?.message} help="Boş: sınırsız">
                {(aria) => <Input id="key-budget" inputMode="decimal" autoComplete="off" {...aria} {...form.register("max_budget")} />}
              </Field>
              <Field id="key-rpm" label="Hız sınırı (istek/dk)" error={errors.rpm_limit?.message} help="Boş: sınırsız">
                {(aria) => <Input id="key-rpm" inputMode="numeric" autoComplete="off" {...aria} {...form.register("rpm_limit")} />}
              </Field>
            </div>

            {errors.root && (
              <p role="alert" className="text-sm text-destructive">
                {errors.root.message}
              </p>
            )}
            <DialogFooter>
              <Button type="submit" disabled={create.isPending}>
                {create.isPending ? "Oluşturuluyor…" : "Anahtar oluştur"}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

function CreatedView({ created, onDone }: { created: ApiKeyCreated; onDone: () => void }) {
  return (
    <div className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>“{created.name}” oluşturuldu</DialogTitle>
        <DialogDescription>
          {created.key
            ? "Anahtarı şimdi kopyala ve güvenli bir yerde sakla. Bu pencere kapanınca bir daha gösterilmez."
            : "Bu istek daha önce işlenmiş; anahtar o yanıtta gösterildi ve güvenlik gereği bir daha gösterilemez. Kaybettiysen bu anahtarı silip yenisini oluştur."}
        </DialogDescription>
      </DialogHeader>
      {created.key && <CodeBlock code={created.key} label="API anahtarı" />}
      <DialogFooter>
        <Button onClick={onDone}>{created.key ? "Kopyaladım, kapat" : "Tamam"}</Button>
      </DialogFooter>
    </div>
  )
}

function Field({
  id,
  label,
  error,
  help,
  children,
}: {
  id: string
  label: string
  error?: string
  help?: string
  children: (aria: { "aria-invalid": boolean; "aria-describedby"?: string }) => React.ReactNode
}) {
  const describedBy = [help && `${id}-yardim`, error && `${id}-hata`].filter(Boolean).join(" ") || undefined
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children({ "aria-invalid": !!error, "aria-describedby": describedBy })}
      {help && !error && (
        <p id={`${id}-yardim`} className="text-xs text-muted-foreground">
          {help}
        </p>
      )}
      {error && (
        <p id={`${id}-hata`} className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
