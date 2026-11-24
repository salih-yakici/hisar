/** Analitik genel bakış (yeniden tasarım): grafik verisi ve kurala dayalı yorumlar. Saf işlevler (test). Metinler
 * çeviri anahtarı; `t` çağırandan. Yorum yalnızca veride gerçekten olan bir şeyi söyler; eşik altında susar. */
import type { AssistantHealth, AssistantHealthReport, Usage, UsagePatterns } from "./types"
import { BUDGET_WARN, ERROR_RATE, MIN_SAMPLE, SATISFACTION } from "@/lib/health-thresholds"
import { channelValues, type components } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"

type T = (key: string, options?: Record<string, unknown>) => string

// Grafik kanalları: sıra ve renk satır sırasından; değerlendirme ve önizleme grafikte yok; yeni kanal renk satırı ister
export const CHANNEL_COLORS = enumMap(channelValues)<
  string,
  Exclude<components["schemas"]["Channel"], "eval" | "preview">
>({
  portal: "var(--chart-1)",
  api: "var(--chart-2)",
  task: "var(--chart-3)",
  voice: "var(--chart-5)",
  embed: "var(--chart-4)",
})
export const CHANNEL_ORDER = Object.keys(CHANNEL_COLORS)

const share = (part: number, whole: number) => (whole > 0 ? part / whole : 0)
const pct = (v: number) => Math.round(v * 100)

export type Outcomes = { runs: number; answered: number; notFound: number; errors: number }

export function outcomes(list: AssistantHealth[]): Outcomes {
  return list.reduce(
    (o, a) => ({
      runs: o.runs + a.runs,
      answered: o.answered + a.answered,
      notFound: o.notFound + a.not_found,
      errors: o.errors + a.errors,
    }),
    { runs: 0, answered: 0, notFound: 0, errors: 0 }
  )
}

/** Gün × kanal satırları (grafik), kanallar toplam büyüklüğe göre sabit sırada; boş günler sıfır. */
export function channelRows(p: UsagePatterns, days: string[]) {
  const totals = new Map<string, number>()
  const byDay = new Map<string, Record<string, number>>()
  for (const c of p.channels) {
    totals.set(c.channel, (totals.get(c.channel) ?? 0) + c.runs)
    byDay.set(c.day, { ...(byDay.get(c.day) ?? {}), [c.channel]: c.runs })
  }
  const keys = [...totals.keys()].sort(
    (a, b) =>
      (CHANNEL_ORDER.indexOf(a) + 1 || 99) - (CHANNEL_ORDER.indexOf(b) + 1 || 99) ||
      (totals.get(b) ?? 0) - (totals.get(a) ?? 0)
  )
  const rows = days.map((day) => ({ day, ...Object.fromEntries(keys.map((k) => [k, byDay.get(day)?.[k] ?? 0])) }))
  return { keys, rows, totals }
}

/** Kanal grafiğinin yorumu: en büyük kanal ve payı; dönemin ikinci yarısında belirgin büyüyen kanal. */
export function channelTakeaway(
  keys: string[],
  rows: Record<string, number | string>[],
  label: (k: string) => string,
  t: T
): string | null {
  if (keys.length === 0 || rows.length === 0) return null
  const sum = (k: string, part: Record<string, number | string>[]) => part.reduce((s, r) => s + Number(r[k] ?? 0), 0)
  const all = keys.reduce((s, k) => s + sum(k, rows), 0)
  if (all === 0) return null
  const top = [...keys].sort((a, b) => sum(b, rows) - sum(a, rows))[0]
  const half = Math.floor(rows.length / 2)
  const growth = keys
    .map((k) => ({ k, first: sum(k, rows.slice(0, half)), second: sum(k, rows.slice(half)) }))
    .filter((g) => g.first >= 10 && g.second / g.first >= 1.25 && g.k !== top)
    .sort((a, b) => b.second / b.first - a.second / a.first)[0]
  const head = t("Ana kanal {{channel}} (kullanımın %{{p}}).", {
    channel: label(top),
    p: pct(share(sum(top, rows), all)),
  })
  return growth
    ? `${head} ${t("{{channel}} hızla büyüyor (+%{{p}}).", { channel: label(growth.k), p: pct(growth.second / growth.first - 1) })}`
    : head
}

/** Bu ayın gidişatı: günlük kümülatif harcama, bugünkü hızla ay sonu tahmini, bütçe. */
export function monthBurn(month: Usage, today: Date) {
  const daysInMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0).getDate()
  let cum = 0
  const points = month.daily.map((d) => ({ day: Number(d.day.slice(8, 10)), spent: (cum += d.metrics.spend) }))
  const spent = month.month_spend || cum
  const elapsed = Math.max(1, today.getDate())
  const projected = (spent / elapsed) * daysInMonth
  return { points, spent, projected, daysInMonth, today: elapsed, budget: month.monthly_budget ?? null }
}

export type OverviewInsight = {
  id: "usage" | "not_found" | "budget" | "errors"
  tone: "up" | "down" | "warn" | "info"
  title: string
  text: string
  ref?: string
}

/** "Bu dönem ne oldu?": kullanım değişimi ve en büyük asistan; cevapsızların yoğunlaştığı konu (ya da cevapsız oranı);
 * bütçe tahmini (ya da hata oranı). Eşik altındaki değişim söylenmez. */
export function overviewInsights(
  usage: Usage,
  health: AssistantHealthReport | undefined,
  patterns: UsagePatterns | undefined,
  t: T
): OverviewInsight[] {
  const out: OverviewInsight[] = []
  const now = usage.totals.requests
  const before = usage.previous.requests
  const top = [...(health?.assistants ?? [])].sort((a, b) => b.runs - a.runs)[0]
  const totalRuns = (health?.assistants ?? []).reduce((s, a) => s + a.runs, 0)
  if (before > 0 && Math.abs(now / before - 1) >= 0.1) {
    const up = now > before
    out.push({
      id: "usage",
      tone: up ? "up" : "down",
      title: up
        ? t("Kullanım %{{p}} arttı", { p: pct(now / before - 1) })
        : t("Kullanım %{{p}} azaldı", { p: pct(1 - now / before) }),
      text: top
        ? t("En çok kullanılan {{name}} (asistan çağrılarının %{{p}}).", {
            name: top.name,
            p: pct(share(top.runs, totalRuns)),
          })
        : t("Önceki döneme göre {{before}} → {{now}} istek.", { before, now }),
      ref: top?.slug,
    })
  }
  const o = outcomes(health?.assistants ?? [])
  const missing = [...(patterns?.topics ?? [])].sort((a, b) => b.not_found - a.not_found)[0]
  if (missing && o.notFound > 0 && missing.not_found / o.notFound >= 0.2) {
    out.push({
      id: "not_found",
      tone: "warn",
      title: t("Cevapsız sorular tek konuda yoğun (%{{p}})", { p: pct(missing.not_found / o.notFound) }),
      text: t("“{{label}}” ({{name}}): bilgi tabanında bu konuda belge eksik olabilir.", {
        label: missing.label,
        name: missing.assistant_name,
      }),
    })
  } else if (o.runs >= MIN_SAMPLE.calls && o.notFound / o.runs >= 0.1) {
    out.push({
      id: "not_found",
      tone: "warn",
      title: t("Her 10 sorudan {{n}} tanesi kaynak bulamadı", { n: Math.round((o.notFound / o.runs) * 10) }),
      text: t("Konu kırılımı için soru konularını Ayarlar'dan açabilirsin."),
    })
  }
  if (usage.monthly_budget && usage.monthly_budget > 0) {
    const burn = monthBurn(usage, new Date())
    const ratio = burn.projected / usage.monthly_budget
    out.push({
      id: "budget",
      tone: ratio >= BUDGET_WARN ? "warn" : "info",
      title: ratio >= BUDGET_WARN ? t("Bütçe aşılabilir") : t("Bütçe rahat"),
      text: t("Bu hızla ay sonu harcaması bütçenin %{{p}} kadarına ulaşır.", { p: pct(ratio) }),
    })
  } else if (o.runs >= MIN_SAMPLE.calls && o.errors / o.runs >= ERROR_RATE.warn) {
    out.push({
      id: "errors",
      tone: "down",
      title: t("Hata oranı %{{p}}", { p: pct(o.errors / o.runs) }),
      text: t("Asistan çağrılarının bir kısmı hatayla bitti; kayıtlardan nedenine bakabilirsin."),
    })
  }
  return out
}

type AssistantSignals = {
  runs: number
  notFound: number
  errors: number
  p95ms: number
  up: number
  down: number
  reasons: Record<string, number>
  errorsByCategory: Record<string, number>
  topics: { label: string; questions: number; not_found: number }[]
}

/** Asistan görünümünün bulguları: cevapsızların yoğunlaştığı konu, düşük memnuniyet ve en sık neden, baskın hata
 * türü, yavaş yanıt. Eşik altındakiler söylenmez. */
export function assistantInsights(s: AssistantSignals, t: T): OverviewInsight[] {
  const out: OverviewInsight[] = []
  const missing = [...s.topics].sort((a, b) => b.not_found - a.not_found)[0]
  if (missing && s.notFound > 0 && missing.not_found / s.notFound >= 0.2) {
    out.push({
      id: "not_found",
      tone: "warn",
      title: t("Cevapsız sorular tek konuda yoğun (%{{p}})", { p: pct(missing.not_found / s.notFound) }),
      text: t("“{{label}}”: bilgi tabanında bu konuda belge eksik olabilir.", { label: missing.label }),
    })
  } else if (s.runs >= MIN_SAMPLE.calls && s.notFound / s.runs >= 0.1) {
    out.push({
      id: "not_found",
      tone: "warn",
      title: t("Her 10 sorudan {{n}} tanesi kaynak bulamadı", { n: Math.round((s.notFound / s.runs) * 10) }),
      text: t("Bağlı koleksiyonlara belge eklemek bu oranı düşürür."),
    })
  }
  const rated = s.up + s.down
  if (rated >= MIN_SAMPLE.votes && s.up / rated < SATISFACTION.good) {
    const reason = Object.entries(s.reasons).sort((a, b) => b[1] - a[1])[0]
    out.push({
      id: "usage",
      tone: "down",
      title: t("Memnuniyet %{{p}}", { p: pct(s.up / rated) }),
      text: reason
        ? t("Beğenmeme nedenlerinin başında “{{reason}}” ({{n}}).", { reason: reason[0], n: reason[1] })
        : t("{{down}} beğenmeme var; adaylardan soru seti oluşturabilirsin.", { down: s.down }),
    })
  }
  if (s.runs >= MIN_SAMPLE.calls && s.errors / s.runs >= ERROR_RATE.warn) {
    const cat = Object.entries(s.errorsByCategory).sort((a, b) => b[1] - a[1])[0]
    out.push({
      id: "errors",
      tone: "down",
      title: t("Hata oranı %{{p}}", { p: pct(s.errors / s.runs) }),
      text: cat
        ? t("Hataların %{{p}} kadarı “{{cat}}” türünde.", { p: pct(share(cat[1], s.errors)), cat: cat[0] })
        : t("Asistan çağrılarının bir kısmı hatayla bitti; kayıtlardan nedenine bakabilirsin."),
    })
  } else if (s.p95ms >= 15_000) {
    out.push({
      id: "budget",
      tone: "info",
      title: t("En yavaş yanıtlar {{n}} sn", { n: Math.round(s.p95ms / 1000) }),
      text: t("Çağrıların %5'i bu süreden uzun sürüyor; araç sayısı ve bağlam boyutu etkili olabilir."),
    })
  }
  return out
}
