/** Genel sohbette kişinin düşünme seviyesi (GDS): başta "Kurumun seçimi (…)", ardından modelin seviyeleri. Seçim
 * kişiye kalır (`/chat-preferences`) ve sonraki iletiden başlayarak uygulanır. Modelin yeteneği yoksa ya da henüz
 * bilinmiyorsa görünmez; asistan ve koleksiyon hedefinde çağıran çizmez. */
import { useId } from "react"
import { ChevronDownIcon, LightbulbIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { ApiError } from "@/lib/api-error"
import { useGeneralReasoningSpec } from "@/lib/models/hooks"
import { REASONING, REASONING_UNSUPPORTED, reasoningOf, type ReasoningEffort } from "@/lib/models/reasoning"
import { useReasoningPreference } from "../hooks/use-chat-preferences"

/** Menüde "Kurumun seçimi"nin değeri (Radix değeri metin ister); sunucuya `null` gider. */
const ORG = ""

const isUnsupported = (error: unknown) =>
  error instanceof ApiError && error.details.some((d) => d.field === "reasoning_effort")

export function ReasoningPicker({
  orgEffort,
}: {
  /** Kurumun Ayarlar › Genel asistan'daki seçimi; `null`: seçmemiş, modelin varsayılanı geçerli */
  orgEffort: ReasoningEffort | null
}) {
  const { t } = useTranslation()
  const helpId = useId()
  const errorId = useId()
  const spec = useGeneralReasoningSpec()
  const { saved, save, choice } = useReasoningPreference(spec !== null)
  if (!spec) return null
  if (choice === undefined) {
    if (!saved.isError) return null
    return (
      <div className="flex w-44 shrink-0 flex-col items-start sm:w-auto sm:flex-row sm:items-center">
        <InlineError error={saved.error} className="text-xs" />
        <Button type="button" variant="ghost" size="sm" onClick={() => void saved.refetch()}>
          {t("Tekrar dene")}
        </Button>
      </div>
    )
  }

  const orgLevel = reasoningOf(orgEffort ?? "", spec) ?? spec.default
  // Model değişip seçim listeden çıktıysa sunucu kurumun değerini uygular (Kabul 3); ekran da onu gösterir
  const own = reasoningOf(choice ?? "", spec)
  const orgLabel = t("Kurumun seçimi ({{level}})", { level: t(REASONING[orgLevel]) })
  const pick = (value: string) => {
    const next = spec.levels.find((level) => level === value) ?? null
    if (next !== own) save.mutate(next)
  }

  return (
    // Seviye hep okunur; dar satırda yanındaki uzun asistan ya da proje adı kısalır
    <div className="flex shrink-0 flex-col items-start gap-1">
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            aria-label={t("Düşünme: {{level}}", { level: own ? t(REASONING[own]) : orgLabel })}
            aria-describedby={save.isError ? errorId : undefined}
            className="flex min-h-11 items-center gap-1.5 rounded-full px-2.5 py-1 text-left text-sm hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:min-h-9"
          >
            <LightbulbIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
            {/* Dar ekranda yalnız simge ve seviye; tam ad ekran okuyucuda kalır */}
            <span className="text-label text-muted-foreground max-sm:hidden">{t("Düşünme")}</span>
            <span className="font-medium whitespace-nowrap">{t(REASONING[own ?? orgLevel])}</span>
            <ChevronDownIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent
          side="top"
          align="start"
          collisionPadding={16}
          aria-describedby={helpId}
          className="w-75 max-w-[calc(100vw-2rem)]"
          // Esc yalnız menüyü kapatır: süren cevabı durduran dinleyiciye (`ChatConversation`) ulaşmaz
          onEscapeKeyDown={(e) => e.stopPropagation()}
        >
          <DropdownMenuRadioGroup value={own ?? ORG} onValueChange={pick}>
            <DropdownMenuRadioItem value={ORG} className="min-h-11 data-[state=checked]:font-semibold">
              {orgLabel}
            </DropdownMenuRadioItem>
            {spec.levels.map((level) => (
              <DropdownMenuRadioItem key={level} value={level} className="min-h-11 data-[state=checked]:font-semibold">
                {t(REASONING[level])}
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
          <p id={helpId} className="px-1.5 py-1.5 text-label text-muted-foreground">
            {t("Yüksek seviye daha uzun sürer ve daha çok jeton harcar.")}
          </p>
        </DropdownMenuContent>
      </DropdownMenu>
      {save.isError && (
        <InlineError id={errorId} error={save.error} className="max-w-44 px-2.5 text-xs sm:max-w-72">
          {isUnsupported(save.error) ? t(REASONING_UNSUPPORTED) : undefined}
        </InlineError>
      )}
    </div>
  )
}
