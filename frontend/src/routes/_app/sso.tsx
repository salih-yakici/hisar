import { createFileRoute, redirect } from "@tanstack/react-router"

/** Eski adres (MA): Kurumsal giriş (SSO, ADR-034) artık Ayarlar › Kurum'da; bağlantılar çalışsın diye yönlenir. */
export const Route = createFileRoute("/_app/sso")({
  beforeLoad: () => {
    throw redirect({ to: "/settings", search: { section: "org" }, hash: "kurumsal-giris", replace: true })
  },
})
