import { expect, test } from "@playwright/test"

test("çıkış: portal oturumu silinir, Keycloak çıkışı onay sormaz, korumalı sayfa karşılamaya döner", async ({
  page,
}) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Hesap" }).click()
  await page.getByRole("menuitem", { name: "Çıkış yap" }).click()
  // Keycloak çıkışı onay sormadan portala döner; portal oturumsuz → karşılama sayfası
  await expect(page).toHaveURL(/\/hos-geldin$/, { timeout: 15_000 })

  // Portal oturumu sunucuda silindi: /auth/me 401
  const me = await page.request.get("/api/auth/me")
  expect(me.status()).toBe(401)
  // Korumalı sayfa karşılamaya, gidilmek istenen yer ?next ile; "Giriş yap" Keycloak'a götürür
  await page.goto("/anahtarlar")
  await expect(page).toHaveURL(/\/hos-geldin\?next=%2Fanahtarlar$/)
  await page.getByRole("main").getByRole("link", { name: "Giriş yap" }).click()
  await expect(page).toHaveURL(/localhost:8180\/realms\/hisar/)
})
