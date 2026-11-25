import { useModelLabel } from "@/lib/models/hooks"
import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { AudioLinesIcon, BarChart3Icon, CheckIcon, LockIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { GridToolbar, matches } from "@/components/shared/grid-toolbar"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { AssistantArt } from "@/components/shared/assistant-art"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { GlassBadge, STRETCHED_LINK, VisualCard } from "@/components/shared/visual-card"
import { Button } from "@/components/ui/button"
import { compareText, formatDate } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useAssistants, useCollectionChoices, useDependencyIssues } from "../hooks/use-assistants"
import { type Assistant, hasDefinition } from "../types"
import { asString, useSessionState } from "@/lib/session-state"
import { accessLabelKey } from "@/lib/access-labels"
import { STORAGE_KEYS } from "@/lib/storage"

/** Kişinin kademesi kartta (modül yöneticisi hepsini düzenler; rozet yalnızca kaynak bağlı kademede). */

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
  const modelLabel = useModelLabel()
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
            const bound = a.collection_ids.map((id) => names.get(id)).filter(Boolean)
            return (
              <li key={a.id} className="flex">
                <VisualCard
                  className="flex-1"
                  seed={a.id}
                  art={<AssistantArt seed={a.id} />}
                  actions={
                    a.definition.voice ? (
                      <span
                        aria-hidden
                        className="pointer-events-none flex size-8 items-center justify-center rounded-full bg-voice/85 text-on-media shadow-sm ring-2 ring-on-media/40 backdrop-blur-sm"
                      >
                        <AudioLinesIcon className="size-4" />
                      </span>
                    ) : undefined
                  }
                  leading={
                    <AssistantAvatar avatar={a.avatar} seed={a.slug} name={a.name} assistantId={a.id} size="lg" />
                  }
                  badge={
                    <span className="flex flex-wrap gap-1.5">
                      {a.verified ? (
                        <GlassBadge tone="success">
                          <CheckIcon aria-hidden className="size-3" /> {t("Doğrulanmış şablon")}
                        </GlassBadge>
                      ) : (
                        <GlassBadge>{t("Özel asistan")}</GlassBadge>
                      )}
                      {a.published_version == null ? (
                        <GlassBadge tone="warning">{t("Yayınlanmadı")}</GlassBadge>
                      ) : (
                        <GlassBadge tone={a.has_unpublished_changes ? "warning" : "neutral"}>
                          {a.has_unpublished_changes
                            ? t("v{{version}} · değişiklik var", { version: a.published_version })
                            : `v${a.published_version}`}
                        </GlassBadge>
                      )}
                      {a.definition.voice && (
                        <GlassBadge tone="voice">
                          <AudioLinesIcon aria-hidden className="size-3" /> {t("Sesli")}
                        </GlassBadge>
                      )}
                      {a.archived_at && <GlassBadge tone="warning">{t("Arşivde")}</GlassBadge>}
                      {a.template_update != null && canManage && (
                        <GlassBadge tone="warning">
                          {t("Şablonda v{{version}} var", { version: a.template_update })}
                        </GlassBadge>
                      )}
                      {a.allowed_groups.length > 0 && (
                        <GlassBadge>
                          <LockIcon aria-hidden className="size-3" />{" "}
                          {t("{{groups}} grubuna açık", { groups: a.allowed_groups.join(", ") })}
                        </GlassBadge>
                      )}
                      {!canManage && <GlassBadge>{t(accessLabelKey(a.access))}</GlassBadge>}
                      {(warnings.get(a.id) ?? 0) > 0 && (
                        <GlassBadge tone="warning">
                          <TriangleAlertIcon aria-hidden className="size-3" />{" "}
                          {t("{{count}} uyarı", { count: warnings.get(a.id) })}
                        </GlassBadge>
                      )}
                    </span>
                  }
                  code={a.model_name}
                  title={a.name}
                  titleLink={(title) => (
                    <Link to="/assistants/$assistantId" params={{ assistantId: a.id }} className={STRETCHED_LINK}>
                      {title}
                    </Link>
                  )}
                >
                  <p className="line-clamp-2 min-h-[2lh] text-label text-muted-foreground">
                    {a.description || t("Açıklama yok")}
                  </p>
                  <div className="border-t" />
                  <dl className="grid grid-cols-2 gap-3">
                    <div>
                      <dt className="text-xs text-muted-foreground">{t("Bilgi tabanı")}</dt>
                      <dd className="font-semibold tabular-nums">
                        {t("{{count}} koleksiyon", { count: bound.length })}
                      </dd>
                      <dd className="truncate text-xs text-muted-foreground">{bound.join(", ") || t("Bağlı değil")}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-muted-foreground">{t("Model")}</dt>
                      <dd className="font-semibold">{modelLabel(a.definition.model)}</dd>
                      <dd className="text-xs text-muted-foreground">
                        {t("{{count}} yetenek", { count: a.definition.tools.length })}
                      </dd>
                    </div>
                  </dl>
                  <div className="mt-auto flex items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span className="truncate">{a.template_name ?? t("Şablonsuz")}</span>
                    {canManage ? (
                      <Link
                        to="/analytics"
                        search={{ assistant: a.slug }}
                        className="relative z-10 inline-flex items-center gap-1 rounded-sm font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                      >
                        <BarChart3Icon aria-hidden className="size-3.5" /> {t("İstatistik")}
                      </Link>
                    ) : (
                      <span className="tabular-nums">{formatDate(a.updated_at)}</span>
                    )}
                  </div>
                </VisualCard>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
