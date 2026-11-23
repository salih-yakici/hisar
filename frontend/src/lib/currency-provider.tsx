import { createContext, useContext, type ReactNode } from "react"

import { formatSpend } from "@/lib/format"

/** Platform para birimi (models.toml [pricing].currency, ADR-030): /auth/me ya da /ops/me ile gelir, düzen sağlar. */
const CurrencyContext = createContext("TRY")

export function CurrencyProvider({ currency, children }: { currency: string | undefined; children: ReactNode }) {
  return <CurrencyContext.Provider value={currency ?? "TRY"}>{children}</CurrencyContext.Provider>
}

export const useCurrency = () => useContext(CurrencyContext)

/** Harcama/bütçe biçimi seçili para biriminde: `const formatSpend = useFormatSpend()`. */
export function useFormatSpend() {
  const currency = useContext(CurrencyContext)
  return (v: number | null | undefined) => formatSpend(v, currency)
}
