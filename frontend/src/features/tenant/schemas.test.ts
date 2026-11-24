import { describe, expect, it } from "vitest"

import { ssoInProtocolValues, ssoInProviderValues } from "@/lib/api-types.gen"
import { ssoSchema, type SsoFormInput } from "./schemas"

const BASE: SsoFormInput = {
  protocol: "saml",
  provider: "other",
  metadata_url: "https://idp.kurum.test/metadata.xml",
  client_id: "",
  client_secret: "",
  has_secret: false,
  domain: "kurum.test",
  email_claim: "",
  group_claim: "",
}

describe("ssoSchema › form SsoIn kümesini kullanır (EN2 3i)", () => {
  it("her SsoIn sağlayıcısı kabul", () => {
    for (const provider of ssoInProviderValues) expect(ssoSchema.safeParse({ ...BASE, provider }).success).toBe(true)
  })

  it("her SsoIn protokolü kabul", () => {
    for (const protocol of ssoInProtocolValues)
      expect(ssoSchema.safeParse({ ...BASE, protocol, client_id: "istemci", client_secret: "sir" }).success).toBe(true)
  })

  it("kümede olmayan sağlayıcı reddedilir", () => {
    expect(ssoSchema.safeParse({ ...BASE, provider: "kumede-olmayan" }).success).toBe(false)
  })
})
