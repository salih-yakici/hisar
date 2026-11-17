import { useEffect } from "react"
import { Trans, useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { loginUrl } from "@/lib/auth-urls"

/** Kiracısı olmayan durumların metinleri — ne olduğunu ve ne yapılacağını söyler. */

export function PendingNotice({ slug }: { slug: string | null }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="pending-title" className="flex flex-col gap-3">
      <h1 id="pending-title" className="text-2xl font-medium">
        {t("Başvurun inceleniyor")}
      </h1>
      <p className="text-muted-foreground">
        {slug && (
          <>
            <Trans
              i18nKey="<slug>{{slug}}</slug> için başvurunu aldık."
              values={{ slug }}
              components={{ slug: <span className="font-mono" translate="no" /> }}
            />{" "}
          </>
        )}
        {t("Onaylandığında e-posta alacaksın; genellikle bir iş günü içinde sonuçlanır.")}
      </p>
    </section>
  )
}

export function RejectedNotice() {
  const { t } = useTranslation()
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">{t("Başvurun onaylanmadı")}</h1>
      <p className="text-muted-foreground">
        <Trans
          i18nKey="Şu an bu başvuruyu kabul edemiyoruz. Bilgileri düzeltip yeniden başvurabilir ya da <mail>bizimle iletişime geçebilirsin</mail>."
          components={{
            mail: <a className="text-primary underline-offset-4 hover:underline" href="mailto:destek@hisar.local" />,
          }}
        />
      </p>
    </section>
  )
}

export function SuspendedNotice({ tenantName }: { tenantName: string }) {
  const { t } = useTranslation()
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">{t("Kurum hesabı askıda")}</h1>
      <p className="text-muted-foreground">
        <Trans
          i18nKey="{{name}} hesabı şu an etkin değil; API anahtarları çalışmıyor. Ayrıntı için kurum yöneticine ya da <mail>desteğe</mail> yaz."
          values={{ name: tenantName }}
          components={{
            mail: <a className="text-primary underline-offset-4 hover:underline" href="mailto:destek@hisar.local" />,
          }}
        />
      </p>
    </section>
  )
}

export function VerifyEmailNotice({ email }: { email: string }) {
  const { t } = useTranslation()
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">{t("E-postanı doğrula")}</h1>
      <p className="text-muted-foreground">
        <Trans
          i18nKey="<email>{{email}}</email> adresine bir doğrulama bağlantısı gönderdik. Bağlantıya tıkladıktan sonra yeniden giriş yap."
          values={{ email }}
          components={{ email: <span translate="no" /> }}
        />
      </p>
      <div>
        <Button variant="outline" asChild>
          <a href={loginUrl("/")}>{t("Yeniden giriş yap")}</a>
        </Button>
      </div>
    </section>
  )
}

/** Onaylanan başvuru: hesap kurumun realm'ine taşındı; e-postayla kurum realm'ine sessiz yeniden giriş (YT1). */
export function ReloginNotice({ email }: { email: string }) {
  const { t } = useTranslation()
  useEffect(() => {
    const timer = window.setTimeout(() => window.location.assign(loginUrl("/", false, email)), 800)
    return () => window.clearTimeout(timer)
  }, [email])
  return (
    <section role="status" className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">{t("Başvurun onaylandı")}</h1>
      <p className="text-muted-foreground">{t("Kurum hesabın hazır, seni panele yönlendiriyoruz…")}</p>
      <div>
        <Button asChild>
          <a href={loginUrl("/", false, email)}>{t("Panele git")}</a>
        </Button>
      </div>
    </section>
  )
}
