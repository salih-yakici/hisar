/** Yazma alanının altında "Verilerin nasıl saklanır" (SBN): o sohbette geçerli saklama ve aydınlatma notları tıklamayla
 * açılan pencerede madde madde. Not yoksa düğme yok; koşu sürerken de açılır. Dene ve koleksiyon sohbetinde yazısı
 * görünür; Sohbet ekranında ve proje sayfasında yalnız "i" simgesi (`iconOnly`, GDS Kabul 1). */
import { useId } from "react"
import { InfoIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Popover, PopoverContent, PopoverHeader, PopoverTitle, PopoverTrigger } from "@/components/ui/popover"

export function StorageNotice({
  notes,
  iconOnly = false,
}: {
  notes: readonly string[]
  /** Yalnız simge; ad ekran okuyucuda ve ipucunda aynı */
  iconOnly?: boolean
}) {
  const { t } = useTranslation()
  const titleId = useId()
  if (notes.length === 0) return null
  return (
    <Popover>
      <PopoverTrigger asChild>
        {iconOnly ? (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="size-11 shrink-0 text-muted-foreground sm:size-9"
            aria-label={t("Verilerin nasıl saklanır")}
            title={t("Verilerin nasıl saklanır")}
          >
            <InfoIcon aria-hidden />
          </Button>
        ) : (
          <Button type="button" variant="ghost" size="sm" className="self-start text-muted-foreground">
            <InfoIcon aria-hidden /> {t("Verilerin nasıl saklanır")}
          </Button>
        )}
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align={iconOnly ? "end" : "start"}
        aria-labelledby={titleId}
        className="w-80 max-w-[calc(100vw-2rem)]"
        // Esc yalnız pencereyi kapatır: süren cevabı durduran dinleyiciye (`ChatConversation`) ulaşmaz (Kabul 2)
        onEscapeKeyDown={(e) => e.stopPropagation()}
      >
        <PopoverHeader>
          <PopoverTitle id={titleId}>{t("Verilerin nasıl saklanır")}</PopoverTitle>
        </PopoverHeader>
        <ul className="grid list-disc gap-1.5 pl-4 text-muted-foreground">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </PopoverContent>
    </Popover>
  )
}
