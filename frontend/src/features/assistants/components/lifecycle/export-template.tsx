/** Asistanı katalog şablonu olarak dışa aktarma (SD): YAML indirilir; kuruma özgü parçalar dosyaya girmez. */
import { useState } from "react"
import { FileDownIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { exportTemplate } from "../../api"

export function ExportTemplateButton({ id, slug, version }: { id: string; slug: string; version?: number }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)

  async function onExport() {
    setBusy(true)
    try {
      const yaml = await exportTemplate(id, version)
      const url = URL.createObjectURL(new Blob([yaml], { type: "text/yaml;charset=utf-8" }))
      Object.assign(document.createElement("a"), { href: url, download: `${slug}.yaml` }).click()
      URL.revokeObjectURL(url)
      toast.success(t("Şablon indirildi. Bağlantılar, koleksiyonlar ve kurumun kendi skill'leri dosyaya girmez."))
    } catch (error) {
      toast.error(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => void onExport()}>
      <FileDownIcon aria-hidden /> {busy ? t("Hazırlanıyor…") : t("Şablon olarak dışa aktar")}
    </Button>
  )
}
