/** Sesli görüşme animasyonu: ortada küre, çevresinde halkalar. Asistan konuşunca ses rengiyle (magenta) sesine göre
 * nabız atar, kullanıcı konuşunca birincil renkle onun sesine göre büyür, beklerken nefes alır, bağlanırken döner.
 * Seviye her karede ref'ten okunur (React yeniden çizilmez). Azaltılmış harekette küre durur; durum renk ve yazıyla. */
import { useEffect, useRef, type ReactNode } from "react"
import { cn } from "@/lib/utils"
import { smoothLevel } from "@/lib/voice-call/level"
import type { VoiceCall } from "./use-voice-call"

export type OrbState = "idle" | "connecting" | "waiting" | "listening" | "speaking" | "ended"

export function orbState(call: Pick<VoiceCall, "phase" | "speaker">): OrbState {
  if (call.phase === "connecting") return "connecting"
  if (call.phase === "ended") return "ended"
  if (call.phase !== "live") return "idle"
  return call.speaker === "bot" ? "speaking" : call.speaker === "user" ? "listening" : "waiting"
}

export function VoiceOrb({
  call,
  size = "lg",
  children,
}: {
  call: VoiceCall
  size?: "sm" | "lg"
  children?: ReactNode
}) {
  const ref = useRef<HTMLDivElement>(null)
  const state = orbState(call)
  const live = call.phase === "live"
  const { levels } = call

  useEffect(() => {
    const el = ref.current
    if (!el || !live || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    let frame = 0
    let shown = 0
    const tick = () => {
      shown = smoothLevel(shown, Math.max(levels.current.user, levels.current.bot))
      el.style.setProperty("--lvl", shown.toFixed(3))
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => {
      cancelAnimationFrame(frame)
      el.style.setProperty("--lvl", "0")
    }
  }, [live, levels])

  return (
    <div
      ref={ref}
      aria-hidden
      data-state={state}
      className={cn("voice-orb relative grid shrink-0 place-items-center", size === "lg" ? "size-44" : "size-20")}
    >
      <span className="voice-orb-ring voice-orb-ring-outer absolute inset-0 rounded-full" />
      <span className="voice-orb-ring voice-orb-ring-inner absolute inset-[14%] rounded-full" />
      <span className="voice-orb-spin absolute inset-[6%] rounded-full border-2 border-dashed" />
      <div
        className={cn(
          "voice-orb-core relative grid place-items-center overflow-hidden rounded-full text-white",
          size === "lg" ? "size-24" : "size-11"
        )}
      >
        {children}
      </div>
    </div>
  )
}
