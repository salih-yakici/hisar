import { zodResolver } from "@hookform/resolvers/zod"
import { LightbulbIcon, PencilIcon, SearchIcon, Trash2Icon } from "lucide-react"
import { type ReactNode, useId, useState } from "react"
import { Controller, useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { opsCentralLexiconInDomainValues, opsCentralLexiconOutDomainValues } from "@/lib/ops-api-types.gen"
import { useAddCentralTerm, useCentralLexicon, useDeleteCentralTerm, useUpdateCentralTerm } from "../hooks"
import { centralLexiconSchema, type CentralLexiconForm, toCentralBody } from "../schemas"
import type { CentralDomain, OpsCentralLexicon, OpsCentralLexiconInput } from "../types"
import { InlineError } from "@/components/shared/inline-error"
import { oneOf } from "@/lib/lookup"

const DOMAIN_LABELS = enumMap(opsCentralLexiconOutDomainValues)<string>({
  abbreviation: k("Kısaltma"),
  organization: k("Kurum"),
  finance: k("Finans"),
  law: k("Hukuk"),
  unit: k("Birim"),
  technology: k("Teknoloji"),
  word: k("Kelime"),
})

const TIPS = [
  k("Kurumlar bu listeyi görmez; kurumun aynı yazılıştaki kendi kaydı bunu ezer."),
  k("Okunuşu önce bir kurumun sözlüğünde dinleyerek dene, doğru çıkınca buraya ekle."),
  k(
    "Harf harf okunacak kısaltmayı büyük harf ve boşlukla yaz: EFT → E F T. Küçük harf (e fe te) ya da bitişik yazım (efete) kötü okunur."
  ),
  k("Model c harfini k okuyabilir; c sesi için dj yaz: rica → ridja."),
  k("Kök açıkken çekimli biçimler de düzelir: rica → ricası, ricanız."),
]

/** Operatör konsolu › Ses › Merkezi sözlük (ADR-088 ek): bütün kurumlarda geçerli okunuşlar (yalnızca seslendirme). */
export function CentralLexiconPanel() {
  const { t } = useTranslation()
  const lexicon = useCentralLexicon()
  const add = useAddCentralTerm()
  const [query, setQuery] = useState("")
  const [domain, setDomain] = useState<CentralDomain | "">("")
  if (lexicon.isPending) return <LoadingSkeleton rows={6} />
  if (lexicon.isError) return <ErrorState error={lexicon.error} onRetry={() => void lexicon.refetch()} />
  const q = query.trim().toLocaleLowerCase("tr")
  const rows = lexicon.data.filter(
    (e) =>
      (!domain || e.domain === domain) &&
      (!q || e.term.toLocaleLowerCase("tr").includes(q) || e.reading.toLocaleLowerCase("tr").includes(q))
  )
  return (
    <div className="flex flex-col gap-5">
      <section aria-labelledby="central-tips" className="rounded-md border bg-muted/40 p-4">
        <h2 id="central-tips" className="flex items-center gap-2 text-sm font-medium">
          <LightbulbIcon aria-hidden className="size-4 text-primary" />
          {t("İpuçları")}
        </h2>
        <ul className="mt-2 flex max-w-prose list-disc flex-col gap-1 pl-5 text-sm text-muted-foreground">
          {TIPS.map((tip) => (
            <li key={tip}>{t(tip)}</li>
          ))}
        </ul>
      </section>
      <section aria-label={t("Yeni kayıt")} className="rounded-xl border bg-card p-5 sm:p-6">
        <CentralTermForm
          submitLabel={add.isPending ? t("Ekleniyor…") : t("Ekle")}
          pending={add.isPending}
          error={add.error}
          onSubmit={(body, done) =>
            add.mutate(body, {
              onSuccess: (created) => {
                toast.success(t("{{term}} merkezi sözlüğe eklendi.", { term: created.term }))
                done()
              },
            })
          }
        />
      </section>
      <section aria-label={t("Kayıtlar")} className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-56 flex-1">
            <SearchIcon
              aria-hidden
              className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label={t("Yazılış ya da okunuş ara")}
              placeholder={t("Yazılış ya da okunuş ara…")}
              className="pl-8"
              autoComplete="off"
            />
          </div>
          <NativeSelect
            className="w-auto min-w-40"
            aria-label={t("Alan")}
            value={domain}
            onChange={(e) => {
              const next = e.target.value
              setDomain(oneOf(opsCentralLexiconInDomainValues, next) ? next : "")
            }}
          >
            <option value="">{t("Bütün alanlar")}</option>
            {opsCentralLexiconInDomainValues.map((d) => (
              <option key={d} value={d}>
                {t(DOMAIN_LABELS[d])}
              </option>
            ))}
          </NativeSelect>
          <span className="text-sm text-muted-foreground tabular-nums" aria-live="polite">
            {t("{{count}} kayıt", { count: rows.length })}
          </span>
        </div>
        {lexicon.data.length === 0 ? (
          <EmptyState description={t("Henüz kayıt yok. İlk okunuşu yukarıdan ekle; bütün kurumlarda geçerli olur.")} />
        ) : rows.length === 0 ? (
          <EmptyState description={t("Aramaya uyan kayıt yok. Aramayı ya da alanı değiştir.")} />
        ) : (
          <ul className="flex flex-col divide-y rounded-md border bg-card">
            {rows.map((e) => (
              <EntryRow key={e.id} entry={e} />
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function EntryRow({ entry: e }: { entry: OpsCentralLexicon }) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const update = useUpdateCentralTerm()
  const remove = useDeleteCentralTerm()
  if (editing)
    return (
      <li className="p-4">
        <CentralTermForm
          initial={{
            term: e.term,
            reading: e.reading,
            caseSensitive: e.case_sensitive,
            stem: e.stem,
            domain: e.domain,
          }}
          submitLabel={update.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          pending={update.isPending}
          error={update.error}
          onSubmit={(body) => update.mutate({ id: e.id, body }, { onSuccess: () => setEditing(false) })}
          onCancel={() => setEditing(false)}
        />
      </li>
    )
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="break-words">
          <span className="font-medium" translate="no">
            {e.term}
          </span>
          <span aria-hidden className="mx-2 text-muted-foreground">
            →
          </span>
          <span className="sr-only">{t("okunuşu")}</span>
          <span className="text-primary" translate="no">
            {e.reading}
          </span>
        </p>
        <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <Badge variant="secondary">{t(DOMAIN_LABELS[e.domain])}</Badge>
          {e.case_sensitive && <Badge variant="outline">{t("Harf duyarlı")}</Badge>}
          {e.stem && <Badge variant="outline">{t("Kök")}</Badge>}
        </p>
      </div>
      {confirming ? (
        <span className="flex items-center gap-2 text-sm">
          {t("Silinsin mi?")}
          <Button
            size="sm"
            variant="destructive"
            disabled={remove.isPending}
            onClick={() => remove.mutate(e.id, { onError: (err) => toast.error(errorMessage(err)) })}
          >
            {t("Sil")}
          </Button>
          <Button size="sm" variant="ghost" autoFocus onClick={() => setConfirming(false)}>
            {t("Vazgeç")}
          </Button>
        </span>
      ) : (
        <span className="flex items-center gap-1">
          <Button
            size="icon-sm"
            variant="ghost"
            aria-label={t("{{term}} kaydını düzenle", { term: e.term })}
            onClick={() => setEditing(true)}
          >
            <PencilIcon aria-hidden />
          </Button>
          <Button
            size="icon-sm"
            variant="ghost"
            aria-label={t("{{term}} kaydını sil", { term: e.term })}
            onClick={() => setConfirming(true)}
          >
            <Trash2Icon aria-hidden />
          </Button>
        </span>
      )}
    </li>
  )
}

const EMPTY: CentralLexiconForm = { term: "", reading: "", caseSensitive: true, stem: false, domain: "abbreviation" }

function CentralTermForm({
  initial,
  submitLabel,
  pending,
  error,
  onSubmit,
  onCancel,
}: {
  initial?: CentralLexiconForm
  submitLabel: string
  pending: boolean
  error: unknown
  /** Kayıt başarılı olunca `done` çağrılır; hata `error` ile formun altında. */
  onSubmit: (body: OpsCentralLexiconInput, done: () => void) => void
  onCancel?: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const form = useForm<CentralLexiconForm>({
    resolver: zodResolver(centralLexiconSchema),
    defaultValues: initial ?? EMPTY,
  })
  const { errors } = form.formState
  const submit = form.handleSubmit((v) => onSubmit(toCentralBody(v), () => !initial && form.reset(EMPTY)))
  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="flex flex-col gap-3">
      <div className="grid gap-3 sm:grid-cols-[1fr_1fr_12rem]">
        <FormField
          id={`${id}-term`}
          label={t("Yazılış")}
          error={errors.term?.message}
          help={t("Metinde geçtiği gibi, ör. EFT, rica")}
        >
          {(aria) => <Input id={`${id}-term`} autoComplete="off" {...aria} {...form.register("term")} />}
        </FormField>
        <FormField
          id={`${id}-reading`}
          label={t("Okunuş")}
          error={errors.reading?.message}
          help={t("Nasıl duyulmalı, ör. E F T, ridja")}
        >
          {(aria) => <Input id={`${id}-reading`} autoComplete="off" {...aria} {...form.register("reading")} />}
        </FormField>
        <FormField id={`${id}-domain`} label={t("Alan")}>
          {(aria) => (
            <NativeSelect id={`${id}-domain`} {...aria} {...form.register("domain")}>
              {opsCentralLexiconInDomainValues.map((d) => (
                <option key={d} value={d}>
                  {t(DOMAIN_LABELS[d])}
                </option>
              ))}
            </NativeSelect>
          )}
        </FormField>
      </div>
      <div className="flex flex-wrap gap-x-8 gap-y-3">
        <ToggleField
          label={t("Büyük / küçük harf")}
          hint={t("Açıksa yalnızca tam bu yazılış eşleşir")}
          control={
            <Controller
              control={form.control}
              name="caseSensitive"
              render={({ field }) => (
                <Switch aria-label={t("Büyük / küçük harf")} checked={field.value} onCheckedChange={field.onChange} />
              )}
            />
          }
        />
        <ToggleField
          label={t("Kök")}
          hint={t("Çekimli biçimleri de yakalar")}
          control={
            <Controller
              control={form.control}
              name="stem"
              render={({ field }) => (
                <Switch aria-label={t("Kök")} checked={field.value} onCheckedChange={field.onChange} />
              )}
            />
          }
        />
      </div>
      {!!error && <InlineError error={error} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={pending}>
          {submitLabel}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel}>
            {t("Vazgeç")}
          </Button>
        )}
      </div>
    </form>
  )
}

function ToggleField({ label, hint, control }: { label: string; hint: string; control: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm font-medium" aria-hidden>
        {label}
      </span>
      <div className="flex h-9 items-center gap-2">
        {control}
        <span className="text-xs text-muted-foreground">{hint}</span>
      </div>
    </div>
  )
}
