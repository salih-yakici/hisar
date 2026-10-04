import { StatusBadge } from "@/components/shared/status-badge"

/** docs/07: "Doğrulanmış şablon" yalnızca değerlendirme setini geçmiş, değiştirilmemiş şablon kopyası. */
export function AssistantBadge({ verified }: { verified: boolean }) {
  return verified ? (
    <StatusBadge tone="success">Doğrulanmış şablon</StatusBadge>
  ) : (
    <StatusBadge tone="neutral">Özel asistan</StatusBadge>
  )
}

export function TemplateBadge({ verified }: { verified: boolean }) {
  return verified ? (
    <StatusBadge tone="success">Doğrulanmış</StatusBadge>
  ) : (
    <StatusBadge tone="neutral">Önizleme</StatusBadge>
  )
}
