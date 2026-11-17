import { describe, expect, it } from "vitest"

import { resolveEntry } from "./entry"
import { suggestSlug, SLUG_PATTERN } from "./slug"
import { signupSchema } from "./schemas"
import type { Me } from "./types"

const tenant = (status: NonNullable<Me["tenant"]>["status"]) => ({ id: "t", name: "Acme", slug: "acme", status })
const me = (p: Partial<Me>): Me => ({
  email: "a@b.c",
  email_verified: true,
  tenant: null,
  role: null,
  permissions: [],
  signup: null,
  features: { chat_streaming: true, code_exec: true, semantic_guard: false, browser: false },
  currency: "TRY",
  ...p,
})
const signup = (status: NonNullable<Me["signup"]>["status"]) => ({ tenant_id: "t", slug: "acme", status })

describe("resolveEntry", () => {
  it.each([
    ["etkin kiracı + rol", me({ tenant: tenant("active"), role: "owner" }), "app"],
    ["askıdaki kiracı", me({ tenant: tenant("suspended"), role: "member" }), "suspended"],
    ["doğrulanmamış e-posta", me({ email_verified: false }), "verify_email"],
    ["başvuru yok", me({}), "signup"],
    ["başvuru bekliyor", me({ signup: signup("pending_approval") }), "pending"],
    ["kuruluyor", me({ signup: signup("provisioning") }), "pending"],
    ["onaylandı, oturum eski", me({ signup: signup("active") }), "relogin"],
    ["reddedildi", me({ signup: signup("rejected") }), "rejected"],
    ["etkin kiracı ama rol yok (üyelik kaldırıldı)", me({ tenant: tenant("active"), role: null }), "signup"],
    ["kiracı kuruluyor (oturum bağlı)", me({ tenant: tenant("provisioning"), role: "owner" }), "pending"],
  ])("%s → %s", (_, input, kind) => {
    expect(resolveEntry(input).kind).toBe(kind)
  })

  it("askıdaki kiracı e-posta durumundan önce gelir", () => {
    expect(resolveEntry(me({ tenant: tenant("suspended"), email_verified: false })).kind).toBe("suspended")
  })
})

describe("kısa ad", () => {
  it.each([
    ["Şişecam Çağrı Ölçüm AŞ", "sisecam-cagri-olcum-as"],
    ["İstanbul Gıda", "istanbul-gida"],
    ["  123 Lojistik  ", "lojistik"],
    ["A", "a"],
    ["Çok Uzun Bir Kurum Adı Ki Sınırı Aşar Gerçekten", "cok-uzun-bir-kurum-adi-ki-sinir"],
  ])("%s → %s", (input, out) => {
    expect(suggestSlug(input)).toBe(out)
  })

  it("öneri, uzunluğu yetiyorsa her zaman geçerli kısa addır", () => {
    for (const n of ["Acme Holding", "Ünlü Ödeme Hizmetleri", "Ğ-ı-ş Test 2024"]) {
      expect(suggestSlug(n)).toMatch(SLUG_PATTERN)
    }
  })

  it("form şeması backend kurallarıyla hizalı", () => {
    expect(signupSchema.safeParse({ company_name: "Acme", slug: "acme" }).success).toBe(true)
    for (const slug of ["Acme", "ac", "1acme", "acme_x", "a".repeat(32)]) {
      expect(signupSchema.safeParse({ company_name: "Acme", slug }).success, slug).toBe(false)
    }
    expect(signupSchema.safeParse({ company_name: " A ", slug: "acme" }).success).toBe(false)
  })
})
