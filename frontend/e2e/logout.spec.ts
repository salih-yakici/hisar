import { expect, test } from "@playwright/test"

test("çıkış: portal oturumu silinir, Keycloak çıkışı onay sormaz, korumalı sayfa girişe döner", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("button", { name: "Hesap" }).click()
  await page.getByRole("menuitem", { name: "Çıkış yap" }).click()
  // Keycloak çıkışı onay sormadan portala döner; portal oturumsuz → giriş sayfası
  await expect(page).toHaveURL(/localhost:8180\/realms\/hisar/, { timeout: 15_000 })

  // Portal oturumu sunucuda silindi: /auth/me 401
  const me = await page.request.get("http://localhost:5173/api/auth/me")
  expect(me.status()).toBe(401)
  // Koruma tam sayfa yönlendirir; goto'nun "load" beklemesi bu yönlendirmeyle kesilir
  await page.goto("/anahtarlar", { waitUntil: "commit" })
  await expect(page).toHaveURL(/localhost:8180\/realms\/hisar/)
})
