"""CSV / XLSX → özetli, grafikli Excel raporu (Hisar excel-report skill'i, sandbox'ta çalışır; ağ yok).

Kullanım:
  python report.py input.csv --columns
  python report.py input.xlsx output/report.xlsx [--group SÜTUN] [--values S1,S2] [--operation sum|mean|count]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

AGGREGATIONS = {"sum": "sum", "mean": "mean", "count": "count"}


def read_table(path: Path) -> pd.DataFrame:
    if not path.is_file():
        sys.exit(f"Dosya yok: {path}")
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        return pd.read_excel(path)
    for sep in (",", ";", "\t"):
        df = pd.read_csv(path, sep=sep, encoding="utf-8-sig")
        if df.shape[1] > 1:
            return df
    return df


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("input_path")
    p.add_argument("output_path", nargs="?")
    p.add_argument("--columns", action="store_true")
    p.add_argument("--group")
    p.add_argument("--values")
    p.add_argument("--operation", choices=list(AGGREGATIONS), default="sum")
    a = p.parse_args()
    df = read_table(Path(a.input_path))
    if a.columns_only or not a.output_path:
        print(f"{len(df)} satır, {df.shape[1]} sütun")
        for col in df.columns:
            print(f"- {col}: {df[col].dtype} (örnek: {df[col].dropna().head(3).tolist()})")
        return
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    text = [c for c in df.columns if c not in numeric]
    group = a.group or (text[0] if text else None)
    value_columns = [c.strip() for c in a.values.split(",")] if a.values else numeric
    missing = [c for c in [group, *value_columns] if c and c not in df.columns]
    if missing:
        sys.exit(f"Sütun yok: {', '.join(missing)}. Var olanlar: {', '.join(map(str, df.columns))}")
    non_numeric = [c for c in value_columns if c not in numeric]
    if non_numeric:
        print(f"Not: sayısal olmayan sütunlar özete alınmadı: {', '.join(map(str, non_numeric))}")
    value_columns = [c for c in value_columns if c in numeric and c != group]
    if not value_columns:
        sys.exit("Sayısal sütun yok; --values ile sayısal bir sütun belirt")
    summary = (df.groupby(group)[value_columns].agg(AGGREGATIONS[a.operation]).sort_values(value_columns[0], ascending=False)
            if group else df[value_columns].agg(AGGREGATIONS[a.operation]).to_frame().T)
    out = Path(a.output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="xlsxwriter") as xw:
        summary.to_excel(xw, sheet_name="Özet")
        df.to_excel(xw, sheet_name="Veri", index=False)
        wb, ws = xw.book, xw.sheets["Özet"]
        header_format = wb.add_format({"bold": True, "bg_color": "#DCE6F1", "border": 1})
        number_format = wb.add_format({"num_format": "#,##0.00"})
        ws.set_column(0, 0, 24, header_format)
        ws.set_column(1, len(value_columns), 16, number_format)
        if group and len(summary) > 1:
            chart = wb.add_chart({"type": "column"})
            for i, col in enumerate(value_columns[:3], start=1):
                chart.add_series({"name": ["Özet", 0, i], "categories": ["Özet", 1, 0, len(summary), 0],
                                  "values": ["Özet", 1, i, len(summary), i]})
            chart.set_title({"name": f"{group} bazında {a.operation}"})
            ws.insert_chart(1, len(value_columns) + 2, chart, {"x_scale": 1.4, "y_scale": 1.2})
    print(f"Rapor yazıldı: {out}")
    print(summary.head(20).to_string())


if __name__ == "__main__":
    main()
