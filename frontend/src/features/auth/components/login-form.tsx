import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { ArrowRightIcon } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { loginUrl } from "@/lib/auth-urls"
import { loginEmailSchema, type LoginEmailForm } from "../schemas"

const LAST_EMAIL = "hisar.login-email"

function readLastEmail(): string {
  try {
    return localStorage.getItem(LAST_EMAIL) ?? ""
  } catch {
    return ""
  }
}

/** Giriş e-posta adımı (YT1, ADR-092): kurum e-postadan bulunur, giriş kurumun kendi Keycloak realm'inde sürer.
 * Kayıtlı değilse sunucu başvuru realm'ine gönderir. Son e-posta bu tarayıcıda hatırlanır (kolaylık). */
export function LoginForm({ next }: { next: string }) {
  const { t } = useTranslation()
  const [leaving, setLeaving] = useState(false)
  const form = useForm<LoginEmailForm>({
    resolver: zodResolver(loginEmailSchema),
    defaultValues: { email: readLastEmail() },
    mode: "onSubmit",
  })
  const { errors } = form.formState

  const onSubmit = form.handleSubmit(({ email }) => {
    try {
      localStorage.setItem(LAST_EMAIL, email)
    } catch {
      // tarayıcı depolaması kapalı: hatırlanmaz
    }
    setLeaving(true)
    window.location.assign(loginUrl(next, false, email))
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="login-email">{t("İş e-postan")}</Label>
        <Input
          id="login-email"
          type="email"
          inputMode="email"
          autoComplete="username"
          spellCheck={false}
          autoFocus
          placeholder="ad@kurum.com.tr"
          aria-invalid={!!errors.email}
          aria-describedby={errors.email ? "login-email-hata" : "login-email-not"}
          {...form.register("email")}
        />
        {errors.email ? (
          <p id="login-email-hata" className="text-xs text-destructive">
            {t(errors.email.message ?? "")}
          </p>
        ) : (
          <p id="login-email-not" className="text-xs text-muted-foreground">
            {t("Kurumunu e-postandan buluruz; parolayı kurumunun giriş sayfasında girersin.")}
          </p>
        )}
      </div>
      <Button type="submit" size="lg" disabled={leaving}>
        {t("Devam et")}
        <ArrowRightIcon aria-hidden />
      </Button>
    </form>
  )
}
