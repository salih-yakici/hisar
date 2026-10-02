import { StatusBadge } from "@/components/shared/status-badge"

export function KeyStatus({ status }: { status: string }) {
  return status === "active" ? (
    <StatusBadge tone="success">Etkin</StatusBadge>
  ) : (
    <StatusBadge tone="danger">Engelli</StatusBadge>
  )
}
