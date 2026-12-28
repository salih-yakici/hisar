/** Yan yana koşu (IAK Aşama 2): kurma, ilerleme, sonuç ve geçmiş; maketteki durumlar. */
import { useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { setLanguage } from "@/lib/i18n"
import { apiError, stubApi } from "@/test/app-router"
import type { EvalChange, EvalComparison, EvalDraft, EvalEnvironments, EvalRun, EvalSearch } from "../types"
import { EvalPanel } from "./eval-panel"

const AT = "2026-12-28T10:20:00Z"
const run = (id: string, over: Partial<EvalRun> = {}): EvalRun => ({
  id,
  status: "done",
  draft: false,
  total: 120,
  done: 120,
  passed: 98,
  partial: 0,
  failed: 22,
  error: null,
  created_at: AT,
  started_at: null,
  finished_at: null,
  repeats: 3,
  unstable: 0,
  target: "draft",
  version: null,
  ...over,
})
const FORM_ARM = run("form", { draft: true })
const BASE_ARM = run("taban", { base_for_run_id: "form", target: "production", version: 4, passed: 85, failed: 35 })
const OLD = run("eski", { created_at: "2026-12-27T09:00:00Z" })
const ESTIMATE = { questions: 40, duration_ms: 2_400_000, tokens: 958_412, runs_left: 8 }
const FORM = { definition: { model: "strong", system_prompt: "x" }, collection_ids: ["c1"] } as unknown as EvalDraft
const RESULT: EvalComparison = {
  same_settings: false,
  side_by_side: true,
  changed_settings: ["reasoning_effort"],
  repeats: 3,
  repeats_differ: false,
  min_questions: 6,
  unanswered_base: 0,
  unanswered_other: 0,
  excluded: { changed: 0, only_base: 0, only_other: 0, no_answer: 0 },
  criteria: [
    {
      criterion: "duration",
      decision: "worse",
      reason: null,
      questions: 40,
      base: 6200,
      other: 11800,
      base_higher: 7,
      other_higher: 33,
      equal: 0,
    },
  ],
  questions: [],
}

function renderPanel({
  runs = [OLD],
  cases = 60,
  estimate = ESTIMATE,
  changes = [{ name: "Düşünme", value: "Kapalı → Yüksek" }],
  environments = { production: 4, test: 5 },
  search = { tab: "compare" },
  post = FORM_ARM,
  compare = RESULT,
}: {
  runs?: EvalRun[]
  cases?: number
  estimate?: unknown
  changes?: EvalChange[] | null
  environments?: EvalEnvironments
  search?: EvalSearch
  post?: unknown
  compare?: EvalComparison
} = {}) {
  const get = stubApi({
    "/assistants/a1/eval/cases": Array.from({ length: cases }, (_, i) => ({ question: `Soru ${i}` })),
    "/assistants/a1/eval/runs": runs,
    "/assistants/a1/eval/runs/form": { run: FORM_ARM, results: [] },
    "/assistants/a1/eval/candidates": [],
    "/assistants/a1/eval/estimate": estimate,
    "/assistants/a1/eval/compare": compare,
  })
  // Başlatma aynı yola yazar; yönteme göre ayrı yanıt
  const sent = stubApi({ "/assistants/a1/eval/runs": post, "/assistants/a1/eval/runs/form/cancel": null })
  const fetch = vi.fn((url: string, init?: RequestInit) => (init?.method === "POST" ? sent(url) : get(url)))
  vi.stubGlobal("fetch", fetch)
  const onSearch = vi.fn()
  const asked = vi.fn()
  function Harness() {
    const [state, setState] = useState(search)
    return (
      <EvalPanel
        assistantId="a1"
        draft={null}
        form={FORM}
        changes={(base, children) => {
          asked(base)
          return children(changes)
        }}
        compareNotes={<p>kurma uyarısı</p>}
        environments={environments}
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
  const calls = (path: string, method = "GET") =>
    fetch.mock.calls.filter(
      ([url, init]) => url.startsWith(`/api/assistants/a1/eval/${path}`) && (init?.method ?? "GET") === method
    )
  return { onSearch, asked, calls }
}
const setup = () => screen.findByRole("region", { name: "İki ayarı karşılaştır" })
const startButton = () => screen.getByRole("button", { name: "İki ayarı karşılaştır" })
const value = async (label: string) =>
  within(await setup()).getByText(label, { selector: "dt" }).nextElementSibling?.textContent

beforeEach(() =>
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

describe("Yan yana koşu › kurma", () => {
  it("taban yayın; değişen ayar, tahmin, kalan hak ve uyarı", async () => {
    const { asked } = renderPanel()
    const card = await setup()
    const base = within(card).getByRole("combobox", { name: /Eski/ })
    expect(base).toHaveValue("production")
    expect(
      within(base)
        .getAllByRole("option")
        .map((o) => o.textContent)
    ).toEqual(["Yayındaki sürüm (v4)", "Kayıtlı taslak", "Test sürümü (v5)"])
    expect(within(card).getByRole("combobox", { name: /Yeni/ })).toBeDisabled()
    expect(card).toHaveTextContent("Değişen: Düşünme (Kapalı → Yüksek)")
    expect(within(card).getByText("kurma uyarısı")).toBeInTheDocument()
    await within(card).findByText("~40 dk")
    expect(await value("Soru")).toBe("60")
    expect(await value("Tahmini token")).toBe("~960.000")
    expect(await value("Günlük haktan")).toBe("2 (kalan 8)")
    expect(card).toHaveTextContent("Tahmin önceki koşularına dayanır; yargıcın harcadığı token dahil değildir.")
    expect(card).not.toHaveTextContent(/soru var|birden değişti/)
    await userEvent.selectOptions(base, "test")
    expect(asked).toHaveBeenLastCalledWith("test")
  })

  it("sürümü olmayan asistanda yalnız kayıtlı taslak", async () => {
    renderPanel({ environments: { production: null, test: null } })
    const base = within(await setup()).getByRole("combobox", { name: /Eski/ })
    expect(base).toHaveValue("draft")
    expect(within(base).getAllByRole("option")).toHaveLength(1)
  })

  it("değişmemiş formda da formun tanımı ve tabanı gider; başlayınca kendi çifti açılır", async () => {
    const { calls, onSearch } = renderPanel()
    await setup()
    await userEvent.selectOptions(within(await setup()).getByRole("combobox", { name: "Tekrar" }), "3")
    await waitFor(() => expect(calls("estimate?repeats=3")).toHaveLength(1))
    await userEvent.click(startButton())
    await waitFor(() => expect(onSearch).toHaveBeenLastCalledWith({ tab: "compare", base: undefined, other: "form" }))
    expect(JSON.parse(String(calls("runs", "POST")[0][1]?.body))).toEqual({
      draft: FORM,
      base: "production",
      repeats: 3,
    })
  })

  it("az soru ve birden çok ayar uyarır, başlatma açık", async () => {
    renderPanel({ cases: 12, changes: [{ name: "Talimat" }, { name: "Düşünme", value: "Kapalı → Yüksek" }] })
    const card = await setup()
    expect(card).toHaveTextContent(
      "Bu sette 12 soru var. Her soru 1 kez sorulursa büyük bir fark bile gözden kaçabilir. Bu tekrar sayısında en az 60 soru öneririz."
    )
    expect(card).toHaveTextContent("Değişen: Talimat, Düşünme (Kapalı → Yüksek)")
    expect(card).toHaveTextContent(
      "İki ayar birden değişti: Talimat ve Düşünme. Fark çıkarsa hangisinden geldiği bilinemez."
    )
    expect(startButton()).toBeEnabled()
    cleanup()
    renderPanel({ changes: ["Model", "Akış", "Talimat"].map((name) => ({ name })) })
    expect(await setup()).toHaveTextContent("3 ayar birden değişti: Model, Akış ve Talimat.")
  })

  it.each([
    [1, 60],
    [2, 40],
    [3, 30],
    [5, 25],
  ])("az soru: %i tekrarda %i soruda uyarı yok, bir altında var; tekrarla değişir (DKD)", async (repeats, enough) => {
    for (const cases of [enough, enough - 1]) {
      renderPanel({ cases })
      const card = await setup()
      await userEvent.selectOptions(within(card).getByRole("combobox", { name: "Tekrar" }), String(repeats))
      const warning = `Bu sette ${cases} soru var. Her soru ${repeats} kez sorulursa büyük bir fark bile gözden kaçabilir. Bu tekrar sayısında en az ${enough} soru öneririz.`
      if (cases < enough) expect(card).toHaveTextContent(warning)
      else expect(card).not.toHaveTextContent("soru var")
      cleanup()
    }
  })

  it("hak yetmiyor: neden yazılı, düğme kapalı", async () => {
    renderPanel({ estimate: { ...ESTIMATE, runs_left: 1 } })
    expect(
      await screen.findByText(/Karşılaştırma 2 hak kullanır, 1 hakkın kaldı\. Yarın yeniden deneyebilirsin\./)
    ).toBeInTheDocument()
    expect(startButton()).toBeDisabled()
  })

  it("tahmin yok: nedeni yazılır, tahmin cümlesi çıkmaz; hak yine görünür", async () => {
    renderPanel({ estimate: { ...ESTIMATE, duration_ms: null, tokens: null } })
    await screen.findByText("Tahmin yok: bu asistanda biten değerlendirme yok")
    expect(await value("Günlük haktan")).toBe("2 (kalan 8)")
    expect(screen.queryByText(/Tahmin önceki koşularına/)).toBeNull()
    expect(startButton()).toBeEnabled()
  })

  it("tahmin ucu hata verirse tahmin yazılmaz, başlatma açık", async () => {
    const { calls } = renderPanel({ estimate: apiError(500, "internal_error") })
    const card = await setup()
    await waitFor(() => expect(calls("estimate")).toHaveLength(1))
    expect(card).not.toHaveTextContent(/Tahmin|Günlük haktan/)
    expect(startButton()).toBeEnabled()
  })

  it("iki taraf aynı: uyarı, Değişen satırı yok, düğme kapalı", async () => {
    renderPanel({ changes: [] })
    const card = await setup()
    expect(card).toHaveTextContent(
      "İki taraf aynı ayarda; formda bir ayarı değiştir. Skill içeriğindeki değişiklik burada ayar sayılmaz."
    )
    expect(card).not.toHaveTextContent("Değişen:")
    expect(startButton()).toBeDisabled()
  })

  it("taban okunamadı: fark satırı yok, başlatma açık (Ş7)", async () => {
    renderPanel({ changes: null })
    expect(await setup()).not.toHaveTextContent(/Değişen:|aynı ayarda/)
    expect(startButton()).toBeEnabled()
  })

  it.each([
    [403, "eval_role_insufficient", "rolün bu asistanı denemeye yetmiyor. Kurum yöneticinden iste."],
    [422, "eval_same_settings", "İki taraf aynı ayarda; formda bir ayarı değiştir."],
  ])("başlatma hatası %i %s kartta yazılır", async (status, code, text) => {
    renderPanel({ post: apiError(status, code) })
    await setup()
    await userEvent.click(startButton())
    expect(within(await setup()).getByRole("alert")).toHaveTextContent(text)
  })

  it("soru yoksa kurma kartı yok", async () => {
    renderPanel({ cases: 0, runs: [] })
    expect(await screen.findByRole("button", { name: "Soru ekle" })).toBeInTheDocument()
    expect(screen.queryByRole("region", { name: "İki ayarı karşılaştır" })).toBeNull()
  })

  it("İngilizce", async () => {
    renderPanel({ cases: 12, changes: [{ name: "A" }, { name: "B" }] })
    await setup()
    await act(() => setLanguage("en"))
    try {
      expect(screen.getByText("This set has 12 questions.")).toBeInTheDocument()
      expect(screen.getByText(/If each question is asked 1 time, even a large difference/)).toBeInTheDocument()
      expect(screen.getByText(/^A and B\. If there is a difference/)).toBeInTheDocument()
    } finally {
      await act(() => setLanguage("tr"))
    }
  })
})

describe("Yan yana koşu › sürerken", () => {
  const arms = [
    { ...BASE_ARM, status: "running", done: 40 },
    { ...FORM_ARM, status: "running", done: 50 },
  ] as EvalRun[]

  it.each([
    ["taban önce", arms],
    ["form önce", arms.toReversed()],
  ])("iki kolun toplamı, kalan süre ve tek Durdur (%s)", async (_, pair) => {
    const { calls } = renderPanel({ runs: [...pair, OLD] })
    expect(await screen.findByText("90 / 240 cevap değerlendirildi")).toBeInTheDocument()
    expect(screen.getByRole("progressbar", { name: "Karşılaştırma ilerlemesi" })).toBeInTheDocument()
    expect(await screen.findByText(/Yaklaşık 25 dakika kaldı\. Sayfadan ayrılabilirsin/)).toBeInTheDocument()
    expect(screen.queryByRole("table", { name: "Ölçütler" })).toBeNull()
    expect(screen.queryByText(/ikinci bir koşu gerekir/)).toBeNull()
    expect(startButton()).toBeDisabled()
    await userEvent.click(screen.getByRole("button", { name: "Durdur" }))
    await waitFor(() => expect(calls("runs/form/cancel", "POST")).toHaveLength(1))
  })

  it("tahmin yoksa kalan süre yazılmaz", async () => {
    renderPanel({ runs: arms, estimate: { ...ESTIMATE, duration_ms: null } })
    expect(await screen.findByText(/^Sayfadan ayrılabilirsin; arka planda sürer/)).toBeInTheDocument()
  })
})

describe("Yan yana koşu › sonuç ve geçmiş", () => {
  const pairs: [string, EvalRun[]][] = [
    ["taban önce", [BASE_ARM, FORM_ARM, OLD]],
    ["form önce", [FORM_ARM, BASE_ARM, OLD]],
  ]

  it.each(pairs)("varsayılan çift kendi iki kolu; değişen ayar ve süre kararı (%s)", async (_, runs) => {
    const { calls } = renderPanel({ runs })
    const row = within((await screen.findByRole("rowheader", { name: /^Cevap süresi/ })).closest('[role="row"]')!)
    expect(row.getByText("Yeni daha yavaş")).toHaveClass("text-destructive")
    expect(row.getByText("33 soruda yeni, 7 soruda eski daha yavaş")).toBeInTheDocument()
    expect(calls("compare")[0][0]).toContain("?base=taban&other=form")
    expect(screen.getByText(/İki ayar birlikte koştu; sorular dönüşümlü soruldu\. Değişen ayar:/)).toHaveTextContent(
      "Değişen ayar: DüşünmeSkill içeriğindeki değişiklik burada yazmaz."
    )
    const labels = screen.getAllByRole("option", { selected: true }).map((o) => o.textContent)
    expect(labels).toContainEqual(expect.stringMatching(/^Yayındaki v4 · 28 Ara .* · 3 tekrar$/))
    expect(labels).toContainEqual(expect.stringMatching(/^Formdaki ayar · 28 Ara .* · 3 tekrar$/))
  })

  it.each([null, []])("değişen ayar gelmediyse (%o) o cümle yok", async (changed_settings) => {
    renderPanel({ runs: pairs[0][1], compare: { ...RESULT, changed_settings } })
    expect(await screen.findByText(/İki ayar birlikte koştu/)).toBeInTheDocument()
    expect(screen.queryByText(/Değişen ayar:|Skill içeriğindeki değişiklik burada yazmaz/)).toBeNull()
  })

  it("aynı ada düşen alan bir kez, bilinmeyen alan ham adıyla; taban taslaksa skill notu yok", async () => {
    renderPanel({
      runs: [FORM_ARM, { ...BASE_ARM, target: "draft", version: null }],
      compare: { ...RESULT, changed_settings: ["mcp", "mcp_write", "mcp_write_connections", "yeni_alan"] },
    })
    expect(await screen.findByText("Bağlı sistemler, Onaylı yazma, yeni_alan")).toBeInTheDocument()
    expect(screen.queryByText(/Skill içeriğindeki değişiklik burada yazmaz/)).toBeNull()
  })

  it.each([
    [38, 2, "38 soruda yeni daha yavaş, ama fark %5’in altında"],
    [2, 38, "38 soruda yeni daha hızlı, ama fark %5’in altında"],
  ])("süre farkı çok küçük (%i / %i)", async (other_higher, base_higher, text) => {
    const criteria = [{ ...RESULT.criteria[0], decision: "too_small" as const, other_higher, base_higher }]
    renderPanel({ runs: pairs[0][1], compare: { ...RESULT, criteria } })
    expect(await screen.findByText(text)).toBeInTheDocument()
  })

  it("koşu yarıda kaldıysa nedeni yazılır, önceki sonuç durur", async () => {
    const failed = { status: "failed", error: "eval_no_documents" } as const
    renderPanel({
      runs: [{ ...FORM_ARM, ...failed }, { ...BASE_ARM, ...failed }, OLD],
      search: { tab: "compare", other: "form" },
    })
    expect(await screen.findByRole("alert")).toHaveTextContent("Koşu tamamlanamadı:")
  })

  it.each(pairs)("Sonuçlar form kolunu açar (%s)", async (_, runs) => {
    const { calls } = renderPanel({ runs, search: {} })
    await screen.findByText("Başarı")
    expect(calls("runs/").map(([url]) => url)).toEqual(["/api/assistants/a1/eval/runs/form"])
  })

  it.each(pairs)("Geçmiş: art arda iki satır, form kolu önce (%s)", async (_, runs) => {
    renderPanel({ runs, search: { tab: "history" } })
    const rows = within(await screen.findByRole("list", { name: "Geçmiş" })).getAllByRole("listitem")
    expect(rows).toHaveLength(3)
    expect(rows[0]).toHaveTextContent(/%82.*Yan yana · yeni.*Kaydedilmemiş ayarlar.* · Taslak · 3 tekrar/)
    expect(rows[1]).toHaveTextContent(/%71.*Yan yana · eski.* · Yayındaki v4 · 3 tekrar/)
    expect(rows[1]).not.toHaveTextContent("Kaydedilmemiş ayarlar")
    expect(rows[2]).not.toHaveTextContent("Yan yana")
  })
})
