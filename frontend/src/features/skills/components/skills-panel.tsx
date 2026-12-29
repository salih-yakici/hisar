/**
 * Skill'ler (ADR-045): platformun hazır deposu (salt okunur) ve kurumun kendi skill'leri (taslak → yayın) tek göz atma
 * düzeninde (components/shared/browse): arama, kaynak / tür / kategori süzgeci, kart, sağdan önizleme. Durum adreste.
 */
import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Browse, optionsOf, type BrowseOption } from "@/components/shared/browse/browse"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { matches } from "@/lib/text-search"
import { usePlatformSkills, useTenantSkills } from "../hooks/use-skills"
import { fromPlatform, fromTenant, type SkillItem } from "../skill-item"
import { SkillCard } from "./skill-card"
import { SkillPreview } from "./skill-preview"
import { skillOutSourceValues, type components } from "@/lib/api-types.gen"
import { oneOf } from "@/lib/lookup"

export type SkillSource = components["schemas"]["SkillOut"]["source"] | "all"
export interface SkillsQuery {
  q: string
  source: SkillSource
  /** "" = bütün türler */
  kind: components["schemas"]["SkillKind"] | ""
  category: string
}

export function SkillsPanel({ query, onQuery }: { query: SkillsQuery; onQuery: (next: Partial<SkillsQuery>) => void }) {
  const { t } = useTranslation()
  const platform = usePlatformSkills()
  const tenant = useTenantSkills()
  const [open, setOpen] = useState<SkillItem | null>(null)
  if (platform.isPending || tenant.isPending) return <LoadingSkeleton rows={4} />
  if (platform.isError) return <ErrorState error={platform.error} onRetry={() => void platform.refetch()} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />

  const all = [...platform.data.map(fromPlatform), ...tenant.data.map(fromTenant)]
  const bySource = all.filter((s) => query.source === "all" || s.source === query.source)
  const shown = bySource
    .filter((s) => !query.kind || s.kind === query.kind)
    .filter((s) => !query.category || s.category === query.category)
    .filter((s) => matches(query.q, s.name, s.description, s.category, s.slug))
    .sort((a, b) => a.name.localeCompare(b.name, "tr"))
  const count = (source: SkillSource) => all.filter((s) => source === "all" || s.source === source).length
  const sources: BrowseOption[] = [
    { value: "platform", label: t("Platform"), count: count("platform") },
    { value: "org", label: t("Kurumun"), count: count("org") },
    { value: "all", label: t("Hepsi"), count: count("all") },
  ]
  const kinds: BrowseOption[] = [
    { value: "", label: t("Tümü") },
    { value: "task", label: t("Görev") },
    { value: "format", label: t("Biçim") },
  ]
  // Kurum skill'i yokken ya da kurumun skill'lerine bakarken ilk kart: kendi skill'ini yaz
  const lead = query.source !== "platform" || tenant.data.length === 0 ? <WriteOwnCard /> : undefined

  return (
    <>
      <Browse
        label={t("Skill'ler")}
        items={shown}
        keyOf={(s) => s.key}
        lead={lead}
        search={{
          value: query.q,
          onChange: (q) => onQuery({ q }),
          label: t("Skill'lerde ara"),
          placeholder: t("Skill'lerde ara (ör. Jira, rapor, özet)"),
        }}
        filters={[
          {
            id: "source",
            label: t("Kaynak"),
            options: sources,
            value: query.source,
            onChange: (v) => {
              if (v === "all" || oneOf(skillOutSourceValues, v)) onQuery({ source: v })
            },
          },
          {
            id: "kind",
            label: t("Tür"),
            options: kinds,
            value: query.kind,
            onChange: (kind) => onQuery({ kind: kind === "task" || kind === "format" ? kind : "" }),
          },
          {
            id: "category",
            label: t("Kategori"),
            options: optionsOf(
              bySource.map((s) => s.category),
              t("Tümü")
            ),
            value: query.category,
            onChange: (category) => onQuery({ category }),
          },
        ]}
        empty={t("Bu aramayla eşleşen skill yok. Süzgeci temizle ya da kendi skill'ini yaz.")}
        onClear={() => onQuery({ q: "", kind: "", category: "" })}
        renderCard={(s) => <SkillCard skill={s} onOpen={() => setOpen(s)} />}
      />
      <SkillPreview skill={open} onClose={() => setOpen(null)} />
    </>
  )
}

function WriteOwnCard() {
  const { t } = useTranslation()
  return (
    <Link
      to="/skills/new"
      className="flex w-full flex-col items-start gap-2 rounded-xl border border-dashed border-primary/40 bg-primary/5 p-4 text-left outline-none hover:bg-primary/10 focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span className="flex items-center gap-1.5 font-medium text-primary">
        <PlusIcon aria-hidden className="size-4" /> {t("Kendi skill'ini yaz")}
      </span>
      <span className="text-label text-muted-foreground">
        {t("İç süreçlerini, kayıt kurallarını, yazışma kalıplarını yaz; asistanlar gerektiğinde yükleyip uygular.")}
      </span>
    </Link>
  )
}
