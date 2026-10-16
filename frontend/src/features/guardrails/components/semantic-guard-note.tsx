import { ScanEyeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

/** Anlamsal koruyucu (AK, ADR-025 b'): platformun, kurum kurallarından bağımsız koruması — yalnızca bilgi, ayar yok
 * (kurum kapatamaz, K3). Yalnızca koruyucunun çalıştığı kurulumda gösterilir (/auth/me features.semantic_guard). */
export function SemanticGuardNote() {
  const { t } = useTranslation()
  return (
    <section
      role="note"
      aria-labelledby="anlamsal-koruma"
      className="mb-6 flex gap-3 rounded-xl border bg-card p-4 shadow-xs"
    >
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <ScanEyeIcon aria-hidden className="size-4" />
      </span>
      <div className="flex min-w-0 flex-col gap-1">
        <h2 id="anlamsal-koruma" className="text-sm font-semibold">
          {t("Anlamsal koruma: platform genelinde açık")}
        </h2>
        <p className="text-sm text-muted-foreground">
          {t(
            "Asistan cevapları nefret, tehdit ve ayrımcılık içeriğine karşı taranır; böyle bir cevap kullanıcıya gösterilmez. Kullanıcı mesajları engellenmez, yalnızca işaretlenir (metin saklanmaz); özel nitelikli kişisel veri de işaretlenir."
          )}
        </p>
        <p className="text-xs text-muted-foreground">
          {t("Bu koruma kapatılamaz ve aşağıdaki kurum kurallarından bağımsız çalışır.")}
        </p>
      </div>
    </section>
  )
}
