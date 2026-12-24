import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { messageForCode } from "@/lib/errors"

/** Kaydederken çakışma (PPY Kabul 6): neyin değiştiğini iddia etmez (paylaşım da olabilir). Yapılanlar ekranda;
 * güncel hâl yüklenir, istenirse yapılanlara dönülür. */
export function ConflictNote({
  latest,
  nothingLeft = false,
  onToggle,
}: {
  /** Ekranda güncel hâl var */
  latest: boolean
  /** Yapılan değişiklik güncel hâlde zaten var: kaydedecek bir şey yok */
  nothingLeft?: boolean
  onToggle: () => void
}) {
  const { t } = useTranslation()
  const same = nothingLeft && !latest
  return (
    <div className="flex flex-col items-start gap-2.5 rounded-md border border-warning/30 bg-warning/10 p-3">
      <InlineError className="text-foreground">{messageForCode("project_conflict")}</InlineError>
      <p role="status" className="text-label text-muted-foreground">
        {same
          ? t("Yaptığın değişiklik güncel hâlde zaten var; kaydedecek bir şey kalmadı.")
          : latest
            ? t("Ekranda projenin güncel hâli var. Değişikliklerin kaybolmadı, geri dönebilirsin.")
            : t("Değişikliklerin duruyor. Kaydet'e basarsan geçerli olur.")}
      </p>
      {!same && (
        <Button type="button" variant="outline" size="sm" onClick={onToggle}>
          {latest ? t("Değişikliklerime dön") : t("Güncel hâli yükle")}
        </Button>
      )}
    </div>
  )
}
