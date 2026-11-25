import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { QueryClientProvider } from "@tanstack/react-query"
import { RouterProvider, createRouter } from "@tanstack/react-router"

import "./index.css"
import "@/lib/i18n"
import { LanguageRoot } from "@/app/language-root"
import { createQueryClient } from "@/app/query-client"
import { ThemeProvider } from "@/app/theme-provider"
import { ChatRunProvider } from "@/components/shared/chat/use-chat-run"
import { routeTree } from "./routeTree.gen"

const queryClient = createQueryClient()
const router = createRouter({ routeTree, context: { queryClient }, defaultPreload: "intent" })

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}

const rootElement = document.getElementById("root")
if (!rootElement) throw new Error("#root öğesi bulunamadı")

createRoot(rootElement).render(
  <StrictMode>
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <LanguageRoot>
          <ChatRunProvider>
            <RouterProvider router={router} />
          </ChatRunProvider>
        </LanguageRoot>
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>
)
