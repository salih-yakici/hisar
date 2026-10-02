import { useEffect } from "react"

import { Button } from "@/components/ui/button"
import { loginUrl } from "@/lib/auth-urls"

/** Kiracısı olmayan durumların metinleri — ne olduğunu ve ne yapılacağını söyler. */

export function PendingNotice({ slug }: { slug: string | null }) {
  return (
    <section aria-labelledby="bekleme-baslik" className="flex flex-col gap-3">
      <h1 id="bekleme-baslik" className="text-2xl font-medium">
        Başvurun inceleniyor
      </h1>
      <p className="text-muted-foreground">
        {slug && (
          <>
            <span className="font-mono" translate="no">
              {slug}
            </span>{" "}
            için başvurunu aldık.{" "}
          </>
        )}
        Onaylandığında e-posta alacaksın; genellikle bir iş günü içinde sonuçlanır.
      </p>
    </section>
  )
}

export function RejectedNotice() {
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">Başvurun onaylanmadı</h1>
      <p className="text-muted-foreground">
        Şu an bu başvuruyu kabul edemiyoruz. Bilgileri düzeltip yeniden başvurabilir ya da{" "}
        <a className="text-primary underline-offset-4 hover:underline" href="mailto:destek@hisar.local">
          bizimle iletişime geçebilirsin
        </a>
        .
      </p>
    </section>
  )
}

export function SuspendedNotice({ tenantName }: { tenantName: string }) {
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">Kurum hesabı askıda</h1>
      <p className="text-muted-foreground">
        {tenantName} hesabı şu an etkin değil; API anahtarları çalışmıyor. Ayrıntı için kurum yöneticine ya da{" "}
        <a className="text-primary underline-offset-4 hover:underline" href="mailto:destek@hisar.local">
          desteğe
        </a>{" "}
        yaz.
      </p>
    </section>
  )
}

export function VerifyEmailNotice({ email }: { email: string }) {
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">E-postanı doğrula</h1>
      <p className="text-muted-foreground">
        <span translate="no">{email}</span> adresine bir doğrulama bağlantısı gönderdik. Bağlantıya tıkladıktan sonra
        yeniden giriş yap.
      </p>
      <div>
        <Button variant="outline" asChild>
          <a href={loginUrl("/")}>Yeniden giriş yap</a>
        </Button>
      </div>
    </section>
  )
}

/** Onaylanan başvuru: yeni token organizasyonu taşısın diye sessiz yeniden giriş (docs/03). */
export function ReloginNotice() {
  useEffect(() => {
    const t = window.setTimeout(() => window.location.assign(loginUrl("/")), 800)
    return () => window.clearTimeout(t)
  }, [])
  return (
    <section role="status" className="flex flex-col gap-3">
      <h1 className="text-2xl font-medium">Başvurun onaylandı</h1>
      <p className="text-muted-foreground">Kurum hesabın hazır, seni panele yönlendiriyoruz…</p>
      <div>
        <Button asChild>
          <a href={loginUrl("/")}>Panele git</a>
        </Button>
      </div>
    </section>
  )
}
