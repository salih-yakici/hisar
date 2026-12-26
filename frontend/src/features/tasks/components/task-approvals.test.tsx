/** Görev onay kartı: önceki deneme zaman aşımına uğradıysa uyarı (CY2 adım 7), onay kutusunda ve koşu görünümünde. */
import { cleanup, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"
import type { TaskApproval } from "../api"
import { toActivity } from "./task-run-view"

const WARNING = "Bu işlem daha önce yapılmış olabilir."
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

afterEach(() => vi.unstubAllGlobals())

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

  it("koşu görünümünün bekleyen işlemi de işareti taşır", () => {
    const transcript = { status: "requires_action" } as Parameters<typeof toActivity>[0]
    expect(toActivity(transcript, [approval(true)]).reply?.pending_action?.outcome_unknown_before).toBe(true)
    expect(toActivity(transcript, [approval(false)]).reply?.pending_action?.outcome_unknown_before).toBe(false)
  })
})
