import { createFileRoute, redirect } from "@tanstack/react-router"
import { searchSchema } from "./-tools/tools-page"

/** Eski adres (ARC): "MCP" sayfası artık "Araçlar"; bağlantılar ve hesap bağlama dönüşü çalışsın diye yönlenir. */
export const Route = createFileRoute("/_app/mcp")({
  validateSearch: searchSchema,
  beforeLoad: ({ search }) => {
    throw redirect({ to: "/tools", search, replace: true })
  },
})
