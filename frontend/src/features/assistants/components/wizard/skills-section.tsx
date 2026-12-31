/** Yetenekler › Skill'ler bölümü (ATA): ad, açıklama ve kategoriyle arama; Görev / Biçim gruplu, tek satır. Bölüm
 * açıldığında seçili olanlar, sonra bağlı sistemin önerdikleri (ADR-045) üstte; sıra tıklamayla kaymaz. */
import { useState } from "react"
import { Controller, useWatch } from "react-hook-form"
import { SparklesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useMcpConnections, useSkills } from "@/features/assistants/hooks/use-assistants"
import type { Skill } from "@/features/assistants/types"
import {
  CapabilitySection,
  CheckRow,
  SearchField,
  matchesQuery,
} from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"
import { compareText } from "@/lib/format"

export function SkillsSection({ form }: { form: Form }) {
  const skills = useSkills()
  const { errors } = form.formState
  const { t } = useTranslation()
  const chosenSkills = useWatch({ control: form.control, name: "skills" })
  const chosenMcp = useWatch({ control: form.control, name: "mcp" })
  const connections = useMcpConnections()
  const [query, setQuery] = useState("")
  // Açılıştaki seçim: seçilen üstte, ama kutucuk işaretlenince satır yer değiştirmez
  const [pinned] = useState(() => new Set(chosenSkills))
  // Bağlantı kartının önerdiği skill'ler (ADR-045): seçili bağlantılar → katalog kartı → önerilen
  const cards = new Set(
    (connections.data ?? []).filter((c) => chosenMcp.includes(c.slug)).map((c) => c.catalog_slug ?? "")
  )
  const suggested = (s: { suggested_for: string[] }) => s.suggested_for.some((c) => cards.has(c))
  const rank = (s: Skill) => (pinned.has(s.slug) ? 0 : suggested(s) ? 1 : 2)
  const all = skills.data ?? []
  const shown = all
    .filter((s) => matchesQuery(query, s.name, s.description, s.category))
    .sort((a, b) => rank(a) - rank(b) || compareText(a.name, b.name))
  const groups = [
    {
      kind: "task",
      title: t("Görev"),
      help: t("Bir işin nasıl yapılacağı; asistan gerektiğinde yükler."),
      list: shown.filter((s) => s.kind === "task"),
    },
    {
      kind: "format",
      title: t("Biçim"),
      help: t("Üslup yönergesi; talimata her zaman eklenir."),
      list: shown.filter((s) => s.kind === "format"),
    },
  ]
  const known = new Map(all.map((s) => [s.slug, s.name]))
  const missing = skills.isSuccess ? chosenSkills.filter((s) => !known.has(s)) : []
  const names = chosenSkills.map((s) => known.get(s) ?? s)
  return (
    <CapabilitySection
      id="capability-skill"
      icon={SparklesIcon}
      title={t("Skill'ler")}
      summary={names.length ? names.join(", ") : t("Seçilmedi")}
      count={String(chosenSkills.length)}
      error={errors.skills?.message}
      attention={missing.length > 0}
    >
      {skills.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : skills.isError ? (
        <InlineError error={skills.error} />
      ) : (
        <Controller
          control={form.control}
          name="skills"
          render={({ field }) => (
            <div className="flex flex-col gap-4">
              {missing.length > 0 && (
                <InlineError className="flex flex-wrap items-center gap-2 text-label">
                  {t("Artık bulunmayan skill seçili: {{names}}.", { names: missing.join(", ") })}
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => field.onChange(field.value.filter((v) => known.has(v)))}
                  >
                    {t("Seçimden çıkar")}
                  </Button>
                </InlineError>
              )}
              <div className="flex flex-col gap-1.5">
                <SearchField
                  label={t("Skill'lerde ara")}
                  placeholder={t("Ad, açıklama ya da kategoriyle ara")}
                  value={query}
                  onChange={setQuery}
                />
                <span aria-live="polite" className="text-xs text-muted-foreground">
                  {query.trim() ? t("{{count}} sonuç", { count: shown.length }) : ""}
                </span>
              </div>
              {groups
                .filter((g) => g.list.length > 0)
                .map((g) => (
                  <div
                    key={g.kind}
                    role="group"
                    aria-labelledby={`wz-skills-${g.kind}`}
                    className="flex flex-col gap-2"
                  >
                    <span className="flex flex-wrap items-baseline gap-2">
                      <span
                        id={`wz-skills-${g.kind}`}
                        className="font-mono text-2xs font-medium tracking-widest text-muted-foreground uppercase"
                      >
                        {g.title}
                      </span>
                      <span className="text-xs text-muted-foreground">{g.help}</span>
                    </span>
                    {g.list.map((s) => (
                      <CheckRow
                        key={s.slug}
                        id={`wz-skill-${s.slug}`}
                        checked={field.value.includes(s.slug)}
                        onChange={(on) =>
                          field.onChange(on ? [...field.value, s.slug] : field.value.filter((v) => v !== s.slug))
                        }
                        title={s.name}
                        help={s.description}
                        clampHelp
                        badges={
                          <>
                            {suggested(s) && <StatusBadge tone="success">{t("Önerilen")}</StatusBadge>}
                            {s.source === "org" && (
                              <StatusBadge tone="neutral">
                                {t("Kurum · v{{version}}", { version: s.version })}
                              </StatusBadge>
                            )}
                            {s.category && <StatusBadge tone="neutral">{s.category}</StatusBadge>}
                          </>
                        }
                      />
                    ))}
                  </div>
                ))}
              {shown.length === 0 && query.trim() !== "" && (
                <p className="text-sm text-muted-foreground">
                  {t("“{{query}}” ile eşleşen skill yok. Ad, açıklama ya da kategoriyle ara.", { query: query.trim() })}
                </p>
              )}
              <p className="text-xs text-muted-foreground">
                {t("Kurumuna özel skill'leri Skill'ler sayfasında yazıp yayınlarsın.")}
              </p>
            </div>
          )}
        />
      )}
    </CapabilitySection>
  )
}
