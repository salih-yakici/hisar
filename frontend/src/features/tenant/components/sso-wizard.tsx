import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Stepper } from "@/components/shared/stepper"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { ssoStatus } from "@/lib/sso"
import { useSso } from "../hooks/use-tenant"
import type { Sso } from "../types"
import { ConnectionForm } from "./sso-wizard/connection-form"
import { DomainStep, SubmitStep } from "@/features/tenant/components/sso-wizard/steps-parts"
import { ConfigSummary, EnableToggle } from "@/features/tenant/components/sso-wizard/summary-parts"

const STEPS = [
  { id: "saglayici", label: k("Sağlayıcı") },
  { id: "baglanti", label: k("Bağlantı") },
  { id: "alan", label: k("Alan adı") },
  { id: "gonder", label: k("Onaya gönder") },
]
/** Tamamlanan en ileri adım: kayıt yoksa hiçbiri, kayıt varsa alan adı adımı, alan doğrulanmışsa gönderme. */
function reachedOf(sso: Sso): number {
  if (!sso.config) return 0
  return sso.config.domain_verified ? 3 : 2
}
/**
 * Kurumsal giriş (ADR-034): kurum sahibi kendi kimlik sağlayıcısını (Entra ID, AD FS, Google, Okta) bağlar.
 * Sihirbaz → DNS ile alan kanıtı → operatör onayı. Yönetici görür ve grup eşler; üye bu ekrana gelmez.
 */
export function SsoWizard({ isOwner }: { isOwner: boolean }) {
  const { t } = useTranslation()
  const sso = useSso()
  const [editing, setEditing] = useState(false)
  if (sso.isPending) return <LoadingSkeleton rows={6} />
  if (sso.isError) return <ErrorState error={sso.error} onRetry={() => void sso.refetch()} />
  const data = sso.data
  const status = ssoStatus(data.status)
  const live = ["live", "live_pending", "live_draft", "disabled"].includes(data.status)
  const showWizard = isOwner && (!live || editing) && data.status !== "submitted" && data.status !== "live_pending"
  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-col gap-1">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold">{t("Durum")}</h2>
              <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
            </div>
            <p className="text-label text-muted-foreground">
              {t(
                "Çalışanların kurumunun hesabıyla giriş yapar; ilk girişte kuruma üye olarak eklenir. Zorunlu değil — davet ve parolayla giriş sürer."
              )}
            </p>
          </div>
          {isOwner && live && !editing && data.status !== "live_pending" && (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
                {t("Bağlantıyı değiştir")}
              </Button>
              <EnableToggle enabled={data.status !== "disabled"} />
            </div>
          )}
        </div>
        {data.config?.review_note && ["rejected", "draft", "live_draft"].includes(data.status) && (
          <p role="status" className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-label">
            {t("Operatör notu: {{note}}", { note: data.config.review_note })}
          </p>
        )}
        {(data.status === "submitted" || data.status === "live_pending") && data.config?.submitted_at && (
          <p className="text-label text-muted-foreground">
            {t("{{who}} {{when}} tarihinde onaya gönderdi. Operatör inceleyince bu sayfada sonucu görürsün.", {
              who: data.config.submitted_by ?? "—",
              when: formatDateTime(data.config.submitted_at),
            })}
          </p>
        )}
        {data.config && !showWizard && <ConfigSummary sso={data} />}
      </section>
      {!isOwner && !data.config && (
        <EmptyState description={t("Kurumsal girişi kurum sahibi kurar. Kurmak için kurum sahibine başvur.")} />
      )}
      {showWizard && <Wizard sso={data} onDone={() => setEditing(false)} />}
      {data.config && (
        <p className="text-label text-muted-foreground">
          {t("Sağlayıcının gruplarını Fabreon gruplarına grup başına eşlersin:")}{" "}
          <Link to="/settings" search={{ section: "groups" }} hash="tenant-groups" className="underline">
            {t("Ayarlar › Gruplar")}
          </Link>
        </p>
      )}
    </div>
  )
}
function Wizard({ sso, onDone }: { sso: Sso; onDone: () => void }) {
  const { t } = useTranslation()
  const reached = reachedOf(sso)
  const [step, setStep] = useState(sso.config ? reached : 0)
  return (
    <section aria-labelledby="sso-wizard" className="flex flex-col gap-5 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="sso-wizard" className="sr-only">
        {t("Kurulum")}
      </h2>
      <Stepper
        steps={STEPS.map((s) => ({ ...s, label: t(s.label) }))}
        current={step}
        // Gönderme adımı yalnızca "Devam" ile açılır: Stepper ulaşılabilir adımı tamamlanmış gösterir
        reached={Math.max(Math.min(reached, 2), step)}
        onSelect={setStep}
      />
      {step <= 1 ? (
        <ConnectionForm sso={sso} step={step} onStep={setStep} />
      ) : step === 2 ? (
        <DomainStep sso={sso} onNext={() => setStep(3)} />
      ) : (
        <SubmitStep sso={sso} onDone={onDone} />
      )}
    </section>
  )
}
