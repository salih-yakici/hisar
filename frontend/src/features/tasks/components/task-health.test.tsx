import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import type { Task } from "../api"
import { FailureNotice, runErrorText } from "@/features/tasks/components/task-health-parts"

const task = (over: Partial<Task>) =>
  ({ id: "t1", name: "Sabah taraması", enabled: true, failure_streak: 0, failures_to_pause: 3, ...over }) as Task

describe("görev sağlığı", () => {
  it("üst üste hatada kaç hata kaldığını ve son hatanın ne yapılacağını söyler", () => {
    render(<FailureNotice task={task({ failure_streak: 2, last_error_code: "quota_exceeded" })} />)
    expect(screen.getByText(/Üst üste 2 hata; 1 hata daha olursa görev durur/)).toBeTruthy()
    expect(screen.getByText(/Operatör, kurumun Kısıtlar bölümünden/)).toBeTruthy()
  })

  it("hata yoksa ya da görev durmuşsa uyarı yok", () => {
    const { container } = render(
      <>
        <FailureNotice task={task({})} />
        <FailureNotice task={task({ enabled: false, failure_streak: 3 })} />
      </>
    )
    expect(container.textContent).toBe("")
  })

  it("sınır dışındaki hata kodunun Türkçe metni", () => {
    expect(runErrorText("context_too_long")).toMatch(/Talimatı kısalt/)
    expect(runErrorText("bilinmeyen_kod")).not.toBe("bilinmeyen_kod")
  })
})
