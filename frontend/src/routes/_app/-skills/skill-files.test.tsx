/** Skill düzenleyici › ek dosyalar (DYS): seçme, bırakma, reddetme, değiştirme, uyarı ve kaydedilen gövde. */
import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { TenantSkill } from "@/features/skills/api"
import { PENDING, me, renderRoute, stubApi } from "@/test/app-router"

const SKILL: TenantSkill = {
  body: "Fiyatı betikle bul.",
  category: "Satış",
  changed_at: "2026-12-29T08:20:00Z",
  changed_by: null,
  created_at: "2026-12-29T08:20:00Z",
  created_by: null,
  description: "Teklif hazırlar.",
  files: {},
  kind: "task",
  published_at: null,
  published_version: null,
  slug: "teklif",
  title: "Teklif hazırlama",
  tool_scope: [],
  updated_at: "2026-12-29T08:20:00Z",
} as unknown as TenantSkill
const file = (name: string, text: string | Uint8Array<ArrayBuffer> = "x") => new File([text], name)

async function open(files: Record<string, string> = {}, limits: object = {}, over: Partial<TenantSkill> = {}) {
  const skill = { ...SKILL, files, ...over }
  const saved = vi.fn()
  const fetch = stubApi({
    "/skills/teklif": () => {
      const init = (fetch.mock.lastCall as unknown as [string, RequestInit?])[1]
      if (init?.method !== "PUT") return skill
      const body = JSON.parse(String(init.body))
      saved(body)
      return { ...skill, ...body }
    },
    "/skills/teklif/versions": [],
    "/skills/teklif/usage": [],
    "/skills/teklif/scan": PENDING,
    "/tenants/me": { id: "t1", name: "Örnek", slug: "ornek", setup_state: "done", limits },
  })
  await renderRoute("/skills/teklif", me(["studio.skills.manage"]))
  const section = within(await screen.findByRole("region", { name: /^Ek dosyalar/ }))
  return { section, saved }
}
const region = () => screen.getByRole("region", { name: /^Ek dosyalar/ })
/** İlk gizli girdi seçme düğmesinin, sonrakiler satırların "Değiştir"i. */
const input = (i = 0) => region().querySelectorAll<HTMLInputElement>("input[type=file]")[i]
const pick = (files: File[], i = 0) => fireEvent.change(input(i), { target: { files } })
const paths = () => screen.queryAllByLabelText("Dosya yolu").map((e) => (e as HTMLInputElement).value)
const save = () => userEvent.click(screen.getByRole("button", { name: "Taslağı kaydet" }))

afterEach(() => vi.unstubAllGlobals())

describe("skill ek dosyaları", () => {
  it("karışık seçimde uygun olanlar girer, ötekiler adı ve nedeniyle reddedilir; kapalı satırın içeriği kaydedilir", async () => {
    const { section, saved } = await open()
    expect(input()).toHaveAttribute("multiple")
    pick([
      file("teklif.py", "a = 1\r\nb = 2"),
      file("logo.png"),
      file("eski.txt", new Uint8Array([0x61, 0xfe])),
      file("SKILL.md"),
      file("şablon.md"),
      file("Şablon .md".replace(" ", ""), "ikinci"),
      file("sablon.md", "üçüncü"),
    ])
    const alert = await section.findByRole("alert")
    expect(paths()).toEqual(["scripts/teklif.py", "references/sablon.md", "references/Sablon.md"])
    expect(
      within(alert)
        .getAllByText(/:/)
        .map((p) => p.textContent)
    ).toEqual([
      "logo.png: yalnız metin dosyası eklenebilir.",
      "eski.txt: metin olarak okunamadı. UTF-8 olarak kaydedip yeniden seç.",
      "SKILL.md: Bu dosya yönergenin kendisi; metnini Yönerge alanına yapıştır.",
      "sablon.md: bu seçimdeki başka bir dosyayla aynı yola düşüyor (references/sablon.md).",
    ])
    expect(section.getByText("11 bayt · 2 satır", { normalizer: (s) => s.replace(/\u00a0/g, " ") })).toBeInTheDocument()
    expect(screen.queryByLabelText("scripts/teklif.py içeriği")).toBeNull()
    await save()
    await waitFor(() => expect(saved).toHaveBeenCalled())
    expect(saved.mock.calls[0][0].files).toEqual({
      "scripts/teklif.py": "a = 1\r\nb = 2",
      "references/sablon.md": "x",
      "references/Sablon.md": "ikinci",
    })
  })

  it("bırakılan dosya eklenir; aynı ad var olan satırın yerine geçer, Değiştir yolu korur", async () => {
    await open({ "references/liste.md": "eski", "scripts/a.py": "1" })
    const zone = screen.getByText("Dosyaları buraya bırak").closest(".border-dashed")
    if (!zone) throw new Error("bırakma alanı yok")
    fireEvent.drop(zone, { dataTransfer: { files: [file("liste.md", "yeni")] } })
    expect(await screen.findByText(/Yeni içerikle değişti/)).toBeInTheDocument()
    expect(paths()).toEqual(["references/liste.md", "scripts/a.py"])
    await userEvent.click(screen.getByRole("button", { name: "references/liste.md: İçerik" }))
    const text = screen.getByLabelText("references/liste.md içeriği")
    expect(text).toHaveValue("yeni")

    pick([file("bambaska.txt", "daha yeni")], 1)
    await waitFor(() => expect(text).toHaveValue("daha yeni"))
    expect(paths()).toEqual(["references/liste.md", "scripts/a.py"])
    pick([file("resim.png")], 1)
    expect(await screen.findByRole("alert")).toHaveTextContent("resim.png: yalnız metin dosyası eklenebilir.")
    expect(text).toHaveValue("daha yeni")
    await save()
    await waitFor(() => expect(screen.queryByText(/Yeni içerikle değişti/)).toBeNull())
  })

  it("aynı yolu taşıyan iki satırda Değiştir yalnız kendi satırını değiştirir; not da onda", async () => {
    await open({ "references/a.md": "A", "references/b.md": "B" })
    const second = screen.getAllByLabelText("Dosya yolu")[1]
    await userEvent.clear(second)
    await userEvent.type(second, "references/a.md")
    for (const button of screen.getAllByRole("button", { name: "references/a.md: İçerik" }))
      await userEvent.click(button)
    pick([file("yeni.md", "YENI")], 2)
    const note = await screen.findByText(/Yeni içerikle değişti/)
    expect(screen.getAllByLabelText("references/a.md içeriği").map((e) => (e as HTMLTextAreaElement).value)).toEqual([
      "A",
      "YENI",
    ])
    expect(note.closest("li")).toContainElement(second)
  })

  it("okunurken satırlar değişirse: kayan satır bulunur, kalkan satırdan vazgeçilir", async () => {
    await open({ "references/a.md": "A", "references/b.md": "B", "references/c.md": "C" })
    const slow = file("yeni.md")
    let done: (bytes: ArrayBuffer) => void = () => {}
    vi.spyOn(slow, "arrayBuffer").mockReturnValue(new Promise((resolve) => (done = resolve)))
    const finish = () => done(new TextEncoder().encode("YENI").buffer)
    pick([slow], 2)
    await userEvent.click(screen.getByRole("button", { name: "references/a.md: kaldır" }))
    finish()
    expect((await screen.findByText(/Yeni içerikle değişti/)).closest("li")).toContainElement(
      screen.getAllByLabelText("Dosya yolu")[0]
    )
    await userEvent.click(screen.getByRole("button", { name: "references/b.md: İçerik" }))
    expect(screen.getByLabelText("references/b.md içeriği")).toHaveValue("YENI")

    pick([slow], 1)
    await userEvent.click(screen.getByRole("button", { name: "references/b.md: kaldır" }))
    finish()
    pick([file("resim.png")]) // sonraki işin iletisi: önceki okuma da bitti
    expect(await screen.findByRole("alert")).toHaveTextContent("resim.png")
    expect(paths()).toEqual(["references/c.md"])
    expect(screen.queryByText(/Yeni içerikle değişti/)).toBeNull()
  })

  it("dosya okunamazsa kodlama hatasından ayrı ileti", async () => {
    await open()
    const gone = file("gitti.md")
    vi.spyOn(gone, "arrayBuffer").mockRejectedValue(new DOMException("x", "NotReadableError"))
    pick([gone])
    expect(await screen.findByRole("alert")).toHaveTextContent(/^gitti\.md: Dosya okunamadı\. Yeniden seçip dene\.$/)
    expect(paths()).toEqual([])
  })

  it("kısıt kurumdan: sayı dolunca yeni dosya reddedilir, boş dosya pasif, aynı ad yine değişir", async () => {
    await open({ "references/a.md": "", "references/b.md": "" }, { skill_files_max: 2 })
    expect(await screen.findByText(/^2 \/ 2 dosya/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Boş dosya yaz" })).toBeDisabled()
    pick([file("c.md"), file("b.md", "yeni b")])
    expect(await screen.findByRole("alert")).toHaveTextContent("c.md: en çok 2 dosya.")
    expect(paths()).toEqual(["references/a.md", "references/b.md"])
    expect(screen.getByLabelText("references/b.md içeriği")).toHaveValue("yeni b")
  })

  it("çok büyük dosya okunmaz; sınırla eşik arasındaki okunup sadeleşmiş boyutuyla karara bağlanır", async () => {
    await open({}, { skill_total_max_bytes: 10 })
    await screen.findByText(/toplam 10.bayt/)
    const huge = file("a.md", "x".repeat(34))
    const crlf = file("b.md", "\r\n".repeat(10)) // 20 bayt → 10
    const big = file("c.md", "x".repeat(11))
    const reads = [huge, crlf, big].map((f) => vi.spyOn(f, "arrayBuffer"))
    pick([huge, crlf, big])
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent(/a\.md: toplam 10.bayt sınırını aşıyor\.c\.md: toplam 10.bayt sınırını aşıyor\.$/)
    expect(paths()).toEqual(["references/b.md"])
    expect(reads.map((r) => r.mock.calls.length)).toEqual([0, 1, 1])
  })

  it("elle yazılan içerik de toplam sınıra sayılır; küçülünce hata kalkar", async () => {
    const { section, saved } = await open({}, { skill_total_max_bytes: 10 })
    await screen.findByText(/toplam 10.bayt/)
    await userEvent.click(section.getByRole("button", { name: "Boş dosya yaz" }))
    expect(paths()).toEqual(["references/dosya-1.md"])
    const text = screen.getByLabelText("references/dosya-1.md içeriği")
    await userEvent.type(text, "12345678901")
    await save()
    expect(await section.findByRole("alert")).toHaveTextContent(/Ek dosyaların toplamı en çok 10.bayt olabilir\./)
    expect(saved).not.toHaveBeenCalled()
    await userEvent.type(text, "{Backspace}")
    await waitFor(() => expect(section.queryByRole("alert")).toBeNull())
  })

  it("içeriği boş dosya kaydedilmez: hata satırda, içerik kapalıyken de görünür; doldurunca kalkar", async () => {
    const { section, saved } = await open({ "references/a.md": "A" })
    const message = "Dosya boş, içeriğini ekle ya da kaldır"
    await userEvent.click(section.getByRole("button", { name: "Boş dosya yaz" }))
    await save()
    const row = (await section.findByText(message)).closest("li")
    expect(row).toContainElement(screen.getAllByLabelText("Dosya yolu")[1])
    const text = screen.getByLabelText("references/dosya-1.md içeriği")
    expect(text).toHaveAccessibleDescription(message)
    await userEvent.type(text, " ")
    await userEvent.click(section.getByRole("button", { name: "references/dosya-1.md: Kapat" }))
    await save()
    expect(section.getByText(message)).toBeInTheDocument()
    expect(saved).not.toHaveBeenCalled()

    await userEvent.click(section.getByRole("button", { name: "references/dosya-1.md: İçerik" }))
    await userEvent.type(screen.getByLabelText("references/dosya-1.md içeriği"), "x")
    await waitFor(() => expect(section.queryByText(message)).toBeNull())
    await save()
    await waitFor(() => expect(saved).toHaveBeenCalled())
    expect(saved.mock.calls[0][0].files).toEqual({ "references/a.md": "A", "references/dosya-1.md": " x" })
  })

  it("yönergede geçen dosya ekli değilse uyarır, ekleyince kalkar; kaydı engellemez", async () => {
    const { saved } = await open({}, {}, { body: "python skills/teklif/scripts/teklif.py" })
    const warning = "Yönergede scripts/teklif.py geçiyor ama bu dosya ekli değil. Asistan onu bulamaz."
    const note = () => within(region()).queryByRole("status")
    expect(note()).toHaveTextContent(warning)
    await userEvent.type(screen.getByLabelText("Yönerge"), " ara")
    await save()
    await waitFor(() => expect(saved).toHaveBeenCalled())
    pick([file("teklif.py")])
    await waitFor(() => expect(note()).toBeNull())
  })

  it("dosya adı ve içeriği düz metin; kaldırınca odak Dosya seç'te", async () => {
    const { section } = await open()
    pick([file("<img src=x>.png"), file("a.html", "<img src=x onerror=alert(1)>")])
    expect(await section.findByRole("alert")).toHaveTextContent("<img src=x>.png: yalnız metin")
    await userEvent.click(section.getByRole("button", { name: "references/a.html: İçerik" }))
    expect(screen.getByLabelText("references/a.html içeriği")).toHaveValue("<img src=x onerror=alert(1)>")
    expect(region().querySelector("img")).toBeNull()
    await userEvent.click(section.getByRole("button", { name: "references/a.html: kaldır" }))
    expect(paths()).toEqual([])
    expect(section.getByRole("button", { name: "Dosya seç" })).toHaveFocus()
  })
})
