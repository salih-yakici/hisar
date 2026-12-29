import { useRef } from "react"
import { ImageIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatBytes } from "@/lib/format"
import { useTenant } from "../hooks/use-tenant"
import { LOGO_ACCEPT, useTenantLogo } from "../hooks/use-tenant-logo"

/** Kurum logosu (IKK, Ayarlar › Kurum): seçilince hemen yüklenir. Yalnız `platform.settings.manage` iznine gösterilir. */
export function TenantLogoSettings() {
  const { t } = useTranslation()
  const tenant = useTenant()
  const logo = useTenantLogo()
  const input = useRef<HTMLInputElement>(null)
  const choose = useRef<HTMLButtonElement>(null)
  if (tenant.isPending) return <LoadingSkeleton rows={2} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />
  return (
    <section aria-labelledby="tenant-logo-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div className="flex items-center gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <ImageIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 id="tenant-logo-title" className="text-base font-semibold">
            {t("Kurum logosu")}
          </h2>
          <p className="text-sm text-muted-foreground">{t("Menünün üstünde, kurum adının yanında görünür.")}</p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-5">
        <div className="flex h-22 w-44 shrink-0 items-center justify-center rounded-lg border bg-background p-3">
          {logo.url ? (
            <img src={logo.url} alt={t("Kurum logosu")} className="max-h-full max-w-full object-contain" />
          ) : (
            <span className="text-label text-muted-foreground">{t("Logo yok")}</span>
          )}
        </div>
        <div className="flex min-w-0 flex-col gap-1.5">
          <div className="flex flex-wrap gap-2">
            <input
              ref={input}
              type="file"
              accept={LOGO_ACCEPT}
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(e) => {
                logo.upload(e.target.files?.[0], () => toast.success(t("Logo kaydedildi.")))
                e.target.value = ""
              }}
            />
            <Button
              ref={choose}
              type="button"
              variant="outline"
              disabled={logo.uploading}
              onClick={() => input.current?.click()}
            >
              {logo.uploading ? t("Logo yükleniyor…") : logo.url ? t("Logoyu değiştir") : t("Logo yükle")}
            </Button>
            {logo.url && (
              <Button
                type="button"
                variant="ghost"
                disabled={logo.pending}
                onClick={() =>
                  logo.remove(() => {
                    toast.success(t("Logo kaldırıldı."))
                    choose.current?.focus()
                  })
                }
              >
                {t("Kaldır")}
              </Button>
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            {t("PNG, JPEG ya da WebP, en fazla {{max}}. Yüklenince hemen görünür.", { max: formatBytes(logo.max) })}
          </p>
          <InlineError className="text-xs">{logo.error}</InlineError>
        </div>
      </div>
    </section>
  )
}
