# docgen varlıkları (SM, ADR-108)

| Dosya | Ne | Kaynak ve lisans | SHA-256 |
|---|---|---|---|
| `hisar-default.pptx` | Hisar varsayılan sunum şablonu (kurumun şablonu yoksa; kabul 1) | `python -m scripts.docgen_default_template` üretir: python-pptx 1.0.2'nin kendi varsayılan şablonu (MIT), 16:9'a genişletilmiş, slaytsız. docgen-service açılışta kurum şablonlarıyla aynı denetimden geçirir | üretimde değişir (zip zaman damgası); doğrulanan baytlar bellekte |
| `fonts/DejaVuSans.ttf` | `fit_text` ölçü yazı tipi (`font_file=`; security koşul 8) | DejaVu Sans 2.35, matplotlib 3.10 dağıtımındaki `mpl-data/fonts/ttf` kopyası; Bitstream Vera türevi serbest lisans (`fonts/LICENSE_DEJAVU.txt`) | `3fdf69cabf06049ea70a00b5919340e2ce1e6d02b0cc3c4b44fb6801bd1e0d22` |
| `fonts/LICENSE_DEJAVU.txt` | DejaVu lisans metni | aynı dağıtım | `d75938dec098f06f0ac3c00853065d94f020be1c3c62ef1dc2975ba15b4d9b0e` |

Yazı tipi özetleri `adapters/measure_fonts.py`'de kayıtlı ve açılışta denetlenir. Carlito (Calibri ölçü uyumlu) ve
Liberation Sans (Arial ölçü uyumlu), SIL OFL 1.1, henüz yok: depoda ve kurulu paketlerde bulunmadı, indirme TL onayı
ister. Gelene kadar tema yazı tipi DejaVu Sans ile ölçülür (Calibri / Arial'dan geniş: yazı küçük seçilir, taşmaz).
