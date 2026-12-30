/** Koşu olayı → ortak adım satırı (KAY): içerik yok (ANAYASA §7.7), yalnız ad, sonuç, süre, sayı ve kişi. */
import {
  APPROVAL_TITLES,
  connectedTool,
  innerApproval,
  joined,
  toolTitle,
  toolView,
} from "@/components/shared/chat/step-view"
import type { StepView } from "@/components/shared/step-rows"
import { runEventOutDecisionAnyOf0Values, runEventOutKValues } from "@/lib/api-types.gen"
import type { components } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatBytes, formatNumber } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"
import { PROBLEMS, TOOL_ERRORS } from "./runs"
import { contentById, contentView, filesWhat, type ContentById } from "./run-content"
import type { RunContent, RunDetail, RunEvent } from "./types"

type InnerStep = components["schemas"]["RunInnerStepOut"]

export interface RunStep extends StepView {
  /** "Araçlar" süzgecinde: model turu ve ön kontrol dışındakiler */
  tool: boolean
}

const reasonOf = (code?: string | null) => (code ? translate(PROBLEMS[code] ?? code) : undefined)
const errorOf = (code?: string | null) => translate(TOOL_ERRORS[code ?? "failed"] ?? code ?? "")
const personOf = (person: RunEvent["approver"]) => person?.email ?? translate("Kişi bilgisi yok")

/** Ön kontrol karar veremediyse (zaman aşımı, hata, okunamayan cevap) arama yapılmıştır. */
const undecided = (e: RunEvent) => e.reason != null && e.reason !== "model"

const innerView = (s: InnerStep, content: ContentById): StepView => ({
  ...toolView(
    s,
    (s.steps ?? []).map((c) => innerView(c, content)),
    errorOf
  ),
  ...contentView(content.get(s.id ?? ""), s.tool),
})

interface ApprovalText {
  title: string
  decisions: Record<NonNullable<RunEvent["decision"]>, string>
}
const WRITE: ApprovalText = {
  title: k("Yazma onayı"),
  decisions: enumMap(runEventOutDecisionAnyOf0Values)<string>({
    approve: k("Yazma işlemi onaylandı"),
    edit: k("Yazma işlemi düzenlenip onaylandı"),
    reject: k("Yazma işleminden vazgeçildi"),
    respond: k("Yazma işlemi yapılmadı, not iletildi"),
  }),
}
const PLAN: ApprovalText = {
  title: APPROVAL_TITLES.plan,
  decisions: enumMap(runEventOutDecisionAnyOf0Values)<string>({
    approve: k("Plan onaylandı"),
    edit: k("Plan düzenlenip onaylandı"),
    reject: k("Plandan vazgeçildi"),
    respond: k("Plan onaylanmadı, not iletildi"),
  }),
}
const MEMORY: ApprovalText = {
  title: APPROVAL_TITLES.memory,
  decisions: enumMap(runEventOutDecisionAnyOf0Values)<string>({
    approve: k("Bellek notu onaylandı"),
    edit: k("Bellek notu düzenlenip onaylandı"),
    reject: k("Bellek notundan vazgeçildi"),
    respond: k("Bellek notu onaylanmadı, not iletildi"),
  }),
}
const INNER = { plan: PLAN, memory: MEMORY } as const

const LIMIT_NAMES: Record<string, string> = { run_code: k("Kod çalıştırma"), web_search: k("Web araması") }

function limitDetail(e: RunEvent, timeline: RunEvent[]): string {
  const missed = e.count == null ? undefined : translate("{{count}} çağrı yapılmadı", { count: e.count })
  if (!e.tool) return missed ?? ""
  const label = lookup(LIMIT_NAMES, e.tool)
  const tool = label
    ? translate(label)
    : e.tool.startsWith("mcp:")
      ? connectedTool(e.tool)
      : translate("“{{title}}” adımı", { title: joined(toolTitle(e.tool)) })
  // Düşen olay varsa kaç kez kullanıldığı bilinmez
  const used = timeline.some((x) => x.dropped) ? 0 : timeline.filter((x) => x.k === "tool" && x.tool === e.tool).length
  return used > 0 && e.count != null
    ? translate("{{tool}} bu cevapta {{used}} kez kullanıldı, {{count}} çağrı yapılmadı", {
        tool,
        used,
        count: e.count,
      })
    : joined([tool, missed])
}

const filesView = (e: RunEvent, content: ContentById): RunStep => ({
  ...filesWhat(content.get(e.id ?? "")),
  tool: true,
  title: translate("Dosya üretti"),
  detail: joined([
    e.file_types?.length
      ? `${formatNumber(e.file_count)} ${e.file_types.map((x) => x.toUpperCase()).join(", ")}`
      : translate("{{count}} dosya", { count: e.file_count ?? 0 }),
    e.file_bytes != null && formatBytes(e.file_bytes),
  ]),
})

/**
 * Olay türü başına satırlar (S18): değer kümesi üretilen `runEventOutKValues`'tan; yeni tür eksik satır olarak derleme
 * hatası verir, başka bir türün etiketine sessizce düşmez (AKK).
 */
const EVENTS = enumMap(runEventOutKValues)<(e: RunEvent, timeline: RunEvent[], content: ContentById) => RunStep[]>({
  model: (e) => [
    {
      tool: false,
      title: e.tools || e.problem ? translate("Düşündü") : translate("Cevabı yazdı"),
      detail: joined([
        e.problem ? reasonOf(e.problem) : !!e.tools && translate("{{count}} araç istedi", { count: e.tools }),
        !!e.fallback && translate("yedek model"),
        !!e.tokens && translate("{{n}} token", { n: formatNumber(e.tokens) }),
      ]),
      ms: e.ms,
      ...(e.problem && { tone: "warning" as const }),
    },
  ],
  tool: (e, _timeline, content) => [
    {
      tool: true,
      ...toolView(
        { ...e, tool: e.tool ?? "", ok: e.ok ?? false },
        (e.steps ?? []).map((s) => innerView(s, content)),
        errorOf
      ),
      ...contentView(content.get(e.id ?? ""), e.tool ?? ""),
    },
    ...(e.file_count ? [filesView(e, content)] : []),
  ],
  retry: (e) => [{ tool: false, title: translate("Yeniden istendi"), detail: reasonOf(e.reason), tone: "warning" }],
  fallback: (e) => [
    { tool: false, title: translate("Yedek modele geçildi"), detail: reasonOf(e.reason), tone: "warning" },
  ],
  route: (e) => [
    {
      tool: false,
      title: e.phase === "guard" ? translate("Kaynak koruması ön kontrolü") : translate("Arama ön kontrolü"),
      detail: undecided(e)
        ? translate("karar verilemedi, arandı")
        : e.search
          ? translate("doküman gerekli")
          : translate("doküman gerekmez"),
      ms: e.ms,
      ...(undecided(e) && { tone: "warning" as const }),
    },
  ],
  approval: (e, _timeline, content) => {
    const approved = e.decision === "approve" || e.decision === "edit"
    const name = personOf(e.approver)
    const inner = innerApproval(e.tool)
    const { title, decisions } = inner ? INNER[inner] : WRITE
    return [
      {
        tool: true,
        title: translate(e.decision ? decisions[e.decision] : title),
        detail: joined([
          !inner && e.tool?.startsWith("mcp:") && connectedTool(e.tool),
          approved ? translate("onaylayan: {{name}}", { name }) : translate("kararı veren: {{name}}", { name }),
        ]),
        ms: e.ms,
        ...contentView(content.get(e.id ?? ""), e.tool ?? ""),
      },
    ]
  },
  limit: (e, timeline) => [
    { tool: true, title: translate("Araç sınırına takıldı"), detail: limitDetail(e, timeline), tone: "warning" },
  ],
})

const hasProblem = (s: StepView): boolean => !!s.tone || (s.steps ?? []).some(hasProblem)

export const RUN_FILTERS = {
  all: { label: k("Hepsi"), keep: () => true },
  tools: { label: k("Araçlar"), keep: (s: RunStep) => s.tool },
  problems: { label: k("Sorunlar"), keep: hasProblem },
} as const
export type RunFilter = keyof typeof RUN_FILTERS

/** Vazgeçilen işlem tek satır: karar satırı aracı ve kararı vereni taşır, ardından gelen aynı aracın "rejected" adımı
 * yazılmaz; içeriği karar satırında görünsün diye kimliği oraya geçer. Kararı çizelgede olmayan ret kendi satırında kalır. */
function withoutDeclined(timeline: RunEvent[]): RunEvent[] {
  const out: RunEvent[] = []
  for (const e of timeline) {
    const at =
      e.k === "tool" && e.error === "rejected"
        ? out.findIndex(
            (d) => (d.decision === "reject" || d.decision === "respond") && d.id == null && d.tool === e.tool
          )
        : -1
    if (at < 0) out.push(e)
    else out[at] = { ...out[at], id: e.id ?? "" }
  }
  return out
}

/** Koşunun satırları ve özet sayıları; `dropped`: tavanı aşınca yazılmayan olay sayısı (son olayda). */
export function runSteps({ timeline }: RunDetail, recorded?: RunContent) {
  const content = contentById(recorded)
  const steps = withoutDeclined(timeline).flatMap((e) => EVENTS[e.k](e, timeline, content))
  return {
    steps,
    problems: steps.filter(hasProblem).length,
    files: timeline.reduce((sum, e) => sum + (e.file_count ?? 0), 0),
    dropped: timeline.reduce((sum, e) => sum + (e.dropped ?? 0), 0),
  }
}
