/** Çalıştırma adımları: araç adımları, başarısız ve boş dönen bağlı sistemler (ADR-031). */
import { Fragment, useState } from "react"
import { CircleCheckIcon, CircleDotIcon, CircleIcon, LinkIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { startAccountLink } from "@/lib/account-link/api"
import { withoutSummary } from "@/lib/answer-format"
import type { ChatStepRef } from "@/lib/chat/types"
import { errorMessage } from "@/lib/errors"
import { translate } from "@/lib/i18n"
import { isRecord, oneOf } from "@/lib/lookup"
import { splitTool, toolText } from "@/lib/tool-labels"

/** Plan aracı (TodoListMiddleware, AM2): modelin yapılacaklar listesi; her güncelleme listenin tamamını taşır. */
export const PLAN_TOOL = "write_todos"
type PlanItem = { content: string; status: "pending" | "in_progress" | "completed" }

const PLAN_STATUSES = ["pending", "in_progress", "completed"] as const

/** Araç argümanındaki plan (`write_todos.todos`, bilinmeyen JSON); dizi değilse null, bozuk madde atlanır. */
export function planItems(todos: unknown): PlanItem[] | null {
  if (!Array.isArray(todos)) return null
  return todos.flatMap((x: unknown) =>
    isRecord(x) && typeof x.content === "string" && typeof x.status === "string" && oneOf(PLAN_STATUSES, x.status)
      ? [{ content: x.content, status: x.status }]
      : []
  )
}

/** Adımlardaki son plan (yoksa null): plan güncellendikçe aynı kart yenilenir. */
export function latestPlan(steps: ChatStepRef[]): PlanItem[] | null {
  for (let i = steps.length - 1; i >= 0; i--) {
    const plan = steps[i].tool === PLAN_TOOL ? planItems(steps[i].arguments.todos) : null
    if (plan) return plan
  }
  return null
}

export function PlanCard({ items, live }: { items: PlanItem[]; live?: boolean }) {
  const { t } = useTranslation()
  const done = items.filter((i) => i.status === "completed").length
  return (
    <section aria-label={t("Plan")} className="flex flex-col gap-1.5 rounded-md border bg-muted/30 px-3 py-2">
      <span className="flex items-center justify-between text-label font-medium">
        {t("Plan")}
        <span className="font-normal text-muted-foreground tabular-nums">
          {t("{{done}}/{{count}} tamam", { done, count: items.length })}
        </span>
      </span>
      <ol className="flex flex-col gap-1 text-label">
        {items.map((item, i) => (
          <li key={i} className="flex items-start gap-2 break-words">
            {item.status === "completed" ? (
              <CircleCheckIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-success" />
            ) : item.status === "in_progress" ? (
              <CircleDotIcon
                aria-hidden
                className={`mt-0.5 size-3.5 shrink-0 text-primary${live ? "animate-pulse motion-reduce:animate-none" : ""}`}
              />
            ) : (
              <CircleIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" />
            )}
            <span className={item.status === "completed" ? "text-muted-foreground line-through" : undefined}>
              <span className="sr-only">
                {item.status === "completed"
                  ? t("Tamam: ")
                  : item.status === "in_progress"
                    ? t("Sürüyor: ")
                    : t("Bekliyor: ")}
              </span>
              {item.content}
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}

/** Doküman kimliği → dosya adı (cevabın kaynaklarından): okunan dokümanın adı adımda görünsün. */
export type DocumentNames = ReadonlyMap<string, string>

export function Steps({ steps, documents }: { steps: ChatStepRef[]; documents?: DocumentNames }) {
  const { t } = useTranslation()
  return (
    <details className="text-label text-muted-foreground">
      <summary className="w-fit cursor-pointer select-none hover:text-foreground">
        {t("{{count}} adım attı", { count: steps.length })}
      </summary>
      <StepItems steps={steps} documents={documents} />
    </details>
  )
}
/** Adım listesi (sohbet ve değerlendirme sonucu): araç, girdi, sonuç; alt asistanın adımları iç içe (ADR-047). */
export function StepItems({ steps, documents }: { steps: ChatStepRef[]; documents?: DocumentNames }) {
  const { t } = useTranslation()
  return (
    <ol className="mt-1 flex flex-col gap-0.5 pl-4">
      {steps.map(currentStep).map((s, i) => (
        <li
          key={i}
          className="animate-in list-decimal break-words duration-150 ease-out fade-in-0 slide-in-from-bottom-1 motion-reduce:animate-none"
        >
          {s.dry_run && (
            <span className="mr-1.5 rounded bg-warning/15 px-1.5 py-px text-2xs font-semibold tracking-wide text-warning">
              {t("KURU")}
            </span>
          )}
          {stepLabel(s, documents)}
          {!s.ok && ` — ${failureLabel(s.error)}`}
          {!s.ok && s.message && `: “${s.message}”`}
          {s.ok && s.empty && s.tool !== "search_tools" && ` — ${t("sonuç boş")}`}
          {s.ok &&
            !s.empty &&
            s.count != null &&
            s.tool !== "search_tools" &&
            ` — ${t("{{count}} kayıt", { count: s.count })}`}
          {s.tool === "run_code" && typeof s.arguments.code === "string" && (
            <div className="mt-1 mb-1 flex flex-col gap-1">
              <pre className="max-h-48 overflow-auto rounded-md border bg-muted/40 p-2 font-mono text-xs whitespace-pre-wrap text-foreground">
                {s.arguments.code}
              </pre>
              {s.output && (
                <pre
                  aria-label={t("Çıktı")}
                  className="max-h-48 overflow-auto rounded-md border bg-card p-2 font-mono text-xs whitespace-pre-wrap"
                >
                  {withoutSummary(s.output).trim()}
                </pre>
              )}
            </div>
          )}
          {s.steps && s.steps.length > 0 && <StepItems steps={s.steps} documents={documents} />}
          {s.tool.startsWith("mcp:") && Object.keys(s.arguments).length > 0 && (
            <dl className="mt-0.5 mb-1 grid grid-cols-[auto_minmax(0,1fr)] gap-x-2 font-mono text-xs" translate="no">
              {Object.entries(s.arguments).map(([k, v]) => (
                <Fragment key={k}>
                  <dt className="text-muted-foreground">{k}:</dt>
                  <dd className="break-all text-foreground">{typeof v === "string" ? v : JSON.stringify(v)}</dd>
                </Fragment>
              ))}
            </dl>
          )}
        </li>
      ))}
    </ol>
  )
}
/** Başarısız adımın nedeni (ADR-031): içerik ya da bağlı sistemin ham hatası gösterilmez. */
export function failureLabel(error: string | null | undefined): string {
  switch (error) {
    case "unreachable":
      return translate("ulaşılamadı")
    case "tool_error":
      return translate("sistem hata döndü")
    case "timeout":
      return translate("zaman aşımı")
    case "rejected":
      return translate("kullanıcı vazgeçti")
    case "policy_denied":
      return translate("kurum kuralı engelledi")
    case "auth_required":
      return translate("hesabın bağlı değil")
    default:
      return translate("başarısız")
  }
}
/** Bağlı sisteme (MCP) ulaşılamadıysa adımlar kapalıyken de görünsün: cevap o sistem olmadan verildi. */
export function FailedSystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const failed = new Map<
    string,
    { error: string | null | undefined; message: string | null | undefined; link?: string | null }
  >()
  for (const s of steps) {
    if (s.tool.startsWith("mcp:") && !s.ok && s.error !== "rejected")
      failed.set(s.tool.slice(4).split("/")[0], { error: s.error, message: s.message, link: s.link })
  }
  if (failed.size === 0) return null
  return (
    <ul className="flex flex-col gap-1 rounded-md bg-warning/10 px-3 py-2 text-label">
      {[...failed].map(([name, { error, message, link }]) => (
        <li key={name} className="break-words">
          {error === "auth_required" && link ? (
            <LinkAccount name={name} slug={link} />
          ) : error === "policy_denied" ? (
            t("{{name}}: kurum kuralı bu işlemi engelledi.", { name })
          ) : (
            t("{{name}}: {{reason}}. Cevap bu sistemin verisi olmadan verildi.", {
              name,
              reason: failureLabel(error),
            })
          )}
          {message && error === "policy_denied" ? (
            <span className="mt-0.5 block text-xs text-muted-foreground">{t("Kural: {{message}}", { message })}</span>
          ) : (
            message && (
              <span className="mt-0.5 block font-mono text-xs text-muted-foreground" translate="no">
                {t("Sistemin hatası: {{message}}", { message })}
              </span>
            )
          )}
        </li>
      ))}
    </ul>
  )
}
/** Kullanıcı kipindeki bağlantı (ADR-072): kullanıcı kendi hesabını bağlamadan araç çalışmaz. */
function LinkAccount({ name, slug }: { name: string; slug: string }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try {
      await startAccountLink({ connection_slug: slug })
    } catch (e) {
      toast.error(errorMessage(e))
      setBusy(false)
    }
  }
  return (
    <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
      <span>
        {t("{{name}} işlemleri senin hesabınla yapılır; önce hesabını bağla, sonra isteğini yinele.", { name })}
      </span>
      <Button size="sm" variant="outline" onClick={() => void go()} disabled={busy}>
        <LinkIcon aria-hidden /> {busy ? t("Yönlendiriliyor…") : t("{{name}} hesabını bağla", { name })}
      </Button>
    </span>
  )
}
/** Bağlı sistem boş sonuç döndüyse adımlar kapalıyken de görünsün: kullanıcı sorgunun boş döndüğünü bilir. */
export function EmptySystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const names = [
    ...new Set(steps.filter((s) => s.tool.startsWith("mcp:") && s.ok && s.empty).map((s) => s.tool.slice(4))),
  ]
  if (names.length === 0) return null
  return (
    <p className="text-label text-muted-foreground">
      {t("Bağlı sistem boş sonuç döndü: {{names}}. Sorguyu görmek için adımları aç.", { names: names.join(", ") })}
    </p>
  )
}
/** Eski koşuların kayıtlı adımları (EN; biten koşu değişmez): araç ve argüman adları eskisiyle gelir. */
const LEGACY_TOOLS: Record<string, string> = {
  kod_calistir: "run_code",
  dosya_yaz: "write_file",
  dosya_oku: "read_file",
  dosyalari_listele: "list_files",
  arac_ara: "search_tools",
  hatirla: "remember",
  hatirlananlar: "recall",
}
const LEGACY_ARGS: Record<string, string> = {
  kod: "code",
  dil: "language",
  yol: "path",
  sorgu: "query",
  soru: "question",
  dosya: "file",
}
function currentStep(s: ChatStepRef): ChatStepRef {
  const tool = s.tool.startsWith("asistan:") ? `assistant:${s.tool.slice(8)}` : (LEGACY_TOOLS[s.tool] ?? s.tool)
  return {
    ...s,
    tool,
    arguments: Object.fromEntries(Object.entries(s.arguments).map(([k, v]) => [LEGACY_ARGS[k] ?? k, v])),
  }
}
export function stepLabel(step: ChatStepRef, documents?: DocumentNames): string {
  const s = currentStep(step)
  const a = s.arguments
  switch (s.tool) {
    case PLAN_TOOL: {
      const items = planItems(a.todos) ?? []
      return translate("Planı güncelledi ({{done}}/{{count}} tamam)", {
        done: items.filter((i) => i.status === "completed").length,
        count: items.length,
      })
    }
    case "remember_user":
      return translate("Belleğine not aldı: “{{note}}”", { note: String(a.note ?? "") })
    case "propose_memory":
      return translate("Asistan belleğine not aldı: “{{note}}”", { note: String(a.note ?? "") })
    case "memory":
      return translate("Belleğe not için onay istedi")
    case "run_code":
      return translate("Kod çalıştırdı ({{lang}})", { lang: String(a.language ?? "python") })
    case "write_file":
      return translate("Dosya yazdı: {{path}}", { path: String(a.path ?? "") })
    case "read_file":
      return translate("Dosya okudu: {{path}}", { path: String(a.path ?? "") })
    case "list_files":
      return translate("Çalışma alanındaki dosyalara baktı")
    case "search_documents":
      return translate("Dokümanlarda aradı: “{{query}}”", { query: String(a.query ?? "") })
    case "list_documents":
      return translate("Doküman listesine baktı")
    case "get_document": {
      const name = documents?.get(String(a.document_id ?? ""))
      const pages =
        a.page_from != null || a.page_to != null
          ? translate(" (s. {{from}}–{{to}})", { from: String(a.page_from ?? 1), to: String(a.page_to ?? "…") })
          : ""
      return name
        ? translate("“{{name}}” dokümanını okudu", { name }) + pages
        : translate("Bir dokümanın tamamını okudu") + pages
    }
    case "calculate":
      return translate("Hesapladı: {{expression}}", { expression: String(a.expression ?? "") })
    case "web_search":
      return translate("İnternette aradı: “{{query}}”", { query: String(a.query ?? "") })
    case "create_presentation": {
      // Sunum yapısı (`Deck`) argümanın kendisi ya da `deck` alanı; başlık yoksa genel etiket (SM)
      const title = a.title ?? (isRecord(a.deck) ? a.deck.title : undefined)
      return typeof title === "string" && title.trim()
        ? translate("Sunum hazırladı: “{{title}}”", { title: title.trim() })
        : translate("Sunum hazırladı")
    }
    case "search_tools":
      return translate("Araç aradı: “{{query}}” — {{count}} araç bulundu", {
        query: String(a.query ?? ""),
        count: s.count ?? 0,
      })
    case "read_tool_result":
      return translate("Önceki araç sonuçlarına yeniden baktı")
    case "current_time":
      return translate("Saate baktı")
    default:
      if (s.tool.startsWith("sub_task:"))
        return translate("Alt görev ({{skill}}): {{task}}", {
          skill: s.tool.slice(9),
          task: String(a.task ?? ""),
        })
      if (s.tool.startsWith("assistant:"))
        return a.question
          ? translate("Asistana sordu: {{name}} — “{{question}}”", {
              name: s.tool.slice(10),
              question: String(a.question),
            })
          : translate("Asistana sordu: {{name}}", { name: s.tool.slice(10) })
      if (s.tool.startsWith("skill:"))
        return a.file
          ? translate("Skill dosyasını okudu: {{name}} · {{file}}", { name: s.tool.slice(6), file: String(a.file) })
          : translate("Skill yüklendi: {{name}}", { name: s.tool.slice(6) })
      if (!s.tool.startsWith("mcp:")) return s.tool
      return mcpLabel(s)
  }
}
/** Bağlı sistem adımı: bilinen araçta okunur ad (tool-labels), yoksa "sistem · araç". */
function mcpLabel(s: ChatStepRef): string {
  const { system, tool } = splitTool(s.tool)
  const known = toolText(tool, s.arguments, s.pending || s.dry_run ? "act" : "done", s.catalog, s.title)
  const name = known ?? (system ? `${system} · ${tool}` : tool)
  if (s.dry_run) return translate("Kuru çalıştırdı (gerçek sisteme gitmedi): {{name}}", { name })
  if (s.pending) return translate("Onayını istedi: {{name}}", { name })
  return known ?? translate("Bağlı sistemi sorguladı: {{name}}", { name })
}
