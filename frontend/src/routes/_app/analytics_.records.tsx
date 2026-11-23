import { createFileRoute } from "@tanstack/react-router"
import { RecordsPage, searchSchema } from "./-analytics/records-page"

export const Route = createFileRoute("/_app/analytics_/records")({
  validateSearch: searchSchema,
  component: RecordsPage,
})
