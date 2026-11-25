/** Kuralı dene: örnek argümanla hangi kuralın uygulanacağını gösterir (kaydetmez). */
import { useId, useState } from "react"
import { FlaskConicalIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { isRecord, oneOf } from "@/lib/lookup"
import { useTestRules } from "../../hooks/use-mcp"
import type { RuleChannel, ToolRuleInput, ToolRuleTestResult } from "../../types"
import { EFFECTS, CHANNELS, CHANNEL_NAMES, ALL } from "@/features/mcp/tool-rule-labels"

/** Kaydetmeden dene: örnek girdiyle kayıtlı kurallar + düzenlenen kural ne der. */
export function TryRule({
  connection,
  tool,
  draft,
  draftId,
  fields,
}: {
  connection: string
  tool: string
  draft: ToolRuleInput
  draftId: string | null
  fields: string[]
}) {
  const { t } = useTranslation()
  const uid = useId()
  const run = useTestRules()
  const [open, setOpen] = useState(false)
  const [args, setArgs] = useState(() =>
    JSON.stringify(Object.fromEntries(fields.filter((f) => !f.includes(".")).map((f) => [f, ""])), null, 2)
  )
  const [channel, setChannel] = useState<RuleChannel>(draft.channels?.[0] ?? "portal")
  const [assistant, setAssistant] = useState(draft.assistants?.[0] ?? "")
  const [result, setResult] = useState<ToolRuleTestResult | null>(null)
  let parsed: Record<string, unknown> | null = null
  try {
    const value: unknown = JSON.parse(args || "{}")
    parsed = isRecord(value) ? value : null
  } catch {
    parsed = null
  }
  const target = tool === ALL ? "" : tool

  if (!open) {
    return (
      <Button type="button" variant="outline" className="self-start" onClick={() => setOpen(true)}>
        <FlaskConicalIcon aria-hidden /> {t("Dene")}
      </Button>
    )
  }
  const submit = () => {
    if (!parsed || !target) return
    run.mutate(
      {
        connection,
        tool: target,
        arguments: parsed,
        assistant,
        channel,
        draft,
        draft_id: draftId,
      },
      { onSuccess: setResult }
    )
  }
  return (
    <section aria-label={t("Kuralı dene")} className="flex flex-col gap-3 rounded-xl border bg-secondary/40 p-3">
      <p className="text-label text-muted-foreground">
        {t(
          "Örnek bir araç girdisi yaz; kayıtlı kurallar ve bu taslak sırayla denenir. Hiçbir şey kaydedilmez, araç çalışmaz."
        )}
      </p>
      {!target && <p className="text-label text-warning">{t("Denemek için belirli bir araç seç.")}</p>}
      <FormField
        id={`${uid}-input`}
        label={t("Araç girdisi (JSON)")}
        error={parsed ? undefined : t('Geçerli bir JSON nesnesi yaz: {"gun": 3}')}
      >
        {(aria) => (
          <Textarea
            id={`${uid}-input`}
            value={args}
            rows={4}
            className="font-mono text-xs"
            onChange={(e) => {
              setArgs(e.target.value)
              setResult(null)
            }}
            {...aria}
          />
        )}
      </FormField>
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField id={`${uid}-kanal`} label={t("Kanal")}>
          {(aria) => (
            <NativeSelect
              id={`${uid}-kanal`}
              value={channel}
              onChange={(e) => {
                const next = e.target.value
                if (oneOf(CHANNEL_NAMES, next)) setChannel(next)
              }}
              {...aria}
            >
              {CHANNEL_NAMES.map((c) => (
                <NativeSelectOption key={c} value={c}>
                  {t(CHANNELS[c])}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <FormField id={`${uid}-assistant`} label={t("Asistan kısa adı (isteğe bağlı)")}>
          {(aria) => (
            <Input
              id={`${uid}-assistant`}
              value={assistant}
              onChange={(e) => setAssistant(e.target.value)}
              className="font-mono"
              translate="no"
              {...aria}
            />
          )}
        </FormField>
      </div>
      <Button
        type="button"
        size="sm"
        className="self-start"
        disabled={!parsed || !target || run.isPending}
        onClick={submit}
      >
        {run.isPending ? t("Deneniyor…") : t("Sonucu gör")}
      </Button>
      <div aria-live="polite">
        {run.isError && <p className="text-sm text-destructive">{errorMessage(run.error)}</p>}
        {result && (
          <p className="text-sm">
            {result.effect === null ? (
              t("Hiçbir kural eşleşmedi; araç olağan izinleriyle çalışır.")
            ) : (
              <>
                <StatusBadge tone={EFFECTS[result.effect].tone}>{t(EFFECTS[result.effect].label)}</StatusBadge>{" "}
                {t("“{{name}}” kuralı eşleşti.", { name: result.rule_name })}
                {result.message ? " " + result.message : ""}
              </>
            )}
          </p>
        )}
      </div>
    </section>
  )
}
