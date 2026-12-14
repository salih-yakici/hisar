/** Asistanlar listesindeki sade kart (docs/10 › Asistanlar, SAS): avatar ve ad, kalite ve durum rozeti (gerekirse
 * "Koruma kapalı", KYR), iki satır açıklama, tek bilgi satırı, yalnızca gerekirse uyarı satırı; altta İstatistik ya da
 * güncellenme tarihi. */
import { Link } from "@tanstack/react-router"
import { AudioLinesIcon, BarChart3Icon, LockIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { StatusBadge } from "@/components/shared/status-badge"
import type { StatusTone } from "@/components/shared/status-badge"
import { STRETCHED_LINK } from "@/components/shared/visual-card"
import { accessLabelKey } from "@/lib/access-labels"
import { formatDate } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useModelLabel } from "@/lib/models/hooks"
import type { Assistant } from "../types"
import { AssistantBadge, GuardOffBadge } from "./assistant-badge"

/** Kartın tek durum rozeti, öncelik sırasıyla: arşivde → yayınlanmadı → yayında, değişiklik var → yayında. */
export function assistantStatus(a: Pick<Assistant, "archived_at" | "published_version" | "has_unpublished_changes">): {
  label: string
  tone: StatusTone
  version?: number
} {
  if (a.archived_at) return { label: k("Arşivde"), tone: "warning" }
  if (a.published_version == null) return { label: k("Yayınlanmadı"), tone: "warning" }
  if (a.has_unpublished_changes)
    return { label: k("v{{version}} · değişiklik var"), tone: "warning", version: a.published_version }
  return { label: k("v{{version}}"), tone: "neutral", version: a.published_version }
}

/** Kişinin kademesi bilgi satırında (modül yöneticisi hepsini düzenler; etiket yalnızca kaynak bağlı kademede). */
export function AssistantCard({
  assistant,
  collectionCount,
  warnings,
  canManage,
}: {
  assistant: Assistant
  /** Bağlı koleksiyon sayısı (listedeki koleksiyon seçeneklerinde bulunanlar) */
  collectionCount: number
  /** Bağımlılık uyarısı sayısı (yalnızca yönetici okur) */
  warnings: number
  canManage: boolean
}) {
  const { t } = useTranslation()
  const modelLabel = useModelLabel()
  const status = assistantStatus(assistant)
  const templateUpdate = canManage ? assistant.template_update : null
  const info = [
    assistant.template_name ?? t("Şablonsuz"),
    modelLabel(assistant.definition.model),
    t("{{count}} koleksiyon", { count: collectionCount }),
  ]
  return (
    <article className="relative flex min-w-0 flex-1 flex-col gap-2.5 rounded-xl border bg-card p-4 shadow-xs transition-[box-shadow,translate] duration-200 hover:-translate-y-0.5 hover:shadow-md has-[a:focus-visible]:ring-3 has-[a:focus-visible]:ring-ring/50 motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <div className="flex min-w-0 items-center gap-3">
        <AssistantAvatar
          avatar={assistant.avatar}
          seed={assistant.slug}
          name={assistant.name}
          assistantId={assistant.id}
          size="md"
        />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <h2 className="truncate text-base leading-tight font-semibold">
            {/* Bağlantı kartı kaplar (erişilebilir adı asistanın adı); görünen ad ekran okuyucuda bir kez okunur */}
            <span aria-hidden>{assistant.name}</span>
            <Link to="/assistants/$assistantId" params={{ assistantId: assistant.id }} className={STRETCHED_LINK}>
              <span className="sr-only">{assistant.name}</span>
            </Link>
          </h2>
          <div className="flex flex-wrap gap-1.5">
            <AssistantBadge verified={assistant.verified} />
            <StatusBadge tone={status.tone}>{t(status.label, { version: status.version })}</StatusBadge>
            {assistant.definition.guard_enabled === false && <GuardOffBadge />}
          </div>
        </div>
        {assistant.definition.voice && (
          <span className="flex shrink-0 items-center self-start text-voice">
            <AudioLinesIcon aria-hidden className="size-4" />
            <span className="sr-only">{t("Sesli")}</span>
          </span>
        )}
      </div>
      <p className="line-clamp-2 min-h-[2lh] text-label text-muted-foreground">
        {assistant.description || t("Açıklama yok")}
      </p>
      {(warnings > 0 || templateUpdate != null) && (
        <p className="flex flex-wrap items-center gap-x-1.5 text-xs text-warning">
          <TriangleAlertIcon aria-hidden className="size-3.5 shrink-0" />
          {warnings > 0 && <span>{t("{{count}} uyarı", { count: warnings })}</span>}
          {warnings > 0 && templateUpdate != null && <span aria-hidden>·</span>}
          {templateUpdate != null && <span>{t("Şablonda v{{version}} var", { version: templateUpdate })}</span>}
        </p>
      )}
      <div className="mt-auto flex items-end justify-between gap-3 text-xs text-muted-foreground">
        <p className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
          <span className="min-w-0 break-words">{info.join(" · ")}</span>
          {assistant.allowed_groups.length > 0 && (
            <span className="inline-flex min-w-0 items-center gap-1">
              <span aria-hidden>·</span>
              <LockIcon aria-hidden className="size-3 shrink-0" />
              <span className="break-words">
                {t("{{groups}} grubuna açık", { groups: assistant.allowed_groups.join(", ") })}
              </span>
            </span>
          )}
          {!canManage && <span>· {t(accessLabelKey(assistant.access))}</span>}
        </p>
        {canManage ? (
          <Link
            to="/analytics"
            search={{ assistant: assistant.slug }}
            className="relative z-10 inline-flex min-h-6 shrink-0 items-center gap-1 rounded-sm font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <BarChart3Icon aria-hidden className="size-3.5" /> {t("İstatistik")}
          </Link>
        ) : (
          <span className="shrink-0 tabular-nums">{formatDate(assistant.updated_at)}</span>
        )}
      </div>
    </article>
  )
}
