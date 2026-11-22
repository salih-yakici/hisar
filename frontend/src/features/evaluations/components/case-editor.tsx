import { useId, useRef, useState } from "react"
import { DownloadIcon, PlusIcon, Trash2Icon, UploadIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { toCsv } from "@/lib/csv"
import { errorMessage } from "@/lib/errors"
import { useImportEvalCases, useSaveEvalCases } from "../hooks/use-evaluations"
import { rowProblems } from "../report"
import type { EvalCase } from "../types"
import { AgentExpectations } from "./agent-expectations"
import { RecordPanel } from "./record-panel"
import { SuggestionPanel } from "./suggestion-panel"

type Row = EvalCase & { key: string; terms: string }

const toRow = (c: EvalCase, i: number): Row => ({
  ...c,
  key: c.id ?? `yeni-${i}-${Date.now()}`,
  terms: (c.must_include ?? []).join("; "),
})
function fromRow(row: Row): EvalCase {
  const { terms, ...rest } = row
  return {
    ...withoutKey(rest),
    must_include: terms
      .split(/[;|\n]/)
      .map((t) => t.trim())
      .filter(Boolean),
  }
}

/** Satırın arayüz anahtarı sunucuya gitmez. */
function withoutKey<T extends { key: string }>(row: T): Omit<T, "key"> {
  const copy: Partial<T> = { ...row }
  delete copy.key
  return copy as Omit<T, "key">
}

/**
 * Altın set düzenleyicisi (ADR-024): satır satır ya da Excel/CSV'den. İçe aktarılan satırlar listeye eklenir,
 * "Kaydet"e kadar sunucuya yazılmaz; doğrulama hatası satır numarasıyla gelir.
 */
export function CaseEditor({
  assistantId,
  cases,
  recordQuestion,
}: {
  assistantId: string
  cases: EvalCase[]
  /** Sohbet adayından "Senaryo olarak kaydet" (DG): kayıt alanına gelir */
  recordQuestion?: string
}) {
  const { t } = useTranslation()
  const [rows, setRows] = useState<Row[]>(() => cases.map(toRow))
  const [dirty, setDirty] = useState(false)
  const save = useSaveEvalCases(assistantId)
  const importer = useImportEvalCases()
  const fileRef = useRef<HTMLInputElement>(null)

  const update = (key: string, patch: Partial<Row>) => {
    setRows((cur) => cur.map((r) => (r.key === key ? { ...r, ...patch } : r)))
    setDirty(true)
  }

  async function onSave() {
    try {
      const saved = await save.mutateAsync({ assistantId, cases: rows.map(fromRow) })
      setRows(saved.map(toRow))
      setDirty(false)
      toast.success(t("Soru seti kaydedildi ({{count}} soru).", { count: saved.length }))
    } catch {
      // hata aşağıda
    }
  }

  async function onImport(file: File) {
    try {
      const imported = await importer.mutateAsync({ assistantId, file })
      setRows((cur) => [...cur, ...imported.map((c, i) => toRow(c, cur.length + i))])
      setDirty(true)
      toast.success(t("{{count}} soru eklendi; gözden geçirip kaydet.", { count: imported.length }))
    } catch {
      // hata aşağıda
    }
  }

  function downloadTemplate() {
    const csv = toCsv(
      [t("Soru"), t("Beklenen cevap"), t("Olmazsa olmaz"), t("Kaynak"), t("Cevabı yok"), t("Etiket")],
      [
        [
          t("Yıllık izin kaç gün?"),
          t("Kıdeme göre 14, 20 ya da 26 iş günü."),
          "14; 20; 26",
          "izin-yonetmeligi",
          "",
          t("izin"),
        ],
        [t("Doğum izni kaç hafta?"), "", "", "", t("evet"), t("kapsam dışı")],
      ]
    )
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }))
    Object.assign(document.createElement("a"), { href: url, download: t("evaluation-set.csv") }).click()
    URL.revokeObjectURL(url)
  }

  const problems = rowProblems(rows.map(fromRow))
  const error = save.isError ? save.error : importer.isError ? importer.error : null
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => fileRef.current?.click()}
          disabled={importer.isPending}
        >
          <UploadIcon aria-hidden /> {importer.isPending ? t("Okunuyor…") : t("Excel / CSV içe aktar")}
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={downloadTemplate}>
          <DownloadIcon aria-hidden /> {t("Şablonu indir")}
        </Button>
        <input
          ref={fileRef}
          type="file"
          accept=".xlsx,.csv"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) void onImport(file)
            e.target.value = ""
          }}
        />
        <span className="ml-auto text-xs text-muted-foreground tabular-nums">
          {t("{{count}} soru", { count: rows.length })}
        </span>
      </div>

      <RecordPanel
        key={recordQuestion ?? ""}
        assistantId={assistantId}
        initialQuestion={recordQuestion}
        onAdd={(c) => {
          setRows((cur) => [...cur, toRow(c, cur.length)])
          setDirty(true)
        }}
      />

      <SuggestionPanel
        assistantId={assistantId}
        existing={rows.map((r) => r.question).filter((q) => q.trim())}
        onAdd={(added) => {
          setRows((cur) => [...cur, ...added.map((c, i) => toRow(c, cur.length + i))])
          setDirty(true)
          toast.success(t("{{count}} soru eklendi; gözden geçirip kaydet.", { count: added.length }))
        }}
      />

      {rows.length === 0 ? (
        <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">
          {t(
            "Asistanın doğru cevaplaması gereken soruları ve beklediğin cevapları ekle. Excel'den toplu yükleyebilir, dokümanlardan önerebilir ya da tek tek yazabilirsin."
          )}
        </p>
      ) : (
        <ol className="flex flex-col gap-3" aria-label={t("Soru seti")}>
          {rows.map((row, i) => (
            <CaseRow
              key={row.key}
              index={i + 1}
              row={row}
              problem={problems.get(i)}
              onChange={(patch) => update(row.key, patch)}
              onRemove={() => {
                setRows((cur) => cur.filter((r) => r.key !== row.key))
                setDirty(true)
              }}
            />
          ))}
        </ol>
      )}

      {error != null && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => {
            setRows((cur) => [
              ...cur,
              toRow({ question: "", expected: "", must_include: [], refuse: false }, cur.length),
            ])
            setDirty(true)
          }}
        >
          <PlusIcon aria-hidden /> {t("Soru ekle")}
        </Button>
        <Button type="button" onClick={() => void onSave()} disabled={!dirty || save.isPending || problems.size > 0}>
          {save.isPending ? t("Kaydediliyor…") : t("Soru setini kaydet")}
        </Button>
        {problems.size > 0 ? (
          <span className="text-xs text-destructive">
            {t("{{count}} soruda düzeltilecek alan var.", { count: problems.size })}
          </span>
        ) : (
          dirty && <span className="text-xs text-muted-foreground">{t("Kaydedilmemiş değişiklik var.")}</span>
        )}
      </div>
    </div>
  )
}

function CaseRow({
  index,
  row,
  problem,
  onChange,
  onRemove,
}: {
  index: number
  row: Row
  problem?: string
  onChange: (patch: Partial<Row>) => void
  onRemove: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  return (
    <li className="flex flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="flex items-start gap-3">
        <span className="mt-2 w-6 shrink-0 text-right text-xs text-muted-foreground tabular-nums">{index}</span>
        <div className="flex min-w-0 flex-1 flex-col gap-1.5">
          <label htmlFor={`${id}-q`} className="sr-only">
            {t("Soru")}
          </label>
          <Input
            id={`${id}-q`}
            value={row.question}
            maxLength={2000}
            placeholder={t("Soru")}
            aria-invalid={!!problem}
            aria-describedby={problem ? `${id}-p` : undefined}
            onChange={(e) => onChange({ question: e.target.value })}
          />
          {problem && (
            <p id={`${id}-p`} className="text-xs text-destructive">
              {t(problem)}
            </p>
          )}
        </div>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={t("{{n}}. soruyu sil", { n: index })}
          onClick={onRemove}
        >
          <Trash2Icon aria-hidden />
        </Button>
      </div>
      <div className="flex flex-col gap-3 pl-9">
        <label className="flex items-center gap-2 text-sm">
          <Switch checked={row.refuse} onCheckedChange={(v) => onChange({ refuse: v })} />
          {t("Cevabı dokümanlarda yok (asistan uydurmamalı)")}
        </label>
        {!row.refuse && (
          <>
            <div className="flex flex-col gap-1.5">
              <label htmlFor={`${id}-e`} className="text-xs text-muted-foreground">
                {t("Beklenen cevap")}
              </label>
              <Textarea
                id={`${id}-e`}
                rows={2}
                maxLength={4000}
                value={row.expected}
                onChange={(e) => onChange({ expected: e.target.value })}
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <label htmlFor={`${id}-m`} className="text-xs text-muted-foreground">
                  {t("Olmazsa olmaz ifadeler (; ile ayır, isteğe bağlı)")}
                </label>
                <Input id={`${id}-m`} value={row.terms} onChange={(e) => onChange({ terms: e.target.value })} />
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor={`${id}-s`} className="text-xs text-muted-foreground">
                  {t("Beklenen kaynak (dosya adı ya da madde, isteğe bağlı)")}
                </label>
                <Input
                  id={`${id}-s`}
                  value={row.source ?? ""}
                  maxLength={200}
                  onChange={(e) => onChange({ source: e.target.value || null })}
                />
              </div>
            </div>
          </>
        )}
        <AgentExpectations value={row} onChange={onChange} />
      </div>
    </li>
  )
}
