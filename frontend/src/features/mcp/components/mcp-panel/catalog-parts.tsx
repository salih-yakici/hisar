/**
 * Hazır sistemler (MCP kataloğu, ADR-021): ortak göz atma düzeni (components/shared/browse) — arama, kategori /
 * barındırma / durum süzgeci, kart, sağdan önizleme; "Bağla" bağlantı formunu açar. Süzgeç sekmede kalır.
 */
import { useState } from "react"
import { BracesIcon, CheckCircle2Icon, ServerIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Browse, BrowseCard, optionsOf, type BrowseOption } from "@/components/shared/browse/browse"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { asString, useSessionState } from "@/lib/session-state"
import { matches } from "@/lib/text-search"
import { useMcpCatalog, useMcpConnections } from "@/features/mcp/hooks/use-mcp"
import type { McpCard, McpConnection } from "@/features/mcp/types"
import { OWN_SERVER } from "@/features/mcp/connection-status"
import { STORAGE_KEYS } from "@/lib/storage"

const ALL = ""

export function McpCatalog({
  onConnect,
  onOwn,
  onApi,
  onShowConnections,
}: {
  onConnect: (card: McpCard) => void
  onOwn: () => void
  onApi: () => void
  onShowConnections: () => void
}) {
  const { t } = useTranslation()
  const catalog = useMcpCatalog()
  const connections = useMcpConnections()
  const [query, setQuery] = useSessionState(STORAGE_KEYS.mcpSearch, "", asString)
  const [category, setCategory] = useSessionState(STORAGE_KEYS.mcpCategory, ALL, asString)
  const [hosting, setHosting] = useSessionState(STORAGE_KEYS.mcpHosting, ALL, asString)
  const [state, setState] = useSessionState(STORAGE_KEYS.mcpState, ALL, asString)
  const [open, setOpen] = useState<McpCard | null>(null)
  if (catalog.isPending) return <LoadingSkeleton rows={4} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} />

  const own = (card: McpCard) => (connections.data ?? []).filter((c) => c.catalog_slug === card.slug)
  const stateOf = (card: McpCard) => (!card.connectable ? "soon" : own(card).length ? "connected" : "available")
  const cards = catalog.data.filter((c) => c.slug !== OWN_SERVER)
  const shown = cards
    .filter((c) => !category || c.category === category)
    .filter((c) => !hosting || c.hosting === hosting)
    .filter((c) => !state || stateOf(c) === state)
    .filter((c) => matches(query, c.name, c.vendor, c.category, c.description))
    .sort((a, b) => Number(!a.connectable) - Number(!b.connectable) || a.name.localeCompare(b.name, "tr"))
  const hostings: BrowseOption[] = [
    { value: ALL, label: t("Tümü") },
    { value: "on-prem", label: t("Kurum içi") },
    { value: "cloud", label: t("Bulut") },
  ]
  const states: BrowseOption[] = [
    { value: ALL, label: t("Tümü") },
    { value: "connected", label: t("Bağlı") },
    { value: "available", label: t("Bağlanabilir") },
    { value: "soon", label: t("Yakında") },
  ]

  return (
    <>
      <Browse
        label={t("Hazır sistemler")}
        items={shown}
        keyOf={(c) => c.slug}
        lead={<OwnSystemCard onOwn={onOwn} onApi={onApi} />}
        search={{
          value: query,
          onChange: setQuery,
          label: t("Sistem ara"),
          placeholder: t("Sistem ara (ör. Jira, GitHub, Gmail)"),
        }}
        filters={[
          {
            id: "category",
            label: t("Kategori"),
            options: optionsOf(
              cards.map((c) => c.category),
              t("Tümü")
            ),
            value: category,
            onChange: setCategory,
          },
          { id: "hosting", label: t("Barındırma"), options: hostings, value: hosting, onChange: setHosting },
          { id: "state", label: t("Durum"), options: states, value: state, onChange: setState },
        ]}
        empty={t("Bu aramayla eşleşen hazır sistem yok. Kendi MCP sunucunla ya da REST API ile bağlayabilirsin.")}
        onClear={() => {
          setQuery("")
          setCategory(ALL)
          setHosting(ALL)
          setState(ALL)
        }}
        renderCard={(c) => <SystemCard card={c} connected={own(c)} onOpen={() => setOpen(c)} />}
      />
      <SystemPreview
        card={open}
        connected={open ? own(open) : []}
        onClose={() => setOpen(null)}
        onConnect={(card) => {
          setOpen(null)
          onConnect(card)
        }}
        onShowConnections={() => {
          setOpen(null)
          onShowConnections()
        }}
      />
    </>
  )
}

function HostingBadge({ card }: { card: McpCard }) {
  const { t } = useTranslation()
  if (!card.connectable) return <StatusBadge tone="neutral">{t("Yakında")}</StatusBadge>
  return (
    <StatusBadge tone={card.hosting === "cloud" ? "warning" : "success"}>
      {card.hosting === "cloud" ? t("Bulut") : t("Kurum içi")}
    </StatusBadge>
  )
}

function SystemCard({ card, connected, onOpen }: { card: McpCard; connected: McpConnection[]; onOpen: () => void }) {
  const { t } = useTranslation()
  return (
    <BrowseCard onOpen={onOpen} className={card.connectable ? undefined : "opacity-70"}>
      <span className="flex items-start gap-3">
        <VendorMark card={card} />
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate font-medium">{card.name}</span>
          <span className="truncate text-xs text-muted-foreground">
            {card.vendor} · {card.category}
          </span>
        </span>
        <HostingBadge card={card} />
      </span>
      <span className="line-clamp-2 text-label text-muted-foreground">{card.description}</span>
      <span className="mt-auto flex flex-wrap items-center gap-1.5 pt-1 text-xs">
        {connected.length > 0 && (
          <span className="flex items-center gap-1 text-success">
            <CheckCircle2Icon aria-hidden className="size-3.5" />
            {connected.some((c) => c.status === "approved") ? t("Bağlı") : t("Onay bekliyor")}
          </span>
        )}
        {card.data_leaves && (
          <span className="flex items-center gap-1 text-warning">
            <TriangleAlertIcon aria-hidden className="size-3.5" />
            {t("Veri dışarı çıkar")}
          </span>
        )}
      </span>
    </BrowseCard>
  )
}

/** Izgaranın başında: katalogda olmayan sistem için kendi MCP sunucun ya da REST API. */
function OwnSystemCard({ onOwn, onApi }: { onOwn: () => void; onApi: () => void }) {
  const { t } = useTranslation()
  return (
    <div className="flex w-full flex-col gap-2 rounded-xl border border-dashed border-primary/40 bg-primary/5 p-4">
      <span className="font-medium text-primary">{t("Sistemin listede yok mu?")}</span>
      <span className="text-label text-muted-foreground">
        {t("HTTPS üzerinden çalışan kendi MCP sunucunu ya da OpenAPI belgesi olan bir REST API'yi bağla.")}
      </span>
      <span className="mt-auto flex flex-wrap gap-2 pt-1">
        <Button size="sm" variant="outline" onClick={onOwn}>
          <ServerIcon aria-hidden /> {t("Kendi MCP sunucun")}
        </Button>
        <Button size="sm" variant="outline" onClick={onApi}>
          <BracesIcon aria-hidden /> {t("REST API")}
        </Button>
      </span>
    </div>
  )
}

function SystemPreview({
  card,
  connected,
  onClose,
  onConnect,
  onShowConnections,
}: {
  card: McpCard | null
  connected: McpConnection[]
  onClose: () => void
  onConnect: (card: McpCard) => void
  onShowConnections: () => void
}) {
  const { t } = useTranslation()
  const auth: Record<string, string> = {
    none: t("Kimlik doğrulama yok"),
    bearer: t("Belirteç (Bearer)"),
    api_key: t("API anahtarı"),
    basic: t("E-posta + API anahtarı"),
    oauth: t("Kişisel hesap (OAuth)"),
  }
  return (
    <SidePanel
      plain
      open={card !== null}
      onOpenChange={(o) => !o && onClose()}
      className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-lg"
    >
      {card && (
        <>
          <SidePanelHeader>
            <div className="flex items-center gap-3">
              <VendorMark card={card} />
              <div className="flex min-w-0 flex-col">
                <SidePanelTitle>{card.name}</SidePanelTitle>
                <span className="text-xs text-muted-foreground">
                  {card.vendor} · {card.category}
                </span>
              </div>
            </div>
            <SidePanelDescription>{card.description}</SidePanelDescription>
          </SidePanelHeader>
          <div className="flex flex-col gap-4 px-4 pb-6 text-label">
            <div className="flex flex-wrap items-center gap-1.5">
              <HostingBadge card={card} />
              <StatusBadge tone="neutral">{auth[card.auth] ?? card.auth}</StatusBadge>
            </div>
            {card.data_leaves ? (
              <p className="flex items-start gap-1.5 rounded-md bg-warning/10 px-3 py-2 text-warning">
                <TriangleAlertIcon aria-hidden className="mt-0.5 size-4 shrink-0" />
                {t("Veri dışarı çıkar: sorular ve araç sonuçları {{vendor}} hizmetine gider.", {
                  vendor: card.vendor,
                })}
              </p>
            ) : (
              <p className="text-muted-foreground">
                {t("Kurum içi: sunucu kendi veri merkezinde çalışır, veri binadan çıkmaz.")}
              </p>
            )}
            {card.context_required && card.context_label && (
              <p>
                <span className="text-muted-foreground">{t("Bağlanırken istenir")}: </span>
                {card.context_label}
              </p>
            )}
            {(card.skills?.length ?? 0) > 0 && (
              <p>
                <span className="text-muted-foreground">{t("Önerilen skill'ler")}: </span>
                {card.skills?.join(", ")}
              </p>
            )}
            {connected.length > 0 && (
              <p className="flex items-center gap-1.5 text-success">
                <CheckCircle2Icon aria-hidden className="size-4" />
                {t("Kurumunda {{count}} bağlantı var.", { count: connected.length })}
                <button
                  type="button"
                  onClick={onShowConnections}
                  className="text-primary underline-offset-2 hover:underline"
                >
                  {t("Listede göster")}
                </button>
              </p>
            )}
            <div className="flex flex-wrap gap-2">
              <Button disabled={!card.connectable} onClick={() => onConnect(card)}>
                {card.connectable ? (connected.length ? t("Bir bağlantı daha ekle") : t("Bağla")) : t("Yakında")}
              </Button>
            </div>
          </div>
        </>
      )}
    </SidePanel>
  )
}

/** Kart logosu (portalın kendi /mcp-logos klasöründen; CSP img-src 'self'). Logo yoksa sağlayıcının baş harfi.
 * Koyu logolar (GitHub, Notion) koyu temada kaybolmasın diye beyaz zemin. */
export function VendorMark({ card }: { card: { vendor: string; logo?: string | null } }) {
  if (!card.logo)
    return (
      <span
        aria-hidden
        className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-secondary font-semibold"
      >
        {card.vendor.slice(0, 1)}
      </span>
    )
  return (
    <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-logo-plate p-1.5 ring-1 ring-border">
      <img
        src={`/mcp-logos/${card.logo}`}
        alt=""
        width={24}
        height={24}
        className="size-6 object-contain"
        loading="lazy"
      />
    </span>
  )
}
