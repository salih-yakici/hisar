import { useEffect } from "react"
import { createFileRoute, useLocation } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { GuardrailsPanel } from "@/features/guardrails/components/guardrails-panel"
import { SemanticGuardNote } from "@/features/guardrails/components/semantic-guard-note"
import { SandboxDomainsPanel } from "@/features/sandbox/components/sandbox-domains-panel"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/guardrails")({
  component: GuardrailsPage,
})

/** Koruma (ana menü): kişisel veri kuralları (KVKK) ve internet erişimi. Üye kuralları salt okunur görür; internet
 * erişimi yalnızca yönetici. Yetki backend'de. Eski Ayarlar › Güvenlik adresi buraya yönlenir. */
function GuardrailsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Koruma"))
  const me = useMe()
  const manager = can(me, "platform.guardrails.manage")
  const hash = useLocation({ select: (l) => l.hash })

  useEffect(() => {
    if (!hash) return
    const frame = requestAnimationFrame(() => {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
      document.getElementById(hash)?.scrollIntoView({ block: "start", behavior: reduce ? "auto" : "smooth" })
    })
    return () => cancelAnimationFrame(frame)
  }, [hash])

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Koruma")}
        description={t(
          "Kişisel veriler modele ulaşmadan maskelenir ya da istek engellenir (KVKK). Kurallar tüm asistanlarda ve API'de geçerli."
        )}
      />
      <section id="guard-rules" aria-label={t("Koruma kuralları")} className="flex scroll-mt-20 flex-col gap-4">
        {me.features?.semantic_guard && <SemanticGuardNote />}
        <GuardrailsPanel canManage={manager} />
      </section>
      {manager && <SandboxDomainsPanel />}
    </div>
  )
}
