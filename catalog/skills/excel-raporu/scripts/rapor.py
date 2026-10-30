"""CSV / XLSX → özetli, grafikli Excel raporu (Hisar excel-raporu skill'i, sandbox'ta çalışır; ağ yok).

Kullanım:
  python rapor.py girdi.csv --sutunlar
  python rapor.py girdi.xlsx output/rapor.xlsx [--grup SÜTUN] [--deger S1,S2] [--islem toplam|ortalama|adet]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ISLEM = {"toplam": "sum", "ortalama": "mean", "adet": "count"}


def oku(path: Path) -> pd.DataFrame:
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
    p.add_argument("girdi")
    p.add_argument("cikti", nargs="?")
    p.add_argument("--sutunlar", action="store_true")
    p.add_argument("--grup")
    p.add_argument("--deger")
    p.add_argument("--islem", choices=list(ISLEM), default="toplam")
    a = p.parse_args()
    df = oku(Path(a.girdi))
    if a.sutunlar or not a.cikti:
        print(f"{len(df)} satır, {df.shape[1]} sütun")
        for col in df.columns:
            print(f"- {col}: {df[col].dtype} (örnek: {df[col].dropna().head(3).tolist()})")
        return
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    text = [c for c in df.columns if c not in numeric]
    grup = a.grup or (text[0] if text else None)
    degerler = [c.strip() for c in a.deger.split(",")] if a.deger else numeric
    eksik = [c for c in [grup, *degerler] if c and c not in df.columns]
    if eksik:
        sys.exit(f"Sütun yok: {', '.join(eksik)}. Var olanlar: {', '.join(map(str, df.columns))}")
    metin = [c for c in degerler if c not in numeric]
    if metin:
        print(f"Not: sayısal olmayan sütunlar özete alınmadı: {', '.join(map(str, metin))}")
    degerler = [c for c in degerler if c in numeric and c != grup]
    if not degerler:
        sys.exit("Sayısal sütun yok; --deger ile sayısal bir sütun belirt")
    ozet = (df.groupby(grup)[degerler].agg(ISLEM[a.islem]).sort_values(degerler[0], ascending=False)
            if grup else df[degerler].agg(ISLEM[a.islem]).to_frame().T)
    out = Path(a.cikti)
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="xlsxwriter") as xw:
        ozet.to_excel(xw, sheet_name="Özet")
        df.to_excel(xw, sheet_name="Veri", index=False)
        wb, ws = xw.book, xw.sheets["Özet"]
        baslik = wb.add_format({"bold": True, "bg_color": "#DCE6F1", "border": 1})
        sayi = wb.add_format({"num_format": "#,##0.00"})
        ws.set_column(0, 0, 24, baslik)
        ws.set_column(1, len(degerler), 16, sayi)
        if grup and len(ozet) > 1:
            chart = wb.add_chart({"type": "column"})
            for i, col in enumerate(degerler[:3], start=1):
                chart.add_series({"name": ["Özet", 0, i], "categories": ["Özet", 1, 0, len(ozet), 0],
                                  "values": ["Özet", 1, i, len(ozet), i]})
            chart.set_title({"name": f"{grup} bazında {a.islem}"})
            ws.insert_chart(1, len(degerler) + 2, chart, {"x_scale": 1.4, "y_scale": 1.2})
    print(f"Rapor yazıldı: {out}")
    print(ozet.head(20).to_string())


if __name__ == "__main__":
    main()
