/** Araç ekleme paneli (ARC; ADR-021, ADR-051): tür seçimi → hazır sistem listesi / kendi MCP sunucusu / REST API. */
import { useState } from "react"
import { ArrowLeftIcon, BracesIcon, ChevronRightIcon, LayoutGridIcon, LockIcon, ServerIcon } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SidePanel } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { ApiConnectForm } from "@/features/mcp/components/api-connect-form"
import { DiscardDialog } from "@/features/mcp/components/discard-dialog"
import { VendorMark } from "@/features/mcp/components/mcp-panel/catalog-parts"
import { ConnectForm } from "@/features/mcp/components/mcp-panel/connect-form"
import { OWN_SERVER } from "@/features/mcp/connection-status"
import { useDiscardGuard } from "@/features/mcp/hooks/use-discard-guard"
import { useMcpCatalog, useMcpConnections } from "@/features/mcp/hooks/use-mcp"
import type { McpCard, McpConnection } from "@/features/mcp/types"
import { compareText } from "@/lib/format"

export type AddStep = "type" | "catalog" | "api" | { card: McpCard | "ozel" }

const CHOICE =
  "flex w-full items-center gap-3 rounded-xl border bg-card p-4 text-left transition-[border-color,background-color] duration-150 outline-none hover:border-primary/50 hover:bg-primary/5 focus-visible:ring-3 focus-visible:ring-ring/50"

/** `initial`: açılış adımı (Hazır sistemler sekmesinden doğrudan bir kartın formu). Panel kapanınca bileşen kaldırılır. */
export function AddPanel({
  initial = "type",
  onClose,
  onDone,
}: {
  initial?: AddStep
  onClose: () => void
  /** `connection`: ayrıntısı açılacak REST API (uçları orada eklenir) */
  onDone: (connection?: McpConnection) => void
}) {
  const [step, setStep] = useState<AddStep>(initial)
  const guard = useDiscardGuard()
  const catalog = useMcpCatalog()
  // Katalogdaki "kendi MCP sunucusu" kartı varsa onun formu; yoksa özel adres formu
  const own = catalog.data?.find((c) => c.slug === OWN_SERVER && c.connectable) ?? "ozel"
  const fromCatalog = typeof step === "object" && step.card !== "ozel" && step.card.slug !== OWN_SERVER
  return (
    <SidePanel open wide={step === "api"} onOpenChange={(o) => !o && guard.leave(onClose)}>
      {step !== "type" && (
        <BackButton
          toCatalog={fromCatalog}
          onBack={() => guard.leave(() => setStep(fromCatalog ? "catalog" : "type"))}
        />
      )}
      {step === "type" ? (
        <TypeStep onStep={setStep} own={own} />
      ) : step === "catalog" ? (
        <CatalogStep onPick={(card) => setStep({ card })} />
      ) : step === "api" ? (
        <ApiConnectForm onDone={onDone} onDirty={guard.onDirty} />
      ) : (
        <ConnectForm
          key={step.card === "ozel" ? "ozel" : step.card.slug}
          target={step.card}
          onDone={() => onDone()}
          onDirty={guard.onDirty}
        />
      )}
      <DiscardDialog guard={guard} />
    </SidePanel>
  )
}

function BackButton({ toCatalog, onBack }: { toCatalog: boolean; onBack: () => void }) {
  const { t } = useTranslation()
  return (
    <button
      type="button"
      onClick={onBack}
      className="inline-flex min-h-6 w-fit items-center gap-1 rounded-md text-label text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 max-md:min-h-11"
    >
      <ArrowLeftIcon aria-hidden className="size-3.5" /> {toCatalog ? t("Hazır sistemler") : t("Araç ekle")}
    </button>
  )
}

function TypeStep({ onStep, own }: { onStep: (step: AddStep) => void; own: McpCard | "ozel" }) {
  const { t } = useTranslation()
  return (
    <>
      <DialogHeader>
        <DialogTitle>{t("Araç ekle")}</DialogTitle>
        <DialogDescription>{t("Bağladığın araç kurumun ortak listesine eklenir.")}</DialogDescription>
      </DialogHeader>
      <ul className="flex flex-col gap-2" aria-label={t("Araç türü")}>
        <TypeChoice
          icon={LayoutGridIcon}
          title={t("Hazır sistem")}
          body={t("Jira, Confluence, GitLab gibi. Adresi hazır; yalnızca hesabını bağlarsın.")}
          onClick={() => onStep("catalog")}
        />
        <TypeChoice
          icon={ServerIcon}
          title={t("MCP sunucusu")}
          body={t("Kendi MCP sunucun varsa. İşlemleri sunucudan okunur.")}
          onClick={() => onStep({ card: own })}
        />
        <TypeChoice
          icon={BracesIcon}
          title={t("REST API")}
          body={t("MCP sunucun yoksa. Uçları formda ya da OpenAPI ile tanımlarsın.")}
          onClick={() => onStep("api")}
        />
      </ul>
      <p className="flex items-start gap-2 text-label text-muted-foreground">
        <LockIcon aria-hidden className="mt-0.5 size-4 shrink-0" />
        <span>
          <Trans
            i18nKey="Riskli bağlantılar platform operatörünce onaylanır; hepsi yalnızca dışarıdaki genel adreslere, çıkış vekili üzerinden bağlanır. Asistanlar senin açtığın <b>okuma</b> araçlarını kullanır; <b>yazma</b> araçlarını ayrıca açarsan her işlemden önce sohbette kullanıcının onayını alır."
            components={{ b: <strong className="font-medium text-foreground" /> }}
          />
        </span>
      </p>
    </>
  )
}

function TypeChoice({
  icon: Icon,
  title,
  body,
  onClick,
}: {
  icon: LucideIcon
  title: string
  body: string
  onClick: () => void
}) {
  return (
    <li>
      <button type="button" onClick={onClick} className={CHOICE}>
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon aria-hidden className="size-5" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="font-medium">{title}</span>
          <span className="text-label text-muted-foreground">{body}</span>
        </span>
        <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
      </button>
    </li>
  )
}

/** Bağlanabilir sistemler; bağlı olan da seçilebilir (ikinci bağlantı). Arama ve süzgeç Hazır sistemler sekmesinde. */
function CatalogStep({ onPick }: { onPick: (card: McpCard) => void }) {
  const { t } = useTranslation()
  const catalog = useMcpCatalog()
  const connections = useMcpConnections()
  const own = (card: McpCard) => (connections.data ?? []).filter((c) => c.catalog_slug === card.slug)
  return (
    <>
      <DialogHeader>
        <DialogTitle>{t("Hazır sistem seç")}</DialogTitle>
        <DialogDescription>{t("Seçince yalnızca hesap bilgisi istenir.")}</DialogDescription>
      </DialogHeader>
      {catalog.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : catalog.isError ? (
        <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} />
      ) : (
        <ul className="flex flex-col gap-2" aria-label={t("Hazır sistemler")}>
          {catalog.data
            .filter((c) => c.connectable && c.slug !== OWN_SERVER)
            .sort((a, b) => compareText(a.name, b.name))
            .map((card) => (
              <li key={card.slug}>
                <button type="button" onClick={() => onPick(card)} className={CHOICE}>
                  <VendorMark card={card} />
                  <span className="min-w-0 flex-1 truncate font-medium">{card.name}</span>
                  {own(card).some((c) => c.status === "approved") ? (
                    <StatusBadge tone="success">{t("Bağlı")}</StatusBadge>
                  ) : (
                    own(card).some((c) => c.status === "pending") && (
                      <StatusBadge tone="warning">{t("Onay bekliyor")}</StatusBadge>
                    )
                  )}
                  {card.hosting === "cloud" && <StatusBadge tone="warning">{t("Bulut")}</StatusBadge>}
                  <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                </button>
              </li>
            ))}
        </ul>
      )}
    </>
  )
}
