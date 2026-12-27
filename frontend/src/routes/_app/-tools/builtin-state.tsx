/** Yerleşik aracın durum rozeti. */
import { useTranslation } from "react-i18next"

import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import { k } from "@/lib/i18n"
import type { BuiltinAvailability } from "./builtin-tools"

const STATES: Record<BuiltinAvailability, { label: string; tone: StatusTone }> = {
  on: { label: k("Kullanıma açık"), tone: "success" },
  tenant_off: { label: k("Kurumda kapalı"), tone: "warning" },
  not_installed: { label: k("Kurulumda kapalı"), tone: "neutral" },
}

export function BuiltinState({ state }: { state: BuiltinAvailability | null }) {
  const { t } = useTranslation()
  return state && <StatusBadge tone={STATES[state].tone}>{t(STATES[state].label)}</StatusBadge>
}
