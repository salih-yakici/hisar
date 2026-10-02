import { resolveEntry } from "../entry"
import { useMeWhileWaiting } from "../hooks/use-me"
import { PendingNotice, ReloginNotice, RejectedNotice, SuspendedNotice, VerifyEmailNotice } from "./entry-notices"
import { SignupForm } from "./signup-form"

/** /baslangic: kiracıya bağlı olmayan her durumun tek ekranı (docs/10 › Kayıt ve başvuru). */
export function EntryPage() {
  const me = useMeWhileWaiting()
  const entry = resolveEntry(me)
  switch (entry.kind) {
    case "verify_email":
      return <VerifyEmailNotice email={me.email} />
    case "pending":
      return <PendingNotice slug={me.signup?.slug ?? me.tenant?.slug ?? null} />
    case "relogin":
      return <ReloginNotice />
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
            <h1 className="text-2xl font-medium">Kurumunu kaydet</h1>
            <p className="text-muted-foreground">
              Başvurunu inceleyip onayladığımızda kurum hesabın açılır ve API anahtarı oluşturabilirsin.
            </p>
          </section>
          <SignupForm />
        </>
      )
    case "app":
      return null // rota zaten panele yönlendirir
  }
}
