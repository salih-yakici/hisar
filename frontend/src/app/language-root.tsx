import { Fragment, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

/**
 * Dil değişince ağaç yeniden kurulur: yalnızca `t` kullananlar değil, biçimlendirilmiş tarih/sayı gösteren
 * her bileşen de yeni dile geçer. Sorgu önbelleği ağacın dışında olduğundan veri yeniden çekilmez.
 */
export function LanguageRoot({ children }: { children: ReactNode }) {
  const { i18n } = useTranslation()
  return <Fragment key={i18n.language}>{children}</Fragment>
}
