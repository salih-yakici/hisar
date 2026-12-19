import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { AudioLinesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { GridToolbar, matches } from "@/components/shared/grid-toolbar"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { compareText } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useAssistants, useDependencyIssues } from "../hooks/use-assistants"
import { useCollectionChoices } from "@/lib/collections/hooks"
import { type Assistant, hasDefinition } from "../types"
import { AssistantCard } from "./assistant-card"
import { asString, useSessionState } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"

type SortKey = "updated" | "name"
const SORTS = [
  { value: "updated", label: k("Son güncellenen") },
  { value: "name", label: k("Ada göre") },
] as const
const SORTERS: Record<SortKey, (a: Assistant, b: Assistant) => number> = {
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  name: (a, b) => compareText(a.name, b.name),
}

/** Listede gösterilenler: arşiv görünümü, arama ve (açıksa) yalnızca ses kanalı açık olanlar. */
export function visibleAssistants(
  list: Assistant[],
  f: { archived: boolean; query: string; voiceOnly: boolean }
): Assistant[] {
  return list
    .filter((a) => Boolean(a.archived_at) === f.archived)
    .filter((a) => !f.voiceOnly || !!a.definition.voice)
    .filter((a) => matches(f.query, a.name, a.description, a.slug, a.template_name))
}

/** Asistanlar (docs/10): görsel kartlar — rozet, API adı, şablon, bağlı koleksiyonlar, model. Ses kanalı açık
 * asistanda "Sesli" rozeti ve görselde ses işareti; "Yalnızca sesli" süzgeci adreste (`?voice=true`). */
export function AssistantsList({
  canManage,
  voiceOnly = false,
  onVoiceOnly,
}: {
  canManage: boolean
  voiceOnly?: boolean
  onVoiceOnly?: (on: boolean) => void
}) {
  const { t } = useTranslation()
  const assistants = useAssistants()
  const issues = useDependencyIssues(canManage)
  const collections = useCollectionChoices()
  const [query, setQuery] = useSessionState(STORAGE_KEYS.assistantsSearch, "", asString)
  const [sort, setSort] = useState<SortKey>("updated")
  const [archived, setArchived] = useState(false) // AR: arşiv ayrı görünüm
  if (assistants.isPending) return <LoadingSkeleton rows={3} />
  if (assistants.isError) return <ErrorState error={assistants.error} onRetry={() => assistants.refetch()} />
  if (assistants.data.length === 0) {
    return (
      <EmptyState
        art="asistanlar"
        description={
          canManage
            ? t(
                "Henüz asistan yok. Katalogdan bir şablon seç, koleksiyonuna bağla; üç adımda çalışan bir asistanın olur."
              )
            : t("Kurumunda henüz asistan yok. Yöneticin katalogdan bir asistan oluşturduğunda burada görünür.")
        }
        action={
          canManage ? (
            <Button asChild>
              <Link to="/assistants/catalog">{t("Kataloğa git")}</Link>
            </Button>
          ) : undefined
        }
      />
    )
  }
  const names = new Map((collections.data ?? []).map((c) => [c.id, c.name]))
  const warnings = new Map((issues.data ?? []).map((x) => [x.assistant_id, x.warnings]))
  // YT3 K7: Studio listesi tanımı görebildiklerini gösterir; yalnızca kullanılanlar sohbet ekranında (vitrin)
  const editable = assistants.data.filter(hasDefinition)
  if (editable.length === 0) {
    // Yalnızca kullanabildiği asistanlar var (vitrin): Studio'da ayarlarını görebildiği yok, kullanmak sohbette
    return (
      <EmptyState
        art="asistanlar"
        description={t(
          "Sana açık {{count}} asistan var; onları Sohbet ekranından kullanırsın. Burada yalnızca ayarlarını görebildiğin asistanlar listelenir.",
          { count: assistants.data.length }
        )}
        action={
          <Button asChild>
            <Link to="/chat">{t("Sohbete git")}</Link>
          </Button>
        }
      />
    )
  }
  const canArchive = canManage || editable.some((a) => a.access === "edit" || a.access === "delete")
  const archivedCount = editable.filter((a) => a.archived_at).length
  const voiceCount = editable.filter((a) => !a.archived_at && a.definition.voice).length
  const shown = visibleAssistants(editable, { archived, query, voiceOnly }).sort(SORTERS[sort])
  return (
    <div className="flex flex-col gap-4">
      <GridToolbar
        count={shown.length}
        noun={t("asistan", { count: shown.length })}
        query={query}
        onQuery={setQuery}
        sort={sort}
        onSort={setSort}
        sorts={SORTS}
        searchLabel={t("Asistanlarda ara…")}
      />
      {((canArchive && (archivedCount > 0 || archived)) || (onVoiceOnly && (voiceCount > 0 || voiceOnly))) && (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
          {onVoiceOnly && (voiceCount > 0 || voiceOnly) && (
            <label className="flex w-fit items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-[var(--voice)]"
                checked={voiceOnly}
                onChange={(e) => onVoiceOnly(e.target.checked)}
              />
              <AudioLinesIcon aria-hidden className="size-4 text-voice" />
              {t("Yalnızca sesli asistanlar ({{count}})", { count: voiceCount })}
            </label>
          )}
          {canArchive && (archivedCount > 0 || archived) && (
            <label className="flex w-fit items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-[var(--primary)]"
                checked={archived}
                onChange={(e) => setArchived(e.target.checked)}
              />
              {t("Arşivdekileri göster ({{count}})", { count: archivedCount })}
            </label>
          )}
        </div>
      )}
      {shown.length === 0 ? (
        <EmptyState
          description={
            voiceOnly && !query
              ? t("Ses kanalı açık asistan yok. Ses kanalını asistanın sihirbazında Yetenekler adımından açabilirsin.")
              : archived && !query
                ? t("Arşivde asistan yok.")
                : t("“{{query}}” ile eşleşen asistan yok.", { query })
          }
        />
      ) : (
        <ul className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {shown.map((a) => {
            const bound = a.collection_ids.filter((id) => !!names.get(id)).length
            return (
              <li key={a.id} className="flex min-w-0">
                <AssistantCard
                  assistant={a}
                  collectionCount={bound}
                  warnings={warnings.get(a.id) ?? 0}
                  canManage={canManage}
                />
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
