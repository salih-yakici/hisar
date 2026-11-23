import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"

/** Bekleme ifadeleri (göç 0096): araç türleri yazı modunda durum satırı + seste ara cümle; ses türleri yalnızca cümle. */
export const WAIT_KINDS = [
  "documents",
  "system",
  "calculation",
  "code",
  "web",
  "delegate",
  "memory",
  "general",
  "waiting",
  "silence",
  "farewell",
] as const
export type WaitKind = (typeof WAIT_KINDS)[number]
const VOICE_ONLY: WaitKind[] = ["waiting", "silence", "farewell"]
export const isVoiceOnly = (kind: WaitKind) => VOICE_ONLY.includes(kind)

export const WAIT_KIND_LABELS: Record<WaitKind, { name: string; hint: string }> = {
  documents: { name: k("Belge arama"), hint: k("Asistan belgelerde ararken") },
  system: { name: k("Bağlı sistem"), hint: k("Asistan bağlı bir sisteme (MCP) başvururken") },
  calculation: { name: k("Hesaplama"), hint: k("Asistan hesap yaparken") },
  code: { name: k("Kod çalıştırma"), hint: k("Asistan kod çalıştırırken ya da dosya hazırlarken") },
  web: { name: k("Web"), hint: k("Asistan bir web sayfasına bakarken") },
  delegate: { name: k("Başka asistana sorma"), hint: k("Asistan işi başka bir asistana verirken") },
  memory: { name: k("Bellek"), hint: k("Asistan notlarına bakarken") },
  general: { name: k("Diğer araçlar"), hint: k("Yukarıdakilerin dışındaki araçlar") },
  waiting: { name: k("Uzun bekleme"), hint: k("Sesli görüşmede cevap birkaç saniye gecikirse") },
  silence: { name: k("Kullanıcı sessiz kalınca"), hint: k("Sesli görüşmede kullanıcı uzun süre konuşmazsa") },
  farewell: { name: k("Veda"), hint: k("Sessizlik sürerse görüşme kapanmadan önce") },
}

const PHRASES_MAX = 10
/** Bekleme ifadesinin durum satırı metni (değer kümesi değil, serbest metin; boş = varsayılan). */
type StatusLine = string | null

/** Bir türün satırı: görünümde durum satırı ve cümleler, düzenlemede alanlar. `fallback` (kurum ekranı): merkezi
 * varsayılan — boş alan onu kullanır; `custom` kurumun kendi ifadesi var mı. */
export function WaitPhraseRow({
  kind,
  status,
  phrases,
  fallback,
  custom,
  canEdit,
  pending,
  error,
  onSave,
  onReset,
}: {
  kind: WaitKind
  status: StatusLine
  phrases: string[] | null
  fallback?: { status: StatusLine; phrases: string[] }
  custom?: boolean
  canEdit: boolean
  pending: boolean
  error: unknown
  onSave: (status: StatusLine, phrases: string[] | null) => Promise<unknown>
  onReset?: () => Promise<unknown>
}) {
  const { t } = useTranslation()
  const id = useId()
  const [editing, setEditing] = useState(false)
  const [statusText, setStatusText] = useState(status ?? "")
  const [phraseText, setPhraseText] = useState((phrases ?? []).join("\n"))
  const voice = isVoiceOnly(kind)
  const shownStatus = status ?? fallback?.status ?? null
  const shownPhrases = phrases ?? fallback?.phrases ?? []
  const label = WAIT_KIND_LABELS[kind]
  const lines = phraseText
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
  const tooMany = lines.length > PHRASES_MAX

  function open() {
    setStatusText(status ?? "")
    setPhraseText((phrases ?? []).join("\n"))
    setEditing(true)
  }

  async function save() {
    try {
      await onSave(voice ? null : statusText.trim() || null, lines.length ? lines : null)
      setEditing(false)
    } catch {
      // hata aşağıda
    }
  }

  return (
    <li className="flex flex-col gap-3 px-4 py-3">
      <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <p className="flex flex-wrap items-center gap-2 font-medium">
            {t(label.name)}
            {voice && <Badge variant="outline">{t("Yalnızca ses")}</Badge>}
            {custom && <Badge variant="secondary">{t("Kurumun ifadesi")}</Badge>}
          </p>
          <p className="text-xs text-muted-foreground">{t(label.hint)}</p>
        </div>
        {canEdit && !editing && (
          <span className="flex items-center gap-1">
            {custom && onReset && (
              <Button size="sm" variant="ghost" disabled={pending} onClick={() => void onReset()}>
                {t("Varsayılana dön")}
              </Button>
            )}
            <Button size="sm" variant="outline" onClick={open}>
              {t("Düzenle")}
            </Button>
          </span>
        )}
      </div>
      {editing ? (
        <div className="flex flex-col gap-3">
          {!voice && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`${id}-status`}>{t("Yazı modunda durum satırı")}</Label>
              <Input
                id={`${id}-status`}
                value={statusText}
                maxLength={80}
                autoComplete="off"
                placeholder={fallback?.status ?? undefined}
                onChange={(e) => setStatusText(e.target.value)}
              />
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${id}-phrases`}>{t("Sesli cümleler (her satıra bir tane)")}</Label>
            <Textarea
              id={`${id}-phrases`}
              rows={Math.min(5, Math.max(2, lines.length + 1))}
              value={phraseText}
              placeholder={fallback?.phrases.join("\n")}
              aria-invalid={tooMany || undefined}
              onChange={(e) => setPhraseText(e.target.value)}
            />
            <p className={tooMany ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>
              {fallback
                ? t("Boş bırakırsan varsayılan kullanılır. En çok {{max}} cümle; sırayla söylenir.", {
                    max: PHRASES_MAX,
                  })
                : t("En çok {{max}} cümle; sırayla söylenir.", { max: PHRASES_MAX })}
            </p>
          </div>
          {!!error && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(error)}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="button" disabled={pending || tooMany} onClick={() => void save()}>
              {pending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
            <Button type="button" variant="ghost" onClick={() => setEditing(false)}>
              {t("Vazgeç")}
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-1 text-label">
          {!voice && shownStatus && (
            <p>
              <span className="text-muted-foreground">{t("Yazı:")}</span> {shownStatus}…
            </p>
          )}
          <p>
            <span className="text-muted-foreground">{t("Ses:")}</span> {shownPhrases.map((p) => `“${p}”`).join(" · ")}
          </p>
        </div>
      )}
    </li>
  )
}
