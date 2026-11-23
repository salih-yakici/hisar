import { useState } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { useSignup } from "../hooks/use-signup"
import { signupSchema, type SignupForm as Values } from "../schemas"
import { suggestSlug } from "../slug"
import { InlineError } from "@/components/shared/inline-error"

/**
 * Kurum başvurusu (ADR-014). Kısa ad, kurum adından önerilir; kullanıcı elle değiştirince
 * öneri durur. Sunucu hataları ilgili alanın altına düşer.
 */
export function SignupForm() {
  const signup = useSignup()
  const { t } = useTranslation()
  const [slugTouched, setSlugTouched] = useState(false)
  const form = useForm<Values>({
    resolver: zodResolver(signupSchema),
    defaultValues: { company_name: "", slug: "" },
    mode: "onTouched",
  })
  const { errors } = form.formState

  const onSubmit = form.handleSubmit((values) =>
    signup.mutate(values, {
      onError: (error) => {
        if (error instanceof ApiError && error.code === "slug_taken") {
          form.setError("slug", { message: errorMessage(error) }, { shouldFocus: true })
          return
        }
        if (error instanceof ApiError && error.code === "validation_error") {
          for (const d of error.details) {
            if (d.field === "slug" || d.field === "company_name")
              form.setError(d.field, { message: k("Geçersiz değer.") })
          }
          return
        }
        form.setError("root", { message: errorMessage(error) })
      },
    })
  )

  const companyField = form.register("company_name", {
    onChange: (e) => {
      if (!slugTouched)
        form.setValue("slug", suggestSlug(e.target.value), { shouldValidate: form.formState.isSubmitted })
    },
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="company_name">{t("Kurum adı")}</Label>
        <Input
          id="company_name"
          autoComplete="organization"
          aria-invalid={!!errors.company_name}
          aria-describedby={errors.company_name ? "company_name-hata" : undefined}
          {...companyField}
        />
        {errors.company_name && (
          <p id="company_name-hata" className="text-xs text-destructive">
            {t(errors.company_name.message ?? "")}
          </p>
        )}
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="slug">{t("Kısa ad")}</Label>
        <Input
          id="slug"
          autoComplete="off"
          spellCheck={false}
          translate="no"
          className="font-mono"
          aria-invalid={!!errors.slug}
          aria-describedby={errors.slug ? "slug-yardim slug-hata" : "slug-yardim"}
          {...form.register("slug", { onChange: () => setSlugTouched(true) })}
        />
        <p id="slug-help" className="text-xs text-muted-foreground">
          {t("Kurumunu sistemde tanımlar; sonradan değiştirilemez. Küçük harf, rakam ve tire.")}
        </p>
        {errors.slug && (
          <p id="slug-error" className="text-xs text-destructive">
            {t(errors.slug.message ?? "")}
          </p>
        )}
      </div>

      {errors.root && <InlineError className="text-destructive">{errors.root.message}</InlineError>}

      <div>
        <Button type="submit" disabled={signup.isPending}>
          {signup.isPending ? t("Gönderiliyor…") : t("Başvuruyu gönder")}
        </Button>
      </div>
    </form>
  )
}
