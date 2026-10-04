import { useQuery } from "@tanstack/react-query"

import { activityQueryOptions, statusQueryOptions } from "../api"

export const useServiceStatus = () => useQuery(statusQueryOptions)
export const useActivity = (enabled: boolean) => useQuery({ ...activityQueryOptions, enabled })
