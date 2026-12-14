# TL yama izni (§1.1) — KS düz model geçişinde araç argümanı maskesi

Tarih: 2026-12-09

**Tür:** ANAYASA §1.1 yazılı izin kaydı (tek yol: ADR + `docs/denetim/` kaydı; adlandırma `docs/denetim/README.md`
`<tarih>-yama-izni-<konu>.md`). Bu dosya bir denetmen kararı değildir; `KARAR:` satırı taşımaz, `Denetim:` atfı
olarak kullanılmaz.

**TL'nin sözleri (2026-12-09, `docs/denetim/2026-12-09-tl-karar-KS-kapsam.md`):**
- Madde 15 (K4, yama izni): "İzin veriyorum (Önerilen)".
- Madde 17 (plan sürüm 6, K5 teyidi ve kaldırma tarihi en geç 2027-03-31): "Onaylı, devam (Önerilen)".

**Bağlam:** TL kararı madde 14 ("bu bilgiyi maskeleyip geçecek akış ve servis durmaması lazım"): model cevabındaki
araç çağrısı argümanında maskelenecek veri maskelenir, akış ve görüşme sürer. LiteLLM 1.103.4 Generic Guardrail API
cevaptaki araç argümanını dönüştürmüyor:
- akışta `unified_guardrail.py` "v1 does not transform streamed tool calls": araç argümanı ham iletilir;
- akışsızda Generic Guardrail API yanıtında `tool_calls` alanı yok.

Asistan yolu çerçevenin kendi kancasıyla (`awrap_tool_call` ara katmanı) çözülür ve bu izne girmez. Düz model
geçişinde (asistansız `/v1/chat/completions`) hazır mekanizma yoktur; bu yol seçilen bileşenin eksiğini kendi
kodumuzla örtmektir (§1.1 madde 2).

**Plan ve karar:** `docs/planlar/KS.md` sürüm 6 @ `10d104ce` adım 13y / 13b, tasarım kapısı UYGUN
`docs/denetim/2026-12-09-ks-tasarim-6.md`; ADR-104 eki (KS madde 13–17); ANAYASA §15.36.

## Kapsam

Yalnızca agent-service düz model geçişinde model cevabındaki araç çağrısı argümanı:
- `backend/modules/harness/services/chat_service.py` `ChatService._passthrough`: akışsız cevapta
  `choices[*].message.tool_calls[*].function.arguments` maskelenir;
- `backend/modules/harness/adapters/litellm.py` akış aktarımı: `delta.tool_calls` parçaları argüman tamamlanana kadar
  bekletilir, guard kural motoruyla (`evaluate_rules`) maskelenip tek parçada iletilir; metin parçaları beklemez;
  ENGEL kuralı akış ortası `Content blocked: <ETİKET>` hata çerçevesi.

Yeni kullanımı yasak: başka yol (asistan, ses, gömme, dış koruma API'si), başka alan (metin, girdi) ya da başka
bileşen eksiği bu izne dayanamaz. Kodda her iki yerde
`YAMA(TL izni: docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md)` işareti bulunur (KS adım 13b ile konur).

## Kaldırma

- **Koşul:** LiteLLM Generic Guardrail API cevapta (akışlı ve akışsız) araç argümanı dönüştürmeyi desteklediğinde
  maske geçit yoluna taşınır; bu kod, kod işaretleri, ADR-104 ekindeki izin kalemi ve ANAYASA §15.36 kalkar.
- **Tarih:** **en geç 2027-03-31 (TL, kayıt madde 17).** O tarihte kalkmamışsa (LiteLLM desteklemiyorsa) TL yeniden
  karar verir (uzatma ancak yeni izin kaydıyla).
