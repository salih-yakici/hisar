import { useRef, useState, type ReactNode } from "react"
import { ArrowLeftIcon, ArrowRightIcon, CheckIcon, LayoutTemplateIcon, PlusIcon, SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { AssistantArt } from "@/components/shared/assistant-art"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { compareText, formatDate } from "@/lib/format"
import { useCatalog } from "../hooks/use-assistants"
import { TOOLS } from "../tools"
import type { Template } from "../types"
import { useSessionState } from "@/lib/session-state"

/** Operatörün yayımladığı şablon (SK) ilk 14 gün "Yeni" rozetiyle görünür; yerleşik şablonda yayım zamanı yok. */
const NEW_DAYS = 14
export const isNewTemplate = (tpl: Pick<Template, "published_at">, now = Date.now()) =>
  !!tpl.published_at && now - Date.parse(tpl.published_at) < NEW_DAYS * 86_400_000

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
              <span className="flex items-center gap-2 text-[15px] font-semibold">
                <span className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <o.icon aria-hidden className="size-4" />
                </span>
                {o.title}
                <ArrowRightIcon
                  aria-hidden
                  className="ml-auto size-4 text-muted-foreground transition-[color] duration-150 group-hover:text-primary"
                />
              </span>
              <span className="text-[13px] text-muted-foreground">{o.body}</span>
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
        className="inline-flex w-fit items-center gap-1 rounded-md text-[13px] text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Başlangıç seçimi")}
      </button>
      <div className="flex flex-col gap-1">
        <h2 id="template-title" className="text-base font-semibold">
          {t("Şablon seç")}
        </h2>
        <p className="text-[13px] text-muted-foreground">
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
 * Şablon tarayıcısı (çok şablon için; sihirbaz ve katalog): arama + kategori süzgeci, solda kompakt liste, sağda
 * seçilenin önizlemesi ve çağıranın eylemleri. Mobilde önizleme listenin altında; seçince oraya kaydırılır.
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
  const [query, setQuery] = useSessionState("katalog:ara", "")
  const [category, setCategory] = useState(ALL)
  const [selected, setSelected] = useState<string | null>(null)
  const previewRef = useRef<HTMLDivElement>(null)

  if (catalog.isPending) return <LoadingSkeleton rows={5} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} />
  if (catalog.data.length === 0) return <EmptyState description={t("Katalogda henüz şablon yok.")} />

  const categories = [...new Set(catalog.data.map((x) => x.category))].sort(compareText)
  const q = query.trim().toLocaleLowerCase("tr-TR")
  const shown = catalog.data
    .filter((x) => !category || x.category === category)
    .filter(
      (x) =>
        !q || [x.name, x.description, x.category, ...x.document_types].join(" ").toLocaleLowerCase("tr-TR").includes(q)
    )
    .sort((a, b) => compareText(a.name, b.name))
  const current = shown.find((x) => x.slug === selected) ?? shown[0] ?? null

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3">
        <div className="relative max-w-md">
          <SearchIcon
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            aria-label={t("Şablonlarda ara")}
            placeholder={t("Şablonlarda ara (ör. izin, sözleşme)")}
            className="pl-8"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        {categories.length > 1 && (
          <div role="radiogroup" aria-label={t("Kategori")} className="flex flex-wrap gap-2">
            {[ALL, ...categories].map((c) => (
              <button
                key={c || "all"}
                type="button"
                role="radio"
                aria-checked={category === c}
                onClick={() => setCategory(c)}
                className={cn(
                  "h-8 rounded-full border px-3 text-[13px] transition-[background-color,border-color,color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  category === c
                    ? "border-primary bg-primary/10 font-medium text-primary"
                    : "bg-card text-muted-foreground hover:text-foreground"
                )}
              >
                {c ? c : t("Tümü")}
              </button>
            ))}
          </div>
        )}
      </div>
      {shown.length === 0 ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed bg-card p-5 text-sm text-muted-foreground">
          <p>{t("Bu aramayla eşleşen şablon yok. Süzgeci temizle ya da aramayı değiştir.")}</p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setQuery("")
                setCategory(ALL)
              }}
            >
              {t("Süzgeci temizle")}
            </Button>
            {emptyAction}
          </div>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
          <ul
            aria-label={t("Şablonlar")}
            className="flex max-h-[60svh] flex-col divide-y self-start overflow-y-auto rounded-xl border bg-card shadow-xs lg:w-full"
          >
            {shown.map((tpl) => {
              const active = current?.slug === tpl.slug
              return (
                <li key={tpl.slug}>
                  <button
                    type="button"
                    aria-pressed={active}
                    onClick={() => {
                      setSelected(tpl.slug)
                      if (window.matchMedia("(max-width: 1023px)").matches) {
                        previewRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })
                      }
                    }}
                    className={cn(
                      "flex w-full items-start gap-3 p-3 text-left transition-[background-color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset",
                      active ? "bg-primary/5" : "hover:bg-accent/50"
                    )}
                  >
                    <span className="h-9 w-12 shrink-0 overflow-hidden rounded-md">
                      <AssistantArt seed={`template-${tpl.slug}`} />
                    </span>
                    <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                      <span className="flex items-center gap-1.5 text-sm font-medium">
                        {active && <CheckIcon aria-hidden className="size-4 shrink-0 text-primary" />}
                        <span className="truncate">{tpl.name}</span>
                      </span>
                      <span className="line-clamp-1 text-xs text-muted-foreground">
                        {tpl.category}
                        {tpl.verified && ` · ${t("Doğrulanmış")}`}
                        {isNewTemplate(tpl) && ` · ${t("Yeni")}`}
                      </span>
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
          {current && (
            <div ref={previewRef} className="scroll-mt-4">
              <TemplatePreview template={current} actions={actions(current)} />
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/** Katalog kartı önizlemesi; operatör konsolu da taslağı bununla gösterir (SK, rotadan). */
export function TemplatePreview({ template: tpl, actions }: { template: Template; actions?: ReactNode }) {
  const { t } = useTranslation()
  const tools = tpl.definition.tools.map((x) => t(toolLabel(x)))
  return (
    <article
      aria-label={t("{{name}} önizlemesi", { name: tpl.name })}
      className="flex flex-col overflow-hidden rounded-xl border bg-card shadow-xs lg:sticky lg:top-4"
    >
      <span className="h-20">
        <AssistantArt seed={`template-${tpl.slug}`} />
      </span>
      <div className="flex flex-col gap-4 p-5">
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[15px] font-semibold">{tpl.name}</h3>
            <StatusBadge tone={tpl.verified ? "success" : "neutral"}>
              {tpl.verified ? t("Doğrulanmış") : t("Önizleme")}
            </StatusBadge>
            {isNewTemplate(tpl) && <StatusBadge tone="success">{t("Yeni")}</StatusBadge>}
            <StatusBadge tone="neutral">{tpl.category}</StatusBadge>
          </div>
          <p className="text-sm text-muted-foreground">{tpl.description}</p>
        </div>
        <dl className="grid gap-3 text-[13px] sm:grid-cols-[9rem_minmax(0,1fr)]">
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
            <span className="text-[13px] text-muted-foreground">{t("Örnek sorular")}</span>
            <ul className="flex flex-col gap-1">
              {tpl.example_questions.slice(0, 4).map((q) => (
                <li key={q} className="rounded-md bg-secondary/60 px-2.5 py-1.5 text-[13px]">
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
