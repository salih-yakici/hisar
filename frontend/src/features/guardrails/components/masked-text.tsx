/** Maskeleme etiketlerini ([TCKN_REDACTED], [KEYWORD_REDACTED]) vurgular. */
export function MaskedText({ text }: { text: string }) {
  const parts = text.split(/(\[[A-Z0-9_]{2,24}_REDACTED\])/)
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded-sm bg-warning/15 px-1 font-mono text-xs text-warning">
            {p}
          </mark>
        ) : (
          p
        )
      )}
    </>
  )
}
