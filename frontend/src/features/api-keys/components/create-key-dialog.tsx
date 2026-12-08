import { useState } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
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
import { useCreateApiKey } from "../hooks/use-api-keys"
import { createKeySchema, toCreateBody, type CreateKeyInput, type CreateKeyValues } from "../schemas"
import type { ApiKeyCreated } from "../types"
import { useCurrency } from "@/lib/currency-provider"
import { InlineError } from "@/components/shared/inline-error"
import { KeyUsage } from "./key-usage"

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
  canSeeModels = false,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Kapanınca odak buraya; açan buton (boş durum) sökülmüş olabilir. */
  returnFocusRef?: React.RefObject<HTMLButtonElement | null>
  /** Modelleri görebilen (`platform.catalog.view`): oluşturulunca kullanım seçimi ve örnek (MH). */
  canSeeModels?: boolean
}) {
  const [created, setCreated] = useState<ApiKeyCreated | null>(null)
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID())
  const create = useCreateApiKey()
  const { t } = useTranslation()
  const currency = useCurrency()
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
          applyServerError(form, error, { key_name_taken: "name" }, FIELDS)
        },
      }
    )
  })

  const secretShown = !!created?.key
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        // Seçim ve örnekle uzayan pencere kendi içinde kayar (anahtar üstte kalır)
        className={created && canSeeModels ? "max-h-(--dialog-max-height) overflow-y-auto sm:max-w-2xl" : undefined}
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
          <CreatedView created={created} canSeeModels={canSeeModels} onDone={() => onOpenChange(false)} />
        ) : (
          <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>{t("Yeni API anahtarı")}</DialogTitle>
              <DialogDescription>{t("Anahtar oluşturulduğunda yalnızca bir kez gösterilir.")}</DialogDescription>
            </DialogHeader>

            <FormField
              id="key-name"
              label={t("Ad")}
              error={errors.name?.message}
              help={t("Örnek: crm-uretim. Kurum içinde benzersiz olmalı.")}
            >
              {(aria) => (
                <Input id="key-name" autoComplete="off" spellCheck={false} {...aria} {...form.register("name")} />
              )}
            </FormField>
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                id="key-budget"
                label={t("Bütçe ({{currency}})", { currency })}
                error={errors.max_budget?.message}
                help={t("Boş: sınırsız")}
              >
                {(aria) => (
                  <Input
                    id="key-budget"
                    inputMode="decimal"
                    autoComplete="off"
                    {...aria}
                    {...form.register("max_budget")}
                  />
                )}
              </FormField>
              <FormField
                id="key-rpm"
                label={t("Hız sınırı (istek/dk)")}
                error={errors.rpm_limit?.message}
                help={t("Boş: sınırsız")}
              >
                {(aria) => (
                  <Input
                    id="key-rpm"
                    inputMode="numeric"
                    autoComplete="off"
                    {...aria}
                    {...form.register("rpm_limit")}
                  />
                )}
              </FormField>
            </div>

            {errors.root && <InlineError>{errors.root.message}</InlineError>}
            <DialogFooter>
              <Button type="submit" disabled={create.isPending}>
                {create.isPending ? t("Oluşturuluyor…") : t("Anahtar oluştur")}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

function CreatedView({
  created,
  canSeeModels,
  onDone,
}: {
  created: ApiKeyCreated
  canSeeModels: boolean
  onDone: () => void
}) {
  const { t } = useTranslation()
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("“{{name}}” oluşturuldu", { name: created.name })}</DialogTitle>
        <DialogDescription>
          {created.key
            ? t("Anahtarı şimdi kopyala ve güvenli bir yerde sakla. Bu pencere kapanınca bir daha gösterilmez.")
            : t(
                "Bu istek daha önce işlenmiş; anahtar o yanıtta gösterildi ve güvenlik gereği bir daha gösterilemez. Kaybettiysen bu anahtarı silip yenisini oluştur."
              )}
        </DialogDescription>
      </DialogHeader>
      {created.key && <CodeBlock code={created.key} label={t("API anahtarı")} />}
      {canSeeModels && <KeyUsage />}
      <DialogFooter>
        <Button onClick={onDone}>{created.key ? t("Kopyaladım, kapat") : t("Tamam")}</Button>
      </DialogFooter>
    </div>
  )
}
