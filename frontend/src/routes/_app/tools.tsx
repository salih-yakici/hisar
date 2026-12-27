import { createFileRoute } from "@tanstack/react-router"
import { ToolsPage, searchSchema } from "./-tools/tools-page"

export const Route = createFileRoute("/_app/tools")({
  validateSearch: searchSchema,
  component: ToolsPage,
})
