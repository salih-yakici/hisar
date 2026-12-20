/** Yetenekler › Skill'ler bölümü: görev ve biçim skill'leri; bağlı sistemin önerdikleri üstte (ADR-045). */
import { Controller, useWatch } from "react-hook-form"
import { SparklesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useMcpConnections, useSkills } from "@/features/assistants/hooks/use-assistants"
import { CapabilitySection, ToggleCard } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"

export function SkillsSection({ form }: { form: Form }) {
  const skills = useSkills()
  const { errors } = form.formState
  const { t } = useTranslation()
  const chosenSkills = useWatch({ control: form.control, name: "skills" })
  const chosenMcp = useWatch({ control: form.control, name: "mcp" })
  const connections = useMcpConnections()
  // Bağlantı kartının önerdiği skill'ler (ADR-045): seçili bağlantılar → katalog kartı → önerilen
  const cards = new Set(
    (connections.data ?? []).filter((c) => chosenMcp.includes(c.slug)).map((c) => c.catalog_slug ?? "")
  )
  const suggested = (s: { suggested_for: string[] }) => s.suggested_for.some((c) => cards.has(c))
  const all = [...(skills.data ?? [])].sort((a, b) => Number(suggested(b)) - Number(suggested(a)))
  const groups = [
    {
      kind: "task",
      title: t("Görev"),
      help: t("Bir işin nasıl yapılacağı; asistan gerektiğinde yükler."),
      list: all.filter((s) => s.kind === "task"),
    },
    {
      kind: "format",
      title: t("Biçim"),
      help: t("Üslup yönergesi; talimata her zaman eklenir."),
      list: all.filter((s) => s.kind === "format"),
    },
  ]
  const known = new Set(all.map((s) => s.slug))
  const missing = skills.isSuccess ? chosenSkills.filter((s) => !known.has(s)) : []
  return (
    <CapabilitySection
      id="capability-skill"
      icon={SparklesIcon}
      title={t("Skill'ler")}
      selected={chosenSkills.length}
      total={skills.data?.length}
      error={errors.skills?.message}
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
              {groups
                .filter((g) => g.list.length > 0)
                .map((g) => (
                  <div key={g.kind} className="flex flex-col gap-2">
                    <span className="flex flex-wrap items-baseline gap-2">
                      <span className="font-mono text-2xs font-medium tracking-widest text-muted-foreground uppercase">
                        {g.title}
                      </span>
                      <span className="text-xs text-muted-foreground">{g.help}</span>
                    </span>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {g.list.map((s) => (
                        <ToggleCard
                          key={s.slug}
                          checked={field.value.includes(s.slug)}
                          onChange={(on) =>
                            field.onChange(on ? [...field.value, s.slug] : field.value.filter((v) => v !== s.slug))
                          }
                          title={s.name}
                          body={s.description}
                          badges={
                            <>
                              {suggested(s) && <StatusBadge tone="success">{t("Önerilen")}</StatusBadge>}
                              {s.source === "org" && (
                                <StatusBadge tone="neutral">
                                  {t("Kurum · v{{version}}", { version: s.version })}
                                </StatusBadge>
                              )}
                            </>
                          }
                        />
                      ))}
                    </div>
                  </div>
                ))}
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
