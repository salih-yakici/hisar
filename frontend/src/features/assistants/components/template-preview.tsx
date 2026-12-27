import type { ReactNode } from "react"
import {
  BriefcaseIcon,
  FileTextIcon,
  HeadsetIcon,
  KanbanIcon,
  LandmarkIcon,
  LayoutTemplateIcon,
  MonitorCogIcon,
  ScaleIcon,
  ShieldCheckIcon,
  UsersIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { StatusBadge } from "@/components/shared/status-badge"
import { formatDate } from "@/lib/format"
import { isNewTemplate } from "../templates"
import { TOOLS } from "@/lib/builtin-tools"
import type { Template } from "../types"

const toolLabel = (name: string) => TOOLS.find((x) => x.name === name)?.label ?? name

/** Skill kısa adı → görünen ad; verilmezse kısa ad (operatör konsolunda kurum skill listesi yok). */
export type SkillName = (slug: string) => string
const sameName: SkillName = (slug) => slug

/** Kategori simgesi (resim yok, SGT); kategori katalog verisinden, bilinmeyende genel simge. */
const ICON = "size-5"
const CATEGORY_ICONS: Record<string, ReactNode> = {
  Finans: <LandmarkIcon className={ICON} />,
  Genel: <FileTextIcon className={ICON} />,
  Güvenlik: <ShieldCheckIcon className={ICON} />,
  Hukuk: <ScaleIcon className={ICON} />,
  IT: <MonitorCogIcon className={ICON} />,
  "İnsan kaynakları": <UsersIcon className={ICON} />,
  "Müşteri hizmetleri": <HeadsetIcon className={ICON} />,
  Ofis: <BriefcaseIcon className={ICON} />,
  "Proje yönetimi": <KanbanIcon className={ICON} />,
}

/** Kategori simgesi kutusu (kart ve panel başlığı). */
export function TemplateIcon({ category, className }: { category: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-10 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground",
        className
      )}
    >
      {CATEGORY_ICONS[category] ?? <LayoutTemplateIcon className={ICON} />}
    </span>
  )
}

/** Doğrulanmış / Önizleme ve operatör şablonunun "Yeni" rozeti. */
export function TemplateBadges({ template: tpl }: { template: Template }) {
  const { t } = useTranslation()
  return (
    <>
      <StatusBadge tone={tpl.verified ? "success" : "neutral"}>
        {tpl.verified ? t("Doğrulanmış") : t("Önizleme")}
      </StatusBadge>
      {isNewTemplate(tpl) && <StatusBadge tone="success">{t("Yeni")}</StatusBadge>}
    </>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2.5">
      <h3 className="font-mono text-2xs font-medium tracking-widest text-muted-foreground uppercase">{title}</h3>
      {children}
    </section>
  )
}

function Chips({ items }: { items: string[] }) {
  return (
    <ul className="flex flex-wrap gap-1.5">
      {items.map((x) => (
        <li key={x} className="rounded-full border bg-card px-2.5 py-px text-xs">
          {x}
        </li>
      ))}
    </ul>
  )
}

/**
 * Şablonun ayrıntısı (sağ panel ve operatör önizlemesi): nasıl çalışır, hangi verilerle, yetenekler ve araçlar, bütün
 * örnek sorular, değerlendirme. Açıklama ve başlık çağıranda.
 */
export function TemplateDetails({
  template: tpl,
  skillName = sameName,
}: {
  template: Template
  skillName?: SkillName
}) {
  const { t } = useTranslation()
  const d = tpl.definition
  const steps = tpl.how_it_works ?? []
  const skills = (d.skills ?? []).map(skillName)
  const tools = d.tools.map((x) => t(toolLabel(x)))
  if (d.browser) tools.push(t("İnternet"))
  if (d.code_exec) tools.push(t("Kod çalıştırma"))
  return (
    <>
      {steps.length > 0 && (
        <Section title={t("Nasıl çalışır")}>
          <ol className="flex flex-col gap-2.5">
            {steps.map((s, i) => (
              <li key={`${i}-${s.text}`} className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-2.5 text-label">
                <span
                  aria-hidden
                  className={cn(
                    "flex size-6 items-center justify-center rounded-full text-xs font-semibold",
                    s.optional ? "bg-secondary text-muted-foreground" : "bg-accent text-accent-foreground"
                  )}
                >
                  {i + 1}
                </span>
                <span className="flex flex-col">
                  <span>
                    {s.text}
                    {s.optional && <span className="ml-1.5 text-xs text-muted-foreground">{t("(isteğe bağlı)")}</span>}
                  </span>
                  {s.note && <span className="text-xs text-muted-foreground">{s.note}</span>}
                </span>
              </li>
            ))}
          </ol>
        </Section>
      )}
      {(tpl.document_types.length > 0 || tpl.data_note) && (
        <Section title={t("Hangi verilerle çalışır")}>
          {tpl.document_types.length > 0 && <Chips items={tpl.document_types} />}
          {tpl.data_note && <p className="text-label text-muted-foreground">{tpl.data_note}</p>}
        </Section>
      )}
      {(skills.length > 0 || tools.length > 0) && (
        <Section title={t("Kullandığı yetenekler")}>
          {skills.length > 0 && <Chips items={skills} />}
          {tools.length > 0 && (
            <p className="text-label text-muted-foreground">{t("Araçlar: {{tools}}", { tools: tools.join(", ") })}</p>
          )}
        </Section>
      )}
      {tpl.example_questions.length > 0 && (
        <Section title={t("Örnek sorular")}>
          <ul className="flex flex-col gap-1.5">
            {tpl.example_questions.map((q) => (
              <li key={q} className="rounded-lg bg-secondary px-3 py-2 text-label break-words">
                “{q}”
              </li>
            ))}
          </ul>
        </Section>
      )}
      {tpl.evaluation && (
        <Section title={t("Değerlendirme")}>
          <p className="text-label">
            {t("{{passed}}/{{total}} senaryo · {{date}}", {
              passed: tpl.evaluation.passed,
              total: tpl.evaluation.total,
              date: formatDate(tpl.evaluation.date),
            })}
          </p>
        </Section>
      )}
    </>
  )
}

/** Eylemsiz önizleme: operatör konsolu taslağı bununla gösterir (SK, rotadan); kurumun panelde göreceği içerik. */
export function TemplatePreview({ template: tpl }: { template: Template }) {
  const { t } = useTranslation()
  return (
    <article
      aria-label={t("{{name}} önizlemesi", { name: tpl.name })}
      className="flex flex-col gap-6 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-3">
        <TemplateIcon category={tpl.category} />
        <div className="flex min-w-0 flex-1 flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge tone="neutral">{tpl.category}</StatusBadge>
            <TemplateBadges template={tpl} />
          </div>
          <h3 className="text-card-title font-semibold">{tpl.name}</h3>
        </div>
      </div>
      <p className="text-sm">{tpl.description}</p>
      <TemplateDetails template={tpl} />
    </article>
  )
}
