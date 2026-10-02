import { createFileRoute } from "@tanstack/react-router"

import { Button } from "@/components/ui/button"

// 1.2.0 geçici: tema ve yazı tiplerini tarayıcıda doğrulamak için. 1.2.1'de kabukla değişir.
export const Route = createFileRoute("/")({
  component: () => (
    <main className="mx-auto flex max-w-2xl flex-col gap-6 p-6">
      <h1 className="text-2xl font-medium">Hisar</h1>
      <p className="text-muted-foreground">Gövde metni 14px Inter; ikincil metin, nötr ton.</p>
      <div className="flex flex-wrap items-center gap-3">
        <Button>Birincil</Button>
        <Button variant="outline">İkincil</Button>
        <Button variant="destructive">Sil</Button>
      </div>
      <code className="w-fit rounded-md bg-secondary px-2 py-1 text-[13px]">sk-...qH3w · strong · 7e1c…</code>
      <div className="rounded-lg border bg-card p-5">Kart: kenarlık, gölge yok, 8px köşe.</div>
    </main>
  ),
})
