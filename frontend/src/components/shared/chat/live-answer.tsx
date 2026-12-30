/** Süren ya da durdurulan cevap: canlı metin, sıra ya da son adımın adı; durdurulunca not ve yarım metin kalır. */
import { useEffect, useRef, useState } from "react"
import type { RefObject } from "react"
import { ArrowDownIcon, SquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import type { ChatQueue, ChatStepRef } from "@/lib/chat/types"
import { StreamingAnswer } from "@/components/shared/chat/answer-parts"
import { PlanCard, latestPlan } from "./plan-card"
import { stepLabel } from "./step-labels"
import type { ChatSpeaker } from "./conversation-types"

export function LiveAnswer({
  live,
  stopped,
  showPlan,
  speaker,
  pendingLabel,
}: {
  live: { text: string; steps: ChatStepRef[]; queued?: ChatQueue; statusLine?: string }
  stopped: boolean
  showPlan: boolean
  speaker?: ChatSpeaker
  pendingLabel: string
}) {
  const { t } = useTranslation()
  const plan = showPlan ? latestPlan(live.steps) : null
  // Sıra ya da çalışan araç: metin gelmeden bekleme etiketinin yerinde, metinden sonra cevabın altında
  const waiting = live.queued
    ? live.queued.code
      ? t("Kod çalıştırma sırasındasın ({{position}}. sıra). Sıran gelince kendiliğinden başlar.", {
          position: live.queued.position,
        })
      : t(
          "Şu an kurumunda çok kişi asistan kullanıyor; sıradasın ({{position}}. sıra). Sıran gelince kendiliğinden başlar.",
          { position: live.queued.position }
        )
    : live.statusLine && live.statusLine + "…"
  return (
    <li className="flex flex-col gap-2">
      {plan && plan.items.length > 0 && <PlanCard plan={plan} live={!stopped} />}
      {live.text && <StreamingAnswer text={live.text} speaker={speaker} />}
      {!stopped &&
        (live.text ? (
          // Canlı bölge satır boşken de durur: sonradan gelen satır ekran okuyucuda okunur
          <p
            role="status"
            className={waiting ? "flex items-center gap-2.5 text-label text-muted-foreground" : "sr-only"}
          >
            {waiting && (
              <>
                <span
                  aria-hidden
                  className="size-2 shrink-0 animate-pulse rounded-full bg-primary motion-reduce:animate-none"
                />
                <span>{waiting}</span>
              </>
            )}
          </p>
        ) : (
          <div role="status" aria-live="polite" className="flex flex-col gap-2">
            <span className="text-label text-muted-foreground">
              {waiting || (live.steps.length ? stepLabel(live.steps[live.steps.length - 1]) + "…" : pendingLabel)}
            </span>
            <Skeleton className="h-4 w-3/4 rounded-sm" />
            <Skeleton className="h-4 w-1/2 rounded-sm" />
          </div>
        ))}
      {stopped && (
        <p role="status" className="rounded-md border bg-muted/40 px-3 py-2 text-label text-muted-foreground">
          {t("Durdurdun. Sorun yazı kutusunda; düzeltip yeniden gönderebilirsin. Bu tur konuşmaya kaydedilmedi.")}
        </p>
      )}
    </li>
  )
}

/** Koşu sürerken Gönder'in yerinde; Esc de durdurur. */
export function StopButton({ onStop }: { onStop: () => void }) {
  const { t } = useTranslation()
  return (
    <Button
      type="button"
      variant="outline"
      className="min-h-11 border-destructive/40 text-destructive hover:bg-destructive/10 hover:text-destructive sm:min-h-9"
      onClick={onStop}
      title={t("Durdur (Esc)")}
    >
      <SquareIcon aria-hidden className="fill-current" />
      {t("Durdur")}
    </Button>
  )
}

/** Sohbetin sonu (yazı kutusunun altı) ekranda mı: kullanıcı yukarıda okuyorsa kaydırma ona bırakılır. */
export function useAtBottom(end: RefObject<HTMLElement | null>) {
  const [atBottom, setAtBottom] = useState(true)
  const latest = useRef(true)
  useEffect(() => {
    const node = end.current
    if (!node || typeof IntersectionObserver === "undefined") return
    const observer = new IntersectionObserver(([entry]) => {
      latest.current = entry.isIntersecting
      setAtBottom(entry.isIntersecting)
    })
    observer.observe(node)
    return () => observer.disconnect()
  }, [end])
  return { atBottom, latest }
}

/** Kullanıcı yukarıdayken yazı kutusunun üstünde: sohbetin sonuna iner. */
export function JumpToEnd({ onJump }: { onJump: () => void }) {
  const { t } = useTranslation()
  return (
    <Button
      type="button"
      size="sm"
      variant="outline"
      className="absolute -top-11 right-1 rounded-full bg-background shadow-sm"
      onClick={onJump}
    >
      <ArrowDownIcon aria-hidden /> {t("En alta in")}
    </Button>
  )
}

const MARK = /^● [^·]+ · /

/** Sekme arkadayken koşu bitti ya da onay beklemeye geçti: başlık "● …" ile işaretlenir, sekmeye dönünce kalkar. */
export function useTabNotice(pending: boolean, waiting: boolean) {
  const { t } = useTranslation()
  const was = useRef(pending)
  useEffect(() => {
    const finished = was.current && !pending
    was.current = pending
    if (pending || !finished || !document.hidden) return
    document.title = `● ${waiting ? t("Onayını bekliyor") : t("Tamamlandı")} · ${document.title.replace(MARK, "")}`
    const clear = () => {
      if (document.hidden) return
      document.title = document.title.replace(MARK, "")
      document.removeEventListener("visibilitychange", clear)
    }
    document.addEventListener("visibilitychange", clear)
    return () => document.removeEventListener("visibilitychange", clear)
  }, [pending, waiting, t])
}
