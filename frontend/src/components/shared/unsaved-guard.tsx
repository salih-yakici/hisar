/** Kaydedilmemiş değişiklikle sayfadan çıkarken sorar (uygulama içi gezinme ve sekmeyi kapatma / yenileme). */
import { useBlocker } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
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

export function UnsavedGuard({ dirty }: { dirty: boolean }) {
  const { t } = useTranslation()
  // Yalnızca başka sayfaya geçiş: aynı sayfada adım ya da sekme değişimi (arama parametresi) sormaz
  const blocker = useBlocker({
    shouldBlockFn: ({ current, next }) => dirty && current.pathname !== next.pathname,
    enableBeforeUnload: () => dirty,
    withResolver: true,
  })
  return (
    <AlertDialog open={blocker.status === "blocked"} onOpenChange={(open) => !open && blocker.reset?.()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("Kaydedilmemiş değişiklikler var")}</AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Sayfadan çıkarsan bu değişiklikler kaybolur. Kalıp kaydedebilir ya da değişikliklerden vazgeçebilirsin."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel onClick={() => blocker.reset?.()}>{t("Sayfada kal")}</AlertDialogCancel>
          <AlertDialogAction onClick={() => blocker.proceed?.()}>{t("Değişikliklerden vazgeç")}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
