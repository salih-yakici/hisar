import { describe, expect, it } from "vitest"

import { assignableRoles, canEditUser } from "./roles"

import { inviteSchema } from "./schemas"

describe("gruplar", () => {
  it("virgülle ayrılır, kırpılır, küçültülür, tekrar atılır", () => {
    const groups = (text: string) => {
      const r = inviteSchema.safeParse({ email: "a@b.co", role: "member", groups: text })
      return r.success ? r.data.groups : r.error.issues
    }
    expect(groups(" Finans, ik ,finans,, ")).toEqual(["finans", "ik"])
    expect(groups("IK, HUKUK")).toEqual(["ik", "hukuk"]) // tr-TR'de "IK" → "ık" olurdu
  })

  it("Türkçe karakter ve boşluk reddedilir; boş metin = grup yok", () => {
    const base = { email: "a@b.co", role: "member" as const }
    expect(inviteSchema.safeParse({ ...base, groups: "insan kaynakları" }).success).toBe(false)
    expect(inviteSchema.safeParse({ ...base, groups: "çağrı" }).success).toBe(false)
    const ok = inviteSchema.safeParse({ ...base, groups: "" })
    expect(ok.success && ok.data.groups).toEqual([])
  })

  it("en fazla 20 grup", () => {
    const groups = Array.from({ length: 21 }, (_, i) => `g${i}`).join(",")
    expect(inviteSchema.safeParse({ email: "a@b.co", role: "member", groups }).success).toBe(false)
  })
})

describe("rol atama yetkisi (arayüz; izinle, rol adıyla değil)", () => {
  const admin = ["platform.users.manage"]
  const owner = ["platform.users.manage", "platform.users.owner"]
  it("sahip rolünü yalnızca platform.users.owner atar", () => {
    expect(assignableRoles(admin).map((r) => r.value)).toEqual(["member", "admin"])
    expect(assignableRoles(owner).map((r) => r.value)).toEqual(["member", "admin", "owner"])
  })

  it("sahip izni olmayan sahibi düzenleyemez; yönetme izni olmayan kimseyi düzenleyemez", () => {
    expect(canEditUser(admin, "owner")).toBe(false)
    expect(canEditUser(admin, "member")).toBe(true)
    expect(canEditUser([], "member")).toBe(false)
    expect(canEditUser(owner, "owner")).toBe(true)
  })
})
