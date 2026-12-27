/** Görev onay kartı: önceki deneme zaman aşımına uğradıysa uyarı (CY2 adım 7), onay kutusunda ve koşu görünümünde. */
import { cleanup, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { toast } from "sonner"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, me, renderRoute, stubApi } from "@/test/app-router"
import type { TaskApproval } from "../api"
import { toActivity } from "./task-run-view"

const WARNING = "Bu işlem daha önce yapılmış olabilir."
const LATE = "Bu işlem için karar zaten verilmiş; sonucu koşuda gör."
const OWNER = me(["harness.tasks.create"])
const approval = (unknown: boolean): TaskApproval => ({
  action_id: "act1",
  arguments: { ad: "Örnek" },
  connection: "CRM",
  expires_at: new Date(Date.now() + 600_000).toISOString(),
  four_eyes: false,
  outcome_unknown_before: unknown,
  run_id: "run1",
  since: "2026-11-23T09:00:00Z",
  task_id: "task1",
  task_name: "Haftalık rapor",
  tool: "crm_update",
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("görev onay kartı", () => {
  it("onay kutusunda yalnız cevapsız kalan denemeden sonra uyarır", async () => {
    stubApi({ "/tasks/approvals": [approval(true)], "/tasks": [] })
    await renderRoute("/tasks", OWNER)
    expect(await screen.findByText(WARNING)).toBeInTheDocument()
    expect(screen.getByText(/Onaylamadan önce CRM sisteminde kontrol et/)).toBeInTheDocument()
    cleanup()
    stubApi({ "/tasks/approvals": [approval(false)], "/tasks": [] })
    await renderRoute("/tasks", OWNER)
    expect(await screen.findByRole("button", { name: "Onayla" })).toBeInTheDocument()
    expect(screen.queryByText(WARNING)).toBeNull()
  })

  it.each([
    [409, "mcp_action_decided", LATE],
    [409, "run_not_waiting", LATE],
    [404, "mcp_action_not_found", LATE],
    // Karar verilmiş demek değil: kendi iletisi
    [409, "four_eyes_waiting", "Bu işlem ikinci onay bekliyor. Başka bir yönetici onaylayınca çalıştırabilirsin."],
    [410, "mcp_action_expired", "Araç değişti ya da onayın süresi doldu; asistandan yeniden iste."],
  ])("Vazgeç → %i %s: ileti koda göre, liste yenilenir, başarı bildirimi yok", async (status, code, text) => {
    const error = vi.spyOn(toast, "error")
    const success = vi.spyOn(toast, "success")
    let lists = 0
    stubApi({
      "/tasks/approvals": () => (lists++ === 0 ? [approval(false)] : []),
      "/tasks/approvals/run1/act1": apiError(status, code),
      "/tasks": [],
      // Karar, görev sorguları yenilenince biter; hiç dönmeyen uç bildirimi tutar
      "/assistants": [],
      "/tasks/weekly": apiError(403, "forbidden"),
      "/tasks/settings": apiError(403, "forbidden"),
    })
    await renderRoute("/tasks", OWNER)
    await userEvent.click(await screen.findByRole("button", { name: "Vazgeç" }))
    await waitFor(() => expect(error).toHaveBeenCalledWith(text))
    await waitFor(() => expect(screen.queryByRole("button", { name: "Vazgeç" })).toBeNull())
    expect(success).not.toHaveBeenCalled()
  })

  it("koşu görünümünün bekleyen işlemi de işareti taşır", () => {
    const transcript = { status: "requires_action" } as Parameters<typeof toActivity>[0]
    expect(toActivity(transcript, [approval(true)]).reply?.pending_action?.outcome_unknown_before).toBe(true)
    expect(toActivity(transcript, [approval(false)]).reply?.pending_action?.outcome_unknown_before).toBe(false)
  })
})
