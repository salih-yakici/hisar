/**
 * Sohbetin koşu durumu: turlar, canlı adım ve metin, hata, durdurma, onay kararı. `runKey` verilirse durum sekmede,
 * uygulama kökündeki `ChatRunProvider`'ın deposunda tutulur: başka sayfaya gidip dönünce süren koşu kaldığı yerden
 * görünür, bittiyse sonucu gelir. Kayıtlı konuşmada biten koşudan sonra sunucunun turları geçerlidir; `keepTurns`
 * (taslak denemesi) turları da korur. Depo React bağlamında (DZ3 B6): modül globali yok, `QueryClient` sunucu durumuna
 * ayrılmış kalır; her test kendi sağlayıcısıyla yalıtılır.
 */
import {
  createContext,
  createElement,
  useContext,
  useEffect,
  useState,
  useSyncExternalStore,
  useEffectEvent,
} from "react"
import type { ReactNode } from "react"
import type { ChatTurn } from "@/lib/chat/api"
import type { ChatDecision, ChatProgress, ChatReply, ChatStepRef } from "@/lib/chat/types"

type Turn = ChatTurn
/** `queued`: kurumun kapısı doluyken sıradaki yer; koşu başlayınca kalkar (ADR-087). `statusLine`: çalışan aracın durum
 * satırı (bekleme ifadesi, göç 0096); araç bitince kalkar. */
type Live = { text: string; steps: ChatStepRef[]; queued?: number; statusLine?: string }

interface RunState {
  turns: Turn[]
  pending: boolean
  live: Live
  error: unknown
  stopped: boolean
  deciding: ChatDecision | null
}

class RunStore {
  state: RunState
  controller: AbortController | null = null
  mounted = 0
  /** Kimse bakmazken biten koşunun cevabı (döndüğünde konuşma açılır) */
  unclaimed: ChatReply | null = null
  private listeners = new Set<() => void>()

  constructor(turns: Turn[]) {
    this.state = { turns, pending: false, live: { text: "", steps: [] }, error: null, stopped: false, deciding: null }
  }
  get = () => this.state
  set = (patch: Partial<RunState> | ((s: RunState) => Partial<RunState>)) => {
    this.state = { ...this.state, ...(typeof patch === "function" ? patch(this.state) : patch) }
    this.listeners.forEach((l) => l())
  }
  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }
  reset(turns: Turn[]) {
    this.state = { ...this.state, turns, error: null, stopped: false, deciding: null, live: { text: "", steps: [] } }
  }
  /** Ekran bağlandı: kimse bakmazken biten koşunun cevabı (bir kez) döner. */
  attach(): ChatReply | null {
    this.mounted += 1
    const reply = this.unclaimed
    this.unclaimed = null
    return reply
  }
  detach() {
    this.mounted -= 1
  }
  abort(): boolean {
    if (!this.controller) return false
    this.controller.abort()
    return true
  }
  async run(
    history: Turn[],
    send: (onProgress: (p: ChatProgress) => void, signal: AbortSignal) => Promise<ChatReply>,
    action?: ChatDecision
  ) {
    const controller = new AbortController()
    this.controller = controller
    this.set({ turns: history, pending: true, error: null, stopped: false, live: { text: "", steps: [] } })
    if (action) this.set({ deciding: action })
    const onProgress = (p: ChatProgress) =>
      this.set((s) => ({
        live:
          p.kind === "queued"
            ? { ...s.live, queued: p.position }
            : p.kind === "delta"
              ? { ...s.live, queued: undefined, text: s.live.text + p.text }
              : p.kind === "status"
                ? { ...s.live, queued: undefined, statusLine: p.text }
                : { ...s.live, queued: undefined, statusLine: undefined, steps: [...s.live.steps, p.step] },
      }))
    try {
      const result = await send(onProgress, controller.signal)
      this.set({ turns: [...history, { role: "assistant", content: result.answer, result }], deciding: null })
      if (this.mounted === 0) this.unclaimed = result
    } catch (e) {
      if (controller.signal.aborted) this.set({ stopped: true })
      else this.set({ error: e })
    } finally {
      this.controller = null
      this.set({ pending: false })
    }
  }
}

const KEEP = 20 // sekmede tutulan en çok sohbet durumu

/** Anahtarlı koşu durumları; sahibi `ChatRunProvider`. */
class ChatRuns {
  private stores = new Map<string, RunStore>()

  resolve(key: string, initialTurns: Turn[], keepTurns: boolean): RunStore {
    // Aynı anahtar hep aynı nesne (StrictMode ilk değeri iki kez kurar): boştaysa sunucunun turlarıyla tazelenir
    const found = this.stores.get(key)
    if (found) {
      if (!found.state.pending && !found.unclaimed && !keepTurns) found.reset(initialTurns)
      return found
    }
    const fresh = new RunStore(initialTurns)
    this.stores.set(key, fresh)
    for (const oldest of this.stores.keys()) {
      if (this.stores.size <= KEEP) break
      this.stores.delete(oldest)
    }
    return fresh
  }
}

const ChatRunsContext = createContext<ChatRuns | null>(null)

/** Uygulama kökünde bir kez: sekmedeki sohbet koşularının deposu. */
export function ChatRunProvider({ children }: { children: ReactNode }) {
  const [runs] = useState(() => new ChatRuns())
  return createElement(ChatRunsContext.Provider, { value: runs }, children)
}

function useRunStore(key: string | undefined, initialTurns: Turn[], keepTurns: boolean): RunStore {
  const runs = useContext(ChatRunsContext)
  if (key && !runs) throw new Error("useChatRun with runKey needs ChatRunProvider at the app root")
  const [store] = useState(() =>
    key && runs ? runs.resolve(key, initialTurns, keepTurns) : new RunStore(initialTurns)
  )
  return store
}

export function useChatRun({
  runKey,
  initialTurns,
  keepTurns = false,
  onConversation,
}: {
  runKey?: string
  initialTurns: Turn[]
  keepTurns?: boolean
  /** Kimse bakmazken biten koşu yeni konuşma açtıysa, dönünce kimliği (çağıran adrese yazar) */
  onConversation?: (id: string) => void
}) {
  const store = useRunStore(runKey, initialTurns, keepTurns)
  const state = useSyncExternalStore(store.subscribe, store.get)

  // Bağlanınca biten koşunun konuşması bildirilir; geri çağırma olay (son hâliyle), efektin girdisi yalnızca depo
  const conversationOpened = useEffectEvent((id: string) => onConversation?.(id))
  useEffect(() => {
    const reply = store.attach()
    if (reply?.conversation_id) conversationOpened(reply.conversation_id)
    return () => store.detach()
  }, [store])

  return {
    ...state,
    run: (...args: Parameters<RunStore["run"]>) => store.run(...args),
    /** Akışı keser; true dönerse kesildi */
    abort: () => store.abort(),
    setTurns: (turns: Turn[]) => store.set({ turns }),
    reset: () => store.set({ turns: [], error: null, stopped: false }),
  }
}
