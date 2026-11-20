import { useQuery } from "@tanstack/react-query"

import { groupChoicesQueryOptions } from "./api"

/** Kurumun grup yolları (sıralı); liste okunamazsa (yetki yok) boş, seçici serbest yazıma düşer. */
export function useGroupChoices(enabled = true) {
  const query = useQuery({ ...groupChoicesQueryOptions, enabled })
  return { names: (query.data ?? []).map((g) => g.name).sort(), isPending: query.isPending && enabled }
}
