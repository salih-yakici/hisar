import { describe, expect, it } from "vitest"

import type { AccessEvent } from "./api"
import { describeAccessEvent } from "./describe"

const t = (key: string, values?: Record<string, unknown>) =>
  key.replace(/\{\{(\w+)\}\}/g, (_, name: string) => String(values?.[name] ?? ""))
const ctx = { t, roleName: (key: string) => (key === "tasarim" ? "Asistan tasarımcısı" : undefined) }
const owner = { id: "u1", email: "ayse@acme.test" }
const member = { id: "u2", email: "mehmet@acme.test" }

function event(e: Partial<AccessEvent>): AccessEvent {
  return { id: 1, at: "2026-11-22T10:00:00Z", action: "role.granted", actor: null, target: null, ...e } as AccessEvent
}

describe("erişim geçmişi cümlesi (EG)", () => {
  it("rol verme: görünen ad, yapan ve etkilenen", () => {
    const e = event({ actor: owner, target: member, via: "rol:k-tasarim" })
    expect(describeAccessEvent(e, ctx)).toBe(
      "ayse@acme.test, mehmet@acme.test kişisine Asistan tasarımcısı rolünü verdi"
    )
  })

  it("sistem rolü değişimi etiketle, işlemi yapan yoksa Sistem", () => {
    const e = event({ action: "user.updated", target: member, role: "admin", from_role: "member" })
    expect(describeAccessEvent(e, ctx)).toBe("Sistem, mehmet@acme.test kişisinin sistem rolünü Üye → Yönetici yaptı")
  })

  it("erişim farkı nedeni ve rolü; kurumdan çıkmış kişi adıyla değil", () => {
    const e = event({
      action: "user.access_changed",
      cause: "sso_login",
      target: { id: "u3", email: null },
      via: null,
    })
    expect(describeAccessEvent(e, ctx)).toBe(
      "kurumdan çıkmış bir kişi kişisinin erişimi değişti (kurumsal girişte fark)"
    )
    const granted = event({
      action: "user.access_changed",
      cause: "role.granted",
      target: member,
      via: "rol:k-tasarim",
    })
    expect(describeAccessEvent(granted, ctx)).toBe(
      "mehmet@acme.test kişisinin erişimi değişti (rol verildi · Asistan tasarımcısı)"
    )
  })

  it("grup üyeliği grup yoluyla", () => {
    const e = event({ action: "group.member_added", actor: owner, target: member, via: "satis/istanbul" })
    expect(describeAccessEvent(e, ctx)).toBe("ayse@acme.test, mehmet@acme.test kişisini satis/istanbul grubuna ekledi")
  })
})
