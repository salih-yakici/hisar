import { useRef } from "react"
import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query"

import { collectionImpactQueryOptions } from "@/features/collections/api"
import { useCreateCollection, useDocuments } from "@/features/collections/hooks/use-collections"
import { useUploadQueue } from "@/features/collections/hooks/use-upload-queue"
import { generalAssistantCollectionsQueryOptions } from "@/features/tenant/api"
import { useUpdateGeneralAssistantCollections } from "@/features/tenant/hooks/use-tenant"
import { ApiError } from "@/lib/api-error"
import { collectionsListQueryOptions } from "@/lib/collections/api"
import type { Collection } from "@/lib/collections/types"
import type { QueryClient } from "@tanstack/react-query"

/** Kurulumda yüklenen belgelerin koleksiyonu; arayüz diline göre değişmez, ad doluysa sonuna sayı gelir. */
export const SETUP_COLLECTION = "Kurum belgeleri"
const NUMBERED = new RegExp(`^${SETUP_COLLECTION}( \\d+)?$`)

const setupDocumentKeys = { collection: ["setup", "collection"] as const }

/** Kurulumun kendi açtığı koleksiyon: herkese açık, dış API'ye kapalı, arşivde değil. */
const isSetupCollection = (c: Collection) =>
  NUMBERED.test(c.name) && !c.api_access && c.allowed_groups.length === 0 && !c.archived_at

/** Yeniden kullanılabilecek koleksiyon: kurulumun açtığı, genel sohbete bağlı ve başka asistana bağlı olmayan (K1). */
async function findCollection(queryClient: QueryClient): Promise<string | null> {
  const fresh = { staleTime: 0 }
  const [linked, all] = await Promise.all([
    queryClient.fetchQuery({ ...generalAssistantCollectionsQueryOptions, ...fresh }),
    queryClient.fetchQuery({ ...collectionsListQueryOptions, ...fresh }),
  ])
  for (const c of all.filter((x) => isSetupCollection(x) && linked.collection_ids.includes(x.id))) {
    const { assistants } = await queryClient.fetchQuery(collectionImpactQueryOptions(c.id))
    if (assistants.length === 0) return c.id
  }
  return null
}

/** Ad bu sırada alındıysa önce ona bakılır (öteki yöneticinin kurulumu açmış olabilir); uymuyorsa ya da ad doluysa
 * (listede görünmeyen koleksiyon dahil) sıradaki sayı denenir. */
async function createNamed(
  create: (name: string) => Promise<Collection>,
  find: () => Promise<string | null>,
  taken: Collection[]
): Promise<string> {
  const names = new Set(taken.map((c) => c.name))
  for (let n = 1; ; n++) {
    const name = n === 1 ? SETUP_COLLECTION : `${SETUP_COLLECTION} ${n}`
    if (names.has(name)) continue
    try {
      return (await create(name)).id
    } catch (error) {
      if (!(error instanceof ApiError && error.code === "collection_name_taken")) throw error
      const existing = await find()
      if (existing) return existing
    }
  }
}

/**
 * Belgeler adımı (IKK): ilk dosyada koleksiyon bulunur ya da açılır ve genel sohbete hemen bağlanır; dosyalar koleksiyon
 * ekranındaki sırayla yüklenir. Yüklenenler sunucudan okunur: yarıda bırakıp dönünce de görünür.
 */
export function useSetupDocuments() {
  const queryClient = useQueryClient()
  const found = useQuery(
    queryOptions({ queryKey: setupDocumentKeys.collection, queryFn: () => findCollection(queryClient), staleTime: 0 })
  )
  const create = useCreateCollection()
  const link = useUpdateGeneralAssistantCollections()
  const opening = useRef<Promise<string> | null>(null)
  /** Açıldı ama bağlanamadı: yeniden denemede ikinci koleksiyon açılmaz */
  const unlinked = useRef<string | null>(null)
  const running = useRef(new Set<Promise<number>>())

  async function open(): Promise<string> {
    const existing = unlinked.current ? null : await findCollection(queryClient)
    if (existing) return existing
    unlinked.current ??= await createNamed(
      (name) => create.mutateAsync({ name, api_access: false }),
      () => findCollection(queryClient),
      await queryClient.ensureQueryData(collectionsListQueryOptions)
    )
    const { collection_ids } = await queryClient.fetchQuery({
      ...generalAssistantCollectionsQueryOptions,
      staleTime: 0,
    })
    if (!collection_ids.includes(unlinked.current)) await link.mutateAsync([...collection_ids, unlinked.current])
    return unlinked.current
  }
  const collection = () => {
    opening.current ??= open().then(
      (id) => {
        queryClient.setQueryData(setupDocumentKeys.collection, id)
        return id
      },
      (error: unknown) => {
        opening.current = null
        throw error
      }
    )
    return opening.current
  }

  const queue = useUploadQueue(collection)
  const id = found.data ?? ""
  const documents = useDocuments(id, id !== "").data ?? []
  const names = useQuery(collectionsListQueryOptions).data

  function add(files: File[]) {
    const batch = queue.start(files)
    running.current.add(batch)
    void batch.finally(() => running.current.delete(batch))
  }
  return {
    documents,
    /** Süren ve yüklenemeyen dosyalar; yüklenen, belge listesine geçer */
    uploads: queue.items.filter((i) => i.state !== "done" && i.state !== "unchanged"),
    busy: queue.busy,
    collectionName: names?.find((c) => c.id === id)?.name ?? SETUP_COLLECTION,
    add,
    /** Süren yüklemeler bitince; yüklenemeyen dosya sayısı */
    settled: async () => (await Promise.all(running.current)).reduce((a, b) => a + b, 0),
  }
}
