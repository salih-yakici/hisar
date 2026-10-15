/** SSO sihirbazı adımları: alan adı kanıtı (DNS TXT) ve onaya gönderme. */
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { CopyButton } from "@/components/shared/copy-button"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { useSubmitSso, useVerifySsoDomain, useWithdrawSso } from "../../hooks/use-tenant"
import type { Sso } from "../../types"
import { ConfigSummary } from "./summary"

export function CopyRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
      <dt className="shrink-0 text-muted-foreground sm:w-48">{label}</dt>
      <dd className="flex min-w-0 items-center gap-2">
        <code className="min-w-0 rounded bg-background px-2 py-1 break-all" translate="no">
          {value}
        </code>
        <CopyButton value={value} label={label} />
      </dd>
    </div>
  )
}
export function DomainStep({ sso, onNext }: { sso: Sso; onNext: () => void }) {
  const { t } = useTranslation()
  const verify = useVerifySsoDomain()
  const verified = sso.config?.domain_verified ?? false
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm">
        {t(
          "{{domain}} alan adının DNS'ine şu TXT kaydını ekle. Kayıt yalnızca sahipliği kanıtlar; sonra silebilirsin.",
          {
            domain: sso.config?.domain ?? "",
          }
        )}
      </p>
      <dl className="flex flex-col gap-2 rounded-lg border bg-muted/40 p-4 text-[13px]">
        <CopyRow label={t("Ad (host)")} value={sso.dns_name ?? ""} />
        <CopyRow label={t("Tür")} value="TXT" />
        <CopyRow label={t("Değer")} value={sso.dns_value ?? ""} />
      </dl>
      {verify.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(verify.error)}
        </p>
      )}
      <div className="flex flex-wrap items-center justify-end gap-2">
        {verified ? (
          <>
            <StatusBadge tone="success">{t("Alan adı doğrulandı")}</StatusBadge>
            <Button onClick={onNext}>{t("Devam")}</Button>
          </>
        ) : (
          <Button
            disabled={verify.isPending}
            onClick={() => verify.mutate(undefined, { onSuccess: () => toast.success(t("Alan adı doğrulandı.")) })}
          >
            {verify.isPending ? t("Denetleniyor…") : t("Kaydı denetle")}
          </Button>
        )}
      </div>
    </div>
  )
}
export function SubmitStep({ sso, onDone }: { sso: Sso; onDone: () => void }) {
  const { t } = useTranslation()
  const submit = useSubmitSso()
  const withdraw = useWithdrawSso()
  return (
    <div className="flex flex-col gap-4">
      <ConfigSummary sso={sso} />
      <p className="text-[13px] text-muted-foreground">
        {t(
          "Gönderince platform operatörü bağlantıyı inceler ve kimlik servisine uygular; genellikle bir iş günü içinde. Onaydan sonra bu sayfadan kapatıp açabilirsin."
        )}
      </p>
      {submit.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(submit.error)}
        </p>
      )}
      <div className="flex flex-wrap justify-between gap-2">
        {sso.status === "draft" || sso.status === "rejected" ? (
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button variant="ghost" className="text-destructive hover:text-destructive">
                {t("Kurulumu sil")}
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>{t("SSO kurulumu silinsin mi?")}</AlertDialogTitle>
                <AlertDialogDescription>
                  {t("Girdiğin bağlantı bilgileri ve alan doğrulaması silinir. Baştan kurabilirsin.")}
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() => withdraw.mutate(undefined, { onSuccess: () => toast.success(t("Kurulum silindi.")) })}
                >
                  {t("Sil")}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        ) : (
          <span />
        )}
        <Button
          disabled={submit.isPending}
          onClick={() =>
            submit.mutate(undefined, {
              onSuccess: () => {
                toast.success(t("Onaya gönderildi."))
                onDone()
              },
            })
          }
        >
          {submit.isPending ? t("Gönderiliyor…") : t("Onaya gönder")}
        </Button>
      </div>
    </div>
  )
}
