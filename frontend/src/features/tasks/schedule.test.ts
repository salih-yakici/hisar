import { describe, expect, it } from "vitest"

import { DEFAULT_SCHEDULE, fromCron, toCron } from "./schedule"

describe("görev zamanlama kalıbı ↔ cron (OT O1)", () => {
  it.each([
    [{ preset: "daily", time: "08:30" }, "30 8 * * *"],
    [{ preset: "weekdays", time: "07:05" }, "5 7 * * 1-5"],
    [{ preset: "weekly", time: "09:00", weekday: "7" }, "0 9 * * 0"],
    [{ preset: "hourly", everyHours: 3 }, "0 */3 * * *"],
    [{ preset: "hourly", everyHours: 1 }, "0 * * * *"],
  ] as const)("%o → %s ve geri", (patch, cron) => {
    const s = { ...DEFAULT_SCHEDULE, ...patch }
    expect(toCron(s)).toBe(cron)
    expect(toCron(fromCron(cron))).toBe(cron)
  })

  it("kalıba uymayan ifade özel kalır", () => {
    expect(fromCron("15 8 1 * *").preset).toBe("custom")
    expect(toCron({ ...DEFAULT_SCHEDULE, preset: "custom", cron: " 15 8 1 * * " })).toBe("15 8 1 * *")
  })
})
