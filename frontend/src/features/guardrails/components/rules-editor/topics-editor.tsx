/** Yasak konular: doğal dille yazılır, koruma modeli konuyu anlamına göre yakalar; tabandakiler salt okunur. */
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

type Draft = { label: string; description: string; sides: Side[]; action: RuleAction }
const EMPTY: Draft = { label: "", description: "", sides: ["input", "output"], action: "block" }
const squash = (s: string) => s.trim().split(/\s+/).filter(Boolean).join(" ")

export function TopicsEditor({
  topics,
  floorTopics = [],
  max,
  onChange,
  canManage,
  error: listError,
}: {
  topics: GuardTopic[]
  floorTopics?: GuardTopic[]
  max: number
  onChange: (next: GuardTopic[]) => void
  canManage: boolean
  error?: string
}) {
  const { t } = useTranslation()
  const [draft, setDraft] = useState<Draft>(EMPTY)
  const [error, setError] = useState<{ label?: string; description?: string }>({})
  const full = topics.length >= max

  function add() {
    const label = squash(draft.label)
    const description = squash(draft.description)
    const next = {
      label:
        label.length < TOPIC_LABEL.min || label.length > TOPIC_LABEL.max
          ? t("Konu adı {{min}}–{{max}} karakter olmalı.", TOPIC_LABEL)
          : undefined,
      description:
        description.length < TOPIC_TEXT.min || description.length > TOPIC_TEXT.max
          ? t("Konu tanımı {{min}}–{{max}} karakter olmalı.", TOPIC_TEXT)
          : undefined,
    }
    setError(next)
    if (next.label || next.description || draft.sides.length === 0) return
    onChange([...topics, { id: newTopicId(), label, description, sides: draft.sides, action: draft.action }])
    setDraft(EMPTY)
  }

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
                options={ruleActionValues}
                labels={RULE_ACTION}
                label={t("{{name}} eylemi", { name: topic.label })}
                disabled={!canManage}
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
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <fieldset className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <legend className="sr-only">{t("Nerede denetlensin")}</legend>
              {sideValues.map((side) => (
                <label key={side} className="flex min-h-6 items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="size-4 accent-primary"
                    checked={draft.sides.includes(side)}
                    onChange={(e) => toggleSide(side, e.target.checked)}
                  />
                  {t(SIDE[side])}
                </label>
              ))}
            </fieldset>
            <div className="ml-auto flex items-center gap-2">
              <ChoiceSelect
                value={draft.action}
                options={ruleActionValues}
                labels={RULE_ACTION}
                label={t("Yeni konunun eylemi")}
                onChange={(action) => setDraft({ ...draft, action })}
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
      </span>
      {children}
    </li>
  )
}
