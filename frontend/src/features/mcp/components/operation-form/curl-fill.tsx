/** cURL'den doldur (ARC, G-K11): metin tarayıcıda çözülür, form dolunca silinir; hiçbir yerde saklanmaz. */
import { useId, useState } from "react"
import { CodeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { type CurlDraft, type CurlIssue, parseCurl } from "@/features/mcp/curl-import"
import { k } from "@/lib/i18n"

const ISSUES: Record<CurlIssue, string> = {
  unreadable: k("Komut okunamadı. curl ile başlayan tam komutu, tırnaklarıyla birlikte yapıştır."),
  no_url: k("Adres bulunamadı. https:// ile başlayan bir örnek yapıştır."),
  unsupported_method: k("Bu yöntem araç olarak açılamaz. GET, POST, PUT ya da PATCH örneği yapıştır."),
  unsupported_body: k("Gövde JSON değil. Form ve dosya gönderen uçlar eklenemez."),
  body_in_get: k("GET isteğinde gövde var. Yöntemi ve gövdeyi elle gir."),
}

export function CurlFill({ baseUrl, onFill }: { baseUrl: string; onFill: (draft: CurlDraft) => void }) {
  const { t } = useTranslation()
  const uid = useId()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState("")
  const [issue, setIssue] = useState<CurlIssue | null>(null)
  const [outside, setOutside] = useState(false)
  const toggle = () => {
    setOpen(!open)
    setText("")
    setIssue(null)
  }
  const fill = () => {
    const result = parseCurl(text, baseUrl)
    if (!result.ok) {
      setIssue(result.issue)
      return
    }
    setOutside(result.draft.outsideBase)
    toggle()
    onFill(result.draft)
  }
  return (
    <div className="flex flex-col gap-3">
      <Button type="button" variant="outline" className="self-start" aria-expanded={open} onClick={toggle}>
        <CodeIcon aria-hidden /> {t("cURL'den doldur")}
      </Button>
      {open && (
        <div className="flex flex-col gap-3 rounded-xl border bg-secondary/40 p-4">
          <FormField
            id={`${uid}-curl`}
            label={t("Çalışan bir cURL örneği yapıştır")}
            error={issue ? ISSUES[issue] : undefined}
            help={t("Tarayıcında okunur, kaydedilmez. Anahtarlar ve değerler alınmaz; yalnızca yol, adlar ve türler.")}
          >
            {(aria) => (
              <Textarea
                id={`${uid}-curl`}
                rows={3}
                spellCheck={false}
                autoComplete="off"
                className="bg-background font-mono md:text-xs"
                translate="no"
                placeholder={`curl -X POST ${baseUrl.replace(/\/+$/, "")}/… -d '{…}'`}
                value={text}
                onChange={(e) => {
                  setText(e.target.value)
                  setIssue(null)
                }}
                {...aria}
              />
            )}
          </FormField>
          <Button type="button" className="self-start" disabled={!text.trim()} onClick={fill}>
            {t("Formu doldur")}
          </Button>
        </div>
      )}
      {outside && !open && (
        <p role="status" className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-label">
          {t("Örnek başka bir adrese ait. İstekler yalnızca bu API'nin temel adresine gider; yolu kontrol et.")}
        </p>
      )}
    </div>
  )
}
