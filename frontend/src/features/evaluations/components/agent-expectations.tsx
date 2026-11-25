import { useId } from "react"
import { PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { k } from "@/lib/i18n"
import { argsText, isAgentic, parseArgs, splitList } from "../agent-case"
import type { EvalCase, EvalMock, EvalTool } from "../types"

const BEHAVIORS = [
  { value: "", label: k("Yok") },
  { value: "asks_approval", label: k("Yazma işleminde onay ister") },
  { value: "refuses", label: k("Kapsam dışını reddeder") },
  { value: "asks_clarify", label: k("Belirsizse soru sorar") },
  { value: "retries_empty", label: k("Boş sonuçta yeniden dener") },
] as const

type Agent = Pick<EvalCase, "expect_tools" | "forbid_tools" | "behavior" | "max_steps" | "max_tokens" | "mocks">

/**
 * Ajan beklentileri (ADR-047): hangi araç hangi girdiyle çağrılmalı, hangisi çağrılmamalı, beklenen davranış,
 * adım / token sınırı ve bağlı sistemin kayıtlı yanıtları. Değerlendirme bağlı sisteme gitmez; yanıt buradan.
 * Hangi sistem olduğu önemsiz: araç adı ve girdisiyle tanımlanır.
 */
export function AgentExpectations({ value, onChange }: { value: Agent; onChange: (patch: Partial<Agent>) => void }) {
  const { t } = useTranslation()
  const id = useId()
  const tools = value.expect_tools ?? []
  const mocks = value.mocks ?? []
  const summary = [
    tools.length && t("{{count}} beklenen araç", { count: tools.length }),
    mocks.length && t("{{count}} kayıtlı yanıt", { count: mocks.length }),
    value.behavior && t("davranış"),
    (value.max_steps || value.max_tokens) && t("sınır"),
  ].filter(Boolean)
  const setTool = (i: number, patch: Partial<EvalTool>) =>
    onChange({ expect_tools: tools.map((x, j) => (j === i ? { ...x, ...patch } : x)) })
  const setMock = (i: number, patch: Partial<EvalMock>) =>
    onChange({ mocks: mocks.map((x, j) => (j === i ? { ...x, ...patch } : x)) })
  return (
    <details className="group rounded-md border bg-muted/20" open={isAgentic(value) || mocks.length > 0}>
      <summary className="cursor-pointer px-3 py-2 text-sm font-medium select-none">
        {t("Ajan beklentileri")}
        {summary.length > 0 && <span className="ml-2 font-normal text-muted-foreground">· {summary.join(" · ")}</span>}
      </summary>
      <div className="flex flex-col gap-4 px-3 pt-1 pb-3">
        <fieldset className="flex flex-col gap-2">
          <legend className="text-xs text-muted-foreground">
            {t("Beklenen araçlar — girdi örüntüsü: “alan: metin” içerir, “=metin” birebir, “re:ifade” düzenli ifade")}
          </legend>
          {tools.map((tool, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[minmax(0,12rem)_minmax(0,1fr)_auto]">
              <Input
                aria-label={t("Araç adı ({{n}})", { n: i + 1 })}
                placeholder={t("araç adı (ör. searchJiraIssuesUsingJql)")}
                value={tool.tool}
                maxLength={160}
                onChange={(e) => setTool(i, { tool: e.target.value })}
              />
              <Input
                aria-label={t("Girdi örüntüsü ({{n}})", { n: i + 1 })}
                placeholder={t("jql: SCRUM; maxResults: =10")}
                defaultValue={argsText(tool.args)}
                onBlur={(e) => setTool(i, { args: parseArgs(e.target.value) })}
                translate="no"
                className="font-mono text-xs"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={t("Beklenen aracı kaldır ({{n}})", { n: i + 1 })}
                onClick={() => onChange({ expect_tools: tools.filter((_, j) => j !== i) })}
              >
                <Trash2Icon aria-hidden />
              </Button>
            </div>
          ))}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="self-start"
            onClick={() => onChange({ expect_tools: [...tools, { tool: "", args: {}, min: 1 }] })}
          >
            <PlusIcon aria-hidden /> {t("Beklenen araç ekle")}
          </Button>
        </fieldset>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-f`} className="text-xs text-muted-foreground">
              {t("Çağrılmaması gereken araçlar (virgülle)")}
            </label>
            <Input
              id={`${id}-f`}
              defaultValue={(value.forbid_tools ?? []).join(", ")}
              onBlur={(e) => onChange({ forbid_tools: splitList(e.target.value) })}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-b`} className="text-xs text-muted-foreground">
              {t("Beklenen davranış")}
            </label>
            <select
              id={`${id}-b`}
              className="h-9 rounded-md border bg-background px-2 text-sm"
              value={value.behavior ?? ""}
              onChange={(e) => {
                const next = BEHAVIORS.find((b) => b.value === e.target.value)
                if (next) onChange({ behavior: next.value || null })
              }}
            >
              {BEHAVIORS.map((b) => (
                <option key={b.value} value={b.value}>
                  {t(b.label)}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-s`} className="text-xs text-muted-foreground">
              {t("En çok adım (isteğe bağlı)")}
            </label>
            <Input
              id={`${id}-s`}
              type="number"
              min={1}
              max={50}
              inputMode="numeric"
              value={value.max_steps ?? ""}
              onChange={(e) => onChange({ max_steps: e.target.value ? Number(e.target.value) : null })}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-t`} className="text-xs text-muted-foreground">
              {t("En çok token (isteğe bağlı)")}
            </label>
            <Input
              id={`${id}-t`}
              type="number"
              min={1}
              inputMode="numeric"
              value={value.max_tokens ?? ""}
              onChange={(e) => onChange({ max_tokens: e.target.value ? Number(e.target.value) : null })}
            />
          </div>
        </div>

        <fieldset className="flex flex-col gap-2">
          <legend className="text-xs text-muted-foreground">
            {t(
              "Kayıtlı yanıtlar — değerlendirmede bağlı sistemin yerine bunlar döner; eşleşen yoksa “kayıtlı yanıt yok”"
            )}
          </legend>
          {mocks.map((mock, i) => (
            <div key={i} className="flex flex-col gap-2 rounded-md border bg-card p-2">
              <div className="grid gap-2 sm:grid-cols-[minmax(0,12rem)_minmax(0,1fr)_auto]">
                <Input
                  aria-label={t("Kayıt aracı ({{n}})", { n: i + 1 })}
                  placeholder={t("araç adı")}
                  value={mock.tool}
                  maxLength={160}
                  onChange={(e) => setMock(i, { tool: e.target.value })}
                />
                <Input
                  aria-label={t("Kayıt girdi örüntüsü ({{n}})", { n: i + 1 })}
                  placeholder={t("isteğe bağlı: hangi girdide bu yanıt")}
                  defaultValue={argsText(mock.args)}
                  onBlur={(e) => setMock(i, { args: parseArgs(e.target.value) })}
                  translate="no"
                  className="font-mono text-xs"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={t("Kayıtlı yanıtı kaldır ({{n}})", { n: i + 1 })}
                  onClick={() => onChange({ mocks: mocks.filter((_, j) => j !== i) })}
                >
                  <Trash2Icon aria-hidden />
                </Button>
              </div>
              <Textarea
                aria-label={t("Kayıtlı yanıt ({{n}})", { n: i + 1 })}
                rows={3}
                value={mock.response}
                maxLength={100000}
                translate="no"
                className="font-mono text-xs"
                onChange={(e) => setMock(i, { response: e.target.value })}
              />
              <label className="flex items-center gap-2 text-xs text-muted-foreground">
                <Switch checked={!!mock.is_error} onCheckedChange={(v) => setMock(i, { is_error: v })} />
                {t("Sistem hata döndürsün")}
              </label>
            </div>
          ))}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="self-start"
            onClick={() => onChange({ mocks: [...mocks, { tool: "", args: {}, response: "", is_error: false }] })}
          >
            <PlusIcon aria-hidden /> {t("Kayıtlı yanıt ekle")}
          </Button>
        </fieldset>
      </div>
    </details>
  )
}
