import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  applicationsQueryOptions,
  approveSso,
  rejectSso,
  removeSso,
  ssoQueueQueryOptions,
  tenantSsoQueryOptions,
  assistantHealthQueryOptions,
  resetTenantLimit,
  setTenantLimit,
  tenantLimitsQueryOptions,
  tenantAssistantHealthQueryOptions,
  approveApplication,
  mcpQueryOptions,
  opsLogout,
  opsMeQueryOptions,
  publishTemplate,
  saveTemplateDraft,
  setTemplateAudience,
  templateQueryOptions,
  templatesQueryOptions,
  withdrawTemplate,
  priceHistoryQueryOptions,
  pricesQueryOptions,
  modelsQueryOptions,
  guardModelQueryOptions,
  setGuardModel,
  reactivateTenant,
  rejectApplication,
  reviewMcp,
  setBilling,
  setPrice,
  suspendTenant,
  tenantQueryOptions,
  tenantsQueryOptions,
  toolsQueryOptions,
  capacityQueryOptions,
  addCentralTerm,
  centralLexiconQueryOptions,
  deleteCentralTerm,
  updateCentralTerm,
  updateWaitPhrase,
  waitPhrasesQueryOptions,
} from "./api"
import type { TenantStatus } from "./types"
import { opsKeys } from "./api"

export const useOpsMe = () => useQuery(opsMeQueryOptions)
/** Konsol rolü (SK): katalog editörü yalnızca Şablonlar'ı görür; yetki backend'de. */
export const OPERATOR_ROLE = "platform-operator"
export const useIsPlatformOperator = () => (useOpsMe().data?.roles ?? []).includes(OPERATOR_ROLE)
export const useTemplates = () => useQuery(templatesQueryOptions)
export const useTemplate = (slug: string) => useQuery(templateQueryOptions(slug))
export const useApplications = () => useQuery(applicationsQueryOptions)
export const useTenants = (status?: TenantStatus) => useQuery(tenantsQueryOptions(status))
export const useTenant = (slug: string) => useQuery(tenantQueryOptions(slug))
export const useMcpPending = () => useQuery(mcpQueryOptions)
export const useOpsTools = () => useQuery(toolsQueryOptions)
export const useCapacity = () => useQuery(capacityQueryOptions)
export const usePrices = () => useQuery(pricesQueryOptions)
export const useOpsModels = () => useQuery(modelsQueryOptions)
export const useGuardModel = () => useQuery(guardModelQueryOptions)
export const useAssistantHealthOverview = (days: number) => useQuery(assistantHealthQueryOptions(days))
export const useTenantLimits = (slug: string) => useQuery(tenantLimitsQueryOptions(slug))
export const useTenantAssistantHealth = (slug: string, days: number) =>
  useQuery(tenantAssistantHealthQueryOptions(slug, days))
export const useSsoQueue = () => useQuery(ssoQueueQueryOptions)
export const useTenantSso = (slug: string, enabled = true) => useQuery({ ...tenantSsoQueryOptions(slug), enabled })
export const usePriceHistory = (model: string, enabled: boolean) =>
  useQuery({ ...priceHistoryQueryOptions(model), enabled })

/** Çıkış: portal oturumu silinir, Keycloak oturumu da kapanır (id_token_hint ile dönen adrese gidilir). */
export const useOpsLogout = () =>
  useMutation({ mutationFn: opsLogout, onSuccess: ({ logout_url }) => window.location.assign(logout_url) })

/** Her operatör işleminden sonra konsolun tüm listeleri tazelenir (başvuru ↔ kurum geçişi). */
function useOpsMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: fn, onSettled: () => queryClient.invalidateQueries({ queryKey: opsKeys.all }) })
}

export const useApprove = () => useOpsMutation(approveApplication)
export const useReject = () => useOpsMutation(rejectApplication)
export const useSuspend = () => useOpsMutation(suspendTenant)
export const useReactivate = () => useOpsMutation(reactivateTenant)
export const useReviewMcp = () => useOpsMutation(reviewMcp)
export const useUpdateBilling = () => useOpsMutation(setBilling)
export const useUpdatePrice = () => useOpsMutation(setPrice)
/** Koruma modeli: yanıt önbelleğe yazılır; yalnızca bu kart tazelenir (hata alanda kalsın, konsol yeniden yüklenmesin). */
export function useSetGuardModel() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setGuardModel,
    onSuccess: (data) => queryClient.setQueryData(opsKeys.guardModel, data),
  })
}
export const useUpdateTenantLimit = () => useOpsMutation(setTenantLimit)
export const useResetTenantLimit = () => useOpsMutation(resetTenantLimit)
export const useApproveSso = () => useOpsMutation(approveSso)
export const useRejectSso = () => useOpsMutation(rejectSso)
export const useRemoveSso = () => useOpsMutation(removeSso)
export const useUpdateTemplateDraft = () => useOpsMutation(saveTemplateDraft)
export const usePublishTemplate = () => useOpsMutation(publishTemplate)
export const useUpdateTemplateAudience = () => useOpsMutation(setTemplateAudience)
export const useWithdrawTemplate = () => useOpsMutation(withdrawTemplate)

export const useCentralLexicon = () => useQuery(centralLexiconQueryOptions)
export const useAddCentralTerm = () => useOpsMutation(addCentralTerm)
export const useUpdateCentralTerm = () => useOpsMutation(updateCentralTerm)
export const useDeleteCentralTerm = () => useOpsMutation(deleteCentralTerm)
export const useWaitPhrases = () => useQuery(waitPhrasesQueryOptions)
export const useUpdateWaitPhrase = () => useOpsMutation(updateWaitPhrase)
