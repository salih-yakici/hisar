import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { ChevronDownIcon, FileTextIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { formatDateTime } from "@/lib/format"
import type { PlatformSkill, TenantSkill } from "../api"
import { usePlatformSkills, useTenantSkills } from "../hooks/use-skills"
import { KindBadge } from "./kind-badge"

export type SkillsTab = "kurum" | "platform"

/** Skill'ler (ADR-045): kurumun kendi skill'leri (taslak → yayın) ve platformun hazır deposu (salt okunur). */
export function SkillsPanel({ tab, onTab }: { tab: SkillsTab; onTab: (tab: SkillsTab) => void }) {
  const { t } = useTranslation()
  return (
    <Tabs value={tab} onValueChange={(v) => onTab(v as SkillsTab)} className="gap-4">
      <TabsList>
        <TabsTrigger value="kurum">{t("Kurumun")}</TabsTrigger>
        <TabsTrigger value="platform">{t("Platform")}</TabsTrigger>
      </TabsList>
      <TabsContent value="kurum">
        <TenantSkills />
      </TabsContent>
      <TabsContent value="platform">
        <PlatformSkills />
      </TabsContent>
    </Tabs>
  )
}

function TenantSkills() {
  const { t } = useTranslation()
  const skills = useTenantSkills()
  if (skills.isPending) return <LoadingSkeleton rows={4} />
  if (skills.isError) return <ErrorState error={skills.error} onRetry={() => void skills.refetch()} />
  if (skills.data.length === 0) {
    return (
      <EmptyState
        description={t(
          "Kurumuna özel bilgiyi (iç süreçler, kayıt kuralları, yazışma kalıpları) skill olarak yaz; asistanlar gerektiğinde yükleyip uygular."
        )}
        action={
          <Button asChild>
            <Link to="/skiller/yeni">
              <PlusIcon aria-hidden /> {t("İlk skill'ini yaz")}
            </Link>
          </Button>
        }
      />
    )
  }
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Kurumun skill'leri")}>
      {skills.data.map((s) => (
        <TenantSkillRow key={s.slug} skill={s} />
      ))}
    </ul>
  )
}

function TenantSkillRow({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  return (
    <li className="relative flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 transition-colors hover:bg-muted/40">
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <Link
          to="/skiller/$slug"
          params={{ slug: skill.slug }}
          className="truncate font-medium after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:rounded-md focus-visible:after:ring-2 focus-visible:after:ring-ring"
        >
          {skill.title}
        </Link>
        <p className="line-clamp-1 text-[13px] text-muted-foreground">{skill.description}</p>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <KindBadge kind={skill.kind} />
        {skill.published_version == null ? (
          <StatusBadge tone="warning">{t("Yayınlanmadı")}</StatusBadge>
        ) : skill.has_unpublished_changes ? (
          <StatusBadge tone="warning">
            {t("v{{version}} · değişiklik var", { version: skill.published_version })}
          </StatusBadge>
        ) : (
          <StatusBadge tone="success">{t("Yayında: v{{version}}", { version: skill.published_version })}</StatusBadge>
        )}
      </div>
      <span className="w-full text-xs text-muted-foreground sm:w-auto">
        <code>{skill.slug}</code> · {formatDateTime(skill.changed_at)}
      </span>
    </li>
  )
}

function PlatformSkills() {
  const { t } = useTranslation()
  const skills = usePlatformSkills()
  if (skills.isPending) return <LoadingSkeleton rows={4} />
  if (skills.isError) return <ErrorState error={skills.error} onRetry={() => void skills.refetch()} />
  const tasks = skills.data.filter((s) => s.kind === "gorev")
  const formats = skills.data.filter((s) => s.kind === "bicim")
  return (
    <div className="flex flex-col gap-6">
      <PlatformGroup
        title={t("Görev skill'leri")}
        body={t("Bir işin nasıl yapılacağını anlatır; asistan yalnızca gerektiğinde yükler.")}
        skills={tasks}
      />
      <PlatformGroup
        title={t("Biçim skill'leri")}
        body={t("Kısa üslup yönergesi; seçilince asistanın talimatına her zaman eklenir.")}
        skills={formats}
      />
    </div>
  )
}

function PlatformGroup({ title, body, skills }: { title: string; body: string; skills: PlatformSkill[] }) {
  return (
    <section className="flex flex-col gap-3">
      <div>
        <h2 className="text-base font-semibold">{title}</h2>
        <p className="text-sm text-muted-foreground">{body}</p>
      </div>
      <ul className="grid gap-3 lg:grid-cols-2">
        {skills.map((s) => (
          <PlatformSkillCard key={s.slug} skill={s} />
        ))}
      </ul>
    </section>
  )
}

function PlatformSkillCard({ skill }: { skill: PlatformSkill }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const bodyId = `platform-skill-${skill.slug}`
  return (
    <li className="flex flex-col gap-2 rounded-xl border bg-card p-4 shadow-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{skill.name}</span>
        <KindBadge kind={skill.kind} />
        {skill.category && skill.category !== (skill.kind === "gorev" ? t("Görev") : t("Biçim")) && (
          <StatusBadge tone="neutral">{skill.category}</StatusBadge>
        )}
        <span className="ml-auto text-xs text-muted-foreground">v{skill.version}</span>
      </div>
      <p className="text-[13px] text-muted-foreground">{skill.description}</p>
      {skill.files.length > 0 && (
        <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <FileTextIcon aria-hidden className="size-3.5" />
          {skill.files.join(" · ")}
        </p>
      )}
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="self-start"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen((v) => !v)}
      >
        <ChevronDownIcon aria-hidden className={cn("transition-transform", open && "rotate-180")} />
        {open ? t("Yönergeyi gizle") : t("Yönergeyi oku")}
      </Button>
      {open && (
        <pre
          id={bodyId}
          className="max-h-80 overflow-auto rounded-lg border bg-muted/30 p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap"
        >
          {skill.body}
        </pre>
      )}
    </li>
  )
}
