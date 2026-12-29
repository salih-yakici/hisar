/**
 * Sohbetin koşu durumu: turlar, canlı adım ve metin, hata, durdurma, onay kararı. `runKey` verilirse durum sekmede,
 * uygulama kökündeki `ChatRunProvider`'ın deposunda tutulur: başka sayfaya gidip dönünce süren koşu kaldığı yerden
 * görünür, bittiyse sonucu (cevap ya da hata) gelir. Konuşma kimliği belli olunca durum o konuşmanın anahtarına geçer.
 * Kayıtlı konuşmada biten koşudan sonra sunucunun turları geçerlidir; `keepTurns` (taslak denemesi) turları da korur.
 * Depo React bağlamında (DZ3 B6): modül globali yok, `QueryClient` sunucu durumuna ayrılmış kalır; her test kendi
 * sağlayıcısıyla yalıtılır.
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
import { isInputBlock } from "@/lib/errors"
import { writeNote } from "@/lib/errors-after-write"
import type { ChatDecision, ChatProgress, ChatQueue, ChatReply, ChatStepRef } from "@/lib/chat/types"

type Turn = ChatTurn
type UserTurn = Extract<Turn, { role: "user" }>
/** `queued`: sıradaki yer; sıra gelince ya da koşu ilerleyince kalkar (ADR-087, CAK). `statusLine`: çalışan aracın durum
 * satırı (bekleme ifadesi, göç 0096); araç bitince ya da yeni metin gelince kalkar. */
type Live = { text: string; steps: ChatStepRef[]; queued?: ChatQueue; statusLine?: string }

interface RunState {
  turns: Turn[]
  pending: boolean
  live: Live
  error: unknown
  stopped: boolean
  deciding: ChatDecision | null
  /** Girdi engelinde geçmişten düşen kullanıcı turu: ekran metnini ve eklerini yazma kutusuna bir kez geri alır */
  dropped: UserTurn | null
  /** Biten koşunun henüz ekrana verilmemiş sonucu: cevapta konuşmanın kimliği, hatada `null`. Koşunun sohbeti ekrandaysa
   * hemen, değilse dönünce bir kez alınır; alınana kadar turlar, hata ve onay kararı korunur */
  outcome: { conversationId: string | null } | null
}

class RunStore {
  state: RunState
  controller: AbortController | null = null
  private listeners = new Set<() => void>()

  /** Hangi "Yeni sohbet" isteğiyle açıldı (`fresh`) */
  readonly request: string | undefined

  constructor(turns: Turn[], request?: string) {
    this.request = request
    this.state = {
      turns,
      pending: false,
      live: { text: "", steps: [] },
      error: null,
      stopped: false,
      deciding: null,
      dropped: null,
      outcome: null,
    }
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
    this.state = new RunStore(turns).state
  }
  abort(): boolean {
    if (!this.controller) return false
    this.controller.abort()
    return true
  }
  /** Kullanıcının mesajı girdi denetiminde engellendi (KSD): tur geçmişten düşer, sonraki gönderimde yeniden
   * gitmez; kullanıcının yazdığı metin (soru ya da onay kartındaki not) ve ekleri yazma kutusuna döner. Aynı metni yeniden denemek yine engellenir. */
  private dropBlocked(history: Turn[], error: unknown, giveBack: boolean) {
    const last = history[history.length - 1]
    if (last?.role !== "user") return this.set({ error })
    this.set({ turns: history.slice(0, -1), error, deciding: null, dropped: giveBack ? last : null })
  }
  /** Düşen turu bir kez verir (ekran yeniden bağlanınca kutuyu ezmez). */
  takeDropped(): UserTurn | null {
    const turn = this.state.dropped
    if (turn) this.set({ dropped: null })
    return turn
  }
  /** Biten koşunun sonucunu bir kez verir. */
  takeOutcome(): RunState["outcome"] {
    const outcome = this.state.outcome
    if (outcome) this.set({ outcome: null })
    return outcome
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
            ? { ...s.live, queued: p.position > 0 ? { position: p.position, code: p.code } : undefined }
            : p.kind === "delta"
              ? { ...s.live, queued: undefined, statusLine: undefined, text: s.live.text + p.text }
              : p.kind === "status"
                ? { ...s.live, queued: undefined, statusLine: p.text }
                : { ...s.live, queued: undefined, statusLine: undefined, steps: [...s.live.steps, p.step] },
      }))
    try {
      const result = await send(onProgress, controller.signal)
      this.set({
        turns: [...history, { role: "assistant", content: result.answer, result }],
        deciding: null,
        outcome: { conversationId: result.conversation_id ?? null },
      })
    } catch (e) {
      if (controller.signal.aborted) return this.set({ stopped: true })
      if (isInputBlock(e)) this.dropBlocked(history, e, !action || action.decision === "respond")
      else this.set({ error: e })
      this.set({ outcome: { conversationId: null } })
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

  resolve(key: string, initialTurns: Turn[], keepTurns: boolean, fresh?: string): RunStore {
    // Aynı anahtar hep aynı nesne (StrictMode ilk değeri iki kez kurar): boştaysa sunucunun turlarıyla tazelenir.
    // Ekrana verilmemiş sonuç korunur. Kullanıcı yeni sohbet istediyse (`fresh`) yeni depo açılır: eskisinin süren
    // koşusu ekransız biter, konuşması geçmişte görünür
    const found = this.stores.get(key)
    if (found && (keepTurns || !fresh || found.request === fresh)) {
      if (!found.state.pending && !keepTurns && !found.state.outcome) found.reset(initialTurns)
      return found
    }
    const created = new RunStore(initialTurns, fresh)
    this.stores.set(key, created)
    for (const oldest of this.stores.keys()) {
      if (this.stores.size <= KEEP) break
      this.stores.delete(oldest)
    }
    return created
  }
  /** Koşunun sohbeti konuşma oldu: durum yeni anahtarda bulunur, eskisi boşalır. */
  move(store: RunStore, key: string) {
    if (this.stores.get(key) === store) return
    for (const [old, value] of this.stores) if (value === store) this.stores.delete(old)
    this.stores.set(key, store)
  }
}

const ChatRunsContext = createContext<ChatRuns | null>(null)

/** Uygulama kökünde bir kez: sekmedeki sohbet koşularının deposu. */
export function ChatRunProvider({ children }: { children: ReactNode }) {
  const [runs] = useState(() => new ChatRuns())
  return createElement(ChatRunsContext.Provider, { value: runs }, children)
}

function useRunStore(key: string | undefined, initialTurns: Turn[], keepTurns: boolean, fresh?: string): RunStore {
  const runs = useContext(ChatRunsContext)
  if (key && !runs) throw new Error("useChatRun with runKey needs ChatRunProvider at the app root")
  const [store] = useState(() =>
    key && runs ? runs.resolve(key, initialTurns, keepTurns, fresh) : new RunStore(initialTurns)
  )
  useEffect(() => {
    if (key && runs) runs.move(store, key)
  }, [runs, store, key])
  return store
}

export function useChatRun({
  runKey,
  initialTurns,
  keepTurns = false,
  fresh,
  onConversation,
  onDropped,
}: {
  runKey?: string
  initialTurns: Turn[]
  keepTurns?: boolean
  /** Kullanıcı yeni sohbet istedi (isteğin kimliği): önceki yeni sohbetin süren ya da biten koşusu bu ekrana gelmez */
  fresh?: string
  /** Koşu bitti, konuşması belli: yalnızca koşunun sohbetini gösteren ekrana, kimse yoksa dönünce; bir kez */
  onConversation?: (id: string) => void
  /** Girdi engelinde düşen kullanıcı turu (KSD): çağıran metni ve ekleri yazma kutusuna geri koyar */
  onDropped?: (turn: UserTurn) => void
}) {
  const store = useRunStore(runKey, initialTurns, keepTurns, fresh)
  const state = useSyncExternalStore(store.subscribe, store.get)

  // Sonuç burada tüketilir, `resolve` içinde değil; geri çağırma olay (son hâliyle)
  const conversationOpened = useEffectEvent((id: string) => onConversation?.(id))
  useEffect(() => {
    const outcome = state.outcome && store.takeOutcome()
    if (outcome?.conversationId) conversationOpened(outcome.conversationId)
  }, [store, state.outcome])

  // Düşen tur bir kez verilir; ekran yokken engellendiyse dönünce
  const droppedTurn = useEffectEvent((turn: UserTurn) => onDropped?.(turn))
  useEffect(() => {
    const turn = state.dropped && store.takeDropped()
    if (turn) droppedTurn(turn)
  }, [store, state.dropped])

  const writeOutcome = writeNote(state.error)
  return {
    ...state,
    run: (...args: Parameters<RunStore["run"]>) => store.run(...args),
    /** Akışı keser; true dönerse kesildi */
    abort: () => store.abort(),
    setTurns: (turns: Turn[]) => store.set({ turns }),
    /** Yazmadan sonra gelen hatada yazmanın sonucu (CY2 Y8) */
    writeOutcome,
    /** "Tekrar dene" girdi engelinde yok (aynı metin yine engellenir), yazmadan sonra yok (işlem yinelenir) */
    retryable: !isInputBlock(state.error) && !writeOutcome,
  }
}
