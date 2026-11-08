import { useMutation, useQuery } from "@tanstack/react-query"

import { consentQueryOptions, declineConsent, submitSample, verifyPhrase } from "../api"

/** Girişsiz rıza sayfası (S4a): sır başlıkta; geçersiz bağlantı yeniden denenmez. */
export const useConsentView = (token: string) => useQuery({ ...consentQueryOptions(token), enabled: token.length > 0 })
export const useVerifyPhrase = () => useMutation({ mutationFn: verifyPhrase })
export const useSubmitSample = () => useMutation({ mutationFn: submitSample })
export const useDeclineConsent = () => useMutation({ mutationFn: declineConsent })
