import type { Ref } from "react"
import { useTranslation } from "react-i18next"

import { optionsOf, type BrowseOption } from "@/components/shared/browse/browse"
import { SearchInput } from "@/components/shared/search-input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { TabsList, TabsTrigger } from "@/components/ui/tabs"
import { skillKindValues } from "@/lib/api-types.gen"
import { oneOf } from "@/lib/lookup"
import type { SkillsQuery } from "../skill-item"
import { KIND_LABEL } from "./kind-badge"

/** Skill'ler araç çubuğu: arama, kaynak sekmeleri (`Tabs` içinde çizilir), kategori ve tür listeleri. */
export function SkillsToolbar({
  query,
  onQuery,
  sources,
  categories,
  searchRef,
}: {
  query: SkillsQuery
  onQuery: (next: Partial<SkillsQuery>) => void
  sources: BrowseOption[]
  /** Seçili kaynaktaki skill'lerin kategorileri (yinelenen, sayılmak üzere) */
  categories: string[]
  searchRef: Ref<HTMLInputElement>
}) {
  const { t } = useTranslation()
  const [every, ...found] = optionsOf(categories, t("Bütün kategoriler"))
  // Adresteki kategori artık bu kaynakta yoksa da görünür: süzgeç çalışırken liste "Bütün kategoriler" demesin
  if (query.category && !found.some((o) => o.value === query.category)) {
    found.push({ value: query.category, label: query.category, count: 0 })
  }
  return (
    <div className="flex flex-wrap items-center gap-2.5">
      <SearchInput
        ref={searchRef}
        className="max-md:basis-full"
        label={t("Skill'lerde ara")}
        placeholder={t("Skill'lerde ara (ör. Jira, rapor, özet)")}
        value={query.q}
        onChange={(q) => onQuery({ q })}
      />
      <TabsList
        aria-label={t("Kaynak")}
        className="group-data-horizontal/tabs:h-9 max-md:w-full max-md:group-data-horizontal/tabs:h-auto"
      >
        {sources.map((s) => (
          <TabsTrigger key={s.value} value={s.value} className="px-3 max-md:h-11 max-md:px-1.5">
            {s.label} <span className="text-xs text-muted-foreground tabular-nums">{s.count}</span>
          </TabsTrigger>
        ))}
      </TabsList>
      <NativeSelect
        aria-label={t("Kategori")}
        className="w-auto max-w-full max-md:flex-auto"
        value={query.category}
        onChange={(e) => onQuery({ category: e.target.value })}
      >
        <NativeSelectOption value={every.value}>{every.label}</NativeSelectOption>
        {found.map((o) => (
          <NativeSelectOption key={o.value} value={o.value}>
            {o.label} ({o.count})
          </NativeSelectOption>
        ))}
      </NativeSelect>
      <NativeSelect
        aria-label={t("Tür")}
        className="w-auto max-w-full max-md:flex-auto"
        value={query.kind}
        onChange={(e) => onQuery({ kind: oneOf(skillKindValues, e.target.value) ? e.target.value : "" })}
      >
        <NativeSelectOption value="">{t("Bütün türler")}</NativeSelectOption>
        {skillKindValues.map((kind) => (
          <NativeSelectOption key={kind} value={kind}>
            {t(KIND_LABEL[kind])}
          </NativeSelectOption>
        ))}
      </NativeSelect>
    </div>
  )
}
