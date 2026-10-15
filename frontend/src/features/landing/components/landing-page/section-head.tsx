/** Bölüm başlığı (üst etiket, başlık, açıklama). */

export function SectionHead({
  eyebrow,
  id,
  title,
  body,
}: {
  eyebrow: string
  id: string
  title: string
  body?: string
}) {
  return (
    <div className="flex max-w-2xl flex-col gap-3">
      <span className="font-mono text-[11px] font-medium tracking-widest text-primary uppercase">{eyebrow}</span>
      <h2 id={id} className="text-2xl font-semibold text-balance sm:text-3xl">
        {title}
      </h2>
      {body && <p className="text-[15px] leading-relaxed text-muted-foreground">{body}</p>}
    </div>
  )
}
