/** "İnternette ara" kartı (WA, ADR-107): seçilince asistanın `tools` listesine `web_search` girer. Aramanın yapılması
 * için ayrıca kurulumda (`/auth/me` features.web_search) ve kurumda (Koruma › İnternette arama) açık olmalı.
 * Yetenekler › Araçlar › İnternet'te tek satır (ATA); kurulumda kapalıyken pasif (seçili kalmışsa kapatılabilir), kurumda
 * kapalıyken seçilebilir; rozet ve nedeni satırın altında. */
import { Link } from "@tanstack/react-router"
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { GlobeIcon } from "lucide-react"
import { ToolRow } from "@/features/assistants/components/wizard/tool-row"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"
import { useWebSearchSettings } from "@/lib/web-search/hooks"
import { TRANSFER_NOTE } from "@/lib/web-search/transfer-note"
import { InlineError } from "@/components/shared/inline-error"
import { StatusBadge } from "@/components/shared/status-badge"

/** `installed`: kurulumda açık mı (rota verir). Kurum ayarı yalnızca kurulumda açıkken okunur; bilinmiyorsa not yok. */
export function WebSearchCard({ form, installed = false }: { form: Form; installed?: boolean }) {
  const { t } = useTranslation()
  const settings = useWebSearchSettings(installed)
  const tenantOff = installed && settings.isSuccess && !settings.data.allowed
  const tools = useWatch({ control: form.control, name: "tools" })
  const checked = tools.includes(WEB_SEARCH_TOOL)
  // Araçlar kutucuklarıyla aynı alan (`tools`); ikinci Controller yerine değer yazımı (tek kayıtlı alan)
  const toggle = (on: boolean) =>
    form.setValue("tools", on ? [...tools, WEB_SEARCH_TOOL] : tools.filter((v) => v !== WEB_SEARCH_TOOL), {
      shouldDirty: true,
      shouldValidate: form.formState.isSubmitted,
    })
  return (
    <ToolRow
      icon={GlobeIcon}
      id="wz-web-search"
      title={t("İnternette ara")}
      help={t("İnternette arar; cevapta kaynak adresini gösterir.")}
      detail={t(
        "Asistan kurum belgelerinde olmayan güncel bilgiyi internette arar ve cevapta kullandığı her sonucun adresini yazar. Belgeyle çelişkide belgedeki bilgiyi verir. Sayfa açmaz; sayfa açmak için Web tarayıcısı gerekir."
      )}
      checked={checked}
      onChange={toggle}
      // Kurulumda kapalıyken açılamaz; seçili kalmışsa kapatılabilir (araç sınırına sayılır). Kurumda kapalıyken seçilebilir.
      disabled={!installed && !checked}
      badges={
        !installed ? (
          <StatusBadge tone="neutral">{t("Kurulumda kapalı")}</StatusBadge>
        ) : (
          tenantOff && <StatusBadge tone="warning">{t("Kurumda kapalı")}</StatusBadge>
        )
      }
    >
      {checked && <p className="text-label break-words text-muted-foreground">{t(TRANSFER_NOTE)}</p>}
      {!installed && (
        <p className="text-label text-muted-foreground">
          {t("İnternette arama bu kurulumda henüz kapalı. Ayar saklanır; açılınca asistan internette arar.")}
        </p>
      )}
      {installed && settings.isError && (
        <InlineError className="text-label">
          {t("Kurumun internette arama ayarı okunamadı; asistanın arayıp aramayacağı bilinmiyor.")}
        </InlineError>
      )}
      {tenantOff && (
        <InlineError className="text-label text-warning">
          {t("Kurumunda internette arama kapalı; açılana kadar asistan aramaz.")}{" "}
          <Link to="/guardrails" hash="web-search" className="underline underline-offset-2">
            {t("Koruma › İnternette arama")}
          </Link>
        </InlineError>
      )}
    </ToolRow>
  )
}
