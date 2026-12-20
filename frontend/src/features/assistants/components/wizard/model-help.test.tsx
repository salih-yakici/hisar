/** Sihirbaz › Model alanı (GR): resim okuyan modelde rozet; katalogda görme modeli varsa ek düğmesinin kuralı. */
import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { ModelHelp } from "@/features/assistants/components/wizard/model-help"

const STRONG = { role: "strong", name: "hisar-qwen4", context: 65536, vision: { max_images: 4 } }
const MEDIUM = { role: "medium", name: "hisar-qwen3.8", context: 32768 }
const RULE =
  "Resim okuyabilen bir model seçersen kişiler bu asistana resim ekleyebilir (kurumda sohbette resim açıksa). Metin modelinde ek düğmesi yalnız dosya kabul eder."

describe("ModelHelp", () => {
  it("görme modeli seçili: bağlam, rozet ve kural", () => {
    render(<ModelHelp model="strong" models={[STRONG, MEDIUM]} />)
    expect(screen.getByText(/Bağlam: 65\.536 token/)).toBeInTheDocument()
    expect(screen.getByText("Resim okuyabilir")).toBeInTheDocument()
    expect(screen.getByText(RULE)).toBeInTheDocument()
  })

  it("metin modeli seçili: rozet yok, kural yine görünür (katalogda görme modeli var)", () => {
    render(<ModelHelp model="medium" models={[STRONG, MEDIUM]} />)
    expect(screen.queryByText("Resim okuyabilir")).toBeNull()
    expect(screen.getByText(RULE)).toBeInTheDocument()
  })

  it("katalogda görme modeli yok: yalnızca bağlam", () => {
    render(<ModelHelp model="medium" models={[MEDIUM]} />)
    expect(screen.getByText(/Bağlam: 32\.768 token/)).toBeInTheDocument()
    expect(screen.queryByText("Resim okuyabilir")).toBeNull()
    expect(screen.queryByText(RULE)).toBeNull()
  })

  it("bilinmeyen model: hiçbir şey çizmez", () => {
    const { container } = render(<ModelHelp model="eski" models={[STRONG]} />)
    expect(container).toBeEmptyDOMElement()
  })
})
