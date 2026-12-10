/** Yasak konular: doğal dille yazılır, koruma modeli konuyu anlamına göre yakalar; tabandakiler salt okunur. Profilde
 * "Yönlendir" (KYR): yalnızca kullanıcı mesajında, asistana kurumun talimatıyla; tabanda yok (taban talimat eklemez). */
import { useState } from "react"
import { PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { ruleActionValues, sideValues } from "@/lib/api-types.gen"
import { formatNumber } from "@/lib/format"
import { RULE_ACTION, SIDE } from "../../labels"
import { newTopicId } from "../../rules"
import { TOPIC_LABEL, TOPIC_TEXT } from "../../schemas"
import type { GuardTopic, RuleAction, Side } from "../../types"
import { ChoiceSelect } from "./choice-select"
import { FloorLock } from "./floor-lock"

type Draft = { label: string; description: string; sides: Side[]; action: RuleAction; instruction: string }
const EMPTY: Draft = { label: "", description: "", sides: ["input", "output"], action: "block", instruction: "" }
const squash = (s: string) => s.trim().split(/\s+/).filter(Boolean).join(" ")

/** Yönlendirme yalnızca kullanıcı mesajında çalışır (sunucuyla aynı kural, `domain/policy.py`). */
const REDIRECT = "redirect" satisfies RuleAction
const REDIRECT_SIDES: Side[] = ["input"]
const FLOOR_ACTIONS = ruleActionValues.filter((a) => a !== REDIRECT)
/** Kayıtlı konu yönlendirmeye geçebilir mi: yalnızca kullanıcı mesajında ve talimatı varsa. */
const canRedirect = (topic: GuardTopic) => topic.sides.length === 1 && topic.sides[0] === "input" && !!topic.instruction

export function TopicsEditor({
  topics,
  floorTopics = [],
  max,
  onChange,
  canManage,
  error: listError,
  target = "profile",
}: {
  topics: GuardTopic[]
  floorTopics?: GuardTopic[]
  max: number
  onChange: (next: GuardTopic[]) => void
  canManage: boolean
  error?: string
  /** Düzenlenen kural kümesi: tabanda Yönlendir seçeneği yok */
  target?: "profile" | "floor"
}) {
  const { t } = useTranslation()
  const [draft, setDraft] = useState<Draft>(EMPTY)
  const [error, setError] = useState<{ label?: string; description?: string; instruction?: string }>({})
  const full = topics.length >= max
  const actions = target === "floor" ? FLOOR_ACTIONS : ruleActionValues
  const redirect = draft.action === REDIRECT

  function add() {
    const label = squash(draft.label)
    const description = squash(draft.description)
    const instruction = squash(draft.instruction)
    const next = {
      label:
        label.length < TOPIC_LABEL.min || label.length > TOPIC_LABEL.max
          ? t("Konu adı {{min}}–{{max}} karakter olmalı.", TOPIC_LABEL)
          : undefined,
      description:
        description.length < TOPIC_TEXT.min || description.length > TOPIC_TEXT.max
          ? t("Konu tanımı {{min}}–{{max}} karakter olmalı.", TOPIC_TEXT)
          : undefined,
      instruction:
        redirect && (instruction.length < TOPIC_TEXT.min || instruction.length > TOPIC_TEXT.max)
          ? t("Talimat {{min}}–{{max}} karakter olmalı.", TOPIC_TEXT)
          : undefined,
    }
    setError(next)
    if (next.label || next.description || next.instruction || draft.sides.length === 0) return
    const topic: GuardTopic = redirect
      ? { id: newTopicId(), label, description, sides: REDIRECT_SIDES, action: draft.action, instruction }
      : { id: newTopicId(), label, description, sides: draft.sides, action: draft.action }
    onChange([...topics, topic])
    setDraft(EMPTY)
  }

  // Yönlendir seçilince taraf kullanıcı mesajına kilitlenir; başka eyleme dönünce iki taraf yeniden seçilebilir
  const setAction = (action: RuleAction) =>
    setDraft((d) => ({ ...d, action, sides: action === REDIRECT ? REDIRECT_SIDES : d.sides }))

  const toggleSide = (side: Side, on: boolean) =>
    setDraft((d) => ({ ...d, sides: on ? [...d.sides, side] : d.sides.filter((s) => s !== side) }))

  return (
    <section aria-labelledby="guard-topics" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 id="guard-topics" className="text-base font-semibold">
            {t("Yasak konular")}
          </h3>
          <p className="text-sm text-muted-foreground">
            {t("Doğal dille yaz; koruma modeli konuyu anlamına göre yakalar.")}
          </p>
        </div>
        <span className="text-xs text-muted-foreground tabular-nums">
          {t("{{count}} / {{max}}", { count: formatNumber(topics.length), max: formatNumber(max) })}
        </span>
      </div>
      {(floorTopics.length > 0 || topics.length > 0) && (
        <ul className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Yasak konular")}>
          {floorTopics.map((topic) => (
            <TopicRow key={`floor-${topic.id}`} topic={topic}>
              <StatusBadge tone={topic.action === "block" ? "danger" : "neutral"}>
                {t(RULE_ACTION[topic.action])}
              </StatusBadge>
              <FloorLock />
            </TopicRow>
          ))}
          {topics.map((topic, i) => (
            <TopicRow key={topic.id} topic={topic}>
              <ChoiceSelect
                value={topic.action}
                options={actions}
                labels={RULE_ACTION}
                label={t("{{name}} eylemi", { name: topic.label })}
                disabled={!canManage}
                below={(o) => o === REDIRECT && !canRedirect(topic)}
                onChange={(action) => onChange(topics.map((x, j) => (j === i ? { ...x, action } : x)))}
              />
              {canManage && (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={t("{{name}} konusunu sil", { name: topic.label })}
                  onClick={() => onChange(topics.filter((_, j) => j !== i))}
                >
                  <Trash2Icon aria-hidden />
                </Button>
              )}
            </TopicRow>
          ))}
        </ul>
      )}
      {listError && <p className="text-xs text-destructive">{listError}</p>}
      {canManage && (
        <div className="flex flex-col gap-3 rounded-lg bg-secondary/50 p-4">
          <FormField id="topic-label" label={t("Konu adı")} error={error.label}>
            {(aria) => (
              <Input
                id="topic-label"
                {...aria}
                value={draft.label}
                maxLength={TOPIC_LABEL.max}
                placeholder={t("Rakip firmaların fiyatları")}
                onChange={(e) => setDraft({ ...draft, label: e.target.value })}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault()
                    add()
                  }
                }}
              />
            )}
          </FormField>
          <FormField
            id="topic-text"
            label={t("Tanım")}
            error={error.description}
            help={t("Modelin neyi yakalayacağını bir iki cümleyle anlat.")}
          >
            {(aria) => (
              <Textarea
                id="topic-text"
                {...aria}
                rows={2}
                value={draft.description}
                maxLength={TOPIC_TEXT.max}
                placeholder={t("Rakip firmaların ürün fiyatlarını sorma ya da karşılaştırma isteği.")}
                onChange={(e) => setDraft({ ...draft, description: e.target.value })}
              />
            )}
          </FormField>
          {redirect && (
            <FormField
              id="topic-instruction"
              label={t("Asistana talimat")}
              error={error.instruction}
              help={t(
                "Konu yakalanınca mesaj engellenmez; bu talimat o cevap için asistana kurumun talimatı olarak eklenir, asistan kendi cümleleriyle cevap verir. Yalnızca kullanıcı mesajında çalışır."
              )}
            >
              {(aria) => (
                <Textarea
                  id="topic-instruction"
                  {...aria}
                  rows={2}
                  value={draft.instruction}
                  maxLength={TOPIC_TEXT.max}
                  placeholder={t(
                    'Örn. Kullanıcıya unvanla hitap etme; "Size bu şekilde hitap edemiyorum" de ve sorusuna yardım etmeyi sürdür.'
                  )}
                  onChange={(e) => setDraft({ ...draft, instruction: e.target.value })}
                />
              )}
            </FormField>
          )}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <fieldset
              className="flex flex-wrap items-center gap-x-4 gap-y-2"
              aria-describedby={redirect ? "topic-redirect-side" : undefined}
            >
              <legend className="sr-only">{t("Nerede denetlensin")}</legend>
              {(redirect ? REDIRECT_SIDES : sideValues).map((side) => (
                <label key={side} className="flex min-h-6 items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="size-4 accent-primary"
                    checked={draft.sides.includes(side)}
                    disabled={redirect}
                    onChange={(e) => toggleSide(side, e.target.checked)}
                  />
                  {t(SIDE[side])}
                </label>
              ))}
              {redirect && (
                <span id="topic-redirect-side" className="text-xs text-muted-foreground">
                  {t("Yönlendirme yalnızca kullanıcı mesajında çalışır.")}
                </span>
              )}
            </fieldset>
            <div className="ml-auto flex items-center gap-2">
              <ChoiceSelect
                value={draft.action}
                options={actions}
                labels={RULE_ACTION}
                label={t("Yeni konunun eylemi")}
                onChange={setAction}
              />
              <Button type="button" variant="outline" onClick={add} disabled={full || draft.sides.length === 0}>
                <PlusIcon aria-hidden /> {t("Konu ekle")}
              </Button>
            </div>
          </div>
          {full && (
            <p className="text-xs text-muted-foreground">
              {t("En fazla {{max}} yasak konu.", { max: formatNumber(max) })}
            </p>
          )}
        </div>
      )}
    </section>
  )
}

function TopicRow({ topic, children }: { topic: GuardTopic; children: React.ReactNode }) {
  const { t } = useTranslation()
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5">
      <span className="flex min-w-0 flex-1 basis-48 flex-col gap-0.5">
        <span className="text-sm font-medium break-words">{topic.label}</span>
        <span className="text-xs break-words text-muted-foreground">{topic.description}</span>
        <span className="text-xs text-muted-foreground">{topic.sides.map((s) => t(SIDE[s])).join(" · ")}</span>
        {topic.action === REDIRECT && topic.instruction && (
          <span className="text-xs break-words text-muted-foreground">
            <span className="font-medium text-foreground">{t("Asistana talimat")}</span>
            <span aria-hidden> · </span>
            {topic.instruction}
          </span>
        )}
      </span>
      {children}
    </li>
  )
}
