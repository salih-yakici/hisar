/** Asistanlar listesindeki kart (docs/10 › Asistanlar): görsel, rozetler, API adı, açıklama, bilgi tabanı ve model. */
import { Link } from "@tanstack/react-router"
import { AudioLinesIcon, BarChart3Icon, CheckIcon, LockIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantArt } from "@/components/shared/assistant-art"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { GlassBadge, STRETCHED_LINK, VisualCard } from "@/components/shared/visual-card"
import { accessLabelKey } from "@/lib/access-labels"
import { formatDate } from "@/lib/format"
import { useModelLabel } from "@/lib/models/hooks"
import type { Assistant } from "../types"

/** Kişinin kademesi kartta (modül yöneticisi hepsini düzenler; rozet yalnızca kaynak bağlı kademede). */
export function AssistantCard({
  assistant,
  collectionNames,
  warnings,
  canManage,
}: {
  assistant: Assistant
  /** Bağlı koleksiyonların adları (listedeki koleksiyon seçeneklerinden) */
  collectionNames: string[]
  /** Bağımlılık uyarısı sayısı (yalnızca yönetici okur) */
  warnings: number
  canManage: boolean
}) {
  const { t } = useTranslation()
  const modelLabel = useModelLabel()
  return (
    <VisualCard
      className="flex-1"
      seed={assistant.id}
      art={<AssistantArt seed={assistant.id} />}
      actions={
        assistant.definition.voice ? (
          <span
            aria-hidden
            className="pointer-events-none flex size-8 items-center justify-center rounded-full bg-voice/85 text-on-media shadow-sm ring-2 ring-on-media/40 backdrop-blur-sm"
          >
            <AudioLinesIcon className="size-4" />
          </span>
        ) : undefined
      }
      leading={
        <AssistantAvatar
          avatar={assistant.avatar}
          seed={assistant.slug}
          name={assistant.name}
          assistantId={assistant.id}
          size="lg"
        />
      }
      badge={
        <span className="flex flex-wrap gap-1.5">
          {assistant.verified ? (
            <GlassBadge tone="success">
              <CheckIcon aria-hidden className="size-3" /> {t("Doğrulanmış şablon")}
            </GlassBadge>
          ) : (
            <GlassBadge>{t("Özel asistan")}</GlassBadge>
          )}
          {assistant.published_version == null ? (
            <GlassBadge tone="warning">{t("Yayınlanmadı")}</GlassBadge>
          ) : (
            <GlassBadge tone={assistant.has_unpublished_changes ? "warning" : "neutral"}>
              {assistant.has_unpublished_changes
                ? t("v{{version}} · değişiklik var", { version: assistant.published_version })
                : `v${assistant.published_version}`}
            </GlassBadge>
          )}
          {assistant.definition.voice && (
            <GlassBadge tone="voice">
              <AudioLinesIcon aria-hidden className="size-3" /> {t("Sesli")}
            </GlassBadge>
          )}
          {assistant.archived_at && <GlassBadge tone="warning">{t("Arşivde")}</GlassBadge>}
          {assistant.template_update != null && canManage && (
            <GlassBadge tone="warning">
              {t("Şablonda v{{version}} var", { version: assistant.template_update })}
            </GlassBadge>
          )}
          {assistant.allowed_groups.length > 0 && (
            <GlassBadge>
              <LockIcon aria-hidden className="size-3" />{" "}
              {t("{{groups}} grubuna açık", { groups: assistant.allowed_groups.join(", ") })}
            </GlassBadge>
          )}
          {!canManage && <GlassBadge>{t(accessLabelKey(assistant.access))}</GlassBadge>}
          {warnings > 0 && (
            <GlassBadge tone="warning">
              <TriangleAlertIcon aria-hidden className="size-3" /> {t("{{count}} uyarı", { count: warnings })}
            </GlassBadge>
          )}
        </span>
      }
      code={assistant.model_name}
      title={assistant.name}
      titleLink={(title) => (
        <Link to="/assistants/$assistantId" params={{ assistantId: assistant.id }} className={STRETCHED_LINK}>
          {title}
        </Link>
      )}
    >
      <p className="line-clamp-2 min-h-[2lh] text-label text-muted-foreground">
        {assistant.description || t("Açıklama yok")}
      </p>
      <div className="border-t" />
      <dl className="grid grid-cols-2 gap-3">
        <div>
          <dt className="text-xs text-muted-foreground">{t("Bilgi tabanı")}</dt>
          <dd className="font-semibold tabular-nums">{t("{{count}} koleksiyon", { count: collectionNames.length })}</dd>
          <dd className="truncate text-xs text-muted-foreground">{collectionNames.join(", ") || t("Bağlı değil")}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">{t("Model")}</dt>
          <dd className="font-semibold">{modelLabel(assistant.definition.model)}</dd>
          <dd className="text-xs text-muted-foreground">
            {t("{{count}} yetenek", { count: assistant.definition.tools.length })}
          </dd>
        </div>
      </dl>
      <div className="mt-auto flex items-center justify-between gap-2 text-xs text-muted-foreground">
        <span className="truncate">{assistant.template_name ?? t("Şablonsuz")}</span>
        {canManage ? (
          <Link
            to="/analytics"
            search={{ assistant: assistant.slug }}
            className="relative z-10 inline-flex items-center gap-1 rounded-sm font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <BarChart3Icon aria-hidden className="size-3.5" /> {t("İstatistik")}
          </Link>
        ) : (
          <span className="tabular-nums">{formatDate(assistant.updated_at)}</span>
        )}
      </div>
    </VisualCard>
  )
}
