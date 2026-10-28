import { createFileRoute, redirect } from "@tanstack/react-router"

/** Eski adres (MA): Kurumsal giriş (SSO, ADR-034) artık Ayarlar › Kurum'da; bağlantılar çalışsın diye yönlenir. */
export const Route = createFileRoute("/_app/kurumsal-giris")({
  beforeLoad: () => {
    throw redirect({ to: "/ayarlar", search: { bolum: "kurum" }, hash: "kurumsal-giris", replace: true })
  },
})
