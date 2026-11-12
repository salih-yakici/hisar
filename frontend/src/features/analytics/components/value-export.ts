/** Değer raporunun dışa aktarımı (KK-C): CSV (Excel Türkçe yereli: ; ayraç, UTF-8 BOM) ve yazdır / PDF — yeni
 * bağımlılık yok; tarayıcının kendi yazdırma penceresi (PDF olarak kaydet). Metinler DOM'a `textContent` ile girer. */
import type { TFunction } from "i18next"

import { numberFormat } from "@/lib/format"
import type { ValueReport } from "../types"

const num = (v: number) => numberFormat({ maximumFractionDigits: 1 }).format(v)

export function valueCsv(v: ValueReport): string {
  const head = ["asistan", "is", "yazma", "vazgecilen", "gorev_kosusu", "kisi", "begeni", "begenmeme", "dk_is", "saat"]
  const rows = v.assistants.map((a) => [
    a.name.replaceAll(";", ","),
    a.done,
    a.writes,
    a.rejected,
    a.task_runs,
    a.people,
    a.liked,
    a.disliked,
    a.minutes,
    String(a.hours).replace(".", ","),
  ])
  return "﻿" + [head, ...rows].map((r) => r.join(";")).join("\r\n") + "\r\n"
}

export function printValue(v: ValueReport, t: TFunction) {
  const w = window.open("", "_blank", "noopener=no,width=900,height=1100")
  if (!w) return
  const d = w.document
  d.title = t("Fabreon değer raporu {{start}} – {{end}}", { start: v.start, end: v.end })
  const style = d.createElement("style")
  style.textContent =
    "body{font:14px/1.5 system-ui,sans-serif;color:#111;margin:32px}h1{font-size:20px;margin:0 0 4px}" +
    "p{margin:0 0 16px;color:#555}.kpi{display:flex;gap:24px;margin:16px 0 24px}.kpi div{border:1px solid #ddd;" +
    "border-radius:8px;padding:12px 16px}.kpi b{display:block;font-size:20px}table{border-collapse:collapse;width:100%}" +
    "th,td{border-bottom:1px solid #eee;padding:6px 8px;text-align:right}th:first-child,td:first-child{text-align:left}"
  d.head.append(style)
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text?: string) => {
    const node = d.createElement(tag)
    if (text !== undefined) node.textContent = text
    return node
  }
  d.body.append(
    el("h1", t("Asistanların kazandırdığı")),
    el("p", t("{{start}} – {{end}} · Süre tahminidir: tamamlanan iş × bir işin kazandırdığı dakika.", v))
  )
  const kpi = el("div")
  kpi.className = "kpi"
  for (const [label, value] of [
    [t("Tahmini kazanılan süre"), t("{{hours}} saat", { hours: num(v.totals.hours) })],
    [t("Tamamlanan iş"), num(v.totals.done)],
    [t("Sistemlere yazılan işlem"), num(v.totals.writes + v.totals.auto_writes)],
    [t("Görev koşusu"), num(v.totals.task_runs)],
  ]) {
    const box = el("div", label)
    box.append(el("b", value))
    kpi.append(box)
  }
  d.body.append(kpi)
  const table = el("table")
  const head = el("tr")
  for (const h of [t("Asistan"), t("İş"), t("Yazma"), t("Kişi"), t("dk / iş"), t("Saat")]) head.append(el("th", h))
  table.append(head)
  for (const a of v.assistants) {
    const tr = el("tr")
    for (const c of [a.name, num(a.done), num(a.writes), num(a.people), num(a.minutes), num(a.hours)])
      tr.append(el("td", c))
    table.append(tr)
  }
  d.body.append(table)
  w.focus()
  w.print()
}
