import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { messageForCode } from "@/lib/errors"

/** Kaydederken çakışma (PPY Kabul 6): neyin değiştiğini iddia etmez (paylaşım da olabilir). Yazılanlar ekranda;
 * güncel hâl yüklenir, istenirse yazılana dönülür. */
export function ConflictNote({ latest, onToggle }: { latest: boolean; onToggle: () => void }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col items-start gap-2.5 rounded-md border border-warning/30 bg-warning/10 p-3">
      <InlineError className="text-foreground">{messageForCode("project_conflict")}</InlineError>
      <p role="status" className="text-label text-muted-foreground">
        {latest
          ? t("Ekranda projenin güncel hâli var. Yazdıkların kaybolmadı, geri dönebilirsin.")
          : t("Yazdıkların duruyor. Kaydet'e basarsan senin yazdıkların geçerli olur.")}
      </p>
      <Button type="button" variant="outline" size="sm" onClick={onToggle}>
        {latest ? t("Yazdıklarıma dön") : t("Güncel hâli yükle")}
      </Button>
    </div>
  )
}
