/** Rota sayfası testleri için gerçek rota ağacı (`routeTree.gen`), bellek geçmişi ve yola göre sahte fetch.
 *
 * Sayfa bileşenleri `getRouteApi(...)` ile kendi rotasının arama parametresini okur; bu yüzden yalnız bileşen değil,
 * rota ağacının kendisi çizilir. Oturum (`/auth/me`) önceden yazılır; listelenmeyen uç hiç dönmez (bekler), böylece
 * sayfanın test edilmeyen panelleri yükleniyor durumunda kalır ve testi etkilemez. Kurum bilgisi (`/tenants/me`)
 * listelenmediyse de öyledir; yalnız kabuğun ilk kurulum kilidi onu beklemez (IKK). Kilidi sınayan test ucu listeler. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createMemoryHistory, createRouter, RouterProvider } from "@tanstack/react-router"
import { render, waitFor, within } from "@testing-library/react"
import { vi } from "vitest"

import { ThemeProvider } from "@/app/theme-provider"
import { ChatRunProvider } from "@/components/shared/chat/use-chat-run"
import { authKeys } from "@/features/auth/api"
import type { Me } from "@/features/auth/types"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { routeTree } from "@/routeTree.gen"

/** Yanıt: gövde (200), `{ status, body }` ya da hiç dönmeyen istek için `PENDING`. */
export const PENDING = Symbol("pending")
type Reply = typeof PENDING | { status: number; body: unknown } | unknown
export type Routes = Record<string, Reply | ((url: URL) => Reply)>

export const me = (permissions: string[], over: Partial<Me> = {}): Me => ({
  currency: "TRY",
  email: "ayse@ornek.com",
  email_verified: true,
  features: { browser: false, chat_streaming: true, code_exec: true, semantic_guard: false },
  permissions,
  role: "admin",
  signup: null,
  tenant: { id: "t1", name: "Örnek A.Ş.", slug: "ornek", status: "active" },
  ...over,
})

export const apiError = (status: number, code: string) => ({
  status,
  body: { error: { code, message: "x", request_id: "r" } },
})

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

const isStatus = (r: unknown): r is { status: number; body: unknown } =>
  typeof r === "object" && r !== null && "status" in r && "body" in r && Object.keys(r).length === 2

/** Sahte fetch'in yolları: `renderRoute` kurum bilgisinin listelenip listelenmediğine bakar. */
const stubbedRoutes = new WeakMap<object, Routes>()

/** `routes` anahtarı `/api`'siz yol (sorgu dizesi hariç, tam eşleşme). Dönen sahte fetch çağrıları incelemek için. */
export function stubApi(routes: Routes) {
  const fetch = vi.fn((input: string) => {
    const url = new URL(input, "http://localhost")
    const entry = routes[url.pathname.replace(/^\/api/, "")] ?? PENDING
    const reply = typeof entry === "function" ? (entry as (u: URL) => Reply)(url) : entry
    if (reply === PENDING) return new Promise<Response>(() => {})
    return Promise.resolve(isStatus(reply) ? json(reply.status, reply.body) : json(200, reply))
  })
  vi.stubGlobal("fetch", fetch)
  stubbedRoutes.set(fetch, routes)
  return fetch
}

/** jsdom'da olmayan tarayıcı API'leri (tema ve kenar çubuğu `matchMedia`, grafik `ResizeObserver`, `scrollTo`). */
function stubBrowser() {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
      dispatchEvent: () => false,
    }))
  )
  vi.stubGlobal("scrollTo", vi.fn())
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
}

/** `url` adresindeki sayfayı oturum açık kullanıcıyla çizer. Rota parçaları (kod bölme) çizimden önce yüklenir:
 * soğuk dönüşüm süresi `findBy` beklemesini yemesin. */
export async function renderRoute(url: string, user: Me) {
  stubBrowser()
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  queryClient.setQueryData(authKeys.me, user)
  // Yanıt gelmeyeceği belli: sorgu yanıtsız açılır, kilit (`setupPending`) yarım saniye beklemez; istek yine gider
  const routes = stubbedRoutes.get(globalThis.fetch)
  if (routes && !("/tenants/me" in routes)) {
    queryClient.getQueryCache().build(queryClient, { queryKey: tenantMeKeys.me })
  }
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: [url] }),
    context: { queryClient },
  })
  await router.load()
  const view = render(
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <ChatRunProvider>
          <RouterProvider router={router} />
        </ChatRunProvider>
      </QueryClientProvider>
    </ThemeProvider>
  )
  return { ...view, router, queryClient }
}

/** Uygulama kabuğunun içerik bölgesi (`#content`): kenar çubuğu ve başlıktaki aynı adlı öğeler sayılmaz. */
export async function content() {
  const el = await waitFor(() => {
    const found = document.getElementById("content")
    if (!found) throw new Error("#content yok")
    return found
  })
  return within(el)
}
