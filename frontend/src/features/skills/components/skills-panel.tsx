/**
 * Skill'ler (ADR-045): platformun hazır deposu (salt okunur) ve kurumun kendi skill'leri (taslak → yayın) tek göz atma
 * düzeninde (components/shared/browse): arama, kaynak / tür / kategori süzgeci, kart, sağdan önizleme. Durum adreste.
 */
import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { FileTextIcon, PencilIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Browse, BrowseCard, optionsOf, type BrowseOption } from "@/components/shared/browse/browse"
import { RichText } from "@/components/shared/chat/answer-parts"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { formatDateTime } from "@/lib/format"
import { matches } from "@/lib/text-search"
import type { PlatformSkill, TenantSkill } from "../api"
import { usePlatformSkills, useTenantSkills } from "../hooks/use-skills"
import { KindBadge } from "./kind-badge"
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

/** Platform ve kurum skill'leri tek biçimde (kart, önizleme, süzgeç). */
interface SkillItem {
  key: string
  source: components["schemas"]["SkillOut"]["source"]
  slug: string
  name: string
  description: string
  kind: components["schemas"]["SkillKind"]
  category: string
  body: string
  files: string[]
  platform?: PlatformSkill
  tenant?: TenantSkill
}

const fromPlatform = (s: PlatformSkill): SkillItem => ({
  key: `p:${s.slug}`,
  source: "platform",
  slug: s.slug,
  name: s.name,
  description: s.description,
  kind: s.kind,
  category: s.category,
  body: s.body,
  files: [...s.files, ...s.scripts.filter((x) => !s.files.includes(x))],
  platform: s,
})
const fromTenant = (s: TenantSkill): SkillItem => ({
  key: `o:${s.slug}`,
  source: "org",
  slug: s.slug,
  name: s.title,
  description: s.description,
  kind: s.kind,
  category: s.category,
  body: s.body,
  files: Object.keys(s.files ?? {}),
  tenant: s,
})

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

function SkillCard({ skill, onOpen }: { skill: SkillItem; onOpen: () => void }) {
  const { t } = useTranslation()
  return (
    <BrowseCard onOpen={onOpen}>
      <span className="flex flex-wrap items-center gap-1.5">
        <span className="min-w-0 flex-1 truncate font-medium">{skill.name}</span>
        <KindBadge kind={skill.kind} />
      </span>
      <span className="line-clamp-2 text-label text-muted-foreground">{skill.description}</span>
      <span className="mt-auto flex flex-wrap items-center gap-1.5 pt-1 text-xs text-muted-foreground">
        <StatusBadge tone="neutral">{skill.source === "platform" ? t("Platform") : t("Kurumun")}</StatusBadge>
        {skill.category && <span>{skill.category}</span>}
        {skill.files.length > 0 && (
          <span className="flex items-center gap-1">
            <FileTextIcon aria-hidden className="size-3.5" />
            {t("{{count}} dosya", { count: skill.files.length })}
          </span>
        )}
        {skill.tenant && <PublishBadge skill={skill.tenant} />}
      </span>
    </BrowseCard>
  )
}

function PublishBadge({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  if (skill.published_version == null) return <StatusBadge tone="warning">{t("Yayınlanmadı")}</StatusBadge>
  if (skill.has_unpublished_changes)
    return (
      <StatusBadge tone="warning">
        {t("v{{version}} · değişiklik var", { version: skill.published_version })}
      </StatusBadge>
    )
  return <StatusBadge tone="success">{t("Yayında: v{{version}}", { version: skill.published_version })}</StatusBadge>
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

function SkillPreview({ skill, onClose }: { skill: SkillItem | null; onClose: () => void }) {
  const { t } = useTranslation()
  return (
    <SidePanel
      plain
      open={skill !== null}
      onOpenChange={(o) => !o && onClose()}
      className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
    >
      {skill && (
        <>
          <SidePanelHeader>
            <SidePanelTitle>{skill.name}</SidePanelTitle>
            <SidePanelDescription>{skill.description}</SidePanelDescription>
          </SidePanelHeader>
          <div className="flex flex-col gap-4 px-4 pb-6 text-label">
            <div className="flex flex-wrap items-center gap-1.5">
              <KindBadge kind={skill.kind} />
              <StatusBadge tone="neutral">{skill.source === "platform" ? t("Platform") : t("Kurumun")}</StatusBadge>
              {skill.category && <StatusBadge tone="neutral">{skill.category}</StatusBadge>}
              {skill.platform && <span className="text-xs text-muted-foreground">v{skill.platform.version}</span>}
              {skill.tenant && <PublishBadge skill={skill.tenant} />}
            </div>
            <p className="text-xs text-muted-foreground">
              {skill.kind === "task"
                ? t("Görev skill'i: asistan bu işi yaparken gerektiğinde yükler.")
                : t("Biçim skill'i: seçilince asistanın talimatına her zaman eklenir.")}
            </p>
            {skill.platform && skill.platform.suggested_for.length > 0 && (
              <p>
                <span className="text-muted-foreground">{t("Önerilen bağlantılar")}: </span>
                {skill.platform.suggested_for.join(", ")}
              </p>
            )}
            {skill.files.length > 0 && (
              <div className="flex flex-col gap-1">
                <span className="text-xs font-medium text-muted-foreground">{t("Dosyalar")}</span>
                <ul className="flex flex-wrap gap-1.5 font-mono text-xs">
                  {skill.files.map((f) => (
                    <li key={f} className="rounded border bg-muted/40 px-1.5 py-0.5">
                      {f}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <section aria-label={t("Yönerge")} className="flex flex-col gap-1">
              <span className="text-xs font-medium text-muted-foreground">{t("Yönerge")}</span>
              <div className="rounded-lg border bg-card p-3">
                <RichText text={skill.body} />
              </div>
            </section>
            {skill.tenant && (
              <div className="flex flex-wrap items-center gap-3">
                <Button asChild>
                  <Link to="/skills/$slug" params={{ slug: skill.slug }}>
                    <PencilIcon aria-hidden /> {t("Düzenle")}
                  </Link>
                </Button>
                <span className="text-xs text-muted-foreground">
                  <code>{skill.slug}</code> · {formatDateTime(skill.tenant.changed_at)}
                </span>
              </div>
            )}
          </div>
        </>
      )}
    </SidePanel>
  )
}
