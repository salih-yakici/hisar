import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { ApiError } from "@/lib/api-error"
import { ExportTemplateButton } from "@/features/assistants/components/lifecycle/export-template-button"

const exportTemplate = vi.fn()
vi.mock("../../api", () => ({ exportTemplate: (...a: unknown[]) => exportTemplate(...a) }))
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
vi.mock("sonner", () => ({ toast }))

describe("ExportTemplateButton (SD)", () => {
  beforeEach(() => {
    exportTemplate.mockReset()
    toast.success.mockReset()
    toast.error.mockReset()
    URL.createObjectURL = vi.fn(() => "blob:x")
    URL.revokeObjectURL = vi.fn()
  })

  it("seçili sürümü YAML olarak indirir", async () => {
    exportTemplate.mockResolvedValue("slug: ik\n")
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {})
    render(<ExportTemplateButton id="a1" slug="ik" version={3} />)
    fireEvent.click(screen.getByRole("button", { name: "Şablon olarak dışa aktar" }))
    await waitFor(() => expect(toast.success).toHaveBeenCalled())
    expect(exportTemplate).toHaveBeenCalledWith("a1", 3)
    expect(click).toHaveBeenCalled()
  })

  it("hatada Türkçe ileti gösterir, ham kod değil", async () => {
    exportTemplate.mockRejectedValue(new ApiError(422, "template_export_invalid", null))
    render(<ExportTemplateButton id="a1" slug="ik" />)
    fireEvent.click(screen.getByRole("button", { name: "Şablon olarak dışa aktar" }))
    await waitFor(() => expect(toast.error).toHaveBeenCalled())
    expect(String(toast.error.mock.calls[0][0])).toContain("şablon olarak dışa aktarılamıyor")
  })
})
