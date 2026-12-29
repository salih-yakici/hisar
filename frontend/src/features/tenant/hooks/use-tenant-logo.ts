import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"

import { errorMessage } from "@/lib/errors"
import { formatBytes } from "@/lib/format"
import { useTenantLimits, useTenantLogoUrl } from "@/lib/tenant-limits/hooks"
import { removeTenantLogo, tenantQueryOptions, uploadTenantLogo } from "../api"

const LOGO_TYPES = ["image/png", "image/jpeg", "image/webp"]
export const LOGO_ACCEPT = LOGO_TYPES.join(",")

/** Kurum logosu (IKK): seçilince hemen yüklenir. İlk kurulum ve Ayarlar › Kurum aynı davranışı kullanır; tür ve boyut
 * önce burada denetlenir (hızlı geri bildirim), asıl denetim sunucuda. */
export function useTenantLogo() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const url = useTenantLogoUrl()
  const max = useTenantLimits().tenant_logo_max_bytes
  const [error, setError] = useState<string | null>(null)
  const saved = (logo: string | null) => {
    queryClient.setQueryData(tenantQueryOptions.queryKey, (tenant) => tenant && { ...tenant, logo })
    void queryClient.invalidateQueries({ queryKey: tenantQueryOptions.queryKey })
  }
  const onError = (e: unknown) => setError(errorMessage(e))
  const uploading = useMutation({ mutationFn: uploadTenantLogo, onSuccess: ({ logo }) => saved(logo), onError })
  const removing = useMutation({ mutationFn: removeTenantLogo, onSuccess: () => saved(null), onError })

  const upload = (file: File | undefined, onSuccess?: () => void) => {
    if (!file) return
    if (!LOGO_TYPES.includes(file.type)) return setError(t("Logo PNG, JPEG ya da WebP olmalı."))
    if (file.size > max) return setError(t("Logo {{max}} sınırını aşıyor.", { max: formatBytes(max) }))
    setError(null)
    uploading.mutate({ file }, { onSuccess })
  }
  const remove = (onSuccess?: () => void) => {
    setError(null)
    removing.mutate(undefined, { onSuccess })
  }
  return {
    url,
    max,
    error,
    uploading: uploading.isPending,
    pending: uploading.isPending || removing.isPending,
    upload,
    remove,
  }
}
