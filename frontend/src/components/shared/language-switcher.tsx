import { LanguagesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { LANGUAGES, LANGUAGE_LABEL, currentLanguage, setLanguage, type Language } from "@/lib/i18n"

/** Dil seçimi (ADR-023): tarayıcıda hatırlanır; kabukta ve karşılama sayfasında. */
export function LanguageSwitcher() {
  const { t } = useTranslation()
  const lang = currentLanguage()
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="sm" aria-label={t("Dil")} className="h-11 gap-1.5 px-2.5 md:h-9">
          <LanguagesIcon aria-hidden />
          <span className="font-mono text-xs font-medium tracking-wide uppercase">{lang}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuRadioGroup value={lang} onValueChange={(v) => void setLanguage(v as Language)}>
          {LANGUAGES.map((l) => (
            <DropdownMenuRadioItem key={l} value={l} lang={l}>
              {LANGUAGE_LABEL[l]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
