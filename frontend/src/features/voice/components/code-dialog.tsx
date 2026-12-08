import { CodeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ApiExampleTabs } from "@/components/shared/api-example/api-example-tabs"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import type { Snippets } from "@/lib/api-examples/snippet"

/** "Kodu göster": stüdyodaki ayarların genel ses API'sindeki karşılığı; geliştirici buradan API'ye geçer. */
export function CodeDialog({ examples }: { examples: Snippets }) {
  const { t } = useTranslation()
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <CodeIcon aria-hidden />
          {t("Kodu göster")}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t("Aynısını API'den yap")}</DialogTitle>
          <DialogDescription>
            {t(
              "Ses API'si OpenAI uyumlu. Anahtarını API anahtarları sayfasından al; burada yer tutucu olarak duruyor."
            )}
          </DialogDescription>
        </DialogHeader>
        <ApiExampleTabs examples={examples} />
      </DialogContent>
    </Dialog>
  )
}
