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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

/** "Kodu göster": stüdyodaki ayarların genel ses API'sindeki karşılığı; geliştirici buradan API'ye geçer. */
export function CodeDialog({ examples }: { examples: { curl: string; python: string } }) {
  const { t } = useTranslation()
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <CodeIcon aria-hidden />
          {t("Kodu göster")}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t("Aynısını API'den yap")}</DialogTitle>
          <DialogDescription>
            {t(
              "Ses API'si OpenAI uyumlu. Anahtarını API anahtarları sayfasından al; burada yer tutucu olarak duruyor."
            )}
          </DialogDescription>
        </DialogHeader>
        <Tabs defaultValue="curl" className="min-w-0">
          <TabsList>
            <TabsTrigger value="curl">curl</TabsTrigger>
            <TabsTrigger value="python">Python</TabsTrigger>
          </TabsList>
          <TabsContent value="curl">
            <CodeBlock code={examples.curl} label={t("Terminal")} />
          </TabsContent>
          <TabsContent value="python">
            <CodeBlock code={examples.python} label="Python" />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  )
}
