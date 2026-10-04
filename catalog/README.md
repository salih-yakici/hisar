# Asistan kataloğu

Her dosya bir şablon (docs/03 › Asistan tanımı şeması, docs/07 › Şablon ve çatallama).
Müşteri "Kullan" dediğinde şablon kiracıya kopyalanır (`assistants` tablosu); sonraki şablon
değişiklikleri var olan asistanları değiştirmez — `version` hangi sürümden çatallandığını gösterir.

- `verified: true` yalnızca şablonun değerlendirme seti (en az 40 senaryo, docs/07) geçince
  verilir. 1.6'daki şablonlar önizlemedir.
- Model takma adı (`strong` / `medium`), araçlar yerleşik havuzdan (docs/07), en fazla
  `tools_per_assistant`.
- portal-api açılışta okur ve doğrular; hatalı şablon servisi başlatmaz.
