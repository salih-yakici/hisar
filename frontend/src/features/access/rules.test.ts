import { describe, expect, it } from "vitest"

import { groupByModule, moduleOf, parseRoleName, permissionLabel } from "@/lib/permission-labels"
import { canToggle, grantBlock, groupPermissions, missingPermissions, roleDeleteBlock, roleEditBlock } from "./rules"
import { roleSchema, suggestRoleKey } from "./schemas"
import type { TenantRole } from "./types"

const role = (over: Partial<TenantRole> = {}): TenantRole => ({
  key: "finans",
  name: "rol:k-finans",
  display_name: "Finans",
  description: "",
  system: false,
  permissions: ["knowledge.collections.view", "knowledge.collections.manage"],
  ...over,
})
const ADMIN = ["platform.roles.view", "platform.users.manage", "knowledge.collections.view"]
const OWNER = [...ADMIN, "platform.roles.manage", "knowledge.collections.manage"]

describe("izin etiketi", () => {
  it("projeyi tüm kuruma açma: departman sınırını söyler, Sohbet modülünde (PPY)", () => {
    expect(permissionLabel("conversations.projects.share_org")).toBe(
      "Projeyi tüm kuruma aç (yalnızca görüntüleme); herkesi kapsayan bir departmanla paylaşmak bu izni gerektirmez"
    )
    expect(moduleOf("conversations.projects.share_org")).toBe("conversations")
  })

  it("koşu ayrıntısı: görme izni grup kısıtını aşan içeriği söyler, kaydı açma ayrı izin (KAY)", () => {
    expect(permissionLabel("analytics.run_detail.view")).toBe(
      "Koşu ayrıntısını görür (erişemediği bağlantı ve koleksiyonların içeriği dahil)"
    )
    expect(permissionLabel("analytics.run_detail.settings")).toBe(
      "Koşu ayrıntısı kaydını açar, saklama süresini değiştirir"
    )
    expect(moduleOf("analytics.run_detail.view")).toBe("analytics")
  })
})

describe("K4 arayüz karşılığı (karar sunucuda)", () => {
  it("taşınmayan izin role konamaz, çıkarılamaz", () => {
    expect(canToggle(ADMIN, "knowledge.collections.manage")).toBe(false)
    expect(canToggle(ADMIN, "knowledge.collections.view")).toBe(true)
    expect(missingPermissions(ADMIN, role().permissions)).toEqual(["knowledge.collections.manage"])
  })

  it("rol verme: sistem rolü bu yoldan verilmez; taşınmayan izinli rol verilemez", () => {
    expect(grantBlock(OWNER, role({ system: true }))).toBe("Sistem rolü kişiye Kullanıcılar ekranından verilir.")
    expect(grantBlock(ADMIN, role())).toMatch(/taşımadığın izinler/)
    expect(grantBlock(OWNER, role())).toBeNull()
  })

  it("düzenleme ve silme: sistem rolü kilitli, manage gerekir, silinen rolün izinleri kişide olmalı", () => {
    expect(roleEditBlock(OWNER, role({ system: true, key: "owner" }))).toMatch(/Sistem rolleri/)
    expect(roleEditBlock(ADMIN, role())).toBe("Rolleri düzenleme yetkin yok.")
    expect(roleEditBlock(OWNER, role())).toBeNull()
    expect(roleDeleteBlock([...ADMIN, "platform.roles.manage"], role())).toMatch(/silemezsin/)
    expect(roleDeleteBlock(OWNER, role())).toBeNull()
  })

  it("grubun izinleri rollerinden gelir", () => {
    const g = { name: "finans", parent: null, roles: ["finans", "yok"] }
    expect(groupPermissions(g, [role()]).sort()).toEqual(role().permissions.sort())
  })
})

describe("rol formu", () => {
  it("anahtar addan önerilir (Türkçe harfler ASCII'ye)", () => {
    expect(suggestRoleKey("Bilgi Editörü")).toBe("bilgi-editoru")
    expect(suggestRoleKey("  İK — Şube  ")).toBe("ik-sube")
  })

  it("anahtar deseni backend ile aynı; en az bir izin", () => {
    const base = { display_name: "Ad", description: "", permissions: ["voice.use"] }
    expect(roleSchema.safeParse({ ...base, key: "finans-okur" }).success).toBe(true)
    expect(roleSchema.safeParse({ ...base, key: "-finans" }).success).toBe(false)
    expect(roleSchema.safeParse({ ...base, key: "Finans" }).success).toBe(false)
    expect(roleSchema.safeParse({ ...base, key: "a", permissions: [] }).success).toBe(false)
  })
})

describe("izin adları", () => {
  // Katalogdaki her iznin çeviri anahtarı derlemede denetlenir (`Record<Perm, string>`)
  it("bilinen izin çeviri anahtarıyla, bilinmeyen sunucu açıklamasıyla", () => {
    expect(permissionLabel("voice.use")).not.toBe("voice.use")
    expect(permissionLabel("platform.users.view")).toBe("Kullanıcıları ve rollerini gör")
    expect(permissionLabel("yeni.izin", "Sunucu metni")).toBe("Sunucu metni")
  })

  it("modüle göre gruplar bilinen sırayla, bilinmeyen sonda", () => {
    const groups = groupByModule(["voice.use", "zzz.x", "platform.users.view"], moduleOf).map(([m]) => m)
    expect(groups).toEqual(["platform", "voice", "zzz"])
  })

  it("Keycloak rol adı ayrıştırılır", () => {
    expect(parseRoleName("rol:owner")).toEqual({ key: "owner", system: true })
    expect(parseRoleName("rol:k-finans")).toEqual({ key: "finans", system: false })
    expect(parseRoleName("voice.use")).toBeNull()
  })
})
