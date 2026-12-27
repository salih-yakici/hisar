import { describe, expect, it } from "vitest"

import { added, isDirty, rebaseShares, removedFrom, sharesBody, type ShareDraft } from "./share-draft"

const user = (id: string, level: "view" | "edit" = "view") => ({ user_id: id, email: `${id}@ornek.com`, level })
const group = (path: string, level: "view" | "edit" = "view") => ({ path, level })
const draft = (over: Partial<ShareDraft> = {}): ShareDraft => ({ users: [], groups: [], everyone: false, ...over })

describe("paylaşım taslağı › çakışmada güncel listeye taşıma (PPY Kabul 6)", () => {
  const base = draft({ users: [user("ali"), user("can")], groups: [group("departman/hukuk")] })

  it("bu sırada ayrılan geri eklenmez, benim eklediğim durur", () => {
    const mine = added(base, { user_id: "ece", email: "ece@ornek.com" })
    const latest = draft({ users: [user("ali")], groups: base.groups })
    expect(rebaseShares(mine, base, latest).users.map((u) => u.user_id)).toEqual(["ali", "ece"])
  })

  it("bu sırada ayrılanın yetkisini değiştirmiş olmam da geri eklemez", () => {
    const mine = draft({ ...base, users: [user("ali"), user("can", "edit")] })
    const latest = draft({ ...base, users: [user("ali")] })
    expect(rebaseShares(mine, base, latest).users).toEqual([user("ali")])
  })

  it("benim kaldırdığım kalkar, ötekinin eklediği durur, dokunmadığım yetki güncel kalır", () => {
    const mine = draft({ users: [user("can")], groups: base.groups })
    const latest = draft({ users: [user("ali"), user("can", "edit"), user("ece")], groups: [] })
    expect(rebaseShares(mine, base, latest)).toEqual(draft({ users: [user("can", "edit"), user("ece")] }))
  })

  it("tüm kurum: dokunmadıysam güncel değer, değiştirdiysem benimki", () => {
    expect(rebaseShares(base, base, draft({ everyone: true })).everyone).toBe(true)
    expect(rebaseShares(draft(), draft({ everyone: true }), draft({ everyone: true })).everyone).toBe(false)
  })
})

describe("paylaşım taslağı › fark ve gövde", () => {
  it("ekleyip kaldırınca değişiklik yok; kaldırılan yalnızca kayıtlı olandır", () => {
    const base = draft({ users: [user("ali")] })
    expect(isDirty(base, draft({ users: [user("ali")] }))).toBe(false)
    expect(isDirty(base, draft({ users: [user("ali", "edit")] }))).toBe(true)
    expect(removedFrom(base, draft({ users: [user("ece")] })).users).toEqual([user("ali")])
  })

  it("gövdede e-posta yok, açılan sürüm var", () => {
    expect(sharesBody(draft({ users: [user("ali")], groups: [group("departman/hukuk", "edit")] }), 4)).toEqual({
      version: 4,
      users: [{ user_id: "ali", level: "view" }],
      groups: [{ path: "departman/hukuk", level: "edit" }],
      everyone: false,
    })
  })
})
