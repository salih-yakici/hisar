import { useTranslation } from "react-i18next"

import { resolveEntry } from "../entry"
import { useMeWhileWaiting } from "../hooks/use-me"
import {
  PendingNotice,
  ReloginNotice,
  RejectedNotice,
  SuspendedNotice,
  VerifyEmailNotice,
} from "@/features/auth/components/entry-notices-parts"
import { SignupForm } from "./signup-form"
import { AuthHeading } from "@/components/shared/auth-heading"

/** /onboarding: kiracıya bağlı olmayan her durumun tek ekranı (docs/10 › Kayıt ve başvuru). */
export function EntryPage() {
  const me = useMeWhileWaiting()
  const { t } = useTranslation()
  const entry = resolveEntry(me)
  switch (entry.kind) {
    case "verify_email":
      return <VerifyEmailNotice email={me.email} />
    case "pending":
      return <PendingNotice slug={me.signup?.slug ?? me.tenant?.slug ?? null} />
    case "relogin":
      return <ReloginNotice email={me.email} />
    case "suspended":
      return <SuspendedNotice tenantName={me.tenant?.name ?? ""} />
    case "rejected":
      return (
        <>
          <RejectedNotice />
          <SignupForm />
        </>
      )
    case "signup":
      return (
        <>
          <section className="flex flex-col gap-2">
            <AuthHeading>{t("Kurumunu kaydet")}</AuthHeading>
            <p className="text-muted-foreground">
              {t("Başvurunu inceleyip onayladığımızda kurum hesabın açılır ve API anahtarı oluşturabilirsin.")}
            </p>
          </section>
          <SignupForm />
        </>
      )
    case "app":
      return null // rota zaten panele yönlendirir
  }
}
