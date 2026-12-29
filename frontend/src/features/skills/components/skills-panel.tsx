/**
 * Skill'ler (ADR-045): kurumun kendi skill'leri (taslak → yayın) üstte, platformun hazır deposu (salt okunur) altta.
 * Arama, kaynak, kategori ve tür ikisini birlikte süzer; durum adreste. Izgara ortak göz atma düzeni
 * (components/shared/browse), bölüm başına bir kez; ayrıntı sağdan önizlemede.
 */
import { useId, useRef, useState } from "react"
import { Link } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Browse, type BrowseOption } from "@/components/shared/browse/browse"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent } from "@/components/ui/tabs"
import { skillOutSourceValues } from "@/lib/api-types.gen"
import { oneOf } from "@/lib/lookup"
import { matches } from "@/lib/text-search"
import { usePlatformSkills, useTenantSkills } from "../hooks/use-skills"
import { fromPlatform, fromTenant, type SkillItem, type SkillsQuery } from "../skill-item"
import { SkillCard } from "./skill-card"
import { SkillPreview } from "./skill-preview"
import { SkillsToolbar } from "./skills-toolbar"

export function SkillsPanel({ query, onQuery }: { query: SkillsQuery; onQuery: (next: Partial<SkillsQuery>) => void }) {
  const { t } = useTranslation()
  const platform = usePlatformSkills()
  const tenant = useTenantSkills()
  const [open, setOpen] = useState<SkillItem | null>(null)
  const search = useRef<HTMLInputElement>(null)
  if (platform.isPending || tenant.isPending) return <LoadingSkeleton rows={4} />
  if (platform.isError) return <ErrorState error={platform.error} onRetry={() => void platform.refetch()} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />

  const all = [...tenant.data.map(fromTenant), ...platform.data.map(fromPlatform)]
  const bySource = all.filter((s) => query.source === "all" || s.source === query.source)
  const shown = bySource
    .filter((s) => !query.kind || s.kind === query.kind)
    .filter((s) => !query.category || s.category === query.category)
    .filter((s) => matches(query.q, s.name, s.description, s.category, s.slug))
    .sort((a, b) => a.name.localeCompare(b.name, "tr"))
  const org = shown.filter((s) => s.source === "org")
  const ready = shown.filter((s) => s.source === "platform")
  const filtered = query.q.trim() !== "" || query.kind !== "" || query.category !== ""
  const noOwn = tenant.data.length === 0 && !filtered && query.source !== "platform"
  const sources: BrowseOption[] = [
    { value: "all", label: t("Hepsi"), count: all.length },
    { value: "org", label: t("Kurumun"), count: tenant.data.length },
    { value: "platform", label: t("Platform"), count: platform.data.length },
  ]
  const onClear = () => {
    onQuery({ q: "", kind: "", category: "" })
    search.current?.focus()
  }
  // "Daha fazla göster" sayacı ızgaranın içinde: süzgeç değişince ızgara yeniden kurulur, sayaç başa döner
  const filterKey = JSON.stringify([query.q, query.kind, query.category])

  return (
    <Tabs
      value={query.source}
      onValueChange={(v) => {
        if (v === "all" || oneOf(skillOutSourceValues, v)) onQuery({ source: v })
      }}
      className="gap-7"
    >
      <SkillsToolbar
        query={query}
        onQuery={onQuery}
        sources={sources}
        categories={bySource.map((s) => s.category)}
        searchRef={search}
      />
      <p className="sr-only" aria-live="polite">
        {t("{{count}} sonuç", { count: shown.length })}
      </p>
      {sources.map((s) => (
        // Panelin içinde odaklanan öğe var: panelin kendisi ayrı Tab durağı olmaz
        <TabsContent key={s.value} value={s.value} tabIndex={-1} className="flex flex-col gap-7">
          {noOwn && (
            <EmptyState
              title={t("Kurumunun henüz skill'i yok")}
              description={t(
                "İç süreçlerini, kayıt kurallarını, yazışma kalıplarını yaz; asistanlar gerektiğinde yükleyip uygular."
              )}
              action={
                <Button asChild>
                  <Link to="/skills/new">
                    <PlusIcon aria-hidden /> {t("Kendi skill'ini yaz")}
                  </Link>
                </Button>
              }
            />
          )}
          {org.length > 0 && (
            <SkillSection
              key={`org:${filterKey}`}
              title={t("Kurumunun skill'leri")}
              description={t("Yalnızca senin kurumunda görünür.")}
              items={org}
              onOpen={setOpen}
              onClear={onClear}
            />
          )}
          {ready.length > 0 && (
            <SkillSection
              key={`platform:${filterKey}`}
              title={t("Hazır skill'ler")}
              description={t("Platformla gelir, asistana doğrudan eklenir.")}
              items={ready}
              onOpen={setOpen}
              onClear={onClear}
            />
          )}
          {shown.length === 0 && !noOwn && (
            <EmptyState
              description={t("Bu aramayla eşleşen skill yok")}
              action={
                <Button variant="outline" onClick={onClear}>
                  {t("Süzgeci temizle")}
                </Button>
              }
            />
          )}
        </TabsContent>
      ))}
      <SkillPreview skill={open} onClose={() => setOpen(null)} />
    </Tabs>
  )
}

function SkillSection({
  title,
  description,
  items,
  onOpen,
  onClear,
}: {
  title: string
  description: string
  items: SkillItem[]
  onOpen: (skill: SkillItem) => void
  onClear: () => void
}) {
  const id = useId()
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3.5">
      <div className="flex flex-wrap items-baseline gap-x-2.5">
        <h2 id={id} className="text-lg font-semibold">
          {title}
        </h2>
        <p className="text-label text-muted-foreground">{description}</p>
      </div>
      <Browse
        label={title}
        items={items}
        keyOf={(s) => s.key}
        empty="" // boş bölüm çizilmez
        onClear={onClear}
        renderCard={(s) => <SkillCard skill={s} onOpen={() => onOpen(s)} />}
      />
    </section>
  )
}
