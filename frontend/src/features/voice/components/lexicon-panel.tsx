import { LightbulbIcon, MicIcon, PencilIcon, Trash2Icon, Volume2Icon } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { errorMessage } from "@/lib/errors"
import { useAddLexiconEntry, useDeleteLexiconEntry, useLexicon, useUpdateLexiconEntry } from "../hooks/use-lexicon"
import { useSynthesize } from "../hooks/use-voice"
import { useVoiceAvailability } from "@/lib/speech/hooks"
import type { LexiconEntry, LexiconKind } from "../types"
import { LexiconEntryForm } from "./lexicon-entry-form"
import { blobUrl } from "@/lib/download"
import { DEFAULT_VOICE } from "@/lib/voice"

/** Kurum sözlüğü (SES S3): telaffuz kayıtları ve tanınacak kelimeler; API, stüdyo ve ses ajanında aynı yoldan. */
export function LexiconPanel({ canManage }: { canManage: boolean }) {
  const { t } = useTranslation()
  const lexicon = useLexicon()
  if (lexicon.isPending) return <LoadingSkeleton rows={5} />
  if (lexicon.isError) return <ErrorState error={lexicon.error} onRetry={() => void lexicon.refetch()} />
  const by = (kind: LexiconKind) => lexicon.data.filter((e) => e.kind === kind)
  return (
    <Tabs defaultValue="tts" className="flex flex-col gap-5">
      <TabsList>
        <TabsTrigger value="tts">
          <Volume2Icon aria-hidden />
          {t("Telaffuz")}
          <span className="text-xs text-muted-foreground tabular-nums">{by("tts").length}</span>
        </TabsTrigger>
        <TabsTrigger value="stt">
          <MicIcon aria-hidden />
          {t("Tanınacak kelimeler")}
          <span className="text-xs text-muted-foreground tabular-nums">{by("stt").length}</span>
        </TabsTrigger>
      </TabsList>
      <TabsContent value="tts">
        <KindSection
          kind="tts"
          entries={by("tts")}
          canManage={canManage}
          intro={t(
            "Seslendirmede yazılış okunuşa çevrilir; Türkçe okunuş kurallarından önce gelir. Ses API'si, Ses Stüdyosu ve ses ajanları aynı sözlüğü kullanır; değişiklik bir dakika içinde geçerli olur."
          )}
          empty={t("Modelin yanlış okuduğu kelime ve kısaltmaları okunuşlarıyla ekle, ör. rica → ridja.")}
          tips={[
            t("Yaygın kısaltma ve okunuşlar (KDV, POS, Dr., Mah. gibi) zaten tanımlı; yalnızca yanlış okunanı ekle."),
            t(
              "Harf harf okunacak kısaltmayı büyük harf ve boşlukla yaz: EFT → E F T. Küçük harf (e fe te) ya da bitişik yazım (efete) kötü okunur."
            ),
            t("Model c harfini k okuyabilir; c sesi için dj yaz: rica → ridja."),
            t("Kaydettikten sonra Dinle ile dene; beğenmezsen düzenle."),
          ]}
        />
      </TabsContent>
      <TabsContent value="stt">
        <KindSection
          kind="stt"
          entries={by("stt")}
          canManage={canManage}
          intro={t(
            "Yazıya dökmede bu kelimeler modele ipucu olarak verilir; kurumun ürün adları ve kısaltmaları doğru yazılır."
          )}
          empty={t("Modelin yanlış yazdığı kurum kelimelerini ekle, ör. KVKK, SGK, ürün adların.")}
        />
      </TabsContent>
    </Tabs>
  )
}

function KindSection({
  kind,
  entries,
  canManage,
  intro,
  empty,
  tips,
}: {
  kind: LexiconKind
  entries: LexiconEntry[]
  canManage: boolean
  intro: string
  empty: string
  tips?: string[]
}) {
  const { t } = useTranslation()
  const add = useAddLexiconEntry()
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-t-4 border-t-voice bg-card p-5 sm:p-6">
      <p className="max-w-prose text-muted-foreground">{intro}</p>
      {tips && (
        <section aria-labelledby={`${kind}-tips`} className="rounded-md border bg-muted/40 p-4">
          <h3 id={`${kind}-tips`} className="flex items-center gap-2 text-sm font-medium">
            <LightbulbIcon aria-hidden className="size-4 text-voice" />
            {t("İpuçları")}
          </h3>
          <ul className="mt-2 flex max-w-prose list-disc flex-col gap-1 pl-5 text-sm text-muted-foreground">
            {tips.map((tip) => (
              <li key={tip}>{tip}</li>
            ))}
          </ul>
        </section>
      )}
      {canManage && (
        <section aria-label={t("Yeni kayıt")} className="rounded-md bg-voice-soft/50 p-4">
          <LexiconEntryForm
            kind={kind}
            submitLabel={add.isPending ? t("Ekleniyor…") : t("Ekle")}
            pending={add.isPending}
            error={add.error}
            onSubmit={(body, done) =>
              add.mutate(body, {
                onSuccess: (created) => {
                  toast.success(t("{{term}} sözlüğe eklendi.", { term: created.term }))
                  done()
                },
              })
            }
          />
        </section>
      )}
      {entries.length === 0 ? (
        <EmptyState description={canManage ? empty : t("Kurumun sözlüğünde henüz kayıt yok; yöneticin ekleyebilir.")} />
      ) : (
        <ul className="flex flex-col divide-y rounded-md border">
          {entries.map((e) => (
            <EntryRow key={e.id} entry={e} canManage={canManage} />
          ))}
        </ul>
      )}
    </div>
  )
}

function EntryRow({ entry: e, canManage }: { entry: LexiconEntry; canManage: boolean }) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const update = useUpdateLexiconEntry()
  const remove = useDeleteLexiconEntry()
  if (editing)
    return (
      <li className="p-4">
        <LexiconEntryForm
          kind={e.kind === "tts" ? "tts" : "stt"}
          initial={{ term: e.term, reading: e.reading ?? "", caseSensitive: e.case_sensitive, note: e.note ?? "" }}
          submitLabel={update.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          pending={update.isPending}
          error={update.error}
          onSubmit={(body) => update.mutate({ id: e.id, body }, { onSuccess: () => setEditing(false) })}
          onCancel={() => setEditing(false)}
        />
      </li>
    )
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <p className="break-words">
          <span className="font-medium" translate="no">
            {e.term}
          </span>
          {e.reading && (
            <>
              <span aria-hidden className="mx-2 text-muted-foreground">
                →
              </span>
              <span className="sr-only">{t("okunuşu")}</span>
              <span className="text-voice">{e.reading}</span>
            </>
          )}
        </p>
        {(e.note || e.case_sensitive) && (
          <p className="text-xs text-muted-foreground">
            {[e.case_sensitive ? t("Harf duyarlı") : null, e.note].filter(Boolean).join(" · ")}
          </p>
        )}
      </div>
      {e.reading && <ListenButton text={e.reading} />}
      {canManage &&
        (confirming ? (
          <span className="flex items-center gap-2 text-sm">
            {t("Silinsin mi?")}
            <Button
              size="sm"
              variant="destructive"
              disabled={remove.isPending}
              onClick={() => remove.mutate(e.id, { onError: (err) => toast.error(errorMessage(err)) })}
            >
              {t("Sil")}
            </Button>
            <Button size="sm" variant="ghost" autoFocus onClick={() => setConfirming(false)}>
              {t("Vazgeç")}
            </Button>
          </span>
        ) : (
          <span className="flex items-center gap-1">
            <Button
              size="icon-sm"
              variant="ghost"
              aria-label={t("{{term}} kaydını düzenle", { term: e.term })}
              onClick={() => setEditing(true)}
            >
              <PencilIcon aria-hidden />
            </Button>
            <Button
              size="icon-sm"
              variant="ghost"
              aria-label={t("{{term}} kaydını sil", { term: e.term })}
              onClick={() => setConfirming(true)}
            >
              <Trash2Icon aria-hidden />
            </Button>
          </span>
        ))}
    </li>
  )
}

/** Okunuşu o anda seslendirir (sözlük önbelleğini beklemeden: okunuş metni olduğu gibi). */
function ListenButton({ text }: { text: string }) {
  const { t } = useTranslation()
  const availability = useVoiceAvailability()
  const synth = useSynthesize()
  const audio = useRef<HTMLAudioElement | null>(null)
  useEffect(() => () => audio.current?.pause(), [])
  if (!availability.data?.tts) return null
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={synth.isPending}
      onClick={() =>
        synth.mutate(
          { input: text, voice: DEFAULT_VOICE, speed: 1, normalize: false },
          {
            onSuccess: (blob) => {
              audio.current?.pause()
              const url = blobUrl(blob)
              audio.current = new Audio(url)
              audio.current.onended = () => URL.revokeObjectURL(url)
              void audio.current.play()
            },
            onError: (err) => toast.error(errorMessage(err)),
          }
        )
      }
    >
      <Volume2Icon aria-hidden />
      {t("Dinle")}
    </Button>
  )
}
