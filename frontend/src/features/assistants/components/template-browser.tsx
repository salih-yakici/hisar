import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { AssistantArt } from "@/components/shared/assistant-art"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Browse, BrowseCard, optionsOf, type BrowseOption } from "@/components/shared/browse/browse"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { compareText } from "@/lib/format"
import { matches } from "@/lib/text-search"
import type { McpCard } from "@/lib/mcp-connections/types"
import { useCatalog, useMcpCards } from "../hooks/use-assistants"
import { isNewTemplate } from "../templates"
import type { Template } from "../types"
import { asString, useSessionState } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import { TemplatePreview } from "./template-preview"

const ALL = ""

/**
 * Şablon tarayıcısı (katalog ve sihirbaz): ortak göz atma düzeni (components/shared/browse) — arama, kategori ve
 * "göster" süzgeci, sıralama, kart ızgarası (görsel, rozetler, ihtiyaç çipleri), tıklayınca sağdan önizleme ve
 * çağıranın eylemleri. Süzgeç sekmede kalır (katalog ve sihirbaz aynı tarayıcı).
 */
export function TemplateBrowser({
  actions,
  emptyAction,
}: {
  actions: (template: Template) => ReactNode
  emptyAction?: ReactNode
}) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const cards = useMcpCards()
  const [query, setQuery] = useSessionState(STORAGE_KEYS.catalogSearch, "", asString)
  const [category, setCategory] = useSessionState(STORAGE_KEYS.catalogCategory, ALL, asString)
  const [show, setShow] = useSessionState(STORAGE_KEYS.catalogShow, ALL, asString)
  const [sort, setSort] = useSessionState(STORAGE_KEYS.catalogSort, "name", asString)
  const [open, setOpen] = useState<Template | null>(null)

  if (catalog.isPending) return <LoadingSkeleton rows={5} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} />
  if (catalog.data.length === 0) return <EmptyState description={t("Katalogda henüz şablon yok.")} />

  const needs = (tpl: Template) => templateNeeds(tpl, cards.data ?? [], t)
  const shown = catalog.data
    .filter((x) => !category || x.category === category)
    .filter(
      (x) =>
        !show ||
        (show === "verified" && x.verified) ||
        (show === "new" && isNewTemplate(x)) ||
        (show === "standalone" && needs(x).systems.length === 0)
    )
    .filter((x) => matches(query, x.name, x.description, x.category, ...x.document_types))
    .sort((a, b) =>
      sort === "new"
        ? Date.parse(b.published_at ?? "0") - Date.parse(a.published_at ?? "0") || compareText(a.name, b.name)
        : compareText(a.name, b.name)
    )
  const showOptions: BrowseOption[] = [
    { value: ALL, label: t("Tümü") },
    { value: "verified", label: t("Doğrulanmış") },
    { value: "new", label: t("Yeni") },
    { value: "standalone", label: t("Bağlantı gerekmeyen") },
  ]

  return (
    <>
      <Browse
        label={t("Şablonlar")}
        items={shown}
        keyOf={(x) => x.slug}
        search={{
          value: query,
          onChange: setQuery,
          label: t("Şablonlarda ara"),
          placeholder: t("Şablonlarda ara (ör. izin, sözleşme)"),
        }}
        filters={[
          {
            id: "category",
            label: t("Kategori"),
            options: optionsOf(
              catalog.data.map((x) => x.category),
              t("Tümü")
            ),
            value: category,
            onChange: setCategory,
          },
          { id: "show", label: t("Göster"), options: showOptions, value: show, onChange: setShow },
        ]}
        sort={{
          value: sort,
          onChange: setSort,
          options: [
            { value: "name", label: t("Ada göre") },
            { value: "new", label: t("Yeniye göre") },
          ],
        }}
        empty={t("Bu aramayla eşleşen şablon yok. Süzgeci temizle ya da aramayı değiştir.")}
        onClear={() => {
          setQuery("")
          setCategory(ALL)
          setShow(ALL)
        }}
        renderCard={(tpl) => <TemplateCard template={tpl} needs={needs(tpl).chips} onOpen={() => setOpen(tpl)} />}
      />
      {shown.length === 0 && emptyAction}
      <SidePanel
        plain
        open={open !== null}
        onOpenChange={(o) => !o && setOpen(null)}
        className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
      >
        <SidePanelHeader className="sr-only">
          <SidePanelTitle>{open?.name}</SidePanelTitle>
          <SidePanelDescription>{open?.description}</SidePanelDescription>
        </SidePanelHeader>
        {open && (
          <div className="p-4 pt-10">
            <TemplatePreview template={open} actions={actions(open)} />
          </div>
        )}
      </SidePanel>
    </>
  )
}

/** Şablonun istediği bağlı sistemler (skill × MCP kartı, satıcıya göre tekil), internet ve kod: kart çipleri. */
function templateNeeds(
  tpl: Template,
  cards: McpCard[],
  t: (key: string) => string
): { systems: string[]; chips: string[] } {
  const skills = new Set(tpl.definition.skills ?? [])
  const systems = [...new Set(cards.filter((c) => c.skills?.some((s) => skills.has(s))).map((c) => c.vendor || c.name))]
  const chips = [...systems]
  if (tpl.definition.browser) chips.push(t("İnternet"))
  if (tpl.definition.code_exec) chips.push(t("Kod"))
  return { systems, chips }
}

function TemplateCard({ template: tpl, needs, onOpen }: { template: Template; needs: string[]; onOpen: () => void }) {
  const { t } = useTranslation()
  return (
    <BrowseCard onOpen={onOpen} className="p-0">
      <span className="h-20 w-full shrink-0 overflow-hidden">
        <AssistantArt seed={`template-${tpl.slug}`} />
      </span>
      <span className="flex flex-1 flex-col gap-2 px-4 pb-4">
        <span className="flex flex-wrap items-center gap-1.5">
          <span className="min-w-0 flex-1 truncate font-medium">{tpl.name}</span>
          {tpl.verified && <StatusBadge tone="success">{t("Doğrulanmış")}</StatusBadge>}
          {isNewTemplate(tpl) && <StatusBadge tone="success">{t("Yeni")}</StatusBadge>}
        </span>
        <span className="line-clamp-2 text-label text-muted-foreground">{tpl.description}</span>
        <span className="mt-auto flex flex-wrap items-center gap-1.5 pt-1 text-xs text-muted-foreground">
          <StatusBadge tone="neutral">{tpl.category}</StatusBadge>
          {needs.map((n) => (
            <span key={n} className="rounded-full border px-2 py-px">
              {n}
            </span>
          ))}
        </span>
      </span>
    </BrowseCard>
  )
}
