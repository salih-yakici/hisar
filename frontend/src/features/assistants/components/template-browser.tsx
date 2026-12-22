import { useRef, useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Browse, optionsOf } from "@/components/shared/browse/browse"
import { compareText } from "@/lib/format"
import { matches } from "@/lib/text-search"
import { useCatalog, useMcpCards, useSkills } from "../hooks/use-assistants"
import { TEMPLATE_TOOLBAR_ABOVE, listedTemplates, recommendedSystems } from "../templates"
import type { Template } from "../types"
import { asString, useSessionState } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import { TemplateCard } from "./template-card"
import { TemplatePanel } from "./template-panel"

const ALL = ""

/**
 * Şablon tarayıcısı (katalog ve Yeni asistan): ortak göz atma düzeni (components/shared/browse) — vitrindeki
 * (`listed`) şablonların resimsiz kartları, ad sırasıyla; şablon 6'dan çoksa arama ve kategori çipleri; sonda "Yakında"
 * kartı. Karta tıklayınca sağdan ayrıntı paneli ve çağıranın eylemleri. Süzgeç sekmede kalır.
 */
export function TemplateBrowser({
  actions,
  readiness,
  blankAction,
}: {
  actions: (template: Template) => ReactNode
  readiness?: (template: Template) => ReactNode
  /** "Sıfırdan başla" eylemi: "Yakında" kartında ve boş katalogda (yetkisi olana) */
  blankAction?: ReactNode
}) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const cards = useMcpCards()
  const skills = useSkills()
  const [query, setQuery] = useSessionState(STORAGE_KEYS.catalogSearch, "", asString)
  const [category, setCategory] = useSessionState(STORAGE_KEYS.catalogCategory, ALL, asString)
  const [open, setOpen] = useState<Template | null>(null)
  // Panel ızgaranın dışında açılır (Radix tetikleyicisi yok): kapanınca odak açan karta döner
  const opener = useRef<HTMLElement | null>(null)

  if (catalog.isPending) return <LoadingSkeleton rows={5} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} />
  const listed = listedTemplates(catalog.data)
  if (listed.length === 0)
    return <EmptyState description={t("Katalogda henüz hazır asistan yok.")} action={blankAction} />

  const show = (tpl: Template) => {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setOpen(tpl)
  }
  const close = () => {
    setOpen(null)
    requestAnimationFrame(() => opener.current?.focus())
  }
  const skillName = (slug: string) => skills.data?.find((s) => s.slug === slug)?.name ?? slug
  // Araç çubuğu gizliyken sekmede kalmış süzgeç uygulanmaz
  const many = listed.length > TEMPLATE_TOOLBAR_ABOVE
  const shown = listed
    .filter((x) => !many || !category || x.category === category)
    .filter((x) => !many || matches(query, x.name, x.description, x.category, ...x.document_types))
    .sort((a, b) => compareText(a.name, b.name))
  const toolbar = many
    ? {
        search: {
          value: query,
          onChange: setQuery,
          label: t("Şablonlarda ara"),
          placeholder: t("Şablonlarda ara (ör. bülten, sözleşme)"),
        },
        filters: [
          {
            id: "category",
            label: t("Kategori"),
            options: optionsOf(
              listed.map((x) => x.category),
              t("Tümü")
            ),
            value: category,
            onChange: setCategory,
          },
        ],
      }
    : {}

  return (
    <>
      <Browse
        label={t("Hazır asistanlar")}
        items={shown}
        keyOf={(x) => x.slug}
        {...toolbar}
        trail={<SoonCard action={blankAction} />}
        trailWide={shown.length === 1}
        empty={t("Bu aramayla eşleşen şablon yok. Süzgeci temizle ya da aramayı değiştir.")}
        onClear={() => {
          setQuery("")
          setCategory(ALL)
        }}
        renderCard={(tpl) => (
          <TemplateCard
            template={tpl}
            systems={recommendedSystems(tpl, cards.data ?? [])}
            skillName={skillName}
            onOpen={() => show(tpl)}
          />
        )}
      />
      <TemplatePanel template={open} onClose={close} actions={actions} readiness={readiness} skillName={skillName} />
    </>
  )
}

/** Izgaranın son hücresi: yeni hazır asistanlar sınandıkça eklenir (kesik kenar, "Yakında"). */
function SoonCard({ action }: { action?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-56 w-full flex-col justify-center gap-2.5 rounded-xl border border-dashed border-border-strong p-5">
      <span className="inline-flex h-5 w-fit items-center rounded-full border border-primary/30 bg-accent px-2 text-xs text-accent-foreground">
        {t("Yakında")}
      </span>
      <h3 className="text-card-title font-semibold">{t("Daha fazla hazır asistan")}</h3>
      <p className="max-w-prose text-label text-muted-foreground">
        {t(
          "Her biri gerçek bir iş için hazırlanıp sınandıkça buraya eklenecek. O zamana kadar kendi asistanını sıfırdan kurabilirsin."
        )}
      </p>
      {action}
    </div>
  )
}
