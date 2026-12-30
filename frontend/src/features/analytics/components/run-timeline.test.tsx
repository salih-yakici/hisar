/** Koşu ekranı: her olay türü kendi satırıyla (AKK); içeriksiz adımlar, kişiler ve süzgeç (KAY). */
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import type { RunDetail, RunEvent } from "../types"
import { RunTimeline } from "./run-timeline"

const run = (timeline: RunEvent[]): RunDetail => ({
  id: "r1",
  api_run_id: null,
  assistant_name: "İK asistanı",
  assistant_slug: "ik",
  channel: "portal",
  completion_tokens: 40,
  context_tokens: 0,
  duration_ms: 2400,
  error_category: null,
  error_code: null,
  fallback_used: false,
  finish: "answered",
  guard_rule: null,
  history_dropped: 0,
  model_role: "strong",
  outcome: "answered",
  prompt_tokens: 300,
  request_id: null,
  retries: 0,
  started_at: "2026-12-02T09:00:00Z",
  timeline,
  tool_calls: [],
  turns: 1,
})

const card = () => within(screen.getByRole("region", { name: "Ne yaptı" }))
/** Üst düzey satırların görünen metni, sırayla */
const shown = () => [...card().getByRole("list", { name: "Adımlar" }).children].map((li) => li.textContent)
function rows(timeline: RunEvent[]) {
  render(<RunTimeline run={run(timeline)} />)
  return shown()
}
const fact = (name: string) => screen.getByText(name, { selector: "dt" }).nextSibling?.textContent
const person = { id: "u1", email: "deniz@kurgu.test" }

describe("koşu ekranı: satırlar", () => {
  it("ön kontrol: etiket ve kararın ayrıntısı; yedek model etiketi yok", () => {
    expect(
      rows([
        { k: "route", search: true, reason: "model", phase: "guard", ms: 300 },
        { k: "route", search: false, reason: "model" },
        { k: "route", search: true, reason: "timeout" },
      ])
    ).toEqual([
      "Kaynak koruması ön kontrolüdoküman gerekli0,3 sn",
      "Arama ön kontrolüdoküman gerekmez",
      "Arama ön kontrolükarar verilemedi, arandı",
    ])
  })

  it("model turu, yeniden deneme ve yedek model", () => {
    expect(
      rows([
        { k: "model", tools: 1, ms: 900, tokens: 120 },
        { k: "model", problem: "empty", fallback: true },
        { k: "retry", reason: "empty" },
        { k: "fallback", reason: "gateway_unavailable" },
        { k: "model", ms: 5600, tokens: 1240 },
      ])
    ).toEqual([
      "Düşündü1 araç istedi · 120 token0,9 sn",
      "Düşündüboş cevap · yedek model",
      "Yeniden istendiboş cevap",
      "Yedek modele geçildimodel servisine ulaşılamadı",
      "Cevabı yazdı1.240 token5,6 sn",
    ])
  })

  it("araçlar: skill, kodun dili, bağlı sistem, bilinmeyen araç ve hata nedeni", () => {
    expect(
      rows([
        { k: "tool", tool: "skill:teklif-hazirlama", ok: true, ms: 100 },
        { k: "tool", tool: "run_code", ok: true, language: "python" },
        { k: "tool", tool: "run_code", ok: false, language: "python", error: "failed" },
        { k: "tool", tool: "run_code", ok: false, error: "timeout" },
        { k: "tool", tool: "mcp:Jira/create_issue", ok: true },
        { k: "tool", tool: "mcp:Jira/create_issue", ok: true, pending: true },
        { k: "tool", tool: "mcp:Jira/search", ok: false, error: "unreachable" },
        { k: "tool", tool: "yeni_arac", ok: true, count: 2 },
        { k: "tool", tool: "calculate", ok: false, error: "yeni_hata" },
      ])
    ).toEqual([
      "Skill yüklediteklif-hazirlama0,1 sn",
      "Kod çalıştırdıPython · başarılı",
      "Kod çalıştırdıPython · hata döndü",
      "Kod çalıştırdızaman aşımı",
      "Bağlı sistemde işlem yaptıJira › create_issue",
      "Bağlı sistemde işlem yaptıJira › create_issue · onay bekliyor",
      "Bağlı sistemde işlem yaptıJira › search · ulaşılamadı",
      "yeni_arac2 kayıt",
      "Hesap yaptıyeni_hata",
    ])
  })

  it("alt görevin iç adımları iç içe", () => {
    render(
      <RunTimeline
        run={run([
          {
            k: "tool",
            tool: "sub_task:general",
            ok: true,
            ms: 9800,
            steps: [
              { tool: "web_search", ok: true, count: 8, ms: 1900 },
              { tool: "search_documents", ok: true, count: 4 },
            ],
          },
        ])}
      />
    )
    expect(card().getByText("2 adım")).toBeInTheDocument()
    const [, inner] = card().getAllByRole("list")
    expect([...inner.children].map((li) => li.textContent)).toEqual([
      "Web'de aradı8 kayıt1,9 sn",
      "Doküman aradı4 kayıt",
    ])
  })

  it("üretilen dosya: sayı, tür ve boyut ayrı satırda ve özette", () => {
    const [, one, many, plain] = rows([
      { k: "tool", tool: "run_code", ok: true, file_count: 1, file_types: ["pdf"], file_bytes: 86016 },
      { k: "tool", tool: "create_presentation", ok: true, file_count: 3 },
    ])
    expect(one).toBe("Dosya üretti1 PDF · 84\u00a0KB")
    expect(many).toBe("Sunum hazırladıbaşarılı")
    expect(plain).toBe("Dosya üretti3 dosya")
    expect(fact("Üretilen dosya")).toBe("4")
  })

  it("onay kararı ve veren kişi; kişi çıkarılmışsa bilgi yok", () => {
    expect(
      rows([
        { k: "approval", tool: "mcp:Jira/create_issue", decision: "approve", approver: person, ms: 1200 },
        { k: "approval", tool: "mcp:Jira/create_issue", decision: "edit", approver: null },
        { k: "approval", tool: "mcp:Jira/create_issue", decision: "reject", approver: person },
        { k: "approval", tool: "mcp:Jira/create_issue", decision: "respond", approver: person },
      ])
    ).toEqual([
      "Yazma işlemi onaylandıJira › create_issue · onaylayan: deniz@kurgu.test1,2 sn",
      "Yazma işlemi düzenlenip onaylandıJira › create_issue · onaylayan: Kişi bilgisi yok",
      "Yazma işleminden vazgeçildiJira › create_issue · kararı veren: deniz@kurgu.test",
      "Yazma işlemi yapılmadı, not iletildiJira › create_issue · kararı veren: deniz@kurgu.test",
    ])
  })

  it("plan ve bellek notu onayı kendi başlığıyla; araç adı yazılmaz", () => {
    const decisions = ["approve", "edit", "reject", "respond", null] as const
    const approvals = (tool: string) =>
      decisions.map((decision): RunEvent => ({ k: "approval", tool, decision, approver: person }))
    const by = (approved: string[], rest: string[]) => [
      ...approved.map((x) => `${x}onaylayan: deniz@kurgu.test`),
      ...rest.map((x) => `${x}kararı veren: deniz@kurgu.test`),
    ]
    const { unmount } = render(<RunTimeline run={run(approvals("mcp:Plan/write_todos"))} />)
    expect(shown()).toEqual(
      by(
        ["Plan onaylandı", "Plan düzenlenip onaylandı"],
        ["Plandan vazgeçildi", "Plan onaylanmadı, not iletildi", "Plan onayı"]
      )
    )
    unmount()
    const memory = by(
      ["Bellek notu onaylandı", "Bellek notu düzenlenip onaylandı"],
      ["Bellek notundan vazgeçildi", "Bellek notu onaylanmadı, not iletildi", "Bellek notu onayı"]
    )
    expect(
      rows([...approvals("mcp:Belleğim/remember_user"), ...approvals("mcp:Asistan belleği/propose_memory")])
    ).toEqual([...memory, ...memory])
  })

  it("vazgeçilen işlem yapılmış gibi yazılmaz; öteki hatalarda başlık değişmez", () => {
    expect(
      rows([
        { k: "tool", tool: "mcp:Plan/write_todos", ok: false, error: "rejected" },
        { k: "tool", tool: "mcp:Belleğim/remember_user", ok: false, error: "rejected" },
        { k: "tool", tool: "mcp:Jira/create_issue", ok: false, error: "rejected" },
        { k: "tool", tool: "mcp:Jira/create_issue", ok: false, error: "tool_error" },
      ])
    ).toEqual([
      "Plan onayıkullanıcı vazgeçti",
      "Bellek notu onayıkullanıcı vazgeçti",
      "Yazma işlemi yapılmadıJira › create_issue · kullanıcı vazgeçti",
      "Bağlı sistemde işlem yaptıJira › create_issue · hata döndü",
    ])
  })

  it("vazgeçilen işlem tek satır: karar satırı kalır, aynı aracın adımı düşer; kararı olmayan ret kendi satırında", () => {
    const declined = (tool: string): RunEvent => ({ k: "tool", tool, ok: false, error: "rejected" })
    const decided = (tool: string, decision: "approve" | "reject" | "respond"): RunEvent => ({
      k: "approval",
      tool,
      decision,
      approver: person,
    })
    expect(
      rows([
        decided("mcp:Plan/write_todos", "reject"),
        declined("mcp:Plan/write_todos"),
        // Paralel iki yazma: önce iki karar, sonra adımları
        decided("mcp:Jira/create_issue", "reject"),
        decided("mcp:Jira/add_comment", "respond"),
        declined("mcp:Jira/add_comment"),
        declined("mcp:Jira/create_issue"),
        declined("mcp:Jira/create_issue"),
        // Onaylanıp hata dönen yazma iki satır kalır
        decided("mcp:Jira/create_issue", "approve"),
        { k: "tool", tool: "mcp:Jira/create_issue", ok: false, error: "tool_error" },
      ])
    ).toEqual([
      "Plandan vazgeçildikararı veren: deniz@kurgu.test",
      "Yazma işleminden vazgeçildiJira › create_issue · kararı veren: deniz@kurgu.test",
      "Yazma işlemi yapılmadı, not iletildiJira › add_comment · kararı veren: deniz@kurgu.test",
      "Yazma işlemi yapılmadıJira › create_issue · kullanıcı vazgeçti",
      "Yazma işlemi onaylandıJira › create_issue · onaylayan: deniz@kurgu.test",
      "Bağlı sistemde işlem yaptıJira › create_issue · hata döndü",
    ])
  })

  it("adı gizlenen (mühürlü) bağlı sistemin onayında ham ad yok; kurumun Plan adlı bağlantısı yazma işlemi kalır", () => {
    expect(
      rows([
        { k: "approval", tool: "mcp", decision: "approve", approver: person },
        { k: "approval", tool: "mcp:Plan/create", decision: "approve", approver: person },
      ])
    ).toEqual([
      "Yazma işlemi onaylandıonaylayan: deniz@kurgu.test",
      "Yazma işlemi onaylandıPlan › create · onaylayan: deniz@kurgu.test",
    ])
  })

  it("araç sınırı: yerleşik araç ham adıyla değil, adımının başlığıyla", () => {
    const limited = [
      "calculate",
      "search_documents",
      "skill:teklif",
      "sub_task",
      "ask_assistant",
      "read_skill",
      "remember",
      "recall",
    ]
    expect(
      rows([
        { k: "tool", tool: "calculate", ok: true },
        ...limited.map((tool): RunEvent => ({ k: "limit", tool, count: 1 })),
      ]).slice(1)
    ).toEqual(
      [
        "“Hesap yaptı” adımı bu cevapta 1 kez kullanıldı, 1 çağrı yapılmadı",
        "“Doküman aradı” adımı · 1 çağrı yapılmadı",
        "“Skill yükledi · teklif” adımı · 1 çağrı yapılmadı",
        "“Alt görev açtı” adımı · 1 çağrı yapılmadı",
        "“Asistana sordu” adımı · 1 çağrı yapılmadı",
        "“Skill yükledi” adımı · 1 çağrı yapılmadı",
        "“Görev belleğine not aldı” adımı · 1 çağrı yapılmadı",
        "“Görev belleğine baktı” adımı · 1 çağrı yapılmadı",
      ].map((x) => `Araç sınırına takıldı${x}`)
    )
  })

  it("araç sınırı: kaç kez kullanıldı, kaç çağrı yapılmadı; sayılamıyorsa yalnız yapılmayan", () => {
    const calls: RunEvent[] = [
      { k: "tool", tool: "run_code", ok: true },
      { k: "tool", tool: "run_code", ok: true },
    ]
    const { unmount } = render(<RunTimeline run={run([...calls, { k: "limit", tool: "run_code", count: 1 }])} />)
    expect(shown()[2]).toBe("Araç sınırına takıldıKod çalıştırma bu cevapta 2 kez kullanıldı, 1 çağrı yapılmadı")
    unmount()
    const cut = rows([
      ...calls,
      { k: "limit", tool: "run_code", count: 1, dropped: 12 },
      { k: "limit", count: 3 },
      { k: "limit", tool: "mcp:Jira/search" },
    ])
    expect(cut.slice(2)).toEqual([
      "Araç sınırına takıldıKod çalıştırma · 1 çağrı yapılmadı",
      "Araç sınırına takıldı3 çağrı yapılmadı",
      "Araç sınırına takıldıJira › search",
    ])
    expect(card().getByText(/bazı adımlar gösterilmedi \(12\)/)).toBeInTheDocument()
  })

  it("adı yanıltan görünmez karakter işaretle görünür (K12)", () => {
    expect(rows([{ k: "tool", tool: "mcp:Jira/oku\u202Esil", ok: true }])[0]).toContain("Jira › oku[U+202E]sil")
  })
})

describe("koşu ekranı: süzgeç", () => {
  const timeline: RunEvent[] = [
    { k: "model", tools: 2 },
    { k: "tool", tool: "calculate", ok: true },
    { k: "tool", tool: "sub_task:arastir", ok: true, steps: [{ tool: "web_search", ok: false, error: "timeout" }] },
    { k: "tool", tool: "mcp:Jira/create_issue", ok: false, error: "rejected" },
    { k: "retry", reason: "empty" },
    { k: "limit", tool: "calculate", count: 1 },
  ]
  const filter = (name: string) =>
    within(screen.getByRole("group", { name: "Adım süzgeci" })).getByRole("button", { name })
  const titles = () =>
    shown().map((x) => /^(Düşündü|Hesap yaptı|Alt görev|Yazma|Yeniden|Araç sınırı)/.exec(x ?? "")?.[1])

  it("Araçlar model turunu, Sorunlar sorunsuz satırı gizler; iç adımdaki sorun üst adımı gösterir", async () => {
    render(<RunTimeline run={run(timeline)} />)
    expect(filter("Hepsi")).toHaveAttribute("aria-pressed", "true")
    expect(titles()).toHaveLength(6)
    await userEvent.click(filter("Araçlar"))
    expect(titles()).toEqual(["Hesap yaptı", "Alt görev", "Yazma", "Araç sınırı"])
    await userEvent.click(filter("Sorunlar"))
    expect(filter("Sorunlar")).toHaveAttribute("aria-pressed", "true")
    expect(filter("Hepsi")).toHaveAttribute("aria-pressed", "false")
    expect(titles()).toEqual(["Alt görev", "Yeniden", "Araç sınırı"]) // kullanıcının vazgeçmesi sorun değil
    expect(fact("Sorun")).toBe("3")
  })

  it("süzgece uyan adım yoksa söyler; çizelgesi olmayan eski koşuda süzgeç yok", async () => {
    const { rerender } = render(<RunTimeline run={run([{ k: "model" }])} />)
    await userEvent.click(filter("Sorunlar"))
    expect(card().getByText("Gösterilecek adım yok.")).toBeInTheDocument()
    rerender(<RunTimeline run={run([])} />)
    expect(card().getByText(/Bu koşu için ayrıntı yok/)).toBeInTheDocument()
    expect(screen.queryByRole("group")).not.toBeInTheDocument()
  })
})
