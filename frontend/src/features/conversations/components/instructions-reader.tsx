import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"

/** Karttaki kısaltma: on satır; dar kartta bir satıra yaklaşık bu kadar harf sığar */
const CARD_LINES = 10
const CHARS_PER_LINE = 30

/** Talimat kartta kısaltılmış olabilir mi: sarılan satırlar tahmin edilir (şüphede düğme görünür). */
export const isLongInstructions = (text: string) =>
  text.split("\n").reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / CHARS_PER_LINE)), 0) > CARD_LINES

/** "Tümünü oku": uzun proje talimatının tamamı, kendi içinde kayan geniş pencerede (yalnızca okunur). */
export function InstructionsReader({ text }: { text: string }) {
  const { t } = useTranslation()
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="link" size="sm" className="h-auto min-h-6 px-0">
          {t("Tümünü oku")}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{t("Proje talimatı")}</DialogTitle>
          <DialogDescription>{t("Bu projedeki her sohbette cevaplara eklenir.")}</DialogDescription>
        </DialogHeader>
        {/* Klavyeyle de kaydırılabilsin diye odaklanır */}
        <div
          role="region"
          aria-label={t("Proje talimatı")}
          tabIndex={0}
          className="max-h-[60dvh] overflow-y-auto rounded-md border p-3 text-sm break-words whitespace-pre-line outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {text}
        </div>
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline">{t("Kapat")}</Button>
          </DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
