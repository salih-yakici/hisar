import { createFileRoute, redirect } from "@tanstack/react-router"

/** Eski adres (MA): Koruma kuralları ve İnternet erişimi artık Ayarlar › Güvenlik'te; bağlantılar ve e-postalar çalışsın
 * diye yönlenir (bölüm içi adres, ör. #internet-erisimi, korunur). */
export const Route = createFileRoute("/_app/guardrails")({
  beforeLoad: ({ location }) => {
    throw redirect({
      to: "/settings",
      search: { section: "security" },
      hash: location.hash || undefined,
      replace: true,
    })
  },
})
