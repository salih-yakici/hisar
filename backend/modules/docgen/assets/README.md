# docgen varlıkları (SM, ADR-108)

| Dosya | Ne | Kaynak ve lisans | SHA-256 |
|---|---|---|---|
| `hisar-default.pptx` | Hisar varsayılan sunum şablonu (kurumun şablonu yoksa; kabul 1) | `python -m scripts.docgen_default_template` üretir: python-pptx 1.0.2'nin kendi varsayılan şablonu (MIT), 16:9'a genişletilmiş, slaytsız. docgen-service açılışta kurum şablonlarıyla aynı denetimden geçirir | üretimde değişir (zip zaman damgası); doğrulanan baytlar bellekte |
| `fonts/DejaVuSans.ttf` | `fit_text` ölçü yazı tipi (`font_file=`; security koşul 8) | DejaVu Sans 2.35, matplotlib 3.10 dağıtımındaki `mpl-data/fonts/ttf` kopyası; Bitstream Vera türevi serbest lisans (`fonts/LICENSE_DEJAVU.txt`) | `3fdf69cabf06049ea70a00b5919340e2ce1e6d02b0cc3c4b44fb6801bd1e0d22` |
| `fonts/LICENSE_DEJAVU.txt` | DejaVu lisans metni | aynı dağıtım | `d75938dec098f06f0ac3c00853065d94f020be1c3c62ef1dc2975ba15b4d9b0e` |
| `fonts/Carlito-Regular.ttf` | Calibri temasının ölçü yazı tipi (Calibri ile ölçü uyumlu) | Google Fonts resmi deposu, `https://raw.githubusercontent.com/google/fonts/main/ofl/carlito/Carlito-Regular.ttf` (628 032 B); SIL OFL 1.1 | `f6418f708baede9789daef5d458c0f53d2a888af9820e8062934e504fedc6595` |
| `fonts/LICENSE_CARLITO_OFL.txt` | Carlito lisans metni (`ofl/carlito/OFL.txt`) | aynı depo | `58402f82a7c332a700294988fe7554fbb0a63a8d27ccc1ee3bbc640311990a00` |
| `fonts/LiberationSans-Regular.ttf` | Arial / Helvetica temasının ölçü yazı tipi (Arial ile ölçü uyumlu) | Liberation Fonts 2.1.5 resmi TTF paketi, `https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz` (410 712 B); SIL OFL 1.1 | `76d04c18ea243f426b7de1f3ad208e927008f961dc5945e5aad352d0dfde8ee8` |
| `fonts/LICENSE_LIBERATION_OFL.txt` | Liberation lisans metni (paketteki `LICENSE`) | aynı paket | `93fed46019c38bbe566b479d22148e2e8a1e85ada614accb0211c37b2c61c19b` |

Yazı tipi özetleri `adapters/measure_fonts.py`'de kayıtlı ve açılışta denetlenir. Tema adı eşlemesi: Calibri →
Carlito, Arial / Helvetica → Liberation Sans, öteki adlar → DejaVu Sans (daha geniş: yazı küçük seçilir, taşmaz).
Carlito ve Liberation Sans TL onayıyla indirildi (2026-12-18, "İndir yazı tiplerini").
