/** "Kodu göster": Dene'deki denetimin dış koruma API'sindeki karşılığı (`POST /v1/guard/check`, docs/03). */
import { CodeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { curlJson } from "@/lib/api-examples/snippet"
import { PUBLIC_API_URL } from "@/lib/config"
import type { Side } from "../types"

/** Örnekteki metin kısaltılır (uzun metin pencereyi doldurmasın). */
const EXAMPLE_CHARS = 200

export function GuardCodeDialog({
  text,
  side,
  profile,
  draft = false,
}: {
  text: string
  side: Side
  profile?: string
  /** Taslak kaydedilmediği için örnek kayıtlı profil (kurum varsayılanı) üzerinden */
  draft?: boolean
}) {
  const { t } = useTranslation()
  const input = text.length > EXAMPLE_CHARS ? `${text.slice(0, EXAMPLE_CHARS)}…` : text
  const code = curlJson(PUBLIC_API_URL, "/guard/check", { input, side, ...(profile && { profile }) })
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm">
          <CodeIcon aria-hidden />
          {t("Kodu göster")}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t("Aynısını API'den yap")}</DialogTitle>
          <DialogDescription>
            {t(
              "Koruma API'si aynı motoru kendi uygulamanda çağırır. Anahtarını API anahtarları sayfasından al; burada yer tutucu olarak duruyor."
            )}
          </DialogDescription>
        </DialogHeader>
        {draft && (
          <p className="text-sm text-muted-foreground">
            {t("Taslak kaydedilmediği için örnek kayıtlı profille (kurum varsayılanı); kaydedince profil adını yaz.")}
          </p>
        )}
        <CodeBlock code={code} label={t("Terminal")} />
      </DialogContent>
    </Dialog>
  )
}
