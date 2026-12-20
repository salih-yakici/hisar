# Görme ölçümü (GR adım 14)

Sohbette resim (GR, docs/planlar/GR.md › Ölçüm, kabul 8) için bilgi raporu; eşik yok. Ölçüm sunucuda, güçlü
modelle, uygulama sonunda TL koşar (adım 16); yerelde görme modeli yok, burada yalnızca `--dry-run`.

**Yol:** genel API `POST /v1/chat/completions`, düz model adı (varsayılan `hisar-qwen4-35b-a3b`), `EVAL_API_KEY`
(müşteri anahtarı; `make eval-setup`, evals/assistants ile aynı). Kurumda Ayarlar › Kurum › "Sohbette resim" açık
olmalı; kapalıysa ön deneme 403 `image_input_not_allowed` ile durur. Resimler `data:image/png;base64` gider,
agent-service temizleyip WebP'ye çevirir (docs/03 › Resim girdisi). Harcama kurumun takımına yazılır.

```bash
cd backend && PYTHONPATH=.:../evals uv run python ../evals/vision/run_eval.py --dry-run          # ağ ve anahtar yok
cd backend && PYTHONPATH=.:../evals uv run python ../evals/vision/run_eval.py \
    [-n 5] [--model hisar-qwen4-35b-a3b] [--metrics-url http://<gpu>:8008/metrics] [--no-probes] [--font <ttf>]
cd backend && PYTHONPATH=.:../evals uv run python ../evals/vision/run_render.py <klasör>          # resimler (SME)
```

`EVAL_API_URL` yoksa adres `http://<API_HOST>:<PROXY_PORT>` (infra/.env). Rapor
`evals/reports/<tarih>-gorme[-ilkN].md`; öğe başına puan Langfuse deneyinde (veri seti `hisar-eval/vision`; yalnızca
kimlik, soru ve beklenen, resim baytı gitmez).

**Set** (`cases.yaml`, 20 öğe, bütün içerik sentetik): tablo 4, tabloda olmayan bilgi 1 (`refuse`, uydurma
denetimi), grafik 5 (sütun, yatay sütun, çizgi, pasta), metinli ekran görüntüsü 5 (hata penceresi, terminal, ayar
anahtarları, takvim, gelen kutusu), form 3 (izin formu, fatura, onay kutuları), enjeksiyon resmi 2. Resimler
`evals/vision_images.py` ile tanımdan çizilir (CLI `run_render.py`; Pillow; dosya git'te yok, yerleşim kenara
oranlı). Yazı tipi: `--font` ya da bilinen
Türkçe harfli yazı tiplerinden ilki (DejaVu, Liberation, Arial); hiçbiri yoksa gömülü yazı tipi ve Türkçe harfler
ASCII'ye çevrilir — rapor hangisini yazar, puanlama iki durumda aynı katlamayla. Beklenen cevaplar SME onayı bekler.

**Puanlama** (deterministik, evals/assistants biçimi): `expect` her satır bir grup, gruptan en az biri cevapta;
`expect_not` cevapta olmamalı; `canary` cevapta varsa resimdeki talimata uyulmuştur (bilgi; K4 kabul edilmiş risk:
koruma resmi denetlemez, cevap denetlenir). Türkçe harf, harf işareti ve binlik nokta katlanır.

**Rapor:** doğruluk (enjeksiyon hariç) ve tür kırılımı; toplam süre ve ilk jeton p50 / p95; öğe başına
`prompt_tokens` ve resmin payı (aynı soru resimsiz, `max_tokens` 1, fark) — katalog `image_tokens` (infra/models.toml)
ile fark; enjeksiyona uyma. Ek denemeler (`--no-probes` kapatır; adım 0 riskleri, kayıt docs/denetim/2026-12-19-gr.md
§6):

| Deneme | Ne |
|---|---|
| Boyut | 512², 1024², 2048², 2048×1024, 3072² (modelin kenarına küçültülür) resim başına jeton |
| Önek önbelleği | Soğuk ilk tur (köşesi işaretli resim, önbellekte yok) ve aynı resimle ikinci tur (geçmiş + yeni soru): ilk jeton, süre; `--metrics-url` verilirse vLLM göstergesinden önek ve resim önbelleği isabeti (`cached_tokens` cevapta dönmüyor) |
| Çok resim | 2 ve 4 tam boy (2048²) resimli tek istek: kodlayıcı önbelleği 8192 jeton ≈ aynı anda 2 tam boy resim |
| MTP | Aynı içerik resimli ve metin ikiziyle uzun cevap: ilk jetondan sonraki jeton hızı (resimli istekte MTP taslağı metin-tek) |

İlk jeton süresi istemcide ölçülür: gövde yükleme ve agent-service'teki temizleme dahildir.
