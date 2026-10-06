import { createFileRoute, redirect } from "@tanstack/react-router"

export const Route = createFileRoute("/yonetim/")({
  beforeLoad: () => {
    throw redirect({ to: "/yonetim/basvurular" })
  },
})
