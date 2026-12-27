/** Alt asistanlar (ADR-047; ATA): başka asistana sorma ve işi alt görevlere bölme tek bölümde. */
import { useState } from "react"
import { Controller, useWatch } from "react-hook-form"
import { UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { StatusBadge } from "@/components/shared/status-badge"
import { Input } from "@/components/ui/input"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { type Definition, hasDefinition } from "@/features/assistants/types"
import {
  CapabilitySection,
  CheckRow,
  RowGroup,
  SearchField,
  ToggleCard,
  matchesQuery,
} from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { compareText } from "@/lib/format"
import { writableSystems } from "@/features/assistants/write-connections"

/**
 * Alt asistanlar (ADR-047, ADR-054): kurumun yayınlanmış başka asistanlarına soru sorar ya da iş verir (asistan
 * araç olarak). Alt asistanın yazma işlemi bu sohbette onaya gelir; alt asistanın da alt asistanı olabilir (en çok
 * iki seviye); aynı turda birden çok asistana sorulabilir. Harcama aynı anahtara. Seçim sınırı kurumdan
 * (`delegates_per_assistant`); iki yönlü bağ ve geçersiz seçim sunucunun kuralı, hatası bu bölümde (K3). Aynı bölümde
 * "İşi alt görevlere böl" (K2).
 */
export function DelegatesCard({ form, self }: { form: Form; self?: string }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const max = limits.delegates_per_assistant
  const assistants = useAssistants()
  const [chosen, subtasks] = useWatch({ control: form.control, name: ["delegates", "subtasks"] })
  const [query, setQuery] = useState("")
  // Açılıştaki seçim üstte; işaretleyince satır yer değiştirmez
  const [pinned] = useState(() => new Set(chosen.map((d) => d.assistant)))
  const options = (assistants.data ?? [])
    .filter((a) => a.slug !== self && a.published_version != null)
    .sort((a, b) => Number(pinned.has(b.slug)) - Number(pinned.has(a.slug)) || compareText(a.name, b.name))
  const hits = options.filter((a) => matchesQuery(query, a.name, a.description ?? ""))
  // Seçili olan aramada da görünür (ne zaman sorulacağı yazılı kalır)
  const shown = options.filter((a) => chosen.some((d) => d.assistant === a.slug) || hits.includes(a))
  const full = chosen.length >= max
  const error = form.formState.errors.delegates
  const message = error?.message ?? (Array.isArray(error) ? error.find(Boolean)?.when?.message : undefined)
  const nameOf = (slug: string) => (assistants.data ?? []).find((a) => a.slug === slug)?.name ?? slug
  const names = chosen.map((d) => nameOf(d.assistant))
  const summary = [names.join(", "), subtasks ? t("alt görevlere böler") : ""].filter(Boolean).join(" · ")
  return (
    <CapabilitySection
      id="wz-sub-assistant"
      icon={UsersIcon}
      title={t("Alt asistanlar")}
      summary={summary || t("Seçilmedi")}
      count={`${chosen.length}/${max}`}
      error={message ? t(message) : undefined}
      invalid={!!form.formState.errors.subtasks}
    >
      <div className="flex flex-col gap-5">
        <RowGroup id="wz-sub-ask" title={t("Başka asistana sor")}>
          <Controller
            control={form.control}
            name="delegates"
            render={({ field }) => (
              <div className="flex flex-col gap-3">
                <p className="text-label text-muted-foreground">
                  {t(
                    "Asistan, gerektiğinde kurumunun başka bir asistanına soru sorar ya da iş verir ve cevabını kullanır (ör. İK asistanı politika sorularını Politika asistanına sorar). Birden çok asistana aynı anda sorabilir. Alt asistanın yazma işlemleri bu sohbette senin onayına gelir; alt asistan da kendi alt asistanlarına sorabilir (en çok iki seviye). En fazla {{max}}.",
                    { max }
                  )}
                </p>
                {options.length === 0 ? (
                  <p className="text-label text-muted-foreground">
                    {t("Seçilebilecek yayınlanmış başka asistan yok.")}
                  </p>
                ) : (
                  <>
                    <SearchField
                      label={t("Asistanlarda ara")}
                      placeholder={t("Asistan adı ya da konusu")}
                      value={query}
                      onChange={setQuery}
                    />
                    {shown.map((a) => {
                      const index = field.value.findIndex((d) => d.assistant === a.slug)
                      const on = index >= 0
                      return (
                        <CheckRow
                          key={a.slug}
                          id={`wz-alt-pick-${a.slug}`}
                          title={a.name}
                          help={a.description ?? ""}
                          checked={on}
                          disabled={!on && full}
                          badges={!on && full && <StatusBadge tone="neutral">{t("Sınır doldu")}</StatusBadge>}
                          onChange={(next) =>
                            field.onChange(
                              next
                                ? [...field.value, { assistant: a.slug, when: a.description ?? "" }]
                                : field.value.filter((d) => d.assistant !== a.slug)
                            )
                          }
                        >
                          {hasDefinition(a) && <DelegateFacts assistant={a} self={self} />}
                          {on && (
                            <div className="flex flex-col gap-1">
                              <label htmlFor={`wz-alt-${a.slug}`} className="text-xs text-muted-foreground">
                                {t("Ne zaman sorulsun?")}
                              </label>
                              <Input
                                id={`wz-alt-${a.slug}`}
                                value={field.value[index].when}
                                maxLength={300}
                                placeholder={t("ör. İzin, yan haklar ve çalışma saatleri politikası soruları")}
                                onChange={(e) =>
                                  field.onChange(
                                    field.value.map((d, j) => (j === index ? { ...d, when: e.target.value } : d))
                                  )
                                }
                              />
                            </div>
                          )}
                        </CheckRow>
                      )
                    })}
                    {hits.length === 0 && (
                      <p className="text-sm text-muted-foreground">
                        {t(
                          "“{{query}}” ile eşleşen yayınlanmış asistan yok. Alt asistan olacak asistanı önce yayınla.",
                          {
                            query: query.trim(),
                          }
                        )}
                      </p>
                    )}
                  </>
                )}
              </div>
            )}
          />
        </RowGroup>
        <RowGroup id="wz-sub-tasks" title={t("Alt görevler")}>
          <Controller
            control={form.control}
            name="subtasks"
            render={({ field }) => (
              <ToggleCard
                checked={field.value}
                onChange={field.onChange}
                title={t("İşi alt görevlere böl")}
                body={t(
                  "Çok adımlı işte büyük parçaları ayrı alt ajanlara verir; her alt ajan yalnızca skill'inin izin verdiği araçları görür. Bağlı sistemde kayıt açma gibi tek yazma işini asistan kendisi yapar ve her yazma onay kartıyla sorulur (otonom görevlerde kurum kuralına göre). Tarayıcıda yazma alt görevde yapılır."
                )}
              />
            )}
          />
        </RowGroup>
      </div>
    </CapabilitySection>
  )
}
/** Alt asistanın kendi yetenekleri (bilgi): onaylı yazma ve onun alt asistanları (ikinci seviye). */
function DelegateFacts({ assistant: a, self }: { assistant: { definition: Definition; name: string }; self?: string }) {
  const { t } = useTranslation()
  const own = (a.definition.delegates ?? []).map((d) => d.assistant).filter((s) => s !== self)
  const writes = writableSystems(a.definition).length > 0
  if (!own.length && !writes) return null
  return (
    <p className="text-xs break-words text-muted-foreground">
      {[
        writes ? t("Onaylı yazma açık: yazma işlemleri onayına gelir") : null,
        own.length ? t("Kendi alt asistanları: {{names}}", { names: own.join(", ") }) : null,
      ]
        .filter(Boolean)
        .join(" · ")}
    </p>
  )
}
