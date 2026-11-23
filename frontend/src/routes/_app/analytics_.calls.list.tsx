import { createFileRoute } from "@tanstack/react-router"
import { CallsListPage, searchSchema } from "./-analytics/calls-list-page"

export const Route = createFileRoute("/_app/analytics_/calls/list")({
  validateSearch: searchSchema,
  component: CallsListPage,
})
