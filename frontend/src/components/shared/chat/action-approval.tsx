import { useEffect, useId, useState } from "react"
import {
  CheckIcon,
  CircleSlashIcon,
  ClockIcon,
  MessageSquareTextIcon,
  PencilIcon,
  PencilLineIcon,
  TriangleAlertIcon,
  XIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { PLAN_TOOL, PlanCard, planOf } from "./plan-card"

import { Button } from "@/components/ui/button"
import { actionOutcomeValues } from "@/lib/api-types.gen"
import type { ChatActionResult, ChatDecision, ChatPendingAction } from "@/lib/chat/types"
import { enumMap } from "@/lib/enum-map"
import { isRecord } from "@/lib/lookup"
import { fieldLabel, HEADLINE_FIELDS, isTechnicalField, RICH_FIELDS, toolText } from "@/lib/tool-labels"
import { ActionEdit, ActionNote } from "./action-edit"
import { FourEyesControls } from "@/components/shared/chat/four-eyes-controls"
import { RichText } from "@/components/shared/chat/answer-parts"

/** "Kalan süre" göstergesinin yenilenme aralığı. */
const CLOCK_REFRESH_MS = 30_000

const LONG = 280 // bundan uzun alan değeri katlanır
const EXPANDED = ["additional_fields"] // iç içe alanlar ayrı satırda (Jira: öncelik, etiket)

/**
 * Onay kartı (ADR-040): asistanın bağlı sistemde yapmak istediği yazma işlemi. Kullanıcı onaylamadan hiçbir şey
 * yazılmaz; karar sonraki sohbet turuyla gider. Karar verilmiş ya da süresi dolmuş kart kilitlenir.
 */
export function ActionApproval({
  action,
  decided,
  disabled,
  onDecide,
  autoResume,
}: {
  action: ChatPendingAction
  /** Bu işlem için sonraki cevapta uygulanan karar (varsa) */
  decided?: ChatActionResult["status"] | "deciding-approve" | "deciding-reject"
  disabled?: boolean
  /** Verilmezse kart yalnızca okunur (ör. onay yetkisi olmayan görünüm) */
  onDecide?: (decision: ChatDecision["decision"], extra?: { args?: Record<string, unknown>; message?: string }) => void
  /** Dört gözde ikinci onay gelince iş kendiliğinden sürer (görev kanalı): "Çalıştır" yerine bilgi */
  autoResume?: boolean
}) {
  const { t } = useTranslation()
  const titleId = useId()
  const now = useNow()
  const left = Math.max(0, new Date(action.expires_at).getTime() - now)
  const expired = left === 0
  const minutes = Math.ceil(left / 60_000)
  const entries = Object.entries(action.arguments)
  const headline = entries.find(([key, v]) => HEADLINE_FIELDS.includes(key) && typeof v === "string")
  const rich = entries.filter(([key, v]) => RICH_FIELDS.includes(key) && typeof v === "string" && v.trim())
  const technical = entries.filter(([key]) => isTechnicalField(key))
  const rest = entries
    .filter(([e]) => e !== headline?.[0] && !rich.some(([r]) => r === e) && !technical.some(([x]) => x === e))
    .flatMap(([key, value]) =>
      EXPANDED.includes(key) && isRecord(value) ? Object.entries(value) : [[key, value] as const]
    )
    .map(([key, value]): readonly [string, unknown] => [
      key,
      isRecord(value) && typeof value.name === "string" ? value.name : value,
    ])
  const what = toolText(action.tool, action.arguments, "act", action.catalog, action.title)
  const plan = action.tool === PLAN_TOOL ? planOf(action.arguments) : null
  const open = !decided && !expired && onDecide
  const [mode, setMode] = useState<"card" | "edit" | "note">("card")
  return (
    <div
      role="group"
      aria-labelledby={titleId}
      className="flex animate-in flex-col gap-3 rounded-lg border border-warning/40 bg-warning/5 p-4 duration-150 ease-out fade-in-0 slide-in-from-bottom-1 motion-reduce:animate-none"
    >
      <div className="flex items-start gap-2">
        <PencilLineIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
        <div className="flex min-w-0 flex-col gap-0.5">
          <span id={titleId} className="text-sm font-medium">
            {open ? t("Onayın gerekiyor") : t("Yazma işlemi")}
          </span>
          {what && <span className="text-card-title font-semibold break-words">{what}</span>}
          {action.via && action.via.length > 0 && (
            <span className="text-label break-words">
              {t("Alt asistan {{name}} bunu yapmak istiyor", { name: action.via.join(" › ") })}
            </span>
          )}
          <span className="text-label break-words text-muted-foreground">
            {action.connection} ›{" "}
            <span className="font-mono" translate="no">
              {action.tool}
            </span>
          </span>
        </div>
      </div>
      {action.outcome_unknown_before && !decided && !expired && (
        <div className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/10 px-3 py-2 text-sm">
          <TriangleAlertIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
          <p className="min-w-0 break-words">
            <strong className="font-semibold">{t("Bu işlem daha önce yapılmış olabilir.")}</strong>{" "}
            {t(
              "Önceki deneme zaman aşımına uğradı, sistemden cevap gelmedi. Onaylamadan önce {{connection}} sisteminde kontrol et.",
              { connection: action.connection }
            )}
          </p>
        </div>
      )}
      {plan && <PlanCard plan={plan} />}
      {plan?.items.some((i) => i.required) && (
        <p className="text-xs text-muted-foreground">
          {t("Zorunlu adımlar plandan çıkarılamaz, metni değiştirilemez; düzenlemeyi sunucu yeniden denetler.")}
        </p>
      )}
      {!plan && headline && (
        <p
          className="text-card-title font-medium break-words"
          title={fieldLabel(headline[0], action.catalog) ?? headline[0]}
        >
          {String(headline[1])}
        </p>
      )}
      {!plan &&
        rich.map(([key, value]) => (
          <section key={key} aria-label={fieldLabel(key, action.catalog) ?? key} className="flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">{fieldLabel(key, action.catalog) ?? key}</span>
            <div className="max-h-72 overflow-y-auto rounded-md border bg-card px-3 py-2 text-label">
              <RichText text={String(value)} />
            </div>
          </section>
        ))}
      {!plan && rest.length > 0 && <Arguments entries={rest} catalog={action.catalog} />}
      {!plan && technical.length > 0 && (
        <details className="text-label">
          <summary className="w-fit cursor-pointer text-xs text-muted-foreground select-none hover:text-foreground">
            {t("Teknik ayrıntılar")}
          </summary>
          <div className="mt-1.5">
            <Arguments entries={technical} catalog={action.catalog} />
          </div>
        </details>
      )}
      {open && mode === "edit" && (
        <ActionEdit
          args={action.arguments}
          disabled={disabled}
          onSubmit={(args) => onDecide("edit", { args })}
          onCancel={() => setMode("card")}
        />
      )}
      {open && mode === "note" && (
        <ActionNote
          disabled={disabled}
          onSubmit={(message) => onDecide("respond", { message })}
          onCancel={() => setMode("card")}
        />
      )}
      <div className="flex flex-wrap items-center gap-2" aria-live="polite">
        {open && action.four_eyes ? (
          <FourEyesControls
            actionId={action.id}
            disabled={disabled}
            onApprove={() => onDecide("approve")}
            onReject={() => onDecide("reject")}
            autoResume={autoResume}
          />
        ) : open && mode !== "card" ? null : open ? (
          <>
            <Button size="sm" disabled={disabled} onClick={() => onDecide("approve")}>
              <CheckIcon aria-hidden /> {t("Onayla")}
            </Button>
            <Button size="sm" variant="outline" disabled={disabled} onClick={() => onDecide("reject")}>
              <XIcon aria-hidden /> {t("Vazgeç")}
            </Button>
            {entries.length > 0 && (
              <Button size="sm" variant="ghost" disabled={disabled} onClick={() => setMode("edit")}>
                <PencilIcon aria-hidden /> {t("Düzenle")}
              </Button>
            )}
            <Button size="sm" variant="ghost" disabled={disabled} onClick={() => setMode("note")}>
              <MessageSquareTextIcon aria-hidden /> {t("Not düş")}
            </Button>
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <ClockIcon aria-hidden className="size-3.5" />
              {minutes > 90
                ? t("{{count}} saat içinde onaylanmazsa geçersiz olur", { count: Math.round(minutes / 60) })
                : t("{{count}} dk içinde onaylanmazsa geçersiz olur", { count: minutes })}
            </span>
          </>
        ) : (
          <DecisionNote state={decided ?? (expired ? "expired" : "readonly")} />
        )}
      </div>
    </div>
  )
}

/** Kartın yerel durumları (karar sonucuna ek): karar gönderiliyor, süre doldu, salt okunur. */
const LOCAL_STATES = ["deciding-approve", "deciding-reject", "expired", "readonly"] as const
type DecisionState = ChatActionResult["status"] | (typeof LOCAL_STATES)[number]

function DecisionNote({ state }: { state: DecisionState }) {
  const { t } = useTranslation()
  const note = enumMap([...actionOutcomeValues, ...LOCAL_STATES])<[typeof CheckIcon, string, string]>({
    approved: [CheckIcon, "text-success", t("Onaylandı ve çalıştırıldı.")],
    failed: [TriangleAlertIcon, "text-destructive", t("Onaylandı ama sistem işlemi tamamlayamadı.")],
    rejected: [CircleSlashIcon, "text-muted-foreground", t("Vazgeçildi; hiçbir şey yazılmadı.")],
    expired: [ClockIcon, "text-muted-foreground", t("Onay süresi doldu; hiçbir şey yazılmadı.")],
    "deciding-approve": [ClockIcon, "text-muted-foreground", t("Onaylandı, çalıştırılıyor…")],
    "deciding-reject": [ClockIcon, "text-muted-foreground", t("Vazgeçiliyor…")],
    readonly: [ClockIcon, "text-muted-foreground", t("Onay bekliyor.")],
  })
  const [Icon, tone, text] = note[state] ?? note.readonly
  return (
    <span className="flex items-center gap-1.5 text-label">
      <Icon aria-hidden className={`size-4 ${tone}`} />
      {text}
    </span>
  )
}

function Arguments({
  entries,
  catalog,
}: {
  entries: readonly (readonly [string, unknown])[]
  catalog?: string | null
}) {
  return (
    <dl className="grid gap-x-4 gap-y-1.5 text-label sm:grid-cols-[minmax(0,10rem)_minmax(0,1fr)]">
      {entries.map(([key, value]) => (
        <ArgumentRow key={key} name={key} value={value} catalog={catalog} />
      ))}
    </dl>
  )
}

/** Bilinen alanın okunur adı; bilinmeyende ham ad (tek aralıklı, çevrilmez). */
function ArgumentRow({ name, value, catalog }: { name: string; value: unknown; catalog?: string | null }) {
  const { t } = useTranslation()
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2)
  const label = fieldLabel(name, catalog)
  return (
    <>
      {label ? (
        <dt className="break-words text-muted-foreground" title={name}>
          {label}
        </dt>
      ) : (
        <dt className="font-mono break-all text-muted-foreground" translate="no">
          {name}
        </dt>
      )}
      <dd className="min-w-0 break-words whitespace-pre-wrap">
        {text.length > LONG ? (
          <details>
            <summary className="cursor-pointer select-none">
              {text.slice(0, LONG)}… <span className="text-primary">{t("Tamamını göster")}</span>
            </summary>
            {text}
          </details>
        ) : (
          text
        )}
      </dd>
    </>
  )
}

/** Geri sayım için yarım dakikada bir yenilenen saat. */
function useNow() {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), CLOCK_REFRESH_MS)
    return () => clearInterval(timer)
  }, [])
  return now
}
