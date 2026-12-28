/** Karşılaştır sekmesi ve Sonuçlar'daki rozet (IAK Aşama 1): maketteki durumlar; hesap ve karar sunucudan. */
import { useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { setLanguage } from "@/lib/i18n"
import { apiError, PENDING, stubApi } from "@/test/app-router"
import type { EvalComparison, EvalCriterion, EvalDraft, EvalRun, EvalSearch } from "../types"
import { EvalPanel } from "./eval-panel"

const run = (id: string, day: number, over: Partial<EvalRun> = {}): EvalRun => ({
  id,
  status: "done",
  draft: false,
  total: 40,
  done: 40,
  passed: 30,
  partial: 0,
  failed: 10,
  error: null,
  created_at: `2026-12-${day}T09:30:00Z`,
  started_at: null,
  finished_at: null,
  repeats: 3,
  unstable: 0,
  target: "draft",
  version: null,
  ...over,
})
const RUNS = [run("r3", 28), run("r2", 27, { target: "production", version: 4 }), run("r1", 26, { repeats: 1 })]

const row = (criterion: EvalCriterion["criterion"], over: Partial<EvalCriterion> = {}): EvalCriterion => ({
  criterion,
  decision: "not_decided",
  reason: null,
  questions: 40,
  base: 0.71,
  other: 0.82,
  base_higher: 0,
  other_higher: 0,
  equal: 0,
  ...over,
})
const CHECKS = row("checks", {
  decision: "better",
  questions: 28,
  base: 0.74,
  other: 0.89,
  other_higher: 11,
  base_higher: 1,
  equal: 16,
})
const OVERALL = row("overall", { reason: "judge_unverified" })
const DURATION = row("duration", { reason: "different_times", base: 6200, other: 11800 })
const TOKENS = row("tokens", { decision: "worse", base: 3100, other: 4900, other_higher: 35, base_higher: 5 })
const comparison = (over: Partial<EvalComparison> = {}): EvalComparison => ({
  same_settings: false,
  side_by_side: false,
  repeats: 3,
  repeats_differ: false,
  min_questions: 6,
  unanswered_base: 0,
  unanswered_other: 0,
  excluded: { changed: 0, only_base: 0, only_other: 0, no_answer: 0 },
  criteria: [CHECKS, OVERALL, DURATION, TOKENS],
  questions: [
    { position: 0, question: "Deneme süresi ne kadar?", checks: null, overall: { base: 3, other: 3, trials: 3 } },
    { position: 4, question: "Servis var mı?", checks: null, overall: null },
    { position: 11, question: "İznimi bölebilir miyim?", checks: null, overall: { base: 1, other: 3, trials: 3 } },
  ],
  ...over,
})

function renderPanel({
  runs = RUNS,
  compare = comparison(),
  search = { tab: "compare" },
  cases = [{ question: "Soru?" }],
}: { runs?: EvalRun[]; compare?: unknown; search?: EvalSearch; cases?: unknown[] } = {}) {
  const fetch = stubApi({
    "/assistants/a1/eval/cases": cases,
    "/assistants/a1/eval/runs": runs,
    "/assistants/a1/eval/candidates": [],
    "/assistants/a1/eval/estimate": { questions: 1, duration_ms: null, tokens: null, runs_left: 10 },
    "/assistants/a1/eval/compare": compare,
    "/assistants/a1/eval/runs/r3": { run: runs[0], results: [] },
  })
  const onSearch = vi.fn()
  function Harness() {
    const [state, setState] = useState(search)
    return (
      <EvalPanel
        assistantId="a1"
        draft={null}
        form={{} as EvalDraft}
        changes={() => null}
        search={state}
        onSearch={(next) => {
          onSearch(next)
          setState((prev) => ({ ...prev, ...next }))
        }}
      />
    )
  }
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <Harness />
    </QueryClientProvider>
  )
  const compared = () =>
    fetch.mock.calls.map(([url]) => url).filter((url) => url.startsWith("/api/assistants/a1/eval/compare"))
  return { onSearch, compared }
}
const table = () => screen.findByRole("table", { name: "Ölçütler" })
const rowOf = async (name: string) =>
  within(
    (await within(await table()).findByRole("rowheader", { name: new RegExp(`^${name}`) })).closest('[role="row"]')!
  )

beforeEach(() =>
  // İpucu boyutu ResizeObserver ile izler; jsdom'da yok
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
)
afterEach(() => vi.unstubAllGlobals())

describe("Karşılaştır › sonuç", () => {
  it("fark var: değerler, karar ve dayanağı; puan ve sürede karar yok", async () => {
    const { compared } = renderPanel()
    const checks = await rowOf("Kesin kontroller")
    expect(checks.getByText("%74")).toBeInTheDocument()
    expect(checks.getByText("%89")).toBeInTheDocument()
    expect(checks.getByText("Yeni daha iyi")).toHaveClass("text-success")
    expect(checks.getByText("11 soruda yeni, 1 soruda eski daha iyi; 16 soruda aynı")).toBeInTheDocument()
    expect(checks.getByText(/anlam değerlendirilmez · 28 soru/)).toBeInTheDocument()
    expect((await rowOf("Genel puan")).getByText("Yargıç doğrulanmadı")).toBeInTheDocument()
    const duration = await rowOf("Cevap süresi")
    expect(duration.getByText("11,8 sn")).toBeInTheDocument()
    expect(duration.getByText("Karar yok")).toBeInTheDocument()
    expect(duration.getByText(/Koşular farklı zamanda yapıldı/)).toBeInTheDocument()
    const tokens = await rowOf("Token")
    expect(tokens.getByText("4.900")).toBeInTheDocument()
    expect(tokens.getByText("Yeni daha çok harcıyor")).toHaveClass("text-destructive")
    expect(tokens.getByText("35 soruda yeni, 5 soruda eski daha çok")).toBeInTheDocument()
    expect(screen.getByText(/Asıl ölçüt puandır/)).toBeInTheDocument()
    expect(screen.queryByText(/hesaba girmedi/)).toBeNull()
    // Varsayılan: son iki biten koşu, eski önce
    expect(compared()).toEqual(["/api/assistants/a1/eval/compare?base=r2&other=r3"])
  })

  it("soru soru: ayrışan önce, renksiz; puanı olmayan soruda çizgi", async () => {
    renderPanel()
    const list = await screen.findByRole("list", { name: "Soru soru · genel puan" })
    const items = within(list).getAllByRole("listitem")
    expect(items.map((i) => i.textContent)).toEqual([
      "12İznimi bölebilir miyim?Eski 1/3Yeni 3/3",
      "1Deneme süresi ne kadar?Eski 3/3Yeni 3/3",
      "5Servis var mı?Eski —Yeni —",
    ])
    expect(list.innerHTML).not.toMatch(/text-(success|destructive|warning)/)
  })

  it("daha kötü ve daha az harcıyor", async () => {
    renderPanel({
      compare: comparison({
        criteria: [
          { ...CHECKS, decision: "worse" },
          { ...TOKENS, decision: "better" },
        ],
      }),
    })
    expect((await rowOf("Kesin kontroller")).getByText("Yeni daha kötü")).toHaveClass("text-destructive")
    expect((await rowOf("Token")).getByText("Yeni daha az harcıyor")).toHaveClass("text-success")
  })

  it("fark belirsiz: karar renksiz, ne yapılacağı yazılı", async () => {
    renderPanel({
      compare: comparison({
        criteria: [
          { ...CHECKS, decision: "unclear", other_higher: 5, base_higher: 3 },
          { ...TOKENS, decision: "unclear", other_higher: 21, base_higher: 19 },
        ],
      }),
    })
    const checks = await rowOf("Kesin kontroller")
    expect(checks.getByText("Fark belirsiz")).toHaveClass("text-muted-foreground")
    expect(checks.getByText("5 soruda yeni, 3 soruda eski daha iyi; bu farkı şanstan ayıramıyoruz")).toBeInTheDocument()
    expect((await rowOf("Token")).getByText("21 soruda yeni, 19 soruda eski daha çok")).toBeInTheDocument()
    expect(screen.getByText(/Daha net bir sonuç için sete soru ekle/)).toBeInTheDocument()
  })

  it.each([
    [38, 2, "38 soruda yeni daha çok harcıyor, ama fark %5’in altında"],
    [2, 38, "38 soruda yeni daha az harcıyor, ama fark %5’in altında"],
  ])("fark çok küçük: token yönü %i / %i", async (newer, older, text) => {
    renderPanel({
      compare: comparison({
        criteria: [CHECKS, { ...TOKENS, decision: "too_small", other_higher: newer, base_higher: older }],
      }),
    })
    const tokens = await rowOf("Token")
    expect(tokens.getByText("Fark çok küçük")).toHaveClass("text-muted-foreground")
    expect(tokens.getByText(text)).toBeInTheDocument()
  })

  it("hesaba girmeyen soru nedeniyle ve ortak tekrar", async () => {
    renderPanel({
      compare: comparison({
        repeats: 1,
        repeats_differ: true,
        unanswered_other: 3,
        excluded: { changed: 1, only_base: 0, only_other: 0, no_answer: 3 },
      }),
    })
    expect(await screen.findByText("4 soru hesaba girmedi.")).toBeInTheDocument()
    expect(
      screen.getByText(
        /Cevap alınamadı: eski 0, yeni 3\. Bir sorunun beklentisi ya da kayıtlı yanıtı iki koşu arasında değişti\./
      )
    ).toBeInTheDocument()
    expect(screen.getByText("Tekrar sayıları farklı; adil olsun diye ortak 1 tekrar kullanıldı.")).toBeInTheDocument()
  })

  it("yalnız tek koşuda olan soru ve soru düşürmeyen cevapsız deneme de yazılır", async () => {
    renderPanel({
      compare: comparison({ excluded: { changed: 2, only_base: 1, only_other: 4, no_answer: 0 } }),
    })
    expect(await screen.findByText("7 soru hesaba girmedi.")).toBeInTheDocument()
    expect(
      screen.getByText(/2 sorunun beklentisi ya da kayıtlı yanıtı .* Tek koşuda olan soru: eski 1, yeni 4\./)
    ).toBeInTheDocument()
    cleanup()
    renderPanel({ compare: comparison({ unanswered_base: 2 }) })
    expect(await screen.findByText("Cevap alınamadı: eski 2, yeni 0.")).toBeInTheDocument()
    expect(screen.queryByText(/hesaba girmedi/)).toBeNull()
  })

  it("kesin kontrol az: kaç soruda var, en az kaç gerekir; hiç yoksa yalnız satırda neden", async () => {
    const few = { ...CHECKS, decision: "not_decided", reason: "too_few_questions" } as const
    renderPanel({ compare: comparison({ criteria: [{ ...few, questions: 4 }, OVERALL] }) })
    expect(await screen.findByText("Hesaba giren 4 soruda kesin kontrol var;")).toBeInTheDocument()
    expect(screen.getByText(/karar için en az 6 gerekir/)).toBeInTheDocument()
    const checks = await rowOf("Kesin kontroller")
    expect(checks.getByText("4 soru")).toBeInTheDocument()
    expect(checks.getByText("Karar yok")).toBeInTheDocument()
    expect(checks.getByText("Karar için yeterli soru yok")).toBeInTheDocument()
    cleanup()
    renderPanel({ compare: comparison({ criteria: [{ ...few, questions: 0, base: null, other: null }] }) })
    const none = await rowOf("Kesin kontroller")
    expect(none.getAllByText("—")).toHaveLength(2)
    expect(none.getByText("Karar için yeterli soru yok")).toBeInTheDocument()
    expect(screen.queryByText(/soruda kesin kontrol var/)).toBeNull()
  })

  it("%10'dan çok hata: satırda kısa neden", async () => {
    renderPanel({
      compare: comparison({ criteria: [{ ...CHECKS, decision: "not_decided", reason: "too_many_errors" }] }),
    })
    const checks = await rowOf("Kesin kontroller")
    expect(checks.getByText("Karar yok")).toBeInTheDocument()
    expect(checks.getByText("Denemelerin %10’undan çoğu hesaba girmedi")).toBeInTheDocument()
  })

  it("aynı ayar: karar hiçbir satırda yok, nedeni yazılı", async () => {
    const same = { decision: "not_decided", reason: "same_settings" } as const
    renderPanel({
      compare: comparison({
        same_settings: true,
        criteria: [{ ...CHECKS, ...same }, OVERALL, { ...DURATION, ...same }, { ...TOKENS, ...same }],
      }),
    })
    expect((await rowOf("Kesin kontroller")).getByText("Aynı ayar")).toBeInTheDocument()
    expect(screen.getByText("İki koşu aynı ayarla yapılmış, bu yüzden karar yazılmaz.")).toBeInTheDocument()
    expect(screen.getByText(/Belgeler, alt asistan, skill, model ya da platform değiştiyse/)).toBeInTheDocument()
    expect(within(await table()).getAllByRole("rowheader")).toHaveLength(2)
    expect(screen.queryByText(/Yeni daha/)).toBeNull()
  })

  it("İngilizce", async () => {
    await setLanguage("en")
    try {
      renderPanel()
      expect(await screen.findByText("New is better")).toBeInTheDocument()
      expect(screen.getByText("Question by question · overall score")).toBeInTheDocument()
    } finally {
      await setLanguage("tr")
    }
  })
})

describe("Karşılaştır › seçim ve öteki durumlar", () => {
  it("seçim URL'ye yazılır ve yeniden sorulur; iki taraf aynıysa sorulmaz, uyarır", async () => {
    const { onSearch, compared } = renderPanel()
    await table()
    const base = screen.getByRole("combobox", { name: /Karşılaştırılan \(eski\)/ })
    expect(within(base).getAllByRole("option")[1]).toHaveTextContent(/^Yayındaki v4 · 27 Ara .* · 3 tekrar$/)
    await userEvent.selectOptions(base, "r1")
    expect(onSearch).toHaveBeenLastCalledWith({ base: "r1", other: "r3" })
    await waitFor(() => expect(compared()).toContain("/api/assistants/a1/eval/compare?base=r1&other=r3"))
    await userEvent.selectOptions(base, "r3")
    expect(await screen.findByText("Karşılaştırmak için iki farklı koşu seç.")).toBeInTheDocument()
    expect(compared()).toHaveLength(2)
  })

  it("tek koşu var: ikinci koşuya yönlendirir ve başlatır", async () => {
    const { onSearch } = renderPanel({ runs: [RUNS[0]] })
    const title = await screen.findByText("Karşılaştırmak için ikinci bir koşu gerekir")
    const panel = within(screen.getByRole("tabpanel"))
    expect(title).toBeInTheDocument()
    await userEvent.click(panel.getByRole("button", { name: "Değerlendirmeyi başlat" }))
    await waitFor(() => expect(onSearch).toHaveBeenCalledWith({ tab: "results" }))
  })

  it("başka koşu sürüyor: ikinci koşu başlatılamaz", async () => {
    renderPanel({ runs: [run("r3", 28, { status: "running", done: 3 }), RUNS[1]] })
    await screen.findByText("Karşılaştırmak için ikinci bir koşu gerekir")
    const panel = within(screen.getByRole("tabpanel"))
    expect(panel.getByRole("button", { name: "Değerlendirmeyi başlat" })).toBeDisabled()
  })

  it("set yok: soru setine götürür", async () => {
    const { onSearch } = renderPanel({ runs: [], cases: [] })
    const panel = within(await screen.findByRole("tabpanel"))
    await userEvent.click(panel.getByRole("button", { name: "Soru ekle" }))
    expect(onSearch).toHaveBeenLastCalledWith({ tab: "set" })
  })

  it("yükleniyor: iskelet", async () => {
    renderPanel({ compare: PENDING })
    expect(await within(await screen.findByRole("tabpanel")).findByRole("status")).toHaveTextContent("Yükleniyor…")
  })

  it.each([
    [409, "eval_run_not_done", "Yalnızca biten değerlendirmeler karşılaştırılır. Koşunun bitmesini bekle."],
    [403, "forbidden", "Bu işlem için yetkin yok"],
  ])("uç hatası %i %s: ileti ve tekrar dene", async (status, code, text) => {
    renderPanel({ compare: apiError(status, code) })
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent(text)
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
})

describe("Sonuçlar › rozet", () => {
  const badge = (over: Partial<EvalCriterion>) =>
    renderPanel({ search: {}, compare: comparison({ criteria: [{ ...CHECKS, ...over }, TOKENS] }) })

  it("fark belirsiz: renksiz, ipucu; Karşılaştır önceki koşuyla açar", async () => {
    const { onSearch } = badge({ decision: "unclear" })
    const text = await screen.findByText("Kesin kontrollerde: fark belirsiz")
    expect(text).toHaveClass("text-muted-foreground")
    expect(screen.queryByText(/önceki koşuya göre/)).toBeNull()
    await userEvent.hover(text)
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Bu, iki ayarın aynı olduğu anlamına gelmez.")
    await userEvent.click(screen.getByRole("button", { name: "Karşılaştır" }))
    expect(onSearch).toHaveBeenLastCalledWith({ tab: "compare", base: "r2", other: "r3" })
  })

  it.each([
    ["better", "Kesin kontrollerde: yeni daha iyi", "text-success"],
    ["worse", "Kesin kontrollerde: yeni daha kötü", "text-destructive"],
  ] as const)("%s: renkli", async (decision, text, tone) => {
    badge({ decision })
    expect(await screen.findByText(text)).toHaveClass(tone)
  })

  it.each(["same_settings", "too_few_questions", "too_many_errors"] as const)(
    "karar yoksa (%s) rozet çıkmaz, düğme kalır",
    async (reason) => {
      const { compared } = badge({ decision: "not_decided", reason })
      expect(await screen.findByRole("button", { name: "Karşılaştır" })).toBeInTheDocument()
      await waitFor(() => expect(compared()).toHaveLength(1))
      expect(screen.queryByText(/Kesin kontrollerde/)).toBeNull()
    }
  )

  it("ilk koşuda rozet de düğme de yok", async () => {
    const { compared } = renderPanel({ runs: [RUNS[0]], search: {} })
    expect(await screen.findByText("Başarı")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Karşılaştır" })).toBeNull()
    expect(compared()).toEqual([])
  })
})
