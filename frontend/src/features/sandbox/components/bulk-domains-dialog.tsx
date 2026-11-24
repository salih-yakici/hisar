import { useId, useRef, useState } from "react"
import { FileUpIcon, ListPlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { skippedDomainOutReasonValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { BulkAdded, DomainKind } from "../api"
import { useAddSandboxDomains } from "../hooks"
import { BULK_MAX, parseDomainList } from "../parse"
import { InlineError } from "@/components/shared/inline-error"

const REASONS = enumMap(skippedDomainOutReasonValues)<string>({
  invalid: k("Geçersiz biçim"),
  exists: k("Listede zaten var"),
  duplicate: k("Girdide yinelenen"),
})

/** Toplu ekleme (IE): yapıştırma ya da .txt / .csv dosyası (dosya tarayıcıda okunur, sunucuya yalnızca liste gider).
 * Sonuçta eklenenler ve atlananlar nedeniyle; sınırı aşan istekte hiçbiri eklenmez. */
export function BulkDomainsDialog({ kind }: { kind: DomainKind }) {
  const { t } = useTranslation()
  const add = useAddSandboxDomains()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState("")
  const [note, setNote] = useState("")
  const [result, setResult] = useState<BulkAdded | null>(null)
  const file = useRef<HTMLInputElement>(null)
  const textId = useId()
  const noteId = useId()
  const domains = parseDomainList(text)
  const tooMany = domains.length > BULK_MAX

  function reset() {
    setText("")
    setNote("")
    setResult(null)
    add.reset()
  }

  function onSubmit() {
    add.mutate(
      { domains, note: note.trim() || undefined, kind },
      {
        onSuccess: (done) => {
          setResult(done)
          if (done.added.length > 0) toast.success(t("{{count}} alan adı eklendi.", { count: done.added.length }))
        },
      }
    )
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (add.isPending) return
        setOpen(next)
        if (!next) reset()
      }}
    >
      <DialogTrigger asChild>
        <Button type="button" variant="outline">
          <ListPlusIcon aria-hidden /> {t("Toplu ekle")}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {kind === "allow" ? t("Alan adlarını toplu ekle") : t("Engellenecek alan adlarını toplu ekle")}
          </DialogTitle>
          <DialogDescription>
            {t(
              "Her satıra ya da virgülle ayırarak bir alan adı yaz, ya da .txt / .csv dosyası seç. # ile başlayan satırlar atlanır. Geçersiz ve listede olanlar eklenmez, nedeniyle gösterilir."
            )}
          </DialogDescription>
        </DialogHeader>
        {result ? (
          <BulkResult result={result} />
        ) : (
          <div className="flex flex-col gap-3">
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor={textId}>{t("Alan adları")}</Label>
                <Button type="button" variant="ghost" size="sm" onClick={() => file.current?.click()}>
                  <FileUpIcon aria-hidden /> {t("Dosyadan al")}
                </Button>
                <input
                  ref={file}
                  type="file"
                  accept=".txt,.csv,text/plain,text/csv"
                  className="hidden"
                  aria-hidden
                  tabIndex={-1}
                  onChange={(e) => {
                    const chosen = e.target.files?.[0]
                    e.target.value = ""
                    if (chosen)
                      void chosen.text().then((content) => setText((prev) => (prev ? `${prev}\n` : "") + content))
                  }}
                />
              </div>
              <Textarea
                id={textId}
                value={text}
                onChange={(e) => setText(e.target.value)}
                spellCheck={false}
                translate="no"
                aria-invalid={tooMany}
                aria-describedby={`${textId}-sayac`}
                placeholder={"api.firma.com.tr\n*.firma.com.tr\npypi.org"}
                className="min-h-32 font-mono text-label"
              />
              <p
                id={`${textId}-sayac`}
                aria-live="polite"
                className={tooMany ? "text-xs text-destructive" : "text-xs text-muted-foreground"}
              >
                {tooMany
                  ? t("{{count}} alan adı; bir seferde en çok {{max}}. Listeyi böl.", {
                      count: domains.length,
                      max: BULK_MAX,
                    })
                  : t("{{count}} alan adı", { count: domains.length })}
              </p>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={noteId}>{t("Not (isteğe bağlı)")}</Label>
              <Input
                id={noteId}
                placeholder={t("ör. tedarikçi portalları")}
                value={note}
                maxLength={200}
                onChange={(e) => setNote(e.target.value)}
              />
            </div>
            {add.isError && <InlineError error={add.error} className="break-words" />}
          </div>
        )}
        <DialogFooter>
          {result ? (
            <>
              <Button type="button" variant="outline" onClick={reset}>
                {t("Başka liste ekle")}
              </Button>
              <Button type="button" onClick={() => setOpen(false)}>
                {t("Kapat")}
              </Button>
            </>
          ) : (
            <>
              <Button type="button" variant="outline" disabled={add.isPending} onClick={() => setOpen(false)}>
                {t("Vazgeç")}
              </Button>
              <Button
                type="button"
                disabled={domains.length === 0 || tooMany || add.isPending}
                onClick={() => void onSubmit()}
              >
                {add.isPending ? t("Ekleniyor…") : t("{{count}} alan adını ekle", { count: domains.length })}
              </Button>
            </>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function BulkResult({ result }: { result: BulkAdded }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p role="status">
        {t("{{added}} eklendi, {{skipped}} atlandı.", { added: result.added.length, skipped: result.skipped.length })}
      </p>
      {result.skipped.length > 0 && (
        <ul className="flex max-h-60 flex-col divide-y overflow-y-auto rounded-lg border" aria-label={t("Atlananlar")}>
          {result.skipped.map((s, i) => (
            <li key={`${s.domain}-${i}`} className="flex items-center justify-between gap-3 px-3 py-2">
              <span className="min-w-0 truncate font-mono text-label" translate="no" title={s.domain}>
                {s.domain}
              </span>
              <span className="shrink-0 text-xs text-muted-foreground">{t(REASONS[s.reason])}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
