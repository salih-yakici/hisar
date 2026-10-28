import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { errorMessage } from "@/lib/errors"
import { cn } from "cn"
import type { InternetMode } from "../api"
import { useSetSandboxInternet } from "../hooks"

/** Kurumun internet kipi (IE, ADR-081): izin listesi (varsayılan) ya da bütün internet (engel listesi dışında).
 * Açık kipe geçiş riski açıkça yazan onayla; geri dönüş onaysız (daha dar). Karar kurumun. */
export function InternetModeChooser({ mode }: { mode: InternetMode }) {
  const { t } = useTranslation()
  const set = useSetSandboxInternet()
  const [confirming, setConfirming] = useState(false)

  function choose(next: InternetMode) {
    if (next === mode || set.isPending) return
    if (next === "open") return setConfirming(true)
    set.mutate(next, { onSuccess: () => toast.success(t("Yalnızca izin listesindeki alan adlarına çıkılır.")) })
  }

  return (
    <>
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm font-medium">{t("Kural")}</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {(
            [
              ["allowlist", t("İzin listesi"), t("Yalnızca listedeki alan adları. Önerilen.")],
              ["open", t("Bütün internet"), t("Engel listesindekiler dışında her genel site.")],
            ] as const
          ).map(([value, label, hint]) => (
            <label
              key={value}
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150 has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                mode === value ? "border-primary bg-primary/5" : "hover:bg-accent/50",
                set.isPending && "cursor-wait opacity-70"
              )}
            >
              <input
                type="radio"
                name="internet-kipi"
                value={value}
                checked={mode === value}
                disabled={set.isPending}
                onChange={() => choose(value)}
                className="mt-1 accent-primary"
              />
              <span className="flex flex-col">
                <span className="text-sm font-medium">{label}</span>
                <span className="text-xs text-muted-foreground">{hint}</span>
              </span>
            </label>
          ))}
        </div>
        {set.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(set.error)}
          </p>
        )}
      </fieldset>
      <AlertDialog open={confirming} onOpenChange={setConfirming}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("Bütün internete açılsın mı?")}</AlertDialogTitle>
            <AlertDialogDescription asChild>
              <div className="flex flex-col gap-2 text-sm text-muted-foreground">
                <p>
                  {t(
                    "Kod çalıştırma ve web tarayıcısı engel listesindekiler dışında her genel siteye HTTPS ile çıkabilir."
                  )}
                </p>
                <ul className="list-disc space-y-1 pl-5">
                  <li>
                    {t(
                      "Sayfa açmak ve okumak onaysızdır. Bir sayfaya gizlenmiş talimat, ajanı başka bir siteyi açmaya yönlendirebilir; adres satırındaki bilgiyle veri o siteye taşınabilir."
                    )}
                  </li>
                  <li>{t("Tıklama, yazma ve form gönderme yine onay ister.")}</li>
                  <li>{t("İç ağa ve özel adreslere her kipte çıkış yoktur; düz HTTP kapalıdır.")}</li>
                  <li>{t("Çıkılan her alan adı kayda geçer; bu değişiklik de denetim kaydına yazılır.")}</li>
                </ul>
                <p>{t("İzin listen silinmez; İzin listesi kipine dönünce yeniden geçerli olur.")}</p>
              </div>
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={() =>
                set.mutate("open", {
                  onSuccess: () => toast.success(t("Bütün internet açıldı. Engellemek istediklerini listeye ekle.")),
                })
              }
            >
              {t("Bütün internete aç")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
