/** Anlamı değişen uç yeni ad alır ve kapanır (ARC karar 8, A-Y2): kaydetmeden önce söylenir. */
import { useTranslation } from "react-i18next"

import { AffectedAssistants } from "@/features/mcp/components/affected-assistants"
import { useConnectionImpact } from "@/features/mcp/hooks/use-mcp"

/** `connection`: uç şu an açıksa bağlantının adı; o sistemi kullanan asistanlar da gösterilir. */
export function RenameNotice({ name, connection }: { name: string; connection: string | null }) {
  const { t } = useTranslation()
  const impact = useConnectionImpact(connection ?? "", connection !== null)
  return (
    <div className="flex flex-col gap-2">
      <div
        role="status"
        className="flex flex-col gap-1 rounded-lg border border-warning/30 bg-warning/10 p-3 text-label"
      >
        <p className="font-medium">{t("Kaydedince uç yeni ad alır ve kapanır.")}</p>
        <p className="break-words">
          {t(
            "Bu değişiklik ucun ne yaptığını değiştiriyor. {{name}} için verilmiş onay ve otomatik izinler yeni ada geçmez; açmak istersen “Asistanlara aç”ı işaretle.",
            { name }
          )}
        </p>
        <p className="break-words">
          {t("Talimatında ya da skill metninde {{name}} geçen asistanları sen güncelle.", { name })}
        </p>
      </div>
      {connection !== null && <AffectedAssistants query={impact} />}
    </div>
  )
}
