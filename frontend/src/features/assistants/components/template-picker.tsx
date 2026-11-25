import { useState, type ReactNode } from "react"
import { ArrowLeftIcon, ArrowRightIcon, LayoutTemplateIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantArt } from "@/components/shared/assistant-art"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Browse, BrowseCard, optionsOf, type BrowseOption } from "@/components/shared/browse/browse"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { compareText, formatDate } from "@/lib/format"
import { matches } from "@/lib/text-search"
import type { McpCard } from "@/lib/mcp-connections/types"
import { useCatalog, useMcpCards } from "../hooks/use-assistants"
import { TOOLS } from "../tools"
import type { Template } from "../types"
import { asString, useSessionState } from "@/lib/session-state"
import { DAY_MS } from "@/lib/query-timing"
import { STORAGE_KEYS } from "@/lib/storage"

/** Operatörün yayımladığı şablon (SK) ilk 14 gün "Yeni" rozetiyle görünür; yerleşik şablonda yayım zamanı yok. */
const NEW_DAYS = 14
export const isNewTemplate = (tpl: Pick<Template, "published_at">, now = Date.now()) =>
  !!tpl.published_at && now - Date.parse(tpl.published_at) < NEW_DAYS * DAY_MS

const toolLabel = (name: string) => TOOLS.find((x) => x.name === name)?.label ?? name
const ALL = ""

/** Yeni asistanın ilk ekranı: sıfırdan mı, şablondan mı. */
export function StartChooser({ onBlank, onTemplates }: { onBlank: () => void; onTemplates: () => void }) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const count = catalog.data?.length
  const options = [
    {
      key: "blank",
      icon: PlusIcon,
      title: t("Sıfırdan başla"),
      body: t("Boş bir asistan: bilgi tabanını, araçları, bağlı sistemleri ve talimatı adım adım sen seçersin."),
      onClick: onBlank,
    },
    {
      key: "template",
      icon: LayoutTemplateIcon,
      title: t("Şablondan başla"),
      body:
        count === undefined
          ? t("Hazır bir asistanla başla; talimatı, araçları ve örnek soruları gelir, sonra değiştirebilirsin.")
          : t(
              "{{count}} hazır şablondan birini seç; talimatı, araçları ve örnek soruları gelir, sonra değiştirebilirsin.",
              { count }
            ),
      onClick: onTemplates,
    },
  ]
  return (
    <section aria-labelledby="start-title" className="flex flex-col gap-4">
      <h2 id="start-title" className="text-base font-semibold">
        {t("Nasıl başlamak istersin?")}
      </h2>
      <div className="grid gap-4 sm:grid-cols-2">
        {options.map((o) => (
          <button
            key={o.key}
            type="button"
            onClick={o.onClick}
            className="group flex flex-col overflow-hidden rounded-xl border bg-card text-left shadow-xs transition-[border-color,box-shadow,transform] duration-200 ease-out outline-none hover:-translate-y-0.5 hover:border-primary/50 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50 motion-reduce:transform-none"
          >
            <span className="h-24">
              <AssistantArt seed={`start-${o.key}`} />
            </span>
            <span className="flex flex-col gap-2 p-5">
              <span className="flex items-center gap-2 text-card-title font-semibold">
                <span className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <o.icon aria-hidden className="size-4" />
                </span>
                {o.title}
                <ArrowRightIcon
                  aria-hidden
                  className="ml-auto size-4 text-muted-foreground transition-[color] duration-150 group-hover:text-primary"
                />
              </span>
              <span className="text-label text-muted-foreground">{o.body}</span>
            </span>
          </button>
        ))}
      </div>
    </section>
  )
}

/** Sihirbazın şablon adımı: geri bağlantısı, başlık ve "Bu şablonla devam et". */
export function TemplatePicker({
  onPick,
  onBack,
  onBlank,
}: {
  onPick: (slug: string) => void
  onBack: () => void
  onBlank: () => void
}) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="template-title" className="flex flex-col gap-4">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex w-fit items-center gap-1 rounded-md text-label text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Başlangıç seçimi")}
      </button>
      <div className="flex flex-col gap-1">
        <h2 id="template-title" className="text-base font-semibold">
          {t("Şablon seç")}
        </h2>
        <p className="text-label text-muted-foreground">
          {t("Şablon başlangıçtır: sonraki adımlarda koleksiyonunu bağlar, talimatı ve araçları değiştirirsin.")}
        </p>
      </div>
      <TemplateBrowser
        actions={(tpl) => (
          <Button className="self-start" onClick={() => onPick(tpl.slug)}>
            {t("Bu şablonla devam et")} <ArrowRightIcon aria-hidden />
          </Button>
        )}
        emptyAction={
          <Button size="sm" onClick={onBlank}>
            <PlusIcon aria-hidden /> {t("Sıfırdan başla")}
          </Button>
        }
      />
    </section>
  )
}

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

/** Katalog kartı önizlemesi; operatör konsolu da taslağı bununla gösterir (SK, rotadan). */
export function TemplatePreview({ template: tpl, actions }: { template: Template; actions?: ReactNode }) {
  const { t } = useTranslation()
  const tools = tpl.definition.tools.map((x) => t(toolLabel(x)))
  return (
    <article
      aria-label={t("{{name}} önizlemesi", { name: tpl.name })}
      className="flex flex-col overflow-hidden rounded-xl border bg-card shadow-xs"
    >
      <span className="h-20">
        <AssistantArt seed={`template-${tpl.slug}`} />
      </span>
      <div className="flex flex-col gap-4 p-5">
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-card-title font-semibold">{tpl.name}</h3>
            <StatusBadge tone={tpl.verified ? "success" : "neutral"}>
              {tpl.verified ? t("Doğrulanmış") : t("Önizleme")}
            </StatusBadge>
            {isNewTemplate(tpl) && <StatusBadge tone="success">{t("Yeni")}</StatusBadge>}
            <StatusBadge tone="neutral">{tpl.category}</StatusBadge>
          </div>
          <p className="text-sm text-muted-foreground">{tpl.description}</p>
        </div>
        <dl className="grid gap-3 text-label sm:grid-cols-[9rem_minmax(0,1fr)]">
          {tools.length > 0 && (
            <>
              <dt className="text-muted-foreground">{t("Araçlar")}</dt>
              <dd>{tools.join(", ")}</dd>
            </>
          )}
          {tpl.document_types.length > 0 && (
            <>
              <dt className="text-muted-foreground">{t("Uygun dokümanlar")}</dt>
              <dd>{tpl.document_types.join(", ")}</dd>
            </>
          )}
          {tpl.evaluation && (
            <>
              <dt className="text-muted-foreground">{t("Değerlendirme")}</dt>
              <dd>
                {t("{{passed}}/{{total}} senaryo · {{date}}", {
                  passed: tpl.evaluation.passed,
                  total: tpl.evaluation.total,
                  date: formatDate(tpl.evaluation.date),
                })}
              </dd>
            </>
          )}
        </dl>
        {tpl.example_questions.length > 0 && (
          <div className="flex flex-col gap-1.5">
            <span className="text-label text-muted-foreground">{t("Örnek sorular")}</span>
            <ul className="flex flex-col gap-1">
              {tpl.example_questions.slice(0, 4).map((q) => (
                <li key={q} className="rounded-md bg-secondary/60 px-2.5 py-1.5 text-label">
                  “{q}”
                </li>
              ))}
            </ul>
          </div>
        )}
        {actions}
      </div>
    </article>
  )
}
